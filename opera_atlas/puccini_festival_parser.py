"""First-party calendar of the 73rd Festival Puccini (2027).

Six productions are announced. Il trittico is one composite programme and is
left to the programme-composition reconciler; its two recite may NOT be
attributed independently to Il tabarro, Suor Angelica or Gianni Schicchi.
Four operas with consistent official 2027 dates are eligible for promotion.
The legacy layout retains its La rondine quarantine; the renewed official
calendar and Italian box office now agree on both dates, with the latter
collected as a distinct source candidate.
"""
from __future__ import annotations

from datetime import date
import re
from urllib.parse import urlsplit
from opera_atlas.national_detail_parser import clean

KEY="puccini-torre-del-lago-2027"
URL="https://www.puccinifestival.it/en/73rd-puccini-festival-2027/"
VENUE="Gran Teatro Giacomo Puccini"
COMPOSER="Giacomo Puccini"
# Official 2027 six-production line-up, including the composite bill.
PROGRAM=(
    ("La rondine",2),
    ("Turandot",5),
    ("Tosca",4),
    ("Il Trittico",2),
    ("Madama Butterfly",3),
    ("La bohème",3),
)
MONTHS={"july":7,"august":8}
GROUP=re.compile(r"(?i)\s*(\d{1,2}(?:\s*(?:,|and)\s*\d{1,2})*)\s+"
                 r"(july|august)\s*")

def _parse_days(text:str,*,year:int)->list[str]:
    groups=re.split(r"\s*[·•]\s*",text.strip())
    if not 1<=len(groups)<=2:
        raise ValueError("unrecognized Puccini date group")
    days=[]
    for group in groups:
        m=GROUP.fullmatch(group)
        if m is None:
            raise ValueError("ambiguous month/date assignment on festival index")
        month=MONTHS[m[2].lower()]
        numbers=re.split(r"\s*(?:,|and)\s*",m[1])
        for number in numbers:
            day=date(year,month,int(number)).isoformat()
            if day in days:raise ValueError("duplicate Puccini festival date")
            days.append(day)
    return days

TICKET_URL="https://www.puccinifestival.it/biglietteria/"
TRITTICO_URL="https://www.puccinifestival.it/73-festival-puccini-2027/"
TRITTICO_PARTS=("Il tabarro","Suor Angelica","Gianni Schicchi")
# Reviewed independently on the English calendar and Italian box-office page.
# Each value is one ticketed evening, not one row per component of Il Trittico.
REVIEWED_2027={
    "La rondine":("2027-07-09","2027-08-22"),
    "Turandot":("2027-07-10","2027-07-23","2027-07-31","2027-08-13","2027-08-28"),
    "Tosca":("2027-07-16","2027-07-24","2027-08-06","2027-08-21"),
    "Madama Butterfly":("2027-07-30","2027-08-08","2027-08-20"),
    "La bohème":("2027-08-07","2027-08-14","2027-08-27"),
    "Il Trittico":("2027-07-25","2027-08-29"),
}
CANCELLED_2027=re.compile(r"(?i)\b(?:cancelled|canceled|postponed|annullat[oaie]|rinviat[oaie])\b")

def _modern_cards(body:str)->dict[str,tuple[str,...]]:
    """New first-party layout: opera cards contain separately linked dates."""
    if not (re.search(r"(?i)\b73rd edition\b",body)
            and re.search(r"(?i)\b2027 Programme\b",body)
            and re.search(r"(?i)\bOperas begin at 9\.15 pm\b",body)):
        raise ValueError("unverified modern Puccini year or clock")
    begin=re.search(r"(?i)\bThe six operas\b",body)
    if not begin:raise ValueError("missing opera cards")
    end=re.search(r"(?i)\bConcerts and galas\b",body[begin.end():])
    if not end:raise ValueError("missing opera section end")
    panel=body[begin.end():begin.end()+end.start()]
    if CANCELLED_2027.search(panel):raise ValueError("Puccini schedule change")
    cards=re.split(r"(?i)Explore the opera and cast\s*(?:→)?",panel)
    if len(cards)!=7 or cards[-1].strip():raise ValueError("incomplete modern opera cards")
    result={}
    for card in cards[:-1]:
        hits=[title for title in REVIEWED_2027
              if re.search(r"(?i)(?<!\w)"+re.escape(title)+r"(?!\w)",card)]
        if len(hits)!=1 or hits[0] in result:raise ValueError("ambiguous modern opera identity")
        title=hits[0]
        if not re.search(r"(?i)Giacomo Puccini Open-Air Theatre\s*[·•]\s*9\.15 pm",card):
            raise ValueError("missing opera-card venue or clock")
        if title=="Il Trittico" and not all(re.search(re.escape(x),card,re.I)
                for x in ("Il tabarro","Suor Angelica","Gianni Schicchi")):
            raise ValueError("incomplete composite programme")
        date_block=card.split("Book tickets by date",1)
        if len(date_block)!=2:raise ValueError("missing individually booked dates")
        days=tuple(sorted(date(2027,MONTHS[m.lower()],int(d)).isoformat()
                    for d,m in re.findall(r"(?i)\b(\d{1,2})\s+(July|August)\b",date_block[1])))
        if days!=REVIEWED_2027[title]:raise ValueError("changed or incomplete modern dates")
        result[title]=days
    if set(result)!=set(REVIEWED_2027):raise ValueError("incomplete modern programme")
    return result

