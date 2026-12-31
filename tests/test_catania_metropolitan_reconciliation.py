"""The verified Carmen venue correction preserves every existing recita ID."""
import copy
import json
import unittest
from scripts import reconcile_catania_metropolitan as m
from scripts.recite_coverage import detect

class CataniaMetropolitanReconciliationTests(unittest.TestCase):
    def setUp(self):
        self.f=json.loads(m.MANIFEST.read_text())
        self.r=json.loads(m.REGISTRY.read_text())
        self.e=json.loads(m.DETAILS.read_text())

    def test_exact_verified_current_schedule_preserves_prior_ids_and_coverage(self):
        f,r,moved=m.reconcile(self.f,self.r,self.e)
        self.assertIn(moved,(0,7))
        self.assertEqual(self.r['performances'],r['performances'])
        self.assertEqual(self.r['stagings'][m.KEY]['id'],r['stagings'][m.KEY]['id'])
        p=next(x for x in f['productions'] if x['key']==m.KEY)
        self.assertEqual(p['venue'],m.NEW)
        self.assertEqual(sorted(map(tuple,p['dates'])),list(m.SLOTS))
        self.assertEqual(m.reconcile(f,r,self.e),(f,r,0))
        coverage=detect(f,self.e,registry=r,candidates=json.loads((m.DETAILS.parent/'season-index-candidates.json').read_text()))
        metro=next(x for x in coverage['venues'] if x['venue']==m.NEW)
        # Other verified productions can be added at the Metropolitan.
        # Carmen's immutable schedule and IDs are asserted above.
        self.assertGreaterEqual(metro['published'],len(m.SLOTS))
        self.assertEqual(metro['published'],metro['found'])
        self.assertEqual(metro['missing'],0)
        self.assertFalse(any(x['scope']=='unresolved_venue_identity' and 'Sala Grande' in x['venue'] for x in coverage['venues']))

    def test_mismatching_evidence_cannot_relocate(self):
        if next(x for x in self.f['productions'] if x['key']==m.KEY)['venue']==m.NEW:
            self.skipTest('Original venue already migrated')
        bad=copy.deepcopy(self.e)
        row=next(x for x in bad['evidence'] if x['candidate_id']==m.OBSERVATION)
        row['event_facts'][0]['starts_at']='2027-02-14T20:31:00+01:00'
        with self.assertRaises(ValueError):m.reconcile(self.f,self.r,bad)
