import json
import unittest
from pathlib import Path

SITE = Path(__file__).resolve().parents[1] / "site"

class ComposerBiographyLayoutTests(unittest.TestCase):
    def test_biography_inside_intro_before_metrics(self):
        js = (SITE / "detail.js").read_text()
        section = js.split("async function renderComposerDetail", 1)[1].split("async function initialize", 1)[0]
        self.assertLess(section.index("copy.append(bio)"), section.index('const metrics=node("div","atlas-detail-metrics")'))
        self.assertIn("panel.append(copy,metrics)", section)
        self.assertNotIn("profile.sources", section)
        self.assertNotIn("content.append(bio)", section)

    def test_central_bibliography(self):
        html = (SITE / "credits.html").read_text()
        js = (SITE / "composer-credits.js").read_text()
        self.assertIn('id="composer-biography-source-list"', html)
        self.assertIn('registry.profiles?.[composer.id]?.sources', js)
        registry = json.loads((SITE / "composer-profiles.json").read_text())
        self.assertTrue(all(p.get("sources") for p in registry["profiles"].values()))
