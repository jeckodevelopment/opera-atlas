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


    def test_work_binding_uses_exact_local_artwork_and_archive_credit(self):
        from scripts.stage_atlas_release_media import work_resolutions
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            name = "Kuzma petrov-vodkin, ritratto di anna akhmatova, 1922.JPG"
            local = "/atlas/assets/images/media/" + "a"*64 + ".webp"
            target = root / local.removeprefix("/atlas/")
            target.parent.mkdir(parents=True)
            target.write_bytes(b"fixture")
            record = {"path": local, "source_url": "https://commons.wikimedia.org/wiki/File:A.jpg",
                      "credit": "Verified source", "license": "Public Domain",
                      "license_url": "https://creativecommons.org/publicdomain/mark/1.0/"}
            registry = {"commons": {name: record}, "external": {}}
            posters = {"schema_version": 2, "works": {
                "oa-w-000149": {"work_id": "oa-w-000149", "kind": "archival_work_image",
                    "image_url": "https://commons.wikimedia.org/wiki/Special:Redirect/file/Kuzma_petrov-vodkin%2C_ritratto_di_anna_akhmatova%2C_1922.JPG?width=720",
                    "alt": "Anna Achmatova", "credit": "Old feed credit"},
                "oa-w-000150": {"work_id": "oa-w-000150", "kind": "official_production_image",
                    "image_url": "https://example.org/unresolved.jpg"}}}
            result = work_resolutions(root, registry, posters)
            self.assertEqual(set(result), {"oa-w-000149"})
            self.assertEqual(result["oa-w-000149"]["path"], local)
            self.assertEqual(result["oa-w-000149"]["credit"], "Verified source")
            self.assertEqual(result["oa-w-000149"]["alt"], "Anna Achmatova")
            target.unlink()
            with self.assertRaises(ValueError):
                work_resolutions(root, registry, posters)
