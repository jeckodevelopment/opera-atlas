import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from urllib.error import HTTPError
from unittest.mock import patch

from scripts.stage_atlas_media import stage, candidate_urls, error_details, validate_endpoint


class MediaRecoveryTests(unittest.TestCase):
    def test_original_fallback_and_source_revision(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/"data").mkdir()
            (root/"data/venue-directory.json").write_text(json.dumps({"venues":[{"photo_file":"Test.jpg"}]}))
            cache = root/"cache"
            thumbnail = "https://upload.wikimedia.org/thumb/Test.jpg"
            original = "https://upload.wikimedia.org/Test.jpg"
            version = ["revision-1"]
            calls = []
            def api(endpoint, **params):
                self.assertEqual(params["iiurlwidth"], 960)
                return {"query":{"pages":{"1":{"imageinfo":[{"url":original, "mime":"image/jpeg", "size":100, "sha1":version[0]}]}}}}
            def review(c, q, name, call):
                call("https://commons.wikimedia.org/w/api.php")
                return {"url":thumbnail, "source_url":"https://commons.wikimedia.org/wiki/File:Test.jpg",
                        "author":"Author", "license":"CC-BY-4.0",
                        "license_url":"https://creativecommons.org/licenses/by/4.0/", "credit":"Author"}, None
            def download(url, hosts, max_bytes, types):
                calls.append(url)
                if url == thumbnail:
                    raise HTTPError(url, 404, "missing rendition", None, None)
                return b"\xff\xd8\xff"+version[0].encode()+b"\xff\xd9", "image/jpeg"
            with patch("scripts.stage_atlas_media.commons_api", side_effect=api):
                first = stage(root, cache, 10, review=review, download=download)
                e = first["entries"]["Test.jpg"]
                self.assertEqual(e["rendition"],"original")
                self.assertEqual(e["attempts"][0]["http_status"],404)
                self.assertEqual(calls,[thumbnail,original])
                second = stage(root, cache, 10, review=review, download=download)
                self.assertEqual(second["entries"]["Test.jpg"]["sha256"],e["sha256"])
                self.assertEqual(len(calls),2)
                version[0] = "revision-2"
                third = stage(root,cache,10,review=review,download=download)
                self.assertNotEqual(third["entries"]["Test.jpg"]["sha256"],e["sha256"])
                self.assertEqual(len(calls),4)

    def test_reject_unsafe_redirect_and_large_original(self):
        with self.assertRaises(ValueError):
            validate_endpoint("https://upload.wikimedia.org@127.0.0.1/a", {"upload.wikimedia.org"})
        thumb = "https://upload.wikimedia.org/thumb.jpg"
        self.assertEqual(candidate_urls({"url":thumb},{"url":"https://upload.wikimedia.org/large.jpg","size":99_000_000,"mime":"image/jpeg"}),[thumb])

    def test_diagnostics_distinguish_api_from_image(self):
        error = HTTPError("https://commons.wikimedia.org/w/api.php",503,"temporary",None,None)
        self.assertEqual(error_details(error,"rights_api"),{"phase":"rights_api","reason":"HTTPError","http_status":503,"host":"commons.wikimedia.org"})


if __name__ == "__main__":
    unittest.main()
