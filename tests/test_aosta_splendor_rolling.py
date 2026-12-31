import json
import unittest
from datetime import date
from pathlib import Path
from opera_atlas.aosta_splendor_rolling import *
from scripts.discover_season_indexes import scan, CONFIG
from scripts.collect_candidate_details import collect
from opera_atlas.controlled_fetch import FetchResult, FetchUnavailable

P2=INDEX+"page2"
ONE=INDEX+"old-slug/"
TWO=INDEX+"another-old-slug/"
def calendar(links=(),pages=()):
    return '<ul class="uk-breadcrumb"><li><span>MUSICA</span></li></ul>'+''.join(f'<a href="{u}"><p>OPERA</p></a>' for u in links)+''.join(f'<a href="{urlsplit(u).path}">Page</a>' for u in pages)
def detail(day,year=2028,crew='Maria Rossi'):
    return f'''<title>Saison Culturelle {year}/29 | La città di vetro</title><p>OPERA</p><h5>La città di vetro</h5><p>OPERA IN TRE ATTI<br>MUSICA DI Giulio Rossi</p><p>{day}</p><p>NOVEMBRE {year}</p><p>AOSTA - TEATRO SPLENDOR</p><p>ORE 20:30</p><div id="dettagli_spettacolo"><p>regia {crew}</p><p>Personaggi e interpreti Anna Bianchi</p><p>produzione Teatro Nuovo</p></div>'''

