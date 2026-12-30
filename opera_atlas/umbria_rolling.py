"""Evergreen first-party TLS season and annual public programme announcements.

Discover actual announcement links via the institution's public search. Never
invent an annual URL or use gallery/press-review/PDF titles as performances.
An observed, finished programme is a healthy monitored source, not a 404.
"""
from datetime import date
from html.parser import HTMLParser
import re
from urllib.parse import urlsplit, urljoin

from opera_atlas.national_detail_parser import clean, MONTHS
from opera_atlas.credited_work import identity, name_after
from opera_atlas.umbria_tour import HOST, VENUES, NUOVO
from opera_atlas.spoleto_tls_parser import DATE_ROW, WEEKDAY

INDEX = f"https://{HOST}/stagione-lirica/"
SEARCH = f"https://{HOST}/?s=stagione+lirica+sperimentale"
TITLE = re.compile(r"(?i)^(?:(\d{1,3})(?:a|ª|°|ma|esima)?\s+stagione lirica sperimentale\b|stagione lirica sperimentale\s+(20\d{2})\b)")
DATES = re.compile(DATE_ROW.pattern.replace("(?:ore|alle)", "(?:alle\\s+ore|ore|alle)"), re.I)
EXCLUDE = re.compile(r"(?i)\b(?:anteprima|scuole|scolastic[aohe]+|annullat[oaie]|rinviat[oaie]|cancellat[oaie])\b")
NONOPERA = re.compile(r"(?i)\b(?:liederabend|concerto|serata liederistica|balletto|conferenz[ae]|biglietteria|protagonisti|sostenitori)\b")


def announcement_url(url):
    p = urlsplit(url)
    return bool(p.scheme == "https" and p.netloc == HOST and not p.query and not p.fragment
                and re.fullmatch(r"/[a-z0-9-]*stagione-lirica-sperimentale[a-z0-9-]*/", p.path))


def season_page_year(html):
    headings = [clean(x) for x in re.findall(r"(?is)<h[12]\b[^>]*>(.*?)</h[12]>", html)]
    if not any(x.casefold() == "stagione lirica sperimentale" for x in headings):
        raise ValueError("TLS evergreen season identity missing")
    years = {int(m[1]) for x in headings if (m := re.fullmatch(r"(?i)Stagione\s+(20\d{2})", x))}
    if not years:
        raise ValueError("TLS evergreen season year missing")
    return max(years)


def search_announcements(html, min_year):
    h1 = [clean(x) for x in re.findall(r"(?is)<h1\b[^>]*>(.*?)</h1>", html)]
    if not any(re.search(r"(?i)risultati della ricerca per:\s*stagione lirica sperimentale", x) for x in h1):
        raise ValueError("TLS official search result identity missing")
    candidates = []
    for heading in re.findall(r"(?is)<h2\b[^>]*>(.*?)</h2>", html):
        title = clean(heading)
        match = TITLE.match(title)
        href = re.search(r'''(?is)\bhref=["']([^"']+)["']''', heading)
        if not match or not href:
            continue
        url = urljoin(INDEX, href[1])
        if not announcement_url(url):
            continue
        ordinal, year = match.groups()
        if year and int(year) < min_year:
            continue
        candidates.append((int(ordinal or 0), int(year or 0), url))
    if not candidates:
        raise ValueError("TLS official annual announcement not located")
    # Search relevance is not chronology. Retain the newest numbered edition
    # and any explicit current/newer year, bounded to four public articles.
    max_ordinal = max(x[0] for x in candidates)
    selected = list(dict.fromkeys(x[2] for x in candidates if x[1] or x[0] == max_ordinal))
    if len(selected) > 4:
        raise ValueError("TLS too many ambiguous annual announcements")
    return selected


