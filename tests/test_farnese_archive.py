import unittest
from opera_atlas.festival_verdi_future import FARNESE_ARCHIVE, parse_farnese_archive, parse_detail

class FarneseArchiveTests(unittest.TestCase):
    def test_exact_official_production(self):
        html = ("<h1>ZENOBIA REGINA</h1><p>15 ott 2026</p>"
                "<p>Musica Lucia Ronchetti</p><p>Teatro musicale</p>"
                "<p>Teatro Farnese</p><p>gio 15 ott 21:00</p>")
        rows = parse_detail(html, url=FARNESE_ARCHIVE, year=2027, registry={})
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["venue"], "Teatro Farnese")
        self.assertEqual(rows[0]["date"], "2026-10-15")
        with self.assertRaises(ValueError):
            parse_farnese_archive(html.replace("Teatro Farnese", "Teatro Regio di Parma"), registry={})

if __name__ == "__main__":
    unittest.main()
