"""Venue-specific discovery from institutional calendars in Arezzo and Matera.

The calendars are mixed. A link is only admitted after its event page
establishes the physical venue, opera credit and a single timed performance.
"""
from datetime import datetime
from html import unescape
import re
from urllib.parse import urlsplit, urljoin
from zoneinfo import ZoneInfo
from opera_atlas.arezzo_luni_rolling import StructuredEvents, events
from opera_atlas.credited_work import composer_credit, identity

from opera_atlas import padova_castello_festival as castello

SOURCES = {
    castello.KEY: (castello.INDEX, castello.VENUE, castello.CITY),
    "arezzo-camu-rolling-opera": (
        "https://www.fondazioneguidodarezzo.com/luogo/casa-della-musica/",
        "Casa della Musica", "Arezzo"),
    "matera-guerrieri-rolling-opera": (
        "https://www.basilicataturistica.it/luoghi/cineteatro-comunale-g-guerrieri/",
        "Cineteatro Comunale Gerardo Guerrieri", "Matera"),
}
VENUE_NAMES = {
    "arezzo-camu-rolling-opera": {"casa della musica", "camu - casa della musica"},
    "matera-guerrieri-rolling-opera": {
        "cineteatro comunale g. guerrieri", "cineteatro comunale gerardo guerrieri",
        "cineteatro gerardo guerrieri", "teatro guerrieri"},
}

# Independent first-party calendar, linked from the theatre's own homepage.
GUERRIERI_ORIGIN = "https://cineteatroguerrieri.it/"
GUERRIERI_CALENDAR = GUERRIERI_ORIGIN + "?page_id=763"
GUERRIERI_KEY = "matera-guerrieri-rolling-opera"

def guerrieri_detail_url(url):
    p = urlsplit(url)
    return (p.scheme == "https" and p.netloc == "cineteatroguerrieri.it"
            and not p.fragment and
            ((p.path == "/" and bool(re.fullmatch(r"p=[1-9]\d*", p.query)))
             or (not p.query and bool(re.fullmatch(r"/eventi?/[a-z0-9-]+/", p.path)))))

def guerrieri_calendar_links(html, url):
    if url != GUERRIERI_CALENDAR:
        raise ValueError("unapproved Guerrieri calendar")
    visible = " ".join(re.sub(r"<[^>]*>", " ", unescape(html)).split()).casefold()
    if ("eventi teatrali in programmazione" not in visible
            or "piazza vittorio veneto 23" not in visible):
        raise ValueError("Guerrieri official calendar structure missing")
    parser = StructuredEvents()
    parser.feed(html)
    links = {urljoin(url, link) for link in parser.links}
    for doc in parser.documents:
        links.update(e.get("url", "") for e in events(doc))
    # A readable, identified calendar may have no linked productions yet.
    # This certifies the page scan only, never completeness of a season.
    return sorted(link for link in links if guerrieri_detail_url(link))

class NotOpera(ValueError):
    """A valid mixed-calendar event lacks the evidence required for opera."""

def eligible_detail(key, url):
    if key == castello.KEY:
        return castello.eligible(url)
    if key == GUERRIERI_KEY and guerrieri_detail_url(url):
        return True
    if key not in SOURCES:
        return False
    p = urlsplit(url)
    if (p.scheme != "https" or p.hostname != urlsplit(SOURCES[key][0]).hostname
            or p.username or p.password or p.port is not None or p.query or p.fragment):
        return False
    pattern = (r"/evento/[a-z0-9-]+/(?:20\d\d-\d\d-\d\d/)?"
               if key.startswith("arezzo-") else r"/eventi-in-basilicata/[a-z0-9-]+/")
    return bool(re.fullmatch(pattern, p.path))

def extract_index(html, *, key, url, min_links=1):
    if key == castello.KEY:
        return castello.extract_index(html,url)
    if key not in SOURCES or url != SOURCES[key][0]:
        raise ValueError("unapproved venue index")
    if key.startswith("arezzo-"):
        if ('tribe-events-calendar-list' not in html or
                '<title>Casa della Musica' not in html):
            raise ValueError("Casa della Musica calendar structure missing")
    elif ('Cineteatro Comunale G. Guerrieri' not in html or
          'Prossimi eventi' not in html):
        raise ValueError("Guerrieri venue calendar structure missing")
    parser = StructuredEvents()
    parser.feed(html)
    links = {urljoin(url, link) for link in parser.links}
    for doc in parser.documents:
        for event in events(doc):
            links.add(event.get("url", ""))
    return sorted(link for link in links if eligible_detail(key, link))

def parse_detail(html, *, key, url, registry=None):
    if key == castello.KEY:
        try:return castello.parse_detail(html,url,registry)
        except castello.NotOpera as exc:raise NotOpera(str(exc)) from exc
    if not eligible_detail(key, url):
        raise ValueError("unapproved event URL")
    parser = StructuredEvents()
    parser.feed(html)
    matches = [e for doc in parser.documents for e in events(doc)
               if e.get("url") == url]
    if len(matches) != 1:
        raise ValueError("unique event metadata missing")
    event = matches[0]
    loc = event.get("location") or {}
    name = str(loc.get("name", "")).strip().casefold() if isinstance(loc, dict) else ""
    if name not in VENUE_NAMES[key]:
        raise NotOpera("different physical venue")
    desc = re.sub(r"<[^>]*>", " ", unescape(unescape(str(event.get("description", "")))))
    title = unescape(str(event.get("name", ""))).strip()
    if ("cancel" in str(event.get("eventStatus", "")).lower()
            or re.search(r"(?i)\b(?:annullat[oa]|rinviat[oa]|riduzione|scuole|"
                         r"school|studenti|famiglie|laboratorio|concerto|recital|balletto)\b",
                         title + " " + desc)):
        raise NotOpera("excluded event category")
    if not re.search(r"(?i)\b(?:opera(?: lirica)?|intermezzo buffo|dramma giocoso|melodramma)\b",
                     title + " " + desc):
        raise NotOpera("opera classification missing")
    try:
        composer = composer_credit(desc, title=title)
        title, composer = identity(title, composer, registry)
    except ValueError as exc:
        raise NotOpera("explicit work credit missing") from exc
    stamp = str(event.get("startDate", ""))
    try:
        dt = datetime.fromisoformat(stamp)
        if dt.tzinfo is None:
            raise ValueError("local showtime needs explicit timezone")
        dt = dt.astimezone(ZoneInfo("Europe/Rome"))
        if str(event.get("endDate", stamp))[:10] != stamp[:10]:
            raise ValueError("date range is not a single performance")
    except ValueError as exc:
        raise NotOpera("single timed performance missing") from exc
    return title, composer, SOURCES[key][1], dt.date().isoformat(), dt.strftime("%H:%M")
