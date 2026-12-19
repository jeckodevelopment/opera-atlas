import json
import unittest

from scripts.build_verified_catalog import ROOT, MANIFEST, build
from scripts.publish_catalog_v2 import REGISTRY, assemble


class MilanoCatalogTests(unittest.TestCase):
    def test_reviewed_stagings_have_permanent_ids_and_exclude_reductions(self):
        facts = json.loads(MANIFEST.read_text(encoding="utf-8"))
        registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
        reviewed = json.loads((ROOT / "data/reviewed-milano-opera.json").read_text(encoding="utf-8"))
        self.assertEqual(len(reviewed["productions"]), 4)
        self.assertFalse(any(p["venue"] == "Teatro PIME" for p in reviewed["productions"]))
        graph = assemble(facts, registry)
        staging_ids = {s["id"] for s in graph["stagings"]}
        for product in reviewed["productions"]:
            self.assertIn(product["key"], registry["stagings"])
            self.assertIn(registry["stagings"][product["key"]]["id"], staging_ids)
        self.assertEqual(len(build(facts)["performances"]),
                         sum(len(p["dates"]) for p in facts["productions"]))

    def test_reviewed_source_cannot_add_unverified_dates(self):
        import copy
        facts = json.loads(MANIFEST.read_text(encoding="utf-8"))
        changed = copy.deepcopy(facts)
        product = next(p for p in changed["productions"] if p["key"] == "gregorianum-2026-barbiere")
        product["dates"].append(["2026-10-26", "16:00"])
        with self.assertRaises(ValueError):
            build(changed)
