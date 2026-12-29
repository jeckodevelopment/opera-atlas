"""Remaining annual and rolling sources: a future, previously unseen opera."""
import unittest
from tests.test_explicit_future_season_details import fixture_collect
from tests import (test_trapani_luglio_opera as trapani,
                   test_martina_valle_itria as martina,
                   test_napoli_san_carlo as napoli,
                   test_lecce_politeama_source as lecce)

TITLE = "La città di vetro"
AUTHOR = "Elena Bianchi"

class RemainingFutureRepertoire(unittest.TestCase):
    def assert_collected(self, key, url, html, days):
        evidence, health = fixture_collect(key, url, html)
        self.assertEqual(health[0]["outcome"], "facts_found", health)
        rows = evidence["evidence"][0]["event_facts"]
        self.assertEqual([x["date"] for x in rows], days)
        self.assertTrue(all(x["event_title"].casefold() == TITLE.casefold()
                            and x["composer"] == AUTHOR and x["starts_at"] for x in rows), rows)

    def test_trapani_new_repertoire(self):
        self.assert_collected(trapani.KEY, trapani.NABUCCO.replace("2026", "2028").replace("nabucco", "citta-di-vetro"),
                              trapani.page(title=TITLE, composer=AUTHOR, year="2028"),
                              ["2028-07-12", "2028-07-14"])

    def test_martina_new_repertoire(self):
        self.assert_collected(martina.KEY, martina.CARMEN.replace("2026","2028").replace("carmen","citta-di-vetro"),
                              martina.page(title=TITLE, composer=AUTHOR, year=2028),
                              ["2028-07-25", "2028-07-28", "2028-07-31"])

    def test_napoli_new_repertoire(self):
        self.assert_collected(napoli.KEY, napoli.WORK.replace("luisa-miller", "citta-di-vetro"),
                              napoli.page(title=TITLE,composer=AUTHOR,when="02/12/2028 ore 20:00"),
                              ["2028-12-02"])

    def test_lecce_new_repertoire(self):
        html=(f"<p>Orario Spettacoli » 12/11/2028 - 20:45 » 14/11/2028 - 18:00</p>"
              f"<p>{TITLE} di {AUTHOR} dal 12/11/2028 al 14/11/2028 - Stagione Lirica</p>"
              f"<p>TEATRO POLITEAMA GRECO DI LECCE Stagione Lirica di tradizione 2028 {TITLE} di {AUTHOR}</p>"
              "<p>12 novembre ore 20.45 (Turno A) 14 novembre ore 18.00 (Turno B)</p><h2>PREZZI</h2>")
        self.assert_collected("lecce-politeama-opera-2026",lecce.DETAIL(2051),html,
                              ["2028-11-12","2028-11-14"])

    def test_spoleto_new_repertoire(self):
        html=(f"<h2>{TITLE}</h2><p>musica di {AUTHOR}</p><p>Opera lirica</p>"
              "<p>SPOLETO Teatro Nuovo</p><p>venerdì 3 marzo, ore 20.00</p>")
        self.assert_collected("spoleto-tls-lirica-2026","https://www.tls-belli.it/stagione-lirica-2028/",
                              html,["2028-03-03"])

if __name__ == "__main__":
    unittest.main()
