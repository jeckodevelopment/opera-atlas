"""Exercise the actual Actions shell step with controlled publication outcomes."""
from pathlib import Path
import os
import subprocess
import tempfile
import textwrap
import unittest

WORKFLOW = Path(__file__).resolve().parents[1] / ".github/workflows/publish-cached-catalog.yml"


class CachedPublicationRetryTests(unittest.TestCase):
    def execute(self, outcomes, *, validation_failure=False, recovery=False, artifact=True):
        step = WORKFLOW.read_text().split("id: commit_catalog", 1)[1]
        shell = textwrap.dedent(step.split("run: |\n", 1)[1])
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, body in {
                "git": """#!/bin/bash
echo "git $*" >> "$TRACE"
if [ "$1" = diff ]; then exit 1; fi
exit 0
""",
                "python": """#!/bin/bash
echo "python $*" >> "$TRACE"
if [ "$1 $2" = '-m unittest' ] && [ "$VALIDATION_FAILURE" = true ]; then exit 37; fi
if [ "$1 $2" = '-m scripts.safe_push_catalog' ]; then
  n=$(cat "$COUNTER")
  n=$((n+1))
  echo "$n" > "$COUNTER"
  result=$(sed -n "${n}p" "$OUTCOMES")
  [ -n "$result" ] || exit 38
  echo "deferred=$result" >> "$GITHUB_OUTPUT"
fi
""",
            }.items():
                command = root / name
                command.write_text(body)
                command.chmod(0o755)
            for name, value in {"counter": "0\n", "outcomes": "\n".join(outcomes)+"\n",
                                "trace": "", "output": "", "summary": ""}.items():
                (root / name).write_text(value)
            if recovery and artifact:
                handoff=root/"atlas-manual-handoff"/"atlas-evidence-handoff.json"
                handoff.parent.mkdir()
                handoff.write_text("{}")
            env = dict(os.environ, RECOVERY_RUN_ID="12345" if recovery else "",
                       RUNNER_TEMP=str(root), PATH=f"{root}:{os.environ['PATH']}",
                       TRACE=str(root/"trace"), COUNTER=str(root/"counter"),
                       OUTCOMES=str(root/"outcomes"), GITHUB_OUTPUT=str(root/"output"),
                       GITHUB_STEP_SUMMARY=str(root/"summary"),
                       VALIDATION_FAILURE=str(validation_failure).lower())
            result = subprocess.run(["bash", "-c", shell], cwd=root,
                                    env=env, text=True, capture_output=True)
            return result, (root/"trace").read_text(), (root/"output").read_text(), (root/"summary").read_text()

    def test_two_collisions_then_actual_success(self):
        result, trace, output, summary = self.execute(["true", "true", "false"])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(trace.count("git reset --hard origin/main"), 3)
        self.assertEqual(trace.count("python -m scripts.catalog_finalize --profile cached\n"), 3)
        self.assertEqual(trace.count("python -m unittest"), 6)
        self.assertEqual(output, "deferred=false\n")
        self.assertIn("tentativo 3/4", summary)

    def test_four_collisions_remain_a_visible_failure(self):
        result, trace, output, summary = self.execute(["true"]*4)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(trace.count("git reset --hard origin/main"), 4)
        self.assertEqual(output, "deferred=true\n")
        self.assertIn("Differita", summary)

    def test_validation_failure_never_commits_or_retries(self):
        result, trace, output, _ = self.execute([], validation_failure=True)
        self.assertEqual(result.returncode, 37)
        self.assertEqual(trace.count("git reset --hard origin/main"), 1)
        self.assertNotIn("git commit", trace)
        self.assertEqual(output, "")


    def test_explicit_recovery_uses_saved_artifact_on_every_retry(self):
        result, trace, output, _ = self.execute(["true","false"], recovery=True)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(trace.count("scripts.recover_source_evidence import"),2)
        self.assertEqual(trace.count("scripts.catalog_finalize --profile recovery\n"),2)
        self.assertEqual(trace.count("python -m unittest"),2)
        self.assertNotIn("--allow-network",trace)
        self.assertNotIn("scripts.publish_cached_known",trace)
        self.assertEqual(output,"deferred=false\n")

    def test_missing_requested_artifact_never_publishes(self):
        result, trace, output, _ = self.execute([], recovery=True, artifact=False)
        self.assertNotEqual(result.returncode,0)
        self.assertNotIn("scripts.recover_source_evidence import",trace)
        self.assertNotIn("git commit",trace)
        self.assertEqual(output,"")
