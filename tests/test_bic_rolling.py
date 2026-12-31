import json
from pathlib import Path
import unittest
from opera_atlas import bic_rolling as b
from scripts.discover_season_indexes import CONFIG,eligible,scan
from scripts.collect_candidate_details import parse_known_opera_detail
from scripts.auto_catalogue import verified_venue
from opera_atlas.controlled_fetch import FetchResult
URL=b.INDEX+'la-citta-di-vetro/'
OTHER=b.INDEX+'concerto/'
CARD='<div class="brz-carousel__item"><p>Catania, Teatro Metropolitan</p><a class="brz-a brz-container-link" href="{}">Scopri</a></div>'
PAGE='''<h1>Catania Teatro Metropolitan</h1><h2>La città di vetro</h2><p>Opera in due atti</p><p>Musica di Maria Rossi</p><p>lunedì, 13 novembre 2028, ore 20.30</p><p>giovedì, 16 novembre 2028, ore 17.30</p><p>Gli Artisti</p><p>Teatro Massimo Bellini</p><p>Tutti gli eventi</p>'''
class BelliniInternationalContextTests(unittest.TestCase):
    def test_future_title_and_explicit_venue(self):
        self.assertTrue(eligible(b.KEY,URL))
        self.assertEqual(b.extract_index(CARD.format(URL)*2,b.INDEX),[URL])
        rows=parse_known_opera_detail(b.KEY,URL,PAGE,{"works":{}})
        self.assertEqual([(r["date"],r["composer"],r["venue"]) for r in rows],[("2028-11-13","Maria Rossi","Teatro Metropolitan"),("2028-11-16","Maria Rossi","Teatro Metropolitan")])
        self.assertEqual(rows[0]["starts_at"],"2028-11-13T20:30:00+01:00")
        self.assertIsNotNone(verified_venue(b.KEY,rows,json.loads(Path("data/identity-registry.json").read_text())))
    def test_exclude_excerpts_cancelled_and_unverified_venue(self):
        for page in [PAGE.replace("Opera in due atti","Concerto"),PAGE.replace("Opera in due atti","Opera in pagine scelte"),PAGE.replace("Opera in due atti","Opera in due atti recita annullata"),PAGE.replace("Catania Teatro Metropolitan","Catania Cortile ignoto")]:
            with self.assertRaises(b.NotOpera): b.parse_detail(page,URL)
        with self.assertRaises(ValueError): b.parse_detail(PAGE.replace("Musica di Maria Rossi","Musica"),URL)
    def test_native_scan_and_legitimate_empty(self):
        pages={b.INDEX:CARD.format(URL)*2+CARD.format(OTHER),URL:PAGE,OTHER:PAGE.replace("Opera in due atti","Concerto")}
        def fetch(db,*,source_id,url,network_enabled):
            html=pages[url]
            return FetchResult(url,html,"x",len(html))
        cfg=json.loads(CONFIG.read_text())
        result,checked=scan(cfg,{"schema_version":1,"candidates":[]},fetcher=fetch,network_enabled=True,source_keys={b.KEY})
        self.assertEqual(checked[0]["status"],"success")
        self.assertEqual([x["official_url"] for x in result["candidates"]],[URL])
        pages[URL]=pages[OTHER]
        result,checked=scan(cfg,{"schema_version":1,"candidates":[]},fetcher=fetch,network_enabled=True,source_keys={b.KEY})
        self.assertEqual(checked[0]["status"],"success")
        self.assertTrue(checked[0]["empty_official_opera_calendar"])
        self.assertEqual(result["candidates"],[])
