import hashlib
import io
import tempfile
from pathlib import Path
import unittest

from scripts.atlas_media_policy import public_license, scope, preserve_integrity, anonymous_public_domain
from scripts.prepare_atlas_media import bundle
from scripts.archive_atlas_media import validate

try:
    from PIL import Image
except ImportError:
    Image = None


class AtlasPolicyTests(unittest.TestCase):
    def test_explicit_licenses_only(self):
        self.assertEqual(public_license("CC BY-NC-SA 4.0", "https://creativecommons.org/licenses/by-nc-sa/4.0/")[0], "CC-BY-NC-SA-4.0")
        self.assertIsNone(public_license("CC BY-NC 4.0", "https://example.org/"))
        self.assertIsNone(public_license("Press photo", "https://example.org/"))
        self.assertEqual(scope("CC-BY-NC-ND-4.0"), "noncommercial")
        self.assertTrue(preserve_integrity("CC-BY-ND-4.0"))
        self.assertFalse(preserve_integrity("CC-BY-NC-SA-4.0"))

    def test_anonymous_needs_territorial_pd_evidence(self):
        self.assertIsNone(anonymous_public_domain("", confirmed=True, categories=set()))
        self.assertIsNone(anonymous_public_domain("", confirmed=False, categories={"PD"}))
        self.assertEqual(anonymous_public_domain("Unknown author Unknown author", confirmed=True, categories={"PD"}), "Autore non identificato dalla fonte")

    @unittest.skipUnless(Image is not None, "Pillow required")
    def test_integrity_restricted_original_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cache = root / "cache"
            cache.mkdir()
            raw = io.BytesIO()
            Image.new("RGB", (30,30), "green").save(raw, "PNG")
            payload = raw.getvalue()
            digest = hashlib.sha256(payload).hexdigest()
            (cache / (digest+".png")).write_bytes(payload)
            record = {"status":"staged","sha256":digest,"extension":"png",
                      "license":"CC-BY-NC-ND-4.0","author":"A","credit":"A",
                      "source_url":"https://commons.wikimedia.org/wiki/File:A.png",
                      "original_url":"https://upload.wikimedia.org/A.png",
                      "license_url":"https://creativecommons.org/licenses/by-nc-nd/4.0/",
                      "rendition":"original"}
            output = root / "bundle"
            result = bundle(cache, output, {"entries":{"A":record},"attempted":1,"external_review":{}})
            self.assertEqual(result["ready"], 1)
            import json
            archived = json.loads((output/"media-manifest.json").read_text())["entries"]["A"]
            self.assertEqual(validate(archived, output).read_bytes(), payload)
            self.assertEqual(archived["usage_scope"],"noncommercial")
