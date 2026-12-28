import json
import unittest
from datetime import date
from pathlib import Path
from opera_atlas import umbria_tour as umbria, cilea_opera as cilea
from scripts.discover_season_indexes import validate_config, eligible
from scripts.rollover_season_indexes import next_index

REGISTRY=json.loads(Path("data/identity-registry.json").read_text())
CONFIG=json.loads(Path("data/season-index-config.json").read_text())

class UmbriaCileaTests(unittest.TestCase):
    def test_regional_public_slots_are_venue_specific(self):
        html="""<h2>L’elisir d’amore</h2><p>musica Gaetano Donizetti</p>
        <h2>STAGIONE REGIONALE</h2>
        <p>ASSISI Teatro Lyrick - lunedì 21 settembre, ore 20.30</p>
        <p>PERUGIA Teatro Morlacchi - mercoledì 23 settembre, ore 20.30</p>
        <p>CITTÀ DI CASTELLO Teatro degli Illuminati - giovedì 24 settembre, ore 20.30
        e venerdì 25 settembre, ore 18.00</p>"""
        for key, days in [
            ("assisi-lyrick-tls-rolling",["2026-09-21"]),
            ("perugia-morlacchi-tls-rolling",["2026-09-23"]),
            ("citta-castello-illuminati-tls-rolling",["2026-09-24","2026-09-25"])]:
            # 2026 is archived with explicit reviewed evidence. Use a
            # matching future weekday calendar to exercise the rolling reader.
            future=html.replace("lunedì 21 settembre","martedì 21 settembre").replace(
                "mercoledì 23 settembre","giovedì 23 settembre").replace(
                "giovedì 24 settembre","venerdì 24 settembre").replace(
                "venerdì 25 settembre","sabato 25 settembre")
            rows=umbria.parse(future,key=key,url=umbria.INDEX,registry=REGISTRY)
            self.assertEqual([r["date"] for r in rows],[d.replace("2026","2027") for d in days])
            self.assertTrue(all(r["venue"]==umbria.VENUES[key][1] for r in rows))

    def test_rejects_school_cancellation_and_untrusted_urls(self):
        html="""<h2>L’elisir d’amore</h2> musica Gaetano Donizetti
        STAGIONE REGIONALE ASSISI Teatro Lyrick - martedì 21 settembre, ore 20.30"""
        for bad in (html+" scuole",html.replace("ASSISI","annullato ASSISI").replace(
                "Teatro Lyrick","Teatro Lyrick annullato")):
            with self.assertRaises(ValueError):
                umbria.parse(bad,key="assisi-lyrick-tls-rolling",url=umbria.INDEX,registry=REGISTRY)
        self.assertFalse(eligible("assisi-lyrick-tls-rolling","https://example.org/stagione-lirica-2027/"))

    def test_cilea_detail_and_index(self):
        html="""<h1>Tosca</h1><h3>27 marzo 2026 / 29 marzo 2026</h3>
        <h2>Teatro Cilea</h2><div class="descrizione"><p>27 marzo ore 21.00<br>
        29 marzo ore 17.30</p><p>Melodramma in tre atti di Giacomo Puccini</p></div>"""
        rows=cilea.parse(html,"https://www.catonateatro.it/spettacolo/tosca/",REGISTRY)
        self.assertEqual([(r["date"],r["starts_at"]) for r in rows],
                         [("2026-03-27","21:00"),("2026-03-29","17:30")])
        with self.assertRaises(ValueError):
            cilea.parse(html.replace("Teatro Cilea","Teatro altra sede"),
                        "https://www.catonateatro.it/spettacolo/tosca/",REGISTRY)

    def test_config_and_rollover(self):
        sources={s["key"]:s for s in validate_config(CONFIG)}
        for key in (*umbria.VENUES,cilea.KEY): self.assertIn(key,sources)
        from opera_atlas.umbria_rolling import INDEX as TLS_INDEX
        for key in umbria.VENUES:
            self.assertEqual(sources[key]["url"], TLS_INDEX)
            self.assertIsNone(next_index(sources[key],today=date(2027,10,1)))
        self.assertEqual(next_index(sources[cilea.KEY],today=date(2026,12,20)),
                         "https://www.catonateatro.it/edizione/teatro-cilea-2027/")

