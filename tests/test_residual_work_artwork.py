"""Verify the last two reviewed work images and prevent identity confusion."""
import json
import unittest
from scripts import publish_work_posters as posters
from opera_atlas.verified_original_work_art import is_verified_original_art


class ResidualWorkArtworkTests(unittest.TestCase):
    def test_henze_context_is_explicit(self):
        manifest = json.loads(posters.OUTPUT.read_text(encoding="utf-8"))
        record = manifest["works"]["oa-w-000151"]
        self.assertIn("Centro_Gallego", record["image_url"])
        self.assertIn("non raffigura Rachel", record["alt"])
        self.assertIn("PD-Cuba", record["license"])

    def test_albinoni_exact_source_not_telemann(self):
        manifest = json.loads(posters.OUTPUT.read_text(encoding="utf-8"))
        record = manifest["works"]["oa-w-000154"]
        self.assertTrue(is_verified_original_art(record, title="Pimpinone", composer="Tomaso Albinoni"))
        self.assertFalse(is_verified_original_art(record, title="Pimpinone", composer="Georg Philipp Telemann"))
        self.assertFalse(is_verified_original_art(dict(record, image_url="https://example.com/other.jpg"),
                                                  title="Pimpinone", composer="Tomaso Albinoni"))
        self.assertIn("1708", record["alt"])
        self.assertIn("publicdomain/mark/1.0", record["license"])
        self.assertNotIn("oa-w-000154", manifest["missing_work_ids"])
        posters.check()
