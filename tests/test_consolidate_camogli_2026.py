import copy
import unittest

from scripts.consolidate_camogli_2026 import GROUPS, consolidate


class CamogliConsolidationTests(unittest.TestCase):
    def fixture(self):
        facts = {"productions": []}
        registry = {"stagings": {}, "performances": {}}
        for title, slug, dates in GROUPS:
            for day, suffix in dates:
                key = "test-" + day
                url = f"https://www.teatrosocialecamogli.it/evento/{slug}{suffix}/"
                sid = "stage-" + day
                facts["productions"].append({
                    "key": key, "title": title, "composer": "Composer",
                    "venue": "Teatro Sociale di Camogli", "municipality": "Camogli",
                    "source_url": url, "dates": [[day, "20:00"]]})
                registry["stagings"][key] = {
                    "id": sid, "work_id": title, "venue_id": "camogli",
                    "source_url": url, "season": "2026"}
                registry["performances"][key + "|" + day] = {
                    "id": "recita-" + day, "staging_id": sid,
                    "source_url": url, "original_date": day}
        return facts, registry

    def test_preserves_six_recita_ids_and_ticket_sources(self):
        facts, registry = self.fixture()
        original = copy.deepcopy(registry)
        result, ids, retired = consolidate(facts, registry)
        self.assertEqual(retired, 4)
        self.assertEqual(len(result["productions"]), 2)
        self.assertEqual(len(ids["performances"]), 6)
        self.assertEqual({p["id"] for p in ids["performances"].values()},
                         {p["id"] for p in original["performances"].values()})
        for perf in ids["performances"].values():
            old = next(p for p in original["performances"].values() if p["id"] == perf["id"])
            self.assertEqual(perf.get("original_ticket_source_url", perf["source_url"]),
                             old["source_url"])
        self.assertEqual(consolidate(result, ids)[2], 0)
        self.assertEqual(registry, original)

    def test_incomplete_group_is_not_merged(self):
        facts, registry = self.fixture()
        facts["productions"].pop()
        result, ids, retired = consolidate(facts, registry)
        self.assertEqual(retired, 2)
        self.assertEqual(sum(p["title"] == "Rigoletto" for p in result["productions"]), 2)

    def test_conflicting_work_identity_is_not_merged(self):
        facts, registry = self.fixture()
        registry["stagings"]["test-2026-07-30"]["work_id"] = "different"
        result, ids, retired = consolidate(facts, registry)
        self.assertEqual(retired, 2)
        self.assertEqual(sum(p["title"] == "Così fan tutte" for p in result["productions"]), 3)


if __name__ == "__main__":
    unittest.main()
