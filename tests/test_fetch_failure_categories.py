"""Bounded fetch diagnostics must survive retrieval failures safely."""
import socket
import sqlite3
import ssl
import unittest
from urllib.error import HTTPError, URLError

from opera_atlas.controlled_fetch import FetchUnavailable, fetch_official_html
from opera_atlas.source_failure_history import with_history


class FetchDiagnosticTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.db.row_factory = sqlite3.Row
        self.db.execute("CREATE TABLE sources (id INTEGER, official_url TEXT, access_status TEXT)")
        self.db.execute("INSERT INTO sources VALUES (1, 'https://example.org/', 'approved')")
        self.addCleanup(self.db.close)

    def test_network_errors_are_classified_without_remote_messages(self):
        cases = [
            (URLError(socket.gaierror("private")), "dns_error"),
            (URLError(TimeoutError("private")), "timeout"),
            (URLError(ssl.SSLError("private")), "tls_error"),
            (URLError("private"), "connection_error"),
        ]
        for error, expected in cases:
            with self.subTest(expected=expected):
                class FailingClient:
                    def open(self, *args, **kwargs):
                        raise error
                with self.assertRaises(FetchUnavailable) as caught:
                    fetch_official_html(self.db, source_id=1,
                                        url="https://example.org/index",
                                        network_enabled=True, opener=FailingClient())
                self.assertEqual(caught.exception.category, expected)
                self.assertNotIn("private", str(caught.exception))

    def test_http_status_is_preserved(self):
        class FailingClient:
            def open(self, *args, **kwargs):
                raise HTTPError("https://example.org/", 503, "private", {}, None)
        with self.assertRaises(FetchUnavailable) as caught:
            fetch_official_html(self.db, source_id=1, url="https://example.org/index",
                                network_enabled=True, opener=FailingClient())
        self.assertEqual(caught.exception.category, "http_status")
        self.assertEqual(caught.exception.status_code, 503)

    def test_scan_records_category_without_remote_message(self):
        import json
        from pathlib import Path
        from scripts.discover_season_indexes import scan

        config = json.loads(Path("data/season-index-config.json").read_text())
        key = "opera-roma-season-2026-27"
        for source in config["sources"]:
            if source["key"] != key:
                source["access_status"] = "blocked"

        def fail(*args, **kwargs):
            raise FetchUnavailable("page unavailable", category="dns_error")

        _, rows = scan(config, {"schema_version": 1, "candidates": []},
                       fetcher=fail, network_enabled=True)
        result = next(row for row in rows if row["key"] == key)
        self.assertEqual(result["failure_category"], "dns_error")
        self.assertEqual(result["diagnostic"], "official_html_unavailable_or_invalid")

    def test_failure_category_survives_history(self):
        row = {"status": "unavailable_or_invalid", "failure_category": "dns_error"}
        result = with_history(row, {}, checked_at="2026-12-20T17:00:00+00:00")
        self.assertEqual(result["failure_category"], "dns_error")


if __name__ == "__main__":
    unittest.main()
