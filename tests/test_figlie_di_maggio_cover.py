"""The contextual cover is authentic, credited and not a production image."""
import json
import unittest
from scripts import publish_work_posters as posters


class FiglieDiMaggioCoverTests(unittest.TestCase):
    def test_exact_identity_and_contextual_attribution(self):
        wid = "oa-w-000150"
        registry = json.loads(posters.REGISTRY.read_text(encoding="utf-8"))
        work = next(w for w in registry["works"].values() if w["id"] == wid)
        self.assertEqual((work["title"], work["composer"]), ("Figlie di maggio", "Cristian Carrara"))
        source = json.loads(posters.ARCHIVE.read_text(encoding="utf-8"))["works_by_id"][wid]
        feed = json.loads(posters.OUTPUT.read_text(encoding="utf-8"))
        record = feed["works"][wid]
        self.assertEqual(source["composer"], work["composer"])
        self.assertIn("IMG-00001416", source["file"])
        self.assertIn("1918", record["alt"])
        self.assertIn("non è una locandina", record["alt"])
        self.assertIn("Archivio di Stato di Cagliari", record["credit"])
        self.assertIn("publicdomain/mark/1.0", record["license"])
        self.assertNotIn(wid, feed["missing_work_ids"])
        posters.check()
