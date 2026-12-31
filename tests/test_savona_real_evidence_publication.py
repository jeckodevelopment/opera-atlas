"""Archived official evidence checks shared-page promotion at both real venues.

A later changing calendar is not a fixed-count test fixture.
"""
import json
import unittest
from pathlib import Path
from opera_atlas.reobservations import base_id
from datetime import date
from scripts.auto_catalogue import promote,split_verified_season
from scripts.build_verified_catalog import MANIFEST
from scripts.publish_catalog_v2 import REGISTRY

SOURCE="savona-giocosa-rolling-opera"
URL="https://operagiocosa.it/"
CID=base_id(SOURCE,URL)
class SavonaRealEvidenceToCatalogTests(unittest.TestCase):
    def test_archived_evidence_preserves_all_verified_public_slots(self):
        official=json.loads((Path(__file__).parent/"fixtures/savona-official-2026-12-31.json").read_text())
        item=official["evidence"][0]
        self.assertEqual(item["candidate_id"],CID)
        self.assertEqual(item["status"],"needs_editorial_review")
        self.assertEqual(len(item["event_facts"]),7)
        self.assertEqual(len(split_verified_season(item)),4)
        candidate={"schema_version":1,"candidates":[{"id":CID,"source_key":SOURCE,"official_url":URL,"status":"needs_review"}]}
        original=json.loads(MANIFEST.read_text())
        registry=json.loads(REGISTRY.read_text())
        result,ids,authorized,stats=promote(original,registry,official,candidate,[],today=date(2026,12,31))
        expected={
            ("L'arca di Noè","Teatro Chiabrera","2026-06-06","18:00"),
            ("La traviata","Teatro Chiabrera","2026-10-23","20:00"),
            ("La traviata","Teatro Chiabrera","2026-10-24","18:00"),
            ("La traviata","Teatro Chiabrera","2026-10-25","15:30"),
            ("I salvatori della mezzanotte","Teatro Chiabrera","2026-11-07","18:00"),
            ("Nabucco","Fortezza del Priamar","2026-06-25","21:15"),
            ("Nabucco","Fortezza del Priamar","2026-06-27","21:15"),
        }
        published={(p["title"],p["venue"],d,t) for p in result["productions"] if p["municipality"]=="Savona" for d,t in p["dates"]}
        self.assertTrue(expected<=published,stats)
        self.assertNotIn(("Nabucco","Fortezza del Priamar","2026-06-23","21:15"),published)
        self.assertIn(URL,authorized)
        again,again_ids,_,repeat=promote(result,ids,official,candidate,authorized,today=date(2026,12,31))
        self.assertEqual(repeat["new_recite"],0)
        self.assertEqual(again,result)
        self.assertEqual(again_ids,ids)
