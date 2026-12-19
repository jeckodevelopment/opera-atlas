import json
import tempfile
import unittest
from pathlib import Path
from scripts.pending_work_profiles import reviewed_unillustrated_ids


class ReviewedUnillustratedTests(unittest.TestCase):
    def test_only_explicit_matching_missing_identity_is_exempt(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "data").mkdir()
            (root / "data/identity-registry.json").write_text(json.dumps({
                "reserved_works": {"key": {"id": "oa-w-000164", "title": "La serva ladrona",
                                           "composer": "Alessandro Meacci"}}}))
            row = {"work_id": "oa-w-000164", "title": "La serva ladrona",
                   "composer": "Alessandro Meacci", "status": "no_commons_match",
                   "source_url": "https://www.euritmus.com/2756-2/",
                   "publication_without_artwork": True}
            path = root / "data/work-artwork-review.json"
            feed = {"works": {}, "missing_work_ids": ["oa-w-000164"]}
            def check():
                path.write_text(json.dumps({"schema_version": 1, "works": [row]}))
                return reviewed_unillustrated_ids(root, feed)
            self.assertEqual(check(), {"oa-w-000164"})
            row["composer"] = "Other"
            self.assertEqual(check(), set())
            row["composer"] = "Alessandro Meacci"
            row["publication_without_artwork"] = False
            self.assertEqual(check(), set())
            row["publication_without_artwork"] = True
            feed["works"]["oa-w-000164"] = {}
            self.assertEqual(check(), set())

class CanonicalReviewedUnillustratedTests(unittest.TestCase):
    def test_canonical_work_requires_exact_explicit_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "data").mkdir()
            (root / "data/identity-registry.json").write_text(json.dumps({
                "works": {"caruso": {"id": "oa-w-000165", "title": "Caruso & the Girl",
                                     "composer": "Paolo Coggiola"}}}))
            row = {"work_id": "oa-w-000165", "title": "Caruso & the Girl",
                   "composer": "Paolo Coggiola", "status": "no_commons_match",
                   "source_url": "https://teatroliricogiorgiogaber.it/produzione/caruso-the-girl/",
                   "publication_without_artwork": True}
            path = root / "data/work-artwork-review.json"
            feed = {"works": {}, "missing_work_ids": ["oa-w-000165"]}
            def check():
                path.write_text(json.dumps({"schema_version": 1, "works": [row]}))
                return reviewed_unillustrated_ids(root, feed)
            self.assertEqual(check(), {"oa-w-000165"})
            row["composer"] = "Other"
            self.assertEqual(check(), set())
            row["composer"] = "Paolo Coggiola"
            row["publication_without_artwork"] = False
            self.assertEqual(check(), set())
