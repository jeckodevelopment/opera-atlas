import unittest
from opera_atlas.roma_detail_parser import CONCERT_WORKS,parse_roma_credited_detail
from scripts.seed_roma_historical_candidates import seed

class RomeConcertTests(unittest.TestCase):
    def test_reviewed_concerts(self):
        for url,(title,composer,marker) in CONCERT_WORKS.items():
            date,day=("2026-12-04","venerdì 04 Dic") if "barbablu" in url else ("2027-05-27","giovedì 27 Mag")
            html=f"<p>Stagione 2026/2027</p><h1>{title}<br>Artisti ospiti</h1><p>{marker}</p><h3>Dove</h3><h3>Teatro Costanzi</h3><h3>Le date</h3><p>{day} ORE 20:00</p>"
            self.assertEqual(parse_roma_credited_detail(html,url=url),(title,composer,"Teatro dell'Opera di Roma",[(date,"20:00")]))
            with self.assertRaises(ValueError):
                parse_roma_credited_detail(html.replace(marker,"Concerto generico"),url=url)
    def test_exact_urls_seeded(self):
        candidates,_=seed({"candidates":[]},{"evidence":[]},set(),timestamp="now")
        self.assertTrue(set(CONCERT_WORKS).issubset({x["official_url"] for x in candidates["candidates"]}))

    def test_future_concert_title_composer_are_not_hardcoded(self):
        html=("<div>Stagione › 2028/2029 › Opere in Concerto › Nuova opera</div>"
              "<p>Stagione 2028/2029</p><h1>Nuova opera<br>Artisti ospiti</h1>"
              "<p>Musica di Ada Rossi</p><h3>Dove</h3><h3>Teatro Costanzi</h3>"
              "<h3>Le date</h3><p>lunedì 05 Feb ORE 20:00</p>")
        url="https://www.operaroma.it/spettacoli/nuova-opera/"
        self.assertEqual(parse_roma_credited_detail(html,url=url),
                         ("Nuova opera","Ada Rossi","Teatro dell'Opera di Roma",
                          [("2029-02-05","20:00")]))
        with self.assertRaises(ValueError):
            parse_roma_credited_detail(html.replace("Musica di Ada Rossi","Direttore Ada Rossi"),url=url)

    def test_paginated_archive_keeps_positive_discovery_if_old_page_disappears(self):
        from opera_atlas.roma_detail_parser import CONCERT_INDEX,collect_concert_archive
        from opera_atlas.controlled_fetch import FetchUnavailable
        first='<div class="type-shows genre-opere-in-concerto"><a href="/spettacoli/new-work/">Opera</a></div>'
        second='<div class="type-shows genre-opere-in-concerto"><a href="/spettacoli/another-work/">Opera</a></div>'
        first+=f'<a href="{CONCERT_INDEX}page/2/">Next</a>'
        def both(url):return first if url==CONCERT_INDEX else second
        urls,status=collect_concert_archive(both)
        self.assertEqual(status,"success")
        self.assertEqual(len(urls),2)
        def lost(url):
            if url==CONCERT_INDEX:return first
            raise FetchUnavailable("not found",status_code=404)
        urls,status=collect_concert_archive(lost)
        self.assertEqual(status,"partial")
        self.assertEqual(urls,["https://www.operaroma.it/spettacoli/new-work/"])

    def test_existing_reviewed_editorial_work_uses_shared_cached_gate(self):
        import json
        from datetime import date
        from scripts.auto_catalogue import SOURCE_ALLOWLIST
        from scripts.publish_cached_known import promote_cached_reviewed_works
        from scripts.build_verified_catalog import MANIFEST
        from scripts.publish_catalog_v2 import REGISTRY
        from scripts.publish_work_editorial import EDITORIAL,HISTORY
        from opera_atlas.reobservations import base_id
        key="opera-roma-season-2026-27"
        url=next(u for u in CONCERT_WORKS if "barbablu" in u)
        title,composer,marker=CONCERT_WORKS[url]
        venue="Teatro dell'Opera di Roma"
        cid=base_id(key,url)
        candidates={"schema_version":1,"candidates":[{"id":cid,"source_key":key,
            "official_url":url,"status":"needs_review"}]}
        evidence={"schema_version":1,"evidence":[{"candidate_id":cid,"source_key":key,
            "source_url":url,"status":"needs_editorial_review","event_facts":[
                {"event_title":title,"composer":composer,"venue":venue,
                 "date":"2026-12-04","starts_at":"2026-12-04T20:00:00+01:00"}]}]}
        facts,registry,ed,history=(json.loads(p.read_text()) for p in (MANIFEST,REGISTRY,EDITORIAL,HISTORY))
        approved=json.loads(SOURCE_ALLOWLIST.read_text())["urls"]
        present=any(p["source_url"]==url for p in facts["productions"])
        out,ids,urls,ed2,hist2,report=promote_cached_reviewed_works(facts,registry,evidence,
            candidates,approved,today=date(2026,12,30),editorial_snapshot=ed,history_snapshot=history)
        self.assertEqual(report["new_recite"],0 if present else 1,report)
        work=next(p for p in out["productions"] if p["source_url"]==url)
        self.assertEqual(work["dates"],[["2026-12-04","20:00"]])
        replay=promote_cached_reviewed_works(out,ids,evidence,candidates,urls,
            today=date(2026,12,30),editorial_snapshot=ed2,history_snapshot=hist2)
        self.assertEqual(replay[-1]["new_recite"],0)
        self.assertEqual(replay[0],out)
        self.assertEqual(replay[1],ids)
