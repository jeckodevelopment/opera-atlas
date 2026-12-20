"""Polis Cultura's Teatro Cilea annual programme and individual opera details."""
from datetime import date
import re
from urllib.parse import urlsplit, urljoin
from opera_atlas.national_detail_parser import clean, MONTHS
from opera_atlas.national_rolling_venues import Page
from opera_atlas.credited_work import identity, name_after

KEY = "cilea-reggio-rolling-opera"
HOST = "www.catonateatro.it"

def year(url):
    p = urlsplit(url)
    m = re.fullmatch(r"/edizione/teatro-cilea-(20\d{2})/", p.path)
    if p.scheme != "https" or p.netloc != HOST or p.query or p.fragment or not m or int(m[1]) < 2026:
        raise ValueError("unapproved Cilea season")
    return int(m[1])

def eligible(url):
    p = urlsplit(url)
    return (p.scheme == "https" and p.netloc == HOST and not p.query and not p.fragment
            and bool(re.fullmatch(r"/spettacolo/[a-z0-9-]+/", p.path)))

def index(html, url, registry):
    year(url)
    page = Page()
    page.feed(html)
    # The programme mixes genres. Follow official event links even for titles
    # not yet in Atlas; only the individual detail can establish opera identity.
    from scripts.discover_season_indexes import excluded_nonopera
    return sorted({urljoin(url, href) for href in page.links
                   if eligible(urljoin(url, href))
                   and not excluded_nonopera(KEY, urljoin(url, href))})

def parse(html, url, registry):
    if not eligible(url): raise ValueError("unapproved Cilea detail")
    page = Page(); page.feed(html)
    heading = " ".join((page.heading or "").split())
    text = " ".join(clean(html).split())
    # Require the opera credit and venue in the actual event detail.
    if not re.search(r"(?i)\bTeatro (?:Francesco )?Cilea\b", text):
        raise ValueError("Cilea venue missing")
    if not re.search(r"(?i)\b(?:melodramma|opera|tragedia|commedia|dramma)\b", text):
        raise ValueError("Cilea opera genre missing")
    description = re.search(r'(?is)<div[^>]*class="descrizione"[^>]*>(.*?)</div>', html)
    if not description:
        raise ValueError("Cilea opera description missing")
    detail = " ".join(clean(description[1]).split())
    # Require an explicit music credit or a genre followed by the composer.
    # A title alone, a performer or a URL slug cannot establish identity.
    credits = list(re.finditer(
        r"(?i)\b(?:musica(?:\s+e\s+libretto)?\s+di|"
        r"(?:melodramma|tragedia lirica|dramma lirico|commedia lirica|opera lirica)"
        r"[^.!?]{0,80}?\s+di)\s+", detail))
    names = {name_after(detail, match.end()) for match in credits}
    if len(names) != 1:
        raise ValueError("Cilea opera credit missing or ambiguous")
    title, composer = identity(heading, names.pop(), registry)
    # The detail header explicitly lists the year for each date. Restrict
    # showtimes to the immediately following description, before the credits.
    date_pattern = r"(\d{1,2})\s+(" + "|".join(MONTHS) + r")\s+(20\d{2})"
    header_blocks = re.findall(r"(?is)<h3[^>]*>(.*?)</h3>", html)
    headers = [m for block in header_blocks
               for m in re.finditer(date_pattern, clean(block), re.I)]
    if not headers: raise ValueError("Cilea year missing")
    years = {int(m[3]) for m in headers}
    if len(years) != 1: raise ValueError("ambiguous Cilea year")
    y = years.pop()
    description = re.search(r"(?is)<div[^>]*class=\"descrizione\"[^>]*>(.*?)</div>", html)
    if not description: raise ValueError("Cilea opera description missing")
    slots = re.findall(r"(?i)\b(\d{1,2})\s+("+"|".join(MONTHS)+
                       r")\s+ore\s+([01]?\d|2[0-3])[.:]([0-5]\d)\b", clean(description[1]))
    rows = {(date(y,MONTHS[m.casefold()],int(d)).isoformat(),f"{int(h):02d}:{mi}")
            for d,m,h,mi in slots}
    declared = {date(int(m[3]),MONTHS[m[2].casefold()],int(m[1])).isoformat() for m in headers}
    if not rows and len(declared)==1:
        # Single-date cards sometimes put the clock only in the header.
        header_clock = re.search(r"(?is)<h3[^>]*>.*?</h3>\s*<p[^>]*class=[^>]*lead[^>]*>\s*ore\s+([01]?\d|2[0-3])[.:]([0-5]\d)\s*</p>", html)
        if header_clock:
            rows.add((next(iter(declared)), f"{int(header_clock[1]):02d}:{header_clock[2]}"))
    if not rows or {d for d,_ in rows} != declared:
        raise ValueError("incomplete Cilea public schedule")
    return [{"event_title":title,"composer":composer,"venue":"Teatro Francesco Cilea",
             "date":d,"starts_at":t} for d,t in sorted(rows)]
