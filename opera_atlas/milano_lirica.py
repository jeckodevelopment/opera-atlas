"""Official Milan mixed-programme sources. Only explicitly full operas qualify.

Opera Breve, selections, musical theatre and concerts are never promoted.
The index discovers candidate detail URLs. A detail must independently supply
genre, composer, physical venue and an unambiguous dated local time.
"""
from datetime import datetime
import re
from urllib.parse import urljoin, urlsplit
from opera_atlas.asti_alfieri_parser import Reader

GREGORIANUM = "gregorianum-milano-rolling-opera"
GREGORIANUM_LOCATION = "/location/0131450573509/sala-gregorianum"

SOURCES = {
    GREGORIANUM: {
        "index": "https://www.mailticket.it" + GREGORIANUM_LOCATION,
        "host": "www.mailticket.it", "prefix": "/evento/",
        "venue": "Teatro Gregorianum",
    },
    "pime-milano-rolling-opera": {
        "index": "https://teatropime.it/stagione-pime",
        "host": "teatropime.it", "prefix": "/spettacolo/",
        "venue": "Teatro PIME",
    },
    "lirico-gaber-milano-rolling-opera": {
        "index": "https://teatroliricogiorgiogaber.it/stagione-2026-2027/",
        "host": "teatroliricogiorgiogaber.it", "prefix": "/produzione/",
        "venue": "Teatro Lirico Giorgio Gaber",
    },
}
EXCLUDED = re.compile(
    r"\b(?:riduzion[ei]|ridott[oaie]|selezion[ei]|opera\s+breve|"
    r"versione\s+(?:breve|ridotta)|opera\s+musical|musical|"
    r"concerto|antologia|estratti|pastiche)\b", re.I)
GENRE = re.compile(r"\b(?:opera\s+lirica|opera\s+in\s+(?:un[oa]?|due|tre|quattro|cinque)|"
                   r"dramma\s+(?:lirico|giocoso)|opera\s+buffa|opera\s+seria|melodramma)\b", re.I)
MONTHS = "gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre".split()
DATE = re.compile(r"\b(\d{1,2})\s+("+"|".join(MONTHS)+r")\s+(20\d{2})\b", re.I)
CLOCK = re.compile(r"\b(?:ore\s*)?([01]?\d|2[0-3])[:.,]([0-5]\d)\b", re.I)
CREDIT = re.compile(r"\bMusica\s+di\s+([A-ZÀ-Ž][A-Za-zÀ-ÿ.'’\-]+(?:\s+[A-ZÀ-Ž][A-Za-zÀ-ÿ.'’\-]+){1,4})")


def eligible_detail(key, url):
    if key not in SOURCES:
        return False
    source = SOURCES[key]
    u = urlsplit(url)
    if key == GREGORIANUM:
        return bool(u.scheme == "https" and u.netloc == source["host"]
                    and not u.query and not u.fragment
                    and re.fullmatch(r"/evento/[0-9]+/[a-z0-9-]+", u.path))
    return (u.scheme == "https" and u.hostname == source["host"]
            and u.port is None and not u.username and not u.password
            and not u.query and not u.fragment
            and bool(re.fullmatch(re.escape(source["prefix"])+r"[a-z0-9-]+/?", u.path)))


def valid_index(key, url):
    if key not in SOURCES:
        return False
    if key == "lirico-gaber-milano-rolling-opera":
        u = urlsplit(url)
        match = re.fullmatch(r"/stagione-(20\d{2})-(20\d{2})/", u.path)
        return bool(u.scheme == "https" and u.hostname == SOURCES[key]["host"]
                    and not u.query and not u.fragment and u.port is None
                    and not u.username and match and 2026 <= int(match[1]) < 2099
                    and int(match[2]) == int(match[1])+1)
    return url == SOURCES[key]["index"]


