import json
import unittest
from datetime import date
from opera_atlas.puccini_festival_parser import (
    KEY,URL,TICKET_URL,TRITTICO_URL,VENUE,TRITTICO_PARTS,REVIEWED_2027,parse_trittico)
from opera_atlas.programs import program_from_evidence
from scripts.collect_candidate_details import official_local_time
from scripts.discover_season_indexes import eligible,CONFIG
from scripts.publish_catalog_v2 import REGISTRY
from scripts.publish_programs import assemble_programs
from scripts.build_verified_catalog import MANIFEST
from test_puccini_renewed_calendar import ticket

def italian():
    header=("<h1>Programma 2027</h1><p>73ª edizione · 2 luglio – 29 agosto · Torre del Lago</p>"
            "<p>Sei opere pucciniane, un galà di danza e quattro concerti. Inizio opere ore 21.15.</p>"
            "<h2>Le sei opere</h2><p>Dal 9 luglio al 29 agosto 2027</p><a>Tariffe opere e settori →</a>")
    cards=[]
    for title,days in REVIEWED_2027.items():
        components="<p>Il tabarro, Suor Angelica, Gianni Schicchi</p>" if title=="Il Trittico" else ""
        dates="".join("<li>"+str(int(day[-2:]))+" "+("luglio" if day[5:7]=="07" else "agosto")+"</li>" for day in days)
        cards.append("<h3>"+title+"</h3>"+components+"<p>Gran Teatro all’Aperto Giacomo Puccini · ore 21.15</p>"
                     "<p>Acquista i biglietti per data</p>"+dates+"<a>Scopri l’opera e il cast →</a>")
    return header+"".join(cards)+"<h2>Concerti e galà</h2>"

def read(path):return json.loads(path.read_text(encoding="utf-8"))

class PucciniTrittico(unittest.TestCase):
    def test_strict_independent_calendars(self):
        parts,venue,dates=parse_trittico(italian(),ticket(),url=TRITTICO_URL,ticket_url=TICKET_URL)
        self.assertEqual([x["title"] for x in parts],list(TRITTICO_PARTS))
        self.assertEqual(venue,VENUE)
        self.assertEqual(dates,[("2027-07-25","21:15"),("2027-08-29","21:15")])
        self.assertTrue(eligible(KEY,TRITTICO_URL))
        self.assertFalse(eligible(KEY,TRITTICO_URL+"?a=1"))
        for bad in (italian().replace("Gianni Schicchi","Altro titolo"),
                    italian().replace("25 luglio","24 luglio"),
                    italian().replace("ore 21.15","ore 20.00"),
                    italian().replace("Sei opere pucciniane","Sei opere verdiane")):
            with self.assertRaises(ValueError):parse_trittico(bad,ticket(),url=TRITTICO_URL,ticket_url=TICKET_URL)
        with self.assertRaises(ValueError):
            parse_trittico(italian(),ticket().replace("29 agosto</li>","28 agosto</li>"),url=TRITTICO_URL,ticket_url=TICKET_URL)

    def test_two_public_program_performances_not_six_solo_recitals(self):
        parts,venue,dates=parse_trittico(italian(),ticket(),url=TRITTICO_URL,ticket_url=TICKET_URL)
        candidate={"id":"trittico-puccini-test","source_key":KEY,"official_url":TRITTICO_URL,"status":"needs_review"}
        detail={"candidate_id":candidate["id"],"source_key":KEY,"source_url":TRITTICO_URL,
                "status":"needs_program_review","program_heading":" / ".join(p["title"]+" di "+p["composer"] for p in parts),
                "program_heading_source_url":TRITTICO_URL,"program_components":parts,
                "event_facts":[{"event_title":p["title"],"composer":p["composer"],"venue":venue,
                               "date":day,"starts_at":official_local_time(day,clock)}
                               for day,clock in dates for p in parts]}
        registry=read(REGISTRY)
        manifest=read(MANIFEST)
        result=assemble_programs({"candidates":[candidate]},{"evidence":[detail]},registry,manifest,read(CONFIG))
        program=next(p for p in result["programs"] if p["source_url"]==TRITTICO_URL)
        self.assertEqual(len(program["components"]),3)
        self.assertEqual(len({p["work_id"] for p in program["components"]}),3)
        self.assertTrue(all(p["work_id"] for p in program["components"]))
        self.assertEqual(len(program["performances"]),2)
        self.assertEqual([p["local_date"] for p in program["performances"]],[d for d,_ in dates])
        from scripts.auto_catalogue import promote
        _,_,_,report=promote(manifest,registry,{"evidence":[detail]},{"candidates":[candidate]},[],today=date(2026,12,7))
        self.assertEqual(report["new_recite"],0)
