"""Real calendar fallback for Rendano from the published In Prima Fila ticketing pages.

The official theatre currently returns 403 to some automated clients. The
ticketing partner's year-neutral /eventi listing links individual event pages
with dates and credits. Treat that listing as discovery only; every recital
must be independently proven by its individual ticketing page.

No school-only preview dates, ballet, dance or TAU performances are admitted.
"""
from __future__ import annotations

from datetime import date, datetime
from collections import Counter
from zoneinfo import ZoneInfo
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit
import re
import unicodedata

KEY = "cosenza-inprimafila-rolling-opera"
INDEX = "https://www.inprimafila.net/index.php/eventi"
HOST = "www.inprimafila.net"
MONTHS = {x:i for i,x in enumerate((
    "", "gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio",
    "agosto", "settembre", "ottobre", "novembre", "dicembre")) if i}
# Published work-specific ticketing URLs, but any future year is valid.
DETAIL_PATH = re.compile(
    r"/index\.php/eventi/([a-z0-9]+(?:-[a-z0-9]+)*)-cosenza/?",
    re.I,
)
# Explicit non-production/event-category pages encountered in the live listing.
INPRIMAFILA_NONPRODUCTION_SLUGS=frozenset({
    "stagione-l-altro-teatro-cosenza",
    "capodanno-2027-tributo-vasco-synphony-cosenza",
    "casa-delle-culture-cosenza",
})
NONOPERA = re.compile(
    r"\b(?:ballet|balletto|danza|musical|concerto|gala|galà|"
    r"educational|scuole|per\s+le\s+scuole)\b",re.I,
)
VENUE = re.compile(r"\bTeatro\s+(?:Alfonso\s*|A\.\s*)?Rendano\s*-\s*Cosenza\b",re.I)
PREVIEW = re.compile(r"(?i)\bprova\s+generale\b")
DATE_ENTRY = re.compile(
    r"(?i)\b(?:luned[iì]|marted[iì]|mercoled[iì]|gioved[iì]|"
    r"venerd[iì]|sabato|domenica)\s+"
    r"([0-3]?\d)\s+("+"|".join(MONTHS)+r")"
    r"(?:\s+(20\d{2}))?\s+Ore\s+([01]?\d|2[0-3])[.:]([0-5]\d)\b")
WORKS = {
    "barbiere-di-siviglia": ("Il barbiere di Siviglia", "Gioachino Rossini",
                            r"\b(?:di\s+GIOACHINO\s+ROSSINI|musica\s+di\s+Gioachino\s+Rossini)\b",
                            r"\bopera\s+buffa\s+in\s+2\s+atti\b"),
    "le-nozze-di-figaro": ("Le nozze di Figaro", "Wolfgang Amadeus Mozart",
                           r"\bWOLFGANG\s+AMADEUS\s+MOZART\b",
                           r"\bopera\s+buffa\s+in\s+4\s+atti\b"),
    "la-mere-coupable": ("La mère coupable", "Darius Milhaud",
                         r"\bdi\s+DARIUS\s+MILHAUD\b",
                         r"\batto\s+unico\s+su\s+libretto\b"),
}

