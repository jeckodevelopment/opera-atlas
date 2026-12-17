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
