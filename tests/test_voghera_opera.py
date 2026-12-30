import json
import unittest
from opera_atlas.voghera_opera import INDEX,KEY,VENUE,scan_calendar,parse_detail
from scripts.discover_season_indexes import CONFIG,scan,eligible,validate_config
from opera_atlas.controlled_fetch import FetchResult
from scripts.collect_candidate_details import parse_known_opera_detail

BASE='https://www.teatrovalentinogaravani.it/'
URL=BASE+'evento/opera-futura/'

def card(slug,description):
    return f'<article class="tribe-events-calendar-list__event"><a class="tribe-events-calendar-list__event-title-link" href="/evento/{slug}/">Titolo</a><p>{description}</p></article>'

def calendar(*cards,next_url=None):
    nav=(f'<a class="tribe-events-c-nav__next" href="{next_url}">Prossimi</a>' if next_url else '<button class="tribe-events-c-nav__next" disabled>Prossimi</button>')
    return '<div class="tribe-events-calendar-list">'+''.join(cards)+nav+'</div>'

def detail(title='L’opera futura',credit='opera di Giuseppe Verdi libretto di Francesco Maria Piave',venue=VENUE):
    return f'<h1>{title}</h1><div class="tribe-events-single-event-description"><p>Martedì 2 febbraio 2027, ore 20.30 {credit}</p></div><p>Luogo {venue} Via Emilia, 75 Voghera</p>'

class VogheraTests(unittest.TestCase):
    def test_calendar_is_year_and_title_independent(self):
        page2=BASE+'eventi/elenco/page/2/'
        first=calendar(card('concerto','Concerto jazz'),card('breve','Opera di Giuseppe Verdi, riduzione'),next_url=page2)
        second=calendar(card('opera-futura','Opera lirica di un nuovo autore'))
        links, health=scan_calendar(first,lambda u: second if u==page2 else self.fail(u))
        self.assertEqual(links,[URL]);self.assertEqual(health['calendar_event_count'],3)
        self.assertTrue(health['pagination_complete'])
    def test_denial_of_next_page_keeps_verified_first_page_partial(self):
        from opera_atlas.controlled_fetch import AccessDenied
        page2=BASE+'eventi/elenco/page/2/'
        first=calendar(card('opera-futura','Opera lirica di Giuseppe Verdi'),next_url=page2)
        def fetch(db,*,source_id,url,network_enabled):
            if url==page2: raise AccessDenied("robots.txt denies access")
            self.assertEqual(url,INDEX)
            return FetchResult(url,first,'x',len(first))
        result,checked=scan(json.loads(CONFIG.read_text()),{'schema_version':1,'candidates':[]},
            fetcher=fetch,network_enabled=True,source_keys={KEY})
        self.assertEqual(checked[0]['status'],'partial_pagination')
        self.assertEqual(checked[0]['diagnostic'],'partial_page_access_denied')
        self.assertEqual([x['official_url'] for x in result['candidates']],[URL])
    def test_verified_mixed_calendar_without_opera_does_not_fail(self):
        links,health=scan_calendar(calendar(card('concerto','Concerto jazz')),lambda u:self.fail(u))
        self.assertEqual(links,[]);self.assertTrue(health['empty_official_opera_calendar'])
        self.assertEqual(scan_calendar('<div class="tribe-events-c-messages">Non ci sono eventi previsti.</div>',lambda u:self.fail(u))[0],[])
        with self.assertRaises(ValueError):scan_calendar('<html>Error</html>',lambda u:self.fail(u))
        with self.assertRaises(ValueError):scan_calendar(calendar(card('concerto','Concerto'),next_url='https://other.invalid/eventi/'),lambda u:self.fail(u))
    def test_detail_independent_credits_venue_and_date(self):
        rows=parse_detail(detail(),URL,{})
        self.assertEqual(rows,[{'event_title':'L’opera futura','composer':'Giuseppe Verdi','venue':VENUE,'date':'2027-02-02','starts_at':'20:30'}])
        self.assertEqual(parse_known_opera_detail(KEY,URL,detail(),{})[0]['starts_at'],'2027-02-02T20:30:00+01:00')
        for bad in (detail(credit='opera di Giuseppe Verdi, riduzione libretto di Piave'),detail(credit='opera di Mario Rossi'),detail(venue='Altro Teatro'),detail().replace('ore 20.30','')):
            with self.assertRaises(ValueError):parse_detail(bad,URL,{})
    def test_real_scanner_integration(self):
        cfg=json.loads(CONFIG.read_text());self.assertTrue(any(x['key']==KEY for x in validate_config(cfg)))
        self.assertTrue(eligible(KEY,URL));self.assertFalse(eligible(KEY,'https://other.invalid/evento/opera-futura/'))
        html=calendar(card('opera-futura','Opera lirica di Giuseppe Verdi'),card('concerto','Concerto jazz'))
        def fetch(*a,**kw): return FetchResult(kw['url'],html,'x',len(html))
        result,checked=scan(cfg,{'schema_version':1,'candidates':[]},fetcher=fetch,network_enabled=True,source_keys={KEY})
        self.assertEqual(checked[0]['status'],'success');self.assertEqual([x['official_url'] for x in result['candidates']],[URL])
        html=calendar(card('concerto','Concerto jazz'))
        result,checked=scan(cfg,{'schema_version':1,'candidates':[]},fetcher=fetch,network_enabled=True,source_keys={KEY})
        self.assertEqual(checked[0]['status'],'success');self.assertTrue(checked[0]['empty_official_opera_calendar'])
        self.assertEqual(result['candidates'],[])
