"""Cached validated new operas may publish without national network rescans."""
import unittest
from pathlib import Path
from scripts.catalog_finalize import commands_for
from tests.workflow_contracts import expand_catalog_commands

ROOT=Path(__file__).resolve().parents[1]
WORKFLOW=ROOT/".github/workflows/publish-cached-catalog.yml"

class FastCompleteOperaPublication(unittest.TestCase):
    def test_complete_editorial_and_historical_images_trigger_fast_publication(self):
        source=WORKFLOW.read_text(encoding="utf-8")
        push=source.split("  push:",1)[1].split("permissions:",1)[0]
        for expected in ("data/verified-work-authority-seeds.json",
                         "data/archival-work-images.json",
                         "data/candidate-detail-evidence.json"):
            self.assertIn(expected,push)
        self.assertIn("workflow_dispatch:",source)

    def test_cached_reconciliation_refreshes_and_stages_dashboard_evidence(self):
        source=WORKFLOW.read_text(encoding="utf-8")
        normal=source.split('python -m scripts.catalog_finalize --profile cached',1)[1].split('            else',1)[0]
        for module in ("catalogation_diagnostics","candidate_publication_evidence"):
            generate=f"python -m scripts.{module}\n"
            check=f"python -m scripts.{module} --check"
            output=f"public/catalog/{module.replace('_','-')}.json"
            self.assertLess(normal.index(generate),normal.index(check))
            self.assertLess(normal.index(check),normal.index("python -m unittest"))
            self.assertIn(output,normal.split("git add")[-1])

    def test_same_universal_strict_work_and_image_pipeline_precedes_publication(self):
        source=WORKFLOW.read_text(encoding="utf-8")
        expanded=expand_catalog_commands(source)
        for token in (
            "python -m scripts.publish_cached_known",
            "python -m scripts.auto_catalogue",
            "python -m scripts.publish_work_posters",
            "python -m scripts.publish_programs",
            "python -m scripts.build_verified_catalog",
            "python -m scripts.publish_catalog_v2",
            "python -m scripts.publish_work_editorial",
            "python -m scripts.catalog_finalize --profile cached",
            "python -m scripts.safe_push_catalog",
        ):
            self.assertIn(token,source if "catalog_finalize" in token else expanded)
        build_after_promotion=expanded.index("python -m scripts.build_verified_catalog",
                                              expanded.index("python -m scripts.auto_catalogue"))
        plan = commands_for("cached")
        for command in (("scripts.build_verified_catalog",),
                        ("scripts.publish_catalog_v2",),
                        ("scripts.publish_work_editorial",),
                        ("scripts.publish_work_posters", "--check"),
                        ("scripts.publish_programs", "--check")):
            self.assertIn(command, plan)
        self.assertLess(expanded.index("python -m scripts.auto_catalogue"),
                        build_after_promotion)
        self.assertLess(expanded.index("python -m scripts.publish_work_posters", expanded.index("python -m scripts.auto_catalogue")),
                        build_after_promotion)
        self.assertNotIn("--allow-network",source)
        for output in ("data/work-poster-evidence.json",
                       "data/work-poster-health.json",
                       "data/autonomous-catalogue-health.json",
                       "public/catalog/work-posters.json",
                       "public/catalog/programs.json"):
            self.assertIn(output,source)
        self.assertIn("cancel-in-progress: false",source)

if __name__=="__main__":
    unittest.main()
