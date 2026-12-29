"""One failed source does not erase trustworthy observations from other sources."""
import copy
from datetime import date
import json
from unittest import TestCase
from unittest.mock import patch
import sqlite3

from opera_atlas.controlled_fetch import FetchResult
from scripts import discover_season_indexes as discovery
from scripts.collect_candidate_details import collect


class FaultIsolationTests(TestCase):
    def setUp(self):
        self.config=json.loads(discovery.CONFIG.read_text())
        self.keys={"scala-season-2026-27","arena-festival-2027"}
        self.arena_html=('<a href="/arena-opera-festival/nabucco/">Nabucco</a>'
                         '<a href="/arena-opera-festival/carmen/">Carmen</a>')
        self.empty={"schema_version":1,"candidates":[]}

    def test_unexpected_index_exception_does_not_abort_following_source(self):
        def fetch(db,*,source_id,url,network_enabled):
            if "teatroallascala" in url:
                raise RuntimeError("untrusted response data must not leak")
            return FetchResult(url,self.arena_html,"a"*64,len(self.arena_html))
        candidates,health=discovery.scan(self.config,self.empty,fetcher=fetch,
                                        source_keys=self.keys,network_enabled=True,
                                        measure_duration=True)
        statuses={row["key"]:row for row in health}
        self.assertEqual(statuses["scala-season-2026-27"]["diagnostic"],"connector_execution_error")
        self.assertNotIn("untrusted response",json.dumps(statuses))
        self.assertEqual(statuses["arena-festival-2027"]["status"],"success")
        self.assertTrue(all(x["source_key"]=="arena-festival-2027"
                            for x in candidates["candidates"]))
        self.assertEqual(len(candidates["candidates"]),2)
        self.assertTrue(all(x["duration_ms"]>=0 for x in health))

    def test_source_error_and_duration_are_visible_in_public_diagnostics(self):
        from scripts.source_automation import build, DIRECTORY, DAILY, INDEX
        report=build(json.loads(DIRECTORY.read_text()),json.loads(DAILY.read_text()),
                     {"sources":[]},json.loads(INDEX.read_text()),{"sources":[
                         {"key":"scala-season-2026-27","status":"unavailable_or_invalid",
                          "diagnostic":"connector_execution_error","duration_ms":42,
                          "current_scan_verified":False},
                         {"key":"arena-festival-2027","status":"success",
                          "duration_ms":120,"current_scan_verified":True}]})
        sources={s["source_key"]:s for venue in report["venues"] for s in venue["sources"]}
        self.assertEqual(sources["scala-season-2026-27"]["failure_reason"],"connector_execution_error")
        self.assertEqual(sources["scala-season-2026-27"]["duration_ms"],42)
        self.assertFalse(sources["scala-season-2026-27"]["recent_success"])
        self.assertTrue(sources["scala-season-2026-27"]["requires_technical_attention"])
        attention={s["source_key"]:s for s in report["index_scan_attention"]["sources"]}
        self.assertTrue(attention["scala-season-2026-27"]["requires_technical_attention"])
        self.assertEqual(attention["scala-season-2026-27"]["duration_ms"],42)
        self.assertTrue(sources["arena-festival-2027"]["recent_success"])

    def test_failed_source_delta_is_discarded_not_the_prior_registry(self):
        original=discovery._scan_one_source
        old={"id":"old","source_key":"scala-season-2026-27",
             "official_url":"https://www.teatroallascala.org/it/stagione/2026-2027/opera/otello.html",
             "status":"already_catalogued"}
        existing={"schema_version":1,"candidates":[old]}
        def adapter(item,db,fetcher,seen,reviewed,statuses,rechecks,*args,**kwargs):
            if item["key"]=="scala-season-2026-27":
                seen.clear()
                seen["bogus"]={"id":"bogus","source_key":item["key"],"status":"needs_review"}
                raise TypeError("malformed parser result")
            return original(item,db,fetcher,seen,reviewed,statuses,rechecks,*args,**kwargs)
        def fetch(db,*,source_id,url,network_enabled):
            return FetchResult(url,self.arena_html,"a"*64,len(self.arena_html))
        with patch.object(discovery,"_scan_one_source",adapter):
            candidates,health=discovery.scan(self.config,existing,fetcher=fetch,
                                            source_keys=self.keys,network_enabled=True)
        ids={row["id"] for row in candidates["candidates"]}
        self.assertIn("old",ids)
        self.assertNotIn("bogus",ids)
        self.assertEqual({row["key"]:row["status"] for row in health},
                         {"scala-season-2026-27":"unavailable_or_invalid","arena-festival-2027":"success"})

    def test_shared_storage_error_is_not_swallowed(self):
        def fetch(db,**kwargs):
            raise sqlite3.DatabaseError("global failure")
        with self.assertRaises(sqlite3.DatabaseError):
            discovery.scan(self.config,self.empty,fetcher=fetch,
                           source_keys=self.keys,network_enabled=True)

    def test_detail_runtime_fault_keeps_other_verified_candidate(self):
        rows={"schema_version":1,"candidates":[
            {"id":"a","source_key":"scala-season-2026-27",
             "official_url":"https://www.teatroallascala.org/it/stagione/2026-2027/opera/anna-bolena.html",
             "status":"needs_review"},
            {"id":"b","source_key":"arena-festival-2027",
             "official_url":"https://www.arena.it/arena-opera-festival/nabucco/",
             "status":"needs_review"}]}
        html='<script type="application/ld+json">'+json.dumps({
            "@type":"MusicEvent","name":"Anna Bolena",
            "startDate":"2027-05-02T20:00:00+02:00"})+'</script>'
        def fetch(db,*,source_id,url,network_enabled):
            if "arena.it" in url:
                raise RuntimeError("untrusted response data")
            return FetchResult(url,html,"a"*64,len(html))
        evidence,health=collect(rows,{"schema_version":1,"evidence":[]},network_enabled=True,
                                fetcher=fetch,today=date(2026,11,20))
        self.assertEqual([x["candidate_id"] for x in evidence["evidence"]],["a"])
        statuses={row["candidate_id"]:row for row in health}
        self.assertEqual(statuses["b"]["outcome"],"connector_execution_error")
        self.assertEqual(statuses["a"]["outcome"],"facts_found")
        self.assertNotIn("untrusted response",json.dumps(statuses))
