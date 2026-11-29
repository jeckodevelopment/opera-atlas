import json
import tempfile
import unittest
from pathlib import Path
from urllib.error import HTTPError
from unittest.mock import patch

from scripts.stage_atlas_media import stage, split_batch, retry_delay


class BatchedMediaTests(unittest.TestCase):
    def test_title_mapping_never_crosses_identity(self):
        response = {"query":{"normalized":[{"from":"File:a.jpg","to":"File:A.jpg"}],
                             "redirects":[{"from":"File:B.jpg","to":"File:C.jpg"}],
                             "pages":{"1":{"title":"File:A.jpg","imageinfo":[{"sha1":"a"}]},
                                      "2":{"title":"File:C.jpg","imageinfo":[{"sha1":"c"}]}}}}
        result = split_batch(response, ["File:a.jpg","File:B.jpg"])
        self.assertEqual(result["File:a.jpg"]["query"]["pages"]["1"]["imageinfo"][0]["sha1"], "a")
        self.assertEqual(result["File:B.jpg"]["query"]["pages"]["2"]["imageinfo"][0]["sha1"], "c")
        with self.assertRaises(ValueError):
            split_batch(response, ["File:Unknown.jpg"])
        with self.assertRaises(ValueError):
            split_batch({**response,"continue":{"clcontinue":"x"}}, ["File:a.jpg"])

    def test_429_stops_entire_batch_and_persists_cooldown(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/"data").mkdir()
            (root/"data/venue-directory.json").write_text(json.dumps({"venues":[{"photo_file":f"Image {i:02}.jpg"} for i in range(25)]}))
            cache = root/"cache"
            error = HTTPError("https://commons.wikimedia.org/w/api.php",429,"limited",{"Retry-After":"1800"},None)
            with patch("scripts.stage_atlas_media.commons_api",side_effect=error) as api:
                first = stage(root,cache,100)
                self.assertEqual(api.call_count,1)
                self.assertEqual(len(api.call_args.kwargs["titles"].split("|")),10)
                self.assertEqual(first["attempted"],1)
                self.assertEqual(first["pause_reason"],"rights_api_throttle")
                self.assertEqual(sum(v["status"]=="not_attempted" for v in first["entries"].values()),24)
                second = stage(root,cache,100)
                self.assertEqual(api.call_count,1)
                self.assertEqual(second["attempted"],0)
                self.assertEqual(second["pause_reason"],"persisted_cooldown")
            self.assertEqual(retry_delay(error,0),1800)

    def test_aggregate_rights_checks(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/"data").mkdir()
            (root/"data/venue-directory.json").write_text(json.dumps({"venues":[{"photo_file":f"Image {i:02}.jpg"} for i in range(23)]}))
            def api(endpoint, **params):
                titles = params["titles"].split("|")
                return {"query":{"pages":{str(i):{"title":title,"missing":""} for i,title in enumerate(titles)}}}
            with patch("scripts.stage_atlas_media.commons_api",side_effect=api) as call, patch("scripts.stage_atlas_media.time.sleep"):
                report = stage(root,root/"cache",100)
            self.assertEqual(call.call_count,3)
            self.assertEqual(report["batch_requests"],3)
            self.assertEqual(report["attempted"],23)
            self.assertTrue(all(v["reason"]=="file_unconfirmed" for v in report["entries"].values()))
