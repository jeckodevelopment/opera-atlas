"""Full acquisition recovery must preserve completed diagnostics too."""
import copy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from scripts import recover_source_evidence as recovery
from scripts.safe_push_catalog import source_health_conflicting


class RecoverHealthHandoffTests(unittest.TestCase):
    def setUp(self):
        self.config=json.loads(recovery.CONFIG.read_text())
        self.keys=[x["key"] for x in self.config["sources"]]
        self.before=self.health("2026-12-29T20:00:00Z")
        self.observed=self.health("2026-12-29T20:15:00Z")
        self.candidates={"schema_version":1,"candidates":[]}
        self.evidence={"schema_version":1,"evidence":[]}
        self.bundle={"schema_version":1,"config":self.config,
                     "changes":{"candidates":[],"evidence":[]},"season_health":self.observed}

    def health(self, stamp):
        return {"schema_version":1,"checked_at":stamp,"sources":[
            {"key":k,"status":"success","links":5,"last_attempt_at":stamp,
             "last_success_at":stamp,"last_successful_links":5,"current_scan_verified":True,
             "consecutive_failures":0,"first_failure_at":None,"duration_ms":900}
             for k in self.keys]}

    def test_health_only_handoff_is_exported(self):
        head="b"*40
        base="a"*40
        def fake_git(*args,**kwargs):
            return SimpleNamespace(stdout=head+"\n",returncode=0)
        def read_at(rev,path):
            return {recovery.CONFIG:self.config,recovery.INDEX:self.candidates,
                    recovery.EVIDENCE:self.evidence,
                    recovery.HEALTH:self.before if rev==base else self.observed}[path]
        with TemporaryDirectory() as d,patch.object(recovery,"git",side_effect=fake_git),patch.object(
                recovery,"read_at",side_effect=read_at),patch.dict("os.environ",{"GITHUB_OUTPUT":""}):
            dest=Path(d)/"handoff.json"
            recovery.export(base,dest)
            artifact=json.loads(dest.read_text())
            self.assertEqual(artifact["season_health"],self.observed)
            self.assertEqual(artifact["changes"],{"candidates":[],"evidence":[]})

    def test_newer_main_source_wins_other_real_observations_recovered(self):
        current=copy.deepcopy(self.before)
        latest=current["sources"][0]
        latest["last_attempt_at"]="2026-12-29T20:30:00Z"
        latest["last_success_at"]=latest["last_attempt_at"]
        current["checked_at"]=latest["last_attempt_at"]
        failed=self.observed["sources"][1]
        failed.update(status="unavailable_or_invalid",current_scan_verified=False,links=0)
        health,report=recovery.recover_health(self.bundle,self.config,current,self.candidates,
            reviewed=set(),changed=["scripts/acquisition_job_summary.py","opera_atlas/supplemental/napoli.py"])
        by_key={r["key"]:r for r in health["sources"]}
        self.assertEqual(by_key[latest["key"]],latest)
        self.assertFalse(by_key[failed["key"]]["current_scan_verified"])
        self.assertEqual(by_key[failed["key"]]["consecutive_failures"],1)
        self.assertEqual(by_key[failed["key"]]["duration_ms"],900)
        self.assertEqual(report["source_observations_replayed"],len(self.keys)-1)

    def test_public_audit_changes_do_not_discard_real_scan(self):
        changed = ["scripts/audit_public_atlas.py", "scripts/push_live_publication_audit.py",
                   "scripts/safe_push_catalog.py", "scripts/recover_source_evidence.py",
                   ".github/workflows/audit-public-atlas.yml", "public/catalog/live-publication-health.json"]
        self.assertTrue(recovery.compatible_evidence_inputs(changed))
        self.assertFalse(source_health_conflicting(changed))
        health, report = recovery.recover_health(self.bundle, self.config, self.before,
            self.candidates, reviewed=set(), changed=changed)
        self.assertEqual(report["source_observations_replayed"], len(self.keys))
        self.assertEqual(health["checked_at"], self.observed["checked_at"])
        for path in ("scripts/discover_season_indexes.py", "scripts/collect_candidate_details.py",
                     "opera_atlas/controlled_fetch.py", "data/reviewed-performance-decisions.json"):
            self.assertFalse(recovery.compatible_evidence_inputs([path]), path)

    def test_old_artifact_and_incompatible_code_preserve_previous_health(self):
        for bundle,changed in (
            ({**self.bundle,"season_health":None},[]),
            (self.bundle,["scripts/discover_season_indexes.py"]),
            (self.bundle,["opera_atlas/napoli_san_carlo.py"]),
            (self.bundle,["data/season-index-config.json"]),
        ):
            health,report=recovery.recover_health(bundle,self.config,self.before,self.candidates,
                                                 reviewed=set(),changed=changed)
            self.assertEqual(health,self.before)
            self.assertEqual(report["source_observations_replayed"],0)

    def test_incomplete_health_is_not_published(self):
        malformed=copy.deepcopy(self.bundle)
        malformed["season_health"]["sources"].pop()
        h,r=recovery.recover_health(malformed,self.config,self.before,self.candidates,reviewed=set(),changed=[])
        self.assertEqual(h,self.before)
        self.assertEqual(r["season_health_withheld"],"invalid_or_incomplete_health")

    def test_replay_is_idempotent(self):
        health,_=recovery.recover_health(self.bundle,self.config,self.before,self.candidates,reviewed=set(),changed=[])
        again,report=recovery.recover_health(self.bundle,self.config,health,self.candidates,reviewed=set(),changed=[])
        self.assertEqual(health,again)
        self.assertEqual(report["source_observations_replayed"],0)

    def test_genuine_health_conflicts_are_still_deferred(self):
        self.assertFalse(source_health_conflicting(["scripts/acquisition_job_summary.py","scripts/reviewed_migrations.py"]))
        self.assertTrue(source_health_conflicting(["scripts/discover_season_indexes.py"]))
        self.assertTrue(source_health_conflicting(["data/season-index-health.json"]))
        self.assertTrue(source_health_conflicting(["data/candidate-detail-evidence.json"]))

if __name__=="__main__":
    unittest.main()
