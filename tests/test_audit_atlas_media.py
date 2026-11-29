import json
from pathlib import Path
import tempfile
import unittest
from scripts.audit_atlas_media import review_queue

class AuditMediaTests(unittest.TestCase):
    def test_external_credit_not_permission_and_candidate_not_approved(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root/"data").mkdir()
            url = "https://example.org/press.jpg"
            (root/"data/composer-editorial-images.json").write_text(json.dumps({"images":{"X":{"url":url,"credit":"credit","preserve_integrity":True}}}))
            (root/"data/media-replacement-candidates.json").write_text(json.dumps({"commons":{"Old.jpg":[{"file":"New.jpg"}]}}))
            report = {"entries":{"Old.jpg":{"status":"rights_review","origins":["feed"],"reason":"license_review"},
                                 "New.jpg":{"status":"staged","origins":["review_candidate:Old.jpg"]}},
                      "external_review":{url:["data"]}}
            queue = review_queue(root, report)
            self.assertEqual(queue["commons"]["Old.jpg"]["alternatives"][0]["acquisition_status"],"staged")
            self.assertEqual(queue["commons"]["Old.jpg"]["decision"],"review_before_copy")
            self.assertFalse(queue["external"][url]["copy_allowed"])
            self.assertEqual(queue["external"][url]["decision"],"restricted_editorial_review_no_conversion")


    def test_external_candidate_staged_does_not_authorize_original(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root/"data").mkdir()
            url = "https://example.org/production.jpg"
            (root/"data/media-replacement-candidates.json").write_text(json.dumps({"commons":{},"external":{url:[{"file":"Historical.jpg","work_id":"work-a"}]}}))
            report = {"entries":{"Historical.jpg":{"status":"staged","origins":["review_candidate:"+url]}},
                      "external_review":{url:["work-a"]}}
            result = review_queue(root, report)
            self.assertEqual(result["summary"]["external_with_ready_alternative"],1)
            self.assertFalse(result["external"][url]["copy_allowed"])
            self.assertEqual(result["external"][url]["alternatives"][0]["work_id"],"work-a")

    def test_document_diagnostic_is_not_counted_as_an_original(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            report = {"entries":{"Source.pdf":{"status":"rights_review","origins":["review_candidate:Original.png"],"reason":"document check failed: original_url","phase":"document_rights_check","url_diagnostic":{"host":"upload.wikimedia.org","query_keys":["utm_source"]}}},"external_review":{}}
            queue = review_queue(root,report)
            self.assertEqual(queue["summary"]["commons"],0)
            self.assertEqual(queue["summary"]["document_status"],{"rights_review":1})
            self.assertEqual(queue["documents"]["Source.pdf"]["reason"],"document check failed: original_url")

    def test_program_identity_is_carried_to_artwork(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            path=root/"public/catalog/programs.json"
            path.parent.mkdir(parents=True)
            url="https://example.org/program.jpg"
            path.write_text(json.dumps({"programs":[{"id":"oa-p-example","components":[{"title":"Il tabarro"}],"artwork":{"image_url":url}}]}))
            result=review_queue(root,{"entries":{},"external_review":{url:["programs"]}})
            self.assertEqual(result["external"][url]["records"][0]["program_id"],"oa-p-example")
            self.assertEqual(result["external"][url]["records"][0]["component_titles"],["Il tabarro"])
