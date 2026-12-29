"""New works/credits through the active rolling venues, on synthetic 2028 pages."""
import unittest
from opera_atlas.national_rolling_venues import SOURCES
from opera_atlas.milano_lirica import SOURCES as MILANO
from opera_atlas.new_regional_opera import SOURCES as REGIONAL
from scripts.discover_season_indexes import extract
from tests.test_explicit_future_season_details import fixture_collect
from tests import (test_santa_cecilia_opera as santa,
                   test_mantova_sociale_connector as mantova,
                   test_pisa_future_calendar as pisa)

TITLE="La città di vetro"
AUTHOR="Elena Bianchi"

class FurtherLocalRolling(unittest.TestCase):
    def assert_collected(self,key,url,html,days):
        document,health=fixture_collect(key,url,html)
        self.assertEqual(health[0]["outcome"],"facts_found",health)
        rows=document["evidence"][0]["event_facts"]
        self.assertEqual([x["date"] for x in rows],days)
        self.assertTrue(all(x["event_title"].casefold()==TITLE.casefold() and x["composer"]==AUTHOR for x in rows),rows)
        self.assertTrue(all(x.get("starts_at") for x in rows))

    def test_pordenone_udine_fidenza_unknown_work(self):
        for key,url,body in (
            ("pordenone-verdi-rolling","https://teatroverdipordenone.it/spettacolo/citta-di-vetro/",
             f"<h1>{TITLE}</h1><p>{TITLE} di {AUTHOR} direttore Mario Rossi</p><p>Sala Grande</p><p>Acquista il tuo biglietto venerdì 3 marzo 2028 Ore 20:30</p>"),
            ("udine-nuovo-rolling","https://www.teatroudine.it/evento/citta-di-vetro/2028-03-03/",
             f"<h1>{TITLE}</h1><p>{TITLE} 3 marzo 2028 ore 20:30 Opera {TITLE} musica di {AUTHOR} libretto di Mario Rossi Luogo Teatro Nuovo Giovanni da Udine</p>"),
            ("fidenza-magnani-rolling-opera","https://visitfidenza.it/event/citta-di-vetro/",
             f"<h1>“{TITLE}” al Teatro Magnani di Fidenza</h1><div class='tribe_events_cat-opera'>Opera lirica. Musica di {AUTHOR}. Venerdì 3 marzo 2028 Ore 20:30 – Teatro Girolamo Magnani di Fidenza</div>"),
        ):
            with self.subTest(key=key):
                self.assertIn(url,extract(key,SOURCES[key][0],f'<a href="{url}">{TITLE}</a>',1))
                self.assert_collected(key,url,body,["2028-03-03"])
                if key=="fidenza-magnani-rolling-opera":
                    from opera_atlas.new_regional_opera import parse_detail
                    with self.assertRaises(ValueError):
                        parse_detail(key,url,body.replace("Musica di "+AUTHOR,"Regia di "+AUTHOR),{"works":{}})

    def test_pinerolo_taranto_unknown_title_credit_without_registry(self):
        urls=(
            ("pinerolo-incontro-rolling","https://teatro.arteinvitapinerolo.it/eventi/2028-03-03-citta-di-vetro",
             f"<h1>{TITLE}</h1><p>Mettiamoci all’Opera. Opera lirica. {TITLE} di {AUTHOR}.</p><p>Data 3 marzo 2028 Orario Ore 20:45 Luogo Teatro Incontro</p>","Mettiamoci all’Opera"),
            ("taranto-opera-rolling","https://www.tarantoperafestival.it/citta-di-vetro/",
             f"<h1>{TITLE}</h1><p>Opera lirica. {TITLE} di {AUTHOR}.</p><p>Rappresentazioni: 3 marzo 2028 ore 20:30 Teatro Orfeo – Taranto</p>",TITLE),
        )
        for key,url,body,label in urls:
            with self.subTest(key=key):
                self.assertIn(url,extract(key,SOURCES[key][0],f'<a href="{url}">{label}</a>',1))
                self.assert_collected(key,url,body,["2028-03-03"])
                from opera_atlas.national_rolling_venues import parse_detail
                for bad in (body.replace("Opera lirica","Concerto"),body.replace(AUTHOR,""),body.replace("Opera lirica","Opera lirica in riduzione")):
                    with self.assertRaises(ValueError):
                        parse_detail(bad,key=key,url=url,registry={"works":{}})

    def test_milan_pime_and_gaber_full_opera(self):
        for key in ("pime-milano-rolling-opera","lirico-gaber-milano-rolling-opera"):
            with self.subTest(key=key):
                source=MILANO[key]
                index=source["index"].replace("2026-2027","2027-2028")
                url="https://"+source["host"]+source["prefix"]+"citta-di-vetro/"
                self.assertIn(url,extract(key,index,f'<a href="{url}">{TITLE}</a>',1))
                html=f"<h1>{TITLE}</h1><p>Opera lirica. Musica di {AUTHOR}</p><p>3 Marzo 2028 ore 20:30 {source['venue']}</p>"
                self.assert_collected(key,url,html,["2028-03-03"])

    def test_santa_cecilia_new_explicit_work_and_calendar_slot(self):
        from opera_atlas.santa_cecilia_opera import INDEX
        key="roma-santa-cecilia-rolling-opera"
        url=santa.SantaCeciliaTests.url.replace("siegfried-harding","citta-di-vetro")
        html=(f'<h1 class="postTitle">Opera: {TITLE}</h1>'+santa.detail(title=TITLE,composer=AUTHOR)
              .replace("siegfried-harding","citta-di-vetro").replace("20261021","20280303").replace(f"<strong>{AUTHOR}</strong>",f"<strong>Musica di {AUTHOR}</strong>"))
        index='<div class="archiveConcert" id="archiveReplace"><article class="replicaLoop"><h3 class="titolo"><a href="'+url+'">'+TITLE+'</a></h3></article></div>'
        self.assertIn(url,extract(key,INDEX,index,1))
        self.assert_collected(key,url,html,["2028-03-03"])
        from opera_atlas.santa_cecilia_opera import parse_detail,NotOpera
        with self.assertRaises(NotOpera):
            parse_detail(html.replace("<strong>Musica di "+AUTHOR+"</strong>","<p>"+AUTHOR+"</p>"),url=url)
        with self.assertRaises(NotOpera):
            parse_detail(html.replace("in forma scenica","in riduzione"),url=url)

    def test_mantova_new_composer_outside_old_allowlist(self):
        key=mantova.KEY
        url="https://www.teatrosocialemantova.it/it-it/citta-di-vetro.aspx"
        self.assertIn(url,extract(key,mantova.INDEX,f'<a href="{url}">{TITLE}</a>',1))
        html=mantova.fixture(title=TITLE,composer=AUTHOR,time="venerdì 3 marzo 2028 ore 20:30").replace("La Traviata",TITLE)
        self.assert_collected(key,url,html,["2028-03-03"])
        from opera_atlas.mantova_sociale_opera import parse_detail
        with self.assertRaises(ValueError):
            parse_detail(html.replace(TITLE+" di "+AUTHOR,TITLE+" di un autore ignoto"),url=url)

    def test_pisa_new_calendar_identity(self):
        key="pisa-future-calendar"
        url=pisa.EVENT.replace("nuova-traviata","citta-di-vetro")
        self.assertIn(url,extract(key,pisa.INDEX,pisa.index_page().replace("nuova-traviata","citta-di-vetro"),1))
        self.assert_collected(key,url,pisa.detail(title=TITLE,composer=AUTHOR),["2028-03-08"])

    def test_rovereto_both_actual_venues(self):
        for key,venue in (("rovereto-zandonai-rolling-opera","Teatro Zandonai"),("rovereto-rosmini-rolling-opera","Teatro Rosmini")):
            with self.subTest(key=key):
                url="https://www.euritmus.com/pro28_citta_di_vetro/"
                self.assertIn(url,extract(key,REGIONAL[key][0],f'<a href="{url}">{TITLE}</a>',1))
                html=f"<p>venerdì 3 marzo 2028 ore 20.30 {venue} di Rovereto {TITLE} di {AUTHOR} Opera in tre atti INGRESSO</p>"
                self.assert_collected(key,url,html,["2028-03-03"])

    def test_citta_sant_angelo_new_season_card(self):
        key="csa-music-rolling-opera"
        url="https://visitcittasantangelo.it/evento/citta-santangelo-music-festival-2027-2028/"
        self.assertIn(url,extract(key,REGIONAL[key][0],f'<a href="{url}">{TITLE}</a>',1))
        html=(f"<h1>Stagione 2027/2028</h1><p>1 dicembre (2027)</p><p>venerdì 3 marzo // 20:30<br>"
              f"Al Teatro Comunale<br>Opera lirica<br>{TITLE}<br>{AUTHOR}</p>")
        self.assert_collected(key,url,html,["2028-03-03"])
