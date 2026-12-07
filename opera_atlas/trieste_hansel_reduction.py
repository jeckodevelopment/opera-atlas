"""Source-specific corroboration of Trieste's one-act Humperdinck production.

The official detail publishes two complete calendars plus a general full-price
ticket and discounts for schools/minors. Do not equate a morning performance
with a school-only booking. If a restriction or schedule change appears,
require review rather than silently promoting a different set of slots.
"""
from datetime import date
import re
import unicodedata
from opera_atlas.national_detail_parser import clean, MONTHS, MONTH_RE

URL="https://www.teatroverdi-trieste.com/it/spettacoli/la-fiaba-di-hansel-e-gretel/"
SOURCE="verdi-trieste-season-2026-27"
TITLE="Hänsel und Gretel"
COMPOSER="Engelbert Humperdinck"
VENUE="Sala Victor de Sabata"
PRODUCTION_TITLE="La fiaba di Hänsel e Gretel"
VERSION="Riduzione in un atto di Andrea Binetti; nuova orchestrazione di Matteo Boischio"
SLOTS=(
    ("2027-01-30","11:00"),("2027-01-30","18:00"),
    ("2027-01-31","17:00"),("2027-02-02","11:00"),
    ("2027-02-03","11:00"),("2027-02-11","11:00"),
    ("2027-02-12","11:00"),("2027-02-13","11:00"),
    ("2027-02-16","11:00"),("2027-02-16","18:00"),
    ("2027-02-19","11:00"),("2027-02-19","17:30"),
    ("2027-02-20","11:00"),
)
WEEKDAYS=("lunedì","martedì","mercoledì","giovedì","venerdì","sabato","domenica")
RX=re.compile(r"(?i)\b("+"|".join(WEEKDAYS)+r")\s+(\d{1,2})\s+("+MONTH_RE+
              r")\s+(20\d{2})\s+ore\s+([01]?\d|2[0-3])[.:]([0-5]\d)\b")
EXTRA=re.compile(r"(?i)^\s+e\s+(?:ore\s+)?([01]?\d|2[0-3])[.:]([0-5]\d)\b")
RESTRICTED=re.compile(r"(?i)\b(?:annullat[oaie]|rinviat[oaie]|cancellat[oaie]|"
                      r"riservat[oaie]\s+(?:alle\s+)?scuole|solo\s+(?:per\s+)?(?:le\s+)?scuole|"
                      r"esclusivamente\s+(?:per\s+)?(?:le\s+)?scuole)\b")

def parse_slots(text):
    slots=[]
    if RESTRICTED.search(text):raise ValueError("unresolved Trieste restriction")
    for match in RX.finditer(text):
        weekday,day,month,year,hour,minute=match.groups()
        actual=date(int(year),MONTHS[month.casefold()],int(day))
        if actual.weekday()!=WEEKDAYS.index(weekday.casefold()):
            raise ValueError("Trieste weekday mismatch")
        slots.append((actual.isoformat(),f"{int(hour):02d}:{minute}"))
        extra=EXTRA.match(text[match.end():])
        if extra:slots.append((actual.isoformat(),f"{int(extra[1]):02d}:{extra[2]}"))
    if len(set(slots))!=len(slots):
        raise ValueError("duplicate Trieste recital slot")
    return sorted(slots)

def parse(html,*,url,heading):
    if url!=URL or unicodedata.normalize("NFC",heading)!=PRODUCTION_TITLE:
        raise ValueError("unverified Trieste adaptation identity")
    body=unicodedata.normalize("NFC",clean(html))
    if not all(re.search(pattern,body,re.I) for pattern in (
            r"\bMusica di Engelbert Humperdinck\b",
            r"\bNuova orchestrazione di\s+Matteo Boischio\b",
            r"\bRiduzione in un atto di\s+Andrea Binetti\b",
            r"\bSala Victor de Sabata\s*[–—-]\s*Ridotto del Teatro Verdi\b",
            r"\bBiglietto intero\s+10\s+euro\b",
            r"\bRidotto under 18 e scuole\s+5\s+euro\b")):
        raise ValueError("Trieste adaptation, actual venue or general public tariff missing")
    start=body.find("Tutte le info")
    end=body.find("Visualizza tutte le date",start)
    detail=body.rfind("Altre info")
    if min(start,end,detail)<0 or not start<end<detail:
        raise ValueError("two official Trieste calendars required")
    bottom=body[detail:].split("Season Sponsor",1)[0].split("Stagione Sponsor",1)[0]
    if parse_slots(body[start:end])!=list(SLOTS) or parse_slots(bottom)!=list(SLOTS):
        raise ValueError("Trieste calendars incomplete or revised; review required")
    return TITLE,COMPOSER,VENUE,list(SLOTS)

def verified_rows(rows):
    """Reject old, partial, duplicated or incorrectly attributed checkpoint rows."""
    from datetime import datetime
    from zoneinfo import ZoneInfo
    if not isinstance(rows,list):return False
    slots=[]
    try:
        for row in rows:
            if (row["event_title"],row["composer"],row["venue"])!=(TITLE,COMPOSER,VENUE):return False
            stamp=datetime.fromisoformat(row["starts_at"])
            if stamp.tzinfo is None or stamp.utcoffset() is None:return False
            local=stamp.astimezone(ZoneInfo("Europe/Rome"))
            if local.date().isoformat()!=row["date"]:return False
            slots.append((row["date"],local.strftime("%H:%M")))
    except (KeyError,ValueError,TypeError):return False
    return sorted(slots)==list(SLOTS)
