import io
import json
import tempfile
import unittest
from pathlib import Path
from PIL import Image
from scripts import stage_composer_media as media

class FinalComposerPhotoBatchTests(unittest.TestCase):
    def test_dal_bianco_exact_press_record(self):
        root = Path(__file__).resolve().parents[1]
        pin = media.DAL_BIANCO_PRESS
        record = json.loads((root / pin["registry"]).read_text())["images"][pin["id"]]
        self.assertEqual(record["url"], pin["url"])
        self.assertTrue(record["preserve_integrity"])
        self.assertEqual(pin["mode"], "site_only_original")

    def test_guerrera_exact_caption_and_original_bytes(self):
        url = "https://gottoweb.files.wordpress.com/2013/03/duo.jpg"
        caption = "Giuseppe Guerrera e Lia Santamaria nel precedente concerto della 1ª Stagione Concertistica, 23 febbraio 2013."
        html = '<div class="wp-caption"><a><img src="' + url + '"></a><p class="wp-caption-text">' + caption + '</p></div>'
        self.assertEqual(media.guerrera_image(html), url)
        with self.assertRaises(ValueError):
            media.guerrera_image(html.replace("Giuseppe Guerrera", "Giuseppe Guarrera"))
        with self.assertRaises(ValueError):
            media.guerrera_image(html.replace("gottoweb.files.wordpress.com", "wrong.example"))
        with self.assertRaises(ValueError):
            media.guerrera_image(html + html.replace("duo.jpg", "different.jpg"))
        with tempfile.TemporaryDirectory() as tmp:
            buffer = io.BytesIO()
            Image.new("RGB", (30, 30)).save(buffer, "PNG")
            payload = buffer.getvalue()
            def download(value, *_):
                if value == media.GUERRERA_SOURCE:
                    return html.encode(), "text/html"
                self.assertEqual(value, url)
                return payload, "image/png"
            registry = {"portraits": {}}
            media.stage_guerrera(Path(tmp), registry, download=download)
            row = registry["portraits"]["oa-c-000040"]
            self.assertEqual(row["media_kind"], "documentary_photo")
            self.assertEqual(row["usage_scope"], "site_only")
            self.assertEqual((Path(tmp) / row["path"].removeprefix("/atlas/")).read_bytes(), payload)