def _ticket_calendar(body:str)->dict[str,tuple[str,...]]:
    """Exact 2027 opera section from the independent official ticket office."""
    if not re.search(r"(?i)\b73° Festival Puccini 2027\b",body):
        raise ValueError("ticket office edition not confirmed")
    header=re.search(r"(?i)Dal 9 luglio al 29 agosto 2027\s*[·•]\s*Ore 21\.15\s*[·•]\s*Gran Teatro all[’']Aperto Giacomo Puccini",body)
    if not header:raise ValueError("ticket office year, time or venue not confirmed")
    section=body[header.end():]
    end=re.search(r"(?i)\bPianta del teatro\b",section)
    if not end:raise ValueError("ticket office opera boundary missing")
    panel=section[:end.start()]
    if CANCELLED_2027.search(panel):raise ValueError("ticket office schedule change")
    heads=[]
    for title in REVIEWED_2027:
        hits=list(re.finditer(r"(?i)(?<!\w)"+re.escape(title)+r"(?!\w)",panel))
        if len(hits)!=1:raise ValueError("ambiguous ticket office opera")
        heads.append((hits[0].start(),hits[0].end(),title))
    heads.sort()
    result={}
    for i,(_,start,title) in enumerate(heads):
        card=panel[start:heads[i+1][0] if i+1<len(heads) else len(panel)]
        if title=="Il Trittico" and not all(re.search(re.escape(x),card,re.I)
                for x in ("Il tabarro","Suor Angelica","Gianni Schicchi")):
            raise ValueError("ticket office composite identity changed")
        days=tuple(sorted(date(2027,{"luglio":7,"agosto":8}[m.lower()],int(d)).isoformat()
                    for d,m in re.findall(r"(?i)\b(\d{1,2})\s+(luglio|agosto)\b",card)))
        if days!=REVIEWED_2027[title]:raise ValueError("ticket office dates changed or incomplete")
        result[title]=days
    return result

