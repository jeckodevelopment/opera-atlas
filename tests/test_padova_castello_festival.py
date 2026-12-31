import json
import unittest
from opera_atlas import padova_castello_festival as f
from scripts.collect_candidate_details import parse_known_opera_detail
from scripts.discover_season_indexes import extract, eligible

URL="https://www.castellofestival.it/eventi/2028-07-12-la-citta-di-vetro/"
HTML='''<title>La città di vetro - Castello Festival</title>
<div data-elementor-type="single-post"><section>
<div>La città di vetro</div><div>musica di Maria Rossi (esecuzione in forma di concerto)</div>
<div>Mercoledì 12 luglio 2028 ore 21:15</div><div>PIAZZA EREMITANI | Padova</div>
<div>in caso di maltempo, lo spettacolo si terrà al Teatro Verdi</div></section>
<p>Stagione lirica. Opera in due atti.</p><p>BIGLIETTI</p></div>'''
class CastelloTest(unittest.TestCase):
    def test_future_title_and_physical_venue(self):
        index=f'<div data-elementor-type="loop-item"><div>PIAZZA EREMITANI | Padova</div><a href="{URL}">La città di vetro</a></div>'
        self.assertTrue(eligible(f.KEY,URL))
        self.assertEqual(extract(f.KEY,f.INDEX,index,1),[URL])
        self.assertEqual(parse_known_opera_detail(f.KEY,URL,HTML,{"works":{}}),[
            {"event_title":"La città di vetro","composer":"Maria Rossi","venue":"Piazza Eremitani","date":"2028-07-12","starts_at":"2028-07-12T21:15:00+02:00"}])
    def test_no_nonopera_no_fallback_venue(self):
        for changed in (HTML.replace("Stagione lirica. Opera in due atti.","Concerto jazz"),
                        HTML.replace("PIAZZA EREMITANI | Padova","TEATRO VERDI | Padova"),
                        HTML.replace("Opera in due atti.","riduzione per le scuole.")):
            with self.assertRaises(f.NotOpera):f.parse_detail(changed,URL)
        self.assertFalse(f.eligible(URL.replace("castellofestival.it","example.org")))
        with self.assertRaises(ValueError):f.extract_index("<h1>Access denied</h1>",f.INDEX)
