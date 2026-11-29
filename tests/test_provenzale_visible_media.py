import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from scripts.merge_verified_composer_media import merge
from scripts.composer_media_coverage import coverage

ROOT = Path(__file__).resolve().parents[1]

class ProvenzaleVisibleMediaTests(TestCase):
    def test_reviewed_document_associated_and_counted_only_after_merge(self):
        source = json.loads((ROOT / "data/composer-portraits.json").read_text())["portraits"]["oa-c-000027"]
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            path = "/atlas/assets/images/media/" + "a" * 64 + ".webp"
            file = folder / path.removeprefix("/atlas/")
            file.parent.mkdir(parents=True)
            file.write_bytes(b"fixture")
            registry = {"composers":[{"id":"oa-c-000027","name":"Francesco Provenzale"}]}
            record = {"kind":"archival_document", "source_url":source["source_url"],
                      "license":"Public Domain", "license_url":"https://creativecommons.org/publicdomain/mark/1.0/",
                      "author":"Lodovico Cavallo", "credit":"UNC / Internet Archive",
                      "alt":source["alt"], "path":path, "usage_scope":"general",
                      "rights_evidence":"reviewed_pd_document_page", "document_page":3}
            index = {"entities":[{"type":"composer","id":"oa-c-000027","image":source}]}
            manifest = folder / "composer-local-media.json"
            manifest.write_text(json.dumps({"portraits":{}}))
            resolutions = folder / "media-local-resolutions.json"
            resolutions.write_text(json.dumps({"commons":{}, "external":{source["url"]:record}}))
            self.assertEqual(coverage(folder, registry)["missing"], ["Francesco Provenzale"])
            merged = merge(folder,index)["portraits"]["oa-c-000027"]
            self.assertEqual(merged["media_kind"], "archival_document")
            self.assertEqual(merged["url"], path)
            self.assertEqual(coverage(folder,registry)["archival_document"],["Francesco Provenzale"])
            manifest.write_text(json.dumps({"portraits":{}}))
            record["document_page"] = 4
            resolutions.write_text(json.dumps({"commons":{}, "external":{source["url"]:record}}))
            self.assertNotIn("oa-c-000027", merge(folder,index)["portraits"])

    def test_document_is_rendered_with_explicit_caption(self):
        detail = (ROOT/"site/detail.js").read_text()
        directory = (ROOT/"site/directory.js").read_text()
        self.assertNotIn('portrait.media_kind!=="archival_document"',detail)
        self.assertNotIn('portrait.media_kind!=="archival_document"',directory)
        self.assertIn('figcaption","atlas-composer-document-caption"',detail)
        self.assertIn('"Documento storico"',directory)
