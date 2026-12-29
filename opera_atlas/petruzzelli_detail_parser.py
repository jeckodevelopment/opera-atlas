"""Official Petruzzelli annual opera: exact ticket dates, no inferred clocks."""
from __future__ import annotations
import re
from datetime import date
from html.parser import HTMLParser
from urllib.parse import urlsplit
from opera_atlas.national_detail_parser import clean
from scripts.publish_catalog_v2 import normalized

MONTHS={"gennaio":1,"febbraio":2,"marzo":3,"aprile":4,"maggio":5,
        "giugno":6,"luglio":7,"agosto":8,"settembre":9,"ottobre":10,
        "novembre":11,"dicembre":12}
DAYS={"lunedì":0,"martedì":1,"mercoledì":2,"giovedì":3,
      "venerdì":4,"sabato":5,"domenica":6}
SCHEDULE=re.compile(
    r"\b(lunedì|martedì|mercoledì|giovedì|venerdì|sabato|domenica)"
    r"\s+([0-3]?\d)\s+"
    r"(gennaio|febbraio|marzo|aprile|maggio|giugno|luglio|agosto|"
    r"settembre|ottobre|novembre|dicembre)\s+(20\d{2})"
    r"\s*-\s*([01]?\d|2[0-3]):([0-5]\d)\b",re.I)
CANCELLED=re.compile(r"(?i)\b(?:annullat[oaie]|rinviat[oaie]|cancellat[oaie]|sospes[oaie])\b")

