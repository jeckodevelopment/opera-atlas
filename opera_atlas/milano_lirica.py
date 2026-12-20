"""Official Milan mixed-programme sources. Only explicitly full operas qualify.

Opera Breve, selections, musical theatre and concerts are never promoted.
The index discovers candidate detail URLs. A detail must independently supply
genre, composer, physical venue and an unambiguous dated local time.
"""
from datetime import datetime
import re
from urllib.parse import urljoin, urlsplit
from opera_atlas.asti_alfieri_parser import Reader

SOURCES = {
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
