"""Official rolling calendar of Teatro Valentino Garavani, Voghera.

Mixed programme: only first-party opera credits qualify. Navigation and
unrelated concerts are not work identities. A verified empty calendar is valid.
"""
from datetime import date
from html.parser import HTMLParser
import re
from urllib.parse import urljoin, urlsplit, parse_qsl

from opera_atlas.asti_alfieri_parser import Reader
from opera_atlas.credited_work import identity, name_after

KEY = "voghera-valentino-rolling-opera"
INDEX = "https://www.teatrovalentinogaravani.it/eventi/"
VENUE = "Teatro Valentino Garavani"
HOST = urlsplit(INDEX).hostname
MONTHS = "gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre".split()
DATE = re.compile(r"\b(\d{1,2})\s+(" + "|".join(MONTHS) + r")\s+(20\d{2})\s*,?\s*ore\s+([01]?\d|2[0-3])[.:]([0-5]\d)\b", re.I)
OPERA = re.compile(r"\b(?:opera\s+(?:di|lirica|in\s+(?:un[oa]?|due|tre|quattro|cinque)|buffa|seria)|melodramma|dramma\s+lirico)\b", re.I)
EXCLUDED = re.compile(r"\b(?:opera\s+breve|riduzion[ei]|ridott[oaie]|selezion[ei]|estratti|versione\s+breve|per\s+le\s+scuole|scolastich[ei]|anteprima\s+giovani)\b", re.I)
CANCELLED = re.compile(r"\b(?:annullat[oaie]|rinviat[oaie]|cancellat[oaie])\b", re.I)


def same_host(url):
    p = urlsplit(url)
    return p.scheme == "https" and p.netloc == HOST and not p.fragment


def eligible_detail(url):
    p = urlsplit(url)
    return bool(same_host(url) and not p.query and re.fullmatch(r"/evento/[a-z0-9-]+/",p.path))


def calendar_page(url):
    p = urlsplit(url)
    return bool(same_host(url) and re.fullmatch(r"/eventi/(?:elenco/)?(?:page/[1-9]\d*/)?",p.path)
                and all(k in {"eventDisplay","tribe-bar-date","tribe_paged"} and v not in {"past","all"}
                        for k,v in parse_qsl(p.query)))


