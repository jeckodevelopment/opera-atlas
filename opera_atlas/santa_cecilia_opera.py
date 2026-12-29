"""Santa Cecilia's public concert calendar, restricted to complete operas.

The calendar contains many non-opera concerts. Each linked production must
independently identify a work, composer, venue and individual showtimes.
"""
from datetime import datetime
from functools import lru_cache
from html import unescape
from html.parser import HTMLParser
import json
from pathlib import Path
import re
from urllib.parse import parse_qs, urlsplit

from opera_atlas.credited_work import identity

KEY = "roma-santa-cecilia-rolling-opera"
ORIGIN = "https://santacecilia.it/"
INDEX = ORIGIN + "concerti/calendario-concerti/"
VENUE = "Auditorium Parco della Musica Ennio Morricone"
MAX_PAGES = 16


class NotOpera(ValueError):
    pass


def calendar_page(page):
    if not 1 <= page <= MAX_PAGES:
        raise ValueError("invalid Santa Cecilia calendar page")
    return INDEX if page == 1 else INDEX + "?more=1&pg=" + str(page)


def eligible_detail(url):
    p = urlsplit(url)
    return (p.scheme == "https" and p.netloc == "santacecilia.it"
            and not p.query and not p.fragment
            and bool(re.fullmatch(r"/concerto/[a-z0-9-]+/", p.path)))


class CalendarReader(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.cards = 0
        self.links = set()
        self.heading = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        classes = a.get("class", "").split()
        if tag == "article" and "replicaLoop" in classes:
            self.cards += 1
        if tag == "h3" and "titolo" in classes:
            self.heading = True
        if tag == "a" and self.heading:
            p = urlsplit(a.get("href", ""))
            url = p._replace(query="", fragment="").geturl()
            if eligible_detail(url):
                self.links.add(url)

    def handle_endtag(self, tag):
        if tag == "h3":
            self.heading = False


def extract_index(html):
    if "archiveConcert" not in html or "archiveReplace" not in html:
        raise ValueError("Santa Cecilia calendar structure missing")
    reader = CalendarReader()
    reader.feed(html)
    if not reader.cards or not reader.links:
        raise ValueError("Santa Cecilia calendar cards missing")
    return sorted(reader.links), reader.cards


class CreditReader(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.paragraphs = []
        self.current = None

    def handle_starttag(self, tag, attrs):
        if tag == "p":
            self.current = []
        elif tag == "br" and self.current is not None:
            self.current.append(" ")

    def handle_endtag(self, tag):
        if tag == "p" and self.current is not None:
            self.paragraphs.append(" ".join("".join(self.current).split()))
            self.current = None

    def handle_data(self, data):
        if self.current is not None:
            self.current.append(data)


@lru_cache(maxsize=1)
def _registry():
    path = Path(__file__).resolve().parents[1] / "data/identity-registry.json"
    return json.loads(path.read_text(encoding="utf-8"))


def parse_detail(html, *, url, registry=None):
    if not eligible_detail(url):
        raise ValueError("unapproved Santa Cecilia URL")
    if 'rel="canonical" href="' + url + '"' not in html:
        raise ValueError("Santa Cecilia canonical URL missing")
    if "specificheProgramma" not in html or "Date e orari" not in html:
        raise ValueError("Santa Cecilia programme structure missing")
    programme = html.split("specificheProgramma", 1)[1].split("Date e orari", 1)[0]
    reader = CreditReader()
    reader.feed(programme)
    text = " ".join(reader.paragraphs)
    if not re.search(r"(?i)\b(?:opera in forma (?:scenica|di concerto)|opera lirica|in forma scenica)\b", text):
        raise NotOpera("complete opera classification missing")
    if re.search(r"(?i)\b(?:riduzione|estratti|estratto|selezione|scene da|scuole|famiglie|laboratorio|annullato|rinviato)\b", text):
        raise NotOpera("excluded programme")
    header = html.split("specificheProgramma", 1)[0]
    if not re.search(r'(?i)class="luogoTxt"[^>]*>.*?Sala Santa Cecilia', header, re.S):
        raise NotOpera("different venue")
    registry = registry or _registry()
    matches = []
    first = reader.paragraphs[:4]
    for work in registry["works"].values():
        title, composer = work["title"], work["composer"]
        surname = composer.split()[-1]
        if any(re.search(r"(?i)(?<!\w)" + re.escape(title) + r"(?!\w)", p)
               and re.search(r"(?i)(?<!\w)" + re.escape(surname) + r"(?!\w)", p)
               for p in first):
            matches.append((title, composer))
    if len(matches) == 1:
        title, composer = identity(*matches[0], registry)
    elif not matches:
        # A new work may not yet be in the canonical registry. Require an
        # explicit title in the page heading and a full composer credit.
        heading = re.search(r'<h1[^>]*class="[^"]*postTitle[^"]*"[^>]*>(.*?)</h1>', html, re.S)
        label = unescape(re.sub(r"<[^>]+>", "", heading[1])) if heading else ""
        if ":" not in label:
            raise NotOpera("unique credited complete work missing")
        title = label.split(":", 1)[1].split("/")[0].strip()
        try:
            # The programme prints the credited name in a strong
            # block before the work title, not a flattened phrase that can
            # absorb the title's first word into the composer's name.
            from opera_atlas.credited_work import name_after
            credits=set()
            for paragraph in re.findall(r"(?is)<p\b[^>]*>(.*?)</p>",programme)[:4]:
                labels=re.findall(r"(?is)<strong\b[^>]*>(.*?)</strong>",paragraph)
                if len(labels)!=1:
                    continue
                visible=unescape(re.sub(r"<[^>]+>"," ",paragraph))
                if not re.search(re.escape(title),visible,re.I):
                    continue
                label=unescape(re.sub(r"<[^>]+>"," ",labels[0])).strip()
                label=re.sub(r"(?i)^musica\s+di\s+","",label)
                given=name_after(label,0)
                if given==label.rstrip("."):
                    credits.add(given)
            if len(credits)!=1:
                raise ValueError("unique programme composer missing")
            title, composer = identity(title,credits.pop(),registry)
        except ValueError as exc:
            raise NotOpera("unique credited complete work missing") from exc
    else:
        raise NotOpera("ambiguous credited work")
    section = html.split("Date e orari", 1)[1].split("</section>", 1)[0]
    dates = set()
    for raw in re.findall(r'href="([^"]*google\.com/calendar/render\?[^"]+)"', section):
        q = parse_qs(urlsplit(unescape(raw)).query)
        if q.get("ctz") != ["Europe/Rome"] or len(q.get("dates", [])) != 1:
            continue
        stamp = q["dates"][0].split("/")[0]
        if not re.fullmatch(r"20\d{6}T\d{6}", stamp):
            raise ValueError("invalid Santa Cecilia showtime")
        dt = datetime.strptime(stamp, "%Y%m%dT%H%M%S")
        dates.add((dt.date().isoformat(), dt.strftime("%H:%M")))
    if not dates:
        raise ValueError("Santa Cecilia showtimes missing")
    return title, composer, VENUE, sorted(dates)


def published_detail_alias(production):
    """Return the Italian calendar URL for a published English detail page."""
    url = production.get("source_url", "")
    if (production.get("venue") != VENUE or production.get("municipality") != "Roma"
            or not production.get("title") or not production.get("composer")
            or not production.get("dates") or not isinstance(url, str)
            or not url.startswith(ORIGIN + "en/")):
        return None
    alias = ORIGIN + url[len(ORIGIN + "en/"):]
    return alias if eligible_detail(alias) else None
