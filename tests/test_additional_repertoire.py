"""New source-credited repertoire, including additions mid-season."""
import unittest
from datetime import date

from opera_atlas.controlled_fetch import FetchResult
from opera_atlas.milano_lirica import GREGORIANUM, SOURCES, parse_detail as milan
from opera_atlas.pesaro_rof import parse_detail as pesaro
from scripts.collect_candidate_details import collect
from scripts.discover_season_indexes import extract
from tests.test_messina_future_showtimes import future_page
from tests.test_messina_opera_source import INDEX as M_INDEX
from tests.test_pesaro_rof import page as pesaro_page

TITLE = "La città di vetro"
COMPOSER = "Ada Esempio"


def collect_one(key, url, html):
    queue = {"schema_version": 1, "candidates": [{
        "id": "future-repertoire-fixture", "source_key": key,
        "official_url": url, "status": "needs_review"}]}
    def fetch(db, *, source_id, url, network_enabled):
        return FetchResult(url, html, "a"*64, len(html))
    return collect(queue, {"schema_version": 1, "evidence": []},
                   network_enabled=True, fetcher=fetch, today=date(2027, 1, 1))


class AdditionalRepertoireTests(unittest.TestCase):
    def assert_review(self,key,url,html,venue):
        evidence, health = collect_one(key,url,html)
        self.assertEqual(health[0]["outcome"], "facts_found", health)
        result = evidence["evidence"][0]
        self.assertEqual(result["status"], "needs_editorial_review")
        for fact in result["event_facts"]:
            self.assertEqual((fact["event_title"],fact["composer"],fact["venue"]),
                             (TITLE, COMPOSER, venue))

    def test_messina_new_work_in_current_season(self):
        key="messina-vittorio-opera-2026-27"
        url="https://www.teatrovittorioemanuele.it/evento/la-citta-di-vetro/"
        html=f'<h1>Tipo di evento: Opera 26/27</h1><a class="wpem-event-action-url" href="{url}">{TITLE}</a>'
        html+='<a href="/evento/other-navigation/">Prosa</a>'
        self.assertEqual(extract(key,M_INDEX,html,1),[url])
        details=future_page(season="26/27",title=TITLE,composer=COMPOSER,
                            times=[("17-05-2027","21:00")])
        self.assert_review(key,url,details,"Teatro Vittorio Emanuele")
        for bad in (details.replace("Opera 26/27","Prosa 26/27"),
                    details.replace("di Ada Esempio","Regia di Ada Esempio")):
            evidence,health=collect_one(key,url,bad)
            self.assertNotEqual(health[0]["outcome"],"facts_found")
            self.assertFalse(any(x.get("event_facts") for x in evidence["evidence"]))

    def test_messina_first_future_card_does_not_wait_for_three_productions(self):
        import json
        from scripts.discover_season_indexes import CONFIG, _probe_future_season
        from scripts.rollover_season_indexes import next_index
        key="messina-vittorio-opera-2026-27"
        source=next(x for x in json.loads(CONFIG.read_text())["sources"] if x["key"]==key)
        target=next_index(source,today=date(2027,1,1),allow_early=True)
        url="https://www.teatrovittorioemanuele.it/evento/la-citta-di-vetro/"
        listing=f'<h1>Tipo di evento: Opera 27/28</h1><a class="wpem-event-action-url" href="{url}">{TITLE}</a>'
        doc=future_page(title=TITLE,composer=COMPOSER,times=[("17-05-2028","21:00")])
        def fetch(db,*,source_id,url,network_enabled):
            body=listing if url==target else doc
            return FetchResult(url,body,"a"*64,len(body))
        urls,health=_probe_future_season(source,None,1,fetch,enabled=True)
        self.assertEqual(urls,[url])
        self.assertTrue(health["next_season_partial_index"])

    def test_pesaro_new_composer_and_venue(self):
        key="pesaro-rof-2026"
        url="https://www.rossinioperafestival.it/archivio/stagione-2028/nuova-opera/"
        doc=pesaro_page(TITLE,venue="Auditorium Scavolini",kind="Opera lirica")
        doc=doc.replace("Edizione critica della Fondazione Rossini di Pesaro",
                        "Musica di <strong>Ada Esempio</strong>")
        self.assert_review(key,url,doc,"Auditorium Scavolini")
        with self.assertRaises(ValueError):
            pesaro(doc.replace("Musica di","Regia di"),url=url)
        with self.assertRaises(ValueError):
            pesaro(doc.replace("Opera lirica","Concerto"),url=url)

    def test_gregorianum_new_explicit_opera_without_catalog_identity(self):
        url="https://www.mailticket.it/evento/999999/la-citta-di-vetro"
        doc=f"""
        <h1 id="titolo-man">{TITLE}</h1>
        <h2 id="h2mansottot">Di {COMPOSER}</h2>
        <p>Opera lirica in due atti</p>
        <p>domenica 18/04/2027</p><p>Inizio: 16:00</p>
        <div class="nw_cntr"><a href="/location/0131450573509/sala-gregorianum">
        Sala Gregorianum</a> Via Lodovico Settala, 27</div>
        """
        self.assert_review(GREGORIANUM,url,doc,"Teatro Gregorianum")
        for bad in (doc.replace("Opera lirica in due atti","Concerto"),
                    doc.replace("Opera lirica in due atti","Riduzione dell'opera lirica"),
                    doc.replace("Sala Gregorianum","Altra sala")):
            with self.assertRaises(ValueError):
                milan(GREGORIANUM,url,bad)

if __name__=="__main__":
    unittest.main()
