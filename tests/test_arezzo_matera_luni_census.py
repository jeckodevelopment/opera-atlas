import json
import unittest
from pathlib import Path
from scripts.publish_venue_directory import build
from scripts.build_verified_catalog import build as build_legacy

ROOT = Path(__file__).resolve().parents[1]
def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))

class NewCensusTests(unittest.TestCase):
    def test_physical_venues_are_distinct(self):
        registry = read("data/identity-registry.json")
        directory = build(read("data/venue-directory.json"), registry)
        by_id = {v["id"]: v for v in directory["venues"]}
        self.assertEqual(by_id["oa-vd-000101"]["city"], "Arezzo")
        self.assertEqual(by_id["oa-vd-000102"]["city"], "Matera")
        self.assertEqual(by_id["oa-vd-000103"]["city"], "Luni")
        self.assertNotEqual(by_id["oa-vd-000101"]["id"], by_id["oa-vd-000104"]["id"])
        for n in range(101,105):
            self.assertEqual(by_id[f"oa-vd-{n:06d}"]["calendar_status"], "acquired")

    def test_reviewed_dates_cannot_be_extended(self):
        facts = read("data/verified-launch-catalog.json")
        row = next(p for p in facts["productions"] if p["key"] == "reviewed-2026-arezzo-rigoletto")
        row["dates"].append(["2026-02-08", "17:00"])
        with self.assertRaisesRegex(ValueError, "unreviewed local census"):
            build_legacy(facts)

    def test_each_show_has_its_own_id(self):
        registry = read("data/identity-registry.json")
        ids = [v["id"] for k,v in registry["performances"].items()
               if k.startswith("reviewed-2026-arezzo-seme-cosi-fan-tutte|")]
        self.assertEqual(len(set(ids)), 2)
        self.assertFalse(registry["stagings"]["reviewed-2026-arezzo-seme-cosi-fan-tutte"].get("festival_memberships"))
