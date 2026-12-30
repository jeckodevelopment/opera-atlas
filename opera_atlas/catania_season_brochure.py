"""Read the Bellini's linked opera-season brochure, without repertoire/year lists.

The brochure announces independent productions, not shared-ticket bills. The
first-party production summaries establish credits and genre; the dated turn
schedule establishes every individual time. A different layout is reviewable,
not grounds for inventing a date, composer or venue.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
import json
import re
import subprocess
import unicodedata
from urllib.parse import urlsplit, urljoin
from html.parser import HTMLParser
from zoneinfo import ZoneInfo

from opera_atlas.work_identity import canonical_title

KEY = "bellini-catania-opera-2026-27"
HOST = "www.teatromassimobellini.it"
VENUE = "Teatro Massimo Bellini"
MONTHS = dict(zip("gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre".split(), range(1,13)))
WEEKDAYS = "lun mar mer gio ven sab dom".split()
MONTH = "(?:" + "|".join(MONTHS) + ")"
RANGE = re.compile(rf"^(\d{{1,2}})(?:\s+({MONTH}))?\s*[-–]\s*(\d{{1,2}})\s+({MONTH})\s+(20\d{{2}})$", re.I)
CREDIT = re.compile(r"^(?:versi e )?musica di\s+(.+)$", re.I)
OPERA = re.compile(r"^(?:opera\b|melodramma\b|dramma (?:lirico|giocoso|musicale|semiserio|per musica)\b|tragedia (?:lirica|musicale)\b|prologo in (?:un|uno) atto\b|commedia (?:lirica|musicale|per musica)\b|farsa (?:musicale|lirica)\b)", re.I)
DANCE = re.compile(r"^(?:ballett[oi]\b|ballet\b|coreografic[ao]\b)", re.I)
ROW = re.compile(r"^(\d{1,2})\s+(lun|mar|mer|gio|ven|sab|dom)\s+(.+?)\s+([A-Z][A-Z0-9]*)\s+([01]?\d|2[0-3])[.:]([0-5]\d)$", re.I)


def brochure_url(url: str) -> bool:
    """Only official, plain media PDFs; discovered from the permanent index."""
    try:
        loc = urlsplit(url)
        return (loc.scheme == "https" and loc.hostname == HOST
                and not (loc.query or loc.fragment or loc.username or loc.password or loc.port)
                and bool(re.fullmatch(r"/media/20\d{2}/(?:0[1-9]|1[0-2])/[A-Za-z0-9_-]+\.pdf", loc.path, re.I)))
    except (ValueError, TypeError):
        return False


def programme_link(label: str) -> bool:
    """Exclude concert-only, recital, and unrelated downloadable PDFs."""
    label = label.casefold().replace("0", "o")
    return "programma" in label and ("lirica" in label or "opere" in label) and "ballett" in label


class ProgrammeLinks(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.href = None
        self.label = []
        self.links = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.href = dict(attrs).get("href")
            self.label = []

    def handle_data(self, data):
        if self.href: self.label.append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self.href:
            if programme_link(" ".join(self.label)):
                self.links.append(self.href)
            self.href = None


def linked_brochures(index_url: str, html: str) -> set[str]:
    parser = ProgrammeLinks()
    parser.feed(html)
    return {url for href in parser.links if brochure_url(url := urljoin(index_url, href))}


def extract_pdf_text(body: bytes) -> str:
    """Decode the verified response locally; no external PDF service or OCR."""
    if not body.startswith(b"%PDF-"):
        raise ValueError("invalid official PDF signature")
    result = {}
    for mode in ("raw", "layout"):
        try:
            proc = subprocess.run(["pdftotext", "-f", "1", "-l", "20", "-"+mode, "-", "-"],
                                  input=body, capture_output=True, timeout=15, check=True)
        except (OSError, subprocess.SubprocessError) as exc:
            raise ValueError("official PDF text extraction failed") from exc
        if len(proc.stdout) > 2_000_000:
            raise ValueError("official PDF text too large")
        result[mode] = proc.stdout.decode("utf-8", errors="strict")
    return json.dumps(result, ensure_ascii=False)


def norm(value: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", value).casefold().replace("’", "'").split())


def parse_brochure(document: str, *, url: str) -> list[tuple[str,str,str,str,str]]:
    if not brochure_url(url):
        raise ValueError("unapproved Bellini brochure URL")
    doc = json.loads(document)
    layout = doc["layout"].split("\f")
    raw = doc["raw"].split("\f")
    marker = "turni stagione di opere e balletti"
    tables = [i for i,p in enumerate(layout) if marker in norm(p)]
    if len(tables) != 1:
        raise ValueError("Bellini opera turn calendar missing or ambiguous")
    pos = tables[0]
    # The source dedicates a distinct section to its resident opera/ballet
    # season. Do not treat the later touring/concert section as that season.
    if pos == 0:
        raise ValueError("Bellini credits section unavailable")
    if not any(VENUE in page for page in raw[:pos]):
        raise ValueError("resident Bellini season not identified")
    blocks = []
    for page in raw[:pos]:
        lines = [" ".join(s.split()) for s in page.splitlines() if s.strip()]
        for n,line in enumerate(lines):
            range_match = RANGE.fullmatch(line)
            if not range_match: continue
            begin, m1, end, m2, year = range_match.groups()
            y = int(year)
            first = date(y, MONTHS[(m1 or m2).lower()], int(begin))
            last = date(y, MONTHS[m2.lower()], int(end))
            if first > last and m1 and first.month == 12 and last.month == 1:
                first = date(y-1,12,int(begin))
            if first > last or (last-first).days > 120 or y < 2026:
                raise ValueError("unreliable Bellini production period")
            end_idx = next((i for i in range(n+1,len(lines)) if RANGE.fullmatch(lines[i])),len(lines))
            body = lines[n+1:end_idx]
            # Never assign a touring / temporary venue based on the theatre's name.
            if any(re.match(r"^(?:luogo\s*[:–-]?\s*)?teatro (?:metropolitan|sangiorgi)\b", line, re.I) for line in body):
                raise ValueError("explicit alternative Bellini venue requires verification")
            credit_indices = [i for i,x in enumerate(body) if CREDIT.fullmatch(x)]
            if len(credit_indices) != 1:
                raise ValueError("Bellini production credit missing or ambiguous")
            ci = credit_indices[0]
            composer = CREDIT.fullmatch(body[ci])[1]
            if not 3 <= len(composer) <= 100:
                raise ValueError("invalid Bellini composer credit")
            # The table label (not arbitrary title nouns) must match an
            # uppercase heading immediately after this explicitly dated range.
            head=[]
            for x in body[:ci]:
                if x.isupper(): head.append(x)
                else: break
            if not head: raise ValueError("Bellini production heading missing")
            genre = [x for x in body[len(head):ci] if OPERA.match(x)]
            dance = any(DANCE.match(x) for x in body)
            if genre and any(DANCE.match(x) for x in body[len(head):ci]):
                raise ValueError("contradictory Bellini production genre")
            if not genre and not dance:
                raise ValueError("Bellini production genre unverified")
            blocks.append((first,last,norm(" ".join(head)),composer,bool(genre)))
    if not blocks or not any(b[4] for b in blocks):
        raise ValueError("no credited Bellini operas")
    # The title blocks and concrete calendar must independently agree. Use
    # the explicit date range to disambiguate a cross-month schedule; verify
    # the printed weekday, not an assumed season or calendar order.
    matched = {i: [] for i in range(len(blocks))}
    found = []
    for line in layout[pos].splitlines():
        text = " ".join(line.split())
        if not text or not text[0].isdigit(): continue
        row=ROW.fullmatch(text)
        if not row:
            raise ValueError("unrecognized Bellini dated turn row")
        day, weekday, title, turn, hh, mm = row.groups()
        label=norm(title)
        choices=[]
        for i,(first,last,heading,composer,isopera) in enumerate(blocks):
            if not (heading==label or heading.startswith(label+" ")): continue
            for offset in range((last-first).days+1):
                d=first+timedelta(days=offset)
                if d.day==int(day) and WEEKDAYS[d.weekday()]==weekday.lower():
                    choices.append((i,d))
        if len(choices)!=1:
            raise ValueError("Bellini turn lacks unique dated credited production")
        i,d=choices[0]
        clock=f"{int(hh):02d}:{mm}"
        slot=(d,clock)
        if slot in matched[i]: raise ValueError("duplicate Bellini turn")
        matched[i].append(slot)
        first,last,heading,composer,isopera=blocks[i]
        if isopera:
            # Case-preserving table label and reviewed composer-bound alias.
            title=canonical_title(title,composer)
            found.append((title,composer,VENUE,d.isoformat(),clock))
    for i,(first,last,*_) in enumerate(blocks):
        slots=matched[i]
        if not slots or min(x[0] for x in slots)!=first or max(x[0] for x in slots)!=last:
            raise ValueError("incomplete Bellini turn calendar for advertised range")
    if len({(row[3],row[4]) for row in found})!=len(found):
        raise ValueError("conflicting Bellini opera turns")
    return sorted(found,key=lambda row:(row[3],row[4],row[0]))


def matches_published_slots(record: dict, manifest: dict) -> bool:
    """A brochure is complete only when ALL credited observed slots are live."""
    if record.get("source_key") != KEY or not brochure_url(record.get("source_url", "")):
        return False
    if record.get("status") != "needs_editorial_review" or not record.get("event_facts"):
        return False
    published = {(norm(p["title"]),norm(p["composer"]),p["venue"],day,clock)
                 for p in manifest.get("productions",[]) if p.get("municipality")=="Catania"
                 for day,clock in p["dates"]}
    try:
        for row in record["event_facts"]:
            dt=datetime.fromisoformat(row["starts_at"])
            if dt.tzinfo is None: return False
            dt=dt.astimezone(ZoneInfo("Europe/Rome"))
            if dt.date().isoformat()!=row["date"] or (norm(row["event_title"]),norm(row["composer"]),row["venue"],row["date"],dt.strftime("%H:%M")) not in published:
                return False
    except (KeyError,ValueError,TypeError):
        return False
    return True


def verified_catalog_links(record, works, stagings, performances, venues):
    """Prove each brochure turn in the released graph, including supporting URLs."""
    if (record.get("source_key") != KEY or not brochure_url(record.get("source_url", ""))
            or record.get("status") != "needs_editorial_review" or not record.get("event_facts")):
        return []
    source=record["source_url"]
    venue_ids={v["id"] for v in venues.get("venues",[]) if v.get("city")=="Catania" and v.get("name")==VENUE}
    works_by_id={w["id"]:w for w in works.get("works",[])}
    eligible={s["id"]:s for s in stagings.get("stagings",[]) if s.get("venue_id") in venue_ids
              and (s.get("source_url")==source or source in s.get("supporting_source_urls",[]))
              and s.get("work_id") in works_by_id}
    slots={}
    for r in performances.get("performances",[]):
        s=eligible.get(r.get("staging_id"))
        if not s or not r.get("time_known") or not r.get("starts_at"): continue
        w=works_by_id[s["work_id"]]
        key=(norm(w["title"]),norm(w["composer"]),r["local_date"],r["starts_at"])
        slots.setdefault(key,[]).append((s,r["id"]))
    proof={}
    observed=set()
    for f in record["event_facts"]:
        if f.get("venue")!=VENUE: return []
        key=(norm(f.get("event_title","")),norm(f.get("composer","")),f.get("date"),f.get("starts_at"))
        if len(slots.get(key,[]))!=1 or key in observed:return []
        observed.add(key)
        s,pid=slots[key][0]
        group=proof.setdefault(s["id"],{"work_id":s["work_id"],"staging_id":s["id"],"staging_route":s.get("url"),"performance_ids":[]})
        group["performance_ids"].append(pid)
    return [{**group,"performance_count":len(group["performance_ids"])} for _,group in sorted(proof.items())]
