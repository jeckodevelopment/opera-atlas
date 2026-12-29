"""A same-run second index pass must avoid duplicate successful network scans."""
import copy
import json
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from scripts.discover_season_indexes import (
    CONFIG, merge_scan_health, rescan_source_keys, scan, source_health_history,
)

ROOT = Path(__file__).resolve().parents[1]
STAMP = "2026-12-02T18:00:00+00:00"
NEXT = "2026-12-02T18:15:00+00:00"


class IncrementalSeasonIndexRescanTests(unittest.TestCase):
    def setUp(self):
        self.config = json.loads(CONFIG.read_text(encoding="utf-8"))
        self.keys = {row["key"] for row in self.config["sources"]
                     if row["access_status"] == "approved"}
        self.health = {
            "schema_version": 1, "checked_at": STAMP,
            "sources": [
                {"key": row["key"], "status": "success" if row["key"] in self.keys
                 else row["access_status"], "links": 3,
                 "current_scan_verified": row["key"] in self.keys,
                 "last_attempt_at": STAMP}
                for row in self.config["sources"]
            ],
        }
        self.baseline = {"schema_version": 1, "config": copy.deepcopy(self.config),
                         "health": copy.deepcopy(self.health)}

    def test_unchanged_verified_sources_are_not_repeated(self):
        self.assertEqual(rescan_source_keys(self.config, self.health, self.baseline), set())
        fetcher = Mock(side_effect=AssertionError("unexpected network request"))
        result, rows = scan(self.config, {"schema_version": 1, "candidates": []},
                            source_keys=set(), network_enabled=True, fetcher=fetcher,
                            allow_empty_selection=True)
        self.assertEqual(rows, [])
        self.assertEqual(result["candidates"], [])
        fetcher.assert_not_called()
        with self.assertRaises(ValueError):
            scan(self.config, {"schema_version": 1, "candidates": []},
                 source_keys=set(), network_enabled=True, fetcher=fetcher)
        with self.assertRaises(ValueError):
            scan(self.config, {"schema_version": 1, "candidates": []},
                 source_keys={"not-approved"}, network_enabled=True, fetcher=fetcher,
                 allow_empty_selection=True)
        fetcher.assert_not_called()

    def test_failures_and_unpublished_future_are_retained_changed_or_stale_retried(self):
        keys = sorted(self.keys)
        failed, partial, future, stale = keys[:4]
        for health in (self.health, self.baseline["health"]):
            rows = {r["key"]: r for r in health["sources"]}
            rows[failed].update(status="unavailable_or_invalid", current_scan_verified=False)
            rows[partial].update(status="partial_pagination", current_scan_verified=False)
            rows[future]["next_season_status"] = "unavailable_or_invalid"
            rows[stale]["last_attempt_at"] = "2026-12-01T18:00:00+00:00"
        changed = "scala-season-2026-27"
        # Change only a reviewed configuration field that the real validator
        # accepts (a stricter minimum count); it must trigger a new scan.
        row = next(r for r in self.config["sources"] if r["key"] == changed)
        row["min_links"] += 1
        self.assertEqual(rescan_source_keys(self.config, self.health, self.baseline),
                         {stale, changed})

    def test_recent_partial_checkpoint_observations_do_not_cause_a_full_rescan(self):
        for health in (self.health, self.baseline["health"]):
            health["sources"][0]["last_attempt_at"]="2026-12-02T17:45:00+00:00"
        self.assertEqual(rescan_source_keys(self.config,self.health,self.baseline),set())

    def test_changed_observation_or_missing_baseline_cannot_be_reused(self):
        key = sorted(self.keys)[0]
        row = next(r for r in self.health["sources"] if r["key"] == key)
        row["links"] += 1
        self.assertEqual(rescan_source_keys(self.config, self.health, self.baseline), {key})
        self.assertIsNone(rescan_source_keys(self.config, self.health, {}))
        self.assertIsNone(rescan_source_keys(self.config, {"sources": []}, self.baseline))

    def test_health_merge_preserves_retained_observations_and_failed_retry(self):
        key = sorted(self.keys)[0]
        retained = sorted(self.keys)[1]
        previous = copy.deepcopy(self.health)
        rows = source_health_history(
            [{"key": key, "status": "unavailable_or_invalid", "links": 0}],
            previous, checked_at=NEXT)
        merged = {r["key"]: r for r in merge_scan_health(previous, rows)}
        self.assertEqual(len(merged), len(self.config["sources"]))
        self.assertEqual(merged[retained], next(r for r in previous["sources"]
                                               if r["key"] == retained))
        self.assertFalse(merged[key]["current_scan_verified"])
        self.assertEqual(merged[key]["last_attempt_at"], NEXT)
        self.assertEqual(merged[key]["last_success_at"], STAMP)
        self.assertEqual(previous, self.health)

    def test_workflow_uses_same_run_checkpoint_after_rollover(self):
        workflow = (ROOT / ".github/workflows/refresh-catalog.yml").read_text(encoding="utf-8")
        save = '--save-scan-state "$RUNNER_TEMP/atlas-index-scan.json"'
        resume = '--resume-scan "$RUNNER_TEMP/atlas-index-scan.json"'
        self.assertEqual(workflow.count(save), 1)
        self.assertEqual(workflow.count(resume), 1)
        self.assertLess(workflow.index(save), workflow.index("id: early_season_checkpoint"))
        self.assertLess(workflow.index("id: early_season_checkpoint"),
                        workflow.index("python -m scripts.rollover_season_indexes --allow-network"))
        self.assertLess(workflow.index("python -m scripts.rollover_season_indexes --allow-network"),
                        workflow.index(resume))
        self.assertLess(workflow.index(resume), workflow.index("id: source_checkpoint"))


if __name__ == "__main__":
    unittest.main()
