"""Official Monteverdi Festival producer archive; no repertoire whitelist."""
import re
from datetime import date
from urllib.parse import urlsplit
from opera_atlas.national_detail_parser import clean

KEY="monteverdi-festival-archive-rolling"
INDEX="https://www.teatroponchielli.it/archivio-stagioni-monteverdi-festival/"
HOST="www.teatroponchielli.it"
VENUES={
    "Teatro A. Ponchielli":("Cremona","Teatro Ponchielli"),
    "Teatro Scientifico del Bibiena, Mantova":("Mantova","Teatro Bibiena"),
    "Chiesa di Sant'Agostino (P.zza S. Agostino)":("Cremona","Chiesa di Sant’Agostino"),
}
class NotOpera(ValueError): pass

def eligible(url):
    p=urlsplit(url)
    return p.scheme=="https" and p.netloc==HOST and not p.query and not p.fragment and bool(re.fullmatch(r"/spettacolo/[a-z0-9-]+/",p.path))

def edition_url(html):
    years=[int(y) for y in re.findall(r'(?i)href=["\'](?:https://www\.teatroponchielli\.it)?/\?stagione=monteverdi-festival-(20\d{2})["\']',html)]
    if not years: raise ValueError("festival archive navigation not recognized")
    year=max(years)
    return f"https://{HOST}/stagione/monteverdi-festival-{year}/",year

def extract_index(html,year):
    cards=re.findall(r'(?is)<article\b[^>]*bs-show-item[^>]*stagione-monteverdi-festival-'+str(year)+r'[^>]*>.*?</article>',html)
    if not cards:raise ValueError("festival edition event cards not recognized")
    urls=set()
    for c in cards:
        for u in re.findall(r'(?is)<a\b[^>]*href="([^"]+)"',c):
            if eligible(u): urls.add(u)
    return sorted(urls)

def scan_calendar(html,fetch):
    target,year=edition_url(html)
    return extract_index(fetch(target),year),{"observed_season_year":year,"official_programme_url":target}
    
def parse_detail(html,url):
    if not eligible(url): raise ValueError("unapproved festival event URL")
    h=re.search(r'(?is)<h1\b[^>]*class="entry-title"[^>]*>(.*?)</h1>',html)
    credits=re.search(r'(?is)<div\b[^>]*class="event-secondary-info"[^>]*>(.*?)</div>',html)
    if not h or not credits:raise NotOpera("no independent operatic credits")
    title=clean(h[1]); credit=clean(credits[1])
    if not re.search(r'(?i)\bOpera\s+(?:scenica\s+)?(?:in\s+(?:un\s+prologo|\w+\s+att[oi]|forma\s+di\s+mosaico)|seria\b|comica\b)',credit) or not re.search(r'(?i)\bLibretto\s+di\b',credit):
        raise NotOpera("no explicitly credited complete opera")
    if re.search(r'(?i)\b(?:riduzione|pagine scelte|selezione di brani|estratti|spettacolo annullato|recita annullata|per le scuole)\b',credit):
        raise NotOpera("reduction, excerpts, cancellation or school-only")
    composers=[]
    for p in re.findall(r'(?is)<p\b[^>]*>(.*?)</p>',credits[1]):
        t=clean(p)
        m=re.search(r'(?i)\bMusica di\s+(.+?)\s+Libretto di\b',t)
        if m:composers.append(m[1].strip())
    if len(set(composers))!=1: raise ValueError("composer credit not verified")
    year=re.search(r'(?is)<span\b[^>]*class="stagione-monteverdi-festival-(20\d{2})"[^>]*>',html)
    if not year:raise NotOpera("not an explicit Monteverdi Festival edition")
    slots=[]
    for r in re.findall(r'(?is)<div\b[^>]*class="event-replica"[^>]*>(.*?)</div>',html):
        t=clean(r)
        m=re.search(r'\b(\d{2})\.(\d{2})\.(20\d{2})\s*-\s*h\.\s*(\d{1,2}):(\d{2})\b',t)
        v=re.search(r'(?is)<p\b[^>]*class="event-location"[^>]*>(.*?)</p>',r)
        if not m or not v:raise ValueError("incomplete date or physical venue")
        dd,mm,yyyy,hh,mi=m.groups()
        if yyyy!=year[1] or int(hh)>23 or int(mi)>59:raise ValueError("conflicting edition or time")
        name=clean(v[1])
        if not name:raise ValueError("missing physical venue")
        # Preserve unexpected real venue labels for editorial identity review.
        slots.append((date(int(yyyy),int(mm),int(dd)).isoformat(),f"{int(hh):02}:{mi}",VENUES.get(name,("",name))[1]))
    if not slots or len({v for _,_,v in slots})!=1:raise ValueError("missing or mixed physical venue")
    # Keep source heading; canonical identity normalization is separate.
    return title,composers[0],slots[0][2],sorted({(d,t) for d,t,_ in slots})
