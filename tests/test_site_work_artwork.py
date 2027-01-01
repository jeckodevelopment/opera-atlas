import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image
from scripts.stage_site_work_artwork import stage, webp, approved_pins, ROOT
from scripts.verify_public_work_artwork import verify


class LocalWorkArtworkTests(unittest.TestCase):
    def fixture(self, folder):
        pin = next(p for p in approved_pins().values()
                   if not p.get("local_asset") and not p.get("site_document"))
        wid = pin["work_id"]
        (folder / "data").mkdir()
        (folder / "public/catalog").mkdir(parents=True)
        for relative in ("data/site-work-artwork.json", "public/catalog/work-posters.json"):
            (folder / relative).write_text(json.dumps({"schema_version": 1 if relative.startswith("data") else 2,
                                                        "works": {wid: pin}}))
        (folder / "media-local-resolutions.json").write_text(json.dumps({"schema_version": 1, "works": {}, "external": {}, "commons": {}}))
        buffer = io.BytesIO()
        Image.new("RGB", (40, 20), "red").save(buffer, "PNG")
        return wid, pin, buffer.getvalue()

    def test_exact_pins_from_real_manifest(self):
        pins = approved_pins()
        feed = json.loads((ROOT / "public/catalog/work-posters.json").read_text())["works"]
        self.assertTrue({f"oa-w-{number:06d}" for number in range(155,160)}.issubset(pins))
        for wid, pin in pins.items():
            from scripts.stage_site_work_artwork import exact
            self.assertTrue(exact(feed[wid], pin, wid))

    def test_stage_and_public_verification(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            wid, pin, raw = self.fixture(folder)
            def download(url, hosts, limit, types):
                self.assertEqual(url, pin["image_url"])
                self.assertIn("image/png", types)
                return raw, "image/png"
            with patch("scripts.stage_site_work_artwork.restore"):
                registry = stage(folder, None, None, root=folder, download=download)
            record = registry["works"][wid]
            self.assertEqual(record["usage_scope"], "site_only")
            self.assertEqual(record["credit"], pin["credit"])
            self.assertEqual(registry["work_coverage"]["local_webp"], 1)
            path = folder / record["path"].removeprefix("/atlas/")
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), path.stem)
            with Image.open(path) as image:
                self.assertEqual((image.format, image.size), ("WEBP", (40, 20)))
            def public(url, hosts, limit, types):
                if url.endswith("media-local-resolutions.json"):
                    return json.dumps(registry).encode(), "application/json"
                self.assertEqual(url, "https://opera.plus" + record["path"])
                return path.read_bytes(), "image/webp"
            self.assertEqual(verify(folder, public), {wid: None})
            with self.assertRaises(RuntimeError):
                verify(folder, lambda url, *args: public(url, *args) if url.endswith(".json") else (raw, "image/png"))

    def test_wrong_source_and_failed_download_stop_release(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            wid, pin, raw = self.fixture(folder)
            feed = folder / "public/catalog/work-posters.json"
            altered = dict(pin, image_url="https://example.com/wrong.png")
            feed.write_text(json.dumps({"works": {wid: altered}}))
            with patch("scripts.stage_site_work_artwork.restore"), patch("scripts.stage_site_work_artwork.acquire") as acquire:
                with self.assertRaises(RuntimeError):
                    stage(folder, None, None, root=folder)
                acquire.assert_not_called()
            self.assertEqual(json.loads((folder / "media-local-resolutions.json").read_text())["work_coverage"]["missing_work_ids"], [wid])

    def test_invalid_raster_is_not_converted(self):
        with self.assertRaises((ValueError, OSError)):
            webp(b"<html>not an image</html>", "image/png")

    def test_pimpinone_document_source_and_page(self):
        from scripts.stage_site_work_artwork import acquire, source_metadata
        pin = approved_pins()["oa-w-000154"]
        doc = pin["site_document"]
        self.assertEqual((doc["page"], doc["pages"]), (73, 88))
        self.assertIn("1724", source_metadata(pin)[3])
        self.assertEqual(source_metadata(pin)[0], doc["url"])
        with patch("scripts.stage_site_work_artwork.document_image", return_value=b"fixture") as renderer:
            self.assertEqual(acquire(pin, None), b"fixture")
            renderer.assert_called_once_with(pin, None)
        with self.assertRaises(ValueError):
            acquire(dict(pin, site_document=dict(doc, page=1)), None)
