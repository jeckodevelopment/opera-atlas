import copy
import json
import unittest
from datetime import date
from scripts.reconcile_fenice_malibran import ADDITIONS, BASE, REASSIGN, reconcile
from scripts.build_verified_catalog import MANIFEST
from scripts.publish_catalog_v2 import REGISTRY, assemble
from scripts.auto_catalogue import SOURCE_ALLOWLIST, promote
from scripts.discover_season_indexes import classify, extract
from opera_atlas.fenice_archive import collect_pages


class FeniceMalibranTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.facts=json.loads(MANIFEST.read_text())
        cls.registry=json.loads(REGISTRY.read_text())
        cls.urls=json.loads(SOURCE_ALLOWLIST.read_text())["urls"]

    def test_reviewed_recite_preserve_old_ids_and_are_repeat_safe(self):
        facts,registry,urls,report=reconcile(self.facts,self.registry,self.urls)
        for key,(_,title,composer,wid,sid,slots) in REASSIGN.items():
            row=next(p for p in facts["productions"] if p["key"]==key)
            self.assertEqual(row["venue"],"Teatro Malibran")
            self.assertEqual(registry["stagings"][key]["id"],sid)
            self.assertEqual(registry["stagings"][key]["venue_id"],"oa-v-000021")
            for day,hour in slots:
                observed=[p for p in facts["productions"] if p["title"]==title
                    and p["composer"]==composer and p["municipality"]=="Venezia"
                    and [day,hour] in p["dates"]]
                self.assertEqual(len(observed),1)
        for _,path,title,composer,_,slots in ADDITIONS:
            row=next(p for p in facts["productions"] if p["source_url"]==BASE+path)
            self.assertEqual((row["venue"],row["title"],row["composer"]),
                             ("Teatro Malibran",title,composer))
            self.assertTrue(set(slots)<=set(map(tuple,row["dates"])))
        assemble(facts,registry,approved_extra=set(urls))
        f2,r2,u2,second=reconcile(facts,registry,urls)
        self.assertEqual((f2,r2,u2),(facts,registry,urls))
        self.assertTrue(all(v==0 for v in second.values()))

    def test_reviewed_old_venue_does_not_count_ten_fictitious_missing_recite(self):
        from scripts.recite_coverage import detect
        from opera_atlas.reobservations import base_id
        from datetime import datetime
        from zoneinfo import ZoneInfo
        facts,registry,urls,_=reconcile(self.facts,self.registry,self.urls)
        source="fenice-opera-2026-27"
        reviewed=[]
        productions=[]
        for key,(path,title,composer,_,_,slots) in REASSIGN.items():
            url=BASE+path
            productions.append(next(p for p in facts["productions"] if p["key"]==key))
            reviewed.append({"candidate_id":base_id(source,url),"source_key":source,"source_url":url,
                "status":"needs_editorial_review","event_facts":[
                    {"event_title":title,"composer":composer,"venue":"Teatro La Fenice","date":day,
                     "starts_at":datetime.fromisoformat(day+"T"+hour).replace(
                        tzinfo=ZoneInfo("Europe/Rome")).isoformat()} for day,hour in slots]})
        selected={"reviewed_on":facts["reviewed_on"],"productions":productions}
        result=detect(selected,{"evidence":reviewed},registry=registry)["venues"]
        self.assertEqual([(r["venue"],r["published"],r["found"],r["missing"]) for r in result],
                         [("Teatro Malibran",10,10,0)])
        # Only the reviewed observation and exact clock are corrected.
        # A later independent observation of a changed venue, or a new clock,
        # is still visible and must not be masked by a title/URL-wide rule.
        independent=copy.deepcopy(reviewed[0])
        independent["candidate_id"]="oa-index-independent-fenice"
        independent["event_facts"]=independent["event_facts"][:1]
        altered=copy.deepcopy(reviewed[1])
        altered["event_facts"]=altered["event_facts"][:1]
        altered["event_facts"][0]["starts_at"]=altered["event_facts"][0]["date"]+"T22:00:00+02:00"
        rows=detect(selected,{"evidence":[*reviewed,independent,altered]},registry=registry)["venues"]
        previous=next(r for r in rows if r["venue"]=="Teatro La Fenice")
        self.assertEqual(previous["missing"],2)
        # Reconciliation itself cannot allocate IDs or change dates again.
        f2,r2,u2,_=reconcile(facts,registry,urls)
        self.assertEqual((f2,r2,u2),(facts,registry,urls))

    def test_public_original_opera_not_excluded_and_school_slots_excluded(self):
        from scripts.collect_candidate_details import parse_source_credited_opera_detail
        key="fenice-opera-2026-27"
        url=BASE+"piccolo-orso-e-la-montagna-di-ghiaccio/"
        self.assertEqual(classify(key,url,set()),"needs_review")
        html=("<h1>Piccolo Orso e la montagna di ghiaccio</h1><p>Giovanni Sollima</p>"
              "<p>Teatro Malibran</p><p>Seleziona una data:</p>"
              "<a>venerdì 22 Gennaio 2027 11:00 RISERVATO ALLE SCUOLE</a>"
              "<a>sabato 23 Gennaio 2027 15:30 ACQUISTA</a>")
        rows=parse_source_credited_opera_detail(key,url,html)
        self.assertEqual([(x["date"],x["venue"]) for x in rows],
                         [("2027-01-23","Teatro Malibran")])

    def test_venue_attribution_conflict_does_not_duplicate_recite(self):
        facts,registry=copy.deepcopy(self.facts),copy.deepcopy(self.registry)
        key="auto-3fa0cb85b2727f9e"
        row=next(p for p in facts["productions"] if p["key"]==key)
        row["venue"]="Teatro La Fenice"
        registry["stagings"][key]["venue_id"]=registry["venues"]["Venezia|Teatro La Fenice"]["id"]
        cid="oa-index-fixture-fenice"
        url=row["source_url"]
        source="fenice-opera-2026-27"
        candidate={"id":cid,"source_key":source,"official_url":url,"status":"needs_review"}
        detail={"candidate_id":cid,"source_key":source,"source_url":url,
                "status":"needs_editorial_review","event_facts":[{"event_title":"Partenope",
                "composer":"Georg Friedrich Händel","date":"2027-09-02",
                "starts_at":"2027-09-02T19:00:00+02:00","venue":"Teatro Malibran"}]}
        f,r,_,report=promote(facts,registry,{"schema_version":1,"evidence":[detail]},
                              {"schema_version":1,"candidates":[candidate]},self.urls,
                              today=date(2026,12,30))
        self.assertEqual(report["new_recite"],0)
        self.assertEqual(f,facts)
        self.assertEqual(r,registry)
        self.assertIn("official_recital_venue_conflict",str(report))

    def test_future_archive_follows_discovered_pages_and_keeps_partial_results(self):
        key="fenice-opera-2026-27"
        archive="https://www.teatrolafenice.it/event-category/opera-2028-29/"
        second=archive+"page/2/"
        third=archive+"page/3/"
        first='<a href="'+second+'">2</a><a href="'+BASE+'nuova-opera/">opera</a>'
        pages={second:'<a href="'+third+'">3</a><a href="'+BASE+'nuova-opera-due/">seconda</a>',
               third:'<a href="'+BASE+'nuova-opera-tre/">terza</a>'}
        parse=lambda u,h:extract(key,u,h,1)
        links,health=collect_pages(archive,first,parse(archive,first),pages.__getitem__,
                                    parse,(KeyError,ValueError))
        self.assertEqual(len(links),3)
        self.assertTrue(health["pagination_complete"])
        self.assertEqual(health["pages_checked"],3)
        del pages[third]
        links,health=collect_pages(archive,first,parse(archive,first),pages.__getitem__,
                                    parse,(KeyError,ValueError))
        self.assertEqual(len(links),2)
        self.assertFalse(health["pagination_complete"])
