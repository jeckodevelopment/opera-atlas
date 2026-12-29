"""One recent complete discovery can drive the canonical catalog workload."""
import copy
import json
from datetime import datetime, timezone, timedelta
import unittest
from scripts.reuse_index_checkpoint import reusable, MAX_AGE
from scripts.discover_season_indexes import CONFIG


class SharedIndexCheckpointTests(unittest.TestCase):
    def setUp(self):
        self.config=json.loads(CONFIG.read_text())
        self.now=datetime(2026,12,29,22,0,tzinfo=timezone.utc)
        self.stamp=(self.now-timedelta(minutes=20)).isoformat()
        self.health={"schema_version":1,"checked_at":self.stamp,"sources":[
            {"key":x["key"],"last_attempt_at":self.stamp,
             "status":"success","current_scan_verified":True}
            for x in self.config["sources"]]}
        self.candidates={"schema_version":1,"candidates":[
            {"id":"a","source_key":"scala-season-2026-27","official_url":"https://example.invalid/a",
             "status":"needs_review"},
            {"id":"b","source_key":"scala-season-2026-27","official_url":"https://example.invalid/a",
             "reobserves":"a","observation_month":"2026-12","status":"needs_review"}]}
        self.old=copy.deepcopy((self.config,self.health,self.candidates))

    def eligible(self,changed=(),now=None):
        return reusable(self.config,self.health,self.candidates,*self.old,
                        changed=changed,now=now or self.now)

    def test_recent_complete_snapshot_with_source_failure_is_reused_and_not_relabelled(self):
        for h in (self.health,self.old[1]):
            h["sources"][0].update(status="unavailable_or_invalid",current_scan_verified=False)
        self.assertTrue(self.eligible())
        self.assertFalse(self.health["sources"][0]["current_scan_verified"])

    def test_expired_or_incomplete_scans_are_not_reused(self):
        self.assertFalse(self.eligible(now=self.now+MAX_AGE))
        for h in (self.health,self.old[1]):h["sources"].pop()
        self.assertFalse(self.eligible())

    def test_source_code_or_policy_change_requires_normal_acquisition(self):
        for path in ("scripts/discover_season_indexes.py","data/season-index-config.json",
                     "data/evergreen-reusability-audit.json"):
            self.assertFalse(self.eligible(changed=[path]))
        self.assertTrue(self.eligible(changed=["data/verified-launch-catalog.json"]))

    def test_no_candidate_lost_and_updated_status_stays_current(self):
        self.candidates["candidates"][0]["status"]="already_catalogued"
        self.assertTrue(self.eligible())
        # Same URL is not the independent observation identity.
        self.candidates["candidates"].pop()
        self.assertFalse(self.eligible())

    def test_changed_health_snapshot_needs_new_validation(self):
        self.health["sources"][0]["status"]="unavailable_or_invalid"
        self.assertFalse(self.eligible())

if __name__=="__main__":
    unittest.main()
