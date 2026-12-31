"""Regional venue calendar + exact municipal performance releases for Rimini.

The regional cards are discovery evidence only: their date ranges must never
be expanded into invented performances. Exact day/time and the credited work
must be corroborated by the theatre's own operator, the Comune di Rimini.
"""
from datetime import date
from html import unescape
from urllib.parse import urlsplit, urljoin, urlencode
import re
import unicodedata

KEY = 'rimini-galli-rolling-opera'
REGIONAL_ORIGIN = 'https://spettacolo.emiliaromagnacultura.it/'
REGIONAL_INDEX = REGIONAL_ORIGIN + 'it/luogo/teatro-amintore-galli/'
CITY = ORIGIN = 'https://www.comune.rimini.it/'
INDEX = CITY + 'vivere-il-comune/luoghi/centro-la-cultura/teatro-amintore-galli'
VENUE = 'Teatro Amintore Galli'
MONTHS = dict(zip('gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre'.split(), range(1,13)))
MONTH = '|'.join(MONTHS)
GENRE = r'\b(?:dramma lirico|melodramma|opera lirica|opera in \w+ att[oi]|opera di \w+ att[oi]|dramma giocoso|opera buffa|opera comica|farsa in un atto|opera seria|opera semiseria|tragedia lirica)\b'
EXCLUDED = r'\b(?:riduzione|versione ridotta|opera pocket|per le scuole|riservat[oa] alle scuole|opera pop|melologo|balletto|coreografia)\b'
DATE_CLOCK = re.compile(r'\b(\d{1,2})[°º]?\s+('+MONTH+r')(?:\s+(20\d{2}))?\s*(?:[,–(-]\s*)?(?:alle\s+)?ore\s+(\d{1,2})(?:[.:](\d{2}))?\b',re.I)

def clean(s):
    return ' '.join(unescape(re.sub(r'<[^>]+>', ' ', s)).split())

def fold(s):
    return ' '.join(''.join(c for c in unicodedata.normalize('NFKD',s.casefold()) if not unicodedata.combining(c)).replace('’',"'").split())

def eligible(url):
    p=urlsplit(url)
    return (p.scheme=='https' and p.netloc=='www.comune.rimini.it' and p.username is None and not p.query and not p.fragment
            and bool(re.fullmatch(r'/novita/notizie/[a-z0-9-]+',p.path)))

def ordinary_opera(body):
    return (not re.search(EXCLUDED,body,re.I) and
            (re.search(GENRE,body,re.I) or
             (re.search(r"\bopera\b",body,re.I) and re.search(r"\b(?:libretto|musica di)\b",body,re.I)) or
             re.search(r"\b[Oo]pera di [A-ZÀ-ÖØ-Þ][\wÀ-ÿ.’\'-]+ [A-ZÀ-ÖØ-Þ][\wÀ-ÿ.’\'-]+\b",body)))

def regional_cards(html):
    if 'id="collapseEventi"' not in html or 'TEATRO AMINTORE GALLI' not in html.upper():
        raise ValueError('unrecognized regional Rimini venue calendar')
    cards=[]
    for block in re.split(r'<div class="media indice-item elemento-indice-events[^>]*>',html)[1:]:
        title=re.search(r'<h3 class="indice-item-titolo"[^>]*>(.*?)</h3>',block,re.S)
        descr=re.search(r'<div class="indice-item-descrizione"[^>]*>(.*?)</div>',block,re.S)
        if not title or not descr: continue
        title,body=clean(title[1]),clean(descr[1])
        if not ordinary_opera(body): continue
        author=re.search(r'\b(?:musica|musiche|composizione|opera)\s+(?:di\s+)?([^|–—]+?)(?=\s+[-–—]\s+|\s*\||$)',body,re.I)
        if not author: continue
        venue=re.search(r'/it/luogo/teatro-amintore-galli/[^>]*>\s*TEATRO AMINTORE GALLI',block,re.I)
        if not venue: continue
        span=re.search(r'<strong>\s*(\d{1,2}\s+\w+\s+20\d{2})(?:\s+-\s+(\d{1,2}\s+\w+\s+20\d{2}))?\s*</strong>',block,re.I)
        if not span: continue
        def day(value):
            d,m,y=value.lower().split();return date(int(y),MONTHS[m],int(d)).isoformat()
        cards.append((title,author[1].strip(),day(span[1]),day(span[2] or span[1])))
    return sorted(set(cards))

def city_search_url(title):
    return CITY+'novita/notizie?'+urlencode({'ftxt':title+' Teatro Galli'})

