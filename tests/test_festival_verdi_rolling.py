"""Festival Verdi's official edition index is independent from the Teatro Regio season."""
import json
import unittest
from datetime import date
from pathlib import Path

from opera_atlas.festival_verdi_future import (
    edition_year, next_edition, eligible_detail, extract_index,
)
from scripts.discover_season_indexes import eligible, extract, validate_config
from scripts.rollover_season_indexes import next_index

ROOT = Path(__file__).resolve().parents[1]
INDEX = "https://teatroregioparma.it/categoria-spettacoli/edizione-27-festival-verdi/"
HTML = """<html><header><a href="/spettacolo/il-pipistrello/">IL PIPISTRELLO</a></header>
<h1>Festival Verdi</h1><p>Parma e Busseto 1-24 ottobre 2027</p>
<a href="/spettacolo/aroldo/">AROLDO</a>
<a href="/spettacolo/la-traviata/">LA TRAVIATA</a>
<a href="/spettacolo/stiffelio/">STIFFELIO</a>
<a href="/spettacolo/gala-verdiano/">GALA VERDIANO</a>
<a href="/spettacolo/nabucco-canto-del-mondo-mutilato/">NABUCCO CANTO DEL MONDO MUTILATO</a>
</html>"""


class FestivalVerdiRollingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = next(s for s in validate_config(json.loads(
            (ROOT / "data/season-index-config.json").read_text(encoding="utf-8")))
            if s["key"] == "festival-verdi-rolling")

    def test_index_has_only_festival_operas_not_regio_season(self):
        expected = [
            "https://teatroregioparma.it/spettacolo/aroldo/",
            "https://teatroregioparma.it/spettacolo/la-traviata/",
            "https://teatroregioparma.it/spettacolo/stiffelio/",
            "https://teatroregioparma.it/spettacolo/nabucco-canto-del-mondo-mutilato/",
        ]
        self.assertEqual(extract_index(HTML, url=INDEX, min_links=3), sorted(expected))
        from opera_atlas.festival_verdi_future import FARNESE_ARCHIVE
        self.assertEqual(extract("festival-verdi-rolling", INDEX, HTML, 3),
                         sorted(expected + [FARNESE_ARCHIVE]))

    def test_strict_index_year_and_detail_hosts(self):
        self.assertEqual(edition_year(INDEX), 2027)
        self.assertEqual(next_edition(INDEX),
                         "https://teatroregioparma.it/categoria-spettacoli/edizione-28-festival-verdi/")
        self.assertTrue(eligible("festival-verdi-rolling",
                                 "https://teatroregioparma.it/spettacolo/aroldo/"))
        for bad in ("https://example.com/spettacolo/aroldo/",
                    "https://teatroregioparma.it/categoria-spettacoli/opera/",
                    "https://teatroregioparma.it/spettacolo/aroldo/?date=1"):
            self.assertFalse(eligible_detail(bad))
        with self.assertRaises(ValueError):
            edition_year("https://teatroregioparma.it/categoria-spettacoli/opera/")
        with self.assertRaises(ValueError):
            extract_index(HTML.replace("<h1>Festival Verdi</h1>", "<h1>Opera</h1>"),
                          url=INDEX, min_links=3)

    def test_rollover_never_replaces_unverified_edition(self):
        self.assertEqual(next_index(self.source, today=date(2027, 8, 31)), None)
        self.assertEqual(next_index(self.source, today=date(2027, 9, 1)),
                         "https://teatroregioparma.it/categoria-spettacoli/edizione-28-festival-verdi/")
        # The rollover pipeline checks live source availability and a nonempty
        # edition-specific index before it changes the active URL.

    def test_two_distinct_verdi_venues_are_resolved_without_city_fallback(self):
        from scripts.auto_catalogue import verified_venue
        registry = json.loads((ROOT / "data/identity-registry.json").read_text(encoding="utf-8"))
        for name, city in (("Teatro Regio di Parma", "Parma"),
                           ("Teatro Giuseppe Verdi", "Busseto")):
            result = verified_venue("festival-verdi-rolling", [{"venue":name}], registry)
            self.assertIsNotNone(result)
            self.assertEqual(result[0], city)
            self.assertEqual(result[2]["city"], city)
        self.assertIsNone(verified_venue("festival-verdi-rolling",
                                         [{"venue":"Teatro Verdi"}], registry))
        self.assertIsNone(verified_venue("festival-verdi-rolling",
                                         [{"venue":"Teatro Regio di Parma"},
                                          {"venue":"Teatro Giuseppe Verdi"}], registry))

    def test_future_verdi_works_reuse_authority_ids_before_and_after_promotion(self):
        from opera_atlas.work_identity import resolve_work
        registry = json.loads((ROOT / "data/identity-registry.json").read_text(encoding="utf-8"))
        for title, expected_id in (("Aroldo", "oa-w-000121"),
                                   ("Stiffelio", "oa-w-000122")):
            work = resolve_work(registry, title, "Giuseppe Verdi")
            self.assertIsNotNone(work)
            self.assertEqual(work["id"], expected_id)
            self.assertIn("teatroregioparma.it/spettacolo/", work["authority_url"])
            reserved = work in registry["reserved_works"].values()
            promoted = work in registry["works"].values()
            self.assertNotEqual(reserved, promoted)
            published_stagings = [s for s in registry["stagings"].values()
                                  if s["work_id"] == expected_id]
            if reserved:
                # Before the first verified live promotion, no artificial
                # production or recita may be created for a reserved work.
                self.assertFalse(published_stagings)
            else:
                # A historically reconciled performance may share this work
                # ID without belonging to the Festival Verdi. Check the
                # explicitly attributed edition, not every staging anywhere.
                festival_stagings = [s for s in published_stagings
                                     if s.get("festival_memberships", {}).get("festival-verdi") == "2027"]
                self.assertTrue(festival_stagings)
                self.assertTrue(all(s["season"] == "2027" for s in festival_stagings))
                staging_ids = {s["id"] for s in festival_stagings}
                self.assertTrue(any(p["staging_id"] in staging_ids
                                    for p in registry["performances"].values()))

    def test_edition_membership_is_explicit_not_theatre_url(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from unittest.mock import patch
        from scripts import publish_catalog_v2 as publisher
        registry = json.loads((ROOT / "data/identity-registry.json").read_text(encoding="utf-8"))
        with TemporaryDirectory() as folder:
            directory = Path(folder)
            original = json.loads((ROOT / "public/catalog/v2/festival-index.json").read_text(encoding="utf-8"))
            # Construct an isolated pre-publication fixture: the live
            # catalogue can legitimately ALREADY contain the 2027 edition.
            # We are testing that a generic theatre source cannot create one,
            # not whether the real pipeline has finished its work yet.
            original["festivals"] = [f for f in original["festivals"]
                                     if f["id"] != "festival-verdi-2027"]
            (directory / "festival-index.json").write_text(json.dumps(original), encoding="utf-8")
            known = next(iter(registry["stagings"].values()))
            theatre_only = {**known, "id":"oa-s-verdi-theatre-only",
                            "season":"2027",
                            "source_url":"https://teatroregioparma.it/spettacolo/aroldo/"}
            theatre_only.pop("festival_memberships", None)
            registry = {"stagings": {"theatre-only-verdi": theatre_only}}
            with patch.object(publisher, "PUBLIC", directory):
                publisher.sync_festival_index(registry)
                no_mark = json.loads((directory / "festival-index.json").read_text(encoding="utf-8"))
                self.assertNotIn("festival-verdi-2027", {f["id"] for f in no_mark["festivals"]})
                registry["stagings"]["theatre-only-verdi"]["festival_memberships"] = {
                    "festival-verdi":"2027"}
                publisher.sync_festival_index(registry)
                linked = json.loads((directory / "festival-index.json").read_text(encoding="utf-8"))
                future = next(f for f in linked["festivals"] if f["id"] == "festival-verdi-2027")
                self.assertEqual(future["staging_ids"], ["oa-s-verdi-theatre-only"])
                self.assertIn("edizione-27-festival-verdi/", future["official_url"])
                self.assertNotIn("2026", future["description"])
                publisher.sync_festival_index(registry, check=True)

    def test_editorial_festival_identity_is_not_generic_parma_season(self):
        config = json.loads((ROOT / "data/festival-registry.json").read_text(encoding="utf-8"))
        rule = next(f for f in config["festivals"] if f["id"] == "festival-verdi")
        self.assertEqual(len(rule["official_event_urls"]), 3)
        self.assertNotIn("https://teatroregioparma.it/spettacolo/rigoletto/",
                         rule["official_event_urls"])


if __name__ == "__main__":
    unittest.main()
