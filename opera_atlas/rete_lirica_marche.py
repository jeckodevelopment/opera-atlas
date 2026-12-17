"""Read the Foundation's public production pages, keeping youth previews separate."""
from __future__ import annotations

import re
from datetime import datetime
from urllib.parse import urlsplit

from opera_atlas.national_detail_parser import clean

HOST = "www.fondazioneliricamarche.it"
PRODUCTIONS = {
    "/don-giovanni/": ("Don Giovanni", "Wolfgang Amadeus Mozart"),
    "/lucia-di-lammermoor/": ("Lucia di Lammermoor", "Gaetano Donizetti"),
}
VENUES = {
    "Fano": "Teatro della Fortuna",
    "Fermo": "Teatro dell’Aquila",
    "Ascoli Piceno": "Teatro Ventidio Basso",
}
DATE = re.compile(r"(?i)\b(\d{1,2}/\d{1,2}/20\d{2})\s+ore\s+([0-2]?\d)[.:]([0-5]\d)\b")


def parse_production(html: str, url: str) -> list[tuple[str, str, str, str]]:
    parsed = urlsplit(url)
    if (parsed.scheme != "https" or parsed.netloc != HOST or parsed.query
            or parsed.fragment or parsed.path not in PRODUCTIONS):
        raise ValueError("unapproved Marche production URL")
    title, composer = PRODUCTIONS[parsed.path]
    text = clean(html).replace("'", "’")
    start = re.search(re.escape(title) + r"\s+di\s+" + re.escape(composer), text, re.I)
    if not start:
        raise ValueError("production and composer not verified")
    section = text[start.end():]
    # Only the schedule preceding the cast is considered.
    cast = re.search(r"\bCast\b", section, re.I)
    if not cast:
        raise ValueError("missing production schedule boundary")
    section = section[:cast.start()]
    headings = []
    for city, venue in VENUES.items():
        match = re.search(re.escape(city) + r"\s+" + re.escape(venue), section, re.I)
        if match:
            headings.append((match.start(), match.end(), city, venue))
    headings.sort()
    if not headings or len({h[2] for h in headings}) != len(headings):
        raise ValueError("unverified Marche venues")
    result = []
    for i, (_, end, city, venue) in enumerate(headings):
        block = section[end:headings[i+1][0] if i+1 < len(headings) else len(section)]
        # Exclude reserved previews even if the public performance is absent.
        block = re.split(r"(?i)\banteprima\b", block, maxsplit=1)[0]
        matches = list(DATE.finditer(block))
        if len(matches) != 1:
            raise ValueError("ambiguous public performance")
        day, hour, minute = matches[0].groups()
        stamp = datetime.strptime(day + " " + hour + ":" + minute, "%d/%m/%Y %H:%M")
        result.append((venue, city, stamp.date().isoformat(), stamp.strftime("%H:%M")))
    return result

# The homepage links the currently presented productions through the
# "Maggiori dettagli" anchors. The archive and news links are not followed.
ROLLING_KEYS = {
    "rete-marche-rolling-fano": ("Fano", VENUES["Fano"]),
    "rete-marche-rolling-fermo": ("Fermo", VENUES["Fermo"]),
    "rete-marche-rolling-ascoli": ("Ascoli Piceno", VENUES["Ascoli Piceno"]),
}
INDEX_URL = "https://" + HOST + "/"


def eligible_detail(url: str) -> bool:
    parsed = urlsplit(url)
    return (parsed.scheme == "https" and parsed.netloc == HOST
            and not parsed.query and not parsed.fragment
            and bool(re.fullmatch(r"/[a-z0-9]+(?:-[a-z0-9]+)*/", parsed.path))
            and parsed.path not in {"/news/", "/contatti/", "/rete-lirica-academy/"})


