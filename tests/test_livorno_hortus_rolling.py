import unittest
from opera_atlas import livorno_hortus_rolling as h
from scripts.discover_season_indexes import extract, eligible
from scripts.collect_candidate_details import parse_known_opera_detail
URL=h.INDEX+'portfolio/la-citta-di-vetro/'
PAGE='''<h4>Maria Rossi</h4><h1>La città di vetro</h1><h3>sabato 5 dicembre, ore 20:00, Livorno Teatro Goldoni</h3><p>Opera in due atti, libretto di Ada Neri, regia di Mario Verdi</p><li id="all-items"><a href="https://www.hortusharmonicus.it/festival-2028/">Festival</a></li>'''
class HortusTests(unittest.TestCase):
    def test_future_title_and_public_slots(self):
        listing=f'<div data-project-cat="festival-2028 "><a href="{URL}">La città di vetro</a><p>Teatro Goldoni · Livorno</p></div><!--/work-item-->'
        self.assertTrue(eligible(h.KEY,URL))
        self.assertEqual(extract(h.KEY,h.INDEX,listing,1),[URL])
        self.assertEqual(parse_known_opera_detail(h.KEY,URL,PAGE,{"works":{}}),[{"event_title":"La città di vetro","composer":"Maria Rossi","venue":"Teatro Goldoni","date":"2028-12-05","starts_at":"2028-12-05T20:00:00+01:00"}])
    def test_nonopera_and_cancellation(self):
        for page in [PAGE.replace('libretto','programma'),PAGE+'<p>Evento annullato</p>',PAGE+'<p>riservato alle scuole</p>']:
            with self.assertRaises(h.NotOpera):
                h.parse_detail(page,URL)
        with self.assertRaises(ValueError):
            h.extract_index('<h1>Access denied</h1>',h.INDEX)
