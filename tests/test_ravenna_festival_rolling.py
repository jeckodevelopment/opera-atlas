import unittest
from opera_atlas import ravenna_festival_rolling as r
from scripts.discover_season_indexes import eligible
from scripts.collect_candidate_details import parse_known_opera_detail
URL=r.INDEX+'events/la-citta-di-vetro/'
HOME='<a href="/events/?qy=2026">old</a><a href="/events/?qy=2028">Programma</a>'
LISTING=f'<h1>Il Programma 2028</h1><figure><a class="on_title_hover" href="{URL}">La città di vetro</a><div><i class="fa fa-map-marker fa-fw"></i>Teatro Alighieri</div></figure>'
PAGE='''<h1 class="inline-block">La città di vetro</h1><h2>Teatro Alighieri</h2><ul class="post-meta"><li>13, 16 November 2028 | ore 20:00</li><li>Via Mariani, 2 - Ravenna</li></ul><div class="post-content"><p>Opera in due atti<br>libretto di Ada Neri<br>musica di <strong>Maria Rossi</strong></p><hr /><p>Altri titoli del festival</p></div>'''
class RavennaFestivalTests(unittest.TestCase):
    def test_future_title_and_public_slots(self):
        target,year=r.edition_url(HOME)
        self.assertEqual(year,2028)
        self.assertTrue(eligible(r.KEY,URL))
        links,health=r.scan_calendar(HOME,lambda url:LISTING if url==target else self.fail(url))
        self.assertEqual(links,[URL]);self.assertEqual(health['observed_season_year'],2028)
        self.assertEqual(parse_known_opera_detail(r.KEY,URL,PAGE,{"works":{}}),[
            {"event_title":"La città di vetro","composer":"Maria Rossi","venue":r.VENUE,"date":"2028-11-13","starts_at":"2028-11-13T20:00:00+01:00"},
            {"event_title":"La città di vetro","composer":"Maria Rossi","venue":r.VENUE,"date":"2028-11-16","starts_at":"2028-11-16T20:00:00+01:00"}])
    def test_nonopera_and_range(self):
        for page in [PAGE.replace('libretto','programma').replace('Opera in due atti','Concerto'),PAGE.replace('Opera in due atti','evento annullato'),PAGE.replace('Teatro Alighieri','Sala Corelli')]:
            with self.assertRaises(r.NotOpera):r.parse_detail(page,URL)
        with self.assertRaises(ValueError):r.parse_detail(PAGE.replace('13, 16','13 - 16'),URL)
        self.assertEqual(r.extract_index(LISTING.replace('Teatro Alighieri','Sala Corelli'),2028),[])
        with self.assertRaises(ValueError):r.extract_index(LISTING,2029)

    def test_native_scan_excludes_other_events_and_keeps_empty_calendar(self):
        import json
        from scripts.discover_season_indexes import CONFIG,scan
        from opera_atlas.controlled_fetch import FetchResult
        target,_=r.edition_url(HOME)
        second=r.INDEX+"events/un-concerto/"
        mixed=LISTING+LISTING[LISTING.index("<figure>"):].replace(URL,second)
        pages={r.INDEX:HOME,target:mixed,URL:PAGE,second:PAGE.replace("Opera in due atti","Concerto").replace("libretto","programma")}
        def fetch(db,*,source_id,url,network_enabled):
            html=pages[url]
            return FetchResult(url,html,"x",len(html))
        cfg=json.loads(CONFIG.read_text())
        result,checked=scan(cfg,{"schema_version":1,"candidates":[]},fetcher=fetch,network_enabled=True,source_keys={r.KEY})
        self.assertEqual(checked[0]["status"],"success")
        self.assertEqual([x["official_url"] for x in result["candidates"]],[URL])
        pages[URL]=pages[second]
        result,checked=scan(cfg,{"schema_version":1,"candidates":[]},fetcher=fetch,network_enabled=True,source_keys={r.KEY})
        self.assertEqual(checked[0]["status"],"success")
        self.assertTrue(checked[0]["empty_official_opera_calendar"])
        self.assertEqual(result["candidates"],[])
