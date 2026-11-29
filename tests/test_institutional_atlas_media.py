import io
import json
import tempfile
from pathlib import Path
import unittest

from scripts.institutional_atlas_media import acquire, PALERMO, QUIRINALE, POLITEAMA, SANBAPOLIS, PISA, PARDO, BENATZKY
from scripts.prepare_atlas_media import bundle, validate_raster
from scripts.archive_atlas_media import validate

try:
    from PIL import Image
except ImportError:
    Image = None


@unittest.skipUnless(Image is not None, "Pillow required")
class InstitutionalTests(unittest.TestCase):
    def test_public_and_site_only_separated(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/"data").mkdir()
            cache = root/"cache"
            cache.mkdir()
            for pin in (PALERMO, QUIRINALE):
                record = {**pin, "author":"Ufficio Stampa del Comune di Palermo (fotografo non indicato)" if pin is PALERMO else "Quirinale",
                          "credit":"credit","verified":True,"preserve_integrity":True}
                (root/pin["registry"]).write_text(json.dumps({pin["collection"]:{pin["id"]:record}}))
            def download(url, hosts, max_bytes, types):
                buf = io.BytesIO()
                Image.new("RGB",(20,20),"red" if url==PALERMO["url"] else "blue").save(buf,"PNG")
                return buf.getvalue(),"image/png"
            report = {"entries":{},"attempted":0,"external_review":{}}
            results = acquire(root,cache,report,validate_raster,download=download)
            self.assertEqual(results[PALERMO["url"]]["status"],"staged")
            self.assertEqual(results[QUIRINALE["url"]]["status"],"site_only_validated")
            self.assertEqual(len(list(cache.glob("*.png"))),1)
            self.assertEqual(sum(r["status"] == "staged" for r in report["entries"].values()),1)
            output = root/"bundle"
            self.assertEqual(bundle(cache,output,report)["ready"],1)
            record = json.loads((output/"media-manifest.json").read_text())["entries"]["external:oa-c-000065"]
            self.assertTrue(validate(record,output).is_file())
            with self.assertRaises(ValueError):
                validate({**record,"original_url":"https://www.comune.palermo.it/other.jpg"},output)


    def check_exact_venue_source_with_attribution(self, pin):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/"data").mkdir()
            cache = root/"cache"
            cache.mkdir()
            record = {"id":pin["id"],"photo_url":pin["url"],"photo_source_url":pin["source_url"],
                      "photo_license":"CC BY 4.0","photo_credit":pin["credit"],"photo_status":"verified"}
            (root/pin["registry"]).write_text(json.dumps({"venues":[record]}))
            raw = io.BytesIO()
            Image.new("RGB",(24,24),"green").save(raw,"PNG")
            def download(url, hosts, max_bytes, types):
                self.assertEqual(url,pin["url"])
                return raw.getvalue(),"image/png"
            report = {"entries":{},"attempted":0,"external_review":{}}
            self.assertEqual(acquire(root,cache,report,validate_raster,download=download)[pin["url"]]["status"],"staged")
            output = root/"bundle"
            self.assertEqual(bundle(cache,output,report)["ready"],1)
            archived = json.loads((output/"media-manifest.json").read_text())["entries"]["external:"+pin["id"]]
            self.assertTrue(validate(archived,output).is_file())
            record["photo_credit"] = "Unknown"
            (root/pin["registry"]).write_text(json.dumps({"venues":[record]}))
            self.assertEqual(acquire(root,cache,report,validate_raster,download=download)[pin["url"]]["status"],"rights_review")

    def test_exact_venue_source_with_attribution(self):
        for pin in (POLITEAMA, SANBAPOLIS, PARDO):
            with self.subTest(pin=pin['id']):
                self.check_exact_venue_source_with_attribution(pin)

    def test_pisa_exact_work_photo_not_poster(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cache = root/"cache"
            cache.mkdir()
            pin = PISA
            path = root/pin["registry"]
            path.parent.mkdir(parents=True)
            record={"work_id":pin["id"],"image_url":pin["url"],"source_url":pin["work_source_url"],
                    "provenance_url":pin["source_url"],"credit":pin["credit"],"kind":"official_civic_production_image"}
            path.write_text(json.dumps({"works":{pin["id"]:record}}))
            raw=io.BytesIO()
            Image.new("RGB",(24,24),"green").save(raw,"PNG")
            report={"entries":{},"attempted":0,"external_review":{}}
            results=acquire(root,cache,report,validate_raster,download=lambda *args:(raw.getvalue(),"image/png"))
            self.assertEqual(results[pin["url"]]["status"],"staged")
            output=root/"bundle"
            self.assertEqual(bundle(cache,output,report)["ready"],1)
            archived=json.loads((output/"media-manifest.json").read_text())["entries"]["external:"+pin["id"]]
            self.assertTrue(validate(archived,output).is_file())
            record["kind"]="official_production_image"
            path.write_text(json.dumps({"works":{pin["id"]:record}}))
            self.assertEqual(acquire(root,cache,report,validate_raster,download=lambda *args:(raw.getvalue(),"image/png"))[pin["url"]]["status"],"rights_review")

    def test_benatzky_exact_museum_photo(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cache = root/"cache"
            cache.mkdir()
            pin = BENATZKY
            path = root/pin["registry"]
            path.parent.mkdir(parents=True)
            record = {**pin, "verified": True, "media_kind":"documentary_photo"}
            path.write_text(json.dumps({"portraits":{pin["id"]:record}}))
            raw = io.BytesIO()
            Image.new("RGB",(24,24),"green").save(raw,"PNG")
            report = {"entries":{},"attempted":0,"external_review":{}}
            results = acquire(root,cache,report,validate_raster,download=lambda *args:(raw.getvalue(),"image/png"))
            self.assertEqual(results[pin["url"]]["status"],"staged")
            output = root/"bundle"
            self.assertEqual(bundle(cache,output,report)["ready"],1)
            archived = json.loads((output/"media-manifest.json").read_text())["entries"]["external:"+pin["id"]]
            self.assertTrue(validate(archived,output).is_file())
            with self.assertRaises(ValueError):
                validate({**archived,"author":"Unknown"},output)
