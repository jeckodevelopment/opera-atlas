import unittest
from opera_atlas.puccini_festival_parser import (
    KEY, URL, TICKET_URL, TRITTICO_URL, parse_program, REVIEWED_2027,
)
from scripts.discover_season_indexes import extract, eligible
from scripts.collect_candidate_details import parse_known_opera_detail
from scripts.publish_catalog_v2 import REGISTRY
import json

def modern():
    head=("<h1>2027 Programme</h1><p>73rd edition</p><p>Operas begin at 9.15 pm.</p>"
          "<h2>The six operas</h2><p>Giacomo Puccini Open-Air Theatre</p>")
    cards=[]
    for title,days in REVIEWED_2027.items():
        components="<p>Il tabarro, Suor Angelica, Gianni Schicchi</p>" if title=="Il Trittico" else ""
        dates="".join("<li>"+str(int(day[-2:]))+" "+("July" if day[5:7]=="07" else "August")+"</li>" for day in days)
        cards.append("<h3>"+title+"</h3>"+components+"<p>Giacomo Puccini Open-Air Theatre · 9.15 pm</p>"
                     "<p>Book tickets by date</p>"+dates+"<a>Explore the opera and cast →</a>")
    return head+"".join(cards)+"<h2>Concerts and galas</h2>"

def ticket():
    head=("<h1>Biglietteria</h1><p>73° Festival Puccini 2027</p><h2>Opere</h2>"
          "<p>Dal 9 luglio al 29 agosto 2027 · Ore 21.15 · Gran Teatro all’Aperto Giacomo Puccini</p>")
    cards=[]
    for title,days in REVIEWED_2027.items():
        components="<p>Il tabarro, Suor Angelica, Gianni Schicchi</p>" if title=="Il Trittico" else ""
        dates="".join("<li>"+str(int(day[-2:]))+" "+("luglio" if day[5:7]=="07" else "agosto")+"</li>" for day in days)
        cards.append("<h3>"+title+"</h3>"+components+dates)
    return head+"".join(cards)+"<h3>Pianta del teatro</h3>"

class RenewedPucciniCalendar(unittest.TestCase):
    def test_modern_calendar_and_distinct_ticket_candidate(self):
        self.assertEqual(len(parse_program(modern(),url=URL)),15)
        self.assertEqual(set(extract(KEY,URL,modern(),1)),{URL,TICKET_URL,TRITTICO_URL})
        self.assertTrue(eligible(KEY,TICKET_URL))
        self.assertFalse(eligible(KEY,TICKET_URL+"?tracking=1"))
        rows=parse_program(ticket(),url=TICKET_URL)
        self.assertEqual([(x[0],x[-2],x[-1]) for x in rows],
                         [("La rondine","2027-07-09","21:15"),("La rondine","2027-08-22","21:15")])
        facts=parse_known_opera_detail(KEY,TICKET_URL,ticket(),json.loads(REGISTRY.read_text()))
        self.assertEqual(len(facts),2)
        self.assertEqual({x["composer"] for x in facts},{"Giacomo Puccini"})
    def test_partial_or_disagreeing_calendars_fail_closed(self):
        for html,url in ((modern().replace("22 August","17 July"),URL),
                         (modern().replace("Gianni Schicchi","Altro titolo"),URL),
                         (ticket().replace("22 agosto","17 luglio"),TICKET_URL),
                         (ticket().replace("Festival Puccini 2027","Festival Puccini 2028"),TICKET_URL),
                         (ticket().replace("Ore 21.15","Ore 20.00"),TICKET_URL)):
            with self.assertRaises(ValueError):parse_program(html,url=url)
