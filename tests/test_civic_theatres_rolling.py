import json
import unittest
from datetime import date
from pathlib import Path
from opera_atlas.civic_theatres_rolling import *
from scripts.discover_season_indexes import CONFIG,scan
from scripts.collect_candidate_details import collect
from opera_atlas.controlled_fetch import FetchResult

TITLE="La città di vetro"
AUTHOR="Maria Rossi"
CEURL="https://cesena.emiliaromagnateatro.com/spettacolo/unknown-title/"
MAURL="https://www.teatroguglielmi.it/node/987"
CAURL="https://teatrocarpi.it/spettacoli/reused-page/"
def cesena_home(year=2028):return f'<a href="/la-stagione-{year}-{year+1}/">Stagione</a>'
def cesena_season(url=CEURL,year=2028):
 return f'<div id="season" data-value="{year}/{year+1}"></div><div id="replaceWrapper"><div class="showLoop" id="1"><a class="imageWrap" href="{url}">Opera</a><div class="place">Teatro Bonci</div></div></div>'
def cesena_detail_fixture(year=2028,title=TITLE,author=AUTHOR):
 return f'''<h1 class="pageTitle showTitle">{title}</h1><div class="subTitle"><p>Teatro Bonci</p></div><div class="showDescription"><div class="showContentItem showDescription"><h3>A proposito di questo concerto</h3><div class="content entryContent"><p>Opera lirica in due atti.</p></div></div></div><span class="label">di </span><span class="value">{author}</span><span class="label">su libretto di</span><span class="value">Giulio Bianchi</span><div class="replicheWrap"><div class="replica "><div class="date">10/10/{year}</div><div class="hour">h20:30</div></div></div>'''
def massa_index(url=MAURL,pages=()):
 return '<div class="view-content"><div id="views-bootstrap-grid-1">'+(f'<div class="views-field views-field-title"><h3 class="field-content"><a href="{urlsplit(url).path}">{TITLE}</a></h3></div>' if url else '')+''.join(f'<a href="{urlsplit(p).path}?{urlsplit(p).query}">Pagina</a>' for p in pages)+'</div></div>'
def massa_detail_fixture(year=2028):
 return f'''<h1 class="page-title">{TITLE}</h1><div class="field field-name-body field-type-text-with-summary"><div class="field-items"><div class="field-item even" property="content:encoded"><p>Opera lirica in due atti<br />Musica di {AUTHOR}<br />Libretto di Giulio Bianchi</p></div></div></div><div class="field field-name-field-data field-type-datestamp"><span class="date-display-single" property="dc:date" content="{year}-10-10T20:30:00+02:00">10 ottobre</span></div></article>'''
def carpi_index(year=2028,url=CAURL):
 return f'<div class="mkdf-show mkdf-item-space post-1"><h3 class="mkdf-show-name entry-title"><a href="{url}">{TITLE}</a></h3><a href="https://teatrocarpi.it/shows-category/stagione-{year}-{(year+1)%100:02d}-2/">stagione {year}-{(year+1)%100:02d}</a></div>'
def carpi_detail_fixture(month="Novembre",title=TITLE):
 return f'''<meta property="og:title" content="{title}"/><h6 class="mkdf-show-role-title">Musica</h6><ul><li><h5><a href="/role-member/rossi/">{AUTHOR}</a></h5></li></ul><div class="mkdf-single-show-description"><strong>Opera in tre atti su libretto di Giulio Bianchi</strong><em>Musica di {AUTHOR}</em><div class="mkdf-single-show-social-share"></div><div class="mkdf-events-list"><div class="mkdf-event-date"><h1>10</h1><h6>{month}</h6><h6 class="mkdf-event-time">20:30</h6></div></div>'''
class CivicRolling(unittest.TestCase):
 def check(self,key,urls,expected):
    def fake(db,*,source_id,url,network_enabled):
        return FetchResult(url,urls[url],'a'*64,len(urls[url]))
    found,health=scan(json.loads(CONFIG.read_text()),{'schema_version':1,'candidates':[]},source_keys={key},fetcher=fake,network_enabled=True,now='2028-01-01T10:00:00+00:00')
    self.assertEqual(health[0]['status'],'success',health)
    self.assertEqual(len(found['candidates']),1)
    evidence,outcomes=collect(found,{'schema_version':1,'evidence':[]},fetcher=fake,network_enabled=True,today=date(2028,1,1))
    self.assertEqual(len(evidence['evidence']),1,outcomes)
    self.assertEqual([(x['event_title'],x['composer'],x['date'],x['venue']) for x in evidence['evidence'][0]['event_facts']],[(TITLE,AUTHOR,expected,SOURCES[key][1])])
 def test_cesena_future_season(self):
    home=cesena_home();self.check(CESENA,{SOURCES[CESENA][0]:home,cesena_season_url(home):cesena_season(),CEURL:cesena_detail_fixture()},'2028-10-10')
 def test_massa_future_pagination(self):
    page=SOURCES[MASSA][0]+'?page=1'
    self.check(MASSA,{SOURCES[MASSA][0]:massa_index(None,[page]),page:massa_index(),MAURL:massa_detail_fixture()},'2028-10-10')
 def test_carpi_future_season(self):
    self.check(CARPI,{SOURCES[CARPI][0]:carpi_index(),CAURL:carpi_detail_fixture("Febbraio")},'2029-02-10')
    self.assertEqual(parse_detail(CARPI,carpi_detail_fixture(),CAURL,season=2030)[3],[('2030-11-10','20:30')])
 def test_reject_concert_and_talk(self):
    with self.assertRaises(NotOpera):parse_detail(CESENA,cesena_detail_fixture().replace("Opera lirica","Concerto sinfonico"),CEURL)
    with self.assertRaises(NotOpera):parse_detail(MASSA,massa_detail_fixture().replace("Opera lirica","Prosa"),MAURL)
    with self.assertRaises(NotOpera):parse_detail(CARPI,'<meta property="og:title" content="Conversazione"/><div class="mkdf-single-show-description"><div class="mkdf-single-show-social-share"></div>',CAURL,season=2028)
    with self.assertRaises(ValueError):parse_detail(CARPI,carpi_detail_fixture(),CAURL)
 def test_venue_photos(self):
    from tempfile import TemporaryDirectory
    from scripts.reviewed_venue_media import stage,manifest
    from scripts.local_joomla_index import venue_image
    from scripts.publish_venue_directory import SOURCE,build,CANONICAL
    with TemporaryDirectory() as tmp:
      folder=Path(tmp);stage(folder)
      for v in build(json.loads(SOURCE.read_text()),json.loads(CANONICAL.read_text()))['venues']:
        if v['city'] not in ('Cesena','Carpi','Massa'):continue
        pin=manifest()[v['id']]
        self.assertTrue((folder/pin['public_alias']).is_file())
        self.assertIsNotNone(venue_image(v,manifest(),{'commons':{},'external':{}},folder))
