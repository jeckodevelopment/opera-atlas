import json
import shutil
import subprocess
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

    @unittest.skipUnless(shutil.which("node"), "Node.js not available")
    def test_public_aliases_hide_typographic_variants_but_keep_distinct_names(self):
        script = r"""
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const code = fs.readFileSync(process.argv[1], "utf8").replace(/\ninitialize\(\);\s*$/, "");
const ctx = { URL, document: { baseURI: "https://opera.plus/atlas/", getElementById() {} } };
vm.runInNewContext(code, ctx);
const names = (title, aliases) => Array.from(ctx.publicComposerAliases({title, aliases}));
assert.deepEqual(names("Matteo D’Amico", ["Matteo D'Amico"]), []);
assert.deepEqual(names("Matteo D’Amico", [" matteo   d'amico ", null, " "]), []);
assert.deepEqual(names("Vincenzo Bellini", ["Vincenzo Salvatore Carmelo Francesco Bellini",
  "VINCENZO SALVATORE CARMELO FRANCESCO BELLINI"]), ["Vincenzo Salvatore Carmelo Francesco Bellini"]);
"""
        subprocess.run(["node", "-e", script, str(SITE / "detail.js")], check=True)

    def test_central_bibliography(self):
        html = (SITE / "credits.html").read_text()
        js = (SITE / "composer-credits.js").read_text()
        self.assertIn('id="composer-biography-source-list"', html)
        self.assertIn('registry.profiles?.[composer.id]?.sources', js)
        registry = json.loads((SITE / "composer-profiles.json").read_text())
        self.assertTrue(all(p.get("sources") for p in registry["profiles"].values()))
