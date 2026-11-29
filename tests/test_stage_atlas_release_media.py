import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from scripts.stage_atlas_release_media import stage


class ReleaseMediaTests(unittest.TestCase):
    def test_stage_and_reject_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive = root / "archive"
            archive.mkdir()
            destination = root / "release"
            destination.mkdir()
            record = {"path": "/atlas/assets/images/media/" + "a"*64 + ".webp"}
            original = archive / "image.webp"
            original.write_bytes(b"fixture")
            (archive / "media-manifest.json").write_text(json.dumps({"schema_version": 1, "entries": {"A": record}}))
            row = {"status": "original_ready", "asset": {**record, "archive_key": "A"}}
            preview = {"schema_version": 1, "resolutions": {"commons": {"A": row, "B": {"status": "unresolved"}}, "external": {"https://example.org/a": row}}}
            (archive / "media-resolution-preview.json").write_text(json.dumps(preview))
            with patch("scripts.stage_atlas_release_media.validate", return_value=original):
                public = stage(destination, archive)
                self.assertNotIn("B", public["commons"])
                self.assertEqual((destination / record["path"].removeprefix("/atlas/")).read_bytes(), b"fixture")
                row["asset"]["path"] = "/atlas/bad"
                (archive / "media-resolution-preview.json").write_text(json.dumps(preview))
                with self.assertRaises(ValueError):
                    stage(destination, archive)
