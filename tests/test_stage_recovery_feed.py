"""Recovery must persist newly generated immutable blobs, not arbitrary files."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.publish_catalog_v2 import CHANNELS
from scripts.stage_recovery_feed import recovery_paths, main, ROOT


class StageRecoveryFeedTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.public=self.root/"public/catalog/v2"
        (self.public/"data").mkdir(parents=True)
        self.manifest={"schema_version":2,"files":{}}
        for channel in CHANNELS:
            content=json.dumps({channel:[]}).encode()
            digest=hashlib.sha256(content).hexdigest()
            name=f"data/{channel}.{digest[:16]}.json"
            (self.public/name).write_bytes(content)
            self.manifest["files"][channel]={"path":name,"sha256":digest,"count":0}
        self.save()

    def save(self):
        (self.public/"manifest.json").write_text(json.dumps(self.manifest))

    def test_only_manifest_referenced_blobs_staged(self):
        (self.public/"data/unrelated.json").write_text("{}")
        expected=[f"public/catalog/v2/{self.manifest['files'][key]['path']}" for key in CHANNELS]
        self.assertEqual(recovery_paths(self.root),expected)
        with patch("scripts.stage_recovery_feed.ROOT",self.root), \
             patch("scripts.stage_recovery_feed.subprocess.run") as run:
            main()
        run.assert_called_once_with(["git","add","--",*expected],cwd=self.root,check=True)

    def test_missing_corrupt_or_unexpected_blob_fails_closed(self):
        entry=self.manifest["files"][CHANNELS[0]]
        path=self.public/entry["path"]
        content=path.read_bytes()
        path.unlink()
        with self.assertRaises(ValueError):
            recovery_paths(self.root)
        path.write_bytes(b"corrupt")
        with self.assertRaises(ValueError):
            recovery_paths(self.root)
        path.write_bytes(content)
        entry["path"]="../unexpected.json"
        self.save()
        with self.assertRaises(ValueError):
            recovery_paths(self.root)

    def test_recovery_stages_blobs_after_tests_before_commit(self):
        workflow=(ROOT/".github/workflows/refresh-catalog.yml").read_text()
        recovery=workflow.split("\n  recover_from_checkpoint:",1)[1]
        stage=recovery.index("python -m scripts.stage_recovery_feed")
        self.assertLess(recovery.index("python -m unittest discover -s tests -v"),stage)
        self.assertLess(stage,recovery.index("git commit -m"))
        self.assertNotIn("--allow-network",recovery)


if __name__=="__main__":
    unittest.main()