class _Paragraphs(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.depth = 0
        self.current = None
        self.bold = 0
        self.em = 0
        self.rows = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "div":
            if self.depth:
                self.depth += 1
            elif "entry-content" in attrs.get("class", "").split():
                self.depth = 1
        if not self.depth:
            return
        if tag in ("p", "h2", "h3", "h4") and self.current is None:
            self.current = [tag, [], [], []]
        if self.current is not None:
            if tag in ("b", "strong"):
                self.bold += 1
            if tag in ("i", "em"):
                self.em += 1

    def handle_endtag(self, tag):
        if not self.depth:
            return
        if tag == "div":
            self.depth -= 1
        if self.current is not None:
            if tag in ("b", "strong"):
                self.bold = max(0, self.bold - 1)
            if tag in ("i", "em"):
                self.em = max(0, self.em - 1)
            if tag == self.current[0]:
                kind, txt, bold, em = self.current
                text = " ".join("".join(txt).split())
                bold_text = " ".join("".join(bold).split())
                italic = " ".join("".join(em).split())
                if text:
                    self.rows.append((text, kind != "p" or text == bold_text, italic))
                self.current = None
                self.bold = self.em = 0

    def handle_data(self, data):
        if self.current is not None:
            self.current[1].append(data)
            if self.bold:
                self.current[2].append(data)
            if self.em:
                self.current[3].append(data)


def announcement(html, url):
    if not announcement_url(url):
        raise ValueError("TLS unapproved annual announcement URL")
    titles = [clean(x) for x in re.findall(r"(?is)<h1\b[^>]*>(.*?)</h1>", html)]
    if len(titles) != 1 or not (match := TITLE.match(titles[0])):
        raise ValueError("TLS annual announcement title missing")
    p = _Paragraphs(); p.feed(html)
    if not p.rows or len(p.rows) < 3:
        raise ValueError("TLS annual announcement HTML body missing")
    explicit = {int(match[2])} if match[2] else set()
    lead = " ".join(x[0] for x in p.rows[:5])
    explicit.update(int(m) for m in re.findall(r"(?i)\b(?:dal|da)\s+\d{1,2}\s+\w+\s+(?:al|fino al)\s+\d{1,2}\s+\w+\s+(20\d{2})\b", lead))
    explicit.update(int(m) for m in re.findall(r"(?i)\bstagione lirica(?: sperimentale)?\s+(20\d{2})\b", lead))
    if len(explicit) != 1:
        raise ValueError("TLS annual programme year ambiguous")
    return explicit.pop(), p.rows


def _credit(title, text):
    # Only the title-adjacent first composer credit, not a librettist or a
    # quotation later in the article. The exact work text stays source-backed.
    pattern = re.escape(title) + r"(?i:\s*(?:[,.:–-]\s*)?[^.!?;]{0,90}?\bdi\s+)"
    match = re.search(pattern, text, re.I)
    if not match or re.search(r"(?i)\b(?:libretto|regia|direzione)\b", match[0]):
        raise ValueError("TLS explicit title-adjacent composer credit missing")
    return name_after(text, match.end())


def _mentions_venue(key, text):
    if key == NUOVO:
        return bool(re.search(r"(?i)\b(?:Teatro Nuovo Gian Carlo Menotti|Teatro Nuovo di Spoleto|Spoleto\s+Teatro Nuovo)\b", text))
    return VENUES[key][1].casefold() in text.casefold()


def parse_announcement(html, *, key, url, registry=None):
    year, paragraphs = announcement(html, url)
    _city, venue = VENUES[key]
    sections = []
    current = None
    for text, heading, italic in paragraphs:
        if heading and len(text) <= 150 and not DATES.search(text) and not re.search(r"(?i)\b(?:dal|quattro nuovi|prosegue la campagna)\b", text):
            if current:
                sections.append(current)
            current = (italic or text, [])
        elif current:
            current[1].append(text)
    if current:
        sections.append(current)
    result = {}
    for title, body in sections:
        if NONOPERA.search(title) or not body:
            continue
        rows = []
        for paragraph in body:
            if not DATES.search(paragraph) or not _mentions_venue(key, paragraph):
                continue
            # Parenthetical previews/school shows are excluded before binding
            # the explicitly named physical venue to the public date rows.
            paragraph = re.sub(r"\([^()]*\)", lambda m: "" if EXCLUDE.search(m[0]) else m[0], paragraph)
            for clause in paragraph.split(';'):
                if not _mentions_venue(key, clause) or not DATES.search(clause):
                    continue
                if EXCLUDE.search(clause):
                    continue
                other = [k for k in VENUES if k != key and _mentions_venue(k, clause)]
                if other or re.search(r"(?i)\bTeatro Mancinelli\b", clause) or (
                        key != NUOVO and re.search(r"(?i)\bTeatro Nuovo\b", clause)):
                    raise ValueError("TLS venue-date association ambiguous")
                for weekday, day, month, hour, minute in DATES.findall(clause):
                    dt = date(year, MONTHS[month.casefold()], int(day))
                    if dt.weekday() != WEEKDAY[weekday.casefold().replace("ì", "i")]:
                        raise ValueError("TLS narrative weekday and year mismatch")
                    rows.append((dt.isoformat(), f"{int(hour):02d}:{minute}"))
        if not rows:
            continue
        work, composer = identity(title, _credit(title, body[0]), registry)
        for day, clock in rows:
            slot = (day, clock)
            row = {"event_title": work, "composer": composer, "venue": venue, "date": day, "starts_at": clock}
            if slot in result and result[slot] != row:
                raise ValueError("TLS conflicting public slot")
            result[slot] = row
    return [result[slot] for slot in sorted(result)]


def scan_rolling(season_html, *, key, today, fetch, registry):
    """Successful verified scan with zero forthcoming slots is not a failure."""
    published_year = season_page_year(season_html)
    urls = search_announcements(fetch(SEARCH), published_year)
    from opera_atlas.index_fetch_reuse import independent_pages
    counts={"checked":0,"denied":0}
    pages=list(independent_pages(urls,fetch,counts))
    if not pages:
        from opera_atlas.controlled_fetch import AccessDenied
        raise AccessDenied("robots.txt denies access")
    editions = [(announcement(doc, url)[0], url, doc) for url, doc in pages]
    latest = max(x[0] for x in editions)
    if latest < published_year:
        raise ValueError("TLS published season has no verified annual HTML announcement")
    selected = [(url, doc) for year, url, doc in editions if year == latest]
    if len(selected) != 1:
        raise ValueError("TLS latest annual programme ambiguous")
    url, doc = selected[0]
    all_rows = {venue_key: parse_announcement(doc, key=venue_key, url=url, registry=registry)
                for venue_key in VENUES}
    if not any(all_rows.values()):
        raise ValueError("TLS annual announcement has no validated public regional slots")
    rows = all_rows[key]
    future = [row for row in rows if row["date"] >= today.isoformat()]
    # If the source names the venue and dates but could not parse them,
    # the parser raises rather than declaring the season empty.
    health={"programme_state":"announced" if future else "awaiting_official_programme",
            "observed_season_year":latest,"official_programme_url":url}
    if counts["denied"]:
        health.update({"pagination_complete":False,"diagnostic":"partial_page_access_denied",
                       "independent_pages_denied":counts["denied"],
                       "independent_pages_checked":counts["checked"]})
        if not future: health.pop("programme_state")
    return ([url] if future else []),health
