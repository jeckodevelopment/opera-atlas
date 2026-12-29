"""New repertoire and explicit future recital years through the real collector."""
import unittest
from datetime import date

from opera_atlas.controlled_fetch import FetchResult
from scripts.collect_candidate_details import collect
from tests import (test_piacenza_opera_source as piacenza,
                   test_reggio_valli_source as reggio,
                   test_lucca_opera_source as lucca,
                   test_catania_source_connector as catania,
                   test_trieste_source_connector as trieste)


TITLE = "La città di vetro"
COMPOSER = "Ada Esempio"


def fixture_collect(key, url, html):
    queue = {"schema_version": 1, "candidates": [{
        "id": "future-season-fixture", "source_key": key,
        "official_url": url, "status": "needs_review"}]}
    def fetch(db, *, source_id, url, network_enabled):
        return FetchResult(url, html, "a"*64, len(html))
    return collect(queue, {"schema_version": 1, "evidence": []},
                   network_enabled=True, fetcher=fetch, today=date(2028, 1, 1))


class ExplicitFutureSeasonTests(unittest.TestCase):
    def fixtures(self):
        yield (piacenza.KEY, piacenza.DETAIL.replace("siberia", "la-citta-di-vetro"),
               piacenza.page(credit=COMPOSER.upper(), dates=[
                   ("Sabato 18 Novembre 2028Ore 20:00", "Acquista Biglietto")])
               .replace("Siberia", TITLE))
        yield (reggio.KEY, reggio.DETAIL.replace("macbeth-2", "la-citta-di-vetro"),
               reggio.page(credit=COMPOSER, tickets=[
                   ("18/11/2028", "20:00", "da € 35,00")]).replace("Macbeth", TITLE))
        yield (lucca.KEY, lucca.DETAIL.replace("2026-2027", "2028-2029")
               .replace("il-barbiere-di-siviglia", "la-citta-di-vetro"),
               lucca.page(credit=COMPOSER.upper(), dates="Il 18 novembre 2028 Ore 20:00")
               .replace("Il barbiere di Siviglia", TITLE))
        yield (catania.KEY, catania.DETAIL.replace("carmen-2026", "la-citta-di-vetro"),
               catania.page(title=TITLE, composer=COMPOSER,
                            recite=[("Sabato", "18", "20.00", "A")])
               .replace("febbraio 2027", "novembre 2028")
               .replace("Feb 14 - 21 2027", "Nov 18 2028"))
        yield (trieste.SOURCE_KEY, trieste.DETAIL_URL.replace("lohengrin", "la-citta-di-vetro"),
               trieste.DETAIL.replace("Lohengrin", TITLE)
               .replace("Richard Wagner", COMPOSER)
               .replace("novembre 2026", "novembre 2028")
               .replace("2026-27", "2028-29"))

    def test_explicit_2028_recitals_reach_editorial_review(self):
        for key, url, html in self.fixtures():
            with self.subTest(key=key):
                evidence, health = fixture_collect(key, url, html)
                self.assertEqual(health[0]["outcome"], "facts_found", health)
                row = evidence["evidence"][0]
                self.assertEqual(row["status"], "needs_editorial_review")
                self.assertTrue(row["event_facts"])
                for fact in row["event_facts"]:
                    self.assertEqual(fact["event_title"], TITLE)
                    self.assertEqual(fact["composer"].casefold(), COMPOSER.casefold())
                    self.assertTrue(fact["date"].startswith("2028-"))

    def test_single_new_opera_is_discovered_before_full_next_season(self):
        import json
        from scripts.discover_season_indexes import CONFIG, _probe_future_season
        from scripts.rollover_season_indexes import next_index
        config = json.loads(CONFIG.read_text())
        for key, url, html in list(self.fixtures())[:3]:
            if key == reggio.KEY:
                continue
            with self.subTest(key=key):
                source = next(x for x in config["sources"] if x["key"] == key)
                # The actual configured 2026/27 season discovers 2027/28.
                index = next_index(source, today=date(2027, 1, 1), allow_early=True)
                if key == lucca.KEY:
                    url = url.replace("2028-2029", "2027-2028")
                index_html = f'<h2>Opera</h2><a href="{url}">{TITLE}</a>'
                def fetch(db, *, source_id, url, network_enabled):
                    body = index_html if url == index else html
                    return FetchResult(url, body, "a"*64, len(body))
                links, health = _probe_future_season(source, None, 1, fetch, enabled=True)
                self.assertEqual(links, [url])
                self.assertTrue(health["next_season_partial_index"])
                self.assertEqual(health["next_season_status"], "verified")

    def test_lucca_dates_must_belong_to_url_season(self):
        with self.assertRaisesRegex(ValueError, "outside approved Lucca season"):
            lucca.parse_detail(lucca.page(dates="Il 18 novembre 2028 Ore 20:00"),
                               url=lucca.DETAIL)

    def test_catania_archival_composer_cannot_be_reused_in_future(self):
        doc = catania.page(title="Nabucco", composer="",
                           recite=[("Sabato", "18", "20.00", "A")])
        doc = doc.replace("febbraio 2027", "novembre 2028")
        with self.assertRaisesRegex(ValueError, "archival composer evidence"):
            catania.parse_detail(doc, url="https://www.teatromassimobellini.it/eventi/nabucco/")

if __name__ == "__main__":
    unittest.main()
