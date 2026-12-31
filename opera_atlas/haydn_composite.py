"""Haydn tickets with independently presented multi-opera programme components."""
from datetime import date
from hashlib import sha256
from html import unescape
import re
from opera_atlas.haydn_rolling_opera import eligible_detail,DATE

def clean(s):return " ".join(unescape(re.sub(r"<[^>]+>"," ",s)).split())
def norm(s):return clean(s).casefold().replace("’","'")

def parse(html,url):
    if not eligible_detail(url):raise ValueError("unapproved Haydn event")
    if 'class="double-event-inner-program-list"' not in html:return None
    h=re.search(r'<h1 class="main-title">(.*?)</h1>',html,re.S)
    meta=re.search(r'<div class="date-address-container">(.*?)</div>',html,re.S)
    if not h or not meta or not re.search(r'/eventi/genere/opera["\'][^>]*>\s*Opera\s*</a>',html[:meta.start()],re.I):
        raise ValueError("unverified Haydn opera programme header")
    dates=DATE.findall(clean(meta[1]))
    if len(dates)!=1:raise ValueError("unverified Haydn programme time")
    day,month,year,hour,minute=map(int,dates[0])
    day=date(year,month,day).isoformat()
    where=clean(meta[1])
    if re.search(r"Teatro Comunale(?:\s*[-–]\s*Sala Grande)?\s+Piazza Verdi 40\s*[-–]\s*Bolzano",where,re.I):
        venue,city="Teatro Comunale di Bolzano","Bolzano"
    elif re.search(r"Teatro Sociale\s+Via Paolo Oss[-–]Mazzurana\s+19\s*[-–]\s*Trento",where,re.I):
        venue,city="Teatro Sociale","Trento"
    else:raise ValueError("unverified physical composite venue")
    season=re.search(r'href="https://www.haydn.it/programmi/stagione-dopera-(20\d\d)-(\d\d)"',html[meta.end():meta.end()+3500])
    if not season or (int(season[1])+1)%100!=int(season[2]) or year not in (int(season[1]),int(season[1])+1):raise ValueError("unverified composite season")
    programme=html.split('class="double-event-inner-program-list"',1)[1]
    # Only the structured programme before the description; no composer
    # biographies or incidental works elsewhere on the page.
    programme=re.split(r'<h2\b[^>]*>\s*Descrizione\s*</h2>',programme,maxsplit=1,flags=re.I)[0]
    blocks=re.split(r'<li class="double-single-event-inner-program">',programme)[1:]
    parts=[];credit_material=[]
    for block in blocks:
        heading=re.search(r'<h3\b[^>]*class="[^"]*opus-title[^"]*"[^>]*>(.*?)</h3>',block,re.S)
        if not heading:raise ValueError("missing component title")
        fields=[(clean(k),clean(v)) for k,v in re.findall(r'<span class="program-label">(.*?)</span>\s*<span\b[^>]*class="[^"]*program-value[^"]*"[^>]*>(.*?)</span>',block,re.S)]
        composer=[value for label,value in fields if label.casefold() in ("di","musica di")]
        if len(composer)!=1 or not all(any(label.casefold()==needed and value for label,value in fields) for needed in ("libretto","regia","direzione musicale")):
            raise ValueError("incomplete component credits")
        title=clean(heading[1]);parts.append({"title":title,"composer":composer[0]})
        credit_material.append((title,tuple((k,v) for k,v in fields if k and v)))
    if not 2<=len(parts)<=12:raise ValueError("not a multi-opera programme")
    expected=" – ".join(p["title"] for p in parts)
    if norm(clean(h[1]).replace(" - "," – "))!=norm(expected):raise ValueError("programme title conflicts with components")
    # Same season, venue, composition, conductor, production and artists.
    # No grouping by reused URL slug; different credited productions remain
    # distinct. Full credit signature is deterministic across separate pages.
    credit_str=str(credit_material)
    signature=sha256((season[1]+"/"+season[2]+"|"+city+"|"+venue+"|"+credit_str.casefold()).encode()).hexdigest()
    heading=" / ".join(p["title"]+" di "+p["composer"] for p in parts)
    return dict(parts=parts,venue=venue,city=city,day=day,clock=f"{hour:02d}:{minute:02d}",signature=signature,heading=heading)
