"""Upgrade five year-only proofs to new work and composer scenarios."""
import unittest
from scripts.discover_season_indexes import extract
from tests.test_explicit_future_season_details import fixture_collect
from tests import (test_cagliari_source_connector as cagliari,
                   test_salerno_future_source as salerno,
                   test_haydn_rolling_opera as haydn,
                   test_cosenza_rendano_connector as rendano,
                   test_cosenza_inprimafila_opera as ticket)
TITLE="La città di vetro"
AUTHOR="Elena Bianchi"

class FurtherPartialScenarios(unittest.TestCase):
    def assert_collected(self,key,url,html,days):
        document,health=fixture_collect(key,url,html)
        self.assertEqual(health[0]["outcome"],"facts_found",health)
        rows=document["evidence"][0]["event_facts"]
        self.assertEqual([x["date"] for x in rows],days)
        self.assertTrue(all(x["event_title"].casefold()==TITLE.casefold() and x["composer"]==AUTHOR for x in rows),rows)
        self.assertTrue(all(x.get("starts_at") for x in rows))

    def test_cagliari_unknown_work_own_full_year(self):
        url=cagliari.DETAIL.replace("don-carlos","citta-di-vetro")
        self.assertIn(url,extract(cagliari.KEY,cagliari.INDEX,f'<a href="{url}">{TITLE}</a>',1))
        html=cagliari.html("<p>ore 20:30 ven 03/03/2028 turno</p>",title=TITLE,composer=AUTHOR)
        self.assert_collected(cagliari.KEY,url,html,["2028-03-03"])

    def test_salerno_unknown_work_and_2028_municipal_season(self):
        key="salerno-verdi-rolling-opera"
        url=salerno.OPERA.replace("nuova-traviata-2027","citta-di-vetro-2028")
        # A future programme may open on the same permanent filtered index.
        self.assertIn(url,extract(key,salerno.INDEX,salerno.filtered_page(salerno.card(url,TITLE+" | 2028")),1))
        html=salerno.detail(title=TITLE,year=2028,description="Opera in tre atti di "+AUTHOR+" Libretto di Mario Rossi",
                            rows=(("Venerdì 3 marzo","20.00"),)).replace("Stagione Lirica e di Balletto 2027","Stagione Lirica e di Balletto 2028")
        self.assert_collected(key,url,html,["2028-03-03"])

    def test_haydn_unknown_composer_and_two_physical_venues(self):
        for location in ("Bolzano","Trento"):
            with self.subTest(location=location):
                url=haydn.BOLZANO.replace("la-boheme-5","citta-di-vetro-"+location.lower())
                self.assertIn(url,extract(haydn.KEY,haydn.INDEX,f'<a href="{url}">{TITLE}</a>',1))
                self.assert_collected(haydn.KEY,url,haydn.page(title=TITLE,composer=AUTHOR,when="03.03.2028",location=location),["2028-03-03"])

    def test_rendano_unknown_author_not_in_previous_repertoire(self):
        url=rendano.DETAIL.replace("il-barbiere-di-siviglia-2026","citta-di-vetro-2028")
        self.assertIn(url,extract(rendano.KEY,rendano.INDEX,f'<a href="{url}">{TITLE}</a>',1))
        html=rendano.page(title=TITLE,composer=AUTHOR,when="3 marzo 2028 ore 20:30")
        self.assert_collected(rendano.KEY,url,html,["2028-03-03"])
        from opera_atlas.cosenza_rendano_opera import parse_detail
        with self.assertRaises(ValueError):parse_detail(html.replace("musica di "+AUTHOR,"Regia di "+AUTHOR),url=url)

    def test_inprimafila_unknown_title_and_author(self):
        url=ticket.BARBIERE.replace("barbiere-di-siviglia-cosenza","citta-di-vetro-cosenza")
        self.assertIn(url,extract(ticket.KEY,ticket.INDEX,f'<a href="{url}">{TITLE}</a>',1))
        html=ticket.fixture(TITLE,"Venerdi 3 Marzo 2028 Ore 20.30","di "+AUTHOR,"opera lirica in tre atti")
        self.assert_collected(ticket.KEY,url,html,["2028-03-03"])
