"""Editorial decisions for the PIME mixed programme."""
import json
import unittest

from scripts.discover_season_indexes import ROOT, classify, excluded_nonopera
from opera_atlas.milano_lirica import parse_detail

KEY = "pime-milano-rolling-opera"
BASE = "https://teatropime.it/spettacolo/"


class PimeEditorialTests(unittest.TestCase):
    def test_reviewed_pages_are_excluded(self):
        decisions = json.loads((ROOT / "data/reviewed-non-opera-candidates.json").read_text())["decisions"]
        rows = [r for r in decisions if r["source_key"] == KEY]
        self.assertGreaterEqual(len(rows), 13)
        for row in rows:
            with self.subTest(url=row["source_url"]):
                self.assertTrue(excluded_nonopera(KEY, row["source_url"]))
                self.assertEqual(classify(KEY, row["source_url"], set()), "excluded_nonopera")

    def test_reductions_rejected_but_future_full_opera_remains_eligible(self):
        for title in ("Don Giovanni", "Rigoletto"):
            url = BASE + title.lower().replace(" ", "-")
            self.assertEqual(classify(KEY, url, set()), "excluded_nonopera")
            with self.assertRaises(ValueError):
                parse_detail(KEY, url, f"<h1>{title}</h1><p>Opera Breve. Riduzione con musica dal vivo.</p>")
        url = BASE + "nuova-opera-futura"
        self.assertFalse(excluded_nonopera(KEY, url))
        html = ("<h1>Opera futura</h1><p>Opera in tre atti. Musica di Giuseppe Verdi</p>"
                "<p>21 Febbraio 2028 - 17:00 Teatro PIME</p>")
        self.assertEqual(parse_detail(KEY, url, html)[-1], [("2028-02-21", "17:00")])


if __name__ == "__main__":
    unittest.main()
