import json
import unittest

from opera_atlas.new_regional_opera import SOURCES, extract_index, eligible_detail, parse_detail
from scripts.collect_candidate_details import parse_source_credited_opera_detail
from scripts.discover_season_indexes import CONFIG, extract, validate_config
from scripts.source_automation import INDEX_VENUES
from scripts.auto_catalogue import VENUE_BY_SOURCE

ZANDONAI = "rovereto-zandonai-rolling-opera"
ROS = "rovereto-rosmini-rolling-opera"
FIDENTE = "fidenza-magnani-rolling-opera"
CSA = "csa-music-rolling-opera"


class RegionalOperaTests(unittest.TestCase):
    def test_config_and_venue_contract(self):
        config = {s["key"]: s for s in validate_config(json.loads(CONFIG.read_text()))}
        for key, (url, city, venues) in SOURCES.items():
            self.assertEqual(config[key]["url"], url)
            self.assertEqual(VENUE_BY_SOURCE[key], (city, venues[0]))
            self.assertEqual(INDEX_VENUES[key], (city+"|"+venues[0],))
        self.assertEqual(config[FIDENTE]["access_status"], "approved")
        self.assertEqual(config[CSA]["access_status"], "approved")
        self.assertEqual(config[ZANDONAI]["access_status"], "approved")

    def test_index_discovers_new_titles_and_rejects_other_origins(self):
        url = "https://www.euritmus.com/pro27_nuova_opera/"
        html = f'<a href="{url}">Nuova</a><a href="https://other.example/pro27_test/">x</a>'
        self.assertEqual(extract(ZANDONAI, SOURCES[ZANDONAI][0], html, 1), [url])
        self.assertFalse(eligible_detail(ZANDONAI, url+"?x=1"))
        with self.assertRaises(ValueError):
            extract_index(ZANDONAI, html, url="https://other.example/")

    def test_rovereto_credits_dates_and_exclusions(self):
        html = """<p>Venerdì 5 marzo 2027 ore 20.30 Teatro Zandonai di Rovereto
        IL NUOVO TITOLO Opera buffa in due atti libretto di Autore
        musica di Giacomo Puccini INGRESSO A PAGAMENTO</p>
        <p>Domenica 7 marzo 2027 ore 17.00 Teatro Zandonai di Rovereto
        IL NUOVO TITOLO Opera buffa in due atti musica di Giacomo Puccini
        INGRESSO A PAGAMENTO</p>
        <p>SPETTACOLO PER LE SCUOLE Lunedì 8 marzo 2027 ore 10.00
        Teatro Zandonai di Rovereto IL NUOVO TITOLO Opera buffa in due atti
        musica di Giacomo Puccini INGRESSO</p>
        <p>Martedì 9 marzo 2027 ore 20.30 Teatro Rosmini di Rovereto
        ALTRO TITOLO Opera in 3 atti musica di Giuseppe Verdi INGRESSO</p>"""
        url="https://www.euritmus.com/pro27_nuovo/"
        rows=parse_detail(ZANDONAI,url,html,{})
        self.assertEqual([r[3] for r in rows],["2027-03-05","2027-03-07"])
        self.assertEqual(parse_detail(ROS,url,html,{})[0][2],"Teatro Rosmini")
        self.assertEqual(len(parse_source_credited_opera_detail(ZANDONAI,url,html)),2)

    def test_csa_only_staged_opera_and_explicit_season(self):
        html = """<p>Stagione 2026/2027</p><meta content="2026-12-20"><p>Venerdì 21 maggio // 20:00<br>
        Domenica 23 maggio // 18:00<br>Al Teatro Comunale<br>Opera lirica<br>
        Titolo nuovo<br>Wolfgang Amadeus Mozart</p>
        <p>Domenica 14 marzo // 18:00<br>Al Teatro Comunale<br>
        Concerto sinfonico<br>Musiche di Mozart</p>"""
        url="https://visitcittasantangelo.it/evento/citta-santangelo-music-festival-2026-2027/"
        self.assertEqual([r[3:] for r in parse_detail(CSA,url,html,{})],
                         [("2027-05-21","20:00"),("2027-05-23","18:00")])
        with self.assertRaises(ValueError):
            parse_detail(CSA,url,html.replace("Opera lirica","Balletto"),{})

    def test_fidenza_requires_unique_work_and_date(self):
        html = """<h1>“Rigoletto” al Teatro Magnani di Fidenza</h1>
        <div class="tribe_events_cat-opera">Venerdì 18 dicembre 2026
        Ore 20.30 - Teatro Girolamo Magnani di Fidenza</div>"""
        url="https://visitfidenza.it/event/rigoletto-al-teatro-magnani-di-fidenza/"
        registry={"works":{"a":{"title":"Rigoletto","composer":"Giuseppe Verdi"}}}
        self.assertEqual(parse_detail(FIDENTE,url,html,registry)[0][3:],
                         ("2026-12-18","20:30"))
        with self.assertRaises(ValueError):
            parse_detail(FIDENTE,url,html,{"works":{}})
        with self.assertRaises(ValueError):
            parse_detail(FIDENTE,url,html.replace("tribe_events_cat-opera","balletto"),registry)