def extract_index(html: str, *, url: str, min_links: int) -> list[str]:
    from html.parser import HTMLParser
    from urllib.parse import urljoin

    if url != INDEX_URL:
        raise ValueError("unapproved Marche index")
    class Links(HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.href = None
            self.label = []
            self.urls = set()

        def handle_starttag(self, tag, attrs):
            if tag == "a":
                self.href = dict(attrs).get("href")
                self.label = []

        def handle_data(self, data):
            if self.href:
                self.label.append(data)

        def handle_endtag(self, tag):
            if tag == "a" and self.href:
                label = " ".join("".join(self.label).split()).casefold()
                target = urljoin(url, self.href)
                if label == "maggiori dettagli" and eligible_detail(target):
                    self.urls.add(target)
                self.href = None
    reader = Links()
    reader.feed(html)
    if len(reader.urls) < min_links:
        raise ValueError("Marche homepage production links not verified")
    return sorted(reader.urls)


def parse_rolling_detail(html: str, url: str, source_key: str):
    """Read explicit composer credits and public showtimes at the target theatre.

    Unknown page layouts fail closed. No title or composer is inferred from
    the URL, and an absent theatre never borrows another theatre's dates.
    """
    from html.parser import HTMLParser
    if source_key not in ROLLING_KEYS or not eligible_detail(url):
        raise ValueError("unapproved Marche detail")
    class Heading(HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.active = False
            self.headings = []
        def handle_starttag(self, tag, attrs):
            if tag == "h1":
                self.active = True
                self.headings.append("")
        def handle_data(self, data):
            if self.active:
                self.headings[-1] += data
        def handle_endtag(self, tag):
            if tag == "h1":
                self.active = False
    reader = Heading()
    reader.feed(html)
    if len(reader.headings) != 1:
        raise ValueError("ambiguous Marche production heading")
    title = " ".join(reader.headings[0].split())
    if not 2 <= len(title) <= 150:
        raise ValueError("invalid Marche production title")
    text = clean(html).replace("'", "’")
    heading = re.search(re.escape(title) + r"\s+(?:di|musica di)\s+(.+?)\s+"
                        r"(?=Fano\b|Fermo\b|Ascoli Piceno\b)", text, re.I)
    if not heading:
        raise ValueError("missing Marche composer credit")
    composer = heading[1].strip()
    if not re.fullmatch(r"[A-Za-zÀ-ÿ’ .-]{4,100}", composer):
        raise ValueError("ambiguous Marche composer credit")
    cast = re.search(r"\bCast\b", text[heading.end():], re.I)
    if not cast or not re.search(
            r"(?i)\b(?:dramma|opera|melodramma|commedia|tragedia|intermezzo)\b",
            text[heading.end()+cast.end():heading.end()+cast.end()+350]):
        raise ValueError("Marche staged opera genre not verified")
    city, venue = ROLLING_KEYS[source_key]
    rows = parse_schedule(text[heading.end():], city, venue)
    return [(title, composer, venue, day, clock) for day, clock in rows]


def parse_schedule(section: str, city: str, venue: str):
    boundary = re.search(r"\bCast\b", section, re.I)
    if not boundary:
        raise ValueError("missing Marche schedule boundary")
    section = section[:boundary.start()]
    headings = []
    for place, theatre in VENUES.items():
        match = re.search(re.escape(place) + r"\s+" + re.escape(theatre), section, re.I)
        if match:
            headings.append((match.start(), match.end(), place))
    headings.sort()
    result = []
    for i, (_, end, place) in enumerate(headings):
        if place != city:
            continue
        block = section[end:headings[i+1][0] if i+1 < len(headings) else len(section)]
        # Preview dates are explicitly labelled and excluded, even when a
        # public recital follows the preview.
        block = re.sub(r"(?i)\banteprima(?:\s+giovani)?\s+"
                       r"(?:[a-zà-ÿ]+\s+)?\d{1,2}/\d{1,2}/20\d{2}"
                       r"\s+ore\s+[0-2]?\d[.:][0-5]\d", "", block)
        if re.search(r"(?i)\b(?:annullat[oa]|sospes[oa]|rinviat[oa])\b", block):
            raise ValueError("Marche schedule requires cancellation review")
        for match in DATE.finditer(block):
            day, hour, minute = match.groups()
            stamp = datetime.strptime(day + " " + hour + ":" + minute, "%d/%m/%Y %H:%M")
            result.append((stamp.date().isoformat(), stamp.strftime("%H:%M")))
        # An unrecognized preview marker must never be treated as public.
        if re.search(r"(?i)\banteprima\b", block):
            raise ValueError("unrecognized Marche preview")
    if len(result) != len(set(result)):
        raise ValueError("duplicate Marche showtime")
    return sorted(result)
