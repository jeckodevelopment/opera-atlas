import unittest

from opera_atlas.new_regional_opera import extract_index, SOURCES
from scripts.discover_season_indexes import excluded_nonopera
from scripts.reconcile_published_candidates import reconcile, verified_rovereto_venues


class TorinoRoveretoReconciliationTests(unittest.TestCase):
    def test_regio_excludes_only_reviewed_non_operas(self):
        key="regio-torino-rolling-opera"
        base="https://www.teatroregio.torino.it/opera-e-balletto-2026-2027/"
        for slug in ("lo-schiaccianoci","roberto-bolle-and-friends","tokyo-ballet",
                     "juditha-triumphans","la-boheme-il-primo-amore","la-tragedie-de-carmen"):
            self.assertTrue(excluded_nonopera(key,base+slug))
        self.assertFalse(excluded_nonopera(key,base+"carmen"))
        self.assertFalse(excluded_nonopera(key,base+"nuova-opera"))

    def test_shared_index_is_not_a_ticket(self):
        key="rovereto-rosmini-rolling-opera"
        html='<a href="/2454-2/">Stagione</a><a href="/2756-2/">Dittico</a>'
        self.assertEqual(extract_index(key,html,url=SOURCES[key][0]),
                         ["https://www.euritmus.com/2756-2/"])

    def test_published_program_resolves_only_correct_venue(self):
        ros="rovereto-rosmini-rolling-opera"
        zan="rovereto-zandonai-rolling-opera"
        url="https://www.euritmus.com/2756-2/"
        candidates={"schema_version":1,"candidates":[
            {"id":"a","source_key":ros,"official_url":url,"status":"needs_review"},
            {"id":"b","source_key":zan,"official_url":url,"status":"needs_review"}]}
        parts=[{"title":"La serva padrona","composer":"Giovanni Battista Pergolesi"},
               {"title":"La serva ladrona","composer":"Alessandro Meacci"}]
        programs={"programs":[{"municipality":"Rovereto","venue":"Teatro Rosmini",
            "components":parts,"performances":[{"local_date":"2026-12-03",
            "starts_at":"2026-12-03T20:30:00+01:00"}]}]}
        facts=[{"event_title":p["title"],"composer":p["composer"],"venue":"Teatro Rosmini",
                "date":"2026-12-03","starts_at":"2026-12-03T20:30:00+01:00"} for p in parts]
        detail={"evidence":[{"source_key":ros,"source_url":url,
                "status":"needs_program_review","event_facts":facts}]}
        resolved,other=verified_rovereto_venues(candidates,detail,{"productions":[]},programs)
        self.assertEqual(resolved,{(ros,url)})
        self.assertEqual(other,{(zan,url)})
        result,_=reconcile(candidates,set(),ambiguous_urls={url},
                           identity_verified=resolved,other_venue_urls=other)
        self.assertEqual([x["status"] for x in result["candidates"]],
                         ["already_catalogued","not_at_venue"])
        facts[0]["date"]="2026-12-04"
        self.assertEqual(verified_rovereto_venues(candidates,detail,{"productions":[]},programs),
                         (set(),set()))
