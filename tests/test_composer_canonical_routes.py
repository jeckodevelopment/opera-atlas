import json
import unittest
from pathlib import Path
from scripts.atlas_seo import composer_slugs, published_composers

ROOT = Path(__file__).resolve().parents[1]

class ComposerCanonicalRoutes(unittest.TestCase):
    def test_registry_covers_published_composers(self):
        slugs = composer_slugs()
        self.assertEqual(slugs["oa-c-000041"], "giuseppe-verdi")
        for composer in published_composers(ROOT / "public/catalog/v2"):
            self.assertIn(composer["id"], slugs)
        self.assertEqual(len(slugs), len(set(slugs.values())))

    def test_shared_client_and_directory_route(self):
        site = ROOT / "site"
        self.assertIn('OperaAtlasComposers.url(composer)', (site / "detail.js").read_text())
        self.assertIn('Esplora i compositori', (site / "directory.js").read_text())
        self.assertIn('^compositori/$', (site / ".htaccess").read_text())
        self.assertIn('composer-profiles.json', (ROOT / "scripts/deploy_atlas.py").read_text())
        self.assertIn('R=301,L,NE', (ROOT / "scripts/prerender_atlas.py").read_text())
