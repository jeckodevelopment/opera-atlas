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
