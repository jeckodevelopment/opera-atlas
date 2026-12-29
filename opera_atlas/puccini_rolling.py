"""Dynamic production cards and details in the festival's current HTML layout."""
from datetime import datetime
import re
from urllib.parse import urljoin, urlsplit

from opera_atlas.credited_work import identity, name_after
from opera_atlas.national_detail_parser import clean

HOST="www.puccinifestival.it"
BASE=r"/en/(\d{2,3})(?:st|nd|rd|th)-puccini-festival-(20\d{2})/"
DETAIL=re.compile(BASE+r"[a-z0-9]+(?:-[a-z0-9]+)*/")
INDEX=re.compile(BASE)
VENUE="Gran Teatro Giacomo Puccini"
COMPOSITE=re.compile(r"(?i)\b(?:double bill|triple bill|triptych|trittico|"
                     r"(?:two|three|four) one-act operas|programma composito)\b")
CANCELLED=re.compile(r"(?i)\b(?:cancelled|canceled|postponed|annullat[oaie]|rinviat[oaie])\b")


def _match(url, pattern):
    parsed=urlsplit(url)
    m=pattern.fullmatch(parsed.path)
    if (parsed.scheme!="https" or parsed.netloc!=HOST or parsed.query or parsed.fragment
            or not m or not 2027<=int(m[2])<=2099 or int(m[1])!=int(m[2])-1954):
        raise ValueError("unapproved festival season or production URL")
    return m


def eligible_detail(url):
    try:
        _match(url,DETAIL)
        return True
    except ValueError:
        return False


def discover_details(html,*,url):
    season=_match(url,INDEX)
    year=int(season[2])
    if not re.search(rf"(?i)\b{year} Programme\b",clean(html)):
        return []
    # The official listing contains article.fp-p-opera cards. Concerts use
    # a different card class; don't derive a work from any arbitrary URL.
    cards=re.findall(r'<article\b[^>]*class=["\'][^"\']*\bfp-p-opera\b[^"\']*["\'][^>]*>(.*?)</article>',html,re.I|re.S)
    found=set()
    for card in cards:
        heading=re.search(r'<h3\b[^>]*class=["\'][^"\']*\bfp-p-opera-title\b[^"\']*["\'][^>]*>(.*?)</h3>',card,re.I|re.S)
        link=re.search(r'\bhref=["\']([^"\']+)["\']',heading[1]) if heading else None
        if not link:
            raise ValueError("festival opera card lacks its production link")
        target=urljoin(url,link[1])
        if not eligible_detail(target) or not urlsplit(target).path.startswith(urlsplit(url).path):
            raise ValueError("festival opera card points outside the checked season")
        found.add(target)
    return sorted(found)


def _paragraph(html, css):
    values=re.findall(rf'<p\b[^>]*class=["\'][^"\']*\b{css}\b[^"\']*["\'][^>]*>(.*?)</p>',html,re.I|re.S)
    if len(values)!=1:
        raise ValueError("festival production credit or venue missing/ambiguous")
    return clean(values[0])


def parse_detail(html,*,url):
    m=_match(url,DETAIL)
    year=int(m[2])
    # The page's hero contains its own H1, source composer and lead.
    # The site template also has a generic SEO H1; never use that heading.
    hit=re.search(r'<p\b[^>]*class=["\'][^"\']*\bfp-o-composer\b',html,re.I)
    if not hit:
        raise ValueError("official composer credit missing")
    heads=list(re.finditer(r'<h1\b[^>]*>(.*?)</h1>',html[:hit.start()],re.I|re.S))
    if not heads or hit.start()-heads[-1].end()>500:
        raise ValueError("official production heading missing")
    title=clean(heads[-1][1])
    credit=_paragraph(html,"fp-o-composer")
    composer=name_after(credit,0)
    if composer!=credit.rstrip("."):
        raise ValueError("ambiguous festival composer credit")
    lead=_paragraph(html,"fp-o-lead")
    if COMPOSITE.search(title+" "+lead) or CANCELLED.search(title+" "+lead):
        raise ValueError("composite or cancelled festival programme requires review")
    if not re.search(r"(?i)\b(?:Gran Teatro all[’']aperto Giacomo Puccini|Giacomo Puccini Open-Air Theatre)\b",lead):
        raise ValueError("festival official physical venue missing")
    breadcrumb=_paragraph(html,"fp-o-breadcrumb")
    if not re.search(rf"(?i)\b{m[1]}(?:st|nd|rd|th) Puccini Festival {year}\b",breadcrumb):
        raise ValueError("festival detail edition not confirmed")
    title,composer=identity(title,composer,None)
    section=re.search(r'<div\b[^>]*class=["\'][^"\']*\bfp-o-recite-strip\b[^"\']*["\'][^>]*>(.*?)<div\b[^>]*class=["\'][^"\']*\bfp-o-cast-panel\b',html,re.I|re.S)
    if not section or CANCELLED.search(clean(section[1])):
        raise ValueError("bounded festival recital cards missing or cancelled")
    cards=re.split(r'<div\b[^>]*class=["\'][^"\']*\bfp-o-recita-card\b[^"\']*["\'][^>]*>',section[1],flags=re.I)
    rows=[]
    for card in cards[1:]:
        times=re.findall(r'<time\b[^>]*datetime=["\']([^"\']+)["\'][^>]*>(.*?)</time>',card,re.I|re.S)
        if len(times)!=1 or not re.search(r"(?i)Book tickets",clean(card)):
            raise ValueError("incomplete individually booked festival recital")
        raw, visible=times[0]
        dt=datetime.strptime(raw,"%Y-%m-%dT%H:%M")
        expected=f"{dt.day} {dt.strftime('%B')} {dt.year}"
        clock=_paragraph(card,"fp-o-recita-meta")
        human=re.fullmatch(r"(?i)(\d{1,2})[.:](\d{2})\s*(am|pm)",clock)
        if (dt.year!=year or clean(visible).casefold()!=expected.casefold()
                or not human or not 1<=int(human[1])<=12
                or int(human[2])!=dt.minute
                or int(human[1])%12+(12 if human[3].lower()=="pm" else 0)!=dt.hour):
            raise ValueError("festival visible date/time conflicts with recital timestamp")
        rows.append((dt.date().isoformat(),dt.strftime("%H:%M")))
    if not rows or len(rows)!=len(set(rows)) or len(rows)>24:
        raise ValueError("festival recital list empty or ambiguous")
    return [(title,composer,VENUE,day,clock) for day,clock in sorted(rows)]
