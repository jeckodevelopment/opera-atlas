import hashlib
import tempfile
import unittest
import json
from pathlib import Path
from scripts import stage_composer_media as media
from scripts.composer_media_coverage import coverage

ROOT = Path(__file__).resolve().parents[1]

class PiscitelloEditorialCoverTests(unittest.TestCase):
    def test_approved_local_cover(self):
        source = ROOT / media.PISCITELLO_COVER
        self.assertTrue(source.is_file(), "Upload the exact approved WebP before merging")
        self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(), media.PISCITELLO_SHA256)
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            registry = {"portraits": {}}
            media.stage_piscitello_cover(folder, registry)
            record = registry["portraits"]["oa-c-000053"]
            self.assertEqual(record["media_kind"], "editorial_cover")
            self.assertTrue(record["alt"].endswith("Ritratto non disponibile."))
            self.assertNotIn("Non è un ritratto.", record["alt"])
            self.assertEqual(record["usage_scope"], "site_only")
            self.assertEqual((folder / record["path"].removeprefix("/atlas/")).read_bytes(), source.read_bytes())
            (folder / "composer-local-media.json").write_text(json.dumps(registry))
            counts = coverage(folder, {"composers":[{"id":"oa-c-000053","name":"Massimiliano Piscitello"}]})
            self.assertEqual(counts["editorial_cover"], ["Massimiliano Piscitello"])
            self.assertEqual(counts["portrait"], [])
    def test_frontend_and_central_credit(self):
        self.assertIn('editorial_cover', (ROOT / "site/detail.js").read_text())
        self.assertIn('Illustrazione editoriale', (ROOT / "site/directory.js").read_text())
        self.assertIn('cover?.media_kind === "editorial_cover"', (ROOT / "site/composer-credits.js").read_text())
