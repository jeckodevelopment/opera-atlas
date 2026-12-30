"""One acquisition-run cache for identical approved index/page requests.

The same regional calendar can serve several logical connectors. Each still
parses its own scope; only the HTTP observation is shared. Failed requests
remain failures, not successful cached content. No cross-run persistence or
new network authorization is introduced.
"""
from __future__ import annotations

from collections import OrderedDict

from opera_atlas.controlled_fetch import AccessDenied, FetchUnavailable, RobotsPolicyCache, fetch_official_html


class ScanFetch:
    def __init__(self, fetcher, *, max_entries=32, max_bytes=16_000_000):
        self.fetcher = fetcher
        self.robots_cache = RobotsPolicyCache() if fetcher is fetch_official_html else None
        self.max_entries = max_entries
        self.max_bytes = max_bytes
        self._entries = OrderedDict()
        self._bytes = 0
        self.reused = 0

    @property
    def robots_reused(self):
        return self.robots_cache.reused if self.robots_cache is not None else 0

    def _remember(self, key, value, size):
        if size > self.max_bytes:
            return
        while self._entries and (len(self._entries) >= self.max_entries
                                 or self._bytes + size > self.max_bytes):
            _, (_, removed) = self._entries.popitem(last=False)
            self._bytes -= removed
        self._entries[key] = (value, size)
        self._bytes += size

    def __call__(self, db, *, source_id, url, network_enabled):
        if not network_enabled:
            return self.fetcher(db, source_id=source_id, url=url, network_enabled=False)
        source = db.execute("SELECT official_url,access_status FROM sources WHERE id=?",
                            (source_id,)).fetchone()
        if source is None or source["access_status"] != "approved":
            # Never serve a cached result after approval is withdrawn.
            return self.fetcher(db, source_id=source_id, url=url, network_enabled=True)
        key = (source_id, source["official_url"], url)
        if key in self._entries:
            result, _ = self._entries[key]
            self._entries.move_to_end(key)
            self.reused += 1
            if isinstance(result, tuple):
                message, status, category = result
                raise FetchUnavailable(message, status_code=status, category=category)
            return result
        try:
            opts = {"robots_cache": self.robots_cache} if self.robots_cache is not None else {}
            result = self.fetcher(db, source_id=source_id, url=url, network_enabled=True, **opts)
        except FetchUnavailable as exc:
            # The controlled fetch has already performed its bounded retry.
            # Do not repeat that exact failed request for a second logical
            # connector in this cycle. A new cycle tries again normally.
            if exc.category is not None:
                self._remember(key, (str(exc), exc.status_code, exc.category), 0)
            raise
        self._remember(key, result, result.byte_count)
        return result


def independent_pages(urls, fetch, counts):
    """Continue independently discovered pages after explicit robots denial.

    No alternative URL is fabricated for the denied page. Other known URLs
    are checked separately; coverage is reported as partial by the caller.
    """
    for url in urls:
        try:
            page = fetch(url)
        except AccessDenied as exc:
            if str(exc) != "robots.txt denies access":
                raise
            counts["denied"] += 1
            continue
        counts["checked"] += 1
        yield url, page
