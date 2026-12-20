"""Regression coverage for the reviewed Cilea mixed-genre programme."""
import json
import unittest

from scripts.discover_season_indexes import ROOT, classify, excluded_nonopera
from opera_atlas.cilea_opera import KEY, index


class CileaReviewedProgrammeTests(unittest.TestCase):
    def test_reviewed_nonopera_does_not_reenter_queue(self):
        decisions = json.loads((ROOT / "data/reviewed-non-opera-candidates.json").read_text())["decisions"]
        rows = [r for r in decisions if r["source_key"] == KEY]
        self.assertGreaterEqual(len(rows), 10)
        for row in rows:
            with self.subTest(url=row["source_url"]):
                self.assertTrue(excluded_nonopera(KEY, row["source_url"]))
                self.assertEqual(classify(KEY, row["source_url"], set()), "excluded_nonopera")

    def test_opera_and_unknown_future_pages_remain_eligible(self):
        for slug in ("pagliacci", "tosca", "nuova-opera-futura"):
            url = f"https://www.catonateatro.it/spettacolo/{slug}/"
            with self.subTest(url=url):
                self.assertFalse(excluded_nonopera(KEY, url))
                self.assertEqual(classify(KEY, url, set()), "needs_review")

    def test_index_filters_only_reviewed_pages(self):
        base = "https://www.catonateatro.it"
        html = '<a href="/spettacolo/gloria-il-musical/">Gloria</a><a href="/spettacolo/tosca/">Tosca</a>'
        self.assertEqual(index(html, base + "/edizione/teatro-cilea-2027/", {}),
                         [base + "/spettacolo/tosca/"])


if __name__ == "__main__":
    unittest.main()
