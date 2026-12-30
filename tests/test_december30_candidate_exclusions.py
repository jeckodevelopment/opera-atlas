"""Two reviewed non-opera events must reconcile without excluding future operas."""
import unittest
from scripts.discover_season_indexes import excluded_nonopera, classify
from scripts.reconcile_published_candidates import reconcile


class CandidateExclusionTests(unittest.TestCase):
    def test_exclude_the_exact_two_reviewed_events(self):
        targets = (
            ("oa-index-a4b540e642931fc5c877", "cosenza-inprimafila-rolling-opera", "https://www.inprimafila.net/index.php/eventi/il-grinch-cosenza"),
            ("oa-index-ab2ee5eb33efeaeec5c8", "parma-opera-2027", "https://teatroregioparma.it/spettacolo/opera-e-potere/"),
        )
        for candidate_id, key, url in targets:
            with self.subTest(key=key):
                self.assertTrue(excluded_nonopera(key, url))
                self.assertEqual(classify(key, url, set()), "excluded_nonopera")
                self.assertFalse(excluded_nonopera(key, url + "-nuova-opera"))
        rows = [{"id": i, "source_key": key, "official_url": url, "status": "needs_review"} for i, key, url in targets]
        got, health = reconcile({"schema_version": 1, "candidates": rows}, set())
        self.assertEqual([r["status"] for r in got["candidates"]], ["excluded_nonopera"] * 2)
        self.assertEqual(len(health["changes"]), 2)
