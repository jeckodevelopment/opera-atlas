import json
import os
from pathlib import Path
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from scripts import incremental_atlas_sftp as m


class FakeSFTP:
    def __init__(self, root):
        self.root = root
        self.puts = []
        self.removed = []
    def path(self, name):
        return self.root / name.lstrip("/")
    def lstat(self, name):
        s = self.path(name).lstat()
        return SimpleNamespace(st_mode=s.st_mode, st_size=s.st_size)
    def mkdir(self, name):
        self.path(name).mkdir()
    def open(self, name, mode):
        return self.path(name).open(mode)
    def put(self, local, remote, confirm=True):
        self.puts.append(remote)
        self.path(remote).write_bytes(Path(local).read_bytes())
    def rename(self, a, b):
        self.path(a).rename(self.path(b))
    def posix_rename(self, a, b):
        self.path(a).replace(self.path(b))
    def remove(self, path):
        self.removed.append(path)
        self.path(path).unlink()


class IncrementalDeployTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.folder = self.root / "build"
        self.folder.mkdir()
        self.server = self.root / "server"
        self.server.mkdir()
        self.sftp = FakeSFTP(self.server)
        self.sftp.mkdir("/atlas")
        self.patch = patch.object(m, "FILES", {"index.html", "app.js"})
        self.venue_patch = patch.object(m, "VENUE_ASSETS", set())
        self.venue_patch.start()
        self.addCleanup(self.venue_patch.stop)
        self.patch.start()
        self.addCleanup(self.patch.stop)
        self.write("index.html", b"index")
        self.write("app.js", b"js")
        for alias in m.REVIEWED_VENUE_ALIASES:
            self.write(alias, b"photo")
        self.write("opere/foo/index.html", b"foo")
        self.verified = []
    def write(self, name, data):
        p = self.folder / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
    def run_deploy(self, routes=("opere/foo/index.html",), **kw):
        return m.deploy(self.sftp, self.folder, "/atlas", routes,
                        verifier=lambda folder, names: self.verified.extend(names), **kw)
    def test_initial_noop_delta_and_cleanup(self):
        self.assertEqual(self.run_deploy()["uploaded"], 3 + len(m.REVIEWED_VENUE_ALIASES))
        for alias in m.REVIEWED_VENUE_ALIASES:
            self.assertEqual(self.sftp.path("/atlas/"+alias).read_bytes(),b"photo")
        count = len(self.sftp.puts)
        self.assertEqual(self.run_deploy()["uploaded"], 0)
        self.assertEqual(len(self.sftp.puts), count)
        self.sftp.path("/atlas/foreign.txt").write_text("keep")
        self.write("app.js", b"changed")
        self.write("opere/bar/index.html", b"bar")
        result = self.run_deploy(("opere/bar/index.html",))
        self.assertEqual(result, {"uploaded": 2, "unchanged": 1 + len(m.REVIEWED_VENUE_ALIASES), "removed": 1})
        self.assertFalse(self.sftp.path("/atlas/opere/foo/index.html").exists())
        self.assertEqual(self.sftp.path("/atlas/foreign.txt").read_text(), "keep")
    def test_content_addressed_asset_not_reuploaded(self):
        payload = b"example"
        name = "assets/images/media/" + m.digest(payload) + ".jpg"
        self.write(name, payload)
        self.assertEqual(self.run_deploy()["uploaded"], 4 + len(m.REVIEWED_VENUE_ALIASES))
        self.write("app.js", b"new")
        self.assertEqual(self.run_deploy()["uploaded"], 1)
    def test_reviewed_venue_asset_is_published(self):
        name = "assets/images/venues/oa-vd-000071.webp"
        self.write(name, b"RIFFtestWEBP")
        with patch.object(m, "VENUE_ASSETS", {name}):
            self.assertTrue(m.owned(name))
            self.assertEqual(self.run_deploy()["uploaded"], 4 + len(m.REVIEWED_VENUE_ALIASES))
            self.assertEqual(self.sftp.path("/atlas/" + name).read_bytes(), b"RIFFtestWEBP")
    def test_interrupted_verification_recovery(self):
        self.run_deploy()
        self.write("app.js", b"changed")
        def fail(folder, names):
            raise RuntimeError("verification failed")
        with self.assertRaises(RuntimeError):
            m.deploy(self.sftp, self.folder, "/atlas", ("opere/foo/index.html",), verifier=fail)
        self.assertTrue(self.sftp.path("/atlas/" + m.PENDING).exists())
        self.assertEqual(self.run_deploy()["uploaded"], 0)
        self.assertFalse(self.sftp.path("/atlas/" + m.PENDING).exists())
    def test_manifest_rejects_escape_and_symlinks(self):
        self.assertFalse(m.owned("../index.html"))
        self.assertFalse(m.owned("assets/images/media/arbitrary.jpg"))
        self.run_deploy()
        manifest = self.sftp.path("/atlas/" + m.MANIFEST)
        manifest.write_text(json.dumps({"schema_version": 1, "files": {"../index.html": "a"*64}}))
        with self.assertRaises(ValueError):
            self.run_deploy()
    def test_external_change_not_deleted(self):
        self.run_deploy()
        self.sftp.path("/atlas/opere/foo/index.html").write_bytes(b"external")
        with self.assertRaises(RuntimeError):
            self.run_deploy(())
        self.assertEqual(self.sftp.path("/atlas/opere/foo/index.html").read_bytes(), b"external")


if __name__ == "__main__":
    unittest.main()
