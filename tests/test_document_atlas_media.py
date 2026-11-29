import io
import hashlib
import unittest
import shutil
from urllib.parse import quote
from scripts.document_atlas_media import PINS, checked_document, endpoints, render_page
from scripts.prepare_atlas_media import validate_raster

class DocumentPageTests(unittest.TestCase):
    def test_exact_pdf_rights_and_revision(self):
        name=next(iter(PINS))
        pin=PINS[name]
        source,url=endpoints(name,pin)
        info={"descriptionurl":source,"url":url,"mime":"application/pdf","pagecount":60,
              "timestamp":pin["minute"]+":00Z","sha1":pin["sha1"],"size":4060166,
              "extmetadata":{k:{"value":v} for k,v in {"Copyrighted":"False","License":"pd","LicenseShortName":"Public domain"}.items()}}
        page={"categories":[{"title":"Category:PD-old-100-expired"}],"imageinfo":[info]}
        response={"query":{"pages":{"1":page}}}
        self.assertEqual(checked_document(name,response),(pin["sha1"],4060166))
        del info["pagecount"]
        self.assertEqual(checked_document(name,response),(pin["sha1"],4060166))
        page["categories"]=[{"title":"Category:CC-PD-Mark"}]
        self.assertEqual(checked_document(name,response),(pin["sha1"],4060166))
        info["pagecount"]=61
        with self.assertRaisesRegex(ValueError,"api_pagecount"):
            checked_document(name,response)
        info["pagecount"]=60
        info["extmetadata"]["LicenseUrl"]={"value":"https://example.org/permission"}
        with self.assertRaisesRegex(ValueError,"license_url"):
            checked_document(name,response)
        info["extmetadata"].pop("LicenseUrl")
        page["categories"].append({"title":"Category:Deletion requests"})
        with self.assertRaisesRegex(ValueError,"restrictions"):
            checked_document(name,response)

    @unittest.skipUnless(shutil.which("pdftoppm"),"Poppler installed in media workflow")
    def test_render_first_page(self):
        from PIL import Image
        output=io.BytesIO()
        Image.new("RGB",(80,100),"white").save(output,format="PDF")
        rendered=render_page(output.getvalue(),1,expected_pages=1)
        with self.assertRaisesRegex(ValueError,"page count mismatch"):
            render_page(output.getvalue(),1,expected_pages=2)
        validate_raster(rendered,"png")
        with self.assertRaises(ValueError):
            render_page(output.getvalue(),2)
