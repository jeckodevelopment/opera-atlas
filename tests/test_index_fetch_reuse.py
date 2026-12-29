"""Exact shared sources reuse one bounded fetch, never masquerading as success."""
import unittest
from opera_atlas.controlled_fetch import FetchUnavailable, FetchResult, AccessDenied
from opera_atlas.index_fetch_reuse import ScanFetch
from opera_atlas.db import connect, migrate

URL="https://example.test/events/"

class ScanFetchTests(unittest.TestCase):
    def setUp(self):
        self.db=connect()
        migrate(self.db)
        self.db.execute("INSERT OR IGNORE INTO sources(official_url,access_status) VALUES (?, 'approved')",("https://example.test/",))
        self.sid=self.db.execute("SELECT id FROM sources WHERE official_url=?",("https://example.test/",)).fetchone()["id"]
        self.calls=[]
    def tearDown(self):
        self.db.close()

    def success(self, db, *, source_id, url, network_enabled):
        self.calls.append(url)
        return FetchResult(url,"<html/>","a"*64,7)

    def test_exact_url_shared_only_within_run(self):
        fetch=ScanFetch(self.success)
        for _ in range(2):
            fetch(self.db,source_id=self.sid,url=URL,network_enabled=True)
        self.assertEqual(self.calls,[URL])
        self.assertEqual(fetch.reused,1)
        ScanFetch(self.success)(self.db,source_id=self.sid,url=URL,network_enabled=True)
        self.assertEqual(self.calls,[URL,URL])

    def test_failure_retains_class_and_next_cycle_retries(self):
        def fail(db, *, source_id,url,network_enabled):
            self.calls.append(url)
            raise FetchUnavailable("page unavailable",category="timeout",status_code=503)
        fetch=ScanFetch(fail)
        for _ in range(2):
            with self.assertRaises(FetchUnavailable) as err:
                fetch(self.db,source_id=self.sid,url=URL,network_enabled=True)
            self.assertEqual((err.exception.category,err.exception.status_code),("timeout",503))
        self.assertEqual(self.calls,[URL])
        with self.assertRaises(FetchUnavailable):
            ScanFetch(fail)(self.db,source_id=self.sid,url=URL,network_enabled=True)
        self.assertEqual(self.calls,[URL,URL])

    def test_new_url_is_not_suppressed_by_previous_failure(self):
        def maybe(db,*,source_id,url,network_enabled):
            if url==URL: raise FetchUnavailable("page unavailable",category="timeout")
            return self.success(db,source_id=source_id,url=url,network_enabled=network_enabled)
        fetch=ScanFetch(maybe)
        with self.assertRaises(FetchUnavailable):
            fetch(self.db,source_id=self.sid,url=URL,network_enabled=True)
        result=fetch(self.db,source_id=self.sid,url=URL+"next",network_enabled=True)
        self.assertEqual(result.url,URL+"next")

    def test_no_cached_success_after_approval_removed_or_network_disabled(self):
        def controlled(db,*,source_id,url,network_enabled):
            approved=db.execute("SELECT access_status FROM sources WHERE id=?",(source_id,)).fetchone()["access_status"]
            if approved!="approved" or not network_enabled: raise AccessDenied("denied")
            return self.success(db,source_id=source_id,url=url,network_enabled=True)
        fetch=ScanFetch(controlled)
        fetch(self.db,source_id=self.sid,url=URL,network_enabled=True)
        with self.assertRaises(AccessDenied):
            fetch(self.db,source_id=self.sid,url=URL,network_enabled=False)
        self.db.execute("UPDATE sources SET access_status='blocked' WHERE id=?",(self.sid,))
        with self.assertRaises(AccessDenied):
            fetch(self.db,source_id=self.sid,url=URL,network_enabled=True)
        self.assertEqual(self.calls,[URL])

    def test_memory_budget(self):
        fetch=ScanFetch(self.success,max_entries=1,max_bytes=10)
        for url in (URL,URL+"next",URL):
            fetch(self.db,source_id=self.sid,url=url,network_enabled=True)
        self.assertEqual(self.calls,[URL,URL+"next",URL])

if __name__=="__main__":
    unittest.main()
