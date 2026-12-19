"""Discover Regio productions from its rolling opera/ballet calendar.

Calendar links are candidates. Each production must independently publish
its title, composer, operatic genre, venue and individually timed recitals.
"""
from __future__ import annotations

from html import escape
from html.parser import HTMLParser
import re
from urllib.parse import urljoin, urlsplit

from opera_atlas.regio_parser import parse_regio_detail

KEY = "regio-torino-rolling-opera"
HOST = "www.teatroregio.torino.it"
INDEX = f"https://{HOST}/calendario/opera"
PATH = re.compile(r"/opera-e-balletto-(20\d{2})-(20\d{2})/[a-z0-9][a-z0-9-]*/?")
GENRE = re.compile(
    r"\b(?:melodramma|dramma\s+(?:lirico|per\s+musica|giocoso|tragico)|"
    r"opera\s+(?:lirica|buffa|seria|in\s+\w+\s+atti)|singspiel|"
    r"commedia\s+(?:lirica|per\s+musica)|tragedia\s+lirica|farsa)\b", re.I)


def eligible_detail(url: str) -> bool:
    u = urlsplit(url)
    m = PATH.fullmatch(u.path)
    return bool(u.scheme == "https" and u.hostname == HOST and not u.query
                and not u.fragment and not u.username and not u.password
                and u.port is None and m and 2020 <= int(m[1]) <= 2098
                and int(m[2]) == int(m[1]) + 1)


class Reader(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links = []
        self.parts = []
        self.headings = []
        self.heading = None
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript"):
            self.skip += 1
        if self.skip:
            return
        if tag == "a" and (href := dict(attrs).get("href")):
            self.links.append(href)
        if tag in ("h1", "h2"):
            self.heading = (tag, [])

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript"):
            self.skip = max(0, self.skip - 1)
        if self.heading and tag == self.heading[0]:
            self.headings.append((tag, " ".join(self.heading[1])))
            self.heading = None

    def handle_data(self, data):
        if self.skip:
            return
        value = " ".join(data.split())
        if value:
            self.parts.append(value)
            if self.heading:
                self.heading[1].append(value)


def extract_index(html: str, *, url: str, min_links: int) -> list[str]:
    if url != INDEX:
        raise ValueError("unapproved Regio calendar")
    reader = Reader()
    reader.feed(html)
    links = sorted({target for href in reader.links
                    if eligible_detail(target := urljoin(url, href))})
    if len(links) < min_links:
        raise ValueError("Regio calendar has insufficient production links")
    return links


def parse_detail(html: str, *, url: str):
    if not eligible_detail(url):
        raise ValueError("unapproved Regio production")
    reader = Reader()
    reader.feed(html)
    headings = [label for tag, label in reader.headings if tag == "h1"]
    if not headings or not 2 <= len(headings[0]) <= 150:
        raise ValueError("Regio production heading required")
    title = headings[0]
    if any(h != title and not h.startswith(title + " | ") for h in headings[1:]):
        raise ValueError("ambiguous Regio production headings")
    start = reader.parts.index(title) if title in reader.parts else -1
    if start < 0:
        raise ValueError("Regio production heading must be a single text node")
    primary = " ".join(reader.parts[start:start + 90])
    primary = re.split(r"\b(?:Calendario rappresentazioni|Personaggi e interpreti|Argomento)\b",
                       primary, maxsplit=1, flags=re.I)[0]
    if not GENRE.search(primary):
        raise ValueError("Regio opera genre not independently verified")
    # Prefer the explicit music credit. The theatre also publishes
    # 'Title | Composer' in its production calendar.
    name = r"[A-ZÀ-Ž][A-Za-zÀ-ÿ'’.-]+(?:\s+[A-ZÀ-Ž][A-Za-zÀ-ÿ'’.-]+){1,5}"
    parts = reader.parts[start:start + 90]
    credits = {m[1] for part in parts
               if (m := re.fullmatch(r"(?i:Musica\s+di)\s+(" + name + r")", part))}
    if not credits:
        credits = {m[1] for part in parts if
                   (m := re.fullmatch(re.escape(title) + r"\s*\|\s*(" + name + r")", part))}
    if len(credits) != 1:
        raise ValueError("unique Regio composer credit required")
    composer = credits.pop()
    if not re.search(r"\bTeatro Regio di Torino\b", html, re.I):
        raise ValueError("Regio venue not verified")
    # Restrict timestamps to the production's calendar section.
    calendar = re.search(r"(?is)Calendario rappresentazioni(.*?)(?=<h[12]\b|$)", html)
    if not calendar:
        raise ValueError("Regio production calendar missing")
    section = calendar[1]
    if re.search(r"(?i)\b(?:annullat[oaie]|rinviat[oaie]|cancellat[oaie])\b", section):
        raise ValueError("Regio cancellation requires review")
    facts = parse_regio_detail(
        f"<p>{escape(title)} {escape(composer)}</p>" + section,
        source_url=url, expected_title=title, expected_composer=composer)
    if not facts:
        raise ValueError("Regio timed recitals missing")
    return title, composer, "Teatro Regio di Torino", [
        (f.starts_at.date().isoformat(), f.starts_at.strftime("%H:%M")) for f in facts]
