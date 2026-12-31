"""Saison Culturelle, Aosta: follow music pagination and exact opera cards."""
from datetime import date
from hashlib import sha256
from html import unescape
import re
from urllib.parse import urljoin, urlsplit
from opera_atlas.controlled_fetch import AccessDenied, FetchUnavailable

KEY = "aosta-splendor-rolling-opera"
ORIGIN = "https://saisonculturellevda.it/"
INDEX = ORIGIN + "spettacoli/musica/"
VENUE = "Teatro Splendor"
MONTHS = dict(zip("gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre".split(), range(1,13)))

def clean(s):
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", s)).split())

def eligible(url):
    p = urlsplit(url)
    return p.scheme == "https" and p.netloc == "saisonculturellevda.it" and not p.query and not p.fragment and bool(re.fullmatch(r"/spettacoli/musica/(?!page\d+/?$)[a-z0-9-]+/", p.path))

def page_links(html):
    if not re.search(r'<ul class=["\']uk-breadcrumb["\']>.*?<span>MUSICA</span>', html, re.S|re.I):
        raise ValueError("unrecognized Saison Culturelle music calendar")
    works = {urljoin(INDEX, m[1]) for m in re.finditer(r'<a\b[^>]+href=["\']([^"\']+)["\'][^>]*>\s*<p\b[^>]*>\s*OPERA\s*</p>\s*</a>', html, re.I) if eligible(urljoin(INDEX,m[1]))}
    pages = {urljoin(INDEX,m) for m in re.findall(r'href=["\'](/spettacoli/musica/page\d+/?)["\']',html)}
    return works, pages

def scan_calendar(html, fetch):
    works, pending = page_links(html)
    seen = {INDEX}
    failures = 0
    while pending - seen and len(seen) < 40:
        target = min(pending - seen)
        seen.add(target)
        try:
            new, pages = page_links(fetch(target))
        except (AccessDenied, FetchUnavailable, ValueError):
            failures += 1
            continue
        works |= new
        pending |= pages
    incomplete = failures or bool(pending - seen)
    return sorted(works), {"pagination_complete": not incomplete, "pages_checked":len(seen),
        **({"diagnostic":"partial_music_calendar"} if incomplete else {}),
        **({"programme_state":"awaiting_official_programme"} if not works and not incomplete else {})}

def parse_detail(html,url):
    if not eligible(url): raise ValueError("unapproved Saison Culturelle event")
    primary = re.search(r'<p\b[^>]*>\s*OPERA\s*</p>\s*<h5\b[^>]*>(.*?)</h5>\s*<p\b[^>]*>(.*?)</p>\s*<p\b[^>]*>(\d{1,2})</p>\s*<p\b[^>]*>(\w+)\s+(20\d{2})</p>\s*<p\b[^>]*>\s*AOSTA\s*[-–]\s*TEATRO SPLENDOR\s*</p>\s*<p\b[^>]*>\s*ORE\s+(\d{1,2}):(\d{2})\s*</p>',html,re.I|re.S)
    if not primary: raise ValueError("unverified Aosta opera, venue or time")
    title, credits, day, month, year,h,m = primary.groups()
    title, credits = clean(title), clean(credits)
    if re.search(r"riduzione|versione ridotta|opera pocket|per le scuole|riservat[oa] alle scuole|balletto",credits,re.I):
        raise ValueError("not a full public opera")
    composer = re.search(r"\bMUSICA DI\s+([^<]+?)(?:\s*\||$)",credits,re.I)
    if not composer or not re.fullmatch(r"[\wÀ-ÿ.'’ -]{3,100}", composer[1]): raise ValueError("composer not credited")
    if month.lower() not in MONTHS or not 0<=int(h)<=23 or not 0<=int(m)<=59:
        raise ValueError("invalid recital date")
    day = date(int(year), MONTHS[month.lower()],int(day)).isoformat()
    title = title.capitalize() if title.isupper() else title
    author = composer[1].title() if composer[1].isupper() else composer[1]
    return title, author, VENUE, [(day,f"{int(h):02d}:{m}")]

def production_signature(html,url):
    """Match only independently credited cast and production, never URL/title alone."""
    title,composer,venue,dates=parse_detail(html,url)
    season = re.search(r"<title>Saison Culturelle\s+(20\d{2}/\d{2,4})\s*\|",html,re.I)
    details=re.search(r'<div\b[^>]*id=["\']dettagli_spettacolo["\'][^>]*>(.*?)</div>',html,re.S|re.I)
    if not season or not details:return None
    credits=clean(details[1]).casefold()
    if not all(re.search(pattern,credits) for pattern in (r'\bregia\b',r'\bproduzione\b',r'\binterpreti\b')):
        return None
    return sha256("|".join((season[1],title.casefold(),composer.casefold(),venue.casefold(),credits)).encode()).hexdigest()

def same_production(signature, staging, dates, production):
    if not signature or staging.get("aosta_production_signature") != signature:return False
    # A distant revival is a new edition even with the same cast/production.
    old = [date.fromisoformat(d) for d,_ in production["dates"]]
    new = [date.fromisoformat(d) for d in dates]
    return bool(old and new and (max(old+new)-min(old+new)).days <= 45)