def parse_trittico(html:str, ticket_html:str, *,url:str, ticket_url:str):
    """Two independently fetched official schedules; one ticket per evening.

    The Italian programme is a distinct source candidate, not another solo
    work on the already-published English season URL.  No component starts
    independently at the advertised programme curtain time.
    """
    if url!=TRITTICO_URL or ticket_url!=TICKET_URL:
        raise ValueError("unapproved Trittico source")
    body=clean(html)
    if not (re.search(r"(?i)\bProgramma 2027\b",body)
            and re.search(r"(?i)73ª edizione",body)
            and re.search(r"(?i)Sei opere pucciniane",body)
            and re.search(r"(?i)Inizio opere ore 21\.15",body)):
        raise ValueError("unverified Italian festival edition or work attribution")
    begin=re.search(r"(?i)\bLe sei opere\b",body)
    if not begin:raise ValueError("missing Italian opera cards")
    end=re.search(r"(?i)\bConcerti e galà\b",body[begin.end():])
    if not end:raise ValueError("missing Italian opera section boundary")
    panel=body[begin.end():begin.end()+end.start()]
    if CANCELLED_2027.search(panel):raise ValueError("Italian programme schedule change")
    cards=re.split(r"(?i)Scopri l[’']opera e il cast\s*(?:→)?",panel)
    if len(cards)!=7 or cards[-1].strip():raise ValueError("incomplete Italian opera cards")
    result={}
    for card in cards[:-1]:
        hits=[title for title in REVIEWED_2027
              if re.search(r"(?i)(?<!\w)"+re.escape(title)+r"(?!\w)",card)]
        if len(hits)!=1 or hits[0] in result:raise ValueError("ambiguous Italian opera identity")
        title=hits[0]
        if not re.search(r"(?i)Gran Teatro all[’']Aperto Giacomo Puccini\s*[·•]\s*ore 21\.15",card):
            raise ValueError("unverified Italian opera venue or time")
        if title=="Il Trittico":
            # Require all three components, in the published order.
            parts=re.search(r"(?i)Il tabarro\s*,\s*Suor Angelica\s*,\s*Gianni Schicchi",card)
            if not parts:raise ValueError("unverified Trittico component order")
        block=card.split("Acquista i biglietti per data",1)
        if len(block)!=2:raise ValueError("missing Italian dated tickets")
        days=tuple(sorted(date(2027,{"luglio":7,"agosto":8}[m.lower()],int(d)).isoformat()
                    for d,m in re.findall(r"(?i)\b(\d{1,2})\s+(luglio|agosto)\b",block[1])))
        if days!=REVIEWED_2027[title]:raise ValueError("changed or incomplete Italian dates")
        result[title]=days
    if result!=_ticket_calendar(clean(ticket_html)):
        raise ValueError("Italian programme and ticket office disagree")
    return ([{"title":title,"composer":COMPOSER} for title in TRITTICO_PARTS],
            VENUE,[(day,"21:15") for day in result["Il Trittico"]])


def modern_ticket_candidate(html:str,*,url:str)->bool:
    """Discover the distinct reviewed box-office source only on the new layout."""
    if url!=URL:return False
    body=clean(html)
    if not re.search(r"(?i)\bThe six operas\b",body):return False
    _modern_cards(body)
    return True


