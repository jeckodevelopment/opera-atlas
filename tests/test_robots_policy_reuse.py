"""Fresh robots observations can be reused without relaxing URL-level policy."""
import unittest
from unittest.mock import patch
from urllib.error import URLError, HTTPError

from opera_atlas.controlled_fetch import AccessDenied, FetchUnavailable, RobotsPolicyCache, fetch_official_html
from opera_atlas.index_fetch_reuse import ScanFetch
from opera_atlas.db import connect, migrate
from tests.test_controlled_fetch import FakeOpener, Response, SOURCE, URL


class RobotsPolicyReuseTests(unittest.TestCase):
    def setUp(self):
        self.db = connect()
        migrate(self.db)
        self.db.execute("INSERT INTO sources(official_url,access_status) VALUES (?, 'approved')", (SOURCE,))
        self.cache = RobotsPolicyCache()
        self.robots = SOURCE + "robots.txt"

    def tearDown(self):
        self.db.close()

    def fetch(self, target, opener, *, sid=1, enabled=True):
        return fetch_official_html(self.db, source_id=sid, url=target,
                                   network_enabled=enabled, opener=opener,
                                   robots_cache=self.cache)

    def test_allowed_pages_still_fetched_and_disallowed_page_never_requested(self):
        opener = FakeOpener(robots=b"User-agent: *\nDisallow: /private/\nAllow: /\n")
        self.fetch(URL, opener)
        self.fetch(URL+"-new-title", opener)
        with self.assertRaises(AccessDenied):
            self.fetch(SOURCE+"private/blocked", opener)
        self.assertEqual(opener.calls, [self.robots, URL, URL+"-new-title"])
        self.assertEqual(self.cache.reused, 2)
        self.fetch(URL+"-later-allowed", opener)
        with self.assertRaises(AccessDenied):
            self.fetch(SOURCE+"private/blocked", opener)
        self.fetch(URL+"-another-allowed", opener)
        self.assertEqual(opener.calls, [self.robots, URL, URL+"-new-title",
                         self.robots, URL+"-later-allowed", self.robots, URL+"-another-allowed"])

    def test_unavailable_or_malformed_policy_is_not_cached(self):
        for robots in (None, b"<html>not robots</html>", b"unstructured robots", b"User-agent: *\nAllow: /\xff"):
            with self.subTest(robots=robots):
                self.cache = RobotsPolicyCache()
                opener = FakeOpener(robots=robots)
                self.fetch(URL, opener)
                self.fetch(URL+"-new", opener)
                self.assertEqual(opener.calls.count(self.robots), 2)
                self.assertEqual(self.cache.reused, 0)

    def test_origin_revoked_approval_and_network_off_remain_gates(self):
        opener = FakeOpener()
        self.fetch(URL, opener)
        with self.assertRaises(AccessDenied):
            self.fetch(URL, opener, enabled=False)
        with self.assertRaises(AccessDenied):
            self.fetch("https://example.test/other", opener)
        self.db.execute("UPDATE sources SET access_status='blocked' WHERE id=1")
        with self.assertRaises(AccessDenied):
            self.fetch(URL+"new", opener)
        self.assertEqual(opener.calls, [self.robots, URL])

    def test_valid_rules_retained_for_whole_scan_then_refetched(self):
        opener = FakeOpener()
        self.fetch(URL, opener)
        opener.robots = b"User-agent: *\nDisallow: /"
        self.fetch(URL+"-new", opener)
        self.assertEqual(opener.calls, [self.robots, URL, URL+"-new"])
        self.cache = RobotsPolicyCache()
        with self.assertRaises(AccessDenied):
            self.fetch(URL+"-next-scan", opener)
        self.assertEqual(opener.calls[-1], self.robots)

    def test_definitely_missing_robots_is_not_repeated_in_scan(self):
        for status in (404, 410):
            with self.subTest(status=status):
                self.cache = RobotsPolicyCache()
                class Missing(FakeOpener):
                    def open(self, request, timeout=None):
                        if request.full_url.endswith("robots.txt"):
                            self.calls.append(request.full_url)
                            raise HTTPError(request.full_url, status, "not found", {}, None)
                        return super().open(request, timeout)
                opener = Missing()
                self.fetch(URL, opener)
                self.fetch(URL+"-new", opener)
                self.assertEqual(opener.calls, [self.robots, URL, URL+"-new"])
                self.cache = RobotsPolicyCache()
                self.fetch(URL+"-next-scan", opener)
                self.assertEqual(opener.calls.count(self.robots), 2)

    def test_temporary_error_retried_until_valid_policy_obtained(self):
        class TemporarilyUnavailable(FakeOpener):
            def open(self, request, timeout=None):
                if request.full_url.endswith("robots.txt") and self.calls.count(request.full_url)<2:
                    self.calls.append(request.full_url)
                    raise HTTPError(request.full_url, 503, "temporary", {}, None)
                return super().open(request, timeout)
        opener = TemporarilyUnavailable()
        for i in range(5): self.fetch(URL+str(i), opener)
        self.assertEqual(opener.calls.count(self.robots),3)
        self.assertEqual(self.cache.reused,2)

    def test_valid_empty_and_sitemap_only_files_cached(self):
        for body in (b"", b"# no restrictions", b"Sitemap: https://example.test/sitemap.xml"):
            with self.subTest(body=body):
                self.cache = RobotsPolicyCache()
                opener = FakeOpener(robots=body)
                self.fetch(URL, opener)
                self.fetch(URL+"-new", opener)
                self.assertEqual(opener.calls.count(self.robots),1)

    def test_first_disallowed_target_switches_to_per_page_checks(self):
        opener = FakeOpener(robots=b"User-agent: *\nDisallow: /private/")
        with self.assertRaises(AccessDenied):
            self.fetch(SOURCE+"private/blocked", opener)
        self.fetch(URL, opener)
        with self.assertRaises(AccessDenied):
            self.fetch(SOURCE+"private/another", opener)
        self.assertEqual(opener.calls, [self.robots, self.robots, URL, self.robots])

    def test_new_source_and_new_scan_have_separate_cache(self):
        opener = FakeOpener()
        origin = "https://example.test/"
        self.db.execute("INSERT INTO sources(official_url,access_status) VALUES (?, 'approved')", (origin,))
        sid = self.db.execute("SELECT id FROM sources WHERE official_url=?", (origin,)).fetchone()[0]
        with patch("opera_atlas.controlled_fetch.build_opener", return_value=opener):
            scan = ScanFetch(fetch_official_html)
            for url in (URL, URL+"-new1", URL+"-new2"):
                scan(self.db, source_id=1, url=url, network_enabled=True)
            scan(self.db, source_id=sid, url=origin+"event", network_enabled=True)
            self.assertEqual(scan.robots_reused, 2)
            fresh = ScanFetch(fetch_official_html)
            fresh(self.db, source_id=1, url=URL+"-new3", network_enabled=True)
        self.assertEqual(opener.calls.count(self.robots), 2)
        self.assertEqual(opener.calls.count(origin+"robots.txt"), 1)

    def test_http_denial_is_not_retried_even_with_valid_robots_cache(self):
        class Denied(FakeOpener):
            def open(self, request, timeout=None):
                if request.full_url == URL+"new":
                    self.calls.append(request.full_url)
                    raise HTTPError(request.full_url, 403, "denied", {}, None)
                return super().open(request, timeout)
        opener = Denied()
        self.fetch(URL, opener)
        with self.assertRaises(FetchUnavailable):
            self.fetch(URL+"new", opener)
        self.assertEqual(opener.calls, [self.robots, URL, URL+"new"])

    def test_serial_acquisition_policy_helper_is_scoped_to_one_run(self):
        from opera_atlas.controlled_fetch import scoped_robots_fetcher
        opener=FakeOpener()
        with patch("opera_atlas.controlled_fetch.build_opener",return_value=opener):
            scoped=scoped_robots_fetcher()
            for u in (URL,URL+"-new"):
                scoped(self.db,source_id=1,url=u,network_enabled=True)
            scoped_robots_fetcher()(self.db,source_id=1,url=URL+"-next-scan",network_enabled=True)
        self.assertEqual(opener.calls,[self.robots,URL,URL+"-new",self.robots,URL+"-next-scan"])
        custom=lambda *a,**kw:None
        self.assertIs(scoped_robots_fetcher(custom),custom)

    def test_santa_cecilia_scans_all_new_detail_pages_and_records_reuse(self):
        import json
        from scripts.discover_season_indexes import CONFIG, scan
        from opera_atlas.santa_cecilia_opera import INDEX, ORIGIN, KEY, calendar_page, MAX_PAGES
        from tests.test_santa_cecilia_opera import detail, SantaCeciliaTests
        title, author = "La città di vetro", "Elena Futura"
        new_url = ORIGIN + "concerto/citta-di-vetro/"
        others = [ORIGIN + f"concerto/sinfonico-{i}/" for i in range(12)]
        urls = [new_url] + others
        index = '<div class="archiveConcert" id="archiveReplace">' + "".join(
            f'<article class="replicaLoop"><h3 class="titolo"><a href="{u}">evento</a></h3></article>'
            for u in urls) + "</div>"
        html = {INDEX: index, calendar_page(MAX_PAGES): index}
        html[new_url] = (f'<h1 class="postTitle">Opera: {title}</h1>' +
            detail(title=title, composer=author).replace(SantaCeciliaTests.url, new_url)
            .replace("20261021", "20280303"))
        for u in others:
            html[u] = detail(classification="concerto").replace(SantaCeciliaTests.url, u)
        class Pages:
            def __init__(self): self.calls = []
            def open(self, request, timeout=None):
                target=request.full_url
                self.calls.append(target)
                if target == ORIGIN+"robots.txt":
                    return Response(b"User-agent: *\nAllow: /\n", content_type="text/plain")
                return Response(html[target].encode())
        config = json.loads(CONFIG.read_text())
        for denied in (False,True):
            with self.subTest(denied=denied):
                class PolicyPages(Pages):
                    def open(self, request, timeout=None):
                        if denied and request.full_url == ORIGIN+"robots.txt":
                            self.calls.append(request.full_url)
                            return Response(b"User-agent: *\nDisallow: /concerto/sinfonico-0/\n",
                                            content_type="text/plain")
                        return super().open(request,timeout)
                opener=PolicyPages()
                with patch("opera_atlas.controlled_fetch.build_opener", return_value=opener):
                    candidates, status = scan(config, {"schema_version":1,"candidates":[]},
                        network_enabled=True, check_next_season=False, source_keys={KEY},
                        measure_duration=True)
                if denied:
                    self.assertEqual(status[0]["status"],"partial_pagination")
                    self.assertEqual(status[0]["diagnostic"],"partial_page_access_denied")
                    self.assertEqual(status[0]["independent_pages_denied"],1)
                    self.assertNotIn(others[0],opener.calls)
                    self.assertGreater(opener.calls.count(ORIGIN+"robots.txt"),1)
                    self.assertEqual(set(opener.calls)-{ORIGIN+"robots.txt"},set(html)-{others[0]})
                else:
                    self.assertEqual(status[0]["status"],"success")
                    self.assertEqual(status[0]["robots_policy_reuses"],len(html)-1)
                    self.assertEqual(opener.calls.count(ORIGIN+"robots.txt"),1)
                    self.assertEqual(set(opener.calls)-{ORIGIN+"robots.txt"},set(html))
                self.assertIn(new_url,{row["official_url"] for row in candidates["candidates"]})
                self.assertTrue(set(others).isdisjoint({row["official_url"] for row in candidates["candidates"]}))
