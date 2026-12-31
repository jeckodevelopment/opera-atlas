import unittest
from opera_atlas import monteverdi_festival_rolling as m,monteverdi_festival_home as h
from scripts.collect_candidate_details import parse_known_opera_detail
from scripts.discover_season_indexes import eligible, extract
URL="https://www.teatroponchielli.it/spettacolo/la-citta-di-vetro/"
NAV='<a href="/?stagione=monteverdi-festival-2026">old</a><a href="/?stagione=monteverdi-festival-2028">current</a>'
INDEX=f'<article class="bs-show-item stagione-monteverdi-festival-2028"><a href="{URL}">Opera</a></article>'
DETAIL='''<h1 class="entry-title">La città di vetro</h1><div class="event-secondary-info"><p>Opera in due atti<br>Musica di <b>Maria Rossi</b><br>Libretto di <b>Ada Neri</b></p></div><span class="stagione-monteverdi-festival-2028">Monteverdi Festival 2028</span><div class="event-replica"><p>13.06.2028 - h.20:30</p><p class="event-location">Teatro Scientifico del Bibiena, Mantova</p></div><div class="event-replica"><p>16.06.2028 - h.21:00</p><p class="event-location">Teatro Scientifico del Bibiena, Mantova</p></div>'''
HOME='''<h1>45ª edizione 6-20 GIUGNO 2028</h1>ARCHIVO PASSATE EDIZIONI<p class="gspb_heading">OPERA</p><p class="gspb_heading"><strong>La città di vetro</strong> di Maria Rossi</p><p class="gspb_heading">mar 13 giu ore 20:30, ven 16 giu ore 21:00 | Teatro Ponchielli, Cremona</p><p class="gspb_heading">CONCERTI</p><p class="gspb_heading"><strong>Un concerto</strong> di Paolo Verdi</p>'''
class MonteverdiFestivalTests(unittest.TestCase):
 def test_future_archive(self):
  target,y=m.edition_url(NAV)
  self.assertEqual(y,2028)
  self.assertEqual(m.scan_calendar(NAV,lambda url:INDEX)[0],[URL])
  self.assertTrue(eligible(m.KEY,URL))
  rows=parse_known_opera_detail(m.KEY,URL,DETAIL,{"works":{}})
  self.assertEqual([(r["date"],r["venue"],r["composer"]) for r in rows],[("2028-06-13","Teatro Bibiena","Maria Rossi"),("2028-06-16","Teatro Bibiena","Maria Rossi")])
  with self.assertRaises(m.NotOpera):m.parse_detail(DETAIL.replace("Opera in due atti","Concerto"),URL)
  with self.assertRaises(m.NotOpera):m.parse_detail(DETAIL.replace("Opera in due atti","Opera in due atti, riduzione"),URL)
  self.assertEqual(m.parse_detail(DETAIL.replace("Teatro Scientifico del Bibiena, Mantova","Nuova Sala"),URL)[2],"Nuova Sala")
 def test_future_home(self):
  self.assertTrue(eligible(h.KEY,h.INDEX))
  self.assertEqual(extract(h.KEY,h.INDEX,HOME,1),[h.INDEX])
  rows=parse_known_opera_detail(h.KEY,h.INDEX,HOME,{"works":{}})
  self.assertEqual([(r["date"],r["event_title"],r["composer"]) for r in rows],[("2028-06-13","La città di vetro","Maria Rossi"),("2028-06-16","La città di vetro","Maria Rossi")])
  with self.assertRaises(ValueError):h.parse(HOME.replace("ore 21:00","ore xx:00"))
 def test_verified_festival_editions_and_artwork(self):
  import json
  from pathlib import Path
  from scripts.stage_site_work_artwork import acquire, exact, validate_webp
  root=Path(__file__).resolve().parents[1]
  feed=json.loads((root/'public/catalog/work-posters.json').read_text())['works']
  pins=json.loads((root/'data/site-work-artwork.json').read_text())['works']
  for wid in ("oa-w-000173","oa-w-000174","oa-w-000175"):
   self.assertTrue(exact(feed[wid],pins[wid],wid))
   validate_webp(acquire(pins[wid],lambda *a,**kw:self.fail("pinned local original must not download")))
  editions={f['edition']:set(f['staging_ids']) for f in json.loads((root/'public/catalog/v2/festival-index.json').read_text())['festivals'] if f.get('festival_id')=='monteverdi-festival'}
  self.assertTrue({"oa-s-000472","oa-s-000473","oa-s-000474","oa-s-000475"} <= editions['2026'])
  self.assertTrue({"oa-s-000388","oa-s-000389","oa-s-000390"} <= editions['2027'])
