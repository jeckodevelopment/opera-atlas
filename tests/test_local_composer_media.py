import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class LocalComposerMedia(unittest.TestCase):
    def test_reviewed_registry(self):
        data=json.loads((ROOT/"data/composer-local-media.json").read_text())
        self.assertGreater(len(data["portraits"]),0)
        for cid, photo in data["portraits"].items():
            self.assertRegex(cid,r"^oa-c-\d{6}$")
            self.assertRegex(photo["url"],r"^/atlas/assets/images/media/[0-9a-f]{64}\.(webp|jpg|png)$")
            self.assertTrue(all(photo.get(k) for k in ("credit","license","source_url","license_url")))
        self.assertIn('entity.image=local[entity.id]||null', (ROOT/"site/composer-client.js").read_text())
        self.assertNotIn("Ritratto non disponibile", (ROOT/"site/directory.js").read_text())
