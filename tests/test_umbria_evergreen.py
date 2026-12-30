"""A finished programme is a healthy empty scan; new HTML announcements roll."""
import json
import unittest
from datetime import date
from pathlib import Path

from opera_atlas import umbria_rolling as rolling
from opera_atlas.umbria_tour import VENUES, parse
from opera_atlas.controlled_fetch import FetchResult, FetchUnavailable
from scripts.discover_season_indexes import CONFIG, scan, source_health_history

URL = 'https://tls-belli.it/81a-stagione-lirica-sperimentale/'
SEASON = '<h2>Stagione lirica sperimentale</h2><h2>Stagione 2027</h2>'
SEARCH = ('<h1>Risultati della ricerca per: stagione lirica sperimentale</h1>'
          '<h2><a href="https://tls-belli.it/targa-81a-stagione-lirica-sperimentale/">Targa per la 81a Stagione lirica sperimentale</a></h2>'
          f'<h2><a href="{URL}">81a Stagione lirica sperimentale</a></h2>'
          '<h2><a href="https://tls-belli.it/80a-stagione-lirica-sperimentale/">80a Stagione lirica sperimentale</a></h2>'
          '<h2><a href="https://other.invalid/82a-stagione-lirica-sperimentale/">82a Stagione lirica sperimentale</a></h2>')
ARTICLE = '''<h1>81a Stagione lirica sperimentale</h1><div class="entry-content is-layout-flow">
<p>Nuovi allestimenti dal 6 agosto al 28 settembre 2027 a Spoleto e nei teatri dell'Umbria.</p>
<p><strong><em>Opera del vento</em></strong></p><p>La stagione si aprirà con <em>Opera del vento</em>, opera di <strong>Ada Rossi</strong>, su libretto di Mario Bianchi.</p>
<p>Al Teatro Caio Melisso di Spoleto venerdì 6 agosto ore 20.30 (anteprima: giovedì 5 agosto ore 20.30); al Teatro Comunale di Todi lunedì 27 settembre ore 17.00.</p>
<p><strong><em>Opera nuova al Nuovo</em></strong></p><p>Opera nuova al Nuovo, melodramma di <strong>Clara Esempio</strong>.</p>
<p>Al Teatro Nuovo di Spoleto venerdì 10 settembre ore 20.30 (anteprima: giovedì 9 settembre ore 20.30).</p>
<p><strong><em>Il viaggio</em> e la Stagione regionale</strong></p><p>Concluderà la stagione <em>Il viaggio</em>, melodramma di <strong>Bruno Verdi</strong>, con la regia di Mario Bianchi.</p>
<p>La produzione sarà replicata martedì 21 settembre alle ore 20.30, al Teatro Lyrick di Assisi; giovedì 23 settembre alle ore 20.30, al Teatro Morlacchi di Perugia; venerdì 24 settembre alle ore 20.30, al Teatro degli Illuminati di Città di Castello.</p>
<p><strong>Conferenze di presentazione</strong></p><p>Al Teatro Caio Melisso venerdì 6 agosto ore 18.30.</p>
</div>'''


class EvergreenUmbriaTests(unittest.TestCase):
    def test_dynamic_discovery_and_venue_calendar(self):
        self.assertEqual(rolling.season_page_year(SEASON), 2027)
        self.assertEqual(rolling.search_announcements(SEARCH, 2027), [URL])
        docs={rolling.SEARCH:SEARCH, URL:ARTICLE}
        for key in VENUES:
            with self.subTest(key=key):
                links, state = rolling.scan_rolling(SEASON,key=key,today=date(2027,3,1),fetch=docs.__getitem__,registry={"works":{}})
                self.assertEqual(links,[URL]);self.assertEqual(state["programme_state"],"announced")
                rows=parse(ARTICLE,key=key,url=URL,registry={"works":{}})
                self.assertEqual(len(rows),1);self.assertEqual(rows[0]["venue"],VENUES[key][1])
                links, state = rolling.scan_rolling(SEASON,key=key,today=date(2027,12,28),fetch=docs.__getitem__,registry={"works":{}})
                self.assertEqual(links,[]);self.assertEqual(state["programme_state"],"awaiting_official_programme")
        self.assertEqual(parse(ARTICLE,key="spoleto-caio-tls-rolling",url=URL,registry={"works":{}})[0]["starts_at"],"20:30")

    def test_blocked_annual_article_does_not_prevent_other_accessible_article(self):
        from opera_atlas.controlled_fetch import AccessDenied
        other='https://tls-belli.it/82a-stagione-lirica-sperimentale/'
        index=SEARCH.replace("https://other.invalid/82a", "https://tls-belli.it/82a").replace(">81a Stagione lirica sperimentale</a>",">Stagione lirica sperimentale 2027</a>")
        calls=[]
        def fetch(url):
            calls.append(url)
            if url==other: raise AccessDenied("robots.txt denies access")
            return {rolling.SEARCH:index,URL:ARTICLE}[url]
        links,health=rolling.scan_rolling(SEASON,key="assisi-lyrick-tls-rolling",
            today=date(2027,3,1),fetch=fetch,registry={"works":{}})
        self.assertIn(other,calls)
        self.assertEqual(links,[URL])
        self.assertFalse(health["pagination_complete"])
        self.assertEqual(health["diagnostic"],"partial_page_access_denied")
    def test_unknown_invalid_and_composite_sources_fail_closed(self):
        with self.assertRaises(ValueError):rolling.season_page_year('<h2>Stagione 2027</h2>')
        with self.assertRaises(ValueError):rolling.search_announcements('<h1>Not found</h1>',2027)
        with self.assertRaises(ValueError):parse(ARTICLE.replace("martedì 21 settembre","lunedì 21 settembre"),key="assisi-lyrick-tls-rolling",url=URL,registry={"works":{}})
        with self.assertRaises(ValueError):parse(ARTICLE.replace("melodramma di <strong>Bruno Verdi</strong>","evento"),key="assisi-lyrick-tls-rolling",url=URL,registry={"works":{}})
        self.assertFalse(rolling.announcement_url('https://other.invalid/81a-stagione-lirica-sperimentale/'))

    def test_shared_scan_reads_each_page_once_and_has_zero_candidates_when_finished(self):
        urls={rolling.INDEX:SEASON,rolling.SEARCH:SEARCH,URL:ARTICLE}
        calls=[]
        def fetch(db,*,source_id,url,network_enabled):
            calls.append(url)
            if url not in urls:raise FetchUnavailable('not part of fixture')
            html=urls[url];return FetchResult(url,html,'a'*64,len(html))
        config=json.loads(CONFIG.read_text());prior={"schema_version":1,"candidates":[]}
        candidates,rows=scan(config,prior,fetcher=fetch,network_enabled=True,now='2027-12-28T12:00:00+00:00',source_keys=set(VENUES),check_next_season=True)
        self.assertCountEqual(calls,urls)
        self.assertEqual(candidates['candidates'],[])
        self.assertTrue(all(x['status']=='success' and x['programme_state']=='awaiting_official_programme' for x in rows))
        history=source_health_history(rows,{"schema_version":1,"sources":[]},checked_at='2027-12-28T12:00:00+00:00')
        self.assertTrue(all(x['current_scan_verified'] for x in history))

if __name__ == '__main__': unittest.main()
