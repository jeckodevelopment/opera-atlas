"""HTTP safety checks without contacting an external host."""
import io
import unittest
from urllib.error import URLError,HTTPError

from opera_atlas.controlled_fetch import (
    AccessDenied, FetchUnavailable, fetch_official_html, record_source_check,
)
from opera_atlas.db import connect, migrate

SOURCE = "https://www.teatroregio.torino.it/"
URL = SOURCE + "opera-e-balletto-2026-2027/la-traviata"


class Response:
    def __init__(self, data: bytes, content_type="text/html", status=200):
        self.content = io.BytesIO(data)
        self.status = status
        self.headers = {"Content-Type": content_type}
    def __enter__(self): return self
    def __exit__(self, *args): self.content.close()
    def read(self, size=-1): return self.content.read(size)


class FakeOpener:
    def __init__(self, robots=b"User-agent: *\nAllow: /\n", html=b"<html>OK</html>"):
        self.robots, self.html, self.calls = robots, html, []
    def open(self, request, timeout=None):
        self.calls.append(request.full_url)
        if request.full_url.endswith("robots.txt"):
            if self.robots is None:
                raise URLError("unreachable")
            return Response(self.robots)
        return Response(self.html)


class FetchTests(unittest.TestCase):
    def setUp(self):
        self.conn = connect()
        migrate(self.conn)
        self.conn.execute(
            "INSERT INTO sources(official_url,access_status) VALUES (?, 'approved')",
            (SOURCE,),
        )

    def tearDown(self):
        self.conn.close()

    def test_large_calendar_limit_is_scoped_to_camogli_index(self):
        origin = "https://www.teatrosocialecamogli.it/"
        index = origin + "programma-stagione/"
        self.conn.execute(
            "INSERT INTO sources(official_url,access_status) VALUES (?, 'approved')",
            (origin,),
        )
        source_id = self.conn.execute(
            "SELECT id FROM sources WHERE official_url=?", (origin,)
        ).fetchone()[0]
        opener = FakeOpener(html=b"x" * 2_100_000)
        result = fetch_official_html(self.conn, source_id=source_id, url=index,
                                     network_enabled=True, opener=opener)
        self.assertEqual(result.byte_count, 2_100_000)
        with self.assertRaises(FetchUnavailable):
            fetch_official_html(self.conn, source_id=source_id, url=origin + "other/",
                                network_enabled=True, opener=opener)
        with self.assertRaises(FetchUnavailable):
            fetch_official_html(self.conn, source_id=source_id, url=index,
                                network_enabled=True, opener=FakeOpener(html=b"x" * 3_000_001))

    def test_rho_uses_verified_same_origin_robots_location(self):
        origin="https://www.comune.rho.mi.it/"
        self.conn.execute("INSERT INTO sources(official_url,access_status) VALUES (?, 'approved')",(origin,))
        sid=self.conn.execute("SELECT id FROM sources WHERE official_url=?",(origin,)).fetchone()[0]
        url=origin+"en-us/novita/avvisi/2026/comunicati-stampa/example"
        opener=FakeOpener()
        fetch_official_html(self.conn,source_id=sid,url=url,network_enabled=True,opener=opener)
        self.assertEqual(opener.calls,[origin+"it-it/robots.txt",url])
        denied=FakeOpener(robots=b"User-agent: *\\nDisallow: /en-us/") 
        with self.assertRaises(AccessDenied):
            fetch_official_html(self.conn,source_id=sid,url=url,network_enabled=True,opener=denied)
        self.assertEqual(denied.calls,[origin+"it-it/robots.txt"])

    def test_luni_uses_verified_same_origin_robots_location(self):
        origin="https://www.comune.luni.sp.it/"
        self.conn.execute("INSERT INTO sources(official_url,access_status) VALUES (?, 'approved')",(origin,))
        sid=self.conn.execute("SELECT id FROM sources WHERE official_url=?",(origin,)).fetchone()[0]
        opener=FakeOpener()
        url=origin+"it-it/vivere-il-comune/eventi"
        fetch_official_html(self.conn,source_id=sid,url=url,network_enabled=True,opener=opener)
        self.assertEqual(opener.calls,[origin+"it-it/robots.txt",url])
        denied=FakeOpener(robots=b"User-agent: *\nDisallow: /it-it/vivere-il-comune/")
        with self.assertRaises(AccessDenied):
            fetch_official_html(self.conn,source_id=sid,url=url,network_enabled=True,opener=denied)
        self.assertEqual(denied.calls,[origin+"it-it/robots.txt"])

    def test_network_disabled_by_default(self):
        with self.assertRaises(AccessDenied):
            fetch_official_html(self.conn, source_id=1,url=URL)
    
    def test_robots_disallow_fails_before_page(self):
        opener = FakeOpener(robots=b"User-agent: *\nDisallow: /opera-e-balletto-2026-2027/")
        with self.assertRaises(AccessDenied):
            fetch_official_html(self.conn,source_id=1,url=URL,
                                network_enabled=True,opener=opener)
        self.assertEqual(len(opener.calls),1)

    def test_robots_unavailable_allows_only_explicitly_approved_page(self):
        opener = FakeOpener(robots=None)
        result=fetch_official_html(self.conn,source_id=1,url=URL,
                                   network_enabled=True,opener=opener)
        self.assertEqual(result.byte_count,15)
        self.assertEqual(opener.calls,[SOURCE+"robots.txt",URL])

    def test_missing_robots_404_410_allows_official_public_page(self):
        for code in (404,410):
            with self.subTest(code=code):
                class MissingRobots(FakeOpener):
                    def open(self,request,timeout=None):
                        if request.full_url.endswith("robots.txt"):
                            self.calls.append(request.full_url)
                            raise HTTPError(request.full_url,code,"absent",{},None)
                        return super().open(request,timeout)
                opener=MissingRobots()
                result=fetch_official_html(self.conn,source_id=1,url=URL,
                                            network_enabled=True,opener=opener)
                self.assertEqual(result.byte_count,15)
                self.assertEqual(opener.calls,[SOURCE+"robots.txt",URL])

    def test_unavailable_robots_http_status_is_not_a_disallow(self):
        for code in (401,403,429,500,503):
            with self.subTest(code=code):
                class BrokenRobots(FakeOpener):
                    def open(self,request,timeout=None):
                        if request.full_url.endswith("robots.txt"):
                            self.calls.append(request.full_url)
                            raise HTTPError(request.full_url,code,"unavailable",{},None)
                        return super().open(request,timeout)
                opener=BrokenRobots()
                result=fetch_official_html(self.conn,source_id=1,url=URL,
                                           network_enabled=True,opener=opener)
                self.assertEqual(result.byte_count,15)
                self.assertEqual(opener.calls,[SOURCE+"robots.txt",URL])

    def test_destination_denial_still_fails_when_robots_unavailable(self):
        class DeniedPage(FakeOpener):
            def open(self,request,timeout=None):
                if request.full_url==URL:
                    self.calls.append(request.full_url)
                    raise HTTPError(request.full_url,403,"forbidden",{},None)
                return super().open(request,timeout)
        opener=DeniedPage(robots=None)
        with self.assertRaises(FetchUnavailable):
            fetch_official_html(self.conn,source_id=1,url=URL,
                                network_enabled=True,opener=opener)
        self.assertEqual(opener.calls,[SOURCE+"robots.txt",URL])

    def test_unexpected_response_status_is_preserved(self):
        class NonOkResponse(FakeOpener):
            def open(self,request,timeout=None):
                if request.full_url==URL:
                    self.calls.append(request.full_url)
                    return Response(self.html,status=203)
                return super().open(request,timeout)
        with self.assertRaises(FetchUnavailable) as caught:
            fetch_official_html(self.conn,source_id=1,url=URL,
                                network_enabled=True,opener=NonOkResponse())
        self.assertEqual(caught.exception.status_code,203)

    def test_http_202_html_is_returned_for_source_parser_validation(self):
        class AcceptedHtml(FakeOpener):
            def open(self,request,timeout=None):
                if request.full_url==URL:
                    self.calls.append(request.full_url)
                    return Response(b"<html><a href='/opera'>Opera</a></html>",
                                    status=202)
                return super().open(request,timeout)
        opener=AcceptedHtml()
        result=fetch_official_html(self.conn,source_id=1,url=URL,
                                   network_enabled=True,opener=opener)
        self.assertIn("/opera",result.html)
        self.assertEqual(opener.calls,[SOURCE+"robots.txt",URL])

    def test_http_202_non_html_is_rejected_with_status(self):
        class AcceptedJson(FakeOpener):
            def open(self,request,timeout=None):
                if request.full_url==URL:
                    self.calls.append(request.full_url)
                    return Response(b'{"status":"accepted"}',
                                    content_type="application/json",status=202)
                return super().open(request,timeout)
        with self.assertRaises(FetchUnavailable) as caught:
            fetch_official_html(self.conn,source_id=1,url=URL,
                                network_enabled=True,opener=AcceptedJson())
        self.assertEqual(caught.exception.status_code,202)

    def test_transient_destination_failure_retries_once(self):
        class TransientPage(FakeOpener):
            def __init__(self, code=None):
                super().__init__()
                self.code=code
                self.attempts=0
            def open(self,request,timeout=None):
                if request.full_url==URL:
                    self.calls.append(request.full_url)
                    self.attempts+=1
                    if self.attempts==1:
                        if self.code:
                            raise HTTPError(URL,self.code,"temporary",{},None)
                        raise URLError("temporary connection error")
                    return Response(self.html)
                return super().open(request,timeout)
        for code in (None,500,503):
            with self.subTest(code=code):
                opener=TransientPage(code)
                self.assertEqual(fetch_official_html(
                    self.conn,source_id=1,url=URL,
                    network_enabled=True,opener=opener).byte_count,15)
                self.assertEqual(opener.attempts,2)

    def test_destination_denial_is_not_retried(self):
        for code in (401,403,429):
            with self.subTest(code=code):
                class Denied(FakeOpener):
                    def open(self,request,timeout=None):
                        self.calls.append(request.full_url)
                        if request.full_url==URL:
                            raise HTTPError(URL,code,"denied",{},None)
                        return Response(self.robots)
                opener=Denied()
                with self.assertRaises(FetchUnavailable):
                    fetch_official_html(self.conn,source_id=1,url=URL,
                                        network_enabled=True,opener=opener)
                self.assertEqual(opener.calls.count(URL),1)

    def test_missing_robots_not_authorization_for_other_hosts(self):
        class MissingRobots(FakeOpener):
            def open(self,request,timeout=None):
                raise AssertionError("no network on nonapproved hostname")
        opener=MissingRobots()
        with self.assertRaises(AccessDenied):
            fetch_official_html(self.conn,source_id=1,
                                url="https://untrusted.invalid/opera",
                                network_enabled=True,opener=opener)
        self.assertEqual(opener.calls,[])

    def test_robots_html_placeholder_is_not_a_disallow(self):
        opener = FakeOpener(robots=b"<html><body>Temporarily unavailable</body></html>")
        result=fetch_official_html(self.conn,source_id=1,url=URL,
                                   network_enabled=True,opener=opener)
        self.assertEqual(result.byte_count,15)
        self.assertEqual(opener.calls,[SOURCE+"robots.txt",URL])

    def test_robot_rules_permit_specific_page_but_not_forbidden_path(self):
        opener = FakeOpener(
            robots=b"User-agent: *\nDisallow: /private/\nAllow: /opera-e-balletto-2026-2027/\n"
        )
        fetch_official_html(self.conn,source_id=1,url=URL,
                            network_enabled=True,opener=opener)
        self.assertEqual(len(opener.calls),2)
        forbidden = FakeOpener(robots=b"User-agent: *\nDisallow: /\n")
        with self.assertRaises(AccessDenied):
            fetch_official_html(self.conn,source_id=1,url=URL,
                                network_enabled=True,opener=forbidden)
        self.assertEqual(len(forbidden.calls),1)

    def test_explicit_approved_fetch_after_robots(self):
        opener = FakeOpener()
        result = fetch_official_html(self.conn,source_id=1,url=URL,
                                     network_enabled=True,opener=opener)
        self.assertEqual(result.byte_count,15)
        self.assertEqual(len(opener.calls),2)
        self.assertEqual(len(result.sha256),64)

    def test_blocked_source_not_fetched(self):
        opener = FakeOpener()
        self.conn.execute("UPDATE sources SET access_status='blocked'")
        with self.assertRaises(AccessDenied):
            fetch_official_html(self.conn,source_id=1,url=URL,
                                network_enabled=True,opener=opener)
        self.assertEqual(opener.calls,[])

    def test_no_cross_host(self):
        opener = FakeOpener()
        with self.assertRaises(AccessDenied):
            fetch_official_html(self.conn,source_id=1,url="https://evil.example/page",
                                network_enabled=True,opener=opener)
        self.assertEqual(opener.calls,[])

    def test_check_records_operational_metadata(self):
        record_source_check(self.conn,source_id=1,url=URL,outcome="robots_unavailable",
                            message="policy cannot be verified")
        record = self.conn.execute(
            "SELECT outcome,message FROM source_checks"
        ).fetchone()
        self.assertEqual(record["outcome"],"robots_unavailable")
        self.assertNotIn("html",record["message"])


if __name__ == "__main__":
    unittest.main()