def city_links(html,title):
    rows=[]
    for m in re.finditer(r'<h3 class="card-title[^>]*>\s*<a[^>]*href="([^"]+)"[^>]*>(.*?)</a>',html,re.S):
        url=urljoin(CITY,unescape(m[1]));heading=fold(clean(m[2]))
        if eligible(url) and fold(title) in heading and url not in rows:rows.append(url)
    return rows

def parse_detail(html,url):
    if not eligible(url):raise ValueError('unapproved Rimini press release')
    article=re.search(r'field--name-field-descrizione-completa[^>]*>.*?<article[^>]*>(.*?)</article>',html,re.S)
    if not article:raise ValueError('no official Rimini press article')
    # Select a self-contained performance statement, not an article's lead
    # paragraph blindly. Some releases put an introductory paragraph before
    # the exact public recital, followed by school outings or talks.
    statements=[]
    for paragraph in re.findall(r'<p[^>]*>(.*?)</p>',article[1],re.S):
        content=clean(paragraph)
        if not (re.search(r'\bTeatro (?:Amintore )?Galli\b',content,re.I)
                and ordinary_opera(content) and DATE_CLOCK.search(content)
                and not re.search(r'\b(?:guida all.ascolto|matinée|riservat[oa] alle scuole)\b',content,re.I)):
            continue
        credits=[]
        for strong in re.findall(r'<strong[^>]*>(.*?)</strong>',paragraph,re.S):
            token=clean(strong)
            m=re.fullmatch(r"(.{2,100}?)\s+di\s+([A-ZÀ-ÖØ-Þ][\wÀ-ÿ.’'-]+(?:\s+[A-ZÀ-ÖØ-Þ][\wÀ-ÿ.’'-]+){1,5})",token)
            if m and not re.search(r'\b(?:teatro|comune|libretto|compagnia|orchestra|coro)\b',m[1],re.I):
                credits.append((m[1].strip('“”"'),m[2]))
        # Comune also uses separate bold title and composer linked by an
        # explicit operatic genre phrase, e.g. "opera comica di".
        for pair in re.finditer(r'<strong[^>]*>([^<]+)</strong>(?:</(?:em|i)>)?\s*,?\s*(?:brillante\s+)?(?:opera(?:\s+\w+){0,3}|dramma\s+\w+|melodramma)\s+di\s*<strong[^>]*>(.*?)</strong>',paragraph,re.S|re.I):
            title,author=map(clean,pair.groups())
            if re.fullmatch(r"[A-ZÀ-ÖØ-Þ][\wÀ-ÿ.’'-]+(?:\s+[A-ZÀ-ÖØ-Þ][\wÀ-ÿ.’'-]+){1,5}",author):
                credits.append((title,author))
        if len(set(credits))==1:statements.append((content,credits[0]))
    if len(statements)!=1:
        raise ValueError('not a unique confirmed ordinary opera statement at Rimini Galli')
    content,credit=statements[0]
    credits=[credit]
    if len(set(credits))!=1:raise ValueError('ambiguous official Rimini work credit')
    title,composer=credits[0]
    years=set(re.findall(r'\b20\d{2}\b',content))
    if len(years)!=1:raise ValueError('exact year missing or ambiguous')
    year=int(next(iter(years)))
    shows=[]
    for m in DATE_CLOCK.finditer(content):
        day,month,y,h,minute=m.groups()
        minute=minute or "00"
        if y and int(y)!=year:raise ValueError('conflicting performance years')
        if not (0<=int(h)<=23 and 0<=int(minute)<=59):raise ValueError('invalid official clock')
        shows.append((date(year,MONTHS[month.lower()],int(day)).isoformat(),f'{int(h):02d}:{minute}'))
    if not shows:raise ValueError('no exact official recital clocks')
    return title,composer,VENUE,sorted(set(shows))

def scan_calendar(html,fetch_city):
    cards=regional_cards(html); verified=[]; pending=[]
    for title,composer,first,last in cards:
        matched=False
        try:
            index=fetch_city(city_search_url(title))
            for url in city_links(index,title)[:4]:
                try:
                    t,c,v,dates=parse_detail(fetch_city(url),url)
                except ValueError:continue
                if fold(t)==fold(title) and fold(c)==fold(composer) and dates[0][0]==first and dates[-1][0]==last:
                    verified.append(url);matched=True;break
        except (ValueError,RuntimeError):
            pass
        if not matched:pending.append({'title':title,'composer':composer,'first_date':first,'last_date':last})
    return sorted(set(verified)),{'pagination_complete':not pending,'regional_operas':len(cards),
        'unresolved_regional_operas':pending,**({'diagnostic':'exact_recital_dates_unverified'} if pending else {}),
        **({'programme_state':'awaiting_official_programme'} if not cards else {})}
