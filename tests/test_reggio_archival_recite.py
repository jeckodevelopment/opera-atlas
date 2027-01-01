import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from scripts.build_verified_catalog import MANIFEST, approved_regional_archive
from scripts.publish_catalog_v2 import REGISTRY, assemble
from scripts.publish_venue_directory import SOURCE, build
from scripts.local_joomla_index import venue_image
from scripts.reviewed_venue_media import stage, manifest

class ReggioArchivalTest(unittest.TestCase):
    def test_exact_recitals_existing_work_new_venue(self):
        facts=json.loads(MANIFEST.read_text()); reg=json.loads(REGISTRY.read_text())
        g=assemble(facts,reg)
        expected={'oa-r-001863':('oa-w-000005','oa-v-000099','2026-04-30T21:00:00+02:00'),
                  'oa-r-001864':('oa-w-000038','oa-v-000116','2026-08-29T21:30:00+02:00')}
        stagings={s['id']:s for s in g['stagings']}
        seen={}
        for p in g['performances']:
            if p['id'] not in expected: continue
            s=stagings[p['staging_id']]
            self.assertIn(p['source_url'],approved_regional_archive())
            seen[p['id']]=(s['work_id'],s['venue_id'],p['starts_at'])
        self.assertEqual(seen,expected)
        v=next(x for x in g['venues'] if x['id']=='oa-v-000116')
        self.assertEqual(v['name'],'Sagrato Chiesa San Filippo di Pellaro')
        self.assertEqual(v['city'],'Reggio Calabria')
        with TemporaryDirectory() as tmp:
            folder=Path(tmp); stage(folder)
            row=next(x for x in build(json.loads(SOURCE.read_text()),reg)['venues'] if x['id']=='oa-vd-000117')
            photo=venue_image(row,manifest(),{'commons':{},'external':{}},folder)
            self.assertEqual(photo['license'],'Public Domain')
            self.assertTrue((folder/manifest()[row['id']]['public_alias']).is_file())
            self.assertIn('San Filippo di Pellaro',photo['alt'])
