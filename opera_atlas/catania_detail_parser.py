"""Strict exact-showtime parser for Teatro Massimo Bellini Catania.

The venue and work identity must be first-party evidence; a season overview,
an un-dated range or ballet is never enough. Verify the actual venue.
"""
from __future__ import annotations

import re
from datetime import date
from html.parser import HTMLParser
from urllib.parse import urlsplit

from opera_atlas.national_detail_parser import clean, MONTHS

HOST = "www.teatromassimobellini.it"
SOURCE_KEY = "bellini-catania-opera-2026-27"
VENUE = "Teatro Massimo Bellini"

WEEKDAYS = r"(?:luned[iì]|marted[iì]|mercoled[iì]|gioved[iì]|venerd[iì]|sabato|domenica)"
MONTHS_LONG = r"(?:gennaio|febbraio|marzo|aprile|maggio|giugno|luglio|agosto|settembre|ottobre|novembre|dicembre)"


class Headings(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.h1 = []
        self.current = None
        self.value = []
    def handle_starttag(self, tag, attrs):
        if tag == "h1":
            self.current = "h1"
            self.value = []
    def handle_data(self, data):
        if self.current:
            self.value.append(data)
    def handle_endtag(self, tag):
        if tag == self.current:
            self.h1.append(" ".join(" ".join(self.value).split()))
            self.current = None


def parse_detail(html: str, *, url: str) -> tuple[str, str, str, list[tuple[str, str]]]:
    parsed = urlsplit(url)
    if (parsed.scheme != "https" or parsed.hostname != HOST or parsed.query or
        parsed.fragment or parsed.username or parsed.password or parsed.port or
        not re.fullmatch(r"/eventi/[a-z0-9-]+/", parsed.path)):
        raise ValueError("invalid official Bellini event detail URL")
    heading = Headings()
    heading.feed(html)
    titles = [h for h in heading.h1 if h]
    if len(titles) != 1:
        raise ValueError("ambiguous Bellini work title")
    title = titles[0]
    body = clean(html)
    # Real venue is per-event. The opera season may also run at Metropolitan
    # or Sangiorgi, and neither must be falsely attributed to Bellini.
    venue_block = re.search(r"\bLuogo\s+(.+?)\s+Categoria\b", body, re.I)
    venues = ("Teatro Massimo Bellini", "Teatro Metropolitan", "Teatro Sangiorgi")
    venue = next((name for name in venues if venue_block and re.match(
        re.escape(name) + r"(?:[.]?\s|[.]?$)", venue_block.group(1), re.I)), None)
    if venue is None:
        raise ValueError("unverified Bellini production venue")
    kind = re.search(r"\bCategoria\s+(.+?)\s+Data\b", body, re.I)
    if not kind or "opere" not in kind.group(1).casefold():
        raise ValueError("not an explicitly classified opera event")
    composer_match = re.search(
        r"\bMusica di\s+(.+?)\s+(?:Direttore|Regia|Costumi)\b", body)
    # The November 2026 season announcement identifies these two exact
    # titles and composers; their individual official pages omit credits.
    # Never infer a composer from an arbitrary slug or partial title.
    reviewed = {
        "/eventi/nabucco/": ("Nabucco", "Giuseppe Verdi"),
        "/eventi/das-rheingold-loro-del-reno-2/": (
            "Das Rheingold – L’oro del Reno", "Richard Wagner"),
    }.get(parsed.path)
    # The WordPress title may use a hyphen or typographic dash/apostrophe.
    def comparable(value):
        return re.sub(r"\s+", " ", value.replace("–", "-").replace("’", "'")).strip()
    known = reviewed if reviewed and comparable(title) == comparable(reviewed[0]) else None
    if composer_match:
        composer = composer_match.group(1)
    elif known:
        composer = known[1]
    else:
        raise ValueError("official composer missing")
    if not re.fullmatch(
        r"[A-ZÀ-Ý][A-Za-zÀ-ÿ'’.-]+(?:\s+[A-ZÀ-Ý][A-Za-zÀ-ÿ'’.-]+){1,3}",
        composer):
        raise ValueError("ambiguous official composer name")
    # The range in the metadata ('Feb 14 - 21 2027') is not evidence
    # for individual daily recite. Parse only the signed programme below
    # the "Prima rappresentazione" heading and before global navigation.
    match = re.search(r"\bPrima rappresentazione\b(.*?)\bNaviga sul sito\b", body, re.I)
    new_layout = not match and (known is not None or composer_match is not None)
    if new_layout:
        # New official layout: the exact H1 precedes individual dated turns.
        # The footer is still mandatory; metadata ranges are never parsed.
        match = re.search(
            re.escape(title) + r"\s+((?:" + WEEKDAYS + r")\b.*?)\bNaviga sul sito\b",
            body, re.I)
    if not match:
        raise ValueError("bounded official recite programme missing")
    section = match.group(1)
    if re.search(r"(?i)\b(?:annullat[oaie]|rinviat[oaie]|cancellat[oaie])\b", section):
        raise ValueError("cancellation or postponement needs reconciliation")
    rx = re.compile(
        rf"(?i)\b{WEEKDAYS}\s+(\d{{1,2}})\s+({MONTHS_LONG})\s+(20\d{{2}})"
        r"\s+ore\s+([01]?\d|2[0-3])[.:]([0-5]\d)\s*\(Turno\s+[A-Z0-9]+\)")
    found = {}
    for day, month, year, hour, minute in rx.findall(section):
        if int(year) < 2026:
            raise ValueError("outside Atlas historical coverage")
        iso = date(int(year), MONTHS[month.casefold()], int(day)).isoformat()
        if not composer_match and iso[:4] not in ("2026", "2027"):
            raise ValueError("archival composer evidence is not valid for a future season")
        if known and iso[:4] in ("2026","2027") and composer != known[1]:
            raise ValueError("conflicting official composer")
        clock = f"{int(hour):02d}:{minute}"
        if iso in found:
            raise ValueError("duplicate or conflicting official recital")
        found[iso] = clock
    if new_layout and not composer_match and len(found) != 7:
        raise ValueError("incomplete reviewed seven-turn Bellini schedule")
    if not found or len(found) > 20:
        raise ValueError("missing or implausible individual recital dates")
    # Each textual 'ore' in this section must correspond to one recital.
    # This deliberately fails if the theatre changes the per-turn schema.
    if len(re.findall(r"\bore\s+(?:[01]?\d|2[0-3])[.:][0-5]\d", section, re.I)) != len(found):
        raise ValueError("incomplete official Bellini showtime extraction")
    if known and composer == known[1] and parsed.path == "/eventi/das-rheingold-loro-del-reno-2/":
        title = "Das Rheingold"
    return title, composer, venue, sorted(found.items())
