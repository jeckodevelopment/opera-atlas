"""Fail-closed exact opera dates from the official Teatro Costanzi detail page."""
from __future__ import annotations
import re
from datetime import date
from urllib.parse import urlsplit
from html.parser import HTMLParser

from opera_atlas.national_detail_parser import clean
from scripts.publish_catalog_v2 import normalized

MONTHS={"gen":1,"feb":2,"mar":3,"apr":4,"mag":5,"giu":6,
        "lug":7,"ago":8,"set":9,"ott":10,"nov":11,"dic":12}
DAYS={"lunedì":0,"martedì":1,"mercoledì":2,"giovedì":3,
      "venerdì":4,"sabato":5,"domenica":6}
PERFORMANCE=re.compile(
    r"\b(lunedì|martedì|mercoledì|giovedì|venerdì|sabato|domenica)"
    r"\s+([0-3]?\d)\s+(Gen|Feb|Mar|Apr|Mag|Giu|Lug|Ago|Set|Ott|Nov|Dic)"
    r"\s+ORE\s+([01]?\d|2[0-3]):([0-5]\d)\b",re.I)
CANCELLED=re.compile(r"(?i)\b(?:annullat[oaie]|rinviat[oaie]|cancellat[oaie]|sospes[oaie])\b")

# Explicit first-party historic production pages confirmed in the 2025/26
# programme and summer 2026 programme. Other seasons remain fail-closed.
HISTORICAL_SLUGS=frozenset({
    "tosca-11","lohengrin","la-boheme-4","inferno","ariadne-auf-naxos",
    "il-trionfo-del-tempo-e-del-disinganno","romeo-et-juliette","tancredi",
    "la-traviata-12","le-nozze-di-figaro-2","falstaff","aida-6",
})
HISTORICAL_URLS=frozenset(
    f"https://www.operaroma.it/spettacoli/{slug}/" for slug in HISTORICAL_SLUGS)

# The official 2026/27 season announcement explicitly credits these two
# complete operas, whose concert detail pages use atypical credit layouts.
# https://www.operaroma.it/news/il-dolce-suono-mi-colpi-la-stagione-2026-2027-del-teatro-dellopera-di-roma/
CONCERT_WORKS={
    "https://www.operaroma.it/spettacoli/il-castello-del-principe-barbablunetrebko-nanasi/":("Il castello del Principe Barbablù","Béla Bartók","Béla Bartók: Il castello del principe Barbablù"),
    "https://www.operaroma.it/spettacoli/il-barbiere-di-sivigliabartoli-capuano/":("Il barbiere di Siviglia","Gioachino Rossini","Bartoli / Capuano"),
}

def expected_season(url:str)->tuple[int,int]:
    return (2025,2026) if url in HISTORICAL_URLS else (2026,2027)

def season_pattern(url:str)->str:
    a,b=expected_season(url)
    return rf"\bStagione\s+{a}\s*/\s*{b}\b"

