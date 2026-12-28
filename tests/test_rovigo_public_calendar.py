"""Public municipal calendar, transport, discovery and intake integration."""
import json
import unittest
from datetime import date
from urllib.parse import parse_qs,urlsplit

from opera_atlas.controlled_fetch import AccessDenied, FetchResult, fetch_official_html
from opera_atlas.rovigo_public_calendar import (BASE,ORIGIN,KEYS,event_slug,index_links,
    parse_event,transport_url)
from opera_atlas.db import connect,migrate
from scripts.discover_season_indexes import CONFIG,scan,eligible
from scripts.collect_candidate_details import collect,REGISTRY
from scripts.rollover_season_indexes import next_index,roll
from tests.test_controlled_fetch import Response

CURRENT='rovigo-sociale-opera-2026-27'
FUTURE='rovigo-sociale-season-2027-28'
PREFIX=ORIGIN+BASE+'eventi/'

def season(y):return ORIGIN+BASE+f'teatrosociale-info/stagione-slider-{y}-{y+1}'

def entity(slug,title,body,y=2026):
    return {'parent':f'/Eventi/TeatroSociale/{y}-{y+1}/Lirica','slug':slug,'type':'CONTENT_BASE',
        'attributes':{'sys_ipa':'C_H620','sys_slug':slug,'sys_canonical_url':'/eventi/'+slug,
                      'sys_title':title,'sys_description':body,'sys_hidden':None}}

def listing(*rows):
    return json.dumps({'status':'ok','page':{'index':1,'entitiesCount':len(rows),'entities':rows}})

def details(row):return json.dumps({'status':'ok','entity':row})

TRAVIATA=entity('la-traviata-2027','LA TRAVIATA','<p>giovedì 21.1.27 ore 16.00 TeatroRagazzi<br>venerdì 22.1.27 ore 20.30 turno A<br>domenica 24.1.27 ore 16.00 turno B</p><p>LA TRAVIATA<br>melodramma in tre atti<br>musiche di Giuseppe Verdi</p>')
COMPOSITE=entity('the-telephone','THE TELEPHONE - TROUBLE IN TAHITI','<p>venerdì 11.12.26 ore 11.00 TeatroRagazzi<br>domenica 13.12.26 ore 16.00</p><p>THE TELEPHONE<br>musiche e libretto<br>di Gian Carlo Menotti</p><p>TROUBLE IN TAHITI<br>musiche e libretto di Leonard Bernstein</p>')
NEW=entity('macbeth-nuova-edizione','MACBETH','<p>lunedì 20.11.28 ore 20.30</p><p>MACBETH<br>opera in quattro atti<br>musiche di Giuseppe Verdi</p>',2028)
ANCILLARY=entity('presentazione-opera','Presentazione opera','<p>Presentazione</p>')
OPERETTA=entity('il-pipistrello','IL PIPISTRELLO','<p>IL PIPISTRELLO<br>operetta di Johann Strauss</p>')

class RovigoCalendarTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config=json.loads(CONFIG.read_text()); cls.registry=json.loads(REGISTRY.read_text())
    def test_scoped_transport_and_robots(self):
        db=connect();migrate(db)
        db.execute("INSERT INTO sources(official_url,access_status) VALUES (?, 'approved')",(ORIGIN+'/',))
        sid=db.execute('SELECT id FROM sources WHERE official_url=?',(ORIGIN+'/',)).fetchone()['id']
        class Opener:
            def __init__(self,robots=b'User-agent: *\nAllow: /'): self.robots=robots;self.calls=[]
            def open(self,request,timeout=None):
                self.calls.append(request.full_url)
                if request.full_url.endswith('robots.txt'):return Response(self.robots)
                return Response(listing(TRAVIATA).encode(),'application/json')
        try:
            op=Opener(); p=fetch_official_html(db,source_id=sid,url=season(2026),network_enabled=True,opener=op)
            self.assertEqual(p.url,season(2026)); self.assertEqual(index_links(p.html,p.url),[PREFIX+'la-traviata-2027'])
            q=parse_qs(urlsplit(op.calls[1]).query)
            self.assertEqual(q['parent'],['/Eventi/TeatroSociale/2026-2027/Lirica']); self.assertEqual(q['onlyNotHidden'],['true'])
            for path in ('/myportal/','/teatrosociale/'):
                blocked=Opener(('User-agent: *\nDisallow: '+path).encode())
                with self.assertRaises(AccessDenied):fetch_official_html(db,source_id=sid,url=season(2026),network_enabled=True,opener=blocked)
                self.assertEqual(len(blocked.calls),1)
            self.assertIsNone(transport_url('https://example.com'+BASE+'eventi/aida'))
            self.assertIsNone(transport_url(PREFIX+'aida?extra=1'))
        finally:db.close()
    def test_current_calendar_excludes_nonopera_and_school(self):
        raw=listing(TRAVIATA,COMPOSITE,ANCILLARY,OPERETTA)
        self.assertEqual(index_links(raw,season(2026)),[PREFIX+'la-traviata-2027',PREFIX+'the-telephone'])
        parts,venue,dates=parse_event(details(TRAVIATA),PREFIX+'la-traviata-2027',self.registry,source_key=CURRENT)
        self.assertEqual(parts,[('La traviata','Giuseppe Verdi')]);self.assertEqual(venue,'Teatro Sociale')
        self.assertEqual(dates,[('2027-01-22','20:30'),('2027-01-24','16:00')])
        parts,venue,dates=parse_event(details(COMPOSITE),PREFIX+'the-telephone',self.registry,source_key=CURRENT)
        self.assertEqual(parts,[('The Telephone','Gian Carlo Menotti'),('Trouble in Tahiti','Leonard Bernstein')])
        self.assertEqual(dates,[('2026-12-13','16:00')])
    def test_fail_closed_and_edition_rollover(self):
        self.assertTrue(eligible(FUTURE,PREFIX+'macbeth-nuova-edizione'))
        with self.assertRaises(ValueError):index_links(listing(),season(2027))
        with self.assertRaises(ValueError):index_links(listing(NEW),season(2027))
        for raw in (listing(TRAVIATA,TRAVIATA),listing(TRAVIATA).replace('"entitiesCount": 1','"entitiesCount": 2')):
            with self.assertRaises(ValueError):index_links(raw,season(2026))
        for raw in (details(NEW).replace('20.11.28','21.11.28'), details(NEW).replace('20.11.28','20.11.27'),details(NEW).replace('musiche di','regia di')):
            with self.assertRaises(ValueError):parse_event(raw,PREFIX+'macbeth-nuova-edizione',self.registry,source_key=FUTURE)
        target=next_index(next(x for x in self.config['sources'] if x['key']==FUTURE),today=date(2028,6,2));self.assertEqual(target,season(2028))
    def test_discovery_collection_for_new_repertoire(self):
        cfg=json.loads(json.dumps(self.config)); next(x for x in cfg['sources'] if x['key']==FUTURE)['url']=season(2028)
        def fake(db,*,source_id,url,network_enabled):
            raw=listing(NEW) if url==season(2028) else details(NEW)
            return FetchResult(url,raw,'a'*64,len(raw))
        candidates,status=scan(cfg,{'schema_version':1,'candidates':[]},source_keys={FUTURE},network_enabled=True,fetcher=fake)
        self.assertEqual(status[0]['status'],'success');self.assertEqual(len(candidates['candidates']),1)
        evidence,health=collect(candidates,{'schema_version':1,'evidence':[]},network_enabled=True,fetcher=fake,today=date(2028,10,1))
        self.assertEqual(health[0]['outcome'],'facts_found')
        self.assertEqual(evidence['evidence'][0]['event_facts'],[{'event_title':'Macbeth','composer':'Giuseppe Verdi','venue':'Teatro Sociale','date':'2028-11-20','starts_at':'2028-11-20T20:30:00+01:00'}])
