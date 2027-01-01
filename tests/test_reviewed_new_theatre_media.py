import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.deploy_atlas import stage_reviewed_venue_photos
from scripts.stage_site_work_artwork import acquire, approved_pins, exact

ROOT = Path(__file__).resolve().parents[1]


class ReviewedNewTheatreMediaTests(unittest.TestCase):
    def test_venue_photos_are_staged_with_verified_bytes(self):
        manifest = json.loads((ROOT / "data/reviewed-venue-media.json").read_text())
        self.assertTrue({"oa-v-000072", "oa-v-000077", "oa-v-000078", "oa-v-000081", "oa-v-000082", "oa-v-000083"}.issubset(manifest["venues"]))
        with tempfile.TemporaryDirectory() as folder:
            stage_reviewed_venue_photos(Path(folder))
            for record in manifest["venues"].values():
                path = Path(folder) / "assets/images/media" / (record["sha256"] + ".jpg")
                self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), record["sha256"])
                self.assertTrue(record["source_url"].startswith("https://"))
                self.assertTrue(record["license"].startswith("CC BY") or record["license"] == "Public Domain")

    def test_pergolesi_cover_is_pinned_and_staged_offline(self):
        pin = approved_pins()["oa-w-000161"]
        feed = json.loads((ROOT / "public/catalog/work-posters.json").read_text())["works"]["oa-w-000161"]
        self.assertTrue(exact(feed, pin, "oa-w-000161"))
        with patch("scripts.stage_site_work_artwork.ROOT", ROOT):
            self.assertTrue(acquire(pin, None).startswith(b"RIFF"))
            with self.assertRaises(ValueError):
                acquire({**pin, "local_sha256": "0" * 64}, None)
