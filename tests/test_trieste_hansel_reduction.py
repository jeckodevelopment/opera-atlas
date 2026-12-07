import copy
import json
import unittest
from datetime import date
from scripts.auto_catalogue import promote, SOURCE_ALLOWLIST, verified_venue
from scripts.build_verified_catalog import MANIFEST, replica_registry_key
from scripts.publish_catalog_v2 import REGISTRY, assemble
from scripts.collect_candidate_details import parse_source_credited_opera_detail
from opera_atlas import trieste_hansel_reduction as family

HEADER="<h1>La fiaba di Hänsel e Gretel</h1><p>Tutte le info</p>"
TOP=("Sabato 30 Gennaio 2027 Ore 11:00|Sabato 30 Gennaio 2027 Ore 18:00|"
     "Domenica 31 Gennaio 2027 Ore 17:00|Martedì 02 Febbraio 2027 Ore 11:00|"
     "Mercoledì 03 Febbraio 2027 Ore 11:00|Giovedì 11 Febbraio 2027 Ore 11:00|"
     "Venerdì 12 Febbraio 2027 Ore 11:00|Sabato 13 Febbraio 2027 Ore 11:00|"
     "Martedì 16 Febbraio 2027 Ore 11:00|Martedì 16 Febbraio 2027 Ore 18:00|"
     "Venerdì 19 Febbraio 2027 Ore 11:00|Venerdì 19 Febbraio 2027 Ore 17:30|"
     "Sabato 20 Febbraio 2027 Ore 11:00")
BOTTOM=("Sabato 30 gennaio 2027 ore 11.00 e ore 18.00|"
     "Domenica 31 gennaio 2027 ore 17.00|Martedì 2 febbraio 2027 ore 11.00|"
     "Mercoledì 3 febbraio 2027 ore 11.00|Giovedì 11 febbraio 2027 ore 11.00|"
     "Venerdì 12 febbraio 2027 ore 11.00|Sabato 13 febbraio 2027 ore 11.00|"
     "Martedì 16 febbraio 2027 ore 11.00 e 18.00|"
     "Venerdì 19 febbraio 2027 ore 11.00 e 17.30|Sabato 20 febbraio 2027 ore 11.00")
HTML=(HEADER+"<p>"+TOP.replace("|","</p><p>")+"</p><p>Visualizza tutte le date</p>"
      "<h2>Informazioni</h2><p>Sala Victor de Sabata – Ridotto del Teatro Verdi</p>"
      "<p>Musica di Engelbert Humperdinck</p><p>Nuova orchestrazione di MATTEO BOISCHIO</p>"
      "<p>Riduzione in un atto di ANDREA BINETTI</p><h2>Altre info</h2>"
      "<p>"+BOTTOM.replace("|","</p><p>")+"</p><p>Biglietto intero 10 euro</p>"
      "<p>Ridotto under 18 e scuole 5 euro</p><p>Season Sponsor</p>")

def read(p):return json.loads(p.read_text(encoding="utf-8"))

class TriesteReduction(unittest.TestCase):
    def test_exact_two_calendars_and_real_venue(self):
        rows=parse_source_credited_opera_detail(family.SOURCE,family.URL,HTML)
        self.assertTrue(family.verified_rows(rows))
        self.assertEqual(len(rows),13)
        self.assertEqual(len({x["date"] for x in rows}),10)
        for bad in (HTML.replace("e 17.30",""),HTML.replace("Biglietto intero","Biglietto scuole"),
                    HTML.replace("Ridotto del Teatro Verdi","Sala principale"),
                    HTML.replace("Andrea Binetti","Altra persona").replace("ANDREA BINETTI","ALTRA PERSONA"),
                    HTML.replace("Sabato 30 gennaio","Domenica 30 gennaio"),
                    HTML.replace("ore 11.00 e ore 18.00","ore 11.00 e ore 18.00 riservate alle scuole")):
            with self.assertRaises(ValueError):
                parse_source_credited_opera_detail(family.SOURCE,family.URL,bad)

    def test_known_work_publication_and_replay(self):
        facts,registry=read(MANIFEST),read(REGISTRY)
        rows=parse_source_credited_opera_detail(family.SOURCE,family.URL,HTML)
        candidate={"id":"trieste-test","source_key":family.SOURCE,"official_url":family.URL,"status":"needs_review"}
        detail={"candidate_id":candidate["id"],"source_key":family.SOURCE,"source_url":family.URL,
                "status":"needs_editorial_review","content_sha256":"a"*64,"event_facts":rows}
        candidates={"candidates":[candidate]}
        allowed=read(SOURCE_ALLOWLIST)["urls"]
        before=[p for p in facts["productions"] if p["source_url"]==family.URL]
        for stale in (rows[:-1], [{**x,"composer":"Engelbert Humperdinck Nuova"} for x in rows]):
            result=promote(facts,registry,{"evidence":[{**detail,"event_facts":stale}]},candidates,allowed,today=date(2026,12,7))
            self.assertEqual(result[-1]["new_recite"],0)
        after,ids,urls,report=promote(facts,registry,{"evidence":[detail]},candidates,allowed,today=date(2026,12,7))
        self.assertEqual(report["new_recite"],0 if before else 13,report)
        self.assertEqual(len(ids["works"]),len(registry["works"]))
        products=[p for p in after["productions"] if p["source_url"]==family.URL]
        self.assertEqual(len(products),1)
        p=products[0]
        stage_key=p["key"]
        self.assertEqual(p["venue"],"Teatro Lirico Giuseppe Verdi")
        self.assertEqual(p["venue_space"],family.VENUE)
        self.assertEqual(p["production_title"],family.PRODUCTION_TITLE)
        self.assertEqual(sorted(map(tuple,p["dates"])),list(family.SLOTS))
        self.assertEqual(len({ids["performances"][replica_registry_key(p,d,h)]["id"] for d,h in family.SLOTS}),13)
        public=assemble(after,ids,approved_extra=set(urls))
        self.assertNotIn("Trieste|Sala Victor de Sabata",ids["venues"])
        self.assertEqual(ids["stagings"][stage_key]["venue_id"],
                         ids["venues"]["Trieste|Teatro Lirico Giuseppe Verdi"]["id"])
        self.assertEqual(ids["stagings"][stage_key]["venue_space"],family.VENUE)
        canonical_venue=ids["venues"]["Trieste|Teatro Lirico Giuseppe Verdi"]["id"]
        public_venue_ids={x["id"] for x in public["venues"]}
        self.assertIn(canonical_venue,public_venue_ids)
        self.assertNotIn("oa-v-000075",public_venue_ids)
        public_staging=next(x for x in public["stagings"]
                            if x["id"]==ids["stagings"][stage_key]["id"])
        self.assertEqual(public_staging["venue_space"],family.VENUE)
        self.assertIn("/trieste/teatro-lirico-giuseppe-verdi/",public_staging["url"])
        result=verified_venue(family.SOURCE,rows,ids)
        self.assertEqual(result[:2],("Trieste","Teatro Lirico Giuseppe Verdi"))
        public_events=[x for x in public["performances"]
                       if x["staging_id"]==ids["stagings"][stage_key]["id"]]
        self.assertEqual(len(public_events),13)
        self.assertTrue(all(x.get("venue_space")==family.VENUE
                            for x in public_events))
        replay=promote(after,ids,{"evidence":[detail]},candidates,urls,today=date(2026,12,7))
        self.assertEqual(replay[-1]["new_recite"],0)
