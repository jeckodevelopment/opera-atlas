"""New repertoire, source-derived credits and future dates in active rolling dispatchers."""
import unittest
from scripts.discover_season_indexes import extract, eligible
from scripts.collect_candidate_details import (
    parse_known_opera_detail, parse_source_credited_opera_detail,
)
from opera_atlas.rete_lirica_marche import INDEX_URL, ROLLING_KEYS
from opera_atlas.matera_camu_rolling import SOURCES as CAMU_MATERA
from opera_atlas.arezzo_luni_rolling import SOURCES as AREZZO_LUNI
import test_matera_camu_rolling as matera
import test_arezzo_luni_rolling as local
import test_verona_rolling_opera as verona
import test_ravenna_rolling_opera as ravenna
import test_sassari_dynamic_archive as sassari

TITLE="La città di vetro"
AUTHOR="Elena Bianchi"

class RollingRepertoireBatch(unittest.TestCase):
    def assert_facts(self, rows, dates):
        self.assertEqual([x["date"] for x in rows],dates)
        self.assertTrue(all(x["event_title"]==TITLE and x["composer"]==AUTHOR for x in rows))
        self.assertTrue(all(x["starts_at"] for x in rows))

    def test_marche_all_three_new_repertoire_and_distinct_dates(self):
        url=INDEX_URL+"citta-di-vetro/"
        index='<a href="/citta-di-vetro/">Maggiori dettagli</a>'
        html=f"<h1>{TITLE}</h1><p>di {AUTHOR}</p>"
        for n,(city,venue) in enumerate(ROLLING_KEYS.values(),1):
            html+=f"<p>{city}</p><p>{venue}</p><p>recita {n}/3/2028 ore 20.30</p>"
        html+="<h2>Cast</h2><p>Dramma lirico</p>"
        for n,(key,(city,venue)) in enumerate(ROLLING_KEYS.items(),1):
            with self.subTest(key=key):
                self.assertEqual(extract(key,INDEX_URL,index,1),[url])
                self.assertTrue(eligible(key,url))
                rows=parse_known_opera_detail(key,url,html,{})
                self.assert_facts(rows,[f"2028-03-0{n}"])
                self.assertEqual(rows[0]["venue"],venue)

    def test_arezzo_and_matera_new_structured_event(self):
        for key in ("arezzo-camu-rolling-opera","matera-guerrieri-rolling-opera"):
            url,venue,*_=CAMU_MATERA[key]
            with self.subTest(key=key):
                event=matera.MateraCamuTests().event(key)
                event.update(name=TITLE,description=f"Opera lirica. Musica di {AUTHOR}.",
                             startDate="2028-03-02T20:30:00+01:00",endDate="2028-03-02T22:30:00+01:00")
                link=event["url"]
                marker=('<title>Casa della Musica</title><ul class="tribe-events-calendar-list">'
                        if key.startswith("arezzo") else "Cineteatro Comunale G. Guerrieri<h3>Prossimi eventi</h3>")
                self.assertEqual(extract(key,url,marker+f'<a href="{link}">Evento</a>',1),[link])
                rows=parse_known_opera_detail(key,link,matera.page(event),{})
                self.assert_facts(rows,["2028-03-02"])
                self.assertEqual(rows[0]["venue"],venue)

    def test_petrarca_and_luni_new_structured_event(self):
        for key,(index,venue,*_) in AREZZO_LUNI.items():
            with self.subTest(key=key):
                luni=key.startswith("luni-")
                url=("https://www.comune.luni.sp.it/it-it/vivere-il-comune/eventi/citta-di-vetro-129051-1-"+"a"*32
                     if luni else "https://www.fondazioneguidodarezzo.com/evento/citta-di-vetro/2028-03-02/")
                desc=(f"Alle ore 21:00, {venue}. Opera lirica di {AUTHOR}." if luni else f"Opera lirica di {AUTHOR}.")
                event={"@type":"Event","name":TITLE,"url":url,"location":{"name":venue},
                       "description":desc,"startDate":"2028-03-02T00:00:00" if luni else "2028-03-02T20:30:00+01:00"}
                html=local.page(event)
                self.assertEqual(extract(key,index,html,1),[url])
                rows=parse_known_opera_detail(key,url,html,{})
                self.assert_facts(rows,["2028-03-02"])
                self.assertEqual(rows[0]["venue"],venue)

    def test_verona_new_credit_and_future_production(self):
        key="filarmonico-verona-rolling-opera"
        url=verona.EVENT.replace("nuova-opera","citta-di-vetro")
        listing=verona.index_html().replace("nuova-opera","citta-di-vetro").replace("Nuova opera",TITLE)
        self.assertEqual(extract(key,verona.INDEX,listing,1),[url])
        self.assert_facts(parse_source_credited_opera_detail(key,url,verona.detail(title=TITLE,composer=AUTHOR)),
                         ["2028-01-16","2028-01-19","2028-01-21","2028-01-23"])

    def test_ravenna_unknown_opera_and_credit_next_year(self):
        key="ravenna-cherubini-rolling-opera"
        url=ravenna.EVENT.replace("nuova-traviata","citta-di-vetro")
        listing=ravenna.listing().replace("nuova-traviata","citta-di-vetro").replace("La traviata",TITLE).replace("2027","2028")
        self.assertIn(url,extract(key,ravenna.INDEX,listing,1))
        html=ravenna.page(title=TITLE,composer=AUTHOR,dates=("venerdì 3 marzo 2028 alle 20:00","domenica 5 marzo 2028 alle 15:30"))
        self.assert_facts(parse_source_credited_opera_detail(key,url,html),
                         ["2028-03-03","2028-03-05"])

    def test_sassari_unknown_opera_numeric_id_and_future_year(self):
        key="sassari-de-carolis-rolling-opera"
        url=sassari.HOST+"/opera-lirica.aspx?id=98765"
        listing=sassari.index().replace("id=401","id=98765").replace("La traviata",TITLE).replace("2027","2028")
        self.assertIn(url,extract(key,sassari.INDEX,listing,1))
        html=sassari.page(title=TITLE,composer=AUTHOR,year=2028,times="15 DICEMBRE 20:30 / 17 DICEMBRE 16:30").replace("Venerdì 11 e domenica 13 dicembre","Venerdì 15 e domenica 17 dicembre")
        self.assert_facts(parse_source_credited_opera_detail(key,url,html),
                         ["2028-12-15","2028-12-17"])
