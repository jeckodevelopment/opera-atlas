"""Reviewed official anchors reach the published catalogue without duplicate tickets."""
import json
import unittest
from datetime import date

from opera_atlas.trieste_detail_parser import parse_detail
from opera_atlas.national_detail_parser import parse_national_showtimes
from scripts.build_verified_catalog import ROOT, reviewed_2027_reconciliation
from scripts.collect_maggio_calendar import months_from, parse_month


class CalendarReconciliationTests(unittest.TestCase):
    def test_exact_verified_performances_and_exclusions(self):
        def read(p):
            return json.loads((ROOT / "public/catalog/v2" / p).read_text())
        m = read("manifest.json")
        tables = {k: read(v["path"])[k] for k, v in m["files"].items()}
        stages = {v["id"]: v for v in tables["stagings"]}
        works = {v["id"]: v for v in tables["works"]}
        venues = {v["id"]: v for v in tables["venues"]}
        public = [(stages[p["staging_id"]]["source_url"],
                   works[stages[p["staging_id"]]["work_id"]]["title"],
                   venues[stages[p["staging_id"]]["venue_id"]]["name"],
                   p["local_date"], p["starts_at"][11:16] if p["starts_at"] else None)
                  for p in tables["performances"]]
        expected = [(v["source_url"], v["title"], v["venue"], day, clock)
                    for v in reviewed_2027_reconciliation().values()
                    for day, clock in v["dates"]]
        self.assertEqual(len(expected), 36)
        for row in expected:
            self.assertEqual(public.count(row), 1, row)
        self.assertFalse(any(r[2] == "Teatro Nuovo Giovanni da Udine"
                             and r[3] in ("2027-02-26", "2027-05-21") for r in public))

    def test_triestes_compact_clock(self):
        html = "<h1>Aida</h1><p>Musica di Giuseppe Verdi</p><p>Altre info</p><p>Domenica 9 maggio 2027 ore16.00</p>"
        url = "https://www.teatroverdi-trieste.com/it/spettacoli/aida/"
        self.assertEqual(parse_detail(html, url=url)[-1], [("2027-05-09", "16:00")])

    def test_parmas_ticket_information_is_not_a_rehearsal_label(self):
        html = ("<h1>Boris Godunov</h1><p>30 gen 2027</p><p>Musica Modest Petrovič Musorgskij</p>"
                "<p>sab 30 gen 17:00 TURNO C</p>"
                "<p>Biglietti per la prova aperta disponibili da sabato 16 gennaio</p>")
        url = "https://teatroregioparma.it/spettacolo/boris-godunov/"
        self.assertEqual(parse_national_showtimes(
            html, source_key="parma-opera-2027", url=url, title="Boris Godunov",
            composer="Modest Petrovič Musorgskij"), [("2027-01-30", "17:00")])

    def test_cavea_is_the_maggio_and_current_plus_next_twelve_months_are_scanned(self):
        html = ('<a href="/events/tosca-in-forma-di-concerto-cavea">Opera 22 July Thursday 21:00 '
                'Cavea del Teatro del Maggio Tosca Giacomo Puccini</a>')
        url = "https://www.maggiofiorentino.com/calendario/2027/07/opera"
        registry = {"works": {"tosca": {"title": "Tosca", "composer": "Giacomo Puccini"}}}
        rows = parse_month(html, url=url, registry=registry, today=date(2026, 12, 8))
        self.assertEqual([(r["date"], r["venue"]) for r in rows],
                         [("2027-07-22", "Teatro del Maggio Musicale Fiorentino")])
        self.assertTrue(months_from(date(2026, 12, 8), count=13)[-1].endswith("/2027/12/opera"))
