"""Deferred publication uses one bounded checkpoint-only recovery job."""
from pathlib import Path
import unittest

WORKFLOW=Path(__file__).resolve().parents[1]/".github/workflows/refresh-catalog.yml"

class BoundedRefreshRetryTests(unittest.TestCase):
    def test_deferral_consolidation_is_limited_to_acquisition_and_preserves_checkpoints(self):
        workflow=WORKFLOW.read_text(encoding="utf-8")
        acquisition,recovery=workflow.split("  recover_from_checkpoint:",1)
        self.assertIn("ATLAS_DEFER_REMAINING_CHECKPOINTS: 'true'",acquisition)
        self.assertNotIn("ATLAS_DEFER_REMAINING_CHECKPOINTS",recovery)
        self.assertEqual(acquisition.count("python -m scripts.safe_push_catalog"),7)
        self.assertEqual(acquisition.count("git commit -m"),7)
        self.assertEqual(acquisition.count("git config user.name"),1)
        self.assertIn("scripts.recover_source_evidence export",acquisition)
        self.assertIn("scripts.recover_source_evidence import",recovery)

    def test_deferred_push_does_not_dispatch_a_second_network_crawl(self):
        workflow=WORKFLOW.read_text(encoding="utf-8")
        self.assertNotIn("event_type=catalog-refresh-retry",workflow)
        self.assertEqual(workflow.count("  recover_from_checkpoint:"),1)
        acquisition,recovery=workflow.split("  recover_from_checkpoint:",1)
        for checkpoint in (
            "early_national_checkpoint","cached_publication","roma_checkpoint",
            "early_season_checkpoint","early_verified_publish","source_checkpoint","publish_catalog"):
            self.assertIn("steps."+checkpoint+".outputs.deferred == 'true'",acquisition)
        self.assertIn("needs.update.result == 'failure'",recovery)
        self.assertNotIn("--allow-network",recovery)
        self.assertIn("python -m scripts.safe_push_catalog",recovery)
        self.assertIn("cancel-in-progress: false",workflow)

if __name__=="__main__":
    unittest.main()
