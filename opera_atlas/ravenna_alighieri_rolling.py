"""First-party Ravenna opera source, independent of performing orchestra.
Visible ticket dates are local time; calendar form's hidden UTC fields are not.
"""
from datetime import date
import calendar
import re
from urllib.parse import urlsplit,urljoin
from opera_atlas.national_detail_parser import clean, MONTHS

KEY='ravenna-alighieri-rolling-opera'
INDEX='https://www.teatroalighieri.org/genres/opera/'
VENUE='Teatro Dante Alighieri'
CITY='Ravenna'
MONTH_MAP={**MONTHS,**{name.lower():i for i,name in enumerate(calendar.month_name) if name}}
NONOPERA=re.compile(r'(?i)\b(?:prima dell[’\']opera|dietro le quinte|opera domani|opera kids|'
                    r'melo.logic|visita guidata|opera.pop|riduzion[ei]|balletto|musical|'
                    r'laboratorio|incontro|prova generale)\b')
CREDIT=re.compile(r'(?is)\bmusica\s*(?:di\s*)?<(?:strong|b)\b[^>]*>(.*?)</(?:strong|b)>')
CLOCK=re.compile(r'(?i)\b(\d{1,2})\s+([a-zà-ÿ]+)\s+(20\d{2})\s+ore\s+([01]?\d|2[0-3]):([0-5]\d)\b')
class NotOpera(ValueError):
    pass

def eligible(url):
    p=urlsplit(url)
    return (p.scheme=='https' and p.netloc=='www.teatroalighieri.org' and not p.query and not p.fragment
            and bool(re.fullmatch(r'/events/[a-z0-9-]+/',p.path)))

def extract_index(html,url):
    if url!=INDEX or not re.search(r'<body\b[^>]*\bterm-opera\b',html,re.I):
        raise ValueError('Ravenna opera category not recognized')
    rows=re.split(r'<div\b[^>]*class="[^\"]*\bevent-row\b[^\"]*"[^>]*>',html,flags=re.I)[1:]
    result=set()
    for row in rows:
        h=re.search(r'<h2\b[^>]*>\s*<a\b[^>]*href="([^\"]+)"[^>]*>(.*?)</a>\s*</h2>',row,re.I|re.S)
        if not h:continue
        title=clean(h[2]);candidate=urljoin(url,h[1]);body=row[h.end():]
        if (eligible(candidate) and 'Teatro Alighieri' in clean(row[:h.start()]) and not NONOPERA.search(title)
                and not re.search(r'(?i)\bopera-domani\b',candidate)
                and not re.search(r'(?i)\bA scuola in teatro\b',clean(body.split('Leggi tutto',1)[0]))):
            result.add(candidate)
    return sorted(result)

def parse_detail(html,url):
    if not eligible(url):raise ValueError('unapproved Ravenna event URL')
    heading=re.search(r'<h1\b[^>]*class="entry-title"[^>]*>(.*?)</h1>',html,re.I|re.S)
    if not heading:raise ValueError('Ravenna title absent')
    title=clean(heading[1]);info=html[heading.end():].split('Google Calendar',1)[0]
    if (NONOPERA.search(title) or re.search(r'(?i)\b(?:opera\s+pop|per\s+famiglie)\b',title)
            or re.search(r'<div class="sep pb-3">\s*A scuola in teatro\s*</div>',info,re.I)
            or not re.search(r'<div class="sep py-3">\s*Opera\s*</div>',info,re.I)
            or not re.search(r'<div class="sep py-3">\s*Teatro Alighieri\s*</div>',info,re.I)):
        raise NotOpera('not an opera at Teatro Alighieri')
    if re.search(r'(?i)\b(?:annullat[oa]|cancellat[oa]|rinviat[oa])\b',clean(info)):
        raise NotOpera('event cancelled or postponed')
    credits=html.split('<div class="post-thumbnail">',1)[-1].split('<hr',1)[0]
    if re.search(r'(?i)\b(?:opera[- ]pop|riduzione|liberamente tratt[oa])\b',clean(credits)):
        raise NotOpera('adaptation or non-opera')
    match=CREDIT.search(credits)
    if not match:raise ValueError('Ravenna composer credit absent')
    composer=clean(match[1]);
    if not re.fullmatch(r"[A-Za-zÀ-ÿ.'’\-]+(?:\s+[A-Za-zÀ-ÿ.'’\-]+){1,4}",composer):raise ValueError('ambiguous Ravenna composer')
    ticket=re.search(r'<div class="[^\"]*evt-date-list[^\"]*">(.*?)</div>\s*</div>',info,re.I|re.S)
    if not ticket:raise ValueError('Ravenna public ticket list absent')
    slots=[]
    for day,month,year,h,m in CLOCK.findall(clean(ticket[1])):
        if month.lower() not in MONTH_MAP:raise ValueError('unknown month')
        slots.append((date(int(year),MONTH_MAP[month.lower()],int(day)).isoformat(),f'{int(h):02d}:{m}'))
    if not slots or len(slots)!=len(set(slots)):raise ValueError('missing or duplicate Ravenna ticket slots')
    return title,composer,VENUE,slots

def matches_published_slots(observation,manifest):
    """A theatre detail may match an existing staging from its orchestra.

    Compare identity, physical venue and every observed local date/clock;
    a missing or newly announced recital must stay eligible for promotion.
    """
    from datetime import datetime
    from zoneinfo import ZoneInfo
    from scripts.publish_catalog_v2 import normalized
    if (observation.get('source_key')!=KEY or observation.get('status')!='needs_editorial_review'
            or not eligible(observation.get('source_url',''))):return False
    rows=observation.get('event_facts') or []
    if not rows:return False
    try:
        identities={(normalized(row['event_title']),normalized(row['composer'])) for row in rows if row['venue']==VENUE}
        if len(identities)!=1 or any(row['venue']!=VENUE for row in rows):return False
        identity=next(iter(identities));slots=set()
        for row in rows:
            local=datetime.fromisoformat(row['starts_at'])
            if local.tzinfo is None:return False
            local=local.astimezone(ZoneInfo('Europe/Rome'))
            if local.date().isoformat()!=row['date']:return False
            slots.add((row['date'],local.strftime('%H:%M')))
        matching=[p for p in manifest['productions'] if p['municipality']==CITY and p['venue']==VENUE
                  and (normalized(p['title']),normalized(p['composer']))==identity
                  and slots.issubset({tuple(x) for x in p['dates']})]
        return len(matching)==1
    except (ValueError,TypeError,KeyError):return False