def extract_index(key, html, *, url, min_links=1):
    if key not in SOURCES or not valid_index(key,url):
        raise ValueError("unapproved Milan season index")
    if key == GREGORIANUM:
        from html.parser import HTMLParser
        class LocationEvents(HTMLParser):
            def __init__(self):
                super().__init__(convert_charrefs=True)
                self.depth = 0
                self.links = set()
            def handle_starttag(self, tag, attrs):
                attrs = dict(attrs)
                if tag == "div":
                    if self.depth:
                        self.depth += 1
                    elif "artist-event-item" in attrs.get("class", "").split():
                        self.depth = 1
                if self.depth and tag == "a":
                    target = urljoin(url, attrs.get("href", ""))
                    if eligible_detail(key, target):
                        self.links.add(target)
            def handle_endtag(self, tag):
                if tag == "div" and self.depth:
                    self.depth -= 1
        parser = LocationEvents()
        parser.feed(html)
        if len(parser.links) < min_links:
            raise ValueError("Gregorianum location events missing")
        return sorted(parser.links)
    reader = Reader()
    reader.feed(html)
    links = sorted({target for href in reader.links
                    if eligible_detail(key, target := urljoin(url, href))})
    if len(links) < min_links:
        raise ValueError("Milan season index missing or changed")
    return links


def parse_detail(key, url, html):
    if not eligible_detail(key, url):
        raise ValueError("unapproved Milan detail")
    if key == GREGORIANUM:
        return parse_gregorianum_ticket(html)
    reader = Reader()
    reader.feed(html)
    title = " ".join(reader.h1).strip()
    if not 2 <= len(title) <= 140:
        raise ValueError("missing Milan production heading")
    visible = " ".join(reader.parts)
    heading = visible.find(title)
    if heading < 0:
        raise ValueError("missing Milan heading")
    primary = visible[heading + len(title):heading + len(title) + 1800]
    # Require an explicit opera classification close to the title. Reject
    # reductions even if the underlying work is an opera.
    if EXCLUDED.search(title + " " + primary) or not GENRE.search(primary[:600]):
        raise ValueError("Milan event is reduced or not a verified opera")
    credits = CREDIT.findall(primary[:900])
    if len(credits) != 1:
        raise ValueError("missing or ambiguous Milan composer")
    venue = SOURCES[key]["venue"]
    if venue.casefold() not in visible.casefold():
        raise ValueError("missing Milan venue")
    # Dates without an explicit year or clock remain unverified. Never infer
    # an entire run from a start/end range.
    slots = set()
    for match in DATE.finditer(primary[:900]):
        tail = primary[match.end():match.end()+45]
        clock = CLOCK.search(tail)
        if not clock or re.search(r"\b(?:dal|al)\b", tail, re.I):
            continue
        stamp = datetime(int(match[3]), MONTHS.index(match[2].lower())+1,
                         int(match[1]), int(clock[1]), int(clock[2]))
        slots.add((stamp.date().isoformat(), stamp.strftime("%H:%M")))
    if not slots:
        raise ValueError("missing explicit Milan performance date and time")
    return title, credits[0].strip(), venue, sorted(slots)

def parse_gregorianum(html):
    """Municipal programme: bind only explicit title, composer, day and start."""
    reader = Reader()
    reader.feed(html)
    visible = " ".join(reader.parts)
    if "Teatro Gregorianum" not in visible:
        return []
    # The municipal listing sometimes omits the clock for later dates.
    # Such dates are kept in the reviewed ticket snapshot until verified.
    pattern = re.compile(
        r"\b(\d{2})/(\d{2})/(20\d{2})\s+ore\s+([01]?\d|2[0-3]):([0-5]\d)"
        r"(?:\s*[-–]\s*\d{1,2}:\d{2})?\s*:\s*[\u201c\x22']"
        r"([^\u201c\u201d\x22']{2,100})[\u201d\x22']\s+di\s+([^,.;]{3,70})", re.I)
    rows = []
    for m in pattern.finditer(visible):
        day, month, year, hour, minute = map(int, m.groups()[:5])
        try:
            stamp = datetime(year, month, day, hour, minute)
        except ValueError:
            continue
        title, composer = m[6].strip(), m[7].strip()
        # The municipality uses the Italian title of Mozart's opera.
        if title.casefold() == "il flauto magico" and composer.casefold() == "wolfgang amadeus mozart":
            title = "Die Zauberflöte"
        # Tosca was advertised as a nearly integral edition. Exclude it,
        # along with any unreviewed title, until full staging is confirmed.
        allowed = {("Il barbiere di Siviglia", "Gioachino Rossini")}
        if (title, composer) not in allowed:
            continue
        rows.append((title, composer, "Teatro Gregorianum",
                     stamp.date().isoformat(), stamp.strftime("%H:%M")))
    return list(dict.fromkeys(rows))


