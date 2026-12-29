"""Official Florence monthly cards become canonical, timed opera recite."""
import copy
import json
import unittest
from datetime import date
from opera_atlas.controlled_fetch import FetchResult
from scripts.collect_maggio_calendar import (
    SOURCE,month_url,months_from,parse_month,combine,combine_independent_productions
)
from scripts.auto_catalogue import promote, SOURCE_ALLOWLIST
from scripts.build_verified_catalog import MANIFEST
from scripts.publish_catalog_v2 import REGISTRY,assemble
from scripts.discover_season_indexes import eligible,validate_config,CONFIG

INDEX="https://www.maggiofiorentino.com/calendario/2027/01/opera"
DETAIL="https://www.maggiofiorentino.com/events/la-traviata-2027"
OTHER="https://www.maggiofiorentino.com/events/il-mondo-alla-roversa"

def page():
    lines=['<a href="/events/la-traviata-2027">Opera '+d+
           ' January '+weekday+' '+hour+' Teatro del Maggio - Sala Grande '
           'La traviata Giuseppe Verdi</a>'
           for d,weekday,hour in [
             ("15","Friday","20:00"),("17","Sunday","15:30"),
             ("20","Wednesday","20:00"),("22","Friday","20:00")]]
    lines+=['<a href="/events/il-mondo-alla-roversa">'
            'Opera 30 January Saturday 17:00 Teatro Goldoni '
            'Il mondo alla roversa o sia le donne che comandano '
            'Baldassarre Galuppi</a>',
            '<a href="https://example.org/events/la-traviata-2027">'
            'Opera 23 January Saturday 20:00 Teatro del Maggio - Sala Grande '
            'La traviata Giuseppe Verdi</a>',
            '<a href="/events/la-traviata-2027">'
            'Opera 25 January Monday 20:00 Teatro del Maggio - Sala Grande '
            'La traviata Direttore Esemplare</a>']
    return "<h1>Calendario</h1>"+''.join(lines)

class FlorenceCalendarTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.registry=json.loads(REGISTRY.read_text(encoding="utf-8"))
        cls.facts=json.loads(MANIFEST.read_text(encoding="utf-8"))

    def test_bounded_months_and_exact_source_allowlist(self):
        self.assertEqual(months_from(date(2026,11,21),count=4),[
            month_url(2026,11),month_url(2026,12),
            month_url(2027,1),month_url(2027,2)])
        self.assertTrue(eligible(SOURCE,DETAIL))
        self.assertFalse(eligible(SOURCE,"https://www.maggiofiorentino.com/blog/not-opera"))
        config=json.loads(CONFIG.read_text(encoding="utf-8"))
    def test_goldoni_matches_only_verifiable_florence_route(self):
        from scripts.auto_catalogue import verified_venue
        rows=[{"venue":"Teatro Goldoni","event_title":"Il mondo alla roversa",
               "composer":"Baldassarre Galuppi","date":"2027-01-30",
               "starts_at":"2027-01-30T17:00:00+01:00"}]
        city,venue,authority=verified_venue(SOURCE,rows,{"venues":{}})
        self.assertEqual((city,venue,authority),("Firenze","Teatro Goldoni",None))
        bad=[{**rows[0],"venue":"Teatro Goldoni Livorno"}]
        self.assertIsNone(verified_venue(SOURCE,bad,{"venues":{}}))

    def test_traviata_four_recite_with_real_clock_composer_venue(self):
        rows=parse_month(page(),url=INDEX,registry=self.registry,today=date(2026,11,21))
        rows=[x for x in rows if x["official_url"]==DETAIL]
        self.assertEqual(len(rows),4)
        self.assertEqual({x["official_url"] for x in rows},{DETAIL})
        self.assertEqual([x["date"] for x in rows],
                         ["2027-01-15","2027-01-17","2027-01-20","2027-01-22"])
        self.assertEqual([x["starts_at"][11:16] for x in rows],
                         ["20:00","15:30","20:00","20:00"])
        self.assertEqual({x["composer"] for x in rows},{"Giuseppe Verdi"})
        self.assertEqual({x["venue"] for x in rows},{"Teatro del Maggio Musicale Fiorentino"})
        self.assertTrue(all(x["starts_at"].endswith("+01:00") for x in rows))

    def test_goldoni_unseen_composition_is_credited_from_official_calendar(self):
        import hashlib
        official="https://www.maggiofiorentino.com/events/il-mondo-alla-roversa-o-sia-le-donne-che-comandano"
        title="Il mondo alla roversa o sia le donne che comandano"
        cid="oa-index-"+hashlib.sha256((SOURCE+"|"+official).encode()).hexdigest()[:20]
        detail={"schema_version":1,"evidence":[{"candidate_id":cid,
            "source_key":SOURCE,"source_url":official,
            "status":"needs_editorial_review","event_facts":[{
                "event_title":title,"venue":"Teatro Goldoni",
                "date":"2027-01-30","starts_at":"2027-01-30T17:00:00+01:00"}]}]}
        page=('<a href="/events/il-mondo-alla-roversa-o-sia-le-donne-che-comandano">'
              'Opera 30 January Saturday 17:00 Teatro Goldoni '
              'Il mondo alla roversa o sia le donne che comandano '
              'Baldassarre Galuppi</a>')
        found=parse_month(page,url=INDEX,registry=self.registry,
                          today=date(2026,11,21),evidence=detail)
        self.assertEqual(len(found),1)
        self.assertEqual(found[0]["composer"],"Baldassarre Galuppi")
        self.assertEqual(found[0]["venue"],"Teatro Goldoni")
        candidates,evidence=combine({"schema_version":1,"candidates":[]},detail,
                                    found,at="2026-11-21T18:00:00+00:00")
        self.assertEqual(len(evidence["evidence"]),1)
        self.assertEqual(evidence["evidence"][0]["event_facts"][0]["composer"],
                         "Baldassarre Galuppi")
        fake=page.replace("Baldassarre Galuppi","Direttore Esemplare")
        self.assertEqual(parse_month(fake,url=INDEX,registry=self.registry,
                          today=date(2026,11,21),evidence=detail),[])
        changed=copy.deepcopy(detail)
        changed["evidence"][0]["event_facts"][0]["starts_at"]="2027-01-30T20:00:00+01:00"
        with self.assertRaises(ValueError):
            combine({"schema_version":1,"candidates":[]},changed,
                    found,at="2026-11-21T18:00:00+00:00")

    def test_unknown_opera_card_in_any_month_enters_discovery(self):
        from scripts.collect_maggio_calendar import scan
        from unittest.mock import patch
        from tempfile import TemporaryDirectory
        from pathlib import Path
        future="https://www.maggiofiorentino.com/events/citta-di-vetro-2028"
        idx=month_url(2028,3)
        html=(f'<a href="{future}">Opera 3 March Friday 20:00 '
              'Teatro del Maggio - Sala Grande La città di vetro Elena Bianchi</a>')
        def fetch(db,*,source_id,url,network_enabled):
            self.assertEqual(url,idx)
            return FetchResult(url,html,"a"*64,len(html))
        with TemporaryDirectory() as folder:
            root=Path(folder)
            candidate=root/"candidate.json"
            evidence=root/"evidence.json"
            registry=root/"registry.json"
            candidate.write_text(json.dumps({"schema_version":1,"candidates":[]}))
            evidence.write_text(json.dumps({"schema_version":1,"evidence":[]}))
            registry.write_text("{}")
            with patch("scripts.collect_maggio_calendar.INDEX",candidate), patch(
                    "scripts.collect_maggio_calendar.EVIDENCE",evidence),patch(
                    "scripts.collect_maggio_calendar.REGISTRY",registry):
                queued,found,health=scan(today=date(2028,3,1),fetcher=fetch,
                                         network_enabled=True,horizon=1)
        self.assertEqual(health["observed_recite"],0)
        self.assertEqual(found["evidence"],[])
        self.assertEqual(len(queued["candidates"]),1)
        self.assertEqual(queued["candidates"][0]["official_url"],future)
        self.assertEqual(queued["candidates"][0]["status"],"needs_review")

    def test_reused_monthly_url_retains_historic_credit_and_new_edition(self):
        from opera_atlas.reobservations import base_id, schedule
        from scripts.reconcile_published_candidates import reconcile
        url="https://www.maggiofiorentino.com/events/fixture"
        source={"schema_version":1,"candidates":[]}
        empty={"schema_version":1,"evidence":[]}
        old={"official_url":url,"event_title":"La traviata","composer":"Giuseppe Verdi",
             "venue":"Teatro del Maggio Musicale Fiorentino","date":"2026-03-03",
             "starts_at":"2026-03-03T20:00:00+01:00"}
        candidates,evidence=combine(source,empty,[old],at="2026-01-01T00:00:00+00:00")
        old_fact=evidence["evidence"][0]
        candidates,_=reconcile(candidates,{url})
        new={"official_url":url,"event_title":"Carmen","composer":"Georges Bizet",
             "venue":old["venue"],"date":"2028-03-03","starts_at":"2028-03-03T20:00:00+01:00"}
        seen={r["id"]:r.copy() for r in candidates["candidates"]}
        ids=schedule(seen,[(SOURCE,url,month_url(2028,3),False)],at="2028-01-01T00:00:00+00:00")
        self.assertEqual(len(ids),1)
        candidates={"schema_version":1,"candidates":list(seen.values())}
        result,details=combine(candidates,evidence,[new],at="2028-01-01T00:00:00+00:00")
        self.assertIn(old_fact,details["evidence"])
        self.assertEqual(len(details["evidence"]),2)
        self.assertEqual(next(r for r in result["candidates"] if r["id"]==base_id(SOURCE,url))["status"],"already_catalogued")
        current=next(r for r in details["evidence"] if r["candidate_id"]!=old_fact["candidate_id"])
        self.assertEqual(current["event_facts"][0]["composer"],"Georges Bizet")
        self.assertEqual(current["candidate_id"],ids[0])
        repeated=combine(result,details,[new],at="2028-01-01T00:00:00+00:00")
        self.assertEqual(repeated,(result,details))

    def test_unknown_reused_url_uses_independent_current_detail_not_historic_prefix(self):
        url="https://www.maggiofiorentino.com/events/fixture"
        month=month_url(2028,3)
        venue="Teatro del Maggio Musicale Fiorentino"
        old={"source_key":SOURCE,"source_url":url,"status":"needs_editorial_review",
             "event_facts":[{"event_title":"La città","venue":venue,
                             "date":"2026-03-03","starts_at":"2026-03-03T20:00:00+01:00"}]}
        current={**old,"event_facts":[{"event_title":"La città di vetro","venue":venue,
                   "date":"2028-03-03","starts_at":"2028-03-03T20:00:00+01:00"}]}
        html=(f'<a href="{url}">Opera 3 March Friday 20:00 Teatro del Maggio - Sala Grande '
              'La città di vetro Elena Bianchi</a>')
        self.assertEqual(parse_month(html,url=month,registry={},today=date(2028,1,1),
                                    evidence={"evidence":[old]}),[])
        found=parse_month(html,url=month,registry={},today=date(2028,1,1),
                         evidence={"evidence":[current,old]})
        self.assertEqual(len(found),1)
        self.assertEqual((found[0]["event_title"],found[0]["composer"]),("La città di vetro","Elena Bianchi"))

    def test_conflicting_production_does_not_discard_independent_verified_recite(self):
        rows=parse_month(page(),url=INDEX,registry=self.registry,today=date(2026,11,21))
        good=[x for x in rows if x["official_url"]==DETAIL]
        self.assertEqual(len(good),4)
        other={**good[0],"official_url":OTHER,"event_title":"Il mondo alla roversa",
               "composer":"Baldassarre Galuppi","venue":"Teatro Goldoni"}
        empty_c={"schema_version":1,"candidates":[]}
        empty_e={"schema_version":1,"evidence":[]}
        old_c,old_e=combine(empty_c,empty_e,[other],at="2026-11-21T12:00:00+00:00")
        conflict={**other,"starts_at":other["date"]+"T22:00:00+01:00"}
        c,e,problems,accepted=combine_independent_productions(
            old_c,old_e,[conflict]+good,at="2026-11-21T18:00:00+00:00")
        self.assertEqual(accepted,4)
        self.assertEqual(problems,[{"official_url":OTHER,"status":"review_required",
                                   "reason":"conflicting_source_timing"}])
        by_url={x["source_url"]:x for x in e["evidence"]}
        self.assertEqual(by_url[OTHER],old_e["evidence"][0])
        self.assertEqual(len(by_url[DETAIL]["event_facts"]),4)
        self.assertEqual(len(c["candidates"]),2)
        with self.assertRaises(ValueError):
            combine_independent_productions({"schema_version":0},old_e,good,at="invalid")

    def test_unknown_work_other_venue_and_invalid_month_are_not_facts(self):
        wrong=parse_month(page().replace("La traviata Giuseppe Verdi",
                         "La traviata Wolfgang Amadeus Mozart"),
                         url=INDEX,registry=self.registry,today=date(2026,11,21))
        self.assertFalse(any(x["official_url"]==DETAIL for x in wrong))
        with self.assertRaises(ValueError):
            parse_month(page(),url="https://evil.invalid/calendario/2027/01/opera",
                        registry=self.registry,today=date(2026,11,21))
        with self.assertRaises(ValueError):
            parse_month(page(),url=INDEX+"?preview=1",
                        registry=self.registry,today=date(2026,11,21))

    def test_end_to_end_florence_promotes_new_theatre_and_four_verified_performances(self):
        rows=[x for x in parse_month(
            page(),url=INDEX,registry=self.registry,today=date(2026,11,21))
            if x["official_url"]==DETAIL]
        candidates,evidence=combine(
            {"schema_version":1,"candidates":[]},{"schema_version":1,"evidence":[]},
            rows,at="2026-11-21T13:00:00+00:00")
        self.assertEqual(len(candidates["candidates"]),1)
        self.assertEqual(len(evidence["evidence"]),1)
        approved_before=json.loads(SOURCE_ALLOWLIST.read_text(encoding="utf-8"))["urls"]
        existing=next((x for x in self.facts["productions"]
                       if x["municipality"]=="Firenze" and x["title"]=="La traviata"),None)
        facts,registry,urls,report=promote(
            self.facts,self.registry,evidence,candidates,approved_before,
            today=date(2026,11,21))
        self.assertEqual(report["new_stagings"],0 if existing else 1,report)
        self.assertEqual(report["new_recite"],0 if existing else 4,report)
        new=[p for p in facts["productions"] if p["municipality"]=="Firenze" and p["source_url"]==DETAIL]
        self.assertEqual(len(new),1)
        self.assertEqual(new[0]["title"],"La traviata")
        self.assertEqual(new[0]["region"],"Toscana")
        self.assertEqual(new[0]["source_url"],DETAIL)
        self.assertEqual(registry["venues"]["Firenze|Teatro del Maggio Musicale Fiorentino"]["city"],"Firenze")
        feed=assemble(facts,registry,approved_extra=set(urls))
        self.assertEqual(sum(x["staging_id"]==registry["stagings"][new[0]["key"]]["id"]
                             for x in feed["performances"]),4)
        again,ids,approved,second=promote(
            facts,registry,evidence,candidates,urls,today=date(2026,11,21))
        self.assertEqual(second["new_recite"],0,second)
        self.assertEqual(again,facts)
        self.assertEqual(ids,registry)
        self.assertEqual(approved,urls)
        repeated_c,repeated_e=combine(candidates,evidence,rows,
                                      at="2026-11-21T14:00:00+00:00")
        self.assertEqual(len(repeated_c["candidates"]),1)
        self.assertEqual(repeated_e["evidence"][0]["event_facts"],
                         evidence["evidence"][0]["event_facts"])

if __name__=="__main__":
    unittest.main()
