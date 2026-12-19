import unittest
from opera_atlas.rho_lirica import URL, VENUE, parse
from scripts.discover_season_indexes import eligible, extract


class RhoTests(unittest.TestCase):
    def test_calendar_and_exclusion(self):
        html = ("Teatro Civico Roberto de Silva "
                "28 NOV 2026 ore 20,30 29 NOV 2026 ore 15,30 "
                "La bohème Opera in quattro quadri Musica di Giacomo Puccini una produzione "
                "11 DIC 2026 ore 20,30 13 DIC 2026 ore 15,30 "
                "La traviata Opera in tre atti Musica di Giuseppe Verdi")
        works = {"b": {"title": "La bohème", "composer": "Giacomo Puccini"},
                 "t": {"title": "La traviata", "composer": "Giuseppe Verdi"}}
        rows = parse(html, URL, works)
        self.assertEqual(len(rows), 4)
        self.assertEqual(rows[0][2:], (VENUE, "2026-11-28", "20:30"))
        self.assertEqual(rows[-1][3:], ("2026-12-13", "15:30"))
        self.assertEqual(parse(html.replace("Opera in tre atti", "Concerto"), URL, works)[-1][0], "La bohème")
        self.assertFalse(eligible("rho-rolling-opera", "https://example.org/"))
        self.assertEqual(extract("rho-rolling-opera", URL, html, 1), [URL])
        with self.assertRaises(ValueError):
            parse(html, "https://example.org/", works)


if __name__ == "__main__":
    unittest.main()
