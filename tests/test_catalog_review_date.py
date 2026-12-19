"""Regression tests for the canonical publication review date."""
import json
import tempfile
import unittest
from pathlib import Path

from scripts.catalog_review_date import sync_review_date


class CatalogReviewDateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.source = root / "source.json"
        self.previous = root / "manifest.json"
        self.facts = {"reviewed_on": "2026-12-08", "works": []}
        self.source.write_text(json.dumps(self.facts, indent=2) + "\n", encoding="utf-8")
        self.old = {"reviewed_on": "2026-12-08", "files": {"works": {"sha256": "abc"}}}
        self.previous.write_text(json.dumps(self.old), encoding="utf-8")

    def sync(self, manifest):
        sync_review_date(self.facts, manifest, source=self.source,
                         previous=self.previous, today="2026-12-19")

    def test_changed_feed_updates_both_dates_and_preserves_source(self):
        manifest = {"reviewed_on": "2026-12-08", "files": {"works": {"sha256": "def"}}}
        self.sync(manifest)
        self.assertEqual(manifest["reviewed_on"], "2026-12-19")
        self.assertEqual(self.facts["reviewed_on"], "2026-12-19")
        self.assertEqual(json.loads(self.source.read_text())["reviewed_on"], "2026-12-19")
        self.assertEqual(self.facts["works"], [])

    def test_unchanged_feed_does_not_touch_source(self):
        before = self.source.read_bytes()
        manifest = dict(self.old)
        self.sync(manifest)
        self.assertEqual(self.source.read_bytes(), before)
        self.assertEqual(manifest["reviewed_on"], "2026-12-08")

    def test_initial_release_keeps_explicit_date(self):
        self.previous.unlink()
        manifest = dict(self.old)
        self.sync(manifest)
        self.assertEqual(manifest["reviewed_on"], "2026-12-08")

    def test_date_never_moves_backwards(self):
        self.old["reviewed_on"] = "2026-12-20"
        self.previous.write_text(json.dumps(self.old), encoding="utf-8")
        manifest = {"reviewed_on": "2026-12-08", "files": {}}
        self.sync(manifest)
        self.assertEqual(manifest["reviewed_on"], "2026-12-20")

    def test_mismatched_source_is_rejected(self):
        self.source.write_text('{"reviewed_on":"different"}', encoding="utf-8")
        with self.assertRaises(ValueError):
            self.sync({"reviewed_on": "2026-12-08", "files": {}})


if __name__ == "__main__":
    unittest.main()
