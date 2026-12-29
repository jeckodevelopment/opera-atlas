"""First-party opera detail parser for Teatro Lirico di Cagliari.

Never parse a page's related-events carousel or date cast alternations.
Yearless dates must match the verified first-party 2027 opera brochure
for the exact work, date and hour.
"""
from __future__ import annotations
import re
import json
import unicodedata
from pathlib import Path
from datetime import date
from html.parser import HTMLParser
from urllib.parse import urlsplit

HOST="www.liricocagliari.it"
SOURCE_KEY="lirico-cagliari-opera-2027"
VENUE="Teatro Lirico di Cagliari"
BROCHURE=Path(__file__).resolve().parents[1]/"data"/"cagliari-season-2027.json"
SUPPLEMENTAL=BROCHURE.with_name("cagliari-supplemental-calendar.json")


def supplemental_calendar(slug: str, title: str, composer: str) -> dict | None:
    document=json.loads(SUPPLEMENTAL.read_text(encoding="utf-8"))
    if document.get("schema_version")!=1:
        raise ValueError("invalid supplemental calendar")
    rows=[row for row in document["works"] if row["slug"]==slug]
    if not rows:return None
    if len(rows)!=1:raise ValueError("ambiguous supplemental calendar")
    work=rows[0]
    if (normalize(work["title"])!=normalize(title) or normalize(work["composer"])!=normalize(composer)):
        raise ValueError("supplemental work identity mismatch")
    if work["source_url"] not in (f"https://{HOST}/",f"https://{HOST}/archivio/it/spettacoli/2026_lirica.html"):
        raise ValueError("unapproved supplemental source")
    return work


def normalize(value: str) -> str:
    return " ".join("".join(c for c in unicodedata.normalize("NFKD", value.casefold())
                           if not unicodedata.combining(c)).split())


def verified_brochure(slug: str, title: str, composer: str) -> dict:
    document=json.loads(BROCHURE.read_text(encoding="utf-8"))
    expected_url=("https://www.liricocagliari.it/wp-content/uploads/2026/11/"
                  "Pieghevole-Stagione-Opera-2027-21x15-4-ante.pdf")
    if (document.get("schema_version")!=1 or document.get("year")!=2027 or
        document.get("official_schedule_url")!=expected_url):
        raise ValueError("unverified official Cagliari brochure")
    works=[x for x in document.get("works",[]) if x.get("slug")==slug]
    if len(works)!=1:
        raise ValueError("production not individually verified in official brochure")
    work=works[0]
    if (normalize(work["title"])!=normalize(title) or
        normalize(work["composer"])!=normalize(composer)):
        raise ValueError("official brochure work identity disagrees with detail")
    # Retain the original printed brochure times and apply only an exact,
    # source-attributed correction from the theatre's current event page.
    # Never silently use a mismatching event time or a generic site calendar.
    revised={**work,"dates":[list(row) for row in work["dates"]]}
    for override in document.get("live_schedule_overrides",[]):
        if override.get("slug")!=slug:
            continue
        if (override.get("source_url")!=f"https://{HOST}/evento/{slug}/"
            or not re.fullmatch(r"20\d{2}-\d{2}-\d{2}",override.get("date",""))
            or not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d",override.get("brochure_time",""))
            or not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d",override.get("current_time",""))
            or not re.fullmatch(r"20\d{2}-\d{2}-\d{2}",override.get("verified_at",""))):
            raise ValueError("invalid current theatre schedule correction")
        matches=[row for row in revised["dates"]
                 if row==[override["date"],override["brochure_time"]]]
        if len(matches)!=1:
            raise ValueError("schedule correction does not match original brochure")
        matches[0][1]=override["current_time"]
    return revised


