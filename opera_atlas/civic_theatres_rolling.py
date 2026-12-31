"""First-party, venue-specific calendar adapters for Cesena, Massa and Carpi."""
from datetime import datetime, date
from html import unescape
import re
from urllib.parse import urljoin, urlsplit
from opera_atlas.controlled_fetch import AccessDenied, FetchUnavailable
from opera_atlas.aosta_splendor_rolling import MONTHS

CESENA="cesena-bonci-rolling-opera"
MASSA="massa-guglielmi-rolling-opera"
CARPI="carpi-comunale-rolling-opera"
SOURCES={
 CESENA:("https://cesena.emiliaromagnateatro.com/","Teatro Alessandro Bonci"),
 MASSA:("https://www.teatroguglielmi.it/spettacoli","Teatro Guglielmi"),
 CARPI:("https://teatrocarpi.it/shows-category/musica-classica/","Teatro Comunale"),
}
class NotOpera(ValueError): pass

def clean(html):return " ".join(unescape(re.sub(r"<[^>]+>"," ",html)).split())

def eligible(key,url):
    p=urlsplit(url)
    patterns={CESENA:r"/spettacolo/[a-z0-9-]+/",MASSA:r"/node/\d+",CARPI:r"/spettacoli/[a-z0-9-]+/"}
    return key in SOURCES and p.scheme=="https" and p.netloc==urlsplit(SOURCES[key][0]).netloc and not p.query and not p.fragment and bool(re.fullmatch(patterns[key],p.path))

def cesena_season_url(home):
    urls=set()
    for path in re.findall(r'href=["\']([^"\']+)["\']',home):
        p=urlsplit(urljoin(SOURCES[CESENA][0],unescape(path)))
        m=re.fullmatch(r"/la-stagione-(20\d{2})-(20\d{2})/",p.path)
        if p.netloc==urlsplit(SOURCES[CESENA][0]).netloc and m and int(m[2])==int(m[1])+1:
            urls.add((int(m[1]),p.scheme+"://"+p.netloc+p.path+"?time=all"))
    if not urls:raise ValueError("ERT season navigation absent")
    return max(urls)[1]

def cesena_links(html):
    if not re.search(r'id="season"\s+data-value="20\d{2}/20\d{2}"',html) or 'id="replaceWrapper"' not in html:
        raise ValueError("ERT full season not recognized")
    cards=re.split(r'<div class="showLoop"\b|<div class="showLoop"\s',html)[1:]
    if not cards:raise ValueError("ERT season cards not recognized")
    result=set()
    for card in cards:
        place=re.search(r'<div class="place">\s*([^<]+)</div>',card)
        if not place or clean(place[1]).casefold()!="teatro bonci":continue
        link=re.search(r'<a class="imageWrap" href="([^"]+)"',card)
        if link and eligible(CESENA,link[1]):result.add(link[1])
    return result

def massa_links(html):
    if 'class="view-content"' not in html or 'views-bootstrap-grid' not in html:raise ValueError("Massa calendar not recognized")
    urls={urljoin(SOURCES[MASSA][0],x) for x in re.findall(r'<div class="views-field views-field-title">\s*<h3[^>]*>\s*<a href="(/node/\d+)"',html) }
    pages={urljoin(SOURCES[MASSA][0],unescape(x)) for x in re.findall(r'href="(/spettacoli\?page=\d+)"',html)}
    return urls,pages

def carpi_card_context(html):
    cards=re.split(r'<div class="mkdf-show mkdf-item-space\b',html)[1:]
    if not cards:raise ValueError("Carpi music calendar not recognized")
    result={}
    for card in cards:
        title=re.search(r'<h3\b[^>]*class="mkdf-show-name[^"]*"[^>]*>\s*<a[^>]*href="([^"]+)"',card)
        season=re.search(r'<a\b[^>]*href="(https://teatrocarpi\.it/shows-category/stagione-(20\d{2})-(\d{2})(?:-\d+)?/)"[^>]*>\s*stagione\s+\2-\3\s*</a>',card,re.I)
        if title and season and eligible(CARPI,title[1]) and (int(season[2])+1)%100==int(season[3]):
            result.setdefault(title[1],set()).add((int(season[2]),season[1]))
    return {url:next(iter(years)) for url,years in result.items() if len(years)==1}

