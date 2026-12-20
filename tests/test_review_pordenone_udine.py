import unittest
from scripts.review_pordenone_udine import (
    PORDENONE, REDUCTION_KEY, REDUCTION_URL, reviewed_evidence, exclude_reduction)


class ReviewedDatesTests(unittest.TestCase):
    def test_only_exact_pordenone_candidates_are_replaced(self):
        url = next(iter(PORDENONE))
        candidates = {"candidates": [{"id": "test", "source_key": "pordenone-verdi-rolling",
                                      "official_url": url, "status": "needs_review"}]}
        result = reviewed_evidence({"evidence": []}, candidates)
        self.assertEqual(len(result["evidence"]), 1)
        self.assertEqual(result["evidence"][0]["event_facts"][0]["date"], PORDENONE[url][2])

    def test_reduction_is_retired_once(self):
        facts = {"productions": [{"key": REDUCTION_KEY, "source_url": REDUCTION_URL,
                                  "dates": [["2026-11-14", "20:30"]]}]}
        registry = {"stagings": {REDUCTION_KEY: {"id": "oa-s-000349",
                    "work_id": "oa-w-000038", "venue_id": "oa-v-000070"}},
                    "performances": {REDUCTION_KEY + "|2026-11-14": {
                        "id": "oa-r-001359", "staging_id": "oa-s-000349"}}}
        f, r, count = exclude_reduction(facts, registry)
        self.assertEqual(count, 1)
        self.assertFalse(f["productions"])
        self.assertIn("oa-r-001359", r["retired_performances"])
        self.assertEqual(exclude_reduction(f, r)[2], 0)
        self.assertEqual(len(facts["productions"]), 1)


if __name__ == "__main__":
    unittest.main()
