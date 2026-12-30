"""Source-bound Anna A. editorial completion and reviewed ticket grouping."""
import copy
import json
import unittest
from opera_atlas.reobservations import base_id
from datetime import date
from scripts.auto_catalogue import (official_identity_candidates, promote_new_works,
                                   promote, SOURCE_ALLOWLIST)
from scripts.build_verified_catalog import MANIFEST
from scripts.collect_candidate_details import OUTPUT as DETAILS
from scripts.discover_season_indexes import OUTPUT as CANDIDATES, classify
from scripts.haydn_replica_identity import ANNA_TICKETS, ANNA_CLOCKS, reviewed_match
from scripts.publish_catalog_v2 import REGISTRY, assemble
from scripts.publish_work_editorial import EDITORIAL, HISTORY, build_editorial

def read(path):
    return json.loads(path.read_text(encoding="utf-8"))

class AnnaAReconciliationTests(unittest.TestCase):
    def test_exact_reviewed_group_rejects_different_clock_and_venue(self):
        item={"source_key":"haydn-rolling-opera","source_url":ANNA_TICKETS["2027-03-07"]}
        prod={"title":"Anna A.","composer":"Silvia Colasanti","municipality":"Bolzano",
              "venue":"Teatro Comunale di Bolzano","source_url":ANNA_TICKETS["2027-03-06"],
              "dates":[["2027-03-06","20:00"]]}
        self.assertTrue(reviewed_match(item,prod,{"2027-03-07":"16:00"}))
        self.assertFalse(reviewed_match(item,prod,{"2027-03-07":"17:00"}))
        self.assertFalse(reviewed_match(item,{**prod,"venue":"Teatro Sociale"},
                                        {"2027-03-07":"16:00"}))
        self.assertFalse(reviewed_match({**item,"source_url":"https://www.haydn.it/eventi/other"},
                                        prod,{"2027-03-07":"16:00"}))

    def test_two_real_official_ticket_pages_promote_one_work_and_one_staging(self):
        wanted=set(ANNA_TICKETS.values())
        facts,registry=read(MANIFEST),read(REGISTRY)
        candidates={"schema_version":1,"candidates":[
            {**r,"status":"needs_review"} for r in read(CANDIDATES)["candidates"]
            if r["official_url"] in wanted and r["id"]==base_id("haydn-rolling-opera",r["official_url"])]}
        evidence={"schema_version":1,"evidence":[r for r in read(DETAILS)["evidence"]
                  if r["source_url"] in wanted and r["candidate_id"]==base_id("haydn-rolling-opera",r["source_url"])]}
        self.assertEqual(len(candidates["candidates"]),2)
        self.assertEqual(len(evidence["evidence"]),2)
        intelligence=official_identity_candidates(evidence,candidates,{"schema_version":1,"works":[]})
        self.assertEqual(len(intelligence["works"]),2)
        for work in intelligence["works"]:
            self.assertEqual((work["title"],work["composer"]),("Anna A.","Silvia Colasanti"))
            self.assertEqual(work["history"]["premiere_year"],2025)
        editorial,history=read(EDITORIAL),read(HISTORY)
        urls=read(SOURCE_ALLOWLIST)["urls"]
        facts,registry,urls,editorial,history,first=promote_new_works(
            facts,registry,evidence,candidates,intelligence,editorial,urls,
            today=date(2026,12,2),history=history,require_image=True)
        facts,registry,urls,second=promote(facts,registry,evidence,candidates,urls,
            today=date(2026,12,2),intelligence=intelligence)
        rows=[p for p in facts["productions"] if p["title"]=="Anna A."
              and p["composer"]=="Silvia Colasanti" and p["municipality"]=="Bolzano"]
        self.assertEqual(len(rows),1,(first,second,rows))
        self.assertEqual(dict(rows[0]["dates"]),ANNA_CLOCKS)
        self.assertEqual(rows[0]["ticket_source_urls"],ANNA_TICKETS)
        from scripts.reconcile_published_candidates import verified_haydn_replica_urls
        # The mixed live registry can contain Tito and other productions.
        self.assertEqual(verified_haydn_replica_urls(facts,evidence),wanted)
        self.assertTrue(wanted.issubset(
            verified_haydn_replica_urls(facts,read(DETAILS))))
        conflicting=copy.deepcopy(evidence)
        conflicting["evidence"][0]["event_facts"][0]["starts_at"]=(
            conflicting["evidence"][0]["event_facts"][0]["date"]+"T12:00:00+01:00")
        self.assertEqual(verified_haydn_replica_urls(facts,conflicting),
                         wanted-{conflicting["evidence"][0]["source_url"]})
        assemble(facts,registry,approved_extra=set(urls))
        build_editorial(facts,registry,editorial,approved_extra=set(urls),history=history)
        again=promote(facts,registry,evidence,candidates,urls,
                      today=date(2026,12,2),intelligence=intelligence)
        self.assertEqual(again[-1]["new_recite"],0)
        self.assertEqual(again[-1]["new_stagings"],0)

    def test_exact_nonopera_paths_not_pending(self):
        reviewed={
            "fenice-opera-2026-27": ("https://www.teatrolafenice.it/event/stanislavkochanovskyglinkakorsakovtchaikovsky/",
                "https://www.teatrolafenice.it/event/concerto-di-capodanno-2027/",
                "https://www.teatrolafenice.it/event/les-etoiles/",
                "https://www.teatrolafenice.it/event/concerto-di-natale-duomo-di-mestre/",
                "https://www.teatrolafenice.it/event/marco-gemmani-e-la-cappella-marciana/",
                "https://www.teatrolafenice.it/event/saverio-tasca-vibes-trio/",
                "https://www.teatrolafenice.it/event/gyorgy-kurtag-compie-100-anni/",
                "https://www.teatrolafenice.it/event/alevtinaiofferachmaninovtchaikovsky/",
                "https://www.teatrolafenice.it/event/il-ritorno-degli-aiutanti-di-babbo-natale-per-le-famiglie/",
                "https://www.teatrolafenice.it/event/alevtinaioffeunder35/",
                "https://www.teatrolafenice.it/event/vinicio-capossela-e-pierpaolo-capovilla/",
                "https://www.teatrolafenice.it/event/gaia-banfi-lultima-maccaia/",),
            "cosenza-inprimafila-rolling-opera": ("https://www.inprimafila.net/index.php/eventi/neri-per-caso-cosenza",
                "https://www.inprimafila.net/index.php/eventi/prova-generale-le-nozze-di-figaro-cosenza",
                "https://www.inprimafila.net/index.php/eventi/stagione-completa-teatro-rendano-cosenza",),
            "pisa-future-calendar": ("https://teatrodipisa.it/calendario/guida-allopera-loccasione-fa-il-ladro/",),
        }
        for key,urls in reviewed.items():
            for url in urls:
                with self.subTest(url=url):
                    self.assertEqual(classify(key,url,set()),"excluded_nonopera")
        for url in ANNA_TICKETS.values():
            self.assertEqual(classify("haydn-rolling-opera",url,set()),"needs_review")
