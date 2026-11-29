import io
import json
import tempfile
import unittest
from pathlib import Path
from PIL import Image
from scripts import stage_composer_media as media
from scripts.institutional_atlas_media import matches_pin
from scripts.publish_integration_index import load_editorial_media

ROOT = Path(__file__).resolve().parents[1]

class PiscitelloPosterTests(unittest.TestCase):
    def test_exact_poster_not_portrait_or_integration_media(self):
        pin = media.PISCITELLO_POSTER
        record = json.loads((ROOT / pin["registry"]).read_text())["images"][pin["id"]]
        self.assertTrue(matches_pin(record, pin))
        self.assertEqual(record["media_kind"], "archival_document")
        self.assertEqual(record["document_label"], "Locandina")
        self.assertIn("non un ritratto", record["alt"])
        composers = {r["id"]: r for r in json.loads((ROOT / "data/composer-registry.json").read_text())["composers"]}
        self.assertNotIn(pin["id"], load_editorial_media(ROOT, composers))
        with tempfile.TemporaryDirectory() as tmp:
            buffer = io.BytesIO()
            Image.new("RGB", (212, 300)).save(buffer, "JPEG")
            payload = buffer.getvalue()
            def download(url, *_):
                self.assertEqual(url, pin["url"])
                return payload, "image/jpeg"
            registry = {"portraits": {}}
            media.stage_editorial_original(Path(tmp), registry, pin, download=download)
            image = registry["portraits"][pin["id"]]
            self.assertEqual(image["usage_scope"], "site_only")
            self.assertEqual(image["media_kind"], "archival_document")
            self.assertEqual((Path(tmp) / image["path"].removeprefix("/atlas/")).read_bytes(), payload)

    def test_production_document_label_and_central_credit(self):
        self.assertIn('image.document_label||"Documento storico"', (ROOT / "site/directory.js").read_text())
        self.assertIn('site_only_production_document', (ROOT / "site/composer-credits.js").read_text())