class Calendar(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.card = None; self.cards = []; self.has_list = False
        self.next = []; self.end = False; self.has_messages = False; self.text = []
        self.skip = 0
    def handle_starttag(self,tag,attrs):
        a = dict(attrs); classes = set(a.get('class','').split())
        if tag in ('script','style','noscript'): self.skip += 1
        if self.skip: return
        if 'tribe-events-calendar-list' in classes: self.has_list = True
        if 'tribe-events-c-messages' in classes: self.has_messages = True
        if tag == 'article' and 'tribe-events-calendar-list__event' in classes:
            if self.card is not None: raise ValueError('nested calendar card')
            self.card = {'links':[], 'text':[]}
        if self.card is not None and tag == 'a' and 'tribe-events-calendar-list__event-title-link' in classes:
            self.card['links'].append(a.get('href',''))
        if 'tribe-events-c-nav__next' in classes:
            if tag == 'a': self.next.append(a.get('href',''))
            elif tag == 'button' and 'disabled' in a: self.end = True
    def handle_endtag(self,tag):
        if tag in ('script','style','noscript'):
            self.skip=max(0,self.skip-1)
        if not self.skip and tag == 'article' and self.card is not None:
            self.cards.append(self.card); self.card=None
    def handle_data(self,data):
        if self.skip: return
        value=' '.join(data.split())
        if value:
            self.text.append(value)
            if self.card is not None: self.card['text'].append(value)


def read_page(html,url):
    if not calendar_page(url): raise ValueError('unapproved Voghera calendar')
    p=Calendar();p.feed(html)
    empty_notice=(not p.cards and p.has_messages and re.search(r'non ci sono eventi previsti|nessun evento in programma', ' '.join(p.text),re.I))
    if p.card is not None or (not p.has_list and not empty_notice) or (not p.cards and not empty_notice):
        raise ValueError('official calendar structure missing')
    if p.next and p.end: raise ValueError('conflicting calendar pagination')
    if not p.next and not p.end and p.cards: raise ValueError('calendar pagination not verified')
    urls=[]
    for card in p.cards:
        links={urljoin(url,h) for h in card['links'] if h}
        if len(links)!=1 or not eligible_detail(next(iter(links))): raise ValueError('event card has no official detail')
        body=' '.join(card['text'])
        if not body: raise ValueError('empty event card')
        if OPERA.search(body) and not EXCLUDED.search(body) and not CANCELLED.search(body):
            urls.append(next(iter(links)))
    links={urljoin(url,n) for n in p.next if n}
    if p.next and (len(links)!=1 or not calendar_page(next(iter(links)))): raise ValueError('unapproved next calendar page')
    return sorted(set(urls)), next(iter(links),None),len(p.cards)


def scan_calendar(html,fetch):
    url=INDEX; seen=set(); links=set(); cards=0
    for _ in range(12):
        if url in seen: raise ValueError('calendar pagination loop')
        seen.add(url)
        current,next_url,n=read_page(html,url);links.update(current);cards+=n
        if next_url is None: return sorted(links),{'pagination_complete':True,'calendar_event_count':cards,'empty_official_opera_calendar':not links}
        from opera_atlas.controlled_fetch import AccessDenied
        url=next_url
        try:
            html=fetch(url)
        except AccessDenied as exc:
            if str(exc)!="robots.txt denies access":
                raise
            return sorted(links),{"pagination_complete":False,"calendar_event_count":cards,
                                  "diagnostic":"partial_page_access_denied",
                                  "independent_pages_denied":1,
                                  "empty_official_opera_calendar":False}
    raise ValueError('calendar pagination limit')


class Description(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True); self.depth=0; self.parts=[]
    def handle_starttag(self,tag,attrs):
        if tag=='div':
            if self.depth: self.depth+=1
            elif 'tribe-events-single-event-description' in dict(attrs).get('class','').split(): self.depth=1
    def handle_endtag(self,tag):
        if tag=='div' and self.depth: self.depth-=1
    def handle_data(self,data):
        if self.depth and data.strip(): self.parts.append(' '.join(data.split()))


def parse_detail(html,url,registry):
    if not eligible_detail(url): raise ValueError('unapproved Voghera event')
    page=Reader();page.feed(html);title=' '.join(page.h1).strip()
    primary=Description();primary.feed(html);body=' '.join(primary.parts)
    visible=' '.join(page.parts)
    if not re.search(r'\bLuogo\s+'+re.escape(VENUE)+r'\s+Via Emilia,?\s*75\s+Voghera\b',visible,re.I):
        raise ValueError('official event venue missing')
    genre=OPERA.search(body[:700])
    musical_context=re.search(r'\b(?:libretto|direttore d[’\']orchestra|direzione musicale|melodramma|opera lirica|opera in (?:un[oa]?|due|tre|quattro|cinque))\b',body[:1200],re.I)
    if not title or not genre or not musical_context or EXCLUDED.search(body) or CANCELLED.search(body):
        raise ValueError('not an explicit complete public opera')
    credits={name_after(body,m.end()) for m in re.finditer(r'\b(?:opera|musica)\s+di\s+',body[:700],re.I)}
    if len(credits)!=1: raise ValueError('composer credit missing or ambiguous')
    slots=set()
    for d,month,y,h,m in DATE.findall(body[:700]):
        slots.add((date(int(y),MONTHS.index(month.lower())+1,int(d)).isoformat(),f'{int(h):02d}:{m}'))
    if not slots: raise ValueError('official dated performance missing')
    title,composer=identity(title,credits.pop(),registry)
    return [{'event_title':title,'composer':composer,'venue':VENUE,'date':day,'starts_at':clock} for day,clock in sorted(slots)]
