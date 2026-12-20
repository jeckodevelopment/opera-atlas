"""The official festival preview has dated opera cards, not detail links.

Each work has its own source-bound identity on the same first-party URL.
Never invent event URLs, attribute all three works to one venue, or infer
the recital year from the page's update date. The reviewed 2027 fixture
is not reused for later editions.
"""
from datetime import date
import re
from opera_atlas.national_detail_parser import clean

URL="https://www.donizettiopera.org/it/opere-2027/"
KEY="donizetti-opera-2027"
POLIUTO="donizetti-poliuto-opera-2027"
FILLE="donizetti-fille-opera-2027"
KEYS=frozenset((KEY,POLIUTO,FILLE))
# Fixed acquisition scopes share the parent official index;
# only the parent discovers future editions.
DELEGATED_SCOPES={POLIUTO:KEY,FILLE:KEY}
COMPOSER="Gaetano Donizetti"
WORKS={
    POLIUTO:("Poliuto","POLIUTO","Teatro Donizetti",((12,"20:00"),(20,"20:00"),(28,"15:30"))),
    KEY:("Otto mesi in due ore o sia Gli esiliati in Siberia","OTTO MESI IN DUE ORE","Teatro Sociale",((13,"20:00"),(21,"15:30"),(26,"20:00"))),
    FILLE:("La fille du régiment","LA FILLE DU RÉGIMENT","Teatro Donizetti",((14,"15:30"),(19,"20:00"),(27,"20:00"))),
}
WEEKDAYS=("lunedì","martedì","mercoledì","giovedì","venerdì","sabato","domenica")
RX=re.compile(r"(?i)\b("+"|".join(WEEKDAYS)+r")\s+(\d{1,2})\s+novembre\s+ore\s+([01]?\d|2[0-3])[.:]([0-5]\d)\b")

def parse_preview(html:str,*,url:str):
    if url!=URL:raise ValueError("unapproved Donizetti preview URL")
    body=clean(html)
    start=re.search(r"(?i)\b(?:Opere 2027|Anteprima Festival 2027)\s+Festival internazionale dedicato al celebre compositore bergamasco\s+che anima i teatri della [“\"']?Città di Gaetano Donizetti[”\"']? dal 12 al 29 novembre 2027\b",body)
    if not start:raise ValueError("Donizetti 2027 edition and composer unverified")
    # The cards put the venue and dates BEFORE each opera heading.
    result={}
    remainder=body[start.end():]
    for key,(canonical,heading,venue,expected) in WORKS.items():
        match=re.search(r"(?i)\b"+re.escape(heading)+r"\b",remainder)
        if not match:raise ValueError("missing Donizetti opera card")
        card=remainder[:match.start()]
        if re.search(r"(?i)\b(?:annullat[oaie]|rinviat[oaie]|cancellat[oaie]|riservat[oaie] alle scuole)\b",card):
            raise ValueError("Donizetti schedule restriction")
        venues=list(re.finditer(r"(?i)\b(Teatro Donizetti|Teatro Sociale)\b",card))
        if not venues or venues[-1][1].casefold()!=venue.casefold():
            raise ValueError("Donizetti card venue mismatch")
        section=card[venues[-1].end():]
        rows=[]
        for weekday,day,hour,minute in RX.findall(section):
            stamp=date(2027,11,int(day))
            if stamp.weekday()!=WEEKDAYS.index(weekday.casefold()):
                raise ValueError("Donizetti weekday mismatch")
            rows.append((int(day),f"{int(hour):02d}:{minute}"))
        if tuple(sorted(rows))!=expected or len(RX.findall(card))!=len(expected):
            raise ValueError("Donizetti card dates changed or incomplete")
        result[key]=(canonical,COMPOSER,venue,[(date(2027,11,d).isoformat(),t) for d,t in rows])
        remainder=remainder[match.end():]
    return result

def parse_work(html:str,*,source_key:str,url:str):
    if source_key not in KEYS:raise ValueError("unapproved Donizetti preview identity")
    return parse_preview(html,url=url)[source_key]
