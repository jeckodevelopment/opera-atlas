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

    def test_program_and_exact_documentary_photo_identity(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/"data").mkdir()
            p="https://example.org/program.jpg"
            c="https://example.org/portrait.jpg"
            bad="https://example.org/other.jpg"
            opts={p:{"file":"New.jpg","program_id":"oa-p-one","component_title":"Il tabarro","kind":"historical_program_component"},
                  c:{"file":"EEG piano duel.jpg","composer_id":"oa-c-000058","kind":"documentary_photo"},
                  bad:{"file":"New.jpg","composer_id":"oa-c-000058","kind":"documentary_photo"}}
            (root/"data/media-replacement-candidates.json").write_text(json.dumps({"schema_version":1,"external":{k:[v] for k,v in opts.items()}}))
            (root/"data/media-resolution-selections.json").write_text(json.dumps({"schema_version":1,"external":{k:{**v,"alt":"Accurate caption"} for k,v in opts.items()}}))
            record={"path":"/atlas/assets/images/media/x.webp","source_url":"https://commons.wikimedia.org/wiki/File:New.jpg","author":"A","license":"CC-BY-SA-3.0","license_url":"https://creativecommons.org/licenses/by-sa/3.0/","credit":"A","modifications":"Converted"}
            audit={"external":{p:{"records":[{"program_id":"oa-p-one","component_titles":["Il tabarro"]}]},
                               c:{"records":[{"composer_id":"oa-c-000058","name":"Orazio Sciortino","media_kind":"portrait"}]},
                               bad:{"records":[{"composer_id":"oa-c-000058","name":"Orazio Sciortino","media_kind":"portrait"}]}}}
            inv={"commons":{},"external_review":{p:["programs"],c:["editorial"],bad:["editorial"]}}
            with patch("scripts.plan_atlas_media.manifest",return_value={"New.jpg":record,"EEG piano duel.jpg":record}), patch("scripts.plan_atlas_media.validate"), patch("scripts.plan_atlas_media.inventory",return_value=inv):
                result=build(root,root,audit)["resolutions"]["external"]
                self.assertEqual(result[p]["status"],"alternative_ready")
                self.assertEqual(result[c]["status"],"alternative_ready")
                self.assertEqual(result[bad]["status"],"identity_review")
                audit["external"][p]["records"][0]["component_titles"]=["Another work"]
                self.assertEqual(build(root,root,audit)["resolutions"]["external"][p]["status"],"identity_review")
