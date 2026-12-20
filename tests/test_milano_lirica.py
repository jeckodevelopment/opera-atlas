import unittest

from opera_atlas.milano_lirica import (
    SOURCES, eligible_detail, extract_index, parse_detail, parse_gregorianum,
)


class MilanoLiricaTests(unittest.TestCase):
    def test_pime_reductions_and_selections_never_enter_catalog(self):
        key = "pime-milano-rolling-opera"
        url = "https://teatropime.it/spettacolo/rigoletto"
        url += "/"
        html = ("<h1>Rigoletto</h1><p>Riduzione con musica dal vivo. "
                "Opera in tre atti. Musica di Giuseppe Verdi</p>"
                "<p>21 Febbraio 2027 - 17:00 Teatro PIME</p>")
        with self.assertRaises(ValueError):
            parse_detail(key, url, html)
        self.assertFalse(eligible_detail(key, "https://evil.example/spettacolo/rigoletto/"))
        self.assertFalse(eligible_detail(key, url + "?x=1"))

    def test_full_opera_requires_explicit_date_credit_and_venue(self):
        key = "pime-milano-rolling-opera"
        url = "https://teatropime.it/spettacolo/rigoletto/"
        html = ("<h1>Rigoletto</h1><p>Opera in tre atti. "
                "Musica di Giuseppe Verdi</p>"
                "<p>21 Febbraio 2027 - 17:00 Teatro PIME</p>")
        title, composer, venue, dates = parse_detail(key, url, html)
        self.assertEqual((title, composer, venue), ("Rigoletto", "Giuseppe Verdi", "Teatro PIME"))
        self.assertEqual(dates, [("2027-02-21", "17:00")])
        with self.assertRaises(ValueError):
            parse_detail(key, url, html.replace("17:00", ""))
        with self.assertRaises(ValueError):
            parse_detail(key, url, html.replace("Opera in tre atti", "Selezione in forma scenica"))

    def test_gaber_selection_and_musical_rejected(self):
        key = "lirico-gaber-milano-rolling-opera"
        url = "https://teatroliricogiorgiogaber.it/produzione/lelisir-damore/"
        html = ("<h1>L’elisir d’amore</h1><p>Selezione in forma scenica. "
                "Opera lirica. Musica di Gaetano Donizetti</p>"
                "<p>19 Settembre 2026 17:30 Teatro Lirico Giorgio Gaber</p>")
        with self.assertRaises(ValueError):
            parse_detail(key, url, html)
        with self.assertRaises(ValueError):
            parse_detail(key, url, html.replace("Selezione in forma scenica", "Opera musical"))

    def test_gregorianum_requires_reviewed_full_work(self):
        html = ("<p>Teatro Gregorianum</p>"
                "<p>25/10/2026 ore 16:00 - 19:00: “Il barbiere di Siviglia” di Gioachino Rossini, opera</p>"
                "<p>22/11/2026 ore 16:00 - 19:00: “Tosca” di Giacomo Puccini, opera</p>")
        rows = parse_gregorianum(html)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0], ("Il barbiere di Siviglia", "Gioachino Rossini",
                                   "Teatro Gregorianum", "2026-10-25", "16:00"))

    def test_pime_official_links_without_trailing_slash(self):
        key = "pime-milano-rolling-opera"
        index = SOURCES[key]["index"]
        url = "https://teatropime.it/spettacolo/rigoletto"
        self.assertTrue(eligible_detail(key, url))
        self.assertEqual(extract_index(key, '<a href="/spettacolo/rigoletto">Rigoletto</a>', url=index), [url])
        with self.assertRaises(ValueError):
            parse_detail(key, url, "<h1>Rigoletto</h1><p>Riduzione. Musica di Giuseppe Verdi</p>")

    def test_index_origin_and_paths(self):
        key = "pime-milano-rolling-opera"
        index = SOURCES[key]["index"]
        html = '<a href="/spettacolo/rigoletto/">Rigoletto</a><a href="https://evil.example/">x</a>'
        self.assertEqual(extract_index(key, html, url=index),
                         ["https://teatropime.it/spettacolo/rigoletto/"])
        with self.assertRaises(ValueError):
            extract_index(key, html, url="https://evil.example/")


if __name__ == "__main__":
    unittest.main()