class PageHeadings(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.current=None
        self.parts=[]
        self.headings=[]
        self.text=[]
        self.depth=0
    def handle_starttag(self, tag, attrs):
        if tag in ("script","style","noscript"):
            self.depth+=1
        if not self.depth and tag in ("h1","h2"):
            self.current=tag
            self.parts=[]
        if not self.depth and tag in ("p","li","div","br","h1","h2","h3","span"):
            self.text.append(" ")
    def handle_endtag(self, tag):
        if self.current==tag:
            self.headings.append((tag," ".join(" ".join(self.parts).split())))
            self.current=None
        if tag in ("script","style","noscript"):
            self.depth=max(0,self.depth-1)
        if not self.depth and tag in ("p","li","div","br","h1","h2","h3","span"):
            self.text.append(" ")
    def handle_data(self, data):
        if not self.depth:
            self.text.append(data)
            if self.current:
                self.parts.append(data)


def parse_detail(html: str, *, url: str, season_year: int = 2027, allow_historical: bool = False) -> tuple[str,str,str,list[tuple[str,str]]]:
    parsed=urlsplit(url)
    if (parsed.scheme!="https" or parsed.hostname!=HOST or parsed.query or
        parsed.fragment or parsed.username or parsed.password or parsed.port or
        not re.fullmatch(r"/evento/[a-z0-9-]+/",parsed.path)):
        raise ValueError("unapproved Cagliari detail URL")
    if not 2026<=season_year<=2099:
        raise ValueError("unsupported season")
    reader=PageHeadings()
    reader.feed(html)
    h1=[i for i,(tag,value) in enumerate(reader.headings) if tag=="h1" and value]
    if len(h1)!=1:
        raise ValueError("missing unique work heading")
    pos=h1[0]
    next_heading=reader.headings[pos+1:pos+2]
    if not next_heading or next_heading[0][0]!="h2":
        raise ValueError("missing work-specific composer heading")
    title=reader.headings[pos][1]
    composer=next_heading[0][1]
    if parsed.path=="/evento/figlie-di-maggio/":
        # The premiere uses a subtitle rather than a composer H2.
        intro=" ".join(" ".join(reader.text).split()).split("Date",1)[0]
        if (normalize(title)!="figlie di maggio" or normalize(composer)!="(fillas de maju)"
            or not re.search(r"\bopera lirica in due atti\b",intro,re.I)
            or not re.search(r"\bmusica\s+Cristian Carrara\b",intro,re.I)):
            raise ValueError("official Figlie di maggio identity not confirmed")
        composer="Cristian Carrara"
    if composer.casefold().startswith(("incontro", "parliamo", "balletto","concerto")):
        raise ValueError("not an opera composer")
    text=" ".join(" ".join(reader.text).split())
    # Only the production's Date section, before cast and related items.
    begin=re.search(r"\bDate\s+(?:vedi tutto\s+)?",text,re.I)
    if not begin:
        raise ValueError("missing official performance section")
    end=re.search(r"(?:Personaggi e interpreti|Cast|Team creativo|In breve|Prezzi e info)",text[begin.end():],re.I)
    if not end:
        raise ValueError("no trusted end to performance section")
    section=text[begin.end():begin.end()+end.start()]
    if re.search(r"(?i)\b(?:annullat[oaie]|rinviat[oaie]|cancellat[oaie])\b",section):
        raise ValueError("ambiguous cancellation")
    row=re.compile(
        r"(?i)\bore\s+([01]?\d|2[0-3]):([0-5]\d)\s+"
        r"(lun|mar|mer|merc|gio|ven|sab|dom)\s+"
        r"(\d{1,2})/(\d{1,2})(?:/(20\d{2}))?\b")
    matches=list(row.finditer(section))
    actual=[m for m in matches if m[6] or (m[4],m[5],m[1],m[2])!=("24","06","20","00")]
    if any(m[6] and int(m[6])>2027 for m in actual):
        if not all(m[6] and int(m[6])>2027 for m in actual):
            raise ValueError("mixed or yearless future Cagliari calendar needs review")
        future_explicit=True
    else:
        future_explicit=False
    # Yearless dd/mm rows are acceptable only with first-party documentary
    # evidence for this exact opera (not the site's global season menu).
    slug=parsed.path.strip("/").split("/")[-1]
    # An unlisted production may have its own explicit official dates.
    # Only the absence of a slug permits this fallback; a conflicting
    # brochure identity or malformed correction must still fail closed.
    document=json.loads(BROCHURE.read_text(encoding="utf-8"))
    listed=any(x.get("slug")==slug for x in document.get("works",[]))
    work=None if future_explicit else (verified_brochure(slug,title,composer) if listed else supplemental_calendar(slug,title,composer))
    expected={}
    for day,clock in (work["dates"] if work else []):
        if (not re.fullmatch(r"20\d{2}-\d{2}-\d{2}",day) or
            not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d",clock)):
            raise ValueError("invalid brochure performance")
        date.fromisoformat(day)
        if day in expected:
            raise ValueError("duplicate official brochure performance")
        expected[day]=clock
    if work and (not expected or len(expected)>35):
        raise ValueError("no bounded official season performances")

    found={}
    for i,match in enumerate(matches):
        hour,minute,weekday,day,month,explicit_year=match.groups()
        clock=f"{int(hour):02d}:{minute}"
        # The live site currently repeats 24/06 20:00 placeholder rows.
        # They are never evidence of a real performance.
        if day=="24" and month=="06" and clock=="20:00" and not explicit_year:
            # Turandot genuinely had a 24 June 2026 recital: the archive
            # corroborates this exact date; other repeated placeholders do not.
            if not (slug=="turandot" and expected.get("2026-06-24")==clock):
                continue
        until=matches[i+1].start() if i+1<len(matches) else len(section)
        suffix=section[match.end():until]
        if re.search(r"(?i)\b(?:Opera\s+NextGen|scuole|matin[ée]e)\b",suffix):
            continue
        if not explicit_year and not work:
            raise ValueError("unlisted Cagliari performance requires explicit year")
        if explicit_year:
            year=int(explicit_year)
        else:
            years={int(value[:4]) for value in expected if value[5:]==f"{int(month):02d}-{int(day):02d}" and expected[value]==clock}
            if len(years)!=1:
                raise ValueError("Cagliari year not corroborated")
            year=years.pop()
        when=date(year,int(month),int(day))
        if future_explicit and weekday[:3].casefold()!=("lun","mar","mer","gio","ven","sab","dom")[when.weekday()]:
            raise ValueError("future Cagliari weekday conflicts with explicit date")
        iso=when.isoformat()
        if not work and year<2026:
            raise ValueError("Cagliari performance before monitored years")
        if work and (iso not in expected or expected[iso]!=clock):
            raise ValueError("detail calendar conflicts with official 2027 brochure")
        if iso in found and found[iso]!=clock:
            raise ValueError("conflicting Cagliari showtimes")
        found[iso]=clock
    if not found or len(found)>35 or (work and found!=expected):
        raise ValueError("incomplete official 2027 recital evidence")
    if any(day<"2026-01-01" for day in found) and not allow_historical:
        raise ValueError("Cagliari performance before monitored years")
    return title,composer,VENUE,sorted(found.items())
