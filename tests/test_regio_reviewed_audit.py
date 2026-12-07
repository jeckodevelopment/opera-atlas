"""Exact official Regio schedule review, independent of the catalog snapshot."""
import json
import unittest

from scripts.build_verified_catalog import MANIFEST, ROOT, approved_historical_h1, build
from scripts.publish_catalog_v2 import REGISTRY, assemble
from scripts.recite_coverage import REGIO_REVIEW, detect, regio_review_observations
from scripts.publish_programs import OUTPUT as PROGRAMS

class RegioReviewedAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        read = lambda p: json.loads(p.read_text(encoding="utf-8"))
        cls.facts = read(MANIFEST)
        cls.registry = read(REGISTRY)
        cls.programs = read(PROGRAMS)
        cls.review = read(REGIO_REVIEW)
        cls.historical = read(ROOT / "data/historical-2026-official-evidence.json")
        cls.observations = regio_review_observations(cls.review, cls.historical)

    def test_exact_ordinary_and_public_ticketed_historical_slots(self):
        graph = assemble(self.facts, self.registry)
        approved = approved_historical_h1()
        historic = [p for p in self.facts["productions"]
                    if p["municipality"] == "Torino" and p["source_url"] in approved]
        self.assertEqual(len(historic), 5)
        self.assertEqual(sum(len(p["dates"]) for p in historic), 38)
        tosca = next(p for p in historic if p["title"] == "Tosca")
        self.assertEqual(tosca["key"], "historical-2026h1-torino-tosca")
        self.assertEqual(len(tosca["dates"]), 9)
        self.assertEqual(self.registry["stagings"][tosca["key"]]["work_id"], "oa-w-000022")
        self.assertEqual(len({x["id"] for x in graph["performances"]}), len(graph["performances"]))
        preview = [r for r in self.historical["records"] if r.get("city") == "Torino"]
        self.assertEqual(sum(len(r["public_ticketed_previews"]) for r in preview), 5)
        self.assertTrue(all(r["public_ticketed_previews"][0]["audience"] == "under_30" for r in preview))

    def test_all_102_reviewed_slots_match_exact_catalog_dates(self):
        result = detect(self.facts, {"evidence": self.observations}, self.programs, registry=self.registry)
        row = next(r for r in result["venues"] if r["venue_key"] == "oa-v-000001")
        self.assertEqual(row["independent_observations"], 102)
        self.assertEqual(row["missing"], 0)
        self.assertEqual(row["published"], 102)
        self.assertIn("reviewed_schedule", row["source_evidence"])
        events = build(self.facts)["performances"]
        carmen = next(r for r in events if r["id"] == "curated:regio-carmen-2027:2027-05-25")
        self.assertEqual(carmen["starts_at"], "2027-05-25T15:00:00+02:00")
        self.assertEqual(self.registry["performances"]["regio-carmen-2027|2027-05-25"]["id"], "oa-r-000071")

    def test_review_exposes_missing_date_not_false_complete(self):
        import copy
        changed = copy.deepcopy(self.facts)
        product = next(p for p in changed["productions"] if p["key"] == "regio-carmen-2027")
        product["dates"] = [d for d in product["dates"] if d[0] != "2027-05-25"]
        result = detect(changed, {"evidence": self.observations}, self.programs, registry=self.registry)
        row = next(r for r in result["venues"] if r["venue_key"] == "oa-v-000001")
        self.assertEqual((row["published"], row["found"], row["missing"]), (101, 102, 1))

if __name__ == "__main__":
    unittest.main()