class AostaRolling(unittest.TestCase):
 def test_future_title_and_pagination(self):
    pages={INDEX:calendar([ONE],[P2]),P2:calendar([TWO],[INDEX]),ONE:detail(28),TWO:detail(29)}
    def fake(db,*,source_id,url,network_enabled):
        return FetchResult(url,pages[url],'a'*64,len(pages[url]))
    found,health=scan(json.loads(CONFIG.read_text()),{'schema_version':1,'candidates':[]},source_keys={KEY},fetcher=fake,network_enabled=True,now='2028-01-01T10:00:00+00:00')
    self.assertEqual(health[0]['status'],'success',health)
    self.assertEqual({x['official_url'] for x in found['candidates']},{ONE,TWO})
    evidence,_=collect(found,{'schema_version':1,'evidence':[]},fetcher=fake,network_enabled=True,today=date(2028,1,1))
    self.assertEqual(len(evidence['evidence']),2)
    self.assertEqual({x['aosta_production_signature'] for x in evidence['evidence']},{production_signature(detail(28),ONE)})
    self.assertEqual({(r['event_title'],r['composer'],r['date']) for x in evidence['evidence'] for r in x['event_facts']},{('La città di vetro','Giulio Rossi','2028-11-28'),('La città di vetro','Giulio Rossi','2028-11-29')})
 def test_group_only_matching_explicit_credits(self):
    sig=production_signature(detail(28),ONE)
    self.assertNotEqual(sig,production_signature(detail(29,crew='Anna Verdi'),TWO))
    self.assertTrue(same_production(sig,{'aosta_production_signature':sig},{'2028-11-29':'20:30'},{'dates':[['2028-11-28','20:30']]}))
    self.assertFalse(same_production(sig,{'aosta_production_signature':sig},{'2029-03-29':'20:30'},{'dates':[['2028-11-28','20:30']]}))
 def test_partial_pagination_preserves_results(self):
    def failed(url):raise ValueError("unrecognized secondary page")
    links,health=scan_calendar(calendar([ONE],[P2]),failed)
    self.assertEqual(links,[ONE]);self.assertFalse(health['pagination_complete'])
 def test_exclude_nonopera_and_wrong_venue(self):
    with self.assertRaises(ValueError):parse_detail(detail(28).replace('OPERA IN TRE ATTI','OPERA POCKET'),ONE)
    with self.assertRaises(ValueError):parse_detail(detail(28).replace('TEATRO SPLENDOR','TEATRO NUOVO'),ONE)
 def test_approved_historical_two_exact_ticket_urls(self):
    d=json.loads(Path('data/verified-launch-catalog.json').read_text())
    rows=[p for p in d['productions'] if p['municipality']=='Aosta']
    self.assertEqual(len(rows),1)
    self.assertEqual(rows[0]['dates'],[['2026-11-28','20:30'],['2026-11-29','15:00']])
    self.assertEqual(len(set(rows[0]['ticket_source_urls'].values())),2)
 def test_future_ticket_pages_publish_one_staging_and_replay(self):
    from scripts.auto_catalogue import promote
    from scripts.build_verified_catalog import MANIFEST
    from scripts.publish_catalog_v2 import REGISTRY
    config=json.loads(CONFIG.read_text())
    pages={INDEX:calendar([ONE],[P2]),P2:calendar([TWO]),ONE:detail(28).replace('La città di vetro','La traviata').replace('Giulio Rossi','Giuseppe Verdi'),TWO:detail(29).replace('La città di vetro','La traviata').replace('Giulio Rossi','Giuseppe Verdi')}
    def fake(db,*,source_id,url,network_enabled):
        return FetchResult(url,pages[url],'a'*64,len(pages[url]))
    found,_=scan(config,{'schema_version':1,'candidates':[]},source_keys={KEY},fetcher=fake,network_enabled=True,now='2028-01-01T10:00:00+00:00')
    evidence,_=collect(found,{'schema_version':1,'evidence':[]},fetcher=fake,network_enabled=True,today=date(2028,1,1))
    facts=json.loads(MANIFEST.read_text());registry=json.loads(REGISTRY.read_text())
    auth=json.loads(Path('data/auto-source-urls.json').read_text())['urls']
    new,ids,allowed,stats=promote(facts,registry,evidence,found,auth,today=date(2028,1,1))
    self.assertEqual(stats['new_recite'],2,stats)
    self.assertEqual(stats['new_stagings'],1,stats)
    rows=[p for p in new['productions'] if p['municipality']=='Aosta' and any(d.startswith('2028') for d,_ in p['dates'])]
    self.assertEqual(len(rows),1)
    self.assertEqual(rows[0]['dates'],[['2028-11-28','20:30'],['2028-11-29','20:30']])
    self.assertEqual(set(rows[0]['ticket_source_urls'].values()),{ONE,TWO})
    again,rids,_,stats=promote(new,ids,evidence,found,allowed,today=date(2028,1,1))
    self.assertEqual(stats['new_recite'],0,stats);self.assertEqual(new,again);self.assertEqual(ids,rids)
 def test_reviewed_municipal_photo_staged_and_not_commons(self):
    from tempfile import TemporaryDirectory
    from scripts.reviewed_venue_media import stage,manifest
    from scripts.stage_atlas_media import inventory
    from scripts.local_joomla_index import venue_image
    from scripts.publish_venue_directory import SOURCE,build,CANONICAL
    pin=manifest()['oa-vd-000113']
    with TemporaryDirectory() as tmp:
        folder=Path(tmp);stage(folder)
        self.assertTrue((folder/pin['public_alias']).is_file())
        directory=build(json.loads(SOURCE.read_text()),json.loads(CANONICAL.read_text()))
        venue=next(v for v in directory['venues'] if v['id']=='oa-vd-000113')
        self.assertIsNotNone(venue_image(venue,manifest(),{'commons':{},'external':{}},folder))
    files,_,_=inventory(Path.cwd())
    self.assertNotIn('splendor.jpg',files)
 def test_canonical_ticket_pages_are_already_catalogued(self):
    from scripts.discover_season_indexes import reviewed_source_urls,classify
    reviewed=reviewed_source_urls()
    for url in (INDEX+'la-traviata/',INDEX+'il-barbiere-di-siviglia-copia/'):
        self.assertEqual(classify(KEY,url,reviewed),'already_catalogued')