class Reader(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links=[];self.parts=[];self.title=[];self._heading=False;self._skip=0
    def handle_starttag(self,tag,attrs):
        if tag in ("script","style","noscript"):self._skip+=1
        if tag=="h1" and not self._skip:self._heading=True
        if tag=="a" and not self._skip:
            link=dict(attrs).get("href")
            if link:self.links.append(link)
    def handle_endtag(self,tag):
        if tag=="h1":self._heading=False
        if tag in ("script","style","noscript"):self._skip=max(0,self._skip-1)
    def handle_data(self,value):
        if self._skip:return
        value=" ".join(value.split())
        if value:
            self.parts.append(value)
            if self._heading:self.title.append(value)

def eligible_detail(url:str)->bool:
    u=urlsplit(url)
    return (u.scheme=="https" and u.hostname==HOST and
            bool(DETAIL_PATH.fullmatch(u.path)) and
            u.path.rstrip("/").split("/")[-1] not in INPRIMAFILA_NONPRODUCTION_SLUGS and
            not u.query and not u.fragment and not u.username and
            not u.password and u.port is None)

def extract_index(html:str,*,url:str=INDEX,min_links:int=1)->list[str]:
    if url!=INDEX:raise ValueError("unapproved Cosenza ticketing index")
    reader=Reader();reader.feed(html)
    urls=sorted({candidate for href in reader.links
                 if eligible_detail(candidate:=urljoin(INDEX,href))})
    # Candidate URLs are safe to fetch but do not prove opera genre.
    if len(urls)<min_links:
        raise ValueError("Cosenza ticketing listing has no verified event links")
    return urls

def _source_identity(title:str,block:str)->tuple[str,str]:
    """Read an unfamiliar work from its own labelled credit and genre."""
    if not 2<=len(title)<=150 or NONOPERA.search(title):
        raise ValueError("invalid Cosenza opera heading")
    genre=r"\b(?:opera\s+(?:buffa|seria|lirica|in\s+\w+\s+atti)|melodramma|dramma\s+(?:lirico|per\s+musica)|atto\s+unico\s+su\s+libretto)\b"
    if not re.search(genre,block,re.I):
        raise ValueError("Cosenza lyric genre not independently credited")
    name=r"[A-ZÀ-Ž][A-Za-zÀ-ÿ'’.-]+(?:\s+[A-ZÀ-Ž][A-Za-zÀ-ÿ'’.-]+){1,5}"
    credit_block=re.split(genre,block,maxsplit=1,flags=re.I)[0]
    credit_block=re.sub(re.escape(title)," ",credit_block,flags=re.I)
    credits=re.findall(r"(?i:\b(?:musica\s+di|di))\s+("+name+r")",credit_block)
    credits={c.strip() for c in credits}
    if len(credits)!=1:
        raise ValueError("Cosenza composer not independently credited")
    composer=credits.pop()
    def display(value):
        return value.title() if value.isupper() else value
    return display(title),display(composer)


def parse_detail(html:str,*,url:str)->tuple[str,str,str,list[tuple[str,str]]]:
    if not eligible_detail(url):raise ValueError("unapproved Cosenza ticket event")
    path=urlsplit(url).path
    slug=DETAIL_PATH.fullmatch(path)[1]
    # A calendar contains musicals, plays, ballet and talks. Do not silently
    # treat a future "Figaro" event as an opera if title/genre is absent.
    matches=[(prefix,details) for prefix,details in WORKS.items()
             if slug==prefix or slug.startswith(prefix+"-20")]
    legacy=matches[0][1] if len(matches)==1 else None
    reader=Reader();reader.feed(html)
    if len(reader.title)!=1:raise ValueError("Cosenza official ticket heading missing")
    heading=reader.title[0]
    if NONOPERA.search(heading):raise ValueError("non-operatic Cosenza show")
    try:start=reader.parts.index(heading)
    except ValueError as ex:raise ValueError("Cosenza event content missing") from ex
    body=" ".join(reader.parts[start:start+95]).split("Settori e Prezzi",1)[0]
    if not VENUE.search(body[:600]):
        raise ValueError("Cosenza production is at another venue")
    if legacy:
        canonical,composer,credit,genre=legacy
        expected=re.sub(r"[- ]"," ",canonical).casefold()
        normalized=re.sub(r"[- ]"," ",heading).casefold()
        if expected not in normalized and not (
            canonical=="Il barbiere di Siviglia" and "barbiere di siviglia" in normalized
        ):
            raise ValueError("ticket title not matched to opera")
        if not re.search(genre,body[:1500],re.I):
            raise ValueError("Cosenza lyric genre not independently credited")
        if not re.search(credit,body[:1500],re.I):
            raise ValueError("Cosenza composer not independently credited")
    else:
        title=re.sub(r"\s*[-–]\s*Cosenza\s*$","",heading,flags=re.I).strip()
        canonical,composer=_source_identity(title,body[:1500])
    # The full local clock line is before the venue and production title.
    date_header=body.split("Teatro A.Rendano",1)[0]
    # The ticket page appends a separately advertised general rehearsal
    # after the two public performances. It is not a canonical recita.
    date_header=PREVIEW.split(date_header,maxsplit=1)[0]
    entries=DATE_ENTRY.findall(date_header[:230])
    if not entries or len(entries)>15:
        raise ValueError("Cosenza ticket recitals missing")
    years={int(y) for _,_,y,_,_ in entries if y}
    if len(years)!=1:
        raise ValueError("Cosenza season year ambiguous")
    year=next(iter(years))
    recite=[]
    for d,month,explicit,hh,mm in entries:
        if explicit and int(explicit)!=year:raise ValueError("conflicting year")
        try:recite.append((date(year,MONTHS[month.casefold()],int(d)).isoformat(),
                           f"{int(hh):02d}:{mm}"))
        except ValueError as ex:raise ValueError("invalid Cosenza ticket date") from ex
    if len(set(recite))!=len(recite):raise ValueError("duplicate Cosenza date in event")
    return canonical,composer,"Teatro Alfonso Rendano",sorted(recite)


def parse_season_summary(html:str,*,url:str)->list[tuple[str,str,str,list[tuple[str,str]]]]:
    """Independently check multiple operas on a mixed opera/ballet season page."""
    if not eligible_detail(url) or not re.search(
        r"/stagione-lirica-20\d{2}-cosenza/?$",urlsplit(url).path,re.I
    ):
        raise ValueError("unapproved Cosenza multi-event season page")
    reader=Reader()
    reader.feed(html)
    if not reader.title or not re.search(
        r"\bstagione\s+lirica\b",reader.title[0],re.I
    ):
        raise ValueError("not an independently identified Cosenza opera season")
    parts=reader.parts
    events=[]
    # The official season page places each date/time immediately before its
    # venue and production heading. Do not borrow credits from the next block.
    for i,part in enumerate(parts):
        if not VENUE.search(part) or i==0:
            continue
        # In the real Joomla page the date and "Ore HH.MM" are separate
        # text nodes; mixed productions may have two dates in four nodes.
        raw_clock=" ".join(parts[max(0,i-5):i])
        raw_clock=PREVIEW.split(raw_clock,maxsplit=1)[0]
        if not DATE_ENTRY.search(raw_clock):
            continue
        first_title=parts[i+1] if i+1<len(parts) else ""
        if NONOPERA.search(first_title):
            continue
        title_text=" ".join(parts[i+1:i+5])
        normalized_title="".join(c for c in unicodedata.normalize("NFD",title_text)
                                 if unicodedata.category(c)!="Mn")
        matching=[]
        for slug,(canonical,composer,credit,genre) in WORKS.items():
            short=slug.replace("-"," ").removeprefix("il ")
            if re.search(r"(?<!\w)"+re.escape(short)+r"(?!\w)",normalized_title,re.I):
                matching.append((slug,canonical,composer,credit,genre))
        next_boundary=next((n for n in range(i+1,len(parts))
                            if VENUE.search(parts[n])),len(parts))
        segment=" ".join(parts[i+1:min(next_boundary,i+28)])
        if len(matching)==1:
            slug,canonical,composer,credit,genre=matching[0]
            if not re.search(genre,segment,re.I) or not re.search(credit,segment,re.I):
                continue
        else:
            title=re.split(r"\s+(?:musica di|di)\s+(?=[A-ZÀ-Ž]{2,}\b)",first_title,maxsplit=1)[0]
            try:
                canonical,composer=_source_identity(title,segment)
            except ValueError:
                continue
        # The date/hour tokens are independently published immediately
        # before this verified venue block. The single-event parser expects
        # a different Joomla layout, so parse these same explicit facts here.
        entries=DATE_ENTRY.findall(raw_clock)
        years={int(year) for _,_,year,_,_ in entries if year}
        if len(years)!=1 or not entries:
            continue
        year=next(iter(years))
        recitals=[]
        for day,month,explicit,hh,mm in entries:
            if explicit and int(explicit)!=year:
                raise ValueError("conflicting Cosenza season years")
            try:
                recitals.append((date(year,MONTHS[month.casefold()],int(day)).isoformat(),
                                 f"{int(hh):02d}:{mm}"))
            except ValueError as exc:
                raise ValueError("invalid official Cosenza season date") from exc
        if len(set(recitals))!=len(recitals) or len(recitals)>12:
            raise ValueError("duplicate or excessive Cosenza season dates")
        events.append((canonical,composer,"Teatro Alfonso Rendano",sorted(recitals)))
    if not events or len({row[0] for row in events})!=len(events):
        raise ValueError("Cosenza season opera blocks absent or ambiguous")
    return sorted(events,key=lambda row:row[0])



def season_summary_url(url: str) -> bool:
    return eligible_detail(url) and bool(re.search(
        r"/stagione-lirica-20\d{2}-cosenza/?$", urlsplit(url).path, re.I))


def _slot(title, composer, day, clock):
    def norm(value):
        return unicodedata.normalize("NFKC", value).casefold().replace("’", "'")
    return norm(title), norm(composer), day, clock


def _observed_summary_slots(record):
    """Only independent, fully credited Cosenza season observations qualify."""
    if (record.get("source_key") != KEY or
            not season_summary_url(record.get("source_url", "")) or
            record.get("status") != "needs_editorial_review" or
            not re.fullmatch(r"[a-f0-9]{64}", str(record.get("content_sha256", ""))) or
            not record.get("event_facts")):
        return []
    slots = []
    try:
        for fact in record["event_facts"]:
            if (fact["venue"] != "Teatro Alfonso Rendano" or
                    not fact["event_title"] or not fact["composer"]):
                return []
            moment = datetime.fromisoformat(fact["starts_at"])
            if moment.tzinfo is None:
                return []
            local = moment.astimezone(ZoneInfo("Europe/Rome"))
            if local.date().isoformat() != fact["date"]:
                return []
            slots.append(_slot(fact["event_title"], fact["composer"],
                               fact["date"], local.strftime("%H:%M")))
    except (KeyError, TypeError, ValueError):
        return []
    return slots if len(set(slots)) == len(slots) else []


def matches_published_slots(record, manifest):
    """A season summary may refer to individually published ticket pages."""
    slots = _observed_summary_slots(record)
    if not slots:
        return False
    published = Counter(
        _slot(p["title"], p["composer"], day, clock)
        for p in manifest.get("productions", [])
        if p.get("municipality") == "Cosenza"
        and p.get("venue") == "Teatro Alfonso Rendano"
        and eligible_detail(p.get("source_url", ""))
        for day, clock in p.get("dates", [])
    )
    return all(published[slot] == 1 for slot in slots)


def verified_catalog_links(record, works, stagings, performances, venues):
    """Return all exact published performance links, not just the first URL."""
    observed = _observed_summary_slots(record)
    if not observed:
        return []
    venue_ids = {v["id"] for v in venues.get("venues", [])
                 if v.get("city") == "Cosenza" and v.get("name") == "Teatro Alfonso Rendano"}
    work_by_id = {w["id"]: w for w in works.get("works", [])}
    eligible = {s["id"]: s for s in stagings.get("stagings", [])
                if s.get("venue_id") in venue_ids
                and eligible_detail(s.get("source_url", ""))
                and s.get("work_id") in work_by_id}
    slots = {}
    for r in performances.get("performances", []):
        s = eligible.get(r.get("staging_id"))
        if not s or not r.get("time_known") or not r.get("starts_at"):
            continue
        w = work_by_id[s["work_id"]]
        moment = datetime.fromisoformat(r["starts_at"])
        if moment.tzinfo is None:
            continue
        local = moment.astimezone(ZoneInfo("Europe/Rome"))
        if local.date().isoformat() != r["local_date"]:
            continue
        key = _slot(w["title"], w["composer"], r["local_date"], local.strftime("%H:%M"))
        slots.setdefault(key, []).append((s, r["id"]))
    proof = {}
    for key in observed:
        if len(slots.get(key, [])) != 1:
            return []
        s, pid = slots[key][0]
        group = proof.setdefault(s["id"], {"work_id": s["work_id"], "staging_id": s["id"],
                                          "staging_route": s.get("url"), "performance_ids": []})
        group["performance_ids"].append(pid)
    return [{**group, "performance_count": len(group["performance_ids"])}
            for _, group in sorted(proof.items())]
