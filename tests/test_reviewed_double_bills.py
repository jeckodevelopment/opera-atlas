"""The four reviewed legacy double bills keep every original identity."""
import copy
import json
import unittest
from scripts.build_verified_catalog import MANIFEST
from scripts.publish_catalog_v2 import REGISTRY, assemble
from scripts.reviewed_double_bills import CASES, PARTS, parts_for, migrate, programs, retired_entries, reviewed_slot, is_migrated


class ReviewedDoubleBillsTests(unittest.TestCase):
    def setUp(self):
        self.facts = json.loads(MANIFEST.read_text(encoding="utf-8"))
        self.ids = json.loads(REGISTRY.read_text(encoding="utf-8"))

    def test_exact_migration_and_replay(self):
        facts, ids, removed = migrate(self.facts, self.ids)
        self.assertIn(removed, (0, 30))
        self.assertEqual(len(facts["productions"]), len(self.facts["productions"])-(8 if removed else 0))
        self.assertEqual(len(ids["performances"]), len(self.ids["performances"])-removed)
        self.assertEqual({v["id"] for v in ids["works"].values()} | {v["id"] for v in ids.get("reserved_works", {}).values()},
                         {v["id"] for v in self.ids["works"].values()} | {v["id"] for v in self.ids.get("reserved_works", {}).values()})
        self.assertEqual(ids["venues"], self.ids["venues"])
        assemble(facts, ids)
        bills = programs(ids, facts)
        self.assertEqual({p["municipality"]:len(p["performances"]) for p in bills if p["municipality"] != "Pinerolo"},
                         {"Torino":9,"Como":2,"Cremona":2,"Pavia":2})
        aliases = [alias for p in bills for r in p["performances"] for alias in r["legacy_performance_ids"]]
        self.assertEqual(len(set(aliases)), 34)
        for case in CASES:
            self.assertTrue(is_migrated(ids, case))
            stages, recite = retired_entries(case)
            for key, value in stages.items():
                self.assertEqual(ids["retired_stagings"][key], value)
            for key, value in recite.items():
                self.assertEqual(ids["retired_performances"][key], value)
            for title, composer, _ in parts_for(case):
                for day, hour in case[-1]:
                    self.assertEqual(reviewed_slot(ids, case[1], case[2], title, composer, day), hour)
                self.assertIsNone(reviewed_slot(ids, case[1], case[2], title, composer, "2028-01-01"))
                self.assertIsNone(reviewed_slot(ids, "Altro comune", case[2], title, composer, case[-1][0][0]))
        self.assertEqual(migrate(facts, ids), (facts, ids, 0))

    def test_fail_closed_on_corrupt_tombstone(self):
        facts, ids, _ = migrate(self.facts, self.ids)
        bad = copy.deepcopy(ids)
        key = next(iter(retired_entries(CASES[0])[1]))
        bad["retired_performances"][key]["canonical_id"] = "wrong"
        with self.assertRaises(ValueError):
            migrate(facts, bad)

    def test_no_recreation_from_calendar_candidate(self):
        from scripts.auto_catalogue import promote_calendar
        from datetime import date
        facts, ids, _ = migrate(self.facts, self.ids)
        rows = [{"title":t, "composer":c, "city":case[1], "venue":case[2], "date":day, "time":None}
                for case in CASES[1:] for t,c,_ in parts_for(case) for day,_ in case[-1]]
        after, next_ids, report = promote_calendar(facts, ids, {"sources":[{
            "key":"opera-lombardia-calendar-2026-27", "outcome":"review_required", "candidates":rows}]},
            today=date(2026,12,7))
        self.assertEqual((after,next_ids,report["new_recite"]), (facts,ids,0))


if __name__ == "__main__":
    unittest.main()
