"""Queued acquisitions start from current main; retries cannot self-recurse."""
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[1]/".github/workflows"


class CatalogWorkflowCoordinationTests(unittest.TestCase):
    def test_acquisition_records_actual_checkout_not_event_sha(self):
        workflow=(ROOT/"refresh-catalog.yml").read_text(encoding="utf-8")
        update,recovery=workflow.split("\n  recover_from_checkpoint:",1)
        checkout=update.split("- name: Checkout canonical data",1)[1].split(
            "- name: Record actual acquisition baseline",1)[0]
        self.assertIn("ref: main",checkout)
        self.assertIn('echo "sha=$(git rev-parse HEAD)" >> "$GITHUB_OUTPUT"',update)
        self.assertLess(update.index("id: acquisition_base"),
                        update.index("Validate current public catalog before acquisition"))
        self.assertIn("ATLAS_ACQUISITION_BASE: ${{ steps.acquisition_base.outputs.sha }}",update)
        self.assertIn('export --base "$ATLAS_ACQUISITION_BASE"',update)
        self.assertNotIn('export --base "$GITHUB_SHA"',update)
        self.assertIn("steps.acquisition_base.outputs.sha != ''",update)
        self.assertIn("ref: main",recovery)

    def test_cached_retry_is_distinct_from_fresh_detail_dispatch_and_bounded(self):
        workflow=(ROOT/"publish-cached-catalog.yml").read_text(encoding="utf-8")
        detail=(ROOT/"collect-candidate-details-fast.yml").read_text(encoding="utf-8")
        self.assertIn("types: [cached-catalog-retry, cached-catalog-contention-retry]",workflow)
        self.assertNotIn("-f event_type=cached-catalog-contention-retry",workflow)
        self.assertNotIn("-f event_type=cached-catalog-retry",workflow)
        self.assertIn("-f event_type=cached-catalog-retry",detail)
        self.assertIn("for attempt in 1 2 3 4; do",workflow)
        self.assertLess(workflow.index("git reset --hard origin/main"),
                        workflow.index("python -m scripts.catalog_finalize --profile preflight"))
        self.assertIn("grep -qx 'deferred=true'",workflow)
        self.assertIn("exit 1",workflow)
        self.assertNotIn("gh api",workflow)
        self.assertNotIn("--allow-network",workflow)

    def test_short_writers_share_non_canceling_fifo_without_locking_crawl(self):
        for workflow,job in (
            ("publish-cached-catalog.yml","publish"),
            ("refresh-work-artwork.yml","artwork"),
            ("publish-integration-index.yml","publish"),
            ("refresh-catalog.yml","recover_from_checkpoint"),
        ):
            with self.subTest(workflow=workflow):
                source=(ROOT/workflow).read_text(encoding="utf-8")
                job_body=source.split("\n  "+job+":\n",1)[1]
                before_steps=job_body.split("\n    steps:",1)[0]
                self.assertIn("group: atlas-canonical-publication",before_steps)
                self.assertIn("queue: max",before_steps)
                self.assertIn("cancel-in-progress: false",before_steps)
        full=(ROOT/"refresh-catalog.yml").read_text()
        self.assertNotIn("atlas-canonical-publication",full.split("\n  recover_from_checkpoint:",1)[0])
        for workflow in ("refresh-source-health.yml","collect-candidate-details-fast.yml"):
            self.assertNotIn("atlas-canonical-publication",(ROOT/workflow).read_text())

    def test_short_workflows_remain_independent_of_long_crawl(self):
        groups={
            "refresh-catalog.yml":"opera-atlas-public-feed",
            "publish-cached-catalog.yml":"opera-atlas-cached-feed",
            "collect-candidate-details-fast.yml":"opera-atlas-official-detail-evidence",
            "refresh-source-health.yml":"opera-atlas-source-health",
        }
        for file,group in groups.items():
            with self.subTest(file=file):
                workflow=(ROOT/file).read_text(encoding="utf-8")
                self.assertIn(f"group: {group}",workflow)
                self.assertIn("cancel-in-progress: false",workflow)
                self.assertIn("ref: main",workflow)


if __name__=="__main__":
    unittest.main()
