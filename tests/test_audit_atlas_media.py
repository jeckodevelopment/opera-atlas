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
