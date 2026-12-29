"""Reused URLs, multi-venue festivals and rolling fallback calendars."""
import json
import unittest
from datetime import date

from opera_atlas.cagliari_detail_parser import parse_detail as cagliari
from opera_atlas.new_regional_opera import rovereto_homepage, ROVERETO_CALENDARS
from opera_atlas.controlled_fetch import FetchResult
from scripts.collect_candidate_details import collect, parse_source_credited_opera_detail
from scripts.auto_catalogue import verified_venue
from scripts.publish_catalog_v2 import REGISTRY
from tests.test_cagliari_source_connector import html, DETAIL, KEY
from tests.test_vicenza_olimpico_opera import opera_page, KEY as VICENZA

class AdditionalFutureEdges(unittest.TestCase):
    def test_cagliari_old_slug_with_new_explicit_year_is_not_2027_brochure(self):
        doc=html("<p>ore 20:00 sab 18/11/2028 turno A</p>")
        self.assertEqual(cagliari(doc,url=DETAIL)[-1],[("2028-11-18","20:00")])
        rows=parse_source_credited_opera_detail(KEY,DETAIL,doc)
        self.assertEqual(rows[0]["date"],"2028-11-18")
        with self.assertRaises(ValueError):
            cagliari(doc.replace("sab 18/11/2028","ven 18/11/2028"),url=DETAIL)
        with self.assertRaises(ValueError):
            cagliari(doc.replace("sab 18/11/2028","sab 18/11/2028</p><p>ore 19:00 dom 19/11"),url=DETAIL)

    def test_lonigo_unknown_opera_stays_in_its_actual_physical_venue(self):
        doc=opera_page(title="La città di vetro – Esempio",
                       edition="Vicenza in Lirica 2028",
                       venue="Villa Pisani Bonetti di Bagnolo di Lonigo",
                       composer="Musica di Ada Esempio",
                       when="Sabato 9 settembre | ore 20.30")
        url="https://www.vicenzainlirica.it/la-citta-di-vetro-lonigo/"
        q={"schema_version":1,"candidates":[{"id":"lonigo-future-fixture","source_key":VICENZA,
                                            "official_url":url,"status":"needs_review"}]}
        def fetch(db,*,source_id,url,network_enabled):
            return FetchResult(url,doc,"a"*64,len(doc))
        evidence,health=collect(q,{"schema_version":1,"evidence":[]},network_enabled=True,
                                fetcher=fetch,today=date(2028,1,1))
        self.assertEqual(health[0]["outcome"],"facts_found")
        rows=evidence["evidence"][0]["event_facts"]
        self.assertEqual(rows[0]["venue"],"Villa Pisani Bonetti")
        self.assertEqual(verified_venue(VICENZA,rows,json.loads(REGISTRY.read_text()))[:2],
                         ("Lonigo","Villa Pisani Bonetti"))
        with self.assertRaises(ValueError):
            parse_source_credited_opera_detail(VICENZA,url,doc.replace("Villa Pisani Bonetti di Bagnolo di Lonigo","Castello di Romeo"))

    def test_rosmini_future_homepage_edition_is_read_dynamically(self):
        key="rovereto-rosmini-rolling-opera"
        url=ROVERETO_CALENDARS[key][0]
        body="<h1>Eventi 2028/29</h1><h2>Prossimi eventi</h2><p>Via Paganini 14, Rovereto</p>"
        self.assertEqual(rovereto_homepage(body,key=key,url=url),[])
        with self.assertRaises(ValueError):
            rovereto_homepage(body.replace("2028/29","2028/30"),key=key,url=url)

if __name__=="__main__":
    unittest.main()
