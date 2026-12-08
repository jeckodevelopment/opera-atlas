import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest

from PIL import Image

from scripts import stage_composer_media as media


class ReviewedProfileMediaTests(unittest.TestCase):
    def test_chailly_is_linked_to_his_opera_and_has_credited_source(self):
        cid = "oa-c-000083"
        registry = json.loads((media.ROOT / "data/composer-registry.json").read_text())
        self.assertIn({"id": cid, "name": "Luciano Chailly", "aliases": [], "url": None},
                      registry["composers"])
        self.assertEqual(registry["work_composers"]["oa-w-000159"], [cid])
        self.assertEqual(media.REVIEWED_PROFILE_MEDIA[cid]["media_kind"], "portrait")
        self.assertIn("Archivio provinciale di Trento",
                      media.REVIEWED_PROFILE_MEDIA[cid]["credit"])

    def test_cavalli_has_a_labeled_document_not_a_misattributed_portrait(self):
        cid = "oa-c-000082"
        registry = json.loads((media.ROOT / "data/composer-registry.json").read_text())
        self.assertEqual(registry["work_composers"]["oa-w-000157"], [cid])
        record = media.REVIEWED_PROFILE_MEDIA[cid]
        self.assertEqual(record["media_kind"], "archival_document")
        self.assertIn("Frontespizio", record["alt"])
        self.assertIn("musschatz.19860", record["credit"])

    def test_exact_reviewed_images_render_locally_and_reject_wrong_bytes(self):
        raw = io.BytesIO()
        Image.new("RGB", (43, 29)).save(raw, "JPEG")
        data = raw.getvalue()
        with tempfile.TemporaryDirectory() as folder:
            for cid, candidate in media.REVIEWED_PROFILE_MEDIA.items():
                manifest = {"portraits": {}}
                root = Path(folder)
                with self.assertRaisesRegex(ValueError, "checksum"):
                    media.stage_reviewed_profile_media(root, manifest, cid, candidate,
                                                       download=lambda *_: (data, "image/jpeg"))
                self.assertEqual(manifest["portraits"], {})
                pinned = {**candidate, "original_sha256": hashlib.sha256(data).hexdigest()}
                media.stage_reviewed_profile_media(root, manifest, cid, pinned,
                                                   download=lambda *_: (data, "image/jpeg"))
                published = manifest["portraits"][cid]
                self.assertEqual(published["usage_scope"], "site_only")
                self.assertEqual(published["media_kind"], candidate["media_kind"])
                self.assertEqual(published["source_url"], candidate["source_url"])
                with Image.open(root / published["path"].removeprefix("/atlas/")) as webp:
                    self.assertEqual((webp.format, webp.size), ("WEBP", (43, 29)))
