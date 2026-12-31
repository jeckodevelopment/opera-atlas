import unittest
from pathlib import Path
from datetime import date
import json
from opera_atlas.rimini_galli_rolling import *
from scripts.discover_season_indexes import scan, CONFIG
from scripts.collect_candidate_details import collect
from opera_atlas.controlled_fetch import FetchResult

CITY_DETAIL=CITY+'novita/notizie/la-citta-di-vetro-al-teatro-galli'

def calendar(title='La città di vetro',author='Maria Rossi',year=2028):
 return f'''<h1>TEATRO AMINTORE GALLI</h1><div id="collapseEventi">
 <div class="media indice-item elemento-indice-events "><h3 class="indice-item-titolo">{title}</h3>
 <div class="indice-item-descrizione">Dramma lirico in due atti - Musica di {author} - Regia Vito Bianchi</div>
 <strong>07 Gennaio {year} - 10 Gennaio {year}</strong>
 <a href="{REGIONAL_INDEX}">TEATRO AMINTORE GALLI</a></div>
 <div class="media indice-item elemento-indice-events "><h3 class="indice-item-titolo">Ballo</h3>
 <div class="indice-item-descrizione">Balletto - Musica di Maria Rossi</div>
 <strong>08 Gennaio {year}</strong><a href="{REGIONAL_INDEX}">TEATRO AMINTORE GALLI</a></div></div>'''

def press(title='La città di vetro',author='Maria Rossi',year=2028):
 return f'''<div class="field--name-field-descrizione-completa"><article><p>Al <strong>Teatro Amintore Galli di Rimini</strong> nel {year} sarà <strong>{title} di {author}</strong>, dramma lirico in due atti, in scena <strong>7 gennaio alle ore 20.30</strong> e <strong>10 gennaio alle ore 16.00</strong>.</p><p>Biglietti dal 1 gennaio ore 10.00</p></article></div>'''

class RiminiRolling(unittest.TestCase):
 def test_future_unknown_work_and_exact_clocks(self):
  pages={INDEX:"<h1>Teatro Amintore Galli</h1>",REGIONAL_INDEX:calendar(),city_search_url('La città di vetro'):f'<h3 class="card-title h4"><a href="{CITY_DETAIL}">La città di vetro al Teatro Galli</a></h3>',CITY_DETAIL:press()}
  def fake(db,*,source_id,url,network_enabled):
   return FetchResult(url,pages[url],'a'*64,len(pages[url]))
  found,health=scan(json.loads(CONFIG.read_text()),{'schema_version':1,'candidates':[]},source_keys={KEY},fetcher=fake,network_enabled=True,now='2028-01-01T10:00:00+00:00')
  self.assertEqual(health[0]['status'],'success',health)
  self.assertEqual([x['official_url'] for x in found['candidates']],[CITY_DETAIL])
  evidence,health=collect(found,{'schema_version':1,'evidence':[]},fetcher=fake,network_enabled=True,today=date(2028,1,1))
  rows=evidence['evidence'][0]['event_facts']
  self.assertEqual([(x['event_title'],x['composer'],x['date'],x['starts_at']) for x in rows],[('La città di vetro','Maria Rossi','2028-01-07','2028-01-07T20:30:00+01:00'),('La città di vetro','Maria Rossi','2028-01-10','2028-01-10T16:00:00+01:00')])
 def test_missing_clocks_are_not_inferred_from_date_range(self):
  links,health=scan_calendar(calendar(),lambda url:'<h3 class="card-title h4"><a href="'+CITY_DETAIL+'">La città di vetro</a></h3>' if url!=CITY_DETAIL else press().replace('ore 20.30','').replace('ore 16.00',''))
  self.assertEqual(links,[]);self.assertEqual(health['unresolved_regional_operas'][0]['title'],'La città di vetro');self.assertFalse(health['pagination_complete'])
 def test_no_ballet_or_wrong_venue(self):
  self.assertEqual(len(regional_cards(calendar())),1)
  with self.assertRaises(ValueError):parse_detail(press().replace('Teatro Amintore Galli','Teatro Verdi'),CITY_DETAIL)
  with self.assertRaises(ValueError):parse_detail(press().replace('dramma lirico','opera pocket'),CITY_DETAIL)
 def test_recognized_empty_calendar_is_not_error(self):
  links,health=scan_calendar('<h1>TEATRO AMINTORE GALLI</h1><div id="collapseEventi"></div>',lambda _:self.fail('No fetch expected'))
  self.assertEqual(links,[]);self.assertTrue(health['pagination_complete'])
 def test_frozen_actual_official_reconciliation_is_repeat_safe(self):
  from scripts.auto_catalogue import promote
  from scripts.publish_catalog_v2 import REGISTRY
  from scripts.build_verified_catalog import MANIFEST, validate_auto_sources
  evidence=json.loads((Path(__file__).parent/'fixtures/rimini-galli-official-2026-12-31.json').read_text())
  ev=evidence['evidence'][0]
  candidate={'schema_version':1,'candidates':[{'id':ev['candidate_id'],'source_key':KEY,'official_url':ev['source_url'],'status':'needs_review'}]}
  facts=json.loads(MANIFEST.read_text());registry=json.loads(REGISTRY.read_text());auth=json.loads(Path('data/auto-source-urls.json').read_text())['urls']
  self.assertIn(ev['source_url'],validate_auto_sources(auth))
  shows={tuple(x) for p in facts['productions'] if p['municipality']=='Rimini' and p['title']=='Nabucco' and p['venue']==VENUE for x in p['dates']}
  self.assertTrue({('2027-01-01','17:30'),('2027-01-03','17:30'),('2027-01-05','20:30')}<=shows)
  result,ids,_,stats=promote(facts,registry,evidence,candidate,auth,today=date(2026,12,31))
  self.assertEqual(stats['new_recite'],0,stats);self.assertEqual(result,facts);self.assertEqual(ids,registry)

class RiminiPublicStatement(unittest.TestCase):
 def test_public_paragraph_after_abstract_with_separate_credits(self):
    body='<div class="field--name-field-descrizione-completa"><article><p>Un approfondimento sulla stagione.</p><p>In <em><strong>La città di vetro</strong></em>, brillante opera comica di <strong>Maria Rossi</strong> in programma <strong>7 gennaio</strong> (ore 20) al <strong>Teatro Galli</strong> di Rimini. Stagione Lirica 2028.</p><p>Il 6 gennaio (ore 9) matinée dedicata alle scuole.</p></article></div>'
    self.assertEqual(parse_detail(body,CITY_DETAIL),('La città di vetro','Maria Rossi',VENUE,[('2028-01-07','20:00')]))
