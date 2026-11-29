import io
import hashlib
import unittest
import shutil
from urllib.parse import quote
from scripts.document_atlas_media import PINS, checked_document, endpoints, render_page, exact_url, url_diagnostic, acquire_documents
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
        # Reproduce the documented original-file link returned by Commons.
        tracked = url.replace("%2C", ",") + "?utm_campaign=index&utm_content=original&utm_source=commons.wikimedia.org"
        info["url"] = tracked
        self.assertEqual(checked_document(name,response),(pin["sha1"],4060166))
        self.assertFalse(exact_url(tracked,url))
        self.assertTrue(exact_url(tracked,url,allow_tracking=True))
        # Run 46262624356 confirmed identical host/path and all three names,
        # but values differed. They have no bearing on the requested bytes.
        info["url"] = url + "?utm_campaign=api&utm_content=source-file&utm_source=other"
        self.assertEqual(checked_document(name,response),(pin["sha1"],4060166))
        for invalid in (tracked+"&download=1",tracked.replace("utm_source=commons.wikimedia.org","other=1"),
                        tracked.replace("utm_content=original","utm_content=%0A"),
                        tracked+"#page=2",tracked.replace("upload.wikimedia.org","example.org"),
                        tracked.replace("/9/9b/","/a/ab/"),tracked.replace("utm_content=original","utm_campaign=index")):
            info["url"] = invalid
            with self.assertRaisesRegex(ValueError,"original_url"):
                checked_document(name,response)
        self.assertNotIn("secret",str(url_diagnostic(url+"?x=secret",url)))
        info["url"] = url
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
        with self.assertRaisesRegex(ValueError,"page count mismatch"):
            render_page(output.getvalue(),3,expected_pages=1)

    def test_download_uses_clean_pin_not_tracking_query(self):
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        name = next(iter(PINS))
        payload = b"%PDF-test-data"
        pin = {**PINS[name], "sha1":hashlib.sha1(payload).hexdigest()}
        source, url = endpoints(name,pin)
        info = {"descriptionurl":source,"url":url+"?utm_source=api&utm_campaign=variation&utm_content=original-file",
                "mime":"application/pdf","pagecount":pin["pages"],"timestamp":pin["minute"]+":00Z",
                "sha1":pin["sha1"],"size":len(payload),
                "extmetadata":{k:{"value":v} for k,v in {"Copyrighted":"False","License":"pd","LicenseShortName":"Public domain"}.items()}}
        page = {"title":"File:"+name,"categories":[{"title":"Category:PD-old-100-expired"}],"imageinfo":[info]}
        response = {"query":{"pages":{"1":page}}}
        # A minimal PNG-signature fixture isolates the URL/download contract;
        # raster decoding is covered by the separate Poppler/Pillow test.
        png = b"\x89PNG\r\n\x1a\n" + b"IEND\xaeB\x60\x82"
        calls=[]
        def download(address, hosts, limit, mimes):
            calls.append(address)
            return payload,"application/pdf"
        report={"entries":{}}
        with tempfile.TemporaryDirectory() as folder, patch("scripts.document_atlas_media.PINS",{name:pin}):
            acquire_documents(Path(folder),report,lambda data, ext: None,api=lambda *a,**kw:response,
                              download=download,render=lambda *a,**kw:png,now=100)
        self.assertEqual(calls,[url])
        self.assertEqual(report["entries"][name]["status"],"staged")

    def test_provenzale_only_known_missing_author_category(self):
        name = next(n for n in PINS if n.startswith("Francesco Provenzale"))
        pin = PINS[name]
        source, url = endpoints(name,pin)
        info = {"descriptionurl":source,"url":url,"mime":"application/pdf","pagecount":86,
                "timestamp":pin["minute"]+":00Z","sha1":pin["sha1"],"size":5729421,
                "extmetadata":{k:{"value":v} for k,v in {"Copyrighted":"False","License":"pd","LicenseShortName":"Public domain"}.items()}}
        categories = [{"title":"Category:PD US expired"},{"title":"Category:Files with no machine-readable author"}]
        response = {"query":{"pages":{"1":{"categories":categories,"imageinfo":[info]}}}}
        self.assertEqual(checked_document(name,response),(pin["sha1"],5729421))
        info["sha1"] = "a"*40
        with self.assertRaisesRegex(ValueError,"source_sha1"):
            checked_document(name,response)
        info["sha1"] = pin["sha1"]
        categories.append({"title":"Category:Deletion requests"})
        with self.assertRaisesRegex(ValueError,"restrictions"):
            checked_document(name,response)
        categories.pop()
        info["extmetadata"]["Restrictions"]={"value":"Other restrictions"}
        with self.assertRaisesRegex(ValueError,"restrictions"):
            checked_document(name,response)
