"""Bellini International Context official rolling theatre programme.

The festival's repeated date cards link a single production detail. The
physical venue comes from that detail's header, never the producer/botteghino.
Scope: core opera venues of Catania, with other festival venues reviewed separately.
"""
import re
from datetime import date
from urllib.parse import urlsplit
from opera_atlas.national_detail_parser import clean, MONTHS
KEY="bellini-international-context-rolling"
INDEX="https://www.belliniinternationalcontext.it/"
VENUES=("Teatro Metropolitan","Teatro Massimo Bellini","Teatro Sangiorgi")
class NotOpera(ValueError):pass

def eligible(url):
    p=urlsplit(url)
    return p.scheme=="https" and p.netloc=="www.belliniinternationalcontext.it" and not p.query and not p.fragment and bool(re.fullmatch(r"/[a-z0-9-]+/",p.path))

def extract_index(html,url):
    if url!=INDEX:raise ValueError("unapproved festival programme")
    cards=html.split('class="brz-carousel__item"')[1:]
    if not cards:raise ValueError("festival event cards not recognized")
    links=set()
    for c in cards:
        a=re.search(r'<a class="brz-a brz-container-link"[^>]*href="([^"]+)"',c)
        if not a or not eligible(a[1]):continue
        txt=clean(c[:a.start()])
        if any(re.search(r'(?i)\bCatania,\s*'+re.escape(v)+r'\b',txt) for v in VENUES):
            links.add(a[1])
    return sorted(links)

def parse_detail(html,url):
    if not eligible(url):raise ValueError("unapproved festival event")
    text=clean(html)
    if "Tutti gli eventi" not in text:raise ValueError("festival event boundary not recognized")
    top=text.split("Tutti gli eventi",1)[0].split("Gli Artisti",1)[0]
    # The browser title is not the work identity. The first matching
    # primary title heading is immediately before independent work credits.
    headings=[clean(x) for x in re.findall(r'(?is)<h[12]\b[^>]*>(.*?)</h[12]>',html)]
    for title in headings:
        if not title or title=="Catania":continue
        found=re.search(re.escape(title)+r"\s+(?:Opera|Dramma|Melodramma|Singspiel)\b",top,re.I)
        if found:break
    else:raise NotOpera("no explicitly credited complete opera")
    # Prefer the work's credited section not unrelated cast or ticket agent.
    work=top[found.start():]
    if re.search(r'(?i)\b(?:pagine scelte|estratti|riduzione|selezione di brani|recita annullata|spettacolo annullato)\b',work):
        raise NotOpera("excerpts, reduction or cancellation")
    # The source puts its precise composer credit in a separate paragraph.
    source_credit=[]
    for p in re.findall(r'(?is)<p\b[^>]*>(.*?)</p>',html.split('Tutti gli eventi',1)[0].split('Gli Artisti',1)[0]):
        t=clean(p)
        if re.fullmatch(r'(?i)Musica di [A-Za-zÀ-ÿ.\'’\-]+(?:\s+[A-Za-zÀ-ÿ.\'’\-]+){1,5}',t):
            source_credit.append(t[10:].strip())
            break
    if not source_credit:raise ValueError("composer credit not verified")
    # The header before the opera title identifies the hall. Ignore casting
    # and later links to the ticket office of Teatro Massimo Bellini.
    prefix=top[:found.start()]
    venues=[v for v in VENUES if re.search(re.escape(v)+r"\b",prefix,re.I)]
    if len(venues)!=1:raise NotOpera("physical venue outside verified Catania theatre scope")
    slots=[]
    for m in re.finditer(r'(?i)\b(?:luned[iì]|marted[iì]|mercoled[iì]|gioved[iì]|venerd[iì]|sabato|domenica),?\s*(\d{1,2})\s+('+"|".join(MONTHS)+r')\s+(20\d{2}),?\s*ore\s*(\d{1,2})[.,:](\d{2})\b',work):
        d,month,y,h,mi=m.groups()
        if int(h)>23 or int(mi)>59:raise ValueError("invalid performance clock")
        slots.append((date(int(y),MONTHS[month.lower()],int(d)).isoformat(),f"{int(h):02}:{mi}"))
    if not slots:raise ValueError("individual public recital dates missing")
    return title,source_credit[0],venues[0],sorted(set(slots))