def parse_gregorianum_ticket(html):
    """Read the authorized ticket page, including source-credited new operas."""
    import json
    from html import unescape
    from pathlib import Path
    from opera_atlas.national_detail_parser import clean
    from opera_atlas.work_identity import canonical_title

    def field(pattern):
        match = re.search(pattern, html, re.I | re.S)
        if not match:
            raise ValueError("missing Gregorianum ticket field")
        return clean(unescape(match[1])).strip()

    title = field(r'<h1[^>]*id="titolo-man"[^>]*>(.*?)</h1>')
    credit = field(r'<h2[^>]*id="h2mansottot"[^>]*>(.*?)</h2>')
    if not credit.casefold().startswith("di ") or EXCLUDED.search(title):
        raise ValueError("Gregorianum reduced or uncredited work")
    venue = field(r'(<div class="nw_cntr">.*?</div>)')
    if "Sala Gregorianum" not in venue or "Via Lodovico Settala" not in venue:
        raise ValueError("Gregorianum physical venue missing")
    if GREGORIANUM_LOCATION not in html:
        raise ValueError("Gregorianum location link missing")
    # Match the ticket seller's abbreviated composer against the canonical
    # work and its reviewed multilingual aliases. Unknown works stay in review.
    registry = json.loads((Path(__file__).resolve().parents[1] /
                           "data/identity-registry.json").read_text())
    def words(value):
        return re.findall(r"[A-Za-zÀ-ÿ]+", value.casefold())
    def matches_credit(composer):
        actual, expected = words(credit[3:]), words(composer)
        return bool(actual and len(actual) <= len(expected)
                    and actual[-1] == expected[-1]
                    and all(a == b or (len(a) == 1 and b.startswith(a))
                            for a, b in zip(actual[:-1], expected[:-1]))
                    and len(actual) == len(expected))
    matches = [w for w in list(registry["works"].values()) +
               list(registry.get("reserved_works", {}).values())
               if matches_credit(w["composer"]) and
               canonical_title(title.title() if title.isupper() else title,
                               w["composer"]).casefold() == w["title"].casefold()]
    if len(matches) == 1:
        work_title, composer = matches[0]["title"], matches[0]["composer"]
    elif len(matches) > 1:
        raise ValueError("Gregorianum work identity ambiguous")
    else:
        # A new work cannot be recognized by its existing catalog entry.
        # Require explicit opera genre and no reduction in the local event
        # body; retain the exact credit for independent editorial research.
        from opera_atlas.credited_work import identity, name_after
        local = re.search(r'<h2[^>]*id="h2mansottot"[^>]*>.*?</h2>(.*?)<div class="nw_cntr">',html,re.I|re.S)
        body = clean(local[1]) if local else ""
        if not GENRE.search(body) or EXCLUDED.search(body):
            raise ValueError("Gregorianum work requires independent verification")
        actual = credit[3:].strip()
        composer = name_after(actual, 0)
        if composer != actual.rstrip("."):
            raise ValueError("Gregorianum composer credit ambiguous")
        work_title, composer = identity(title, composer, None)
    day = field(r'<p>\s*(?:luned[iì]|marted[iì]|mercoled[iì]|gioved[iì]|venerd[iì]|sabato|domenica)\s+(\d{2}/\d{2}/20\d{2})\s*</p>')
    clock_match = re.search(r'Inizio:\s*([01]?\d|2[0-3]):([0-5]\d)', html, re.I)
    if not clock_match:
        raise ValueError("Gregorianum start time missing")
    when = datetime.strptime(day, "%d/%m/%Y").date().isoformat()
    return work_title, composer, "Teatro Gregorianum", [
        (when, f"{int(clock_match[1]):02d}:{clock_match[2]}")]
