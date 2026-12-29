"""Already fetched detail evidence reconciles safely against advancing main."""
import copy
import hashlib
import unittest
import json

from scripts.discover_season_indexes import CONFIG
from scripts.replay_detail_checkpoint import replay


class ReplayDetailCheckpointTests(unittest.TestCase):
    def setUp(self):
        self.config = json.loads(CONFIG.read_text())
        key = "scala-season-2026-27"
        urls = [
            "https://www.teatroallascala.org/it/stagione/2026-2027/opera/otello.html",
            "https://www.teatroallascala.org/it/stagione/2026-2027/opera/don-giovanni.html",
        ]
        self.candidates = {"schema_version": 1, "candidates": [
            {"id": "oa-index-" + hashlib.sha256((key+"|"+u).encode()).hexdigest()[:20],
             "source_key": key, "official_url": u, "status": "needs_review"} for u in urls]}
        self.empty = {"schema_version": 1, "evidence": []}
        self.local = {"schema_version": 1, "evidence": [
            {"candidate_id": row["id"], "source_key": key, "source_url": row["official_url"],
             "status": "needs_editorial_review", "event_facts": [{"date": "2027-01-01"}]}
            for row in self.candidates["candidates"]]}
        self.old = {"schema_version": 1, "scope": "national", "checked_at": "2027-01-01T10:00:00Z",
                    "outcomes": []}
        self.new = {**self.old, "checked_at": "2027-01-01T10:10:00Z"}

    def run_replay(self, current, health, config=None):
        return replay(config or self.config, self.candidates, current, health,
                      self.config, self.empty, self.local, self.new, reviewed=set())

    def test_completed_observations_and_health_replay_without_network(self):
        evidence, health, report = self.run_replay(self.empty, self.old)
        self.assertCountEqual(evidence["evidence"], self.local["evidence"])
        self.assertEqual(health, self.new)
        self.assertEqual(report["imported_evidence"], 2)

    def test_newer_observation_wins_and_unrelated_row_survives(self):
        changed = copy.deepcopy(self.local["evidence"][0])
        changed["event_facts"] = [{"date": "2027-02-01"}]
        evidence, health, report = self.run_replay({"schema_version": 1, "evidence": [changed]}, self.old)
        self.assertCountEqual(evidence["evidence"], [changed, self.local["evidence"][1]])
        self.assertEqual(health, self.old)
        self.assertEqual(report["withheld"], 1)

    def test_newer_health_is_not_overwritten(self):
        newest = {**self.old, "checked_at": "2027-01-01T11:00:00Z"}
        _, health, report = self.run_replay(self.empty, newest)
        self.assertEqual(health, newest)
        self.assertFalse(report["health_replayed"])

    def test_source_configuration_changes_require_fresh_observations(self):
        config = copy.deepcopy(self.config)
        config["sources"][0]["min_links"] = 999
        with self.assertRaises(ValueError):
            self.run_replay(self.empty, self.old, config)

    def test_repeated_recovery_is_idempotent(self):
        evidence, health, _ = self.run_replay(self.empty, self.old)
        again, next_health, report = self.run_replay(evidence, health)
        self.assertEqual((again, next_health), (evidence, health))
        self.assertEqual(report["imported_evidence"], 0)

if __name__ == "__main__":
    unittest.main()
