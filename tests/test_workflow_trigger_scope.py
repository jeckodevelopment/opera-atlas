"""The slow catalog and fast publisher must not rerun for diagnostics-only edits."""
from pathlib import Path
import unittest
from tests.workflow_contracts import expand_catalog_commands

ROOT = Path(__file__).resolve().parents[1] / ".github" / "workflows"


def push_paths(name: str) -> list[str]:
    contents = (ROOT / name).read_text(encoding="utf-8").splitlines()
    begin = contents.index("  push:")
    end = next(i for i in range(begin + 1, len(contents))
               if contents[i] and not contents[i].startswith(" "))
    segment = contents[begin:end]
    return [row.strip()[3:-1] for row in segment if row.strip().startswith("- '") and row.endswith("'")]


def github_path_match(path: str, globs: list[str]) -> bool:
    # Minimal evaluator for the anchored patterns used in these workflows.
    import fnmatch
    matched = False
    for pattern in globs:
        exclude = pattern.startswith("!")
        pattern = pattern.removeprefix("!")
        if fnmatch.fnmatchcase(path, pattern):
            matched = not exclude
    return matched


class TriggerScopeTests(unittest.TestCase):
    def test_full_acquisition_ignores_pure_diagnostic_changes(self):
        patterns = push_paths("refresh-catalog.yml")
        for path in (
            "scripts/pipeline_operations_health.py",
            "scripts/push_pipeline_operations_health.py",
            "scripts/audit_public_atlas.py",
            "scripts/push_live_publication_audit.py",
            "scripts/recover_source_evidence.py",
            "scripts/safe_push_catalog.py",
            "tests/test_pipeline_operations_health.py",
            "tests/test_diagnostics_lifecycle.py",
        ):
            with self.subTest(path=path):
                self.assertFalse(github_path_match(path, patterns))
        for path in (
            "opera_atlas/modena_opera_parser.py",
            "scripts/collect_candidate_details.py",
            "scripts/auto_catalogue.py",
            "data/season-index-config.json",
            "data/verified-work-authority-seeds.json",
            "tests/test_auto_catalogue.py",
            "tests/test_candidate_detail_evidence.py",
        ):
            with self.subTest(path=path):
                self.assertTrue(github_path_match(path, patterns))

    def test_catalog_refresh_reconciles_pending_queue_before_strict_check(self):
        # Approved source exclusions can change while the committed candidate
        # registry is still a cached snapshot from an earlier refresh.
        # Regeneration must precede the consistency assertion, otherwise
        # refresh aborts before it can acquire and publish the new catalog.
        workflow=(ROOT / "refresh-catalog.yml").read_text(encoding="utf-8")
        header=expand_catalog_commands(workflow).split(
            "      - name: Validate current public catalog before acquisition",1)[1]
        validation=header.split("      - name: Collect San Carlo secondary candidates",1)[0]
        regenerate="python -m scripts.reconcile_published_candidates\n"
        verify="python -m scripts.reconcile_published_candidates --check"
        self.assertIn(regenerate,validation)
        self.assertIn(verify,validation)
        self.assertLess(validation.index(regenerate),validation.index(verify))
        self.assertLess(validation.index(verify),
                        validation.index("python -m scripts.publish_work_editorial --check"))

    def test_cached_publication_ignores_observability_but_keeps_facts(self):
        patterns = push_paths("publish-cached-catalog.yml")
        for path in ("scripts/pipeline_operations_health.py",
                     "scripts/push_pipeline_operations_health.py",
                     "scripts/audit_public_atlas.py",
                     "scripts/push_live_publication_audit.py"):
            self.assertFalse(github_path_match(path, patterns), path)
        for path in ("scripts/publish_cached_known.py",
                     "data/candidate-detail-evidence.json",
                     "data/verified-ticketing-art.json",
                     "opera_atlas/modena_opera_parser.py"):
            self.assertTrue(github_path_match(path, patterns), path)

    def test_reviewed_nonopera_decisions_only_trigger_cached_publication(self):
        path = "data/reviewed-non-opera-candidates.json"
        self.assertFalse(github_path_match(path, push_paths("refresh-catalog.yml")))
        self.assertTrue(github_path_match(path, push_paths("publish-cached-catalog.yml")))

    def test_frontend_deploy_only_runs_for_site_changes(self):
        patterns = push_paths("deploy-atlas.yml")
        for path in ("tests/test_workflow_trigger_scope.py",
                     "tests/test_diagnostics_lifecycle.py",
                     "tests/test_auto_catalogue.py"):
            with self.subTest(path=path):
                self.assertFalse(github_path_match(path, patterns))
        for path in ("site/index.html", "site/app.js", "site/styles.css",
                     "site/.htaccess", "scripts/deploy_atlas_sftp.py"):
            with self.subTest(path=path):
                self.assertTrue(github_path_match(path, patterns))


    def test_catalog_recovery_uses_committed_checkpoints_without_recrawl(self):
        workflow = (ROOT / "refresh-catalog.yml").read_text(encoding="utf-8")
        self.assertIn("recover_from_checkpoint:", workflow)
        acquisition, recovery = workflow.split("\n  recover_from_checkpoint:", 1)
        # A deferred write must not dispatch another 75-minute acquisition.
        self.assertNotIn("event_type=catalog-refresh-retry", acquisition)
        self.assertIn("needs.update.outputs.recovery_required == 'true'", recovery)
        self.assertIn("needs.update.result == 'failure'", recovery)
        self.assertIn("ref: main", recovery)
        self.assertNotIn("--allow-network", recovery)
        self.assertNotIn("scripts.daily_ingest", recovery)
        self.assertIn("python -m unittest discover -s tests -v", recovery)
        self.assertIn("python -m scripts.safe_push_catalog", recovery)
        self.assertLess(
            recovery.index("python -m unittest discover -s tests -v"),
            recovery.index("git commit -m"))

    def test_saved_acquisition_checkpoint_can_be_replayed_without_web_scan(self):
        path=".github/workflows/publish-cached-catalog.yml"
        patterns=push_paths("refresh-catalog.yml")
        self.assertFalse(github_path_match(path,patterns))
        self.assertFalse(github_path_match("tests/test_rome_three_editorial_cards.py",patterns))
        workflow=(ROOT / "publish-cached-catalog.yml").read_text(encoding="utf-8")
        self.assertIn("run-id: ${{ inputs.recovery_run_id }}",workflow)
        self.assertIn("name: atlas-evidence-handoff-${{ inputs.recovery_attempt }}",workflow)
        self.assertIn("github-token: ${{ github.token }}",workflow)
        replay=workflow.split('if [ -z "${RECOVERY_RUN_ID:-}" ]; then',1)[1].split("            else",1)[1].split("            fi",1)[0]
        self.assertIn("scripts.recover_source_evidence import",replay)
        self.assertIn("--profile recovery",replay)
        self.assertIn("python -m unittest discover -s tests -v",replay)
        self.assertNotIn("--allow-network",replay)
        self.assertLess(replay.index("python -m unittest"),replay.index("git add"))
        self.assertIn("test -f",replay)
        self.assertIn("scripts.stage_recovery_feed",replay)

    def test_catalog_validation_jobs_install_image_dependency_before_tests(self):
        # The full suite imports PIL even in jobs that never acquire media.
        refresh = (ROOT / "refresh-catalog.yml").read_text(encoding="utf-8")
        acquisition, recovery = refresh.split("\n  recover_from_checkpoint:", 1)
        cached = (ROOT / "publish-cached-catalog.yml").read_text(encoding="utf-8")
        ci = (ROOT / "python-tests.yml").read_text(encoding="utf-8")
        install = "python -m pip install 'Pillow==12.0.0'"
        suite = "python -m unittest discover -s tests -v"
        for name, job in (("acquisition", acquisition), ("recovery", recovery),
                          ("cached publication", cached), ("python CI", ci)):
            with self.subTest(job=name):
                self.assertIn(install, job)
                self.assertIn(suite, job)
                self.assertLess(job.index(install), job.index(suite))

        # Targeted recovery workflows also import PIL through the full suite.
        for workflow in ("reconcile-petruzzelli-backlog.yml",
                         "reconcile-roma-backlog.yml",
                         "reconcile-reggio-backlog.yml"):
            with self.subTest(workflow=workflow):
                job = (ROOT / workflow).read_text(encoding="utf-8")
                preflight = "python -m unittest discover -s tests -q"
                self.assertIn(install, job)
                self.assertIn(preflight, job)
                self.assertLess(job.index(install), job.index(preflight))

    def test_every_full_suite_job_installs_image_dependency(self):
        install = "python -m pip install 'Pillow==12.0.0'"
        for path in ROOT.glob("*.yml"):
            prepared = False
            for line in path.read_text(encoding="utf-8").splitlines():
                if line.startswith("  ") and not line.startswith("   ") and line.strip().endswith(":"):
                    prepared = False
                if install in line:
                    prepared = True
                if "python -m unittest discover -s tests" in line and " -p " not in line:
                    self.assertTrue(prepared,f"{path.name}: full suite without image dependency")

    def test_targeted_recovery_and_probe_workflows_are_manual_only(self):
        # Recovery/probes are operator tools, not extra canonical writers on
        # shared parser changes. Routine discovery remains in the core jobs.
        for name in (
            "probe-cosenza-inprimafila.yml", "source-probe.yml",
            "san-carlo-dry-run.yml", "san-carlo-secondary-dry-run.yml",
            "reconcile-petruzzelli-backlog.yml", "reconcile-reggio-backlog.yml",
            "reconcile-roma-backlog.yml", "review-pordenone-udine.yml",
            "recover-2026-mass-scan.yml", "camogli-connector-smoke.yml",
            "festival-verdi-live.yml", "san-carlo-independent-check.yml",
            "audit-recite-2026.yml", "city-coverage-audit.yml",
            *(path.name for path in sorted(ROOT.glob("audit-2026-*.yml"))),
        ):
            with self.subTest(workflow=name):
                lines = (ROOT / name).read_text(encoding="utf-8").splitlines()
                start = lines.index("on:")
                end = next(i for i in range(start + 1, len(lines))
                           if lines[i] and not lines[i].startswith((" ", "#")))
                triggers = [line.strip() for line in lines[start + 1:end]
                            if line.startswith("  ") and not line.startswith("   ")]
                self.assertEqual(["workflow_dispatch:"], triggers)

    def test_deploy_media_helpers_do_not_start_catalog_writers(self):
        for workflow in ("refresh-catalog.yml","publish-cached-catalog.yml"):
            patterns=push_paths(workflow)
            for path in ("scripts/reviewed_venue_media.py","scripts/incremental_atlas_sftp.py",
                         "scripts/finalize_atlas_release_media.py","scripts/stage_atlas_release_media.py",
                         "scripts/stage_site_work_artwork.py","scripts/verify_public_work_artwork.py"):
                self.assertFalse(github_path_match(path,patterns), (workflow,path))
            self.assertTrue(github_path_match("scripts/collect_candidate_details.py",patterns))

    def test_source_changes_have_one_discovery_workflow_on_push(self):
        patterns = push_paths("refresh-catalog.yml")
        for path in ("scripts/discover_season_indexes.py",
                     "data/season-index-config.json",
                     "data/season-lifecycle-policy.json",
                     "opera_atlas/rovigo_opera_parser.py",
                     "opera_atlas/modena_opera_parser.py",
                     "opera_atlas/napoli_san_carlo.py"):
            self.assertTrue(github_path_match(path, patterns), path)
        source = (ROOT / "refresh-source-health.yml").read_text(encoding="utf-8")
        trigger = source.split("on:\n", 1)[1].split("permissions:", 1)[0]
        self.assertIn("workflow_dispatch:", trigger)
        self.assertIn("schedule:", trigger)
        self.assertNotIn("push:", trigger)
        self.assertNotIn("repository_dispatch:", trigger)


if __name__ == "__main__":
    unittest.main()