def carpi_seasons(html):
    return {url:context[0] for url,context in carpi_card_context(html).items()}

def full_genre(text):
    return bool(re.search(r"\b(?:opera\s+(?:lirica|comica|buffa|seria|in\s+\w+\s+att[oi])|dramma\s+giocos[oa]|melodramma|tragedia\s+lirica|azione\s+lirica|farsa\s+musicale)\b",text,re.I))
def excluded(text):
    return bool(re.search(r"\b(?:opera pocket|riduzione (?:dell.opera|scenica|per bambini|per le scuole)|versione ridotta|riservat[oa] alle scuole|matinée per le scuole|annullament[oa]|spettacolo annullato)\b",text,re.I))
def require_heading(m):
    if not m:raise ValueError("official event structure unrecognized")
    return clean(m[1])

def cesena_detail(html):
    title=require_heading(re.search(r'<h1 class="pageTitle showTitle">(.*?)</h1>',html,re.S))
    place=re.search(r'<div class="subTitle">\s*<p>(.*?)</p>',html,re.S)
    if not place or clean(place[1]).casefold()!="teatro bonci":raise NotOpera("different physical venue")
    desc=re.search(r'<div class="showDescription">\s*<div class="showContentItem showDescription">.*?<div class="content entryContent">(.*?)</div>',html,re.S)
    if not desc:raise ValueError("ERT description missing")
    text=clean(desc[1])
    labels={clean(a).casefold():clean(b) for a,b in re.findall(r'<span class="label">(.*?)</span>\s*<span class="value">(.*?)</span>',html,re.S)}
    author=labels.get("musica di") or labels.get("musica") or labels.get("di")
    libretto=any("libretto" in k for k in labels)
    # A generic CMS concert header is not a genre. The credited composition,
    # libretto and explicit operatic format are the authoritative evidence.
    if not (full_genre(text) or re.search(r"\bmessa in scena\b.*?\bopera\b",text[:500],re.I)) or not libretto or excluded(title+" "+text[:350]):raise NotOpera("not a fully credited public opera")
    if not author:raise ValueError("opera composer not credited")
    values=re.findall(r'<div class="replica[^"]*">\s*<div class="date">(\d\d/\d\d/20\d\d)</div>\s*<div class="hour">\s*h(\d{1,2}:\d{2})',html,re.S)
    if not values:raise ValueError("opera recital times absent")
    dates=sorted({(datetime.strptime(d,"%d/%m/%Y").date().isoformat(),datetime.strptime(h,"%H:%M").strftime("%H:%M")) for d,h in values})
    return title,author,SOURCES[CESENA][1],dates

def massa_detail(html):
    title=require_heading(re.search(r'<h1 class="page-title">(.*?)</h1>',html,re.S))
    body=re.search(r'<div class="field field-name-body\b.*?property="content:encoded">(.*?)</div></div></div><div class="field field-name-field-data',html,re.S)
    if not body:raise NotOpera("not a dated event")
    text=clean(body[1])
    if not full_genre(text) or excluded(title+" "+text[:350]):raise NotOpera("not a fully credited public opera")
    # Keep credit boundaries at HTML line/block breaks; never use incidental
    # references to other composers in the programme notes.
    credits=unescape(re.sub(r'<(?:br\b[^>]*|/p|/div)>','\n',body[1],flags=re.I))
    credits=re.sub(r"<[^>]+>","",credits)
    m=re.search(r"(?im)^\s*(?:musica\s+di|musica|opera lirica di|melodramma di)\s+([^\n,;]+)",credits)
    if not m:raise ValueError("opera composer unverified")
    author=clean(m[1])
    field=re.search(r'<div class="field field-name-field-data\b(.*?)(?:<div class="field field-name-|</article>)',html,re.S)
    values=re.findall(r'<span class="date-display-single"[^>]*content="([^"]+)"',field[1] if field else "")
    if not values:raise ValueError("opera exact dates absent")
    dates=sorted({(datetime.fromisoformat(v).date().isoformat(),datetime.fromisoformat(v).strftime("%H:%M")) for v in values})
    return title,author,SOURCES[MASSA][1],dates

