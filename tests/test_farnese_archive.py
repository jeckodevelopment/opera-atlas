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

class VenueResolutionTests(unittest.TestCase):
    def test_explicit_physical_venues(self):
        from scripts.auto_catalogue import verified_venue
        registry = {"venues": {}}
        for source, city, venue in (
            ("camogli-spazio-musica-rolling", "Camogli", "Teatro Sociale di Camogli"),
            ("festival-verdi-rolling", "Parma", "Teatro Farnese"),
            ("opera-roma-season-2026-27", "Roma", "Terme di Caracalla"),
        ):
            self.assertEqual(verified_venue(source, [{"venue": venue}], registry),
                             (city, venue, None))
        self.assertIsNone(verified_venue("festival-verdi-rolling",
                                        [{"venue": "Teatro sconosciuto"}], registry))

if __name__ == "__main__":
    unittest.main()
