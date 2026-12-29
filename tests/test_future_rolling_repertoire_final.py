"""Last two collector routes, including the independent monthly Florence cards."""
import hashlib
import json
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from opera_atlas.controlled_fetch import FetchResult
from scripts.collect_candidate_details import collect
from scripts.collect_maggio_calendar import SOURCE, month_url, parse_month, combine
from scripts.discover_season_indexes import CONFIG, extract
from tests.test_explicit_future_season_details import fixture_collect

TITLE = "La città di vetro"
AUTHOR = "Elena Bianchi"

class FinalFutureRepertoire(unittest.TestCase):
    def test_maggio_unknown_work_calendar_and_detail(self):
        url = "https://www.maggiofiorentino.com/events/citta-di-vetro-2028"
        idx = month_url(2028, 3)
        calendar = (f'<a href="{url}">Opera 3 March Friday 20:00 '
                    f'Teatro del Maggio - Sala Grande {TITLE} {AUTHOR}</a>')
        self.assertIn(url, extract(SOURCE, idx, calendar, 1))
        cid = "oa-index-" + hashlib.sha256((SOURCE+"|"+url).encode()).hexdigest()[:20]
        candidate = {"schema_version":1,"candidates":[{"id":cid,"source_key":SOURCE,
                     "official_url":url,"status":"needs_review"}]}
        event = {"@type":"MusicEvent","name":TITLE,"startDate":"2028-03-03T20:00:00+01:00",
                 "location":{"name":"Teatro del Maggio Musicale Fiorentino"}}
        detail=f'<h1>{TITLE}</h1><script type="application/ld+json">{json.dumps(event)}</script>'
        def fetch(db,*,source_id,url,network_enabled):
            return FetchResult(url,detail,"a"*64,len(detail))
        evidence, health=collect(candidate,{"schema_version":1,"evidence":[]},
                                 network_enabled=True,fetcher=fetch,today=date(2028,1,1))
        self.assertEqual(health[0]["outcome"],"facts_found")
        observations=parse_month(calendar,url=idx,registry={},today=date(2028,1,1),evidence=evidence)
        self.assertEqual(len(observations),1)
        self.assertEqual(observations[0]["composer"],AUTHOR)
        _, combined=combine(candidate,evidence,observations,at="2028-01-01T00:00:00+00:00")
        self.assertEqual(combined["evidence"][0]["event_facts"][0]["composer"],AUTHOR)
        self.assertEqual(combined["evidence"][0]["event_facts"][0]["date"],"2028-03-03")
        self.assertEqual(parse_month(calendar,url=idx,registry={},today=date(2028,1,1)),[])

    def test_festival_verdi_unknown_work_in_verified_future_edition(self):
        key="festival-verdi-rolling"
        url="https://teatroregioparma.it/spettacolo/citta-di-vetro/"
        idx="https://teatroregioparma.it/categoria-spettacoli/edizione-28-festival-verdi/"
        config=json.loads(CONFIG.read_text())
        source=next(s for s in config["sources"] if s["key"]==key)
        source["url"]=idx
        listing=f'<h1>Festival Verdi</h1><p>Parma e Busseto 2028</p><a href="/spettacolo/gala-verdiano/">Gala Verdiano</a><a href="{url}">{TITLE}</a>'
        self.assertIn(url,extract(key,idx,listing,1))
        html=(f"<h1>{TITLE}</h1><p>{AUTHOR}</p><ul><li>3 ott 2028</li></ul>"
              f"<h2>Spettacolo</h2><p>Musica {AUTHOR}</p><p>Opera lirica</p>"
              "<p>Teatro Regio di Parma</p><article><p>mar 3 ott</p><p>20:00</p><p>TURNO A</p></article>")
        with TemporaryDirectory() as folder:
            path=Path(folder)/"config.json"
            path.write_text(json.dumps(config))
            with patch("scripts.discover_season_indexes.CONFIG",path):
                evidence,health=fixture_collect(key,url,html)
                self.assertEqual(health[0]["outcome"],"facts_found",health)
                row=evidence["evidence"][0]["event_facts"][0]
                self.assertEqual((row["event_title"],row["composer"],row["date"]),(TITLE,AUTHOR,"2028-10-03"))
                # Current CMS layout: standalone credited composer followed by
                # staff and the dedicated post-ticket opera section.
                current_layout=html.replace("<p>Opera lirica</p>", "<p>direttore Nome Esempio</p>") + (
                    "<p>Ticket a partire da 10 euro</p><h2>Scopri l’opera</h2><p>Descrizione sintetica.</p>")
                evidence,health=fixture_collect(key,url,current_layout)
                self.assertEqual(health[0]["outcome"],"facts_found")
                self.assertEqual(evidence["evidence"][0]["event_facts"][0]["composer"],AUTHOR)
                for bad in (html.replace("Opera lirica", "Concerto"),
                            html.replace("Musica "+AUTHOR, "Direttore "+AUTHOR)):
                    _, rejected=fixture_collect(key,url,bad)
                    self.assertNotEqual(rejected[0]["outcome"],"facts_found")


if __name__=="__main__":
    unittest.main()
