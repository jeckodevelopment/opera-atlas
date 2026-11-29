import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from scripts.composer_media_coverage import coverage
from scripts.stage_composer_media import SOLLIMA_ALTERNATIVE
from scripts.institutional_atlas_media import QUIRINALE, matches_pin

class ComposerMediaCoverageTests(TestCase):
    def test_official_sollima_pin(self):
        root = Path(__file__).resolve().parents[1]
        record = json.loads((root / QUIRINALE["registry"]).read_text())["images"][QUIRINALE["id"]]
        self.assertEqual(SOLLIMA_ALTERNATIVE, QUIRINALE)
        self.assertTrue(matches_pin(record, QUIRINALE))
        self.assertTrue(record["preserve_integrity"])

    def test_only_staged_assets_count_and_documents_distinct(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            asset = "/atlas/assets/images/media/" + "a" * 64 + ".jpg"
            path = root / asset.removeprefix("/atlas/")
            path.parent.mkdir(parents=True)
            path.write_bytes(b"test")
            (root / "composer-local-media.json").write_text(json.dumps({"portraits": {
                "a": {"path": asset, "url": asset, "media_kind": "portrait"},
                "b": {"path": "/atlas/assets/images/media/missing.jpg"}
            }}))
            (root / "media-local-resolutions.json").write_text(json.dumps({"commons": {}, "external": {}}))
            registry = {"composers": [{"id":"a","name":"A"}, {"id":"b","name":"B"}, {"id":"oa-c-000027","name":"Provenzale"}]}
            self.assertEqual(coverage(root, registry)["portrait"], ["A"])
            self.assertEqual(coverage(root, registry)["missing"], ["B", "Provenzale"])
