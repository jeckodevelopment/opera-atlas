"""New festival works through the observed card/detail markup."""
import unittest
from datetime import date
from pathlib import Path

from opera_atlas.controlled_fetch import FetchResult
from opera_atlas.puccini_rolling import parse_detail
from opera_atlas.puccini_festival_parser import URL, KEY
from scripts.collect_candidate_details import collect
from scripts.discover_season_indexes import extract, eligible

INDEX=URL.replace("73rd","74th").replace("2027","2028")
DETAIL=INDEX+"la-citta-di-vetro/"
TITLE="La città di vetro"
COMPOSER="Ada Esempio"

INDEX_HTML=f'''<h1>2028 Programme</h1><p>74th edition</p>
<h2>The operas</h2><article class="fp-p-opera">
<h3 class="fp-p-opera-title"><a href="{DETAIL}">{TITLE}</a></h3>
</article><article class="fp-p-concerto"><a href="{INDEX}concerto/">Concert</a></article>'''

DETAIL_HTML=f'''<h1>{TITLE} – Puccini Festival 2028</h1>
<p class="fp-o-breadcrumb">74th Puccini Festival 2028</p><h1>{TITLE}</h1>
<p class="fp-o-composer">{COMPOSER}</p>
<p class="fp-o-lead">{TITLE} by {COMPOSER} at the Gran Teatro all’aperto Giacomo Puccini in Torre del Lago.</p>
<div class="fp-o-recite-strip"><div class="fp-o-recita-card">
<div><p><time datetime="2028-07-12T20:30">12 July 2028</time></p>
<p class="fp-o-recita-meta">8.30 pm</p></div><a>Book tickets</a></div></div>
<div class="fp-o-cast-panel">Cast</div>'''

class PucciniRollingDetails(unittest.TestCase):
    def test_future_card_and_unknown_author_reach_review(self):
        self.assertEqual(extract(KEY,INDEX,INDEX_HTML,1),[DETAIL])
        self.assertTrue(eligible(KEY,DETAIL))
        queue={"schema_version":1,"candidates":[{"id":"puccini-future-fixture","source_key":KEY,
                "official_url":DETAIL,"status":"needs_review"}]}
        def fetch(db,*,source_id,url,network_enabled):
            return FetchResult(url,DETAIL_HTML,"a"*64,len(DETAIL_HTML))
        result,health=collect(queue,{"schema_version":1,"evidence":[]},network_enabled=True,
                              fetcher=fetch,today=date(2028,1,1))
        self.assertEqual(health[0]["outcome"],"facts_found")
        self.assertEqual(result["evidence"][0]["status"],"needs_editorial_review")
        self.assertEqual(result["evidence"][0]["event_facts"],[{
            "event_title":TITLE,"composer":COMPOSER,"venue":"Gran Teatro Giacomo Puccini",
            "date":"2028-07-12","starts_at":"2028-07-12T20:30:00+02:00"}])

    def test_wrong_edition_clock_venue_or_composite_no_fabricated_rows(self):
        for doc in (DETAIL_HTML.replace("12 July 2028","13 July 2028"),
                    DETAIL_HTML.replace("8.30 pm","9.30 pm"),
                    DETAIL_HTML.replace("Gran Teatro all’aperto Giacomo Puccini","different theatre"),
                    DETAIL_HTML.replace("fp-o-composer","director"),
                    DETAIL_HTML.replace("in Torre del Lago","in Torre del Lago; double bill"),
                    DETAIL_HTML.replace("74th Puccini Festival 2028","73rd Puccini Festival 2027")):
            with self.subTest(doc=doc),self.assertRaises(ValueError):
                parse_detail(doc,url=DETAIL)

if __name__=="__main__":
    unittest.main()
