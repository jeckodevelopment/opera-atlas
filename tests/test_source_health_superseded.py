import unittest
from scripts.source_health_superseded import superseded


class SupersededTests(unittest.TestCase):
    def test_requires_newer_scan_same_inputs_and_preserved_candidates(self):
        old = {"checked_at": "2026-12-20T10:00:00Z"}
        new = {"checked_at": "2026-12-20T11:00:00Z"}
        candidates = {"candidates": [{"source_key": "a", "official_url": "https://example.org/a"}]}
        empty = {"candidates": []}
        self.assertTrue(superseded(old, new, candidates, candidates, ["data/verified-launch-catalog.json"]))
        self.assertFalse(superseded(old, new, candidates, empty, []))
        self.assertFalse(superseded(old, new, candidates, candidates, ["scripts/discover_season_indexes.py"]))
        self.assertFalse(superseded(new, old, candidates, candidates, []))
