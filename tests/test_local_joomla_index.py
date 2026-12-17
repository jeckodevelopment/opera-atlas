import json
import tempfile
import unittest
from pathlib import Path
from scripts.local_joomla_index import build


class LocalJoomlaIndexTests(unittest.TestCase):
    def test_only_staged_and_approved_images(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            path = "/atlas/assets/images/media/" + "a"*64 + ".webp"
            file = folder / path.removeprefix("/atlas/")
            file.parent.mkdir(parents=True)
            file.write_bytes(b"fixture")
            image = {"url": "https://upload.wikimedia.org/portrait.jpg", "source_url": "https://commons.wikimedia.org/wiki/File:Portrait.jpg", "alt": "Portrait", "media_kind": "portrait"}
            record = {"path": path, "license": "CC-BY-4.0", "credit": "Author", "author": "Author", "source_url": image["source_url"], "license_url": "https://creativecommons.org/licenses/by/4.0/"}
            registry = {"commons": {"Portrait.jpg": record}, "external": {}}
            index = {"schema_version": 1, "entities": [{"id": "a", "image": image}, {"id": "b", "image": {**image, "source_url": "https://commons.wikimedia.org/wiki/File:Unknown.jpg"}}]}
            def result():
                (folder / "media-local-resolutions.json").write_text(json.dumps(registry))
                build(folder, index)
                return json.loads((folder / "entities-local.json").read_text())["entities"]
            items = result()
            self.assertEqual(items[0]["image"]["url"], "https://opera.plus" + path)
            self.assertIsNone(items[1]["image"])
            record["usage_scope"] = "site_only"
            self.assertIsNone(result()[0]["image"])
            record["usage_scope"] = "general"
            file.unlink()
            self.assertIsNone(result()[0]["image"])

    def test_exact_work_cover_and_venue_photo(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            def asset(char):
                path = "/atlas/assets/images/media/" + char * 64 + ".webp"
                file = folder / path.removeprefix("/atlas/")
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_bytes(b"fixture")
                return path
            portrait = {"url": "https://upload.wikimedia.org/p.jpg",
                        "source_url": "https://commons.wikimedia.org/wiki/File:P.jpg", "alt": "Portrait"}
            rights = {"license": "CC-BY-4.0", "license_url": "https://creativecommons.org/licenses/by/4.0/",
                      "source_url": portrait["source_url"], "credit": "Author", "author": "Author"}
            cover = {"work_id": "w1", "path": asset("b"), "credit": "Theatre",
                     "source_url": "https://example.org/programme", "license": "Site editorial use",
                     "license_url": "https://example.org/programme", "usage_scope": "site_only"}
            theatre = {**rights, "path": asset("c")}
            registry = {"commons": {"P.jpg": {**rights, "path": asset("a")}, "Venue.jpg": theatre},
                        "external": {}, "works": {"w1": cover, "w2": cover}}
            index = {"entities": [
                {"type": "opera", "id": "w1", "title": "Work 1", "image": portrait},
                {"type": "opera", "id": "w2", "title": "Work 2", "image": portrait},
                {"type": "composer", "id": "c1", "title": "Composer", "image": portrait},
                {"type": "theatre", "id": "v1", "title": "Venue"},
                {"type": "theatre", "id": "v2", "title": "Other venue"}]}
            venues = [{"id": "directory-id", "canonical_venue_id": "v1", "name": "Venue",
                       "photo_file": "Venue.jpg"}]
            def result():
                (folder / "media-local-resolutions.json").write_text(json.dumps(registry))
                build(folder, index, venues=venues, reviewed_venues={})
                return json.loads((folder / "entities-local.json").read_text())["entities"]
            items = result()
            self.assertEqual(items[0]["image"]["url"], "https://opera.plus" + cover["path"])
            self.assertEqual(items[0]["image"]["usage_scope"], "opera_plus")
            self.assertEqual(items[0]["fallback_image"]["alt"], "Portrait")
            self.assertEqual(items[1]["image"]["alt"], "Portrait")
            self.assertEqual(items[2]["image"]["alt"], "Portrait")
            self.assertEqual(items[3]["image"]["url"], "https://opera.plus" + theatre["path"])
            self.assertIsNone(items[4]["image"])
            (folder / cover["path"].removeprefix("/atlas/")).unlink()
            self.assertEqual(result()[0]["image"]["alt"], "Portrait")
