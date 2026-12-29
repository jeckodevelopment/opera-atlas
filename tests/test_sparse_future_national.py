"""One independently verified future production must not wait for a full season."""
import json
import unittest
from datetime import date
from opera_atlas.controlled_fetch import FetchResult
from opera_atlas.scala_credited_detail import parse_scala_credited_opera
from scripts.discover_season_indexes import CONFIG, _probe_future_season
from scripts.rollover_season_indexes import next_index
from tests.test_explicit_future_season_details import fixture_collect
from tests.test_genova_unknown_work_credits import page

TITLE="La città di vetro"
AUTHOR="Elena Bianchi"

def examples():
    yield ("scala-season-2026-27",
           "https://www.teatroallascala.org/it/stagione/2027-2028/opera/la-citta-di-vetro.html",
           f"<div>sab 18 novembre 2028</div><p>Ore 20:00</p><div>Opera</div><h1>{TITLE}</h1>"
           f"<p>{AUTHOR}</p><p>Dal 18 novembre 2028</p><h2>Cast</h2>")
    yield ("fenice-opera-2026-27",
           "https://www.teatrolafenice.it/event/la-citta-di-vetro/",
           f"<h1>{TITLE}</h1><p>{AUTHOR}</p><h2>Teatro La Fenice</h2>"
           "<p>Seleziona una data:</p><a>venerdì 3 Marzo 2028 19:00 ACQUISTA</a>"
           "<h2>I prossimi eventi</h2>")
    yield ("carlo-felice-season-2026-27",
           "https://www.carlofelice.it/spettacolo/la-citta-di-vetro/",
           page(TITLE,AUTHOR,[("SA 18/11/2028","20:00")]))

class SparseNationalSeasonTests(unittest.TestCase):
    def test_single_future_opera_reaches_review_without_rollover(self):
        config=json.loads(CONFIG.read_text())
        for key,url,html in examples():
            with self.subTest(key=key):
                source=next(x for x in config["sources"] if x["key"]==key)
                target=next_index(source,today=date(2027,1,1),allow_early=True)
                def fetch(db,*,source_id,url,network_enabled):
                    body=f'<a href="{detail_url}">{TITLE}</a>' if url==target else html
                    return FetchResult(url,body,"a"*64,len(body))
                detail_url=url
                links,health=_probe_future_season(source,None,1,fetch,enabled=True)
                self.assertEqual(links,[url])
                self.assertTrue(health["next_season_partial_index"])
                self.assertEqual(health["next_season_status"],"verified")
                evidence,rows=fixture_collect(key,url,html)
                self.assertEqual(rows[0]["outcome"],"facts_found",rows)
                facts=evidence["evidence"][0]["event_facts"]
                self.assertTrue(facts)
                self.assertTrue(all(x["event_title"]==TITLE and x["composer"]==AUTHOR and
                                    x["date"].startswith("2028-") for x in facts),facts)

    def test_sparse_index_without_verified_future_detail_is_not_accepted(self):
        config=json.loads(CONFIG.read_text())
        for key,url,html in examples():
            with self.subTest(key=key):
                source=next(x for x in config["sources"] if x["key"]==key)
                target=next_index(source,today=date(2027,1,1),allow_early=True)
                detail_url=url
                invalid_pages=[html.replace("2028","2026"),html.replace(AUTHOR,"")]
                if key=="carlo-felice-season-2026-27":
                    invalid_pages.append(html.replace("Tragedia lirica in due atti","Balletto"))
                for invalid in invalid_pages:
                    def fetch(db,*,source_id,url,network_enabled):
                        body=f'<a href="{detail_url}">{TITLE}</a>' if url==target else invalid
                        return FetchResult(url,body,"a"*64,len(body))
                    links,health=_probe_future_season(source,None,1,fetch,enabled=True)
                    self.assertEqual(links,[])
                    self.assertEqual(health["next_season_status"],"unavailable_or_invalid")

    def test_scala_url_and_recite_years_must_agree(self):
        _,url,html=next(examples())
        for changed in (url.replace("2027-2028","2027-2029"),url.replace("2027-2028","2026-2027")):
            with self.assertRaises(ValueError):
                parse_scala_credited_opera(html,url=changed)
