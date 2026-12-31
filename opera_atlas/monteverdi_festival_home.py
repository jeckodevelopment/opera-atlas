"""Current Monteverdi Festival programme, announced opera section only."""
import re
from datetime import date
from opera_atlas.national_detail_parser import clean

KEY="monteverdi-festival-current-rolling"
INDEX="https://www.monteverdifestivalcremona.it/"
VENUES={"Teatro Ponchielli, Cremona":"Teatro Ponchielli",
        "Teatro A. Ponchielli, Cremona":"Teatro Ponchielli",
        "Teatro Scientifico del Bibiena, Mantova":"Teatro Bibiena",
        "Chiesa di Sant’Agostino":"Chiesa di Sant’Agostino"}
MONTHS=dict(zip("gen feb mar apr mag giu lug ago set ott nov dic".split(),range(1,13)))

def parse(html,url=INDEX):
    if url!=INDEX:raise ValueError("unapproved festival programme")
    header=clean(html).split("ARCHIVO PASSATE EDIZIONI",1)[0]
    year=re.search(r"(?i)\b\d+ª\s+edizione\s+\d{1,2}\s*[-–]\s*\d{1,2}\s+[A-ZÀ-Ü]+\s+(20\d{2})\b",header)
    if not year:raise ValueError("edition year not verified")
    headings=re.findall(r'(?is)<p\b[^>]*class="[^"]*\bgspb_heading\b[^"]*"[^>]*>(.*?)</p>',html)
    sections=[i for i,h in enumerate(headings) if clean(h).upper()=="OPERA"]
    if len(sections)!=1:raise ValueError("opera section not recognized")
    start=sections[0]+1
    end=next((i for i in range(start,len(headings)) if clean(headings[i]).upper() in {"CONCERTI","INCURSIONI","INSIGHT"}),None)
    if end is None:raise ValueError("opera section boundary missing")
    rows=[];items=headings[start:end]
    for index,h in enumerate(items):
        title=re.match(r"(?is)\s*<strong>(.*?)</strong>\s*di\s+(.+)",h)
        if not title:continue
        name,composer=clean(title[1]),clean(title[2])
        if index+1>=len(items):raise ValueError("opera dates missing")
        schedule=clean(items[index+1])
        date_text,sep,location=schedule.partition("|")
        if not sep or not location.strip():raise ValueError("missing physical venue")
        # Every comma-separated independently ticketed date must parse.
        for slot in date_text.split(","):
            m=re.fullmatch(r"(?i)\s*(?:lun|mar|mer|gio|ven|sab|dom)\s+(\d{1,2})\s+([a-z]{3})\s+ore\s+(\d{1,2}):(\d{2})\s*",slot)
            if not m or m[2].lower() not in MONTHS or int(m[3])>23 or int(m[4])>59:
                raise ValueError("invalid individual recital")
            rows.append({"event_title":name,"composer":composer,"venue":VENUES.get(location.strip(),location.strip()),"date":date(int(year[1]),MONTHS[m[2].lower()],int(m[1])).isoformat(),"clock":f"{int(m[3]):02}:{m[4]}"})
    if items and not rows:raise ValueError("opera schedule structure not recognized")
    if len({(r["event_title"],r["composer"],r["venue"],r["date"],r["clock"]) for r in rows})!=len(rows):
        raise ValueError("duplicated official performance slots")
    return rows
