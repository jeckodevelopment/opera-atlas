"""Strict factual showtimes from Teatro Grande Brescia's opera detail pages.

The official page gives dated Turno A/B cards before the work description.
A two-opera bill requires separate work identities and is not treated as
one canonically recognised work by this single-work parser.
"""
from __future__ import annotations
import re
from datetime import date
from html.parser import HTMLParser
from urllib.parse import urlsplit
from opera_atlas.national_detail_parser import clean
from scripts.publish_catalog_v2 import normalized

MONTHS={"gennaio":1,"febbraio":2,"marzo":3,"aprile":4,"maggio":5,
        "giugno":6,"luglio":7,"agosto":8,"settembre":9,"ottobre":10,
        "novembre":11,"dicembre":12}
WEEKDAYS=r"(?:lunedì|martedì|mercoledì|giovedì|venerdì|sabato|domenica)"
DATES=re.compile(r"(?i)\b("+WEEKDAYS+r")\s+(\d{1,2})\s+("+
                 "|".join(MONTHS)+r")\s+(20\d{2})\s+"+
                 r"([01]?\d|2[0-3]):([0-5]\d),\s*Sala Grande\b")
MONTH_RE=r"(?i)\b(?:turno\s+[A-Z])\s+"
CANCEL=re.compile(r"(?i)\b(?:annullat[oaie]|rinviat[oaie]|cancellat[oaie])\b")

