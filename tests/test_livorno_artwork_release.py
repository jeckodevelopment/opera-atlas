import json
from pathlib import Path
import unittest
from scripts.stage_site_work_artwork import acquire, exact, validate_webp
from scripts.pending_work_profiles import reviewed_unillustrated_ids
ROOT=Path(__file__).resolve().parents[1]
class LivornoReleaseArtworkTests(unittest.TestCase):
    def test_adriano_local_original_and_calaf_review(self):
        feed=json.loads((ROOT/'public/catalog/work-posters.json').read_text())
        pins=json.loads((ROOT/'data/site-work-artwork.json').read_text())['works']
        pin=pins['oa-w-000171']
        self.assertTrue(exact(feed['works']['oa-w-000171'],pin,'oa-w-000171'))
        image=acquire(pin,lambda *a,**kw:self.fail('verified local asset must not download'))
        validate_webp(image)
        self.assertIn('oa-w-000172',reviewed_unillustrated_ids(ROOT,feed))
        self.assertNotIn('oa-w-000171',reviewed_unillustrated_ids(ROOT,feed))