if __name__ == "__main__":
    unittest.main()


class CsaIndividualEventTests(unittest.TestCase):
    def test_suffixed_event_and_explicit_iso_date(self):
        from opera_atlas.new_regional_opera import extract_index, parse_detail
        key = "csa-music-rolling-opera"
        index = "https://visitcittasantangelo.it/eventi/"
        url = ("https://visitcittasantangelo.it/evento/"
               "citta-santangelo-music-festival-2026-2027-6/")
        self.assertEqual(extract_index(key, f'<a href="{url}">Evento</a>', url=index), [url])
        html = """<span title="2027-05-23">data</span>
        <p>Stagione 2026/2027</p>
        <p>Domenica 23 maggio // 18:00<br>Al Teatro Comunale<br>
        Opera lirica<br>Così fan tutte<br>Wolfgang Amadeus Mozart</p>"""
        self.assertEqual(parse_detail(key, url, html, {})[0][3:], ("2027-05-23", "18:00"))
        with self.assertRaises(ValueError):
            parse_detail(key, url, html.replace("2027-05-23", "2027-05-24"), {})

    def test_season_anchored_by_another_printed_slot(self):
        from opera_atlas.new_regional_opera import parse_csa
        html = """<time datetime="2027-01-31T18:00:00+01:00"></time>
        <p>Stagione 2026/2027</p>
        <p>Domenica 31 gennaio // 18:00<br>Al Teatro Comunale<br>
        Teatro musicale<br>Altro programma</p>
        <p>Venerdì 21 maggio // 20:00<br>Domenica 23 maggio // 18:00<br>
        Al Teatro Comunale<br>Opera lirica<br>Così fan tutte<br>Wolfgang Amadeus Mozart</p>"""
        self.assertEqual([r[3:] for r in parse_csa(html)],
                         [("2027-05-21","20:00"),("2027-05-23","18:00")])
        self.assertEqual(len(parse_csa(html.replace(
            'datetime="2027-01-31T18:00:00+01:00"',
            '"startDate":"2027-01-31T18:00:00+01:00"'))), 2)
        with self.assertRaises(ValueError):
            parse_csa(html.replace("2027-01-31T", "2027-02-01T"))

    def test_explicit_nonopera_never_becomes_candidate(self):
        from opera_atlas.new_regional_opera import csa_is_public_opera
        concert = """<p>Stagione 2026/2027</p>
        <p>Domenica 14 marzo // 18:00<br>Al Teatro Comunale<br>
        Concerto sinfonico<br>Parsifal Fantasy</p>"""
        self.assertFalse(csa_is_public_opera(concert))
        with self.assertRaises(ValueError):
            csa_is_public_opera("<p>Pagina non riconosciuta</p>")

    def test_repeated_season_pages_do_not_create_duplicate_candidates(self):
        from opera_atlas.new_regional_opera import select_csa_programmes
        html = """<p>Stagione 2026/2027</p><meta content="2026-12-20">
        <p>Venerdì 21 maggio // 20:00<br>Al Teatro Comunale<br>
        Opera lirica<br>Così fan tutte<br>Wolfgang Amadeus Mozart</p>"""
        self.assertEqual(select_csa_programmes([("long-2", html), ("short", html)]), ["short"])
