import json
import unittest
from opera_atlas.arezzo_luni_rolling import SOURCES, extract_index, parse_detail, eligible_detail
from scripts.discover_season_indexes import validate_config

def page(*events):
    return '<script type="application/ld+json">'+json.dumps({"@graph":events})+'</script>'

class LocalRollingTests(unittest.TestCase):
    def test_luni_explicit_empty_calendar_is_valid(self):
        key="luni-anfiteatro-rolling-opera"
        html='<meta name="description" content="Eventi Citt&#224; di Luni">'+page()+'<div>Nessun evento in programma</div>'
        self.assertEqual(extract_index(html,key=key,url=SOURCES[key][0]),[])
        with self.assertRaises(ValueError):
            extract_index(page(),key=key,url=SOURCES[key][0])

    def test_luni_empty_calendar_without_structured_data(self):
        key="luni-anfiteatro-rolling-opera"
        html=("<h1>Eventi</h1><p>Eventi di interesse pubblico in programma nel comune</p>"
              "<div>Nessun evento in programma</div>")
        self.assertEqual(extract_index(html,key=key,url=SOURCES[key][0]),[])
        with self.assertRaises(ValueError):
            extract_index("<div>Nessun evento in programma</div>",key=key,url=SOURCES[key][0])
        with self.assertRaises(ValueError):
            extract_index(html+'<a href="/it-it/vivere-il-comune/eventi/test-123-1-'+'a'*32+'">Evento</a>',
                          key=key,url=SOURCES[key][0])

    def test_petrarca_new_work_and_venue_scope(self):
        key="arezzo-petrarca-rolling-opera"
        index=SOURCES[key][0]
        url="https://www.fondazioneguidodarezzo.com/evento/nuova-opera/2027-02-01/"
        event={"@type":"Event","name":"Nuova opera","url":url,
               "location":{"name":"Teatro Petrarca"},
               "description":"Opera di Maria Rossi","startDate":"2027-02-01T20:30:00+01:00"}
        other={**event,"url":url.replace("nuova-opera","altra"),"location":{"name":"Teatro Mecenate"}}
        self.assertEqual(extract_index(page(event,other),key=key,url=index),[url])
        self.assertEqual(parse_detail(page(event),key=key,url=url)[1:],
                         ("Maria Rossi","Teatro Petrarca","2027-02-01","20:30"))
        with self.assertRaises(ValueError):parse_detail(page(other),key=key,url=other["url"])

    def test_luni_requires_text_clock_and_explicit_credit(self):
        key="luni-anfiteatro-rolling-opera"
        url="https://www.comune.luni.sp.it/it-it/vivere-il-comune/eventi/l-ammalato-129050-1-"+"a"*32
        event={"@type":"Event","url":url,"name":"L’ammalato immaginario",
               "location":{"address":{}}, "startDate":"2026-07-09T00:00:00",
               "description":"Alle ore 21:00, Anfiteatro Romano di Luni. Intermezzo buffo del compositore Leonardo Vinci."}
        self.assertEqual(extract_index(page(event),key=key,url=SOURCES[key][0]),[url])
        self.assertEqual(parse_detail(page(event),key=key,url=url)[-2:],("2026-07-09","21:00"))
        for desc in ("Visita guidata alle ore 21:00 all’Anfiteatro Romano di Luni.",
                     event["description"]+" Evento annullato"):
            with self.assertRaises(ValueError):parse_detail(page({**event,"description":desc}),key=key,url=url)

    def test_only_exact_hosts_and_paths(self):
        for key in SOURCES:
            self.assertFalse(eligible_detail(key,"https://example.org/evento/opera/"))
        with open("data/season-index-config.json") as f:validate_config(json.load(f))
