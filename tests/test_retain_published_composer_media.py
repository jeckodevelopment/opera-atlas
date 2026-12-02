import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image
from scripts import stage_composer_media as media
from scripts.incremental_atlas_sftp import MANIFEST
from test_incremental_atlas_sftp import FakeSFTP


class RetainPublishedComposerMedia(unittest.TestCase):
    def test_exact_previous_release_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            destination = root / "release"
            destination.mkdir()
            remote = root / "server"
            remote.mkdir()
            sftp = FakeSFTP(remote)
            sftp.mkdir("/atlas")
            cid = "oa-c-000002"
            pin = next(p for p in media.RESIDUAL_EDITORIAL if p['id'] == cid)
            record = {k: v for k, v in pin.items() if k not in ("id", "registry", "collection", "mode")}
            record.update(author="Fixture author", credit="Fixture credit", alt="Fixture portrait",
                          name="Fixture", preserve_integrity=True, media_kind="portrait")
            data = root / pin["registry"]
            data.parent.mkdir(parents=True)
            data.write_text(json.dumps({"images": {cid: record}}))
            buffer = io.BytesIO()
            Image.new("RGB", (3, 3)).save(buffer, "PNG")
            payload = buffer.getvalue()
            sha = hashlib.sha256(payload).hexdigest()
            rel = "assets/images/media/" + sha + ".png"
            previous = {"schema_version": 1, "portraits": {cid: {**record,
                "url": "/atlas/" + rel, "path": "/atlas/" + rel, "original_url": record["url"],
                "sha256": sha, "bytes": len(payload), "usage_scope": "site_only", "modifications": ""}}}
            raw = json.dumps(previous).encode()
            (remote / "atlas/composer-local-media.json").write_bytes(raw)
            image = remote / "atlas" / rel
            image.parent.mkdir(parents=True)
            image.write_bytes(payload)
            (remote / "atlas" / MANIFEST).write_text(json.dumps({"schema_version": 1, "files": {
                "composer-local-media.json": hashlib.sha256(raw).hexdigest(), rel: sha}}))
            path = destination / "composer-local-media.json"
            def run():
                path.write_text(json.dumps({"schema_version": 1, "portraits": {}}))
                with patch.object(media, "ROOT", root):
                    media.restore_published_editorial(destination, sftp, "/atlas")
                return json.loads(path.read_text())["portraits"]
            self.assertEqual(run()[cid]["url"], "/atlas/" + rel)
            self.assertEqual((destination / rel).read_bytes(), payload)
            record["credit"] = "Changed source metadata"
            data.write_text(json.dumps({"images": {cid: record}}))
            self.assertNotIn(cid, run())
            record["credit"] = "Fixture credit"
            data.write_text(json.dumps({"images": {cid: record}}))
            image.write_bytes(b"X" * len(payload))
            self.assertNotIn(cid, run())
            image.write_bytes(payload)
            (remote / "atlas/composer-local-media.json").write_bytes(raw + b" ")
            self.assertNotIn(cid, run())
