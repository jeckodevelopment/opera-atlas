import json
import unittest

from opera_atlas.rete_lirica_marche import (
    INDEX_URL, ROLLING_KEYS, eligible_detail, extract_index, parse_rolling_detail)
from scripts.discover_season_indexes import classify, eligible, validate_config
from scripts.collect_candidate_details import parse_known_opera_detail
from scripts.publish_catalog_v2 import ROOT


class MarcheRollingTests(unittest.TestCase):
    def test_homepage_discovers_new_titles_and_ignores_news_and_archive(self):
        html = ('<a href="/new-opera/">Maggiori dettagli</a>'
                '<a href="/new-opera/">Maggiori dettagli</a>'
                '<a href="/news/">News</a>'
                '<a href="https://other.example/x/">Maggiori dettagli</a>')
        self.assertEqual(extract_index(html, url=INDEX_URL, min_links=1),
                         [INDEX_URL + "new-opera/"])
        for key in ROLLING_KEYS:
            self.assertTrue(eligible(key, INDEX_URL + "new-opera/"))
            self.assertEqual(classify(key, INDEX_URL + "new-opera/",
                                      {INDEX_URL + "new-opera/"}), "needs_review")
        self.assertFalse(eligible_detail("https://example.org/new-opera/"))

    def test_unseen_work_public_dates_only_and_correct_city(self):
        html = """<h1>Opera nuova</h1><p>di Maria Rossi</p>
        <p>Fano</p><p>Teatro della Fortuna</p>
        <p>anteprima giovani giovedì 3/3/2028 ore 17.00</p>
        <p>recita 5/3/2028 ore 20.30</p><p>recita 7/3/2028 ore 16.00</p>
        <p>Fermo</p><p>Teatro dell’Aquila</p><p>recita 9/3/2028 ore 20.30</p>
        <h2>Cast</h2><p>Dramma lirico</p>"""
        url = INDEX_URL + "opera-nuova/"
        rows = parse_known_opera_detail("rete-marche-rolling-fano", url, html, {})
        self.assertEqual([x["date"] for x in rows], ["2028-03-05", "2028-03-07"])
        self.assertTrue(all(x["event_title"] == "Opera nuova" and
                            x["composer"] == "Maria Rossi" for x in rows))
        self.assertEqual(parse_rolling_detail(html, url, "rete-marche-rolling-ascoli"), [])

    def test_nonopera_and_cancellation_are_not_published(self):
        html = """<h1>Concerto</h1><p>di Maria Rossi</p><p>Fano</p>
        <p>Teatro della Fortuna</p><p>5/3/2028 ore 20.30</p><h2>Cast</h2><p>Concerto sinfonico</p>"""
        with self.assertRaises(ValueError):
            parse_rolling_detail(html, INDEX_URL + "concerto/", "rete-marche-rolling-fano")
        with self.assertRaises(ValueError):
            parse_rolling_detail(html.replace("Concerto sinfonico","Dramma lirico")
                                 .replace("5/3/2028", "annullato 5/3/2028"),
                                 INDEX_URL + "concerto/", "rete-marche-rolling-fano")

    def test_all_rolling_sources_are_configured(self):
        config = json.loads((ROOT / "data/season-index-config.json").read_text())
        sources = {x["key"]: x for x in validate_config(config)}
        self.assertTrue(all(sources[key]["url"] == INDEX_URL for key in ROLLING_KEYS))
