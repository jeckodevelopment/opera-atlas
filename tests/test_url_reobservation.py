"""A rediscovered official event URL is not the identity of a production."""
import copy
import json
from datetime import date
import unittest

from opera_atlas.controlled_fetch import FetchResult, FetchUnavailable
from opera_atlas.genova_figaro_program import KEY, URL
from opera_atlas.reobservations import base_id, schedule, valid_observation
from scripts.discover_season_indexes import CONFIG, scan
from scripts.collect_candidate_details import collect
from scripts.auto_catalogue import promote
from scripts.build_verified_catalog import MANIFEST
from scripts.publish_catalog_v2 import REGISTRY
from scripts.reconcile_published_candidates import reconcile, verified_reobservations
from scripts.recover_source_evidence import recover
from tests.test_genova_unknown_work_credits import page

STAMP="2028-01-01T10:00:00+00:00"


class URLReobservationTests(unittest.TestCase):
    def setUp(self):
        self.config=json.loads(CONFIG.read_text())
        self.index=next(s["url"] for s in self.config["sources"] if s["key"]==KEY)
        self.parent={"id":base_id(KEY,URL),"source_key":KEY,"official_url":URL,
                     "status":"already_catalogued","first_seen":"2026-10-01T00:00:00+00:00",
                     "last_seen":"2026-10-01T00:00:00+00:00"}
        self.original={"schema_version":1,"candidates":[self.parent]}
        self.empty={"schema_version":1,"evidence":[]}
        self.html=page("Le nozze di Figaro","Wolfgang Amadeus Mozart",
                       [("VE 03/03/2028","20:00"),("DO 05/03/2028","15:00")])

    def due(self):
        seen={self.parent["id"]:self.parent.copy()}
        ids=schedule(seen,[(KEY,URL,self.index,False)],at=STAMP)
        self.assertEqual(len(ids),1)
        self.assertTrue(valid_observation(seen[ids[0]],seen))
        return {"schema_version":1,"candidates":list(seen.values())},ids[0]

    def test_scanner_reobserves_old_catalogued_url_and_never_uses_failed_index(self):
        listing=''.join(f'<a href="{u}">Opera</a>' for u in [URL,*[
            f"https://www.carlofelice.it/spettacolo/fixture-{i}/" for i in range(6)]])
        def fetch(db,*,source_id,url,network_enabled):
            self.assertEqual(url,self.index)
            return FetchResult(url,listing,"a"*64,len(listing))
        observed,health=scan(self.config,self.original,fetcher=fetch,network_enabled=True,
                             source_keys={KEY},now=STAMP)
        rows=[r for r in observed["candidates"] if r.get("reobserves")]
        self.assertEqual(len(rows),1,health)
        self.assertEqual(rows[0]["official_url"],URL)
        again,_=scan(self.config,observed,fetcher=fetch,network_enabled=True,
                     source_keys={KEY},now=STAMP)
        self.assertEqual(again,observed)
        def fail(*args,**kwargs):raise FetchUnavailable("source unavailable")
        failed,_=scan(self.config,self.original,fetcher=fail,network_enabled=True,source_keys={KEY},now=STAMP)
        self.assertFalse(any(r.get("reobserves") for r in failed["candidates"]))

    def test_disappeared_detail_page_never_deletes_catalogued_recites(self):
        candidates,cid=self.due()
        def missing(*args,**kwargs):
            raise FetchUnavailable("source unavailable")
        evidence,health=collect(candidates,self.empty,network_enabled=True,
                            fetcher=missing,today=date(2028,1,1))
        self.assertTrue(health)
        self.assertNotEqual(health[0]["outcome"],"facts_found")
        manifest=json.loads(MANIFEST.read_text())
        registry=json.loads(REGISTRY.read_text())
        self.assertTrue(any(p["source_url"]==URL for p in manifest["productions"]))
        result,ids,_,report=promote(manifest,registry,evidence,candidates,[],
                                  today=date(2028,1,1))
        self.assertEqual(report["new_recite"],0)
        self.assertEqual(result,manifest)
        self.assertEqual(ids,registry)

    def test_periodic_budget_and_immediate_verified_future_index(self):
        fresh={**self.parent,"first_seen":STAMP,"last_seen":STAMP}
        seen={fresh["id"]:fresh}
        self.assertEqual(schedule(seen,[(KEY,URL,self.index,False)],at=STAMP),[])
        future=self.index.replace("2026-27","2028-29")
        ids=schedule(seen,[(KEY,URL,future,True)],at=STAMP)
        self.assertEqual(len(ids),1)
        self.assertEqual(schedule(seen,[(KEY,URL,future,True)],at=STAMP),[])
        excluded={**self.parent,"status":"excluded_nonopera"}
        self.assertEqual(schedule({excluded["id"]:excluded},[(KEY,URL,self.index,False)],at=STAMP),[])

    def test_end_to_end_new_edition_preserves_history_and_adds_replicas_once(self):
        candidates,cid=self.due()
        pending,_=reconcile(candidates,{URL})
        self.assertEqual(next(r for r in pending["candidates"] if r["id"]==cid)["status"],"needs_review")
        def fetch(db,*,source_id,url,network_enabled):
            return FetchResult(url,self.html,"a"*64,len(self.html))
        evidence,health=collect(candidates,self.empty,network_enabled=True,fetcher=fetch,today=date(2028,1,1))
        self.assertEqual(health[0]["outcome"],"facts_found")
        manifest=json.loads(MANIFEST.read_text())
        registry=json.loads(REGISTRY.read_text())
        old=next(p for p in manifest["productions"] if p["source_url"]==URL)
        old_id=registry["stagings"][old["key"]]["id"]
        result,ids,allowed,report=promote(manifest,registry,evidence,candidates,[],today=date(2028,1,1))
        self.assertEqual(report["new_stagings"],1,report)
        self.assertEqual(report["new_recite"],2)
        self.assertIn(old,result["productions"])
        self.assertEqual(ids["stagings"][old["key"]]["id"],old_id)
        new=next(p for p in result["productions"] if p["source_url"]==URL and p!=old)
        self.assertEqual(new["dates"],[["2028-03-03","20:00"],["2028-03-05","15:00"]])
        self.assertNotEqual(ids["stagings"][new["key"]]["id"],old_id)
        from scripts.publish_catalog_v2 import assemble
        from scripts.auto_catalogue import SOURCE_ALLOWLIST
        extra=set(json.loads(SOURCE_ALLOWLIST.read_text())["urls"]) | set(allowed)
        payload=assemble(result,ids,approved_extra=extra)
        stage_ids={r["staging_id"] for r in payload["performances"]}
        self.assertIn(old_id,stage_ids)
        self.assertIn(ids["stagings"][new["key"]]["id"],stage_ids)
        resolved=verified_reobservations(candidates,evidence,result,{"programs":[]})
        self.assertEqual(resolved,{cid})
        closed,_=reconcile(candidates,{URL},resolved_reobservations=resolved)
        self.assertTrue(all(r["status"]=="already_catalogued" for r in closed["candidates"]))
        # Repeated evidence is idempotent and existing IDs are retained.
        again,again_ids,_,report=promote(result,ids,evidence,candidates,allowed,today=date(2028,1,1))
        self.assertEqual(report["new_recite"],0,report)
        self.assertEqual(again,result)
        self.assertEqual(again_ids,ids)
        # New current ticket date on the same edition adds a replica, not another staging.
        self.html=page("Le nozze di Figaro","Wolfgang Amadeus Mozart",
                       [("VE 03/03/2028","20:00"),("DO 05/03/2028","15:00"),("LU 06/03/2028","20:00")])
        observed,_=collect(candidates,evidence,network_enabled=True,fetcher=fetch,today=date(2028,1,2))
        more,more_ids,_,report=promote(result,ids,observed,candidates,allowed,today=date(2028,1,2))
        self.assertEqual((report["new_stagings"],report["new_recite"]),(0,1),report)
        self.assertEqual(more_ids["stagings"][new["key"]]["id"],ids["stagings"][new["key"]]["id"])
        self.assertIn(old,more["productions"])

    def test_same_san_carlo_url_can_identify_a_different_work(self):
        from tests import test_napoli_san_carlo as napoli
        key,url=napoli.KEY,napoli.WORK
        parent={**self.parent,"id":base_id(key,url),"source_key":key,"official_url":url}
        seen={parent["id"]:parent}
        index=next(s["url"] for s in self.config["sources"] if s["key"]==key)
        ids=schedule(seen,[(key,url,index,False)],at=STAMP)
        self.assertEqual(len(ids),1)
        candidates={"schema_version":1,"candidates":list(seen.values())}
        html=napoli.page(title="Carmen",composer="Georges Bizet",when="02/12/2028 ore 20:00")
        def fetch(db,*,source_id,url,network_enabled):
            return FetchResult(url,html,"a"*64,len(html))
        evidence,health=collect(candidates,self.empty,network_enabled=True,fetcher=fetch,today=date(2028,1,1))
        self.assertEqual(health[0]["outcome"],"facts_found")
        manifest=json.loads(MANIFEST.read_text())
        registry=json.loads(REGISTRY.read_text())
        old=next(p for p in manifest["productions"] if p["source_url"]==url)
        result,new_registry,allowed,report=promote(manifest,registry,evidence,candidates,[],today=date(2028,1,1))
        self.assertEqual((report["new_stagings"],report["new_recite"]),(1,1),report)
        self.assertIn(old,result["productions"])
        new=next(p for p in result["productions"] if p["source_url"]==url and p!=old)
        self.assertEqual(new["title"],"Carmen")
        self.assertNotEqual(new_registry["stagings"][new["key"]]["work_id"],
                            new_registry["stagings"][old["key"]]["work_id"])
        self.assertEqual(verified_reobservations(candidates,evidence,result,{"programs":[]}),set(ids))

    def test_florence_repeat_without_composer_only_closes_exact_existing_slots(self):
        from opera_atlas.reobservations import observation_id
        from scripts.collect_maggio_calendar import SOURCE, VENUE
        url="https://www.maggiofiorentino.com/events/fixture"
        index="https://www.maggiofiorentino.com/calendario/2028/03/opera"
        parent={**self.parent,"id":base_id(SOURCE,url),"source_key":SOURCE,
                "official_url":url}
        cid=observation_id(SOURCE,url,index,"2028-01")
        repeat={"id":cid,"source_key":SOURCE,"official_url":url,
                "reobserves":parent["id"],"observation_index_url":index,
                "observation_month":"2028-01","first_seen":STAMP,
                "last_seen":STAMP,"status":"needs_review"}
        candidates={"schema_version":1,"candidates":[parent,repeat]}
        production={"source_url":url,"municipality":"Firenze","venue":VENUE,
                    "title":"L’opera immaginaria","composer":"Anna Esempio",
                    "dates":[["2028-03-03","20:00"],["2028-03-05","15:00"]]}
        fact={"event_title":"L'opera immaginaria","date":"2028-03-05",
              "starts_at":"2028-03-05T15:00:00+01:00",
              "venue":"Teatro del Maggio - Sala Grande"}
        evidence={"candidate_id":cid,"source_key":SOURCE,"source_url":url,
                  "content_sha256":"a"*64,"status":"needs_editorial_review",
                  "event_facts":[fact]}
        def resolved(row=evidence,productions=None,queue=candidates):
            return verified_reobservations(queue,{"evidence":[row]},
                {"productions":[production] if productions is None else productions},
                {"programs":[]})
        self.assertEqual(resolved(),{cid})
        closed,_=reconcile(candidates,{url},resolved_reobservations=resolved())
        self.assertEqual(closed["candidates"][1]["status"],"already_catalogued")
        self.assertEqual(len(production["dates"]),2) # missing old date is kept
        for changes in ({"event_title":"A new opera"},
                        {"composer":"Another composer"},
                        {"venue":"Teatro Goldoni"},
                        {"starts_at":"2028-03-05T16:00:00+01:00"},
                        {"date":"2028-03-06","starts_at":"2028-03-06T15:00:00+01:00"},
                        {"starts_at":"2028-03-05T15:00:00"}):
            with self.subTest(changes=changes):
                self.assertEqual(resolved({**evidence,"event_facts":[fact,{**fact,**changes}]}),set())
        self.assertEqual(resolved({**evidence,"content_sha256":""}),set())
        self.assertEqual(resolved(productions=[production,{**production,"composer":"Another composer"}]),set())
        self.assertEqual(resolved(queue={"candidates":[parent,{**repeat,"reobserves":"invalid"}]}),set())
        self.assertEqual(resolved({**evidence,"event_facts":[{**fact,"venue":"Teatro Goldoni"}]},
                                  [{**production,"venue":"Teatro Goldoni"}]),{cid})

    def test_recovery_keeps_new_identity_pending_and_old_evidence(self):
        candidates,cid=self.due()
        row=next(r for r in candidates["candidates"] if r["id"]==cid)
        fact={"candidate_id":cid,"source_key":KEY,"source_url":URL,
              "status":"needs_editorial_review","event_facts":[{"date":"2028-03-03"}]}
        bundle={"schema_version":1,"config":copy.deepcopy(self.config),"changes":{
            "candidates":[{"before":None,"after":row}],
            "evidence":[{"before":None,"after":fact}]}}
        recovered,evidence,report=recover(bundle,self.config,self.original,self.empty,reviewed={URL})
        self.assertEqual(report,{"imported_candidates":1,"imported_evidence":1,"withheld":0})
        self.assertIn(fact,evidence["evidence"])
        self.assertEqual(next(r for r in recovered["candidates"] if r["id"]==cid)["status"],"needs_review")


if __name__=="__main__":
    unittest.main()
