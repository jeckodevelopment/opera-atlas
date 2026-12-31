"""Frozen 2026 archival reconciliations; no live catalogue size assumptions."""
import copy
import json
import unittest
from scripts.build_verified_catalog import MANIFEST, approved_regional_archive, build
from scripts.publish_catalog_v2 import REGISTRY, assemble
from scripts.publish_work_editorial import build_editorial, EDITORIAL
from scripts.stage_site_work_artwork import acquire, exact
from scripts.publish_work_posters import OUTPUT as POSTERS


class RegionalHistoricalArchiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.facts=json.loads(MANIFEST.read_text())
        cls.registry=json.loads(REGISTRY.read_text())
        cls.approved=approved_regional_archive()

    def test_exact_frozen_records_survive_canonical_publication(self):
        graph=assemble(self.facts,self.registry)
        approved=self.approved
        rows=[p for p in self.facts["productions"] if p["source_url"] in approved]
        self.assertEqual(len(rows),len(approved))
        self.assertEqual({p["source_url"] for p in rows},set(approved))
        published=[p for p in graph["performances"] if p["source_url"] in approved]
        self.assertEqual(len(published),sum(len(rec["dates"]) for rec in approved.values()))
        self.assertEqual(len(published),len({p["id"] for p in published}))
        self.assertTrue(all(p["time_known"] and p["starts_at"] for p in published))
        for row in rows:
            rec=approved[row["source_url"]]
            self.assertEqual((row["title"],row["composer"],row["municipality"],row["venue"],row["dates"]),
                             (rec["canonical_title"],rec["composer"],rec["city"],rec["venue"],rec["dates"]))

    def test_mutated_production_or_showtime_rejected(self):
        for field,replacement in (("title","Another opera"),("venue","Other theatre"),("composer","Unknown")):
            facts=copy.deepcopy(self.facts)
            next(p for p in facts["productions"] if p["source_url"] in self.approved)[field]=replacement
            with self.assertRaises(ValueError):
                build(facts)
        facts=copy.deepcopy(self.facts)
        next(p for p in facts["productions"] if p["source_url"] in self.approved)["dates"][0][1]="22:17"
        with self.assertRaises(ValueError):
            build(facts)

    def test_new_work_cards_and_archival_art(self):
        new={"I quatro rusteghi","Orfeo ed Euridice","Manon Lescaut","Idomeneo","Roberto Devereux","Il campiello","Olympia"}
        graph=assemble(self.facts,self.registry)
        works={x["title"]:x for x in graph["works"] if x["title"] in new}
        self.assertEqual(set(works),new)
        editorial=build_editorial(self.facts,self.registry,json.loads(EDITORIAL.read_text()))
        cards={c["work_id"]:c for c in editorial["works"]}
        pins=json.loads((MANIFEST.parent/"site-work-artwork.json").read_text())["works"]
        posters=json.loads(POSTERS.read_text())["works"]
        for work in works.values():
            wid=work["id"]
            self.assertTrue(cards[wid]["history"]["sources"])
            self.assertGreater(len(cards[wid]["synopsis"]),35)
            self.assertTrue(exact(posters[wid], pins[wid], wid))
            self.assertTrue(acquire(pins[wid], None))

    def test_physical_bologna_venue_preserved(self):
        rows=[p for p in self.facts["productions"] if p["source_url"] in self.approved and p["municipality"]=="Bologna"]
        self.assertTrue(rows)
        self.assertTrue(all(p["source_venue"]=="Comunale Nouveau (sede temporanea)" for p in rows))
        facts=copy.deepcopy(self.facts)
        next(p for p in facts["productions"] if p["source_url"]==rows[0]["source_url"])["source_venue"]="Other venue"
        with self.assertRaises(ValueError):build(facts)

    def test_school_and_access_rehearsals_not_reintroduced(self):
        dates={(r["city"],r["canonical_title"],d[0]) for r in self.approved.values() for d in r["dates"]}
        for forbidden in (("Piacenza","Don Giovanni","2026-01-21"),
                          ("Piacenza","Cronaca di un amore. Callas e Pasolini","2026-03-25"),
                          ("Reggio Emilia","L’italiana in Algeri","2026-02-18"),
                          ("Parma","Orfeo ed Euridice","2026-01-21"),
                          ("Parma","Norma","2026-02-13"),
                          ("Parma","Manon Lescaut","2026-03-18")):
            self.assertNotIn(forbidden,dates)


if __name__=="__main__":
    unittest.main()
