"""Both Lecce venues remain distinct as new provincial programmes arrive."""
import json
import unittest
from datetime import date

from opera_atlas.controlled_fetch import FetchResult
from opera_atlas.six_future_seasons import known_recite, extract_index
from scripts.collect_candidate_details import collect
from scripts.auto_catalogue import split_verified_season, verified_venue
from scripts.publish_catalog_v2 import REGISTRY
from scripts.discover_season_indexes import CONFIG

KEY="lecce-provincia-season-2027"
URL="https://www.provincia.le.it/52-stagione-lirica-provincia-di-lecce-2027/"
HEADER='<h1>52^ Stagione lirica della Provincia di Lecce 2027</h1>'
BODY=HEADER+'''
<p>Due opere in abbonamento (Teatro Politeama Greco a Lecce) e un'opera contemporanea fuori abbonamento (Teatro Apollo a Lecce).</p>
<p>La Stagione 2027 si aprirà venerdì 19 novembre (ore 20.45), con <strong>Il viaggio di vetro</strong> di Ada Esempio, in programma al Teatro Politeama Greco, con replica domenica 21 (ore 18).</p>
<p>Il secondo titolo in cartellone sarà <strong>La città di neve</strong> di Bruno Esempio, in scena sabato 4 (ore 20.45) e domenica 5 dicembre (ore 18).</p>
<p>Al via la campagna abbonamenti per le opere in programma al Teatro Politeama.</p>
<p>Un titolo fuori abbonamento, <strong>L'opera contemporanea La notte</strong> di Clara Esempio, in programma venerdì 10 dicembre (ore 20.30), presso il Teatro Apollo.</p>
'''
# A different page structure: explicit venue headings and no catalog entries.
SECTIONS=HEADER+'''
<h2>Teatro Politeama Greco</h2>
<p>La città di vetro di Ada Esempio, 20 novembre 2027 ore 20:00</p>
<h2>Teatro Apollo</h2>
<p>La notte di Clara Esempio, 21 novembre 2027 ore 18:00</p>
'''

class LecceRollingProgrammeTests(unittest.TestCase):
    def test_multi_venue_future_programme_discovers_and_collects_unknown_works(self):
        source=next(x for x in json.loads(CONFIG.read_text())["sources"] if x["key"]==KEY)
        links=extract_index(KEY,source["url"],f'<a href="{URL}">52 Stagione lirica 2027</a>',1)
        self.assertEqual(links,[URL])
        queue={"schema_version":1,"candidates":[{"id":"lecce-future-fixture","source_key":KEY,
                "official_url":URL,"status":"needs_review"}]}
        def fetch(db,*,source_id,url,network_enabled):
            return FetchResult(url,BODY,"a"*64,len(BODY))
        evidence,health=collect(queue,{"schema_version":1,"evidence":[]},network_enabled=True,
                                fetcher=fetch,today=date(2027,1,1))
        self.assertEqual(health[0]["outcome"],"facts_found",health)
        rows=evidence["evidence"][0]["event_facts"]
        self.assertEqual(len(rows),5,rows)
        self.assertEqual({(r["event_title"],r["venue"]) for r in rows},{
            ("Il viaggio di vetro","Teatro Politeama Greco"),
            ("La città di neve","Teatro Politeama Greco"),
            ("La notte","Teatro Apollo")})
        split=split_verified_season(evidence["evidence"][0])
        self.assertEqual(len(split),3)
        registry=json.loads(REGISTRY.read_text())
        self.assertEqual({verified_venue(KEY,x["event_facts"],registry)[1] for x in split},
                         {"Teatro Politeama Greco","Teatro Apollo"})

    def test_explicit_venue_sections_and_same_work_both_venues(self):
        rows=known_recite(KEY,URL,SECTIONS,{"works":{}})
        self.assertEqual(len(rows),2)
        self.assertEqual({r[2] for r in rows},{"Teatro Politeama Greco","Teatro Apollo"})
        same=SECTIONS.replace("La notte di Clara Esempio","La città di vetro di Ada Esempio")
        both=known_recite(KEY,URL,same,{"works":{}})
        synthetic={"source_key":KEY,"status":"needs_editorial_review","event_facts":[
            {"event_title":t,"composer":c,"venue":v,"date":d,"starts_at":h}
            for t,c,v,d,h in both]}
        self.assertEqual(len(split_verified_season(synthetic)),2)

    def test_no_assumption_of_politeama_for_ambiguous_or_undated_apollo(self):
        unknown=HEADER+'<p>Teatro Politeama e Teatro Apollo.</p><p>La notte di Clara Esempio, 21 novembre 2027 ore 18:00</p>'
        self.assertEqual(known_recite(KEY,URL,unknown,{"works":{}}),[])
        missing=BODY.replace("(ore 20.30), presso il Teatro Apollo",", presso il Teatro Apollo")
        self.assertFalse(any(r[2]=="Teatro Apollo" for r in known_recite(KEY,URL,missing,{"works":{}})))
        wrong=BODY.replace("venerdì 10 dicembre","giovedì 10 dicembre")
        with self.assertRaises(ValueError):
            known_recite(KEY,URL,wrong,{"works":{}})

if __name__=="__main__":
    unittest.main()
