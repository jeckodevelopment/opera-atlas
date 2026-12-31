"""Independent artwork recovery and review-only archival search."""
import json
import unittest
from scripts import publish_work_posters as posters
from scripts.research_work_artwork import research, WikimediaError


class WorkArtworkRecoveryTests(unittest.TestCase):
    def test_historical_donizetti_artwork_uses_exact_ids(self):
        registry = json.loads(posters.ARCHIVE.read_text(encoding="utf-8"))
        feed = json.loads(posters.OUTPUT.read_text(encoding="utf-8"))
        for wid, title in (("oa-w-000152", "Fille"), ("oa-w-000153", "Poliuto")):
            item = registry["works_by_id"][wid]
            self.assertEqual(item["composer"], "Gaetano Donizetti")
            self.assertIn(title, item["file"])
            self.assertIn("Public domain", item["license"])
            self.assertEqual(feed["works"][wid]["kind"], "archival_work_image")
            self.assertNotIn(wid, feed["missing_work_ids"])

    def test_search_is_bounded_and_never_approves_a_match(self):
        work = {"work_id": "id1", "title": "Pimpinone", "composer": "Tomaso Albinoni"}
        other = {"work_id": "id2", "title": "Pimpinone", "composer": "Georg Telemann"}
        calls = []
        def lookup(endpoint, **kwargs):
            calls.append(kwargs)
            return {"query": {"search": [{"title": "File:Possible.jpg", "pageid": 123}]}}
        rows = research([work, other], [], lookup=lookup, limit=1)
        self.assertEqual(len(calls), 1)
        self.assertIn("Albinoni", calls[0]["srsearch"])
        self.assertEqual(rows[0]["status"], "review_required")
        self.assertNotIn("image_url", rows[0])
        self.assertEqual(rows[1]["status"], "queued")

    def test_explicit_unillustrated_decision_survives_search(self):
        work = {"work_id": "id1", "title": "La serva ladrona", "composer": "Alessandro Meacci"}
        old = {**work, "status": "no_commons_match", "publication_without_artwork": True,
               "source_url": "https://example.org/work", "checked_at": "2026-12-20"}
        def lookup(*args, **kwargs):
            self.fail("An approved editorial decision must be preserved")
        self.assertEqual(research([work], [old], lookup=lookup), [old])

    def test_failed_search_keeps_previous_leads(self):
        work = {"work_id": "id1", "title": "Pimpinone", "composer": "Tomaso Albinoni"}
        old = {**work, "candidates": [{"file": "File:Possible.jpg", "page_id": 1}]}
        def lookup(*args, **kwargs):
            raise WikimediaError("unavailable")
        rows = research([work], [old], lookup=lookup)
        self.assertEqual(rows[0]["status"], "retry_required")
        self.assertEqual(rows[0]["candidates"], old["candidates"])

    def test_workflow_independent_from_catalog_crawl(self):
        text = (posters.ROOT / ".github/workflows/refresh-work-artwork.yml").read_text()
        self.assertIn("group: opera-atlas-work-artwork", text)
        self.assertIn("python -m scripts.publish_work_posters --allow-network", text)
        self.assertLess(text.index("run: python -m scripts.publish_work_posters\n"),text.index("Test poster identity and recovery"))
        self.assertIn("python -m scripts.publish_work_posters --check", text)
        self.assertIn("python -m scripts.safe_push_catalog", text)
        self.assertIn("python -m scripts.research_work_artwork", text)
        self.assertNotIn("python -m scripts.auto_catalogue", text)
