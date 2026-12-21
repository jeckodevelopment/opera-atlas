import ssl
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from urllib.error import URLError

from opera_atlas.controlled_fetch import (
    AccessDenied, FetchUnavailable, _certificate_failure, _system_tls_fetch,
    fetch_official_html,
)
from opera_atlas.db import connect, migrate

ORIGIN = "https://www.comune.luni.sp.it/"
URL = ORIGIN + "it-it/vivere-il-comune/eventi"


class SystemTlsTests(unittest.TestCase):
    def test_only_certificate_verification_errors_trigger_fallback(self):
        self.assertTrue(_certificate_failure(URLError(ssl.SSLCertVerificationError())))
        self.assertFalse(_certificate_failure(URLError(ssl.SSLError())))
        self.assertFalse(_certificate_failure(URLError("timeout")))

    @patch("opera_atlas.controlled_fetch.shutil.which", return_value="/usr/bin/curl")
    @patch("opera_atlas.controlled_fetch.subprocess.run")
    def test_verified_curl_is_bounded_and_never_redirects(self, run, which):
        run.return_value = SimpleNamespace(returncode=0, stdout=b"<html/>",
                                           stderr=b"200\ntext/html")
        self.assertEqual(_system_tls_fetch(URL, 1024), (b"<html/>", "text/html"))
        cmd = run.call_args.args[0]
        self.assertEqual(cmd[:2], ["curl", "-q"])
        self.assertIn("--no-location", cmd)
        self.assertIn("=https", cmd)
        self.assertNotIn("--insecure", cmd)
        self.assertNotIn("-k", cmd)
        self.assertEqual(cmd[-1], URL)
        for url in ("http://www.comune.luni.sp.it/", "https://example.org/",
                    "https://user@www.comune.luni.sp.it/", "https://www.comune.luni.sp.it:443/"):
            with self.subTest(url=url), self.assertRaises(FetchUnavailable):
                _system_tls_fetch(url, 1024)
        run.return_value = SimpleNamespace(returncode=0, stdout=b"", stderr=b"302\ntext/html")
        with self.assertRaises(FetchUnavailable) as caught:
            _system_tls_fetch(URL, 1024)
        self.assertEqual(caught.exception.status_code, 302)
        run.return_value = SimpleNamespace(returncode=0, stdout=b"x"*1025, stderr=b"200\ntext/html")
        with self.assertRaises(FetchUnavailable):
            _system_tls_fetch(URL, 1024)

    @patch("opera_atlas.controlled_fetch.shutil.which", return_value="/usr/bin/curl")
    @patch("opera_atlas.controlled_fetch.subprocess.run")
    def test_curl_failure_categories(self, run, which):
        for code, category in ((28, "timeout"), (7, "connection_error"),
                               (60, "tls_error"), (35, "tls_error")):
            with self.subTest(code=code):
                run.return_value = SimpleNamespace(returncode=code, stdout=b"", stderr=b"")
                with self.assertRaises(FetchUnavailable) as caught:
                    _system_tls_fetch(URL, 1024)
                self.assertEqual(caught.exception.category, category)

    @patch("opera_atlas.controlled_fetch.build_opener")
    @patch("opera_atlas.controlled_fetch._system_tls_fetch")
    def test_robots_denial_survives_fallback(self, fallback, opener):
        opener.return_value.open.side_effect = URLError(ssl.SSLCertVerificationError())
        fallback.return_value = (b"User-agent: *\nDisallow: /it-it/", "text/plain")
        conn = connect()
        migrate(conn)
        try:
            conn.execute("INSERT INTO sources(official_url,access_status) VALUES (?, 'approved')", (ORIGIN,))
            with self.assertRaises(AccessDenied):
                fetch_official_html(conn, source_id=1, url=URL, network_enabled=True)
            self.assertEqual(fallback.call_count, 1)
        finally:
            conn.close()
