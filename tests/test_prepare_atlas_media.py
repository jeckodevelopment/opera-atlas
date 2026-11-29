import hashlib
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts.prepare_atlas_media import bundle, optimize

try:
    from PIL import Image
except ImportError:
    Image = None


@unittest.skipUnless(Image is not None, "Pillow installed by media acquisition CI")
class PrepareMediaTests(unittest.TestCase):
    def test_raster_decode_and_conversion(self):
        output = io.BytesIO()
        Image.new("RGB", (1500, 500), "red").save(output, "PNG")
        data, width, height = optimize(output.getvalue(), "png")
        self.assertEqual((width, height), (1200, 400))
        self.assertEqual(Image.open(io.BytesIO(data)).format, "WEBP")
        with self.assertRaises((OSError, ValueError)):
            optimize(b"not an image", "png")
    def test_rights_and_content_dedup(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cache = root / "cache"
            cache.mkdir()
            raw = io.BytesIO()
            Image.new("RGB", (20, 20)).save(raw, "PNG")
            payload = raw.getvalue()
            digest = hashlib.sha256(payload).hexdigest()
            (cache / f"{digest}.png").write_bytes(payload)
            record = {"status": "staged", "sha256": digest, "extension": "png",
                      "license": "CC-BY-SA-4.0", "author": "Author", "credit": "Author",
                      "source_url": "https://commons.wikimedia.org/wiki/File:A.png",
                      "original_url": "https://upload.wikimedia.org/a.png",
                      "license_url": "https://creativecommons.org/licenses/by-sa/4.0/"}
            report = {"entries": {"A": record, "B": dict(record), "C": dict(record, license="unknown"),
                                  "D": dict(record, status="rights_review")},
                      "attempted": 4, "external_review": {}}
            result = bundle(cache, root / "first", report)
            self.assertEqual(result["ready"], 2)
            self.assertEqual(result["unique_assets"], 1)
            self.assertIn("C", result["decode_rejected"])
            with patch("scripts.prepare_atlas_media.optimize", side_effect=AssertionError("re-encoding")):
                result2 = bundle(cache, root / "second", report)
            self.assertEqual(result, result2)
            self.assertEqual((root/"first/media-manifest.json").read_bytes(), (root/"second/media-manifest.json").read_bytes())


if __name__ == "__main__":
    unittest.main()