def parse_program(html:str,*,url:str)->list[tuple[str,str,str,str,str]]:
    from opera_atlas.puccini_rolling import eligible_detail, parse_detail
    if eligible_detail(url):
        return parse_detail(html,url=url)
    if url==TICKET_URL:
        # Distinct candidate, so a partially published season URL cannot hide
        # La rondine. The composite bill stays with the programme reconciler.
        rows=_ticket_calendar(clean(html))
        return [("La rondine",COMPOSER,VENUE,day,"21:15") for day in rows["La rondine"]]
    if url==URL and modern_ticket_candidate(html,url=url):
        rows=_modern_cards(clean(html))
        return [(title,COMPOSER,VENUE,day,"21:15")
                for title,days in rows.items() if title not in ("La rondine","Il Trittico")
                for day in days]
    target=urlsplit(url)
    match=re.fullmatch(
        r"/en/(\d{2,3})(st|nd|rd|th)-puccini-festival-(20\d{2})/?",target.path)
    if (target.scheme!="https" or target.hostname!="www.puccinifestival.it"
        or match is None or target.query or target.fragment
        or target.username or target.password or target.port is not None):
        raise ValueError("unapproved Puccini official programme")
    edition=int(match[1])
    year=int(match[3])
    if not 2027<=year<=2099 or edition!=year-1954:
        raise ValueError("inconsistent Puccini festival edition/year")
    body=clean(html)
    if not (re.search(r"(?i)\b"+str(edition)+re.escape(match[2])+r" Puccini Festival\b",body)
        and re.search(r"(?i)\b"+str(year)+r" programme\b",body)
        and re.search(r"(?i)\bGiacomo Puccini Open-Air Theatre\b",body)
        and (year != 2027 or re.search(r"(?i)\bAll performances start at 9\.15 pm\b",body))):
        raise ValueError("Puccini programme/year/venue/clock unverified")
    start=re.search(r"(?i)\bThe operas\b",body)
    end=re.search(r"(?i)\bThe concerts\b",body)
    if start is None or end is None or end.start()<=start.end():
        raise ValueError("Puccini opera programme boundaries missing")
    panel=body[start.end():end.start()]
    if year != 2027:
        # Future programmes must expose complete, individually delimited cards.
        # Do not assume the previous year's titles, counts or starting time.
        clock_match = re.search(r"(?i)\bAll performances start at (\d{1,2})[.:](\d{2})\s*(am|pm)\b", body)
        if not clock_match:
            raise ValueError("Puccini official common clock missing")
        hour, minute = int(clock_match[1]), int(clock_match[2])
        if not 1 <= hour <= 12 or minute >= 60:
            raise ValueError("invalid Puccini clock")
        clock = f"{hour % 12 + (12 if clock_match[3].lower() == 'pm' else 0):02d}:{minute:02d}"
        from opera_atlas.credited_work import identity, name_after
        from opera_atlas.puccini_rolling import COMPOSITE, CANCELLED
        # The older layout uses proper h3 titles and a terminal card link.
        # Read the headings, never search the panel for familiar work names.
        region=re.search(r"(?is)<h2\b[^>]*>\s*The operas\s*</h2>(.*?)<h2\b[^>]*>\s*The concerts\s*</h2>",html)
        if not region or CANCELLED.search(panel):
            raise ValueError("unverified Puccini opera cards")
        cards=re.split(r"(?is)<a\b[^>]*>\s*Explore the opera and cast\s*</a>",region[1])
        if clean(cards[-1]).strip() or len(cards)<2:
            raise ValueError("incomplete Puccini programme cards")
        common=re.search(r"(?i)\bAll operas are by\s+",body[:start.start()])
        common_credit=name_after(body[:start.start()],common.end()) if common else None
        result=[]
        seen=set()
        for card in cards[:-1]:
            headings=list(re.finditer(r"(?is)<h3\b[^>]*>(.*?)</h3>",card))
            if len(headings)!=1:
                raise ValueError("unverified Puccini work heading")
            heading=headings[0]
            title=clean(heading[1])
            after=clean(card[heading.end():])
            if COMPOSITE.search(title+" "+after):
                # The separately ticketed components must be handled as
                # a programme, never promoted as independent recite.
                continue
            credit=re.search(r"(?i)\b(?:music by|musica di)\s+",after)
            composer=name_after(after,credit.end()) if credit else common_credit
            if composer is None:
                raise ValueError("source composer credit missing")
            title,composer=identity(title,composer,None)
            token=(title.casefold(),composer.casefold())
            if token in seen:
                raise ValueError("duplicate Puccini production heading")
            seen.add(token)
            days=_parse_days(clean(card[:heading.start()]),year=year)
            result.extend((title,composer,VENUE,day,clock) for day in days)
        if not result:
            raise ValueError("empty verified Puccini programme")
        return result
    heads=[]
    for title,count in PROGRAM:
        matches=list(re.finditer(r"(?i)(?<!\w)"+re.escape(title)+r"(?!\w)",panel))
        if len(matches)!=1:
            raise ValueError("missing or ambiguous Puccini production heading: "+title)
        heads.append((matches[0].start(),matches[0].end(),title,count))
    if heads!=sorted(heads):
        raise ValueError("Puccini programme ordering changed")
    result=[]
    for i,(begin,end,title,expected) in enumerate(heads):
        previous_end=heads[i-1][1] if i else 0
        date_area=panel[previous_end:begin].strip()
        # Programme cards contain a trailing "Explore the opera and cast"
        # from the preceding card, not part of the next calendar.
        date_area=re.split(r"(?i)Explore the opera and cast",date_area)[-1].strip()
        days=_parse_days(date_area,year=year)
        if len(days)!=expected:
            raise ValueError("incomplete Puccini official opera dates: "+title)
        if title=="La rondine":
            # Festival index and homepage disagree on the second recita
            # (22 August vs 17 July); do not auto-publish this work.
            continue
        if title=="Il Trittico":
            # These are two composite-bill performances, never three
            # separately ticketed performances on each date.
            fragment=panel[end:heads[i+1][0] if i+1<len(heads) else len(panel)]
            if not all(re.search(r"(?i)\b"+re.escape(part)+r"\b",fragment)
                       for part in ("Il tabarro","Suor Angelica","Gianni Schicchi")):
                raise ValueError("Puccini composite programme identity changed")
            continue
        result.extend((title,COMPOSER,VENUE,day,"21:15") for day in days)
    if len(result)!=15:
        raise ValueError("partial first-party Puccini festival calendar")
    return result
