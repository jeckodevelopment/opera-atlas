import json
import unittest
from opera_atlas import ravenna_alighieri_rolling as r
from scripts.discover_season_indexes import extract, eligible
from scripts.collect_candidate_details import parse_known_opera_detail
from scripts.build_verified_catalog import build, MANIFEST
from scripts.publish_catalog_v2 import REGISTRY, assemble

URL='https://www.teatroalighieri.org/events/la-citta-di-vetro/'
PAGE='''<div class="post-thumbnail"></div><p>Opera in due atti<br>musica <strong>Maria Rossi</strong><br>libretto X</p><hr><h1 class="entry-title">La città di vetro</h1><div class="event-details text-uppercase normal"><div class="sep pb-3">Stagione d’Opera e Danza</div><div class="sep py-3">Opera</div><div class="sep evt-date-list py-3"><div>13 February 2028<br>ore 20:00</div><div>14 February 2028<br>ore 15:30</div></div><div class="sep py-3">Teatro Alighieri</div>Google Calendar</div>'''

class RavennaAlighieriTests(unittest.TestCase):
    def test_future_title_and_public_slots(self):
        listing=f'<body class="archive tax-genres term-opera"><div class="row event-row"><div>Teatro Alighieri</div><h2 class="mt-3"><a class="black" href="{URL}">La città di vetro</a></h2></div></body>'
        self.assertTrue(eligible(r.KEY,URL))
        self.assertEqual(extract(r.KEY,r.INDEX,listing,1),[URL])
        self.assertEqual(parse_known_opera_detail(r.KEY,URL,PAGE,{"works":{}}),[
            {"event_title":"La città di vetro","composer":"Maria Rossi","venue":"Teatro Dante Alighieri","date":"2028-02-13","starts_at":"2028-02-13T20:00:00+01:00"},
            {"event_title":"La città di vetro","composer":"Maria Rossi","venue":"Teatro Dante Alighieri","date":"2028-02-14","starts_at":"2028-02-14T15:30:00+01:00"}])
    def test_reject_other_venue_and_school_and_cancelled(self):
        for page in [PAGE.replace('Teatro Alighieri','Sala Corelli'),PAGE.replace('Stagione d’Opera e Danza','A scuola in teatro'),PAGE.replace('Opera in due atti','riduzione per le scuole'),PAGE.replace('Google Calendar','evento annullato Google Calendar')]:
            with self.assertRaises(r.NotOpera):r.parse_detail(page,URL)
        with self.assertRaises(ValueError):r.extract_index('<h1>Access denied</h1>',r.INDEX)
    def test_reviewed_circuit_date_corrected_preserving_ids(self):
        facts=json.loads(MANIFEST.read_text());ids=json.loads(REGISTRY.read_text());recite=assemble(facts,ids)['performances']
        selected={x['id']:x for x in recite if x['staging_id']=='oa-s-000039'}
        self.assertEqual(set(selected),{'oa-r-000189','oa-r-000190'})
        self.assertEqual(selected['oa-r-000189']['original_date'],'2027-02-12')
        self.assertEqual(selected['oa-r-000189']['starts_at'],'2027-02-13T20:00:00+01:00')
        self.assertEqual(selected['oa-r-000190']['starts_at'],'2027-02-14T15:30:00+01:00')
        self.assertIn('https://www.teatroalighieri.org/events/death-in-venice/',selected['oa-r-000189']['sources'])
    def test_exact_orchestra_alias_not_missing_recital(self):
        rows=parse_known_opera_detail(r.KEY,URL,PAGE,{"works":{}})
        observation={'source_key':r.KEY,'source_url':URL,'status':'needs_editorial_review','event_facts':rows}
        production={'municipality':'Ravenna','venue':r.VENUE,'title':'La città di vetro','composer':'Maria Rossi','dates':[['2028-02-13','20:00'],['2028-02-14','15:30']]}
        self.assertTrue(r.matches_published_slots(observation,{'productions':[production]}))
        production['dates'].pop();self.assertFalse(r.matches_published_slots(observation,{'productions':[production]}))
