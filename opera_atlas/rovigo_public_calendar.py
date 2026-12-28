"""Public MyPortal lyric calendar of the Comune di Rovigo.

Read the same visible content service used by the municipal website. It is
independent of the booklet's format, attachment IDs and repertoire. Human
source URLs remain the canonical evidence references.
"""
from __future__ import annotations

import json
import re
from datetime import date
from html.parser import HTMLParser
from urllib.parse import urlencode, urlsplit

ORIGIN = 'https://www.comune.rovigo.it'
API = ORIGIN + '/myportal/C_H620/api/content'
BASE = '/teatrosociale/dettaglio-teatro/'
KEYS = {'rovigo-sociale-opera-2026-27', 'rovigo-sociale-season-2027-28'}
SEASON = re.compile(BASE + r'teatrosociale-info/stagione-slider-(20\d{2})-(20\d{2})')
EVENT = re.compile(BASE + r'eventi/([a-z0-9][a-z0-9-]{0,150})')
PARENT = re.compile(r'/Eventi/TeatroSociale/(20\d{2})-(20\d{2})/Lirica')
PAGE_SIZE = 100
NONOPERA = re.compile(r'(?i)\b(?:presentazion[ei]|a tu per tu|concerto|concertistica|recital|operetta|musical|balletto|riduzione|adattamento|gala|versione ridotta)\b')
SCHOOL = re.compile(r'(?i)\b(?:teatro\s*ragazzi|scuol\w*|scolastic\w*|anteprima\s+giovan\w*|famigli\w*)\b')
CANCEL = re.compile(r'(?i)\b(?:annullat\w*|rinviat\w*|cancellat\w*)\b')
WEEKDAYS = ['lunedì','martedì','mercoledì','giovedì','venerdì','sabato','domenica']
DATE = re.compile(r'(?i)^(?:(lunedì|martedì|mercoledì|giovedì|venerdì|sabato|domenica)\s+)?(\d{1,2})\s*\.\s*(\d{1,2})\s*\.\s*(\d{4}|\d{2})\s+ore\s+(\d{1,2})[.:](\d{2})(?:\s+(.*))?$')
CREDIT = re.compile(r'(?i)^music[ah]e?\s*(?:e\s+libretto\s*)?di\s+(.+)$')


def _url(url):
    p = urlsplit(url)
    if (p.scheme != 'https' or p.hostname != 'www.comune.rovigo.it' or p.port is not None
            or p.username or p.password or p.query or p.fragment):
        return None
    return p.path


def season_year(url):
    match = SEASON.fullmatch(_url(url) or '')
    if not match or int(match[2]) != int(match[1]) + 1:
        return None
    return int(match[1])


def event_slug(url):
    match = EVENT.fullmatch(_url(url) or '')
    return match[1] if match else None


def transport_url(url):
    """Only exact public theatre routes map to the public content service."""
    year = season_year(url)
    if year is not None:
        return API + '?' + urlencode({'type':'CONTENT_BASE','pageIndex':1,
            'onlyNotHidden':'true','parent':f'/Eventi/TeatroSociale/{year}-{year+1}/Lirica',
            'pageSize':PAGE_SIZE})
    slug = event_slug(url)
    return API + '/slug/' + slug if slug else None