def carpi_detail(html,season):
    title=require_heading(re.search(r'<meta property="og:title" content="([^"]+)"',html))
    desc=re.search(r'<div class="mkdf-single-show-description">(.*?)(?:<div class="mkdf-events-list"|<div class="mkdf-single-show-social-share"|</article>)',html,re.S)
    if not desc:raise ValueError("Carpi production description unrecognized")
    lead=clean(desc[1][:2500])
    if not full_genre(lead) or excluded(title+" "+lead):raise NotOpera("not a full public opera")
    author=re.search(r'<h6 class="mkdf-show-role-title">\s*Musica\s*</h6>\s*<ul>\s*<li>\s*<h5>\s*<a[^>]*>(.*?)</a>',html,re.S|re.I)
    if not author:raise ValueError("Carpi opera composer unverified")
    composer=clean(author[1])
    if not re.search(r"(?i)\bMusica\s+di\s+"+re.escape(composer)+r"\b",lead):raise ValueError("Carpi credits disagree")
    if not isinstance(season,int) or not 2020<=season<=2099:raise ValueError("Carpi explicit card season absent")
    values=re.findall(r'<div class="mkdf-event-date">\s*<h1>\s*(\d{1,2})\s*</h1>\s*<h6>\s*(\w+)\s*</h6>\s*<h6 class="mkdf-event-time">\s*(\d{1,2}:\d{2})\s*</h6>',html,re.S)
    if not values:raise ValueError("Carpi recital date/time absent")
    dates=set()
    for d,month,h in values:
        m=MONTHS.get(month.casefold())
        if not m:raise ValueError("unknown Italian month")
        y=season if m>=9 else season+1
        dates.add((date(y,m,int(d)).isoformat(),datetime.strptime(h,"%H:%M").strftime("%H:%M")))
    return title,composer,SOURCES[CARPI][1],sorted(dates)

def parse_detail(key,html,url,*,season=None):
    if not eligible(key,url):raise ValueError("unapproved civic theatre detail")
    return {CESENA:lambda:cesena_detail(html),MASSA:lambda:massa_detail(html),CARPI:lambda:carpi_detail(html,season)}[key]()
def scan_calendar(key,html,fetch):
    failures=0
    seasons={};observation_indexes={}
    if key==CESENA:
        index=cesena_season_url(html);urls=cesena_links(fetch(index));observation_indexes={url:index for url in urls}
    elif key==CARPI:
        context=carpi_card_context(html);seasons={url:value[0] for url,value in context.items()};urls=set(seasons)
        observation_indexes={url:value[1] for url,value in context.items()}
    else:
        urls,pending=massa_links(html);seen={SOURCES[MASSA][0]}
        while pending-seen and len(seen)<40:
            target=min(pending-seen);seen.add(target)
            try:
                new,more=massa_links(fetch(target))
                urls|=new;pending|=more
            except (AccessDenied,FetchUnavailable,ValueError):failures+=1
        if pending-seen:failures+=1
    verified=[]
    for url in sorted(urls):
        try:
            parse_detail(key,fetch(url),url,season=seasons.get(url))
            verified.append(url)
        except NotOpera:continue
        except (AccessDenied,FetchUnavailable,ValueError):failures+=1
    return verified,{"pagination_complete":not failures,"detail_pages_checked":len(urls),"observation_indexes":{u:observation_indexes[u] for u in verified if u in observation_indexes},
                     **({"diagnostic":"partial_calendar_or_detail"} if failures else {}),
                     **({"programme_state":"awaiting_official_programme"} if not verified and not failures else {})}
