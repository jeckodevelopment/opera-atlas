"""Follow official Fenice opera-category pagination, not a title allowlist."""
from html.parser import HTMLParser
import re
from urllib.parse import urljoin, urlsplit

MAX_PAGES = 20


class _Links(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links = []

    def handle_starttag(self, tag, attrs):
        if tag in ("a", "link"):
            href = dict(attrs).get("href")
            if href:
                self.links.append(href)


def page_links(index_url, html):
    base = urlsplit(index_url)
    if (base.scheme != "https" or base.netloc != "www.teatrolafenice.it"
            or not re.fullmatch(r"/event-category/opera-20\d{2}-\d{2}/", base.path)):
        raise ValueError("unapproved Fenice opera archive")
    parser = _Links()
    parser.feed(html)
    result = set()
    for href in parser.links:
        parsed = urlsplit(urljoin(index_url, href))
        if (parsed.scheme != base.scheme or parsed.netloc != base.netloc
                or parsed.query or parsed.fragment):
            continue
        match = re.fullmatch(re.escape(base.path) + r"page/([1-9]\d*)/?", parsed.path)
        if match and len(match[1]) <= 4 and int(match[1]) > 1:
            result.add((int(match[1]), index_url + "page/" + match[1] + "/"))
    return result


def collect_pages(index_url, html, links, fetch, extract, recoverable):
    """Use only pagination actually advertised by the selected archive.

    A failed later page never erases verified links or reports full coverage.
    """
    all_links = set(links)
    pending = page_links(index_url, html)
    visited = set()
    failed = False
    checked = 1
    while pending - visited and len(visited) < MAX_PAGES - 1:
        target = min(pending - visited)
        visited.add(target)
        if target[0] > MAX_PAGES:
            failed = True
            continue
        try:
            body = fetch(target[1])
            more = extract(target[1], body)
            pending.update(page_links(index_url, body))
            all_links.update(more)
            checked += 1
        except recoverable:
            failed = True
    complete = not failed and not (pending - visited)
    return sorted(all_links), {"pages_checked": checked, "pagination_complete": complete,
        **({} if complete else {"diagnostic": "fenice_archive_pagination_incomplete"})}
