"""Verify unknown repertory in active national and festival acquisition routes."""
import json
import unittest
from scripts.discover_season_indexes import CONFIG, extract, _probe_future_season
from scripts.collect_candidate_details import parse_source_credited_opera_detail
from opera_atlas.controlled_fetch import FetchResult
from opera_atlas.taormina_multi_source import SOURCES
from opera_atlas.regio_rolling_opera import INDEX as REGIO_INDEX
from tests.test_explicit_future_season_details import fixture_collect
from tests import (test_taormina_multi_source as taormina,
                   test_novara_rolling_opera as novara,
                   test_petruzzelli_recovered_evidence as petruzzelli,
                   test_petruzzelli_future_rollover as petruzzelli_index)

TITLE="La città di vetro"
AUTHOR="Elena Bianchi"

class FurtherRollingRepertoire(unittest.TestCase):
    def assert_collected(self,key,url,html,days):
        doc,health=fixture_collect(key,url,html)
        self.assertEqual(health[0]["outcome"],"facts_found",health)
        rows=doc["evidence"][0]["event_facts"]
        self.assertEqual([x["date"] for x in rows],days)
        self.assertTrue(all(x["event_title"]==TITLE and x["composer"]==AUTHOR for x in rows),rows)
        self.assertTrue(all(x.get("starts_at") for x in rows))

    def test_taormina_all_three_organizers_new_work(self):
        for key,url in (
            ("taormina-fondazione-rolling-opera","https://www.fondazione-taormina.it/eventi/11111111-2222-4333-8444-555555555555"),
            ("taormina-opera-festival-rolling","https://www.taorminaoperafestival.org/la-citta-di-vetro-2028/"),
            ("taormina-arte-rolling-opera","https://festivaltaorminarte.it/evento/la-citta-di-vetro/")):
            with self.subTest(key=key):
                self.assertEqual(extract(key,SOURCES[key][0],f'<a href="{url}">{TITLE}</a>',1),[url])
                self.assert_collected(key,url,taormina.event(title=TITLE,credit="di "+AUTHOR,
                                            when="8 agosto 2028 ore 21:15"),["2028-08-08"])

    def test_novara_new_title_credit_and_2028_slug(self):
        key="coccia-novara-rolling-opera"
        url=novara.NEW.replace("stagione-27-don-pasquale","stagione-28-citta-di-vetro")
        listing=novara.listing().replace("stagione-27","stagione-28").replace("don-pasquale","citta-di-vetro").replace("DON PASQUALE",TITLE)
        self.assertIn(url,extract(key,novara.INDEX,listing,1))
        html=novara.page(title=TITLE,composer=AUTHOR,
                         dates=(("Venerdì 28 gennaio 2028","20:30"),),
                         breadcrumb="Home / Spettacoli / Opera / "+TITLE)
        self.assert_collected(key,url,html,["2028-01-28"])

    def test_regio_torino_new_opera_with_source_timestamps(self):
        key="regio-torino-rolling-opera"
        url="https://www.teatroregio.torino.it/opera-e-balletto-2027-2028/la-citta-di-vetro"
        self.assertIn(url,extract(key,REGIO_INDEX,f'<a href="{url}">{TITLE}</a>',1))
        html=(f"<h1>{TITLE}</h1><p>Opera lirica</p><p>Musica di {AUTHOR}</p>"
              "<p>Teatro Regio di Torino</p><h2>Calendario rappresentazioni</h2>"
              "<article><time>2028-03-03 20:00:00 Europe/Rome</time></article>"
              "<h2>Personaggi e interpreti</h2>")
        self.assert_collected(key,url,html,["2028-03-03"])

    def test_roma_new_opera_and_explicit_next_season(self):
        key="opera-roma-season-2026-27"
        url="https://www.operaroma.it/spettacoli/la-citta-di-vetro/"
        self.assertIn(url,extract(key,"https://www.operaroma.it/genre/opera/",f'<a href="{url}">{TITLE}</a>',1))
        html=(f"<p>Stagione 2027/2028</p><h1>{TITLE}</h1><p>Musica di {AUTHOR}</p>"
              "<p>Direttore Altro Musicista</p><h3>Dove</h3><h3>Teatro Costanzi</h3>"
              "<h3>Le date</h3><p>venerdì 3 Mar ORE 20:00</p>")
        self.assert_collected(key,url,html,["2028-03-03"])

    def test_petruzzelli_new_credit_with_future_ob_label_and_sparse_index(self):
        key="petruzzelli-opera-2027"
        url="https://www.fondazionepetruzzelli.it/eventi/la-citta-di-vetro-2028/"
        html=(petruzzelli.page(credit=AUTHOR).replace("La Bohème",TITLE)
              .replace("2027","2028").replace("venerdì 17","domenica 17"))
        self.assert_collected(key,url,html,["2028-12-17"])
        config=json.loads(CONFIG.read_text())
        source=next(x for x in config["sources"] if x["key"]==key)
        target=petruzzelli_index.NEXT
        def fetch(db,*,source_id,url,network_enabled):
            body=petruzzelli_index.page(2028,[detail_url]) if url==target else html
            return FetchResult(url,body,"a"*64,len(body))
        detail_url=url
        links,health=_probe_future_season(source,None,1,fetch,enabled=True)
        self.assertEqual(links,[url])
        self.assertTrue(health["next_season_partial_index"])
        # A title containing "di" remains the full title; without a
        # neighbouring explicit credit it cannot invent a composer.
        explicit=html.replace(TITLE+" | STAGIONE 2028",TITLE+" di "+AUTHOR+" | STAGIONE 2028")
        explicit=explicit.replace("<p>presenta l’opera "+TITLE+" di "+AUTHOR+" O&B 2028</p>","")
        self.assert_collected(key,url,explicit,["2028-12-17"])
        missing=html.replace("<p>presenta l’opera "+TITLE+" di "+AUTHOR+" O&B 2028</p>","")
        for bad in (missing,html.replace("O&B 2028","O&B 2027"),html.replace("domenica 17","sabato 17")):
            with self.assertRaises(ValueError):
                parse_source_credited_opera_detail(key,url,bad)
