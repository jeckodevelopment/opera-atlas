"""Supplementary Opera Oggi events from Livorno's official tourism calendar.

The producer's seasonal Lirica archive omits chamber productions. This source
uses the theatre-specific calendar, requires explicit Opera Oggi and artistic
credits, and takes the year from the event's visible date, not calendar widgets.
"""
from datetime import date
import re
from urllib.parse import urlsplit
from opera_atlas.national_detail_parser import clean, MONTHS

KEY="livorno-visit-opera-oggi"
INDEX="https://eventi.visit-livorno.it/teatro/teatro-goldoni/"
VENUE="La Goldonetta"

class NotOpera(ValueError):
    pass

def eligible(url):
    p=urlsplit(url)
    return (p.scheme=="https" and p.netloc=="eventi.visit-livorno.it"
            and not p.query and not p.fragment
            and bool(re.fullmatch(r"/evento/[a-z0-9-]+/",p.path)))

def extract_index(html,url):
    if url!=INDEX or not re.search(r'(?is)<h2[^>]*>\s*Teatro Goldoni\s*</h2>',html):
        raise ValueError("unrecognized theatre calendar")
    section=re.search(r'(?is)Eventi del teatro</h3>(.*?)(?:Le ultime news</h3>)',html)
    if not section:
        raise ValueError("theatre event cards not recognized")
    links=set()
    for card in section[1].split('<div class="c-card1 ">')[1:]:
        detail=re.search(r'<a title="Scheda di dettaglio" href="([^"]+)"',card)
        producer=re.search(r'<a title="Sito web" href="https://www\.goldoniteatro\.it/spettacoli/[^"]+"',card)
        if detail and producer and eligible(detail[1]):
            links.add(detail[1])
    return sorted(links)

def parse_detail(html,url):
    if not eligible(url):raise ValueError("unapproved Livorno event")
    heading=re.search(r'(?is)<h1[^>]*class="[^"]*c-contentblock__title[^"]*"[^>]*>(.*?)</h1>',html)
    if not heading:raise ValueError("event title not found")
    title=clean(heading[1])
    info=re.search(r'(?is)<div[^>]*class="[^"]*main-info-box[^"]*"[^>]*>(.*?)</div>',html[heading.end():])
    if not info:raise ValueError("event programme not recognized")
    body=clean(info[1])
    if not re.search(r'(?i)\bOPERA OGGI\b',body):
        raise NotOpera("not supplementary Opera Oggi programme")
    if re.search(r'(?i)\b(?:annullat[oaie]|rinviat[oaie]|riduzione per le scuole|riservato alle scuole)\b',body):
        raise NotOpera("cancelled or excluded production")
    if not re.search(r'(?i)\blibretto\b',body) or not re.search(r'(?i)\bregia\b',body):
        raise NotOpera("no verified dramatic opera credits")
    composer=re.search(r'(?i)\bmusica(?:\s+di)?\s+([A-Za-zÀ-ÿ.\'’\-]+(?:\s+[A-Za-zÀ-ÿ.\'’\-]+){1,4})\s+libretto\b',body)
    if not composer:raise ValueError("composer credit not verified")
    # The visible event date next to the venue is authoritative; CMS calendar
    # export links can contain unrelated years.
    before=html[max(0,heading.start()-5000):heading.start()]
    years=set(re.findall(r'(?i)\b\d{1,2}\s+(?:'+'|'.join(MONTHS)+r')\s+(20\d{2})\b',clean(before)))
    if len(years)!=1:raise ValueError("event year not verified")
    slots=[]
    for m in re.finditer(r'(?i)\b(\d{1,2})\s+('+'|'.join(MONTHS)+r')\s*,?\s*ore\s+([01]?\d|2[0-3])(?:[.:]([0-5]\d))?\s*[-–—]\s*(?:La\s+)?Goldonetta\b',body):
        d,month,hour,minute=m.groups()
        slots.append((date(int(next(iter(years))),MONTHS[month.lower()],int(d)).isoformat(),f"{int(hour):02d}:{minute or '00'}"))
    if not slots:raise NotOpera("no explicitly dated Goldonetta performance")
    return title,composer[1],VENUE,sorted(set(slots))
