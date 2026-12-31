import unittest
from opera_atlas import livorno_goldonetta_rolling as g
from scripts.discover_season_indexes import extract, eligible
from scripts.collect_candidate_details import parse_known_opera_detail
URL='https://eventi.visit-livorno.it/evento/la-citta-di-vetro/'
PAGE='''<div><strong>Dom 13 dicembre 2028</strong> Goldonetta</div><h1 class="c-contentblock__title">La città di vetro</h1><div class="main-info-box">OPERA OGGI Sabato 12 dicembre, ore 18 – Goldonetta Domenica 13 dicembre, ore 18 – Goldonetta Musica Maria Rossi libretto Ada Neri regia Mario Verdi</div>'''
class GoldonettaTests(unittest.TestCase):
    def test_future_title_and_public_slots(self):
        listing=f'<h2>Teatro Goldoni</h2><h3>Eventi del teatro</h3><div class="c-card1 "><a title="Scheda di dettaglio" href="{URL}">Scheda</a><a title="Sito web" href="https://www.goldoniteatro.it/spettacoli/la-citta-di-vetro/">Sito</a></div><h3>Le ultime news</h3>'
        self.assertTrue(eligible(g.KEY,URL))
        self.assertEqual(extract(g.KEY,g.INDEX,listing,1),[URL])
        self.assertEqual(parse_known_opera_detail(g.KEY,URL,PAGE,{"works":{}}),[
            {"event_title":"La città di vetro","composer":"Maria Rossi","venue":"La Goldonetta","date":"2028-12-12","starts_at":"2028-12-12T18:00:00+01:00"},
            {"event_title":"La città di vetro","composer":"Maria Rossi","venue":"La Goldonetta","date":"2028-12-13","starts_at":"2028-12-13T18:00:00+01:00"}])
    def test_no_nonopera_cancelled_or_unrelated_calendar(self):
        for page in [PAGE.replace('OPERA OGGI','Spettacoli'),PAGE.replace('OPERA OGGI','OPERA OGGI evento annullato'),PAGE.replace('Goldonetta Musica','Altro Teatro Musica').replace('Goldonetta Domenica','Altro Teatro Domenica'),PAGE.replace('libretto','programma')]:
            with self.assertRaises(g.NotOpera):g.parse_detail(page,URL)
