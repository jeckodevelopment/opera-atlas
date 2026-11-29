import io
import json
import tempfile
from pathlib import Path
import unittest

from scripts.institutional_atlas_media import acquire, PALERMO, QUIRINALE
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
            self.assertEqual(len(report["entries"]),1)
            output = root/"bundle"
            self.assertEqual(bundle(cache,output,report)["ready"],1)
            record = json.loads((output/"media-manifest.json").read_text())["entries"]["external:oa-c-000065"]
            self.assertTrue(validate(record,output).is_file())
            with self.assertRaises(ValueError):
                validate({**record,"original_url":"https://www.comune.palermo.it/other.jpg"},output)