class Heading(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.collect=False
        self.parts=[]
        self.title=None
        self.primary_title=None
    def handle_starttag(self,tag,attrs):
        if tag=="h1" and self.title is None:
            self.collect=True
        elif tag=="br" and self.collect and self.primary_title is None:
            self.primary_title=" ".join("".join(self.parts).split())
            self.parts.append(" ")
    def handle_data(self,data):
        if self.collect:self.parts.append(data)
    def handle_endtag(self,tag):
        if tag=="h1" and self.collect:
            self.title=" ".join("".join(self.parts).split())
            self.collect=False

def parse_roma_detail(html:str,*,url:str,title:str,composer:str)->tuple[str,list[tuple[str,str]]]:
    target=urlsplit(url)
    if (target.scheme!="https" or target.hostname!="www.operaroma.it"
        or target.port is not None or target.username or target.password
        or target.query or target.fragment
        or not re.fullmatch(r"/spettacoli/[a-z0-9-]+/",target.path)):
        raise ValueError("untrusted Rome theatre detail")
    heading=Heading()
    heading.feed(html)
    visible=clean(html)
    concert = url in CONCERT_WORKS or bool(re.search(
        r"Stagione\s*›\s*20\d{2}/20\d{2}\s*›\s*Opere in Concerto\s*›",
        visible,re.I))
    actual_heading=(heading.primary_title if concert and heading.primary_title else heading.title)
    if normalized(actual_heading or "").replace("’","'") != normalized(title).replace("’","'"):
        raise ValueError("official Rome heading does not match canonical work")
    pos=visible.find("Le date")
    if pos<0:
        raise ValueError("official Rome performance schedule missing")
    context=visible[:pos]
    declared=official_rome_other_season(html,url=url,
        monitored_season="/".join(map(str,expected_season(url))))
    if declared is not None:
        first_year,last_year=map(int,declared.split("/"))
        if last_year<2026:
            raise ValueError("Rome event before monitored years")
    elif re.search(season_pattern(url),context,re.I):
        first_year,last_year=expected_season(url)
    else:
        raise ValueError("Rome calendar year not verified")
    credit=r"\bMusica\s+(?:di\s+)?" if url.endswith("/aida-6/") else r"\bMusica\s+di\s+"
    reviewed=CONCERT_WORKS.get(url)
    if reviewed:
        if (normalized(title)!=normalized(reviewed[0])
            or normalized(composer)!=normalized(reviewed[1])
            or normalized(reviewed[2]) not in normalized(context)):
            raise ValueError("reviewed Rome concert identity not confirmed")
    elif not re.search(credit+re.escape(composer)+r"\b",
                       context.replace("’","'"),re.I):
        raise ValueError("composer absent from official Rome production")
    # Read the actual auditorium declared under first-party "Dove"; never
    # substitute the Teatro Costanzi for another approved Rome venue.
    official_venues={"Teatro Costanzi":"Teatro dell'Opera di Roma",
                     "Teatro Valle Franca Valeri":"Teatro Valle Franca Valeri",
                     "Teatro Nazionale":"Teatro Nazionale",
                     "Terme di Caracalla":"Terme di Caracalla",
                     "Caracalla":"Terme di Caracalla"}
    if url.endswith("/aida-6/"):
        official_venues["Circo Massimo"]="Circo Massimo"
    venues=re.findall(
        r"\bDove\s+("+ "|".join(map(re.escape,official_venues))+r")\b",context)
    if len(venues)!=1:
        raise ValueError("actual Rome auditorium not confirmed")
    venue=official_venues[venues[0]]
    # Stop before preview performances, recommendations and school activities.
    section=visible[pos+len("Le date"):]
    for stop in ("Anteprima giovani","Ti può interessare anche",
                 "Altri eventi","Potrebbe interessarti"):
        idx=section.find(stop)
        if idx>=0:section=section[:idx]
    if CANCELLED.search(section):
        raise ValueError("cancelled or postponed Rome performance")
    found={}
    for weekday,day,month,hh,mm in PERFORMANCE.findall(section):
        month_number=MONTHS[month.casefold()]
        # A 2026/27 official season also contains productions in Sep-Dec
        # 2027. Choose the uniquely matching calendar year from the theatre's
        # explicit weekday; never assume autumn performances are always 2026.
        possible=[]
        for year in ((first_year,last_year) if month_number>=9 else (last_year,)):
            try:
                candidate=date(year,month_number,int(day))
            except ValueError:
                continue
            if candidate.weekday()==DAYS[weekday.casefold()]:
                possible.append(candidate)
        if len(possible)!=1:
            raise ValueError("Rome event weekday or calendar year ambiguous")
        actual=possible[0]
        iso=actual.isoformat()
        clock=f"{int(hh):02d}:{mm}"
        if iso in found and found[iso]!=clock:
            raise ValueError("conflicting Rome performance time")
        found[iso]=clock
    if not found:
        raise ValueError("no dated and timed Rome performances")
    return venue, sorted(found.items())


class OfficialCredits(HTMLParser):
    """Read block-delimited official composer text, never infer from slug/cast."""
    BLOCKS={"p","div","section","h1","h2","h3","h4","li","br"}
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.lines=[]
        self.line=[]
    def handle_starttag(self,tag,attrs):
        if tag in self.BLOCKS:self._flush()
    def handle_endtag(self,tag):
        if tag in self.BLOCKS:self._flush()
    def handle_data(self,data):
        self.line.append(data)
    def _flush(self):
        value=" ".join("".join(self.line).split())
        if value:self.lines.append(value)
        self.line=[]
    def close(self):
        super().close()
        self._flush()



def official_rome_other_season(html:str,*,url:str, monitored_season:str="2026/2027")->str|None:
    """Return a conflicting *source-declared* season, not an inferred date.

    The Opera di Roma's genre index mixes multiple seasons. An event
    explicitly labelled 2025/2026 must not consume editorial attempts for
    the 2026/2027 source. Only a verified official page, h1 and season label
    in its own introduction count; recommendations after the work do not.
    """
    target=urlsplit(url)
    if (target.scheme!="https" or target.hostname!="www.operaroma.it"
        or target.port is not None or target.username or target.password
        or target.query or target.fragment
        or not re.fullmatch(r"/spettacoli/[a-z0-9-]+/",target.path)):
        raise ValueError("untrusted Rome event URL")
    heading=Heading()
    heading.feed(html)
    if not heading.title:
        return None
    class OfficialIntro(HTMLParser):
        """Read only the production's season label immediately before its H1.

        The theatre sometimes renders this label inside a link or inline
        element, unlike its navigation. Excluding every anchor silently lost
        legitimate season evidence. A navigation/footer label never counts.
        """
        BLOCKED={"nav","footer","script","style","head"}
        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.blocked=[]
            self.parts=[]
            self.before_h1=True
        def handle_starttag(self,tag,attrs):
            if tag=="h1":
                self.before_h1=False
            if tag in self.BLOCKED:
                self.blocked.append(tag)
        def handle_endtag(self,tag):
            if tag in self.BLOCKED and tag in self.blocked:
                self.blocked.remove(tag)
        def handle_data(self,data):
            value=" ".join(data.split())
            if self.before_h1 and not self.blocked and value:
                self.parts.append(value)
    intro=OfficialIntro()
    intro.feed(html)
    # No season may be borrowed from another production, menu or footer.
    # The official season must be the last visible textual item before H1.
    # A split label (e.g. <span>Stagione</span><a>2025/2026</a>)
    # is accepted only when adjacent in this introduction.
    preface=" ".join(intro.parts[-2:])
    observed=re.findall(r"\bStagione\s+(20\d{2})\s*/\s*(20\d{2})\s*$",
                        preface,re.I)
    if not observed:
        return None
    a,b=map(int,observed[-1])
    if b!=a+1:
        return None
    season=f"{a}/{b}"
    return season if season!=monitored_season else None


HENZE_CUBA_URL="https://www.operaroma.it/spettacoli/hans-werner-henze-100/"

def parse_henze_cuba(html:str,*,url:str):
    """The two independent programmes share a URL, not a ticket or work.
    
    The Henze Foundation identifies La piccola Cubana as a chamber version
    of the television opera, and El Cimarrón as a recital for four musicians.
    Count only the former under the current opera-only scope.
    """
    if url!=HENZE_CUBA_URL:
        raise ValueError("unapproved Henze programme URL")
    head=Heading()
    head.feed(html)
    if head.title!="Hans Werner Henze 100":
        raise ValueError("unverified Henze heading")
    if official_rome_other_season(html,url=url)!="2025/2026":
        raise ValueError("Henze programme year not independently verified")
    visible=clean(html)
    start=visible.find("Le date")
    if start<0:
        raise ValueError("missing Henze dates")
    intro=visible[:start]
    if (not re.search(r"LA PICCOLA CUBANA\s+Vaudeville in 5 scene di Hans Magnus Enzensberger",intro,re.I)
        or not re.search(r"Recital per quattro musicisti",intro,re.I)
        or not re.search(r"Dove\s+Teatro Nazionale\b",intro)):
        raise ValueError("Henze identity, genre or actual venue missing")
    section=visible[start:].split("Ti può interessare anche",1)[0]
    if CANCELLED.search(section):
        raise ValueError("unresolved Henze cancellation")
    cards=re.compile(r"(La piccola cubana|El Cimarrón)\s+"+PERFORMANCE.pattern,re.I)
    matches=cards.findall(section)
    if len(matches)!=len(PERFORMANCE.findall(section)) or len(matches)!=4:
        raise ValueError("incomplete or ambiguous independently titled Henze dates")
    found={"la piccola cubana":[],"el cimarrón":[]}
    for title,weekday,day,month,hh,mm in matches:
        actual=date(2026,MONTHS[month.casefold()],int(day))
        if actual.weekday()!=DAYS[weekday.casefold()]:
            raise ValueError("contradictory Henze weekday")
        found[title.casefold()].append((actual.isoformat(),f"{int(hh):02d}:{mm}"))
    if (sorted(found["la piccola cubana"])!=[("2026-05-15","20:00"),("2026-05-21","20:00")]
        or sorted(found["el cimarrón"])!=[("2026-05-17","20:00"),("2026-05-20","20:00")]):
        raise ValueError("Henze programme conflicts with independently reviewed schedule")
    return "La piccola Cubana","Hans Werner Henze","Teatro Nazionale",sorted(found["la piccola cubana"])


def parse_roma_credited_detail(html:str,*,url:str)->tuple[str,str,str,list[tuple[str,str]]]:
    """Require exact season, official h1, adjacent author credit and timed shows.

    Credited works not yet in the canonical registry enter the same centralized
    authority/editorial pipeline as all other theatres. This is factual evidence,
    not an autonomous grant of a canonical work ID.
    """
    if url==HENZE_CUBA_URL:
        return parse_henze_cuba(html,url=url)
    heading=Heading()
    heading.feed(html)
    concert = bool(re.search(
        r"Stagione\s*›\s*20\d{2}/20\d{2}\s*›\s*Opere in Concerto\s*›",
        clean(html),re.I))
    title=heading.primary_title if concert and heading.primary_title else heading.title
    if not title or not 3<=len(title)<=160:
        raise ValueError("official Rome opera title absent")
    if url in CONCERT_WORKS:
        canonical,composer,_=CONCERT_WORKS[url]
        venue,dates=parse_roma_detail(html,url=url,title=canonical,composer=composer)
        return canonical,composer,venue,dates
    reader=OfficialCredits()
    reader.feed(html)
    reader.close()
    lines=reader.lines
    first_date=next((i for i,x in enumerate(lines) if x=="Le date"),len(lines))
    intro=lines[:first_date]
    title_ix=next((i for i,x in enumerate(intro)
                   if normalized(x)==normalized(title)),None)
    if title_ix is None:
        raise ValueError("official Rome title not in source heading")
    credits=[]
    for index,line in enumerate(intro[title_ix+1:],start=title_ix+1):
        credit_pattern=(r"Musica\s+(?:di\s+)?(.{4,100})"
                        if url.endswith("/aida-6/") else r"Musica\s+di\s+(.{4,100})")
        m=re.fullmatch(credit_pattern,line,re.I)
        if m:
            credits.append(m[1].strip())
        elif re.fullmatch(r"Musica\s+di",line,re.I) and index+1<len(intro):
            # Some official layouts put the independently credited author
            # in the immediately following block. Only the exact standalone
            # "Musica di" label licenses this; never infer a conductor.
            credits.append(intro[index+1].strip())
    # Names in the approved first-party credits can contain letters outside
    # Latin-1 (e.g. Šostakovič). Match Unicode letters, not an arbitrary
    # historical European character interval. Disallow digits, role labels,
    # symbols and single-word attributions; never infer a composer from slug.
    def credible_person_name(value:str)->bool:
        if not 4<=len(value)<=100:return False
        if not all(char.isalpha() or char in " .-'’" for char in value):
            return False
        tokens=[token for token in re.split(r"[ .'’-]+",value) if token]
        return (len(tokens)>=2 and all(any(ch.isalpha() for ch in token)
                                      for token in tokens)
                and tokens[0].casefold() not in {
                    "direttore","regia","maestro","coro","orchestra","autori",
                    "anonimo","soprano","tenore","compositore","autore",
                    "da","definire","ignoto","sconosciuto"})
    if len(credits)!=1 or not credible_person_name(credits[0]):
        raise ValueError("unambiguous official Rome composer credit missing")
    composer=credits[0]
    venue,dates=parse_roma_detail(html,url=url,title=title,composer=composer)
    return title,composer,venue,dates


CONCERT_INDEX="https://www.operaroma.it/genre/opere-in-concerto/"

def concert_opera_links(html:str)->list[str]:
    """Discover the official full-opera concert category, never concert listings."""
    from urllib.parse import urljoin
    class ArchiveCards(HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.stack=[]
            self.links=set()
            self.recognized=False
        def handle_starttag(self,tag,attrs):
            a=dict(attrs)
            classes=set(a.get("class","").split())
            card=bool({"type-shows","genre-opere-in-concerto"} <= classes)
            if card:self.recognized=True
            if tag=="a" and (card or any(flag for _,flag in self.stack)):
                url=urljoin(CONCERT_INDEX,a.get("href",""))
                parsed=urlsplit(url)
                if (parsed.scheme=="https" and parsed.hostname=="www.operaroma.it"
                    and not (parsed.port or parsed.username or parsed.password or parsed.query or parsed.fragment)
                    and re.fullmatch(r"/spettacoli/[a-z0-9-]+/",parsed.path)):
                    self.links.add(url)
            if tag not in {"area","base","br","col","embed","hr","img","input","link","meta","param","source","track","wbr"}:
                self.stack.append((tag,card))
        def handle_endtag(self,tag):
            for i in range(len(self.stack)-1,-1,-1):
                if self.stack[i][0]==tag:
                    del self.stack[i:]
                    break
    parser=ArchiveCards()
    parser.feed(html)
    if not parser.recognized or not parser.links:
        raise ValueError("Rome concert-opera category not recognized")
    return sorted(parser.links)


def collect_concert_archive(fetch_html):
    """Follow only advertised pages of the official opera-in-concert archive.

    A bounded scan preserves verified earlier pages if a later page is absent.
    """
    from urllib.parse import urljoin
    from opera_atlas.controlled_fetch import AccessDenied,FetchUnavailable
    class Pagination(HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.pages=set()
        def handle_starttag(self,tag,attrs):
            if tag not in ("a","link"):return
            href=dict(attrs).get("href","")
            target=urljoin(CONCERT_INDEX,href)
            if re.fullmatch(re.escape(CONCERT_INDEX)+r"page/[1-9]\d*/",target):
                self.pages.add(target)
    pending=[CONCERT_INDEX]
    seen=set()
    found=set()
    while pending and len(seen)<12:
        url=pending.pop(0)
        seen.add(url)
        try:
            html=fetch_html(url)
            links=concert_opera_links(html)
        except (AccessDenied,FetchUnavailable,ValueError) as exc:
            if not found:
                return [],("not_published" if isinstance(exc,FetchUnavailable)
                           and exc.status_code in (404,410) else "unverified")
            return sorted(found),"partial"
        found.update(links)
        reader=Pagination()
        reader.feed(html)
        pending.extend(sorted(reader.pages-seen-set(pending)))
    return sorted(found),("partial" if pending else "success")
