"""Guard the previous workflow order and fail-closed execution."""
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.catalog_finalize import ROOT, commands_for, finalize

EXPECTED = {
    "preflight": (
        "build_verified_catalog",
        "publish_catalog_v2",
        "publish_work_editorial",
        "publish_programs",
        "publish_work_posters",
        "work_identity_review",
    ),
    "preflight-ci": (
        "build_verified_catalog",
        "publish_catalog_v2",
        "publish_work_editorial",
        "publish_programs",
        "publish_work_posters",
        "publish_venue_directory",
    ),
    "preflight-check-acquisition": (
        "build_verified_catalog --check",
        "publish_catalog_v2 --check",
        "reconcile_published_candidates",
        "reconcile_work_intelligence_health",
        "reconcile_published_candidates --check",
        "publish_work_editorial --check",
    ),
    "preflight-check-cached": (
        "build_verified_catalog --check",
        "publish_catalog_v2 --check",
        "publish_work_editorial --check",
    ),
    "acquisition": (
        "build_verified_catalog",
        "publish_catalog_v2",
        "reconcile_published_candidates",
        "reconcile_work_intelligence_health",
        "work_identity_review",
        "publish_work_editorial",
        "publish_venue_directory",
        "sync_source_registry",
        "source_coverage",
        "recite_coverage",
        "source_automation",
        "catalogation_diagnostics",
        "candidate_publication_evidence",
        "sync_source_registry --check",
        "source_coverage --check",
        "recite_coverage --check",
        "source_automation --check",
        "catalogation_diagnostics --check",
        "candidate_publication_evidence --check",
        "build_verified_catalog --check",
        "publish_catalog_v2 --check",
        "publish_work_editorial --check",
        "publish_venue_directory --check",
        "publish_work_posters --check",
        "publish_programs --check",
    ),
    "recovery": (
        "build_verified_catalog",
        "publish_catalog_v2",
        "reconcile_published_candidates",
        "reconcile_work_intelligence_health",
        "work_identity_review",
        "publish_work_editorial",
        "publish_venue_directory",
        "sync_source_registry",
        "source_coverage",
        "recite_coverage",
        "source_automation",
        "catalogation_diagnostics",
        "candidate_publication_evidence",
        "discovery_queue",
        "editorial_review_queue",
        "venue_editorial_review_queue",
        "build_verified_catalog --check",
        "publish_catalog_v2 --check",
        "publish_work_editorial --check",
        "publish_venue_directory --check",
        "publish_work_posters --check",
        "publish_programs --check",
    ),
    "cached": (
        "build_verified_catalog",
        "publish_catalog_v2",
        "publish_work_editorial",
        "publish_venue_directory",
        "sync_source_registry",
        "source_coverage",
        "recite_coverage",
        "source_automation",
        "build_verified_catalog --check",
        "publish_catalog_v2 --check",
        "publish_work_editorial --check",
        "publish_work_posters --check",
        "publish_programs --check",
    ),
}


class CatalogFinalizeTests(unittest.TestCase):
    def test_exact_legacy_offline_sequences(self):
        for profile, expected in EXPECTED.items():
            with self.subTest(profile=profile):
                self.assertEqual(
                    commands_for(profile),
                    tuple(tuple(("scripts." + item).split()) for item in expected),
                )
                self.assertFalse(any("--allow-network" in command
                                     for command in commands_for(profile)))

    def test_runs_in_order_and_stops_on_first_failure(self):
        for profile in EXPECTED:
            with self.subTest(profile=profile):
                plan = commands_for(profile)
                with patch("scripts.catalog_finalize.subprocess.run") as run:
                    run.side_effect = [None, subprocess.CalledProcessError(1, ["python"])]
                    with self.assertRaises(subprocess.CalledProcessError):
                        finalize(profile)
                    self.assertEqual(run.call_count, 2)
                    for call, command in zip(run.call_args_list, plan[:2]):
                        self.assertEqual(call.args[0], [sys.executable, "-m", *command])
                        self.assertEqual(call.kwargs, {"cwd": ROOT, "check": True})

    def test_workflows_finalize_before_full_suite_and_commit(self):
        root = Path(__file__).resolve().parents[1] / ".github" / "workflows"
        refresh = (root / "refresh-catalog.yml").read_text(encoding="utf-8")
        acquisition, recovery = refresh.split("\n  recover_from_checkpoint:", 1)
        cached = (root / "publish-cached-catalog.yml").read_text(encoding="utf-8")
        for profile, workflow in (("acquisition", acquisition), ("recovery", recovery),
                                  ("cached", cached)):
            with self.subTest(profile=profile):
                token = f"python -m scripts.catalog_finalize --profile {profile}"
                self.assertEqual(workflow.count(token), 1)
                final = workflow.split(token, 1)[1]
                self.assertLess(final.index("python -m unittest discover -s tests -v"),
                                final.index("git commit -m"))

    def test_preflight_suite_and_postchecks_keep_legacy_order(self):
        root = ROOT / ".github" / "workflows"
        for filename, profile, postcheck in (
            ("refresh-catalog.yml", "preflight", "preflight-check-acquisition"),
            ("publish-cached-catalog.yml", "preflight", "preflight-check-cached"),
            ("python-tests.yml", "preflight-ci", None),
        ):
            with self.subTest(workflow=filename):
                workflow = (root / filename).read_text(encoding="utf-8")
                start = workflow.index(f"python -m scripts.catalog_finalize --profile {profile}\n")
                suite = workflow.index("python -m unittest discover -s tests -v")
                self.assertLess(start, suite)
                if postcheck:
                    self.assertLess(suite, workflow.index(
                        f"python -m scripts.catalog_finalize --profile {postcheck}"))
                else:
                    self.assertLess(start, workflow.index("python -m scripts.publish_integration_index"))
                    self.assertLess(workflow.index("python -m scripts.publish_integration_index"), suite)

    def test_unknown_profile_rejected(self):
        with self.assertRaises(ValueError):
            commands_for("invalid")


if __name__ == "__main__":
    unittest.main()
