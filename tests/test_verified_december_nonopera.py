import unittest
from scripts.discover_season_indexes import excluded_nonopera
from scripts.reconcile_published_candidates import reconcile

class VerifiedDecemberNonOpera(unittest.TestCase):
    def test_exact_reviewed_pages(self):
        events=[
            ("parma-opera-2027","https://teatroregioparma.it/spettacolo/guida-allascolto-2/"),
            ("fenice-opera-2026-27","https://www.teatrolafenice.it/event/langelo-vola-sulle-ali-della-pace/"),
            ("fenice-opera-2026-27","https://www.teatrolafenice.it/event/tomorrows-jazz-night/"),
        ]
        for key,url in events:
            self.assertTrue(excluded_nonopera(key,url))
        rows={"schema_version":1,"candidates":[{"id":str(i),"source_key":key,
               "official_url":url,"status":"needs_review"} for i,(key,url) in enumerate(events)]}
        result,_=reconcile(rows,set())
        self.assertTrue(all(x["status"]=="excluded_nonopera" for x in result["candidates"]))
        self.assertFalse(excluded_nonopera("verdi-trieste-season-2026-27",
            "https://www.teatroverdi-trieste.com/it/spettacoli/la-fiaba-di-hansel-e-gretel/"))
