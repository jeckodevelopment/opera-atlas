"""Public calendar and edition coverage for Taranto's reviewed winter season."""
import json
import unittest

from scripts.build_verified_catalog import MANIFEST, ROOT, build


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


class TarantoWinterCatalogTests(unittest.TestCase):
    def test_exact_public_dates_and_one_festival_edition(self):
        base = "public/catalog/v2/"
        files = read(base + "manifest.json")["files"]
        tables = {k: read(base + v["path"])[k] for k, v in files.items()}
        festival = next(f for f in read(base + "festival-directory.json")["festivals"]
                        if f["id"] == "taranto-opera-festival")
        self.assertEqual([e["edition"] for e in festival["editions"]], ["2026/27"])
        staging = {s["id"]: s for s in tables["stagings"] if s["id"] in festival["staging_ids"]}
        self.assertEqual(len(staging), 3)
        venue = next(v for v in tables["venues"] if v["name"] == "Teatro Orfeo" and v["city"] == "Taranto")
        self.assertEqual({s["venue_id"] for s in staging.values()}, {venue["id"]})
        matches = [(p["starts_at"], staging[p["staging_id"]]["work_id"])
                   for p in tables["performances"] if p["staging_id"] in staging]
        self.assertCountEqual(matches, [
            ("2026-12-14T21:00:00+01:00", "oa-w-000024"),
            ("2026-12-15T16:00:00+01:00", "oa-w-000024"),
            ("2027-01-21T21:00:00+01:00", "oa-w-000160"),
            ("2027-01-22T16:00:00+01:00", "oa-w-000160"),
            ("2027-03-15T21:00:00+01:00", "oa-w-000026"),
            ("2027-03-16T16:00:00+01:00", "oa-w-000026"),
        ])
        self.assertNotIn("oa-w-000160", read("public/catalog/work-posters.json").get("missing_work_ids", []))

    def test_builder_rejects_an_unreviewed_showtime(self):
        facts = json.loads(MANIFEST.read_text(encoding="utf-8"))
        row = next(p for p in facts["productions"] if p["key"] == "taranto-winter-2026-27-boheme")
        row["dates"].append(["2026-12-14", "09:30"])
        with self.assertRaisesRegex(ValueError, "unreviewed Taranto"):
            build(facts)
