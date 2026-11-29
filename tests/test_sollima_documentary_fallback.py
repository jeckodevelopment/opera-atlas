import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from scripts.merge_verified_composer_media import merge

class SollimaDocumentaryFallbackTests(TestCase):
    def test_exact_documentary_fallback_and_existing_portrait_precedence(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            source = "https://commons.wikimedia.org/wiki/File:%D0%9C%D0%B0%D1%81%D1%82%D0%B5%D1%80%D0%B0_%D0%9C%D1%83%D0%B7%D1%8B%D0%BA%D0%B8_2013.jpg"
            asset_path = "/atlas/assets/images/media/" + "a" * 64 + ".webp"
            file = folder / asset_path.removeprefix("/atlas/")
            file.parent.mkdir(parents=True)
            file.write_bytes(b"test")
            record = {"source_url": source, "license": "CC-BY-SA-4.0",
                      "license_url": "https://creativecommons.org/licenses/by-sa/4.0/",
                      "author": "Olga Gosh", "credit": "Olga Gosh", "path": asset_path}
            index = {"entities": [{"type": "composer", "id": "oa-c-000038",
                      "image": {"url": "https://upload.wikimedia.org/wikipedia/commons/8/88/%D0%9C%D0%B0%D1%81%D1%82%D0%B5%D1%80%D0%B0_%D0%9C%D1%83%D0%B7%D1%8B%D0%BA%D0%B8_2013.jpg", "source_url": source,
                                "media_kind": "documentary_photo", "alt": "Group photo"}}]}
            registry = folder / "composer-local-media.json"
            resolutions = folder / "media-local-resolutions.json"
            registry.write_text(json.dumps({"portraits": {}}))
            resolutions.write_text(json.dumps({"commons": {"Мастера Музыки 2013.jpg": record}, "external": {}}))
            result = merge(folder, index)["portraits"]["oa-c-000038"]
            self.assertEqual(result["media_kind"], "documentary_photo")
            self.assertEqual(result["alt"], "Group photo")
            self.assertEqual(result["url"], asset_path)
            registry.write_text(json.dumps({"portraits": {"oa-c-000038": {"media_kind": "portrait"}}}))
            self.assertEqual(merge(folder, index)["portraits"]["oa-c-000038"]["media_kind"], "portrait")
            registry.write_text(json.dumps({"portraits": {}}))
            record["license"] = "CC-BY-4.0"
            resolutions.write_text(json.dumps({"commons": {"Мастера Музыки 2013.jpg": record}, "external": {}}))
            self.assertNotIn("oa-c-000038", merge(folder, index)["portraits"])
