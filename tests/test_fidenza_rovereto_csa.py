import copy
import json
import unittest
from pathlib import Path

from scripts.build_verified_catalog import build
from scripts.publish_programs import publish

ROOT = Path(__file__).resolve().parents[1]


class RegionalRecitalsTests(unittest.TestCase):
    def test_exact_reviewed_dates_and_no_duplicate_tickets(self):
        facts = json.loads((ROOT / "data/verified-launch-catalog.json").read_text())
        reviewed = json.loads((ROOT / "data/reviewed-fidenza-rovereto-csa.json").read_text())["productions"]
        by_key = {p["key"]: p for p in facts["productions"]}
        for product in reviewed:
            self.assertEqual(product, by_key[product["key"]])
        self.assertEqual(7, sum(len(p["dates"]) for p in reviewed))
        altered = copy.deepcopy(facts)
        next(p for p in altered["productions"] if p["key"] == reviewed[0]["key"])["dates"][0][0] = "2026-11-25"
        with self.assertRaises(ValueError):
            build(altered)

    def test_rosmini_is_one_ticket_with_two_works(self):
        programs = publish(check=True)["programs"]
        program = next(p for p in programs if p["source_url"] == "https://www.euritmus.com/2756-2/")
        self.assertEqual(["la serva padrona", "la serva ladrona"], [c["title"].casefold() for c in program["components"]])
        self.assertTrue(all(c["work_id"] for c in program["components"]))
        self.assertEqual(["2026-12-03"], [p["local_date"] for p in program["performances"]])
