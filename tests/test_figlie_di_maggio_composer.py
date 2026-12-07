"""Regression for the source-verified Carrara credit and public composer route."""
import json
import unittest
from pathlib import Path

from scripts.publish_integration_index import build


ROOT = Path(__file__).resolve().parents[1]
CID = "oa-c-000073"
WID = "oa-w-000150"


class FiglieDiMaggioComposerTest(unittest.TestCase):
    def test_composer_link_and_profile(self):
        index = build(ROOT, "a" * 40)
        entities = {e["id"]: e for e in index["entities"]}
        self.assertEqual(entities[WID]["composer_ids"], [CID])
        self.assertEqual(entities[CID]["title"], "Cristian Carrara")
        self.assertEqual(entities[CID]["url"], "https://opera.plus/atlas/compositori/cristian-carrara/")
        self.assertFalse(any(row["work_id"] == WID for row in
                             index["diagnostics"]["unresolved_composer_works"]))
        self.assertIsNone(entities[CID]["image"])
        profile = json.loads((ROOT / "site/composer-profiles.json").read_text())["profiles"][CID]
        self.assertEqual(profile["years"], "1977")
        self.assertEqual(profile["birth"], "Pordenone")
        self.assertIn("Figlie di maggio", profile["biography"])
        self.assertIn("https://www.liricocagliari.it/evento/figlie-di-maggio/",
                      {source["url"] for source in profile["sources"]})


if __name__ == "__main__":
    unittest.main()
