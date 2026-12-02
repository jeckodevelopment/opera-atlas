"""Check the real published Anna A. work-to-composer and media connections."""
import io
import json
import tempfile
import unittest
from pathlib import Path
from PIL import Image
from scripts.publish_integration_index import build
from scripts.publish_work_posters import load_archival_art
from scripts.stage_composer_media import RESIDUAL_EDITORIAL, stage_editorial_original
from scripts.institutional_atlas_media import matches_pin

ROOT=Path(__file__).resolve().parents[1]
CID="oa-c-000072"
WID="oa-w-000149"

class AnnaAEditorialCompletionTests(unittest.TestCase):
    def test_composer_identity_and_canonical_route(self):
        index=build(ROOT,"a"*40)
        entities={e["id"]:e for e in index["entities"]}
        self.assertEqual(entities[WID]["composer_ids"],[CID])
        self.assertEqual(entities[CID]["title"],"Silvia Colasanti")
        self.assertEqual(entities[CID]["url"],"https://opera.plus/atlas/compositori/silvia-colasanti/")
        self.assertNotIn("editorial_image",entities[CID])
        self.assertFalse(any(r["work_id"]==WID for r in index["diagnostics"]["unresolved_composer_works"]))
        for entity in index["entities"]:
            if entity["type"]=="production" and entity["title"]=="Anna A.":
                self.assertEqual(entity["composer_ids"],[CID])
        profile=json.loads((ROOT/"site/composer-profiles.json").read_text())["profiles"][CID]
        self.assertEqual(profile["years"],"1975")
        self.assertGreater(len(profile["biography"]),150)
        self.assertTrue(profile["sources"])

    def test_work_cover_is_source_reviewed_and_not_composer_portrait(self):
        record=load_archival_art({"anna-a"})["anna-a"]
        self.assertEqual(record["kind"],"archival_work_image")
        self.assertIn("Achmatova",record["alt"])
        self.assertIn("Sailko",record["credit"])
        self.assertIn("CC BY-SA 3.0",record["license"])

    def test_exact_portrait_is_staged_locally_without_transformation(self):
        pin=next(p for p in RESIDUAL_EDITORIAL if p["id"]==CID)
        record=json.loads((ROOT/pin["registry"]).read_text())[pin["collection"]][CID]
        self.assertTrue(matches_pin(record,pin))
        self.assertTrue(record["preserve_integrity"])
        buffer=io.BytesIO()
        Image.new("RGB",(32,48)).save(buffer,"JPEG")
        payload=buffer.getvalue()
        def download(url,hosts,*args):
            self.assertEqual(url,pin["url"])
            self.assertEqual(hosts,{"www.teatroallascala.org"})
            return payload,"image/jpeg"
        with tempfile.TemporaryDirectory() as tmp:
            registry={"portraits":{}}
            stage_editorial_original(Path(tmp),registry,pin,download=download)
            image=registry["portraits"][CID]
            self.assertEqual(image["usage_scope"],"site_only")
            self.assertEqual(image["modifications"],"")
            self.assertEqual((Path(tmp)/image["path"].removeprefix("/atlas/")).read_bytes(),payload)
