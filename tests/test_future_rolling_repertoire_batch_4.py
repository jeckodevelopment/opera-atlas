"""New works and authors through the configured municipal and rolling collectors."""
import json
import unittest
from datetime import date
from scripts.discover_season_indexes import CONFIG, extract
from scripts.rollover_season_indexes import next_index
from scripts.collect_candidate_details import parse_known_opera_detail
from opera_atlas.camogli_opera import INDEX as CAMOGLI
from tests.test_explicit_future_season_details import fixture_collect
from tests import (test_six_future_successors as municipal,
    test_marche_future_seasons as marche,test_ferrara_future_seasons as ferrara,
    test_macerata_rolling_festival as macerata,test_savona_opera_giocosa_parser as savona,
    test_livorno_future_source as livorno,test_asti_alfieri_rolling as asti)
from opera_atlas.savona_opera_giocosa_parser import URL as SAVONA

TITLE="La città di vetro"
AUTHOR="Elena Bianchi"

class FurtherMunicipalAndRolling(unittest.TestCase):
    def assert_collected(self,key,url,html,days):
        document,health=fixture_collect(key,url,html)
        self.assertEqual(health[0]["outcome"],"facts_found",health)
        rows=document["evidence"][0]["event_facts"]
        self.assertEqual([x["date"] for x in rows],days)
        self.assertTrue(all(x["event_title"].casefold()==TITLE.casefold() and x["composer"]==AUTHOR for x in rows),rows)
        self.assertTrue(all(x.get("starts_at") for x in rows))

    def test_four_municipal_season_routes_new_repertoire(self):
        config={x["key"]:x for x in json.loads(CONFIG.read_text())["sources"]}
        for key,(year,city,venue) in municipal.CASES.items():
            if key.startswith(("chieti","lecce")):continue
            with self.subTest(key=key):
                url=next_index(config[key],today=date(2027,1,1),allow_early=True)
                marker=year.replace("2028","2029").replace("2027","2028") if "/" not in year or year.startswith("20") else "28/29"
                html=(municipal.programme(marker,city,venue)
                      .replace("Macbeth di Giuseppe Verdi",TITLE+" di "+AUTHOR)
                      .replace("novembre 2027","novembre 2028"))
                self.assertEqual(extract(key,url,html,1),[url])
                self.assert_collected(key,url,html,["2028-11-20"])

    def test_chieti_future_search_and_new_work(self):
        key="chieti-marrucino-season-2027"
        config={x["key"]:x for x in json.loads(CONFIG.read_text())["sources"]}
        index=next_index(config[key],today=date(2027,1,1),allow_early=True)
        urls=extract(key,index,municipal.search_results(key).replace("2027","2028"),1)
        self.assertEqual(len(urls),1)
        html=f"<h1>Stagione lirica 2028 a Chieti - Teatro Marrucino</h1><p>{TITLE} di {AUTHOR}, 20 novembre 2028 ore 20:00</p>"
        self.assert_collected(key,urls[0],html,["2028-11-20"])

    def test_jesi_ancona_variable_recite_counts_and_distinct_work_blocks(self):
        for key,(url,venue,_) in marche.CASES.items():
            with self.subTest(key=key):
                url=url.replace("2027","2028")
                head=f"<h1>Stagione lirica 2028</h1><h2>{venue}</h2>"
                first="<p>lunedì 2 ottobre, ore 20:00</p>"
                work=f"<h3>{TITLE}</h3><p>musica di {AUTHOR}</p>"
                html=head+first+work
                self.assertEqual(extract(key,url,html,1),[url])
                self.assert_collected(key,url,html,["2028-10-02"])
                extra="<p>martedì 3 ottobre, ore 20:00</p><p>mercoledì 4 ottobre, ore 20:00</p><p>giovedì 5 ottobre, ore 20:00</p>"
                rows=parse_known_opera_detail(key,url,html+extra+"<h3>Un nuovo viaggio</h3><p>musica di Mario Rossi</p>",{})
                self.assertEqual([(r["event_title"],r["date"]) for r in rows],
                    [(TITLE,"2028-10-02"),("Un nuovo viaggio","2028-10-03"),
                     ("Un nuovo viaggio","2028-10-04"),("Un nuovo viaggio","2028-10-05")])
                self.assertEqual(len(parse_known_opera_detail(key,url,html+"<h3>Senza date</h3><p>musica di Mario Rossi</p>",{})),1)

    def test_ferrara_new_credit_and_explicit_dates(self):
        url=ferrara.URL.replace("2027-2028","2028-2029")
        html=(ferrara.page(year="2028/2029",heading=TITLE+" - "+AUTHOR)
              .replace("Giuseppe Verdi",AUTHOR).replace("Novembre 2027","Novembre 2028"))
        self.assertEqual(extract(ferrara.KEY,url,html,1),[url])
        self.assert_collected(ferrara.KEY,url,html,["2028-11-27","2028-11-29"])

    def test_macerata_future_edition_new_title_author(self):
        key="macerata-festival-rolling"
        url=macerata.NEW.replace("nuova-opera","citta-di-vetro")
        listing=macerata.index_page(2028).replace("nuova-opera","citta-di-vetro").replace("NUOVA OPERA",TITLE)
        self.assertIn(url,extract(key,macerata.INDEX_NEXT,listing,1))
        html=macerata.page(year=2028,rows=("Domenica 16 Luglio H 21:00",),composer=AUTHOR,title=TITLE)
        self.assert_collected(key,url,html,["2028-07-16"])

    def test_savona_new_work_in_evergreen_programme(self):
        key="savona-giocosa-rolling-opera"
        html=f"<h2>Stagione lirica autunnale 2028</h2><p>Opera 23 Ottobre - ore 20:00 Teatro Chiabrera Savona {TITLE} di {AUTHOR}</p>"
        self.assertEqual(extract(key,SAVONA,html,1),[SAVONA])
        self.assert_collected(key,SAVONA,html,["2028-10-23"])

    def test_livorno_new_work_on_dated_ticket(self):
        key="goldoni-livorno-rolling-lirica"
        url=livorno.D1.replace("nuova-traviata","citta-di-vetro")
        self.assertIn(url,extract(key,livorno.INDEX,livorno.listing().replace("nuova-traviata","citta-di-vetro"),1))
        self.assert_collected(key,url,livorno.detail(title=TITLE,composer=AUTHOR),["2028-04-18"])

    def test_asti_new_work_on_mixed_calendar(self):
        key=asti.KEY
        url=asti.AIDA.replace("/aida/","/citta-di-vetro/")
        self.assertIn(url,extract(key,asti.INDEX,f'<a href="{url}">{TITLE}</a>',1))
        html=asti.detail(2028).replace("Aida",TITLE).replace("Giuseppe Verdi",AUTHOR)
        self.assert_collected(key,url,html,["2028-02-06"])

    def test_camogli_new_work_and_credit(self):
        key="camogli-spazio-musica-rolling"
        url="https://www.teatrosocialecamogli.it/evento/citta-di-vetro/"
        self.assertIn(url,extract(key,CAMOGLI,f'<h1>Spazio Musica</h1><a href="{url}">{TITLE}</a>',1))
        html=f'<h1>{AUTHOR} Opera “{TITLE}”</h1><p>Scheda Evento</p><p>Data domenica, 27 Agosto 2028</p><p>Ora 20:00</p><p>Categoria</p><p>Sede Teatro Sociale di Camogli</p>'
        self.assert_collected(key,url,html,["2028-08-27"])
