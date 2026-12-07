import json
import unittest

from scripts.auto_catalogue import ensure_venue, verified_venue
from scripts.build_verified_catalog import MANIFEST
from scripts.publish_catalog_v2 import REGISTRY, ROOT, assemble


CASES = (
    ("verdi-trieste-season-2026-27", "Trieste", "Sala Victor de Sabata",
     "Teatro Lirico Giuseppe Verdi", "oa-v-000075", "oa-v-000025", "oa-s-000377", 13,
     "trieste/sala-victor-de-sabata", "trieste/teatro-lirico-giuseppe-verdi", "hansel-und-gretel"),
    ("rovigo-sociale-opera-2026-27", "Rovigo", "Ridotto del Teatro Sociale",
     "Teatro Sociale", "oa-v-000076", "oa-v-000050", "oa-s-000382", 2,
     "rovigo/ridotto-del-teatro-sociale", "rovigo/teatro-sociale", "pimpinone"),
)


class InternalRoomRollup(unittest.TestCase):
    def setUp(self):
        self.registry = json.loads(REGISTRY.read_text())
        self.facts = json.loads(MANIFEST.read_text())

    def test_published_stagings_survive_under_parent_venue(self):
        graph = assemble(self.facts, self.registry)
        redirect_rules = (ROOT / "site" / ".htaccess").read_text()
        venue_ids = {row["id"] for row in graph["venues"]}
        stages = {row["id"]: row for row in graph["stagings"]}
        for _, _, _, _, retired, parent, stage_id, count, old_url, target, slug in CASES:
            self.assertNotIn(retired, venue_ids)
            self.assertEqual(self.registry["retired_venues"][retired], parent)
            self.assertEqual(stages[stage_id]["venue_id"], parent)
            self.assertEqual(stages[stage_id]["url"], f"/{target}/{slug}/")
            recite = [r for r in graph["performances"] if r["staging_id"] == stage_id]
            self.assertEqual(len(recite), count)
            for suffix in ("", "/" + slug):
                self.assertIn(f"^{old_url}{suffix}/?$ /atlas/{target}{suffix}/ [R=301,L,NE]",
                              redirect_rules)

    def test_alias_is_bound_to_the_source_and_does_not_change_raw_evidence(self):
        for source, city, room, theatre, _, parent, *_ in CASES:
            rows = [{"venue": room}]
            self.assertEqual(verified_venue(source, rows, self.registry)[:2], (city, theatre))
            self.assertEqual(verified_venue(source, rows, self.registry)[2]["id"], parent)
            self.assertEqual(rows[0]["venue"], room)
            self.assertIsNone(verified_venue(source, [{"venue": "Unrelated theatre"}], self.registry))

    def test_retired_ids_are_never_reallocated(self):
        venue = ensure_venue(self.registry, "Trieste", "New independent venue", None)
        self.assertNotIn(venue["id"], self.registry["retired_venues"])
        self.assertGreater(int(venue["id"].split("-")[-1]), 76)


if __name__ == "__main__":
    unittest.main()
