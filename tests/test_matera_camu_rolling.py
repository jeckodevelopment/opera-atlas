import json
import unittest
from opera_atlas.matera_camu_rolling import (
    SOURCES, NotOpera, eligible_detail, extract_index, parse_detail)
from scripts.discover_season_indexes import validate_config

def page(event):
    return '<script type="application/ld+json">' + json.dumps(
        {"@graph": [event]}) + '</script>'

class MateraCamuTests(unittest.TestCase):
    def event(self, key):
        url = ("https://www.fondazioneguidodarezzo.com/evento/nuova-opera/"
               if key.startswith("arezzo") else
               "https://www.basilicataturistica.it/eventi-in-basilicata/nuova-opera/")
        return {"@type":"Event", "url":url, "name":"Nuova opera",
                "description":"Opera lirica. Musica di Maria Rossi.",
                "location":{"name":SOURCES[key][1]},
                "startDate":"2027-03-02T20:30:00+01:00",
                "endDate":"2027-03-02T22:30:00+01:00"}

    def test_official_guerrieri_calendar_fallback(self):
        from opera_atlas.matera_camu_rolling import (
            GUERRIERI_CALENDAR, guerrieri_calendar_links, guerrieri_detail_url)
        url="https://cineteatroguerrieri.it/?p=123"
        html=("<h1>EVENTI TEATRALI IN PROGRAMMAZIONE</h1>"
              "<p>Piazza Vittorio Veneto 23, Matera</p>"
              '<a href="'+url+'">Opera</a>'
              '<a href="https://example.org/?p=123">Other</a>')
        self.assertEqual(guerrieri_calendar_links(html,GUERRIERI_CALENDAR),[url])
        self.assertEqual(guerrieri_calendar_links(
            html.split("<a")[0],GUERRIERI_CALENDAR),[])
        for bad in ("http://cineteatroguerrieri.it/?p=123",
                    "https://cineteatroguerrieri.it/?page_id=763",
                    "https://cineteatroguerrieri.it.evil.org/?p=123"):
            self.assertFalse(guerrieri_detail_url(bad))
        with self.assertRaises(ValueError):
            guerrieri_calendar_links("<h1>Access denied</h1>",GUERRIERI_CALENDAR)
        with self.assertRaises(ValueError):
            guerrieri_calendar_links(html,"https://example.org/")
        key="matera-guerrieri-rolling-opera"
        event={**self.event(key),"url":url}
        self.assertEqual(parse_detail(page(event),key=key,url=url)[-2:],
                         ("2027-03-02","20:30"))

    def test_new_titles_and_venue_scope(self):
        for key in ("arezzo-camu-rolling-opera","matera-guerrieri-rolling-opera"):
            e=self.event(key)
            self.assertTrue(eligible_detail(key,e["url"]))
            self.assertEqual(parse_detail(page(e),key=key,url=e["url"])[1:],
                             ("Maria Rossi",SOURCES[key][1],"2027-03-02","20:30"))
            for changes in ({"location":{"name":"Altro teatro"}},
                            {"description":"Concerto. Musica di Maria Rossi."},
                            {"description":"Opera lirica per le scuole. Musica di Maria Rossi."},
                            {"description":"Opera lirica senza compositore."},
                            {"endDate":"2027-03-04T22:30:00+01:00"},
                            {"eventStatus":"EventCancelled"}):
                with self.assertRaises(NotOpera):
                    parse_detail(page({**e,**changes}),key=key,url=e["url"])

    def test_index_and_host_validation(self):
        for key in ("arezzo-camu-rolling-opera","matera-guerrieri-rolling-opera"):
            info=SOURCES[key]
            e=self.event(key)
            marker=('<title>Casa della Musica</title><ul class="tribe-events-calendar-list">'
                    if key.startswith("arezzo") else
                    "Cineteatro Comunale G. Guerrieri<h3>Prossimi eventi</h3>")
            html=marker+'<a href="'+e["url"]+'">Evento</a>'
            self.assertEqual(extract_index(html,key=key,url=info[0]),[e["url"]])
            self.assertFalse(eligible_detail(key,e["url"].replace(".com/",".example/").replace(".it/",".example/")))
            with self.assertRaises(ValueError):
                extract_index("Access denied",key=key,url=info[0])
        with open("data/season-index-config.json") as f:
            validate_config(json.load(f))
