"""Public attribution and sourced biographies for the December composer lot."""
import json
import unittest
from pathlib import Path

from scripts.publish_integration_index import build


ROOT = Path(__file__).resolve().parents[1]
CASES = (
    (74, 139, "nino-rota"),
    (75, 142, "maurice-ravel"),
    (76, 143, "david-lang"),
    (77, 146, "charles-gounod"),
    (78, 147, "lucia-ronchetti"),
    (79, 151, "hans-werner-henze"),
    (80, 154, "tomaso-albinoni"),
)


class ComposerProfilesTest(unittest.TestCase):
    def test_public_graph_profiles_and_rights(self):
        index = build(ROOT, "a" * 40)
        entities = {e["id"]: e for e in index["entities"]}
        profiles = json.loads((ROOT / "site/composer-profiles.json").read_text())["profiles"]
        for composer_number, work_number, slug in CASES:
            cid, wid = f"oa-c-{composer_number:06}", f"oa-w-{work_number:06}"
            with self.subTest(slug=slug):
                self.assertEqual(entities[wid]["composer_ids"], [cid])
                self.assertEqual(entities[cid]["url"], f"https://opera.plus/atlas/compositori/{slug}/")
                self.assertGreater(len(profiles[cid]["biography"]), 150)
                self.assertGreaterEqual(len(profiles[cid]["sources"]), 2)
                image = entities[cid]["image"]
                self.assertTrue(image["source_url"].startswith("https://commons.wikimedia.org/"))
                self.assertTrue(image["credit"])
                self.assertTrue(image["license_url"])


if __name__ == "__main__":
    unittest.main()
