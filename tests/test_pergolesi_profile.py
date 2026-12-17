import json
import tempfile
import unittest
from pathlib import Path

from scripts.stage_composer_media import stage_local_pergolesi
from scripts.publish_integration_index import verified_image

ROOT = Path(__file__).resolve().parents[1]


class PergolesiProfileTests(unittest.TestCase):
    def test_composer_identity_profile_and_work(self):
        registry = json.loads((ROOT / "data/composer-registry.json").read_text())
        profile = json.loads((ROOT / "site/composer-profiles.json").read_text())
        cid = "oa-c-000084"
        self.assertEqual(next(c["name"] for c in registry["composers"] if c["id"] == cid),
                         "Giovanni Battista Pergolesi")
        self.assertEqual(registry["work_composers"]["oa-w-000161"], [cid])
        self.assertEqual(profile["slugs"][cid], "giovanni-battista-pergolesi")
        self.assertTrue(profile["profiles"][cid]["sources"])
        portrait = json.loads((ROOT / "data/composer-portraits.json").read_text())["portraits"][cid]
        self.assertIsNotNone(verified_image(portrait, cid))
        with tempfile.TemporaryDirectory() as folder:
            media = {"portraits": {}}
            stage_local_pergolesi(Path(folder), media)
            path = media["portraits"][cid]["path"].removeprefix("/atlas/")
            self.assertTrue((Path(folder) / path).is_file())
