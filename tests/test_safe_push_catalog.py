"""Real local Git races: no force push, safe rebase, and stale-data deferral."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import unittest
import os
from unittest.mock import patch
from scripts import safe_push_catalog

from scripts.safe_push_catalog import safe_push, source_affecting

def execute(repo:Path,*args:str)->str:
    command=subprocess.run(["git",*args],cwd=repo,text=True,
                           capture_output=True,check=False)
    if command.returncode:
        raise AssertionError(command.stderr)
    return command.stdout.strip()

class SafePushTests(unittest.TestCase):
    def setup_repos(self,tmp):
        root=Path(tmp)
        remote=root/"remote.git"
        remote.mkdir()
        execute(root,"init","--bare","-b","main",str(remote))
        base=root/"base"
        base.mkdir()
        execute(base,"init","-b","main")
        execute(base,"config","user.email","atlas-tests@example.invalid")
        execute(base,"config","user.name","Atlas Test")
        execute(base,"remote","add","origin",str(remote))
        for filename,value in {
            "data/catalog.json":"{}\n",
            "scripts/adapter.py":"BASE=True\n",
            "docs/notes.md":"Original notes\n"}.items():
            target=base/filename
            target.parent.mkdir(exist_ok=True)
            target.write_text(value)
        execute(base,"add",".")
        execute(base,"commit","-m","initial")
        execute(base,"push","-u","origin","main")
        pub=root/"publisher"
        writer=root/"writer"
        execute(root,"clone","--branch","main",str(remote),str(pub))
        execute(root,"clone","--branch","main",str(remote),str(writer))
        for repo in (pub,writer):
            execute(repo,"config","user.email","atlas-tests@example.invalid")
            execute(repo,"config","user.name","Atlas Test")
        (pub/"data/catalog.json").write_text('{"new":"recite"}\n')
        execute(pub,"add",".")
        execute(pub,"commit","-m","data catalog refresh")
        return pub,writer,remote

    def test_only_unrelated_docs_changed_upstream_rebases_then_publishes(self):
        with TemporaryDirectory() as tmp:
            pub,writer,remote=self.setup_repos(tmp)
            (writer/"docs/notes.md").write_text("New documentation\n")
            execute(writer,"add",".")
            execute(writer,"commit","-m","documentation update")
            execute(writer,"push","origin","main")
            validations=[]
            result=safe_push(pub,verify=lambda _:validations.append(True))
            self.assertEqual(result,"published")
            self.assertEqual(validations,[True])
            clone=Path(tmp)/"proof"
            execute(Path(tmp),"clone","-b","main",str(remote),str(clone))
            self.assertEqual((clone/"data/catalog.json").read_text(),
                             '{"new":"recite"}\n')
            self.assertEqual((clone/"docs/notes.md").read_text(),
                             "New documentation\n")

    def test_disjoint_observation_commit_rebases_without_overwriting_evidence(self):
        with TemporaryDirectory() as tmp:
            pub,writer,remote=self.setup_repos(tmp)
            evidence="data/pipeline-publication-observations.json"
            (writer/evidence).write_text('{"checked":1}\n')
            execute(writer,"add",".")
            execute(writer,"commit","-m","independent observation")
            execute(writer,"push","origin","main")
            self.assertEqual(safe_push(pub,verify=lambda _:None),"published")
            clone=Path(tmp)/"proof"
            execute(Path(tmp),"clone","-b","main",str(remote),str(clone))
            self.assertEqual((clone/evidence).read_text(),'{"checked":1}\n')
            self.assertEqual((clone/"data/catalog.json").read_text(),'{"new":"recite"}\n')

    def test_same_observational_output_never_rebases_over_concurrent_update(self):
        with TemporaryDirectory() as tmp:
            pub,writer,_=self.setup_repos(tmp)
            evidence="data/pipeline-publication-observations.json"
            execute(pub,"reset","--hard","HEAD^")
            for repo,stamp in ((pub,1),(writer,2)):
                (repo/evidence).write_text(str(stamp)+"\n")
                execute(repo,"add",".")
                execute(repo,"commit","-m","observation")
            execute(writer,"push","origin","main")
            self.assertEqual(safe_push(pub,verify=lambda _:self.fail("overlap")),"deferred")

    def test_partial_checkpoint_with_pending_tracked_changes_defers_without_loss(self):
        for staged in (False, True):
            with self.subTest(staged=staged), TemporaryDirectory() as tmp:
                pub,writer,remote=self.setup_repos(tmp)
                pending=pub/"scripts/adapter.py"
                pending.write_text("PENDING=True\n")
                if staged:
                    execute(pub,"add","scripts/adapter.py")
                before=execute(pub,"status","--porcelain")
                head=execute(pub,"rev-parse","HEAD")
                (writer/"docs/notes.md").write_text("Concurrent documentation\n")
                execute(writer,"add",".")
                execute(writer,"commit","-m","documentation update")
                execute(writer,"push","origin","main")
                self.assertEqual(safe_push(pub,verify=lambda _:self.fail(
                    "must not rebase a partial checkpoint")),"deferred")
                self.assertEqual(execute(pub,"rev-parse","HEAD"),head)
                self.assertEqual(execute(pub,"status","--porcelain"),before)
                self.assertEqual(pending.read_text(),"PENDING=True\n")
                self.assertEqual(execute(writer,"show","HEAD:data/catalog.json"),"{}")

    def test_source_health_rebase_across_disjoint_canonical_catalog_update(self):
        from scripts.safe_push_catalog import source_health_conflicting
        with TemporaryDirectory() as tmp:
            pub,writer,remote=self.setup_repos(tmp)
            # Simulate a source checkpoint under data/ while the canonical
            # catalog is updated by another workflow.
            execute(pub,"restore","--source","HEAD^","data/catalog.json")
            (pub/"data/season-index-health.json").write_text('{"sources":[]}')
            execute(pub,"add",".")
            execute(pub,"commit","--amend","--no-edit")
            (writer/"data/catalog.json").write_text('{"new":"recite"}\\n')
            execute(writer,"add",".")
            execute(writer,"commit","-m","canonical recite")
            execute(writer,"push","origin","main")
            checked=[]
            result=safe_push(pub,verify=lambda _:checked.append(True),
                             conflict_checker=source_health_conflicting)
            self.assertEqual(result,"published")
            self.assertEqual(checked,[True])
            clone=Path(tmp)/"proof"
            execute(Path(tmp),"clone","-b","main",str(remote),str(clone))
            self.assertEqual((clone/"data/catalog.json").read_text(),
                             '{"new":"recite"}\\n')
            self.assertEqual((clone/"data/season-index-health.json").read_text(),
                             '{"sources":[]}')

    def test_source_health_rejects_concurrent_scanner_or_same_checkpoint(self):
        from scripts.safe_push_catalog import source_health_conflicting
        for changed in ("scripts/adapter.py","data/season-index-health.json"):
            with self.subTest(path=changed), TemporaryDirectory() as tmp:
                pub,writer,remote=self.setup_repos(tmp)
                execute(pub,"restore","--source","HEAD^","data/catalog.json")
                source=pub/"data/season-index-health.json"
                source.write_text('{"scan":"new"}')
                execute(pub,"add",".")
                execute(pub,"commit","--amend","--no-edit")
                target=writer/changed
                target.parent.mkdir(parents=True,exist_ok=True)
                target.write_text("upstream changed")
                execute(writer,"add",".")
                execute(writer,"commit","-m","concurrent source update")
                execute(writer,"push","origin","main")
                self.assertEqual(safe_push(pub,verify=lambda _:self.fail("unsafe"),
                                           conflict_checker=source_health_conflicting),
                                 "deferred")

    def test_source_health_conflict_classifier_is_scoped(self):
        from scripts.safe_push_catalog import source_health_conflicting
        self.assertFalse(source_health_conflicting([
            "data/verified-launch-catalog.json",
            "data/identity-registry.json",
        ]))
        for unsafe in ("site/performances.json", "data/candidate-detail-evidence.json",
                       "data/season-index-candidates.json",
                       "data/season-index-config.json",
                       "public/catalog/source-automation.json",
                       "scripts/source_automation.py",
                       "opera_atlas/controlled_fetch.py"):
            self.assertTrue(source_health_conflicting([unsafe]),unsafe)

    def test_new_parser_in_upstream_defers_stale_catalog_commit(self):
        with TemporaryDirectory() as tmp:
            pub,writer,remote=self.setup_repos(tmp)
            (writer/"scripts/adapter.py").write_text("NEW_ADAPTER=True\n")
            execute(writer,"add",".")
            execute(writer,"commit","-m","new parser")
            execute(writer,"push","origin","main")
            result=safe_push(pub,verify=lambda _:self.fail("must not validate stale data"))
            self.assertEqual(result,"deferred")
            clone=Path(tmp)/"proof"
            execute(Path(tmp),"clone","-b","main",str(remote),str(clone))
            self.assertEqual((clone/"data/catalog.json").read_text(),"{}\n")
            self.assertEqual((clone/"scripts/adapter.py").read_text(),"NEW_ADAPTER=True\n")

    def test_multiple_unpublished_catalog_commits_and_new_main_defer_cleanly(self):
        with TemporaryDirectory() as tmp:
            pub,writer,remote=self.setup_repos(tmp)
            # The refresh generated more than one local commit while another
            # change reached main; HEAD^ is no longer on origin/main.
            (pub/"docs/notes.md").write_text("Local note\n")
            execute(pub,"add",".")
            execute(pub,"commit","-m","local post-checkpoint note")
            (writer/"scripts/adapter.py").write_text("NEW_ADAPTER=True\n")
            execute(writer,"add",".")
            execute(writer,"commit","-m","concurrent adapter")
            execute(writer,"push","origin","main")
            result=safe_push(pub,verify=lambda _:self.fail(
                "must not rebase or publish stale catalog"))
            self.assertEqual(result,"deferred")
            clone=Path(tmp)/"proof"
            execute(Path(tmp),"clone","-b","main",str(remote),str(clone))
            self.assertEqual((clone/"data/catalog.json").read_text(),"{}\n")
            self.assertEqual((clone/"scripts/adapter.py").read_text(),
                             "NEW_ADAPTER=True\n")

    def test_deferred_push_emits_workflow_retry_output(self):
        with TemporaryDirectory() as tmp:
            output=Path(tmp)/"github_output"
            for result,expected in (("deferred","deferred=true\n"),
                                    ("published","deferred=false\n")):
                output.write_text("")
                # The full suite also runs inside a real acquisition after a
                # checkpoint has been deferred. Never inherit its state or
                # append test results to the real runner's GITHUB_ENV.
                with patch.dict(os.environ,{"GITHUB_OUTPUT":str(output),
                                             "GITHUB_ENV":str(Path(tmp)/"github_env"),
                                             "ATLAS_DEFER_REMAINING_CHECKPOINTS":"false",
                                             "ATLAS_CHECKPOINT_PUSH_DEFERRED":"false"}):
                    with patch.object(safe_push_catalog,"safe_push",return_value=result) as push:
                        safe_push_catalog.main()
                        push.assert_called_once()
                self.assertEqual(output.read_text(),expected)

    def test_acquisition_preserves_later_checkpoints_without_repeated_pushes(self):
        with TemporaryDirectory() as tmp:
            output=Path(tmp)/"github_output"
            env=Path(tmp)/"github_env"
            with patch.dict(os.environ,{"GITHUB_OUTPUT":str(output),
                                         "GITHUB_ENV":str(env),
                                         "ATLAS_DEFER_REMAINING_CHECKPOINTS":"true",
                                         "ATLAS_CHECKPOINT_PUSH_DEFERRED":"false"}):
                with patch.object(safe_push_catalog,"safe_push",return_value="deferred") as push:
                    safe_push_catalog.main()
                    self.assertEqual(env.read_text(),"ATLAS_CHECKPOINT_PUSH_DEFERRED=true\n")
                    self.assertEqual(output.read_text(),"deferred=true\n")
                    os.environ["ATLAS_CHECKPOINT_PUSH_DEFERRED"]="true"
                    output.write_text("")
                    safe_push_catalog.main()
                    self.assertEqual(output.read_text(),"deferred=true\n")
                    push.assert_called_once()

    def test_recovery_and_health_pushes_do_not_inherit_acquisition_deferral(self):
        with TemporaryDirectory() as tmp:
            output=Path(tmp)/"github_output"
            with patch.dict(os.environ,{"GITHUB_OUTPUT":str(output),
                                         "ATLAS_CHECKPOINT_PUSH_DEFERRED":"true",
                                         "ATLAS_DEFER_REMAINING_CHECKPOINTS":"false"}):
                with patch.object(safe_push_catalog,"safe_push",return_value="published") as push:
                    safe_push_catalog.main()
                    self.assertEqual(output.read_text(),"deferred=false\n")
                    os.environ["ATLAS_DEFER_REMAINING_CHECKPOINTS"]="true"
                    output.write_text("")
                    safe_push_catalog.main(["--source-health"])
                    self.assertEqual(output.read_text(),"deferred=false\n")
                    self.assertEqual(push.call_count,2)

    def test_sensitive_prefixes_cover_registry_catalog_and_code(self):
        self.assertTrue(source_affecting(["data/identity-registry.json"]))
        self.assertTrue(source_affecting(["public/catalog/v2/manifest.json"]))
        self.assertTrue(source_affecting(["opera_atlas/national_detail_parser.py"]))
        self.assertFalse(source_affecting(["docs/SOURCE_ONBOARDING.md"]))
        self.assertFalse(source_affecting(["site/logo.svg"]))
if __name__=="__main__":
    unittest.main()
