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
        self.assertEqual(next_index(sources["assisi-lyrick-tls-rolling"],today=date(2027,10,1)),
                         "https://www.tls-belli.it/stagione-lirica-2028/")
        self.assertEqual(next_index(sources[cilea.KEY],today=date(2026,12,20)),
                         "https://www.catonateatro.it/edizione/teatro-cilea-2027/")

if __name__=="__main__":unittest.main()
