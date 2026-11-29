import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from scripts.plan_atlas_media import build


class MediaPlanTests(unittest.TestCase):
    def test_original_priority_and_explicit_selection(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/"data").mkdir()
            url = "https://example.org/work.jpg"
            other = "https://example.org/other.jpg"
            (root/"data/media-replacement-candidates.json").write_text(json.dumps({"schema_version":1,"commons":{"Old.jpg":[{"file":"New.jpg"}]},"external":{url:[{"file":"New.jpg","work_id":"W"}],other:[{"file":"New.jpg","work_id":"X"}]}}))
            (root/"data/media-resolution-selections.json").write_text(json.dumps({"schema_version":1,"commons":{"Old.jpg":{"file":"New.jpg","kind":"historical","alt":"Historical"}},"external":{url:{"file":"New.jpg","kind":"historical","alt":"Historical","work_id":"W"},other:{"file":"New.jpg","kind":"historical","alt":"Historical","work_id":"X"}}}))
            record = {"path":"/atlas/assets/images/media/x.webp","source_url":"https://commons.wikimedia.org/wiki/File:New.jpg","author":"A","license":"Public Domain","license_url":"https://commons.wikimedia.org/wiki/File:New.jpg","credit":"A","modifications":"Converted"}
            inv = {"commons":{"Old.jpg":["registry"],"New.jpg":["review_candidate:Old.jpg"]},"external_review":{url:["work"],other:["work"]}}
            audit = {"external":{url:{"records":[{"work_id":"W"}]},other:{"records":[{"work_id":"Y"}]}}}
            with patch("scripts.plan_atlas_media.manifest",return_value={"New.jpg":record}), patch("scripts.plan_atlas_media.validate"), patch("scripts.plan_atlas_media.inventory",return_value=inv):
                plan = build(root,root,audit)
            self.assertFalse(plan["release_enabled"])
            self.assertEqual(plan["resolutions"]["commons"]["Old.jpg"]["status"],"alternative_ready")
            self.assertEqual(plan["resolutions"]["external"][url]["status"],"alternative_ready")
            self.assertEqual(plan["resolutions"]["external"][other]["status"],"identity_review")
            self.assertEqual(plan["pending_rights"]["external"][other]["review"]["decision"],"review_required")
            self.assertNotIn(url,plan["pending_rights"]["external"])
            self.assertEqual(len(plan["credits"]),1)
            self.assertEqual(len(plan["credits"]["New.jpg"]["uses"]),2)
            with patch("scripts.plan_atlas_media.manifest",return_value={"New.jpg":record,"Old.jpg":record}), patch("scripts.plan_atlas_media.validate"), patch("scripts.plan_atlas_media.inventory",return_value=inv):
                self.assertEqual(build(root,root,audit)["resolutions"]["commons"]["Old.jpg"]["status"],"original_ready")