if __name__=="__main__":unittest.main()

class RollingFutureRegressionTests(unittest.TestCase):
    def test_multiple_unknown_works_at_same_venue(self):
        html = """<h2>Nuova opera</h2><p>musica di Ada Rossi</p>
        <h2>STAGIONE REGIONALE</h2>
        <p>ASSISI Teatro Lyrick martedì 21 settembre, ore 20.30</p>
        <h2>Il viaggio</h2><p>musica di Bruno Verdi</p>
        <p>ASSISI Teatro Lyrick giovedì 23 settembre, ore 19.00</p>
        <p>PERUGIA Teatro Morlacchi venerdì 24 settembre, ore 18.00</p>"""
        rows = umbria.parse(html, key="assisi-lyrick-tls-rolling", url=umbria.INDEX,
                            registry={"works": {}})
        self.assertEqual([(r["event_title"], r["composer"], r["date"]) for r in rows],
                         [("Nuova opera", "Ada Rossi", "2027-09-21"),
                          ("Il viaggio", "Bruno Verdi", "2027-09-23")])

    def test_cilea_discovers_unknown_titles_but_requires_credit(self):
        url = "https://www.catonateatro.it/edizione/teatro-cilea-2027/"
        html = '<a href="/spettacolo/il-viaggio/">Il viaggio</a>'
        self.assertIn("https://www.catonateatro.it/spettacolo/il-viaggio/",
                      cilea.index(html, url, {"works": {}}))
        detail = """<h1>Il viaggio</h1><h3>27 marzo 2027</h3>
        <h2>Teatro Cilea</h2><div class="descrizione"><p>27 marzo ore 21.00</p>
        <p>Melodramma in tre atti di Ada Rossi</p></div>"""
        rows = cilea.parse(detail, "https://www.catonateatro.it/spettacolo/il-viaggio/",
                           {"works": {}})
        self.assertEqual((rows[0]["event_title"], rows[0]["composer"]), ("Il viaggio", "Ada Rossi"))
        with self.assertRaises(ValueError):
            cilea.parse(detail.replace("Melodramma in tre atti di Ada Rossi", "Spettacolo teatrale"),
                        "https://www.catonateatro.it/spettacolo/il-viaggio/", {"works": {}})

    def test_published_shared_index_remains_live(self):
        from scripts.discover_season_indexes import classify
        self.assertEqual(classify("assisi-lyrick-tls-rolling", umbria.INDEX, {umbria.INDEX}),
                         "needs_review")
        url = "https://www.catonateatro.it/spettacolo/tosca/"
        self.assertEqual(classify(cilea.KEY, url, {url}), "needs_review")

    def test_cilea_rollover_requires_verified_opera_detail(self):
        from opera_atlas.controlled_fetch import FetchResult
        from scripts.rollover_season_indexes import roll
        config = CONFIG
        index = '<a href="/spettacolo/il-viaggio/">Il viaggio</a>'
        detail = """<h1>Il viaggio</h1><h3>27 marzo 2027</h3><h2>Teatro Cilea</h2>
        <div class="descrizione"><p>27 marzo ore 21.00</p>
        <p>Melodramma in tre atti di Ada Rossi</p></div>"""
        def fetch(db, *, source_id, url, network_enabled):
            if "catonateatro.it" not in url:
                from opera_atlas.controlled_fetch import FetchUnavailable
                raise FetchUnavailable("not part of fixture")
            html = index if "/edizione/" in url else detail
            return FetchResult(url, html, "a" * 64, len(html))
        updated, outcomes = roll(config, today=date(2026, 12, 20),
                                 network_enabled=True, fetcher=fetch)
        outcome = next(x for x in outcomes if x["key"] == cilea.KEY)
        source = next(x for x in updated["sources"] if x["key"] == cilea.KEY)
        self.assertEqual(outcome["status"], "rolled")
        self.assertIn("teatro-cilea-2027", source["url"])
