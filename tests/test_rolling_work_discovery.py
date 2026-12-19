"""New titles must be discovered from credited production pages."""
import unittest

from opera_atlas import taormina_multi_source as taormina
from opera_atlas import cosenza_inprimafila_opera as cosenza
from opera_atlas import regio_rolling_opera as regio
from scripts.collect_candidate_details import parse_source_credited_opera_detail
from scripts.discover_season_indexes import eligible, extract


class RollingWorkDiscovery(unittest.TestCase):
    def test_taormina_unlisted_title(self):
        key="taormina-arte-rolling-opera"
        url="https://festivaltaorminarte.it/evento/il-re-di-lahore/"
        html=("<h1>Il re di Lahore</h1><p>Opera lirica</p>"
              "<p>Musica di Jules Massenet</p><p>Teatro Antico di Taormina</p>"
              "<p>8 agosto 2028 ore 21:15</p>")
        self.assertEqual(taormina.parse_detail(key,html,url=url)[:2],
                         ("Il re di Lahore","Jules Massenet"))
        self.assertEqual(parse_source_credited_opera_detail(key,url,html)[0]["date"],
                         "2028-08-08")
        with self.assertRaises(ValueError):
            taormina.parse_detail(key,html.replace("Musica di Jules Massenet","Regia di Mario Rossi"),url=url)

    def test_cosenza_unlisted_title_and_season(self):
        url="https://www.inprimafila.net/index.php/eventi/il-re-di-lahore-cosenza"
        html=("<h1>Il re di Lahore - Cosenza</h1>"
              "<p>Sabato 19 Dicembre 2028 Ore 20.30</p>"
              "<p>Teatro A.Rendano - Cosenza</p><p>Il re di Lahore</p>"
              "<p>Musica di Jules Massenet</p><p>Opera lirica</p>"
              "<h3>Settori e Prezzi</h3>")
        self.assertEqual(cosenza.parse_detail(html,url=url)[:2],
                         ("Il re di Lahore","Jules Massenet"))
        summary=("<h1>Stagione lirica 2028</h1>"
                 "<p>Sabato 19 Dicembre 2028 Ore 20.30</p>"
                 "<p>Teatro A.Rendano - Cosenza</p><p>Il re di Lahore</p>"
                 "<p>Musica di Jules Massenet</p><p>Opera lirica</p>")
        self.assertEqual(cosenza.parse_season_summary(
            summary,url="https://www.inprimafila.net/index.php/eventi/stagione-lirica-2028-cosenza"
        )[0][:2],("Il re di Lahore","Jules Massenet"))
        with self.assertRaises(ValueError):
            cosenza.parse_detail(html.replace("Opera lirica","Balletto"),url=url)

    def test_regio_discovers_new_seasons_and_requires_explicit_facts(self):
        url="https://www.teatroregio.torino.it/opera-e-balletto-2028-2029/il-re-di-lahore"
        index=f'<a href="{url}">Nuova produzione</a><a href="https://example.org/">Altro</a>'
        self.assertEqual(extract(regio.KEY,regio.INDEX,index,1),[url])
        self.assertTrue(eligible(regio.KEY,url))
        html=("<h1>Il re di Lahore</h1><p>Musica di Jules Massenet</p>"
              "<p>Opera lirica in quattro atti</p><p>Teatro Regio di Torino</p>"
              "<h2>Calendario rappresentazioni</h2>"
              "<p>2028-12-19 20:30:00 Europe/Rome</p><h2>Argomento</h2>")
        self.assertEqual(regio.parse_detail(html,url=url),
                         ("Il re di Lahore","Jules Massenet","Teatro Regio di Torino",
                          [("2028-12-19","20:30")]))
        self.assertEqual(len(parse_source_credited_opera_detail(regio.KEY,url,html)),1)
        for invalid in (html.replace("Opera lirica in quattro atti","Balletto"),
                        html.replace("Musica di Jules Massenet","Regia di Mario Rossi"),
                        html.replace("Calendario rappresentazioni","Altro calendario")):
            with self.assertRaises(ValueError):
                regio.parse_detail(invalid,url=url)
        self.assertFalse(regio.eligible_detail(url.replace("www.teatroregio.torino.it","evil.example")))


if __name__ == "__main__":
    unittest.main()
