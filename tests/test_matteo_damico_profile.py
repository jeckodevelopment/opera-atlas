"""The approved D’Amico portrait is transcoded for Atlas, not exported."""
import hashlib
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PIL import Image

from scripts import stage_composer_media as media
from scripts.publish_integration_index import build


ROOT = Path(__file__).resolve().parents[1]
CID = "oa-c-000081"


class MatteoDAmicoProfileTests(unittest.TestCase):
    def test_public_profile_and_work_link(self):
        index = build(ROOT, "a" * 40)
        entities = {e["id"]: e for e in index["entities"]}
        self.assertEqual(entities["oa-w-000141"]["composer_ids"], [CID])
        self.assertEqual(entities[CID]["url"], "https://opera.plus/atlas/compositori/matteo-d-amico/")
        profile = json.loads((ROOT / "site/composer-profiles.json").read_text())["profiles"][CID]
        self.assertIn("La vita nuda", profile["biography"])
        self.assertTrue(profile["sources"])

    def test_stage_exact_photo_as_local_webp(self):
        buffer = io.BytesIO()
        Image.new("RGB", (48, 32)).save(buffer, "JPEG")
        raw = buffer.getvalue()
        with TemporaryDirectory() as tmp:
            with patch.object(media, "DAMICO_PORTRAIT_SHA256", hashlib.sha256(raw).hexdigest()):
                manifest = {"portraits": {}}
                media.stage_damico_portrait(Path(tmp), manifest, download=lambda: raw)
                record = manifest["portraits"][CID]
                with Image.open(Path(tmp) / record["path"].removeprefix("/atlas/")) as picture:
                    self.assertEqual(picture.format, "WEBP")
                self.assertEqual(record["usage_scope"], "site_only")
                self.assertTrue(record["original_url"].endswith("/Img/matteo04.jpg"))
                with self.assertRaisesRegex(ValueError, "checksum"):
                    media.stage_damico_portrait(Path(tmp), {"portraits": {}}, download=lambda: raw+b"x")


if __name__ == "__main__":
    unittest.main()
