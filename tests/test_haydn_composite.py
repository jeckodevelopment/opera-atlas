import json
import unittest
from pathlib import Path
from datetime import date
from opera_atlas.haydn_composite import parse
from opera_atlas.controlled_fetch import FetchResult
from scripts.reviewed_haydn_programmes import assemble,historical_rows
from scripts.publish_programs import OUTPUT,publish
from scripts.publish_catalog_v2 import REGISTRY
from scripts.build_verified_catalog import MANIFEST
from scripts.collect_candidate_details import collect
from scripts.discover_season_indexes import reviewed_source_urls,classify
from scripts.stage_site_work_artwork import acquire,approved_pins,exact,validate_webp
from scripts.publish_work_posters import OUTPUT as POSTERS,reviewed_document_thumbnail

KEY="haydn-rolling-opera"
ONE="https://www.haydn.it/eventi/unknown-ticket-one"
TWO="https://www.haydn.it/eventi/unknown-ticket-two"

def fixture(day,year=2028,second="La città di vetro",director="Anna Rossi"):
    titles=[("L’isola lontana","Giulio Bianchi"),(second,"Maria Verdi")]
    blocks=""
    for title,author in titles:
        pairs=[("Di",author),("Libretto","Gianni Sarto"),("Regia",director),("Direzione musicale","Silvia Bianchi")]
        blocks+=f'<li class="double-single-event-inner-program"><h3 class="title-45 opus-title">{title}</h3>'+''.join(f'<span class="program-label">{k}</span><span class="program-value">{v}</span>' for k,v in pairs)+'</li>'
    return f'''<h1 class="main-title">{titles[0][0]} – {titles[1][0]}</h1><a href="https://www.haydn.it/eventi/genere/opera">Opera</a><div class="date-address-container"><p class="date">{day}.11.{year} alle 20.00</p><p class="place">Teatro Comunale</p><p class="address">Piazza Verdi 40 - Bolzano</p></div><a href="https://www.haydn.it/programmi/stagione-dopera-{year}-{(year+1)%100:02d}">Stagione</a><ul class="double-event-inner-program-list">{blocks}</ul><h2>Descrizione</h2>'''

class HaydnComposite(unittest.TestCase):
 def test_unknown_future_compositions_and_shared_ticket(self):
    pages={ONE:fixture(10),TWO:fixture(11)}
    def fake(db,*,source_id,url,network_enabled):
        return FetchResult(url,pages[url],'a'*64,len(pages[url]))
    candidates={'schema_version':1,'candidates':[{'id':'one','source_key':KEY,'official_url':ONE,'status':'needs_review','first_seen':'2028-01-01T10:00:00+00:00','last_seen':'2028-01-01T10:00:00+00:00'},{'id':'two','source_key':KEY,'official_url':TWO,'status':'needs_review','first_seen':'2028-01-01T10:00:00+00:00','last_seen':'2028-01-01T10:00:00+00:00'}]}
    ev,h=collect(candidates,{'schema_version':1,'evidence':[]},fetcher=fake,network_enabled=True,today=date(2028,1,1))
    self.assertEqual(len(ev['evidence']),2,h)
    self.assertEqual({e['status'] for e in ev['evidence']},{'needs_program_review'})
    self.assertEqual(len({e['haydn_composite_signature'] for e in ev['evidence']}),1)
    reg=json.loads(REGISTRY.read_text());facts=json.loads(MANIFEST.read_text())
    programs,consumed=assemble(ev['evidence'],{x['id']:x for x in candidates['candidates']},reg,facts)
    next_prog=[p for p in programs if p['title']=="L’isola lontana / La città di vetro"]
    self.assertEqual(len(next_prog),1);self.assertEqual({r['local_date']:r['source_url'] for r in next_prog[0]['performances']},{'2028-11-10':ONE,'2028-11-11':TWO})
    self.assertEqual(consumed,{'one','two'})
    self.assertEqual(parse(fixture(10),ONE)['signature'],parse(fixture(11),TWO)['signature'])
    self.assertNotEqual(parse(fixture(10),ONE)['signature'],parse(fixture(10,director='Altra Regista'),TWO)['signature'])
 def test_exact_historical_composite_and_aliases(self):
    p=[p for p in publish(check=True)['programs'] if p.get('haydn_composite_signature')]
    self.assertEqual(len(p),1)
    program=p[0];self.assertEqual([x['work_id'] for x in program['components']],['oa-w-000183','oa-w-000184'])
    self.assertEqual([(r['local_date'],r['starts_at'][11:16]) for r in program['performances']],[('2026-02-07','20:00'),('2026-02-08','16:00')])
    self.assertEqual(set(program['ticket_source_urls'].values()),{x['source_url'] for x in historical_rows()})
    for url in program['source_urls']:self.assertEqual(classify(KEY,url,reviewed_source_urls()),'already_catalogued')
 def test_archival_frontispiece_is_local_and_no_fake_rota(self):
    pins=approved_pins();p=json.loads(POSTERS.read_text())['works']['oa-w-000183'];pin=pins['oa-w-000183']
    self.assertTrue(exact(p,pin,'oa-w-000183'))
    validate_webp(acquire(pin,lambda *_:self.fail("network not needed for reviewed cover")))
    self.assertIn('page11-',p['image_url'])
    self.assertIn('oa-w-000184',json.loads(POSTERS.read_text())['missing_work_ids'])
 def test_historical_replay_keeps_one_ticket_per_date(self):
    hist=historical_rows();candidates={};observations=[]
    for i,r in enumerate(hist):
      cid=f"observed-{i}";candidates[cid]={"id":cid,"source_key":KEY,"official_url":r["source_url"],"status":"already_catalogued"}
      observations.append({**r,"candidate_id":cid})
    programs,consumed=assemble(observations,candidates,json.loads(REGISTRY.read_text()),json.loads(MANIFEST.read_text()))
    self.assertEqual(len(programs),1);self.assertEqual(len(programs[0]['performances']),2)
    self.assertEqual(consumed,set(candidates))
