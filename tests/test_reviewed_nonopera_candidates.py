import unittest

from scripts.discover_season_indexes import excluded_nonopera, reviewed_nonopera_candidates
from scripts.reconcile_published_candidates import reconcile, verified_udine_published


class ReviewedNonOperaTests(unittest.TestCase):
    def test_decisions_are_source_and_url_specific(self):
        decisions=reviewed_nonopera_candidates()
        self.assertGreaterEqual(len(decisions),90)
        key="fidenza-magnani-rolling-opera"
        url="https://visitfidenza.it/event/la-bajadera-al-teatro-magnani-di-fidenza/"
        self.assertTrue(excluded_nonopera(key,url))
        self.assertFalse(excluded_nonopera(key,url.replace("la-bajadera","nuova-opera")))
        self.assertFalse(excluded_nonopera("another-source",url))

    def test_udine_alias_requires_exact_public_slot(self):
        key="udine-nuovo-rolling"
        base="https://www.teatroudine.it/evento/aida-2/"
        morning=base+"2027-05-21/"
        evening=base+"2027-05-22/"
        candidates={"schema_version":1,"candidates":[
            {"id":"a","source_key":key,"official_url":morning,"status":"needs_review"}]}
        fact={"event_title":"Aida","composer":"Giuseppe Verdi",
              "venue":"Teatro Nuovo Giovanni da Udine","date":"2027-05-22",
              "starts_at":"2027-05-22T20:00:00+02:00"}
        detail={"evidence":[{"source_key":key,"source_url":morning,
                           "status":"needs_editorial_review","event_facts":[fact]}]}
        manifest={"productions":[{"title":"Aida","composer":"Giuseppe Verdi",
                  "municipality":"Udine","venue":fact["venue"],"source_url":evening,
                  "dates":[["2027-05-22","20:00"]]}]}
        matched=verified_udine_published(candidates,detail,manifest)
        self.assertEqual(matched,{(key,morning)})
        result,_=reconcile(candidates,set(),published_event_aliases=matched)
        self.assertEqual(result["candidates"][0]["status"],"already_catalogued")
        fact["starts_at"]="2027-05-22T10:00:00+02:00"
        self.assertFalse(verified_udine_published(candidates,detail,manifest))
        fact["starts_at"]="2027-05-22T20:00:00+02:00"
        manifest["productions"][0]["source_url"]=evening.replace("aida-2","another")
        self.assertFalse(verified_udine_published(candidates,detail,manifest))
