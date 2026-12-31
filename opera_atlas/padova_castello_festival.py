"""Padova's permanent Castello Festival programme, scoped to Piazza Eremitani.

The official cards are mixed genres/months, not an opera-only catalogue.
Read the physical venue on each card and require first-party genre, composer,
date and clock on the event itself. No fixed repertoire or calendar year.
"""
from datetime import date
from html.parser import HTMLParser
import re
from urllib.parse import urljoin, urlsplit
from opera_atlas.credited_work import identity, name_after
from opera_atlas.national_detail_parser import clean, MONTHS

KEY = "padova-castello-festival-rolling"
INDEX = "https://www.castellofestival.it/programma/"
VENUE = "Piazza Eremitani"
CITY = "Padova"
PLACE = re.compile(r"\bPIAZZA\s+(?:DEGLI\s+)?EREMITANI\s*\|\s*PADOVA\b", re.I)
DAY = re.compile(r"\b(\d{1,2})\s+(" + "|".join(MONTHS) +
                 r")\s+(20\d{2})\s+ore\s+([01]?\d|2[0-3])[.:]([0-5]\d)\b", re.I)

class NotOpera(ValueError):
    """The event does not establish an eligible opera at this venue."""

def eligible(url):
    p=urlsplit(url)
    return (p.scheme=="https" and p.netloc=="www.castellofestival.it"
            and not p.query and not p.fragment
            and bool(re.fullmatch(r"/eventi/20\d{2}-\d{2}-\d{2}-[a-z0-9-]+/",p.path)))

class Cards(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.depth=0; self.links=set(); self.parts=[]; self.cards=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=="div":
            if self.depth:self.depth+=1
            elif a.get("data-elementor-type")=="loop-item":
                self.depth=1;self.links=set();self.parts=[]
        if self.depth and tag=="a" and a.get("href"):
            self.links.add(urljoin(INDEX,a["href"]))
    def handle_data(self,data):
        if self.depth:self.parts.append(data)
    def handle_endtag(self,tag):
        if tag=="div" and self.depth:
            self.depth-=1
            if not self.depth:self.cards.append((" ".join(" ".join(self.parts).split()),self.links))

def extract_index(html,url):
    if url!=INDEX:raise ValueError("unapproved Castello Festival programme")
    parser=Cards();parser.feed(html)
    if not parser.cards or not any(any(eligible(u) for u in links) for _,links in parser.cards):
        raise ValueError("Castello Festival calendar structure not recognized")
    return sorted({u for text,links in parser.cards if PLACE.search(text)
                   for u in links if eligible(u)})

def parse_detail(html,url,registry=None):
    if not eligible(url):raise ValueError("unapproved Castello Festival event")
    body=re.search(r'<div\b[^>]*\bdata-elementor-type="single-post"[^>]*>(.*)',html,re.S|re.I)
    title=re.search(r"<title>(.*?)\s*-\s*Castello Festival\s*</title>",html,re.S|re.I)
    if not body or not title:raise ValueError("Castello Festival event structure not recognized")
    primary=clean(body[1].split("BIGLIETTI",1)[0])
    header=clean(body[1].split("</section>",1)[0])
    heading=clean(title[1])
    if not PLACE.search(header):raise NotOpera("different physical venue")
    if re.search(r"\b(?:annullat[oaie]|rinviat[oaie]|cancellat[oaie]|riduzion[ei]|opera breve|scuole|famiglie|laboratorio|balletto|musical)\b",primary,re.I):
        raise NotOpera("excluded event category")
    if not re.search(r"\b(?:opera(?: lirica)?|melodramma|stagione lirica|dramma lirico)\b",primary,re.I):
        raise NotOpera("uncredited opera genre")
    # Read the credit only in the initial header, not a biography or a
    # list of musical excerpts in the festival description.
    credit=re.search(re.escape(heading)+r"\s+(?i:musica\s+di)\s+",header,re.I)
    if not credit:raise NotOpera("explicit work credit missing")
    if re.search(r"\b(?:arie tratte|selezione di arie|estratti|recital|galà)\b",primary,re.I):
        raise NotOpera("excerpts or gala")
    composer=name_after(header,credit.end())
    matches={(date(int(y),MONTHS[m.lower()],int(d)).isoformat(),f"{int(h):02d}:{mi}")
             for d,m,y,h,mi in DAY.findall(header)}
    if len(matches)!=1:raise ValueError("Castello Festival public clock not verified")
    day,clock=matches.pop()
    title,composer=identity(heading,composer,registry)
    return title,composer,VENUE,day,clock
