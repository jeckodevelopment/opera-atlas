import json
import tempfile
import unittest
from pathlib import Path
from scripts.pending_work_profiles import artwork_pending_ids


class PendingArtworkRelease(unittest.TestCase):
    def test_only_explicit_verified_pending_work_is_exempt(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "data").mkdir()
            (root / "data/identity-registry.json").write_text(json.dumps({
                "reserved_works": {"test|author": {"id": "oa-w-000162",
                    "status": "source_verified_pending_synopsis"},
                    "other|author": {"id": "oa-w-000163", "status": "other"}}
            }))
            (root / "data/pending-work-profiles.json").write_text(json.dumps({
                "schema_version": 1, "works": [{"title": "Test", "composer": "Author",
                "source_url": "https://example.org/work"}]
            }))
            feed = {"works": {}, "missing_work_ids": ["oa-w-000162", "oa-w-000163"]}
            self.assertEqual(artwork_pending_ids(root, feed), {"oa-w-000162"})
            feed["works"]["oa-w-000162"] = {}
            self.assertEqual(artwork_pending_ids(root, feed), set())
