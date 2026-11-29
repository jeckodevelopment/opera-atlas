import json
from pathlib import Path
import tempfile
import unittest

from scripts.stage_atlas_media import commons_name, inventory, raster_extension, read_remote, stage


class MediaStagingTests(unittest.TestCase):
    def test_commons_identity_and_host(self):
        self.assertEqual(commons_name("https://commons.wikimedia.org/wiki/Special:Redirect/file/A_B.jpg?width=720"), "A B.jpg")
        self.assertIsNone(commons_name("https://commons.wikimedia.org.evil.test/wiki/File:A.jpg"))
        self.assertIsNone(commons_name("https://commons.wikimedia.org/wiki/File:..%2FA.jpg"))
        self.assertIsNone(commons_name("https://commons.wikimedia.org/wiki/File:A%7CB.jpg"))

    def test_untrusted_urls_rejected_before_request(self):
        for url in ("http://upload.wikimedia.org/a", "https://upload.wikimedia.org.evil.test/a",
                    "https://upload.wikimedia.org@127.0.0.1/a", "https://upload.wikimedia.org:8443/a"):
            with self.assertRaises(ValueError):
                read_remote(url, {"upload.wikimedia.org"}, 10, {"image/jpeg"})

    def test_inventory_rights_and_dedup(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "data").mkdir()
            (root / "data/venue-directory.json").write_text(json.dumps({"venues": [
                {"photo_file": "A B.jpg", "photo_source_url": "https://commons.wikimedia.org/wiki/File:A_B.jpg"},
                {"photo_file": "A_B.jpg"},
                {"photo_url": "https://example.org/press.jpg"},
                {"photo_file": "Denied.jpg"},
            ]}))
            found = inventory(root)
            self.assertEqual(set(found["commons"]), {"A B.jpg", "Denied.jpg"})
            self.assertIn("https://example.org/press.jpg", found["external_review"])
            calls = []
            def review(composer, qid, name, api):
                if name == "Denied.jpg":
                    return None, "license_review"
                return {"url": "https://upload.wikimedia.org/a.jpg", "source_url": "https://commons.wikimedia.org/wiki/File:A_B.jpg",
                        "author": "Author", "license": "CC-BY-4.0", "license_url": "https://creativecommons.org/licenses/by/4.0/",
                        "credit": "Author — CC BY 4.0"}, None
            def download(url, hosts, size, types):
                calls.append(url)
                return b"\xff\xd8\xfftest\xff\xd9", "image/jpeg"
            output = root / "cache"
            result = stage(root, output, 10, review=review, download=download)
            self.assertEqual(result["entries"]["Denied.jpg"]["status"], "rights_review")
            self.assertEqual(result["entries"]["A B.jpg"]["status"], "staged")
            self.assertEqual(len(list(output.glob("*.jpg"))), 1)
            stage(root, output, 10, review=review, download=download)
            self.assertEqual(len(calls), 1)

    def test_invalid_raster(self):
        with self.assertRaises(ValueError):
            raster_extension(b"<html>error</html>", "image/jpeg")
        with self.assertRaises(ValueError):
            raster_extension(b"RIFF\x00\x00\x00\x00WEBP", "image/webp")


if __name__ == "__main__":
    unittest.main()