class TextLines(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.hidden = 0
    def handle_starttag(self, tag, attrs):
        if tag in ('script','style'): self.hidden += 1
        if tag in ('br','p','div','li','h1','h2','h3','h4'): self.parts.append('\n')
    def handle_endtag(self, tag):
        if tag in ('script','style'): self.hidden = max(0,self.hidden-1)
        if tag in ('p','div','li','h1','h2','h3','h4'): self.parts.append('\n')
    def handle_data(self, text):
        if not self.hidden: self.parts.append(text)


def lines(html):
    p = TextLines(); p.feed(html)
    return [s for row in ''.join(p.parts).splitlines() if (s := ' '.join(row.split()))]


def _document(raw):
    try: doc = json.loads(raw)
    except (ValueError,TypeError) as exc: raise ValueError('Rovigo public calendar invalid JSON') from exc
    if not isinstance(doc,dict) or doc.get('status') != 'ok':
        raise ValueError('Rovigo public calendar unverified response')
    return doc


def _entity(entity, *, year=None, slug=None):
    if not isinstance(entity,dict) or not isinstance(entity.get('attributes'),dict):
        raise ValueError('Rovigo invalid event metadata')
    a = entity['attributes']; p = PARENT.fullmatch(entity.get('parent') or '')
    name = entity.get('slug')
    if (not p or int(p[2]) != int(p[1])+1 or (year is not None and int(p[1])!=year)
            or not isinstance(name,str) or not event_slug(ORIGIN+BASE+'eventi/'+name)
            or (slug is not None and name != slug)
            or entity.get('type') != 'CONTENT_BASE' or a.get('sys_ipa') != 'C_H620'
            or a.get('sys_slug') != name or a.get('sys_canonical_url') != '/eventi/'+name
            or a.get('sys_hidden') in (True,'true')
            or not isinstance(a.get('sys_title'),str) or not isinstance(a.get('sys_description'),str)):
        raise ValueError('Rovigo event outside official lyric season')
    return int(p[1]), name, ' '.join(a['sys_title'].split()), lines(a['sys_description'])


def index_links(raw, url, min_links=1):
    year = season_year(url)
    if year is None: raise ValueError('Rovigo invalid season URL')
    page = _document(raw).get('page')
    if (not isinstance(page,dict) or page.get('index') != 1 or not isinstance(page.get('entities'),list)
            or type(page.get('entitiesCount')) is not int or page['entitiesCount'] != len(page['entities'])
            or len(page['entities']) > PAGE_SIZE):
        raise ValueError('Rovigo public calendar incomplete')
    found = []
    names = set()
    for entity in page['entities']:
        _, slug, title, body = _entity(entity, year=year)
        if slug in names: raise ValueError('Rovigo duplicate event in index')
        names.add(slug)
        # Only explicit ancillary genre/title is excluded. Unknown repertoire
        # or incomplete cards remain candidates rather than disappearing.
        heading = ' '.join(body[:12])
        if NONOPERA.search(title) or re.search(r'(?i)\boperetta\b',heading): continue
        found.append(ORIGIN+BASE+'eventi/'+slug)
    if len(found)<min_links: raise ValueError('Rovigo public lyric programme not yet verified')
    return sorted(found)


def parse_event(raw, url, registry, *, source_key=None):
    slug = event_slug(url)
    if not slug: raise ValueError('Rovigo invalid event URL')
    year, _, title, body = _entity(_document(raw).get('entity'),slug=slug)
    if (source_key == "rovigo-sociale-opera-2026-27" and year != 2026 or
            source_key == "rovigo-sociale-season-2027-28" and year < 2027):
        raise ValueError("Rovigo event outside source edition")
    if NONOPERA.search(title): raise ValueError('Rovigo non-opera event')
    # The source puts ticket times before the work heading. Never use
    # dates in cast, historical notes or the description as showtimes.
    source_parts = re.split(r'\s+(?:[-–—/]|\+)\s+',title)
    start = next((i for i,line in enumerate(body) if line.casefold()==source_parts[0].casefold()),None)
    if start is None or start>20: raise ValueError('Rovigo event heading missing')
    header = body[:start]; details = body[start:]
    if CANCEL.search(' '.join(body[:start+10])) or NONOPERA.search(' '.join(details[:5])):
        raise ValueError('Rovigo cancelled or non-opera event')
    venue = 'Ridotto del Teatro Sociale' if any(s.casefold()=='ridotto del teatro sociale' for s in header) else 'Teatro Sociale'
    recite = []
    for line in header:
        if line.casefold() in ('ridotto del teatro sociale','teatro sociale','teatro sociale di rovigo'): continue
        m = DATE.fullmatch(line)
        if not m: raise ValueError('Rovigo unrecognised showtime or venue')
        weekday, day, month, y, hour, minute, qualifier = m.groups()
        y = int(y); y += 2000 if y<100 else 0
        stamp = date(y,int(month),int(day))
        if y not in (year,year+1) or (weekday and WEEKDAYS[stamp.weekday()]!=weekday.casefold()) or int(hour)>23 or int(minute)>59:
            raise ValueError('Rovigo showtime outside verified season')
        if SCHOOL.search(qualifier or ''): continue
        if qualifier and not re.fullmatch(r'(?i)turno\s+[A-Z]',qualifier):
            raise ValueError('Rovigo unverified audience qualifier')
        recite.append((stamp.isoformat(),f'{int(hour):02d}:{minute}'))
    if not recite or len(recite)!=len(set(recite)): raise ValueError('Rovigo no unique public showtimes')
    # Explicit composer credits and uppercase work headings distinguish
    # independent components in a single ticketed bill, not cast names.
    from opera_atlas.work_identity import resolve_work
    components=[]
    last_heading=source_parts[0]
    for pos,line in enumerate(details):
        if pos and line.casefold() in {part.casefold() for part in source_parts}:
            last_heading=line
        credit = CREDIT.fullmatch(line)
        if not credit and pos+1<len(details) and re.fullmatch(r'(?i)music[ah]e?\s+e\s+libretto',line):
            credit=CREDIT.fullmatch(line+' '+details[pos+1])
        if credit:
            # Exact documented spelling variants on the municipal site;
            # never infer a composer merely from a title.
            composer=credit[1]
            if composer.casefold()=='tommaso albinoni': composer='Tomaso Albinoni'
            work_title=last_heading
            # Preserve established displayed title identities for the previously
            # reviewed one-ticket programme; not a repertoire allowlist.
            work_title={('the telephone','gian carlo menotti'):'The Telephone',
                        ('trouble in tahiti','leonard bernstein'):'Trouble in Tahiti'}.get(
                            (work_title.casefold(),composer.casefold()),work_title)
            if work_title.casefold()=='cenerentola' and composer.casefold()=='gioachino rossini': work_title='La Cenerentola'
            work=resolve_work(registry,work_title,composer)
            identity=(work['title'],work['composer']) if work else (work_title,composer)
            if identity not in components: components.append(identity)
        # Later editorial text may contain credits unrelated to this event.
        if re.match(r'(?i)^(?:maestro concertatore|regia[, ]|orchestra |la scelta |la vicenda)',line): break
    if not components or len(components)!=len(source_parts) or len(components)>5: raise ValueError('Rovigo missing or ambiguous work credit')
    if components[0][0].casefold() not in (source_parts[0].casefold(),('la '+source_parts[0]).casefold()):
        # The canonical title may have a reviewed translation; require that
        # the source heading and first explicit credit resolve to it.
        first=resolve_work(registry,source_parts[0],components[0][1])
        if first is None or first['title']!=components[0][0]: raise ValueError('Rovigo work heading disagrees with credit')
    return components,venue,sorted(recite)
