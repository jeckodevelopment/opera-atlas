"""Synthetic next-edition fixtures through discovery AND the real collector."""
import unittest
from datetime import date

from opera_atlas.controlled_fetch import FetchResult
from scripts.collect_candidate_details import collect
from scripts.discover_season_indexes import extract
from tests.test_vicenza_olimpico_opera import opera_page, INDEX as VICENZA_INDEX
from tests.test_sabbioneta_antica_opera import event, INDEX as SABBIONETA_INDEX

TITLE = "La città di vetro"
COMPOSER = "Ada Esempio"
VICENZA = "vicenza-olimpico-rolling-opera"
SABBIONETA = "sabbioneta-antica-rolling-opera"
V_URL = VICENZA_INDEX + "la-citta-di-vetro/"
S_URL = "https://sabbionetaoperafestival.it/evento/la-citta-di-vetro/"


def vicenza(**kwargs):
    return opera_page(**({"title": TITLE + " – Esempio",
                         "edition": "Vicenza in Lirica 2028",
                         "when": "Sabato 9 settembre | ore 20.30",
                         "composer": "Musica di <strong>Ada Esempio</strong>"}
                        | kwargs))


def sabbioneta(**kwargs):
    return event(**({"title": "“" + TITLE + "” di Ada Esempio",
                     "edition": "Sabbioneta chamber OPERA festival – Residenze 2028",
                     "when": "Sabato 9 settembre ore 20:30",
                     "text": "Opera lirica. Musica di Ada Esempio."}
                    | kwargs))


def collect_one(key, url, doc):
    queue = {"schema_version": 1, "candidates": [{
        "id": "future-synthetic-fixture", "source_key": key,
        "official_url": url, "status": "needs_review"}]}
    def fetch(db, *, source_id, url, network_enabled):
        return FetchResult(url, doc, "a"*64, len(doc))
    return collect(queue, {"schema_version": 1, "evidence": []},
                   network_enabled=True, fetcher=fetch, today=date(2028, 1, 1))


class FutureFestivalRepertoireTests(unittest.TestCase):
    def test_unknown_title_and_composer_traverse_discovery_and_collection(self):
        for key, index, url, doc, venue in (
            (VICENZA, VICENZA_INDEX, V_URL, vicenza(), "Teatro Olimpico"),
            (SABBIONETA, SABBIONETA_INDEX, S_URL, sabbioneta(), "Teatro all'Antica"),
        ):
            with self.subTest(key=key):
                urls = extract(key, index, f'<a href="{url}">{TITLE}</a>', 1)
                self.assertEqual(urls, [url])
                evidence, health = collect_one(key, url, doc)
                self.assertEqual(health[0]["outcome"], "facts_found", health)
                self.assertEqual(evidence["evidence"][0]["status"], "needs_editorial_review")
                self.assertEqual(evidence["evidence"][0]["event_facts"], [{
                    "event_title": TITLE, "composer": COMPOSER,
                    "venue": venue, "date": "2028-09-09",
                    "starts_at": "2028-09-09T20:30:00+02:00"}])

    def test_uncertain_genre_credit_or_other_venue_never_produces_facts(self):
        for key, url, doc in (
            (VICENZA, V_URL, vicenza(genre="concerto sinfonico")),
            (VICENZA, V_URL, vicenza(composer="Regia di Ada Esempio")),
            (VICENZA, V_URL, vicenza(composer="Musica di</p><p>Ada Esempio")),
            (VICENZA, V_URL, vicenza(composer="Musica di Ada Esempio. Musica di Bruno Prova.")),
            (VICENZA, V_URL, vicenza(venue="Chiesa di San Marco")),
            (SABBIONETA, S_URL, sabbioneta(text="Concerto con pianoforte")),
            (SABBIONETA, S_URL, sabbioneta(text="Opera lirica. Musica di Bruno Prova.")),
            (SABBIONETA, S_URL, sabbioneta(venue="Chiesa di San Marco")),
        ):
            with self.subTest(key=key, doc=doc):
                evidence, health = collect_one(key, url, doc)
                self.assertNotEqual(health[0]["outcome"], "facts_found", health)
                self.assertFalse(any(x.get("event_facts") for x in evidence["evidence"]))

    def test_title_ending_in_personal_name_is_not_mistaken_for_composer(self):
        from opera_atlas.sabbioneta_antica_opera import parse_detail
        title = "La morte di Maria Stuarda"
        result = parse_detail(sabbioneta(title=title), url=S_URL)
        self.assertEqual(result[:2], (title, COMPOSER))


if __name__ == "__main__":
    unittest.main()