class Heading(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.in_h1=False
        self.h1=None
        self.buf=[]
    def handle_starttag(self,tag,attrs):
        if tag=="h1" and self.h1 is None:self.in_h1=True
    def handle_endtag(self,tag):
        if tag=="h1" and self.in_h1:
            self.h1=" ".join("".join(self.buf).split())
            self.in_h1=False
    def handle_data(self,data):
        if self.in_h1:self.buf.append(data)

def canonical_text(value:str)->str:
    return normalized(value).replace("’","\u0027")

def parse_brescia_detail(html:str,*,url:str,title:str,composer:str):
    parsed=urlsplit(url)
    if (parsed.scheme!="https" or parsed.hostname!="teatrogrande.it"
        or parsed.username or parsed.password or parsed.port is not None
        or parsed.query or parsed.fragment
        or not re.fullmatch(r"/it/stagioni/20\d{2}/[a-z0-9-]+",parsed.path)):
        raise ValueError("untrusted Brescia opera detail")
    heading=Heading()
    heading.feed(html)
    # A combined programme requires separate canonical work paths.
    if not heading.h1 or "/" in heading.h1.split(" di ")[0]:
        raise ValueError("combined bill requires separate work evidence")
    if canonical_text(heading.h1)!=canonical_text(title+" di "+composer):
        raise ValueError("official opera or composer heading mismatch")
    return ticket_dates(html,url=url,heading=heading.h1)


def ticket_dates(html:str,*,url:str,heading:str):
    parsed=urlsplit(url)
    if (parsed.scheme!="https" or parsed.hostname!="teatrogrande.it"
        or parsed.query or parsed.fragment or parsed.port is not None
        or parsed.username or parsed.password
        or not re.fullmatch(r"/it/stagioni/20\d{2}/[a-z0-9-]+",parsed.path)):
        raise ValueError("untrusted Brescia ticket source")
    text=clean(html)
    # Delimit ticket cards before the actual work heading; this excludes
    # price tables and dated accessibility activities lower on the page.
    head_position=text.find(heading)
    if head_position<0:raise ValueError("missing official opera heading in text")
    prefix=text[:head_position]
    start=re.search(r"(?i)\bTurno\s+A\b",prefix)
    if not start:raise ValueError("official ticket showtime cards absent")
    segment=prefix[start.start():]
    if CANCEL.search(prefix):raise ValueError("cancelled or moved performance")
    matches=list(DATES.finditer(segment))
    if not matches:raise ValueError("no dated Sala Grande ticket showtimes")
    # Every ticket turn label must have an independently dated showtime.
    turns=re.findall(r"(?i)\bTurno\s+[A-Z]\b",segment)
    if len(turns)!=len(matches):
        raise ValueError("incomplete dated ticket cards")
    found={}
    for match in matches:
        day=date(int(match[4]),MONTHS[match[3].casefold()],int(match[2]))
        if day.year!=int(parsed.path.split("/")[3]):
            raise ValueError("detail season and recita year conflict")
        key=day.isoformat()
        if key in found:raise ValueError("ambiguous repeated opera date")
        found[key]=f"{int(match[5]):02d}:{match[6]}"
    return sorted(found.items())


def parse_brescia_credited_detail(html: str, *, url: str, works: dict):
    """Read a single official heading and corroborate its music credit."""
    heading=Heading()
    heading.feed(html)
    if not heading.h1 or " di " not in heading.h1:
        raise ValueError("missing Brescia work heading")
    title,composer=heading.h1.rsplit(" di ",1)
    if "/" in title or "/" in composer:
        raise ValueError("combined bill requires separate credits")
    text=clean(html)
    pos=text.find(heading.h1)
    if pos<0 or not re.search(
            r"(?i)\b(?:Parole\s+e\s+)?Musica\s+di\s+"+
            re.escape(composer)+r"\b",text[pos+len(heading.h1):pos+1200]):
        raise ValueError("missing Brescia independent composer credit")
    from opera_atlas.credited_work import identity
    title,composer=identity(title,composer,{"works":works})
    return title,composer,ticket_dates(html,url=url,heading=heading.h1)


DOUBLE_TITLE="Cavalleria Rusticana/Pagliacci"
DOUBLE_COMPOSERS="Pietro Mascagni/Ruggero Leoncavallo"

def parse_brescia_double_bill(html:str,*,url:str,works:dict):
    """Return two separately identified works sharing one official ticket schedule.

    A shared official bill is not a new opera or duplicate event: each of its
    two existing work identities receives the same independently dated slots.
    Fail closed on missing/ambiguous composer or venue evidence.
    """
    parsed=urlsplit(url)
    if (parsed.scheme!="https" or parsed.hostname!="teatrogrande.it"
        or parsed.query or parsed.fragment or parsed.port is not None
        or parsed.username or parsed.password
        or not re.fullmatch(r"/it/stagioni/20\d{2}/[a-z0-9-]+",parsed.path)):
        raise ValueError("untrusted Brescia double-bill URL")
    heading=Heading()
    heading.feed(html)
    if not heading.h1 or " di " not in heading.h1:
        raise ValueError("missing double-bill heading")
    titles,credits=heading.h1.rsplit(" di ",1)
    titles=[x.strip() for x in titles.split("/")]
    composers=[x.strip() for x in credits.split("/")]
    if not 2<=len(titles)<=8 or len(titles)!=len(composers):
        raise ValueError("ambiguous double-bill credits")
    text=clean(html)
    recognized=[]
    from opera_atlas.credited_work import identity
    seen=set()
    for title,composer in zip(titles,composers):
        # Each component must have its own genre and composer credit in
        # the official description. A composite heading alone is insufficient.
        pattern=(r"(?i)\b"+re.escape(title)+r"\s+"
                 r"(?:Melodramma|Dramma|Opera|Commedia)\b.{0,250}?"
                 r"(?:Parole\s+e\s+)?Musica\s+di\s+"+re.escape(composer)+r"\b")
        if not re.search(pattern,text):
            raise ValueError("independent work credit missing")
        title,composer=identity(title,composer,{"works":works})
        if (title,composer) in seen:
            raise ValueError("duplicate Brescia work")
        seen.add((title,composer))
        recognized.append({"title":title,"composer":composer})
    dates=ticket_dates(html,url=url,heading=heading.h1)
    return [{"event_title":w["title"],"composer":w["composer"],
             "date":day,"clock":hour,"venue":"Teatro Grande"}
            for w in recognized for day,hour in dates]
