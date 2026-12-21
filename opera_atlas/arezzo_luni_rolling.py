"""Official venue calendars for Petrarca and Luni.

The calendar contains prose, ballet and other events. Only explicit music
credits and opera classification on the individual page establish an opera.
"""
from datetime import datetime
from html import unescape
from html.parser import HTMLParser
import json
import re
from urllib.parse import urljoin, urlsplit
from zoneinfo import ZoneInfo
from opera_atlas.credited_work import identity

SOURCES = {
    "arezzo-petrarca-rolling-opera": (
        "https://www.fondazioneguidodarezzo.com/luogo/teatro-petrarca/",
        "Teatro Petrarca", "Arezzo"),
    "luni-anfiteatro-rolling-opera": (
        "https://www.comune.luni.sp.it/it-it/vivere-il-comune/eventi",
        "Anfiteatro Romano di Luni", "Luni"),
}

class StructuredEvents(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.active=False
        self.parts=[]
        self.documents=[]
        self.links=set()
    def handle_starttag(self, tag, attrs):
        a=dict(attrs)
        if tag=="script" and a.get("type","").lower()=="application/ld+json":
            self.active=True
            self.parts=[]
        if tag=="a" and a.get("href"):
            self.links.add(a["href"])
    def handle_data(self, data):
        if self.active:self.parts.append(data)
    def handle_endtag(self, tag):
        if tag=="script" and self.active:
            self.active=False
            try:self.documents.append(json.loads("".join(self.parts)))
            except (ValueError,TypeError):pass

def events(doc):
    if isinstance(doc,list):
        for item in doc:yield from events(item)
    elif isinstance(doc,dict):
        types=doc.get("@type",[])
        if isinstance(types,str):types=[types]
        if "Event" in types or "MusicEvent" in types:yield doc
        if "@graph" in doc:yield from events(doc["@graph"])

def eligible_detail(key,url):
    if key not in SOURCES:return False
    p=urlsplit(url)
    host=urlsplit(SOURCES[key][0]).hostname
    if (p.scheme!="https" or p.hostname!=host or p.username or p.password
        or p.port is not None or p.query or p.fragment):return False
    if key.startswith("arezzo-"):
        return bool(re.fullmatch(r"/evento/[a-z0-9-]+/(?:20\d\d-\d\d-\d\d/)?",p.path))
    return bool(re.fullmatch(r"/it-it/vivere-il-comune/eventi/[a-z0-9-]+-\d+-1-[a-f0-9]{32}",p.path))

def extract_index(html, *, key, url, min_links=1):
    if key not in SOURCES or url!=SOURCES[key][0]:
        raise ValueError("unapproved venue calendar")
    p=StructuredEvents()
    p.feed(html)
    venue=SOURCES[key][1]
    result=set()
    observed=False
    for doc in p.documents:
        for event in events(doc):
            observed=True
            loc=event.get("location") or {}
            desc=unescape(unescape(str(event.get("description",""))))
            desc=re.sub(r"<[^>]*>"," ",desc)
            if key.startswith("luni-"):
                at_venue=bool(re.search(re.escape(venue),desc,re.I))
            else:
                at_venue=isinstance(loc,dict) and (loc.get("name") or "").casefold()==venue.casefold()
            # Mixed calendars are leads only. Require an explicit opera or
            # intermezzo classification before fetching a detail page.
            if not at_venue or not re.search(r"(?i)\b(?:opera(?: lirica)?|intermezzo buffo)\s+(?:di|del compositore)\s+",desc):
                continue
            target=event.get("url","")
            if eligible_detail(key,target):result.add(target)
    if not observed:
        # The municipal calendar can omit JSON-LD entirely when empty.
        # Require both its explicit public-events description and empty state.
        from html import unescape
        visible = " ".join(unescape(re.sub(r"<[^>]*>", " ", html)).split())
        if (key == "luni-anfiteatro-rolling-opera"
                and "Nessun evento in programma" in visible
                and "Eventi di interesse pubblico in programma nel comune" in visible
                and not any(eligible_detail(key, urljoin(url, link)) for link in p.links)):
            return []
        if (key == "luni-anfiteatro-rolling-opera"
                and any(isinstance(d, dict) and d.get("@graph") == [] for d in p.documents)
                and "Nessun evento in programma" in html
                and "Eventi Citt" in html):
            return []
        raise ValueError("venue calendar structure missing")
    return sorted(result)

def parse_detail(html, *, key, url, registry=None):
    if not eligible_detail(key,url):raise ValueError("unapproved venue detail")
    p=StructuredEvents()
    p.feed(html)
    matches=[e for d in p.documents for e in events(d) if e.get("url")==url]
    if len(matches)!=1:raise ValueError("unique official event missing")
    e=matches[0]
    if "cancel" in str(e.get("eventStatus","")).lower():
        raise ValueError("cancelled event")
    title=unescape(str(e.get("name",""))).strip()
    desc=unescape(unescape(str(e.get("description",""))))
    desc=re.sub(r"<[^>]*>"," ",desc)
    desc=" ".join(desc.split())
    venue=SOURCES[key][1]
    loc=e.get("location") or {}
    if isinstance(loc,dict) and loc.get("name"):
        if loc["name"].casefold()!=venue.casefold():raise ValueError("wrong venue")
    elif not re.search(re.escape(venue),desc,re.I):
        raise ValueError("venue not established")
    # Require explicit work classification and a composer credit in the
    # same sentence. A prose use of 'opera' alone is insufficient.
    patterns=[
        r"(?i:\bopera(?: lirica)? (?:di|del compositore)) ([A-ZÀ-Ý][a-zà-ÿ]+(?: [A-ZÀ-Ý][a-zà-ÿ]+){1,2})",
        r"(?i:\bintermezzo buffo del compositore) ([A-ZÀ-Ý][a-zà-ÿ]+(?: [A-ZÀ-Ý][a-zà-ÿ]+){1,2})",
    ]
    credits={m.group(1) for pattern in patterns for m in re.finditer(pattern,desc)}
    if len(credits)!=1:raise ValueError("explicit opera composer missing or ambiguous")
    if re.search(r"(?i)\b(?:annullat[oa]|rinviat[oa]|riduzione|scuole)\b",desc):
        raise ValueError("cancelled, reduced or restricted event")
    composer=credits.pop()
    title,composer=identity(title,composer,registry)
    stamp=str(e.get("startDate",""))
    if key.startswith("luni-"):
        # The municipal schema uses midnight even when the real time is in
        # the announcement. Require a single explicit clock in its text.
        clocks=re.findall(r"\b(?:alle ore|ore)\s+([01]?\d|2[0-3]):([0-5]\d)\b",desc,re.I)
        if len(set(clocks))!=1:raise ValueError("municipal showtime missing")
        day=stamp[:10]
        datetime.fromisoformat(day)
        clock="%02d:%s"%(int(clocks[0][0]),clocks[0][1])
    else:
        dt=datetime.fromisoformat(stamp)
        if dt.tzinfo is None:raise ValueError("showtime timezone missing")
        dt=dt.astimezone(ZoneInfo("Europe/Rome"))
        day,clock=dt.date().isoformat(),dt.strftime("%H:%M")
    return title,composer,venue,day,clock
