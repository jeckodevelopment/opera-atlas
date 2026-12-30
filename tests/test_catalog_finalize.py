"""Guard the previous workflow order and fail-closed execution."""
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.catalog_finalize import ROOT, commands_for, execution_commands, finalize

EXPECTED = {
    "promote-cached": (
        "auto_catalogue",
        "publish_work_posters",
        "publish_programs",
        "reconcile_published_candidates",
        "reconcile_work_intelligence_health",
        "work_identity_review",
    ),
    "early-cached": (
        "auto_catalogue",
        "publish_work_posters",
        "publish_programs",
        "reconcile_published_candidates",
        "reconcile_work_intelligence_health",
        "work_identity_review",
        "build_verified_catalog",
        "publish_catalog_v2",
        "publish_work_editorial",
        "editorial_review_queue",
        "publish_venue_directory",
        "venue_editorial_review_queue",
        "sync_source_registry",
        "source_coverage",
        "recite_coverage",
        "source_automation",
        "catalogation_diagnostics",
        "candidate_publication_evidence",
        "build_verified_catalog --check",
        "publish_catalog_v2 --check",
        "publish_work_editorial --check",
        "publish_programs --check",
        "editorial_review_queue --check",
    ),
    "early-verified": (
        "auto_catalogue",
        "publish_work_posters",
        "publish_programs",
        "reconcile_published_candidates",
        "reconcile_work_intelligence_health",
        "discovery_queue",
        "build_verified_catalog",
        "publish_catalog_v2",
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
        "venue_editorial_review_queue --check",
        "publish_work_posters --check",
        "publish_programs --check",
    ),
    "recovery-prepare": (
        "reconcile_published_candidates",
        "reconcile_work_intelligence_health",
        "work_identity_review",
        "auto_catalogue",
        "publish_work_posters",
        "publish_programs",
    ),
    "preflight": (
        "build_verified_catalog",
        "publish_catalog_v2",
        "publish_work_editorial",
        "publish_programs",
        "publish_work_posters",
        "season_lifecycle_health",
        "work_identity_review",
        "publish_venue_directory",
    ),
    "preflight-ci": (
        "build_verified_catalog",
        "publish_catalog_v2",
        "publish_work_editorial",
        "publish_programs",
        "publish_work_posters",
        "season_lifecycle_health",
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
        "season_lifecycle_health",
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
        "season_lifecycle_health",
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
        "season_lifecycle_health",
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

    def test_execution_groups_only_adjacent_generation_and_preserves_every_check(self):
        for profile in EXPECTED:
            with self.subTest(profile=profile):
                plan = commands_for(profile)
                actual = execution_commands(profile)
                expanded = []
                for command in actual:
                    if command[0] == "scripts.publish_core_snapshot":
                        expanded.extend((("scripts.build_verified_catalog",),
                                         ("scripts.publish_catalog_v2",)))
                        if "--with-editorial" in command:
                            expanded.append(("scripts.publish_work_editorial",))
                    else:
                        expanded.append(command)
                self.assertEqual(tuple(expanded), plan)
                self.assertEqual([x for x in actual if "--check" in x],
                                 [x for x in plan if "--check" in x])
        self.assertIn(("scripts.publish_core_snapshot", "--with-editorial"),
                      execution_commands("early-cached"))
        self.assertIn(("scripts.publish_core_snapshot",), execution_commands("acquisition"))
        self.assertLess(len(execution_commands("preflight")), len(commands_for("preflight")))

    def test_runs_in_order_and_stops_on_first_failure(self):
        for profile in EXPECTED:
            with self.subTest(profile=profile):
                plan = execution_commands(profile)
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
                # Match the complete invocation, not a prefix of recovery-prepare.
                token = f"python -m scripts.catalog_finalize --profile {profile}\n"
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

    def test_all_full_suite_workflows_prepare_lifecycle_snapshot(self):
        # A new approved source is not reflected in the last published report
        # until the acquisition workflow runs. Every full-suite entry point
        # must regenerate the report in its isolated checkout, never patch it.
        guard_profiles = {"preflight", "preflight-ci", "acquisition", "cached", "recovery"}
        for profile in guard_profiles:
            self.assertIn(("scripts.season_lifecycle_health",),commands_for(profile))
        for path in (ROOT / ".github" / "workflows").glob("*.yml"):
            prepared = False
            for line in path.read_text(encoding="utf-8").splitlines():
                if line.startswith("  ") and not line.startswith("   ") and line.strip().endswith(":"):
                    prepared = False
                if "python -m scripts.season_lifecycle_health" in line and "--check" not in line:
                    prepared = True
                for profile in guard_profiles:
                    if line.strip() == f"python -m scripts.catalog_finalize --profile {profile}":
                        prepared = True
                if "python -m unittest discover -s tests" in line and " -p " not in line:
                    self.assertTrue(prepared,f"{path.name}: full suite without lifecycle preparation")

    def test_intermediate_profiles_precede_their_validated_publication(self):
        workflows = ROOT / ".github" / "workflows"
        refresh = (workflows / "refresh-catalog.yml").read_text(encoding="utf-8")
        acquisition, recovery = refresh.split("\n  recover_from_checkpoint:", 1)
        cached = (workflows / "publish-cached-catalog.yml").read_text(encoding="utf-8")
        for source, profile, boundary in (
            (acquisition, "early-cached", "id: cached_publication"),
            (acquisition, "early-verified", "id: early_verified_publish"),
            (cached, "promote-cached", "python -m scripts.catalog_finalize --profile cached\n"),
            (recovery, "recovery-prepare", "python -m scripts.catalog_finalize --profile recovery\n"),
        ):
            with self.subTest(profile=profile):
                token = f"python -m scripts.catalog_finalize --profile {profile}\n"
                self.assertEqual(source.count(token), 1)
                self.assertLess(source.index(token), source.index(boundary))

    def test_unknown_profile_rejected(self):
        with self.assertRaises(ValueError):
            commands_for("invalid")


if __name__ == "__main__":
    unittest.main()
