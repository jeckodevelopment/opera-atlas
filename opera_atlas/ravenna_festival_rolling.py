"""First-party Ravenna Festival calendar and exact local opera slots.

Select the newest edition linked by the festival itself (rather than the
unfiltered archive, which currently defaults to 2022). Only physical Teatro
Alighieri cards enter the detail pass; an event must credit a complete opera.
"""
from datetime import date
import re
from urllib.parse import urljoin,urlsplit
from opera_atlas.national_detail_parser import clean, MONTHS
KEY="ravenna-festival-rolling-opera"
INDEX="https://www.ravennafestival.org/"
VENUE="Teatro Dante Alighieri"
MONTHS_EN={m.lower():i for i,m in enumerate(("January","February","March","April","May","June","July","August","September","October","November","December"),1)}
MONTH_MAP={**MONTHS,**MONTHS_EN}
class NotOpera(ValueError):pass

def eligible(url):
    p=urlsplit(url)
    return p.scheme=="https" and p.netloc=="www.ravennafestival.org" and not p.query and not p.fragment and bool(re.fullmatch(r"/events/[a-z0-9-]+/",p.path))

def edition_url(html):
    years=[]
    for href in re.findall(r'href=["\']([^"\']+)["\']',html):
        p=urlsplit(urljoin(INDEX,href))
        if p.netloc=="www.ravennafestival.org" and p.path=="/events/" and re.fullmatch(r"qy=20\d\d",p.query):
            years.append(int(p.query[3:]))
    if not years:raise ValueError("festival official edition navigation missing")
    return INDEX+f"events/?qy={max(years)}",max(years)

def extract_index(html,year):
    if not re.search(r'(?is)<h1[^>]*>\s*Il Programma\s+'+str(year)+r'\s*</h1>',html):
        raise ValueError("festival edition programme not recognized")
    links=set()
    cards=re.findall(r'(?is)<figure>(.*?)</figure>',html)
    if not cards:
        raise ValueError("festival edition cards not recognized")
    for card in cards:
        if not re.search(r'(?is)fa-map-marker[^>]*></i>\s*Teatro Alighieri\s*</div>',card):continue
        link=re.search(r'<a class="on_title_hover" href="([^"]+)"',card)
        if link and eligible(link[1]):links.add(link[1])
    return sorted(links)

def scan_calendar(home,fetch):
    target,year=edition_url(home)
    return extract_index(fetch(target),year),dict(observed_season_year=year,official_programme_url=target)

def parse_detail(html,url):
    if not eligible(url):raise ValueError("unapproved festival event")
    heading=re.search(r'(?is)<h1[^>]*class="[^"]*inline-block[^"]*"[^>]*>(.*?)</h1>',html)
    if not heading:raise ValueError("festival event title not recognized")
    title=clean(heading[1])
    meta=re.search(r'(?is)<ul class="post-meta">(.*?)</ul>',html[heading.end():])
    if not meta:raise ValueError("festival event dates missing")
    header=clean(html[heading.end():heading.end()+meta.end()])
    if not re.search(r'(?i)\bTeatro Alighieri\b',header) or not re.search(r'(?i)\bRavenna\b',clean(meta[1])):
        raise NotOpera("different physical venue")
    # Credits are intentionally limited to the section preceding the descriptive
    # essay, which can discuss unrelated operas in the same festival.
    content=html[heading.end()+meta.end():]
    body=re.search(r'(?is)<div class="post-content">(.*?)(?:<hr\s*/?>|<h[34]\b)',content)
    if not body:raise ValueError("festival production credits not bounded")
    credits=clean(body[1])
    if re.search(r'(?i)\b(?:evento annullato|spettacolo annullato|recita annullata|riduzione|scuole)\b',credits):
        raise NotOpera("cancelled or excluded production")
    if not (re.search(r'(?i)\b(?:opera|dramma(?:\s+\w+){0,3}\s+per musica|melodramma|singspiel)\b',credits) and re.search(r'(?i)\blibretto\b',credits)):
        raise NotOpera("no verified complete opera credit")
    composer=re.search(r'(?is)\bmusica\s+di\s*<strong[^>]*>(.*?)</strong>',body[1])
    if not composer:raise ValueError("festival composer attribution missing")
    name=clean(composer[1])
    if not re.fullmatch(r"[A-Za-zÀ-ÿ.'’\-]+(?:\s+[A-Za-zÀ-ÿ.'’\-]+){1,5}",name):raise ValueError("ambiguous composer credit")
    # Single date or explicitly enumerated dates. A range is not a list.
    slots=re.search(r'(?i)\b(\d{1,2}(?:\s*,\s*\d{1,2})*)\s+('+"|".join(MONTH_MAP)+r')\s+(20\d{2})\s*\|\s*ore\s+(\d{1,2})(?:[:.]([0-5]\d))?\b',clean(meta[1]))
    if not slots:raise ValueError("exact festival dates and clock not verified")
    days,month,year,hour,minute=slots.groups()
    if int(hour)>23:raise ValueError("invalid clock")
    if re.search(r'\d\s*[-–]\s*\d',clean(meta[1])):raise ValueError("date range is not individual recital evidence")
    dates=[(date(int(year),MONTH_MAP[month.lower()],int(day.strip())).isoformat(),f"{int(hour):02}:{minute or '00'}") for day in days.split(",")]
    return title,name,VENUE,sorted(set(dates))
