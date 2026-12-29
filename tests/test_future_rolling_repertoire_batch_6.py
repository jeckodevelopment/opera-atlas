"""Major national stages: unseen repertoire and real future schedule dispatch."""
import json
import unittest
from scripts.discover_season_indexes import CONFIG, extract
from scripts.collect_candidate_details import parse_source_credited_opera_detail
from tests.test_explicit_future_season_details import fixture_collect
from tests import (test_bologna_opera_source as bologna,
                   test_donizetti_credited_detail as donizetti,
                   test_donizetti_future_source as donizetti_index,
                   test_brescia_official_details as brescia,
                   test_brescia_empty_calendar as brescia_index,
                   test_modena_theatre_fallback as modena,
                   test_regional_credited_unknown_work_evidence as pisa)

TITLE="La città di vetro"
AUTHOR="Elena Bianchi"

class MajorStagesFutureRepertoire(unittest.TestCase):
    def assert_collected(self,key,url,html,days):
        document,health=fixture_collect(key,url,html)
        self.assertEqual(health[0]["outcome"],"facts_found",health)
        rows=document["evidence"][0]["event_facts"]
        self.assertEqual([x["date"] for x in rows],days)
        self.assertTrue(all(x["event_title"].casefold()==TITLE.casefold() and x["composer"]==AUTHOR for x in rows),rows)
        self.assertTrue(all(x.get("starts_at") for x in rows))

    def test_arena_unknown_work_has_first_party_credit_venue_and_dates(self):
        key="arena-festival-2027"
        url="https://www.arena.it/arena-opera-festival/citta-di-vetro/"
        self.assertIn(url,extract(key,"https://www.arena.it/arena-opera-festival/spettacoli/",f'<a href="{url}">{TITLE}</a>',1))
        html=(f"<h1>{TITLE}</h1><p>Opera lirica</p><p>Musica di {AUTHOR}</p><p>Arena di Verona</p>"
              "<h2>Prossimi spettacoli</h2><p>03 agosto 2028</p><p>ore 21:15</p>")
        self.assert_collected(key,url,html,["2028-08-03"])
        for bad in (html.replace("Opera lirica","Balletto"),html.replace(AUTHOR,""),html.replace("Arena di Verona","Altro teatro")):
            with self.assertRaises(ValueError):parse_source_credited_opera_detail(key,url,bad)

    def test_parma_new_work_and_dated_ticket(self):
        key="parma-opera-2027"
        url="https://teatroregioparma.it/spettacolo/citta-di-vetro/"
        src=next(x for x in json.loads(CONFIG.read_text())["sources"] if x["key"]==key)
        listing=f'<h1>Opera</h1><a href="{url}">Opera</a>'
        self.assertIn(url,extract(key,src["url"],listing,1))
        html=(f"<h1>{TITLE}</h1><p>{AUTHOR}</p><ul><li>3 mar 2028</li></ul>"
              f"<h2>Spettacolo</h2><p>Musica {AUTHOR}</p><p>Melodramma in tre atti</p>"
              "<p>Teatro Regio di Parma</p><article><p>ven 3 mar</p><p>20:00</p><p>TURNO A</p></article><h2>Cast</h2>")
        self.assert_collected(key,url,html,["2028-03-03"])

    def test_palermo_unknown_work_and_next_season(self):
        key="massimo-season-2026-27"
        url="https://www.teatromassimo.it/event/citta-di-vetro/"
        src=next(x for x in json.loads(CONFIG.read_text())["sources"] if x["key"]==key)
        listing=f'<h2>CALENDARIO OPERE E BALLETTI 2027-28</h2><a href="{url}">Opera</a>'
        self.assertIn(url,extract(key,src["url"],listing,1))
        html=(f"<section>Date <p>3 Marzo</p><p>20:00</p><p>Turno Prime</p></section>"
              f"<h2>Lo spettacolo</h2><p>3 marzo 2028 | Sala Grande</p><h1>{TITLE}</h1>"
              f"<p>Musiche di {AUTHOR}</p><p>Opera lirica</p>")
        self.assert_collected(key,url,html,["2028-03-03"])

    def test_donizetti_future_edition_not_limited_to_old_slugs(self):
        key="donizetti-opera-2027"
        url="https://www.donizettiopera.org/it/evento/la-citta-di-vetro/"
        self.assertIn(url,extract(key,donizetti_index.FUTURE,donizetti_index.page(2028).replace("nuova-opera-0","la-citta-di-vetro"),1))
        html=donizetti.page(composer=AUTHOR).replace(donizetti.TITLE,TITLE).replace("2026","2028")
        self.assert_collected(key,url,html,["2028-11-15","2028-11-20","2028-11-28"])
        with self.assertRaises(ValueError):parse_source_credited_opera_detail(key,url,html.replace("2028","2026"))

    def test_bologna_current_and_future_calendar_both_accept_unknown_repertoire(self):
        for key in (bologna.CURRENT,bologna.KEY):
            with self.subTest(key=key):
                src=next(x for x in json.loads(CONFIG.read_text())["sources"] if x["key"]==key)
                url=bologna.BASE+"evento/opera/citta-di-vetro-2028/"
                self.assertIn(url,extract(key,src["url"],f'<a href="{url}">Opera</a>',1))
                self.assert_collected(key,url,bologna.fixture(title=TITLE,composer=AUTHOR,
                    dates=(("3 Mar 2028","20:00"),)),["2028-03-03"])

    def test_brescia_unknown_title_credit_and_future_tickets(self):
        key="teatro-grande-opera-2026"
        url="https://teatrogrande.it/it/stagioni/2028/citta-di-vetro"
        card=brescia_index.card("opera").replace("/it/stagioni/2026/example","/it/stagioni/2028/citta-di-vetro")
        self.assertIn(url,extract(key,brescia_index.URL,card,1))
        html=(brescia.fixture(title=TITLE,composer=AUTHOR).replace("giovedì 26 novembre 2026","venerdì 3 marzo 2028")
              .replace("sabato 28 novembre 2026","domenica 5 marzo 2028").replace("L italiana in Algeri",TITLE))
        self.assert_collected(key,url,html,["2028-03-03","2028-03-05"])

    def test_modena_theatre_unknown_credit_and_source_year(self):
        key=modena.KEY
        url="https://www.teatrocomunalemodena.it/spettacolo/elena-bianchi-citta-di-vetro/"
        self.assertIn(url,extract(key,modena.SEASON,f'<a href="{url}">Opera</a>',1))
        html=(modena.HTML.replace("Giuseppe Verdi – Macbeth",AUTHOR+" – "+TITLE)
              .replace("venerdì 30 Ottobre 2026","venerdì 3 Marzo 2028")
              .replace("domenica 1 Novembre 2026","domenica 5 Marzo 2028"))
        self.assert_collected(key,url,html,["2028-03-03","2028-03-05"])