class PrimaryHeading(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.active=False
        self.parts=[]
        self.text=None
    def handle_starttag(self,tag,attrs):
        if tag=="h1" and self.text is None:self.active=True
    def handle_data(self,data):
        if self.active:self.parts.append(data)
    def handle_endtag(self,tag):
        if tag=="h1" and self.active:
            self.text=" ".join("".join(self.parts).split())
            self.active=False

class OfficialVisibleHeading(HTMLParser):
    """Fallback when official 2026 production headlines are not h1 elements.

    Examine bounded text nodes from the actual production content, never
    infer the title or composer from a URL, footer link or date index.
    """
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.depth=0
        self.parts=[]
    def handle_starttag(self,tag,attrs):
        if tag in ("nav","footer","script","style"):
            self.depth+=1
    def handle_endtag(self,tag):
        if tag in ("nav","footer","script","style"):
            self.depth=max(0,self.depth-1)
    def handle_data(self,data):
        value=" ".join(data.split())
        if not self.depth and value:
            self.parts.append(value)

def visible_2026_heading(html:str)->tuple[str,str]|None:
    """Accept only a unique opera title + surname + date and full credit.

    Source Wordpress templates can render the *real* heading as div/strong,
    rather than as h1. A nearby explicit full composer credit is still
    mandatory; a calendar entry or navigation link alone can never pass.
    """
    reader=OfficialVisibleHeading()
    reader.feed(html[:250000])
    values=reader.parts
    cutoff=next((i for i,v in enumerate(values) if "Orari Spettacoli" in v),len(values))
    values=values[:cutoff]
    month="(?:"+"|".join(MONTHS)+")"
    pattern=re.compile(
        r"^([A-Za-zÀ-ÿ][A-Za-zÀ-ÿ'’ .-]{2,90})\s*\|\s*"
        r"([A-Za-zÀ-ÿ'’-]{3,35})\s*\|\s*"
        r"[0-3]?\d\s*[–-]\s*[0-3]?\d\s+"+month+r"$",re.I)
    found=[]
    for i,value in enumerate(values):
        # Support an exact headline node and headlines split across a
        # small number of adjacent formatting spans.
        for width in (1,2,3):
            joined=" ".join(values[i:i+width])
            match=pattern.fullmatch(joined)
            if not match:continue
            title,surname=(part.strip() for part in match.groups())
            # The page immediately credits its full composer after the
            # headline. Allow a decorative dot or whitespace, never another
            # programme title or a conductor from the later cast.
            next_values=[x for x in values[i+width:i+width+3] if x!="."]
            if not next_values:continue
            credit=next_values[0]
            if (re.fullmatch(
                r"[A-ZÀ-Ü][A-Za-zÀ-ÿ'’.-]{1,40}"
                r"(?:\s+[A-ZÀ-Ü][A-Za-zÀ-ÿ'’.-]{1,40}){1,3}",credit)
                and normalized(credit).split()[-1]==normalized(surname)):
                found.append((title,credit))
    return found[0] if len(set(found))==1 else None


def announcement_credits(before:str,title:str,season_year:int|None)->list[str]:
    """Bind the complete work heading, including an internal 'di', to its credit."""
    year_pattern=str(season_year) if season_year is not None else r"20\d{2}"
    return re.findall(r"presenta\s+l['’]opera\s+"+re.escape(title)+r"\s+di\s+"
                      r"([A-Za-zÀ-ÿ][A-Za-zÀ-ÿ'’.\- ]{2,90}?)\s*(?:O&B\s+"+
                      year_pattern+r"\b|Orari\s+Spettacoli)",before,re.I)


def verified_work_heading(html:str,*,title:str,composer:str,season_year:int|None=None)->bool:
    """Require an actual production h1 and independently credited composer.

    A paragraph about another opera (such as the recurring La traviata
    conversation notice) must never establish the current production's ID.
    """
    heading=PrimaryHeading()
    heading.feed(html)
    if not heading.text:
        visible=visible_2026_heading(html)
        return bool(visible and normalized(visible[0])==normalized(title)
                    and normalized(visible[1])==normalized(composer))
    pieces=[normalized(x).replace("’","'").strip() for x in heading.text.split("|")]
    title_key=normalized(title).replace("’","'")
    composer_key=normalized(composer).replace("’","'")
    if pieces[0]==title_key+" di "+composer_key:
        return True
    # First-party explicit composer credit permits abbreviated official H1s.
    # Never identify a production from the page's unrelated notices.
    if pieces[0]==title_key and not re.search(r"presenta\s+il\s+balletto\b",clean(html),re.I):
        visible=clean(html)
        before=visible.split("Orari Spettacoli",1)[0]
        claims=announcement_credits(before,title,season_year)
        if len(claims)==1 and normalized(claims[0])==composer_key:
            return True
    # The 2026 official pages put the composer's surname in h1 and full
    # name immediately beneath the heading, before the conversation text.
    surname=composer_key.split()[-1]
    if len(pieces)<2 or pieces[0]!=title_key or pieces[1]!=surname:
        return False
    visible=normalized(clean(html)).replace("’","'")
    heading_key=normalized(heading.text).replace("’","'")
    where=visible.find(heading_key)
    return where>=0 and composer_key in visible[where+len(heading_key):where+len(heading_key)+180]

def official_petruzzelli_other_year(html:str,*,url:str,season_year:int)->str|None:
    """Retire a misindexed event only on its exact official dated timetable.

    All ticketed showtimes must explicitly belong to the *same* other year.
    Do not treat undated promotional paragraphs, conversation dates or a
    season-navigation link as evidence. Ambiguous/partial pages stay open.
    """
    parsed=urlsplit(url)
    if (parsed.scheme!="https" or parsed.hostname!="www.fondazionepetruzzelli.it"
        or parsed.query or parsed.fragment or parsed.port is not None
        or not re.fullmatch(r"/eventi/[a-z0-9-]+/",parsed.path)):
        raise ValueError("invalid Petruzzelli official season source")
    visible=clean(html)
    if "Orari Spettacoli" not in visible:
        return None
    schedule=visible.split("Orari Spettacoli",1)[1]
    for stop in ("Interpretato Da","La Trama","Chiudi","Privacy Overview"):
        if stop in schedule:
            schedule=schedule.split(stop,1)[0]
    matches=SCHEDULE.findall(schedule)
    all_days=re.findall(
        r"(?i)\b(?:lunedì|martedì|mercoledì|giovedì|venerdì|sabato|domenica)"
        r"\s+[0-3]?\d\s+(?:gennaio|febbraio|marzo|aprile|maggio|giugno|"
        r"luglio|agosto|settembre|ottobre|novembre|dicembre)\s+20\d{2}\b",
        schedule)
    if not matches or len(all_days)!=len(matches):
        return None
    years=set()
    for weekday,day,month,year,hour,minute in matches:
        try:
            when=date(int(year),MONTHS[month.casefold()],int(day))
        except ValueError:
            return None
        if when.weekday()!=DAYS[weekday.casefold()]:
            return None
        years.add(when.year)
    if len(years)!=1:
        return None
    actual=next(iter(years))
    return str(actual) if actual!=season_year else None


def parse_petruzzelli_detail(html:str,*,url:str,title:str,composer:str,season_year:int=2027):
    target=urlsplit(url)
    if (target.scheme!="https" or target.hostname!="www.fondazionepetruzzelli.it"
        or target.port is not None or target.username or target.password
        or target.query or target.fragment
        or not re.fullmatch(r"/eventi/[a-z0-9-]+/",target.path)):
        raise ValueError("untrusted Petruzzelli opera detail")
    visible=clean(html)
    split=visible.find("Orari Spettacoli")
    if split<0:raise ValueError("official Petruzzelli ticket schedule missing")
    if not verified_work_heading(html,title=title,composer=composer,season_year=season_year):
        raise ValueError("official production heading and composer do not match")
    schedule=visible[split+len("Orari Spettacoli"):]
    for stop in ("Interpretato Da","Chiudi","Privacy Overview"):
        i=schedule.find(stop)
        if i>=0:schedule=schedule[:i]
    if CANCELLED.search(schedule):
        raise ValueError("cancelled or postponed Petruzzelli performance")
    # All official dates require hours. Never silently drop an incomplete card.
    weekday_dates=re.findall(
        r"(?i)\b(?:lunedì|martedì|mercoledì|giovedì|venerdì|sabato|domenica)"
        r"\s+[0-3]?\d\s+(?:gennaio|febbraio|marzo|aprile|maggio|giugno|"
        r"luglio|agosto|settembre|ottobre|novembre|dicembre)\s+20\d{2}\b",
        schedule)
    matches=SCHEDULE.findall(schedule)
    if len(matches)!=len(weekday_dates):
        raise ValueError("Petruzzelli schedule has dates without verified hours")
    found={}
    for weekday,day,month,year,hh,mm in matches:
        try:
            value=date(int(year),MONTHS[month.casefold()],int(day))
        except ValueError as exc:
            raise ValueError("invalid official Petruzzelli performance date") from exc
        if int(year)!=season_year or value.weekday()!=DAYS[weekday.casefold()]:
            raise ValueError("unexpected season or contradictory date/weekday")
        stamp=value.isoformat()
        hour=f"{int(hh):02d}:{mm}"
        if stamp in found and found[stamp]!=hour:
            raise ValueError("conflicting Petruzzelli ticket times")
        found[stamp]=hour
    if not found:
        raise ValueError("no complete Petruzzelli showtimes")
    return "Teatro Petruzzelli",sorted(found.items())

def extract_official_petr_opera(html:str,*,url:str,season_year:int=2027):
    """Extract only one independently credited opera, not a ballet/mixed bill.

    Return source facts for independent authority resolution; never infer the
    composer from the URL slug or a later biography.
    """
    from html.parser import HTMLParser
    class H1(HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.active=False
            self.parts=[]
            self.first=None
        def handle_starttag(self,tag,attrs):
            if tag=="h1" and self.first is None:self.active=True
        def handle_data(self,data):
            if self.active:self.parts.append(data)
        def handle_endtag(self,tag):
            if tag=="h1" and self.active:
                self.first=" ".join("".join(self.parts).split())
                self.active=False
    heading=H1()
    heading.feed(html)
    fallback=visible_2026_heading(html) if not heading.first else None
    if fallback is not None:
        title,composer=fallback
        venue,dates=parse_petruzzelli_detail(
            html,url=url,title=title,composer=composer,season_year=season_year)
        return title,composer,venue,dates
    parts=[part.strip() for part in (heading.first or "").split("|")]
    title_text=parts[0]
    # The official 2026 opera pages use
    #   FALSTAFF | VERDI | 7 – 15 MARZO
    # with the *full* composer name immediately after the h1. That third
    # component is a date range, not a second opera in a composite bill.
    # We cannot infer the full composer from the surname alone.
    class NextCredit(HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.seen_h1=False
            self.after_h1=False
            self.credit=None
        def handle_endtag(self,tag):
            if tag=="h1":
                self.seen_h1=True
                self.after_h1=True
        def handle_data(self,data):
            value=" ".join(data.split())
            if self.after_h1 and value and self.credit is None:
                self.credit=value
                self.after_h1=False
    after=NextCredit()
    after.feed(html)
    surname_credited=(len(parts)==3
                      and re.fullmatch(r"[A-Za-zÀ-ÿ][A-Za-zÀ-ÿ'’-]{2,35}",parts[1])
                      and re.fullmatch(r"\d{1,2}\s*[–-]\s*\d{1,2}\s+"
                                       r"(?:"+ "|".join(MONTHS)+r")",parts[2],re.I))
    if surname_credited:
        if not title_text or "/" in title_text:
            raise ValueError("unsupported multi-work or uncredited official bill: "+repr((heading.first or "")[:110]))
        title=title_text
        composer=after.credit
        if (not isinstance(composer,str) or
                not re.fullmatch(r"[A-ZÀ-Ü][A-Za-zÀ-ÿ'’.-]{1,40}"
                                 r"(?:\s+[A-ZÀ-Ü][A-Za-zÀ-ÿ'’.-]{1,40}){1,3}",composer)
                or normalized(composer).split()[-1]!=normalized(parts[1])):
            raise ValueError("unverified full composer in official heading")
    else:
        # A slash or multiple works in the heading must be handled by the
        # dedicated program parser. A season-only suffix is harmless.
        if (not title_text or "/" in title_text or len(parts)>2):
            raise ValueError("unsupported multi-work or uncredited official bill: "+repr((heading.first or "")[:110]))
        prefix=clean(html).split("Orari Spettacoli",1)[0]
        claims=announcement_credits(prefix,title_text,season_year)
        if len(claims)==1:
            title,composer=title_text,claims[0].strip()
        elif claims:
            raise ValueError("conflicting official opera credits")
        else:
            # A bare title such as "La città di vetro" is not a
            # title/composer pair. Require a full credited name after the
            # final plausible separator, rather than a single title word.
            match=re.fullmatch(
                r"(.+)\s+(?i:di)\s+([A-ZÀ-Ü][A-Za-zÀ-ÿ'’.-]+"
                r"(?:\s+(?:[A-ZÀ-Ü][A-Za-zÀ-ÿ'’.-]+|de|di|da|van|von)){1,5})",title_text)
            if not match:
                raise ValueError("unknown opera lacks explicit official composer")
            title,composer=(value.strip() for value in match.groups())
    if not (2<=len(title)<=180 and 3<=len(composer)<=100):
        raise ValueError("invalid credited work title/composer")
    venue,dates=parse_petruzzelli_detail(
        html,url=url,title=title,composer=composer,season_year=season_year)
    return title,composer,venue,dates

def parse_petruzzelli_program_detail(html:str,*,url:str,season_year:int=2027):
    """Extract one ticket schedule for a complete, independently credited bill."""
    from opera_atlas.programs import heading_from_html,credited_components
    target=urlsplit(url)
    if (target.scheme!="https" or target.hostname!="www.fondazionepetruzzelli.it"
        or target.port is not None or target.username or target.password
        or target.query or target.fragment
        or not re.fullmatch(r"/eventi/[a-z0-9-]+/",target.path)):
        raise ValueError("untrusted composite production")
    heading=heading_from_html(html)
    if not heading:raise ValueError("multi-work heading not independently credited")
    components=credited_components(heading)
    visible=clean(html)
    split=visible.find("Orari Spettacoli")
    if split<0:raise ValueError("missing official program schedule")
    schedule=visible[split+len("Orari Spettacoli"):]
    for stop in ("Interpretato Da","Chiudi","Privacy Overview"):
        idx=schedule.find(stop)
        if idx>=0:schedule=schedule[:idx]
    if CANCELLED.search(schedule):raise ValueError("cancelled or postponed program")
    all_days=re.findall(
        r"(?i)\b(?:lunedì|martedì|mercoledì|giovedì|venerdì|sabato|domenica)"
        r"\s+[0-3]?\d\s+(?:gennaio|febbraio|marzo|aprile|maggio|giugno|"
        r"luglio|agosto|settembre|ottobre|novembre|dicembre)\s+20\d{2}\b",
        schedule)
    matches=SCHEDULE.findall(schedule)
    if not matches or len(matches)!=len(all_days):
        raise ValueError("incomplete composite schedule")
    dates={}
    for weekday,day,month,year,hour,minute in matches:
        value=date(int(year),MONTHS[month.casefold()],int(day))
        if value.weekday()!=DAYS[weekday.casefold()] or value.year!=season_year:
            raise ValueError("conflicting program weekday or season")
        stamp=value.isoformat()
        if stamp in dates:raise ValueError("repeated program date")
        dates[stamp]=f"{int(hour):02d}:{minute}"
    return heading,components,"Teatro Petruzzelli",sorted(dates.items())
