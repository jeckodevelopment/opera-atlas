"""The reviewed Rovigo public dates use the existing canonical publisher."""
import copy
import json
import unittest
from datetime import date

from scripts.apply_rovigo_public_reviewed import (
    REVIEW, KEY, PIMPINONE_URL, PROGRAM_URL, ORCHESTRA_URL, apply)
from scripts.auto_catalogue import official_identity_candidates, promote_new_works
from scripts.build_verified_catalog import MANIFEST, validate_auto_sources
from scripts.discover_season_indexes import CONFIG, eligible
from scripts.publish_catalog_v2 import REGISTRY, assemble
from scripts.publish_programs import assemble_programs, REVIEWED_WORKS
from scripts.publish_work_editorial import EDITORIAL, HISTORY, build_editorial

NOW = "2026-12-07T17:35:00+00:00"


class RovigoPublicReviewTests(unittest.TestCase):
    def setUp(self):
        self.read = lambda path: json.loads(path.read_text(encoding="utf-8"))
        self.doc = self.read(REVIEW)
        self.c, self.e = apply(self.doc, {"schema_version": 1, "candidates": []},
                               {"schema_version": 1, "evidence": []}, now=NOW)

    def test_exact_urls_and_replay(self):
        self.assertTrue(eligible(KEY, PIMPINONE_URL))
        self.assertTrue(eligible(KEY, PROGRAM_URL))
        self.assertFalse(eligible(KEY, PIMPINONE_URL + "?x=1"))
        # Rolling discovery accepts new slug paths only as candidates;
        # the historical replay below still binds exact reviewed identities.
        self.assertTrue(eligible(KEY, PIMPINONE_URL + "-other"))
        self.assertFalse(eligible(KEY, PIMPINONE_URL + "/other"))
        self.assertEqual(apply(self.doc, self.c, self.e, now="2027-01-01T00:00:00+00:00"),
                         (self.c, self.e))
        self.assertEqual(len(self.c["candidates"]), 2)
        self.assertEqual(len(self.e["evidence"]), 2)
        self.assertTrue(all(x["corroboration"]["official_event_page_retrieved"] is False
                            for x in self.e["evidence"]))

    def test_reject_modified_school_date_or_venue(self):
        for title, field, value in (
            ("Pimpinone", "actual_venue", "Teatro Sociale"),
            ("The Telephone / Trouble in Tahiti", "performance_dates", ["2026-12-11"]),
            ("The Telephone / Trouble in Tahiti", "performing_partner_schedule_url",
             "https://example.org/"),
        ):
            doc = copy.deepcopy(self.doc)
            next(x for x in doc["programmes"] if x["title"] == title)[field] = value
            with self.assertRaises(ValueError):
                apply(doc, self.c, self.e, now=NOW)

    def test_canonical_pimpinone_and_single_public_program(self):
        facts, registry = self.read(MANIFEST), self.read(REGISTRY)
        editorial, history = self.read(EDITORIAL), self.read(HISTORY)
        intelligence = official_identity_candidates(self.e, self.c, {"works": []})
        after, ids, urls, summaries, histories, report = promote_new_works(
            facts, registry, self.e, self.c, intelligence, editorial, [],
            today=date(2026, 12, 7), history=history, require_editorial=True)
        validate_auto_sources(urls)
        assemble(after, ids, approved_extra=set(urls))
        build_editorial(after, ids, summaries, approved_extra=set(urls), history=histories)
        products = [p for p in after["productions"] if p["source_url"] == PIMPINONE_URL]
        self.assertEqual(len(products), 1, report)
        p = products[0]
        self.assertEqual((p["title"], p["composer"], p["municipality"], p["venue"]),
                         ("Pimpinone", "Tomaso Albinoni", "Rovigo", "Teatro Sociale"))
        self.assertEqual(p["dates"], [["2026-11-26", "20:30"], ["2026-11-28", "18:00"]])
        self.assertNotIn("Rovigo|Ridotto del Teatro Sociale", ids["venues"])
        self.assertEqual(ids["stagings"][p["key"]]["venue_id"],
                         ids["venues"]["Rovigo|Teatro Sociale"]["id"])
        again, ids2, _, _, _, replay = promote_new_works(
            after, ids, self.e, self.c, intelligence, summaries, urls,
            today=date(2026, 12, 7), history=histories, require_editorial=True)
        self.assertEqual((again, ids2, replay["new_recite"]), (after, ids, 0))

        programs = assemble_programs(self.c, self.e, ids, after,
                                     self.read(CONFIG), self.read(REVIEWED_WORKS))
        program = next(p for p in programs["programs"] if p["source_url"] == PROGRAM_URL)
        self.assertEqual(program["schedule_source_url"], ORCHESTRA_URL)
        self.assertEqual(program["venue"], "Teatro Sociale")
        self.assertEqual(len(program["performances"]), 1)
        self.assertEqual(program["performances"][0]["starts_at"], "2026-12-13T16:00:00+01:00")
        self.assertEqual(len(program["components"]), 2)
        self.assertTrue(all(p.get("editorial") for p in program["components"]))
        self.assertFalse(any(p["source_url"] == PROGRAM_URL for p in after["productions"]))
        bad = copy.deepcopy(self.e)
        row = next(x for x in bad["evidence"] if x["source_url"] == PROGRAM_URL)
        row["event_facts"][0]["date"] = "2026-12-11"
        with self.assertRaises(ValueError):
            assemble_programs(self.c, bad, ids, after,
                              self.read(CONFIG), self.read(REVIEWED_WORKS))


if __name__ == "__main__":
    unittest.main()
