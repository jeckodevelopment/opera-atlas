"""Official rolling calendars for individual Italian venues.

Index links are leads only. Each detail must independently establish the
work, music credit, venue and a dated public performance.
"""
from datetime import date
from html.parser import HTMLParser
import re
from urllib.parse import urljoin, urlsplit

from opera_atlas.national_detail_parser import MONTHS, clean
from opera_atlas.credited_work import identity

from opera_atlas import voghera_opera as voghera

SOURCES = {
    voghera.KEY: (voghera.INDEX, "Voghera", voghera.VENUE, r"/evento/[a-z0-9-]+/"),
    "pordenone-verdi-rolling": (
        "https://teatroverdipordenone.it/la-stagione/lirica/",
        "Pordenone", "Teatro comunale Giuseppe Verdi", r"/spettacolo/[a-z0-9-]+/"),
    "udine-nuovo-rolling": (
        "https://www.teatroudine.it/calendario/opera-operetta-danza/",
        "Udine", "Teatro Nuovo Giovanni da Udine",
        r"/evento/[a-z0-9-]+/20\d{2}-\d{2}-\d{2}/"),
    "taranto-opera-rolling": (
        "https://www.tarantoperafestival.it/",
        "Taranto", "Teatro Orfeo", r"/[a-z0-9-]+/"),
    "pinerolo-incontro-rolling": (
        "https://teatro.arteinvitapinerolo.it/calendario/",
        "Pinerolo", "Teatro Incontro", r"/eventi/20\d{2}-\d{2}-\d{2}-[a-z0-9-]+"),
    "fidenza-magnani-rolling-opera": (
        "https://visitfidenza.it/events/category/teatro/opera/",
        "Fidenza", "Teatro Girolamo Magnani", r"/event/[a-z0-9-]+/"),
}
MONTH = "(?:" + "|".join(MONTHS) + ")"
DAY = re.compile(r"(?i)\b(\d{1,2})\s+(" + MONTH + r")\s+(20\d{2})\s*"
                 r"(?:[·,–-]\s*)?ore\s+([01]?\d|2[0-3])[.:]([0-5]\d)\b")
CANCEL = re.compile(r"(?i)\b(?:annullat[oaie]|rinviat[oaie]|cancellat[oaie])\b|\b(?:evento|spettacolo|recita)\s+sospes[oa]\b")

class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.skip = 0
        self.links = []
        self.anchor = None
        self.anchor_text = []
        self.labels = []
        self.heading = None
        self.in_heading = False
    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "nav", "footer", "noscript"):
            self.skip += 1
        if self.skip:
            return
        if tag == "a":
            href = dict(attrs).get("href")
            if href:
                self.anchor = href
                self.anchor_text = []
        if tag == "h1" and self.heading is None:
            self.heading = ""
            self.in_heading = True
    def handle_data(self, data):
        if not self.skip and self.in_heading:
            self.heading += data
        if not self.skip and self.anchor:
            self.anchor_text.append(data)
    def handle_endtag(self, tag):
        if self.skip:
            if tag in ("script", "style", "nav", "footer", "noscript"):
                self.skip -= 1
            return
        if tag == "a" and self.anchor:
            self.links.append(self.anchor)
            self.labels.append(" ".join(self.anchor_text))
            self.anchor = None
        if tag == "h1":
            self.in_heading = False

def eligible_detail(key, url):
    index, _, _, pattern = SOURCES[key]
    p, origin = urlsplit(url), urlsplit(index)
    return bool(p.scheme == "https" and p.hostname == origin.hostname
                and p.port is None and not p.username and not p.password
                and not p.query and not p.fragment and re.fullmatch(pattern, p.path))

def extract_index(html, *, key, url, min_links):
    if key == voghera.KEY:
        links, next_page, _ = voghera.read_page(html,url)
        if next_page is not None: raise ValueError("Voghera calendar require pagination")
        return links
    if url != SOURCES[key][0]:
        raise ValueError("unapproved official venue calendar")
    page = Page()
    page.feed(html)
    links = set()
    for href, label in zip(page.links, page.labels):
        target = urljoin(url, href)
        if key == "pinerolo-incontro-rolling" and not re.search(
                r"Mettiamoci all['’]Opera", label, re.I):
            continue
        if eligible_detail(key, target):
            # Taranto's site also has cast biographies and administrative pages.
            if key == "taranto-opera-rolling":
                slug = urlsplit(target).path.strip("/")
                if ("cast" in slug or slug in {
                        "chi-siamo", "prenota-ora", "blog", "nuova-stagione",
                        "beethoven-200", "bandi-e-audizioni",
                        "concorso-lirico-internazionale-tof-singing-competition",
                        "international-music-competition-domenico-savino",
                        "amministrazione-trasparente"}):
                    continue
            links.add(target)
    if len(links) < min_links:
        raise ValueError("official venue calendar has no eligible links")
    return sorted(links)

def _days(matches):
    result = set()
    for d, m, y, h, minute in matches:
        day = date(int(y), MONTHS[m.casefold()], int(d)).isoformat()
        result.add((day, f"{int(h):02d}:{minute}"))
    return sorted(result)

def parse_detail(html, *, key, url, registry):
    if key == voghera.KEY: return voghera.parse_detail(html,url,registry)
    if not eligible_detail(key, url):
        raise ValueError("unapproved venue event")
    page = Page()
    page.feed(html)
    heading = " ".join((page.heading or "").split()).strip()
    text = clean(html)
    city, venue = SOURCES[key][1:3]
    if key == "udine-nuovo-rolling":
        match = re.search(r"\bOpera\s+(.+?)\s+musica di\s+(.+?)\s+libretto", text, re.I)
        if not match or not re.search(r"\bLuogo\s+" + re.escape(venue), text, re.I):
            raise ValueError("Udine official opera credit or venue missing")
        heading, credit = match.groups()
        before = text[:match.start()]
        header = re.search(re.escape(heading) + r"\s+(.+?)\s*$", before, re.I)
        if not header:
            raise ValueError("Udine event schedule missing")
        schedule = [(d,t) for d,t in _days(DAY.findall(header[1])) if t >= "14:00"]
    elif key == "pordenone-verdi-rolling":
        matches = re.findall(r"Acquista il tuo biglietto\s+\w+\s+(\d{1,2}\s+" +
                             MONTH + r"\s+20\d{2}\s+Ore\s+\d{1,2}:\d{2})", text, re.I)
        credit_match = re.search(re.escape(heading) + r"\s+di\s+(.+?)\s+"
                                r"(?:maestro concertatore|direttore|regia)\b", text, re.I)
        if not matches or not credit_match or "Sala Grande" not in text:
            raise ValueError("Pordenone public schedule or credit missing")
        schedule = _days([d for m in matches for d in DAY.findall(m)])
        credit = credit_match[1].strip()
    elif key == "taranto-opera-rolling":
        heading = re.split(r" a Taranto\b|:", heading, maxsplit=1, flags=re.I)[0].strip()
        match = re.search(r"(?i)(?:rappresentazioni|rappresentazione):\s*(.*?)"
                          r"\bTeatro Orfeo\s*[–-]\s*Taranto", text)
        if not match:
            raise ValueError("Taranto opera schedule missing")
        schedule, credit = _days(DAY.findall(match[1])), None
    elif key == "pinerolo-incontro-rolling":
        match = re.search(r"\bData\s*(\d{1,2}\s+" + MONTH +
                          r"\s+20\d{2})\s*Orario\s*Ore\s*(\d{1,2}:[0-5]\d)"
                          r"\s*Luogo\s*Teatro Incontro", text, re.I)
        if not match or "Mettiamoci all’Opera" not in text:
            raise ValueError("Pinerolo official public schedule missing")
        schedule, credit = _days(DAY.findall(match[1] + " ore " + match[2])), None
    else:
        heading = re.split(r"\s+al Teatro", heading, maxsplit=1, flags=re.I)[0].strip('“”"')
        match = re.search(r"(?i)\b(\d{1,2}\s+" + MONTH +
                          r"\s+20\d{2}\s+Ore\s+\d{1,2}[.:]\d{2})"
                          r"\s*[–-]\s*Teatro Girolamo Magnani", text)
        if not match:
            raise ValueError("Fidenza public schedule missing")
        schedule, credit = _days(DAY.findall(match[1])), None
    primary = text.split("TI POTREBBE INTERESSARE")[0]
    if CANCEL.search(primary) or not schedule or not heading:
        raise ValueError("cancelled or unverified public schedule")
    if key == "pinerolo-incontro-rolling" and not credit:
        # A double bill is a single ticket only when each component is
        # independently credited in the official description.
        from scripts.publish_catalog_v2 import normalized
        works = (list(registry.get("works", {}).values()) +
                 list(registry.get("reserved_works", {}).values()))
        if not any(normalized(w["title"]) == normalized(heading) for w in works):
            parts = re.split(r"\s+e\s+", heading, flags=re.I)
            if 2 <= len(parts) <= 12:
                components = []
                for part in parts:
                    matches = {(w["title"], w["composer"]) for w in works
                               if normalized(w["title"]) == normalized(part)
                               and re.search(re.escape(part) + r"\s+di\s+" +
                                             re.escape(w["composer"].split()[-1]) + r"\b", primary, re.I)}
                    if len(matches) != 1:
                        break
                    components.append(matches.pop())
                if len(components) == len(parts):
                    return [{"event_title": t, "composer": c, "venue": venue,
                             "date": day, "starts_at": clock}
                            for day, clock in schedule for t, c in components]
    if credit:
        matches = {w["composer"] for w in registry.get("works", {}).values()
                   if credit.casefold().startswith(w["composer"].casefold())}
        if len(matches) == 1:
            credit = matches.pop()
    else:
        matches = {w["composer"] for w in registry.get("works", {}).values()
                   if w["title"].casefold().replace("’", "'") == heading.casefold().replace("’", "'")
                   and re.search(r"\bdi\s+" +
                       re.escape(w["composer"].split()[-1]) + r"\b", primary, re.I)}
        if not matches and key in ("pinerolo-incontro-rolling","taranto-opera-rolling"):
            # A new commissioning or visiting production is not constrained
            # to the registry's past titles. Require an explicit full opera
            # genre and a full composer credit attached to this exact title.
            from opera_atlas.credited_work import name_after
            if (re.search(r"(?i)\b(?:opera lirica|opera in \w+ atti|melodramma|dramma lirico)\b",primary)
                    and not re.search(r"(?i)\b(?:riduzion[ei]|opera breve|concert[oi]|scuole)\b",primary)):
                credits=set()
                for label in re.finditer(re.escape(heading)+r"\s+(?:(?i:musica)\s+)?(?i:di)\s+",primary,re.I):
                    try:
                        credits.add(name_after(re.split(r"(?i)\b(?:rappresentazioni|rappresentazione|data|orario|luogo)\b",primary[label.end():],maxsplit=1)[0],0))
                    except ValueError:
                        continue
                matches=credits
        if not matches and key == "fidenza-magnani-rolling-opera":
            from opera_atlas.credited_work import composer_credit
            try:
                matches = {composer_credit(primary, title=heading)}
            except ValueError:
                pass
        if not matches and key == "fidenza-magnani-rolling-opera":
            # The municipality's opera-only entry may omit the composer.
            # Accept a unique canonical title only with independently reviewed
            # first-party evidence for this exact historical page.
            import json
            from pathlib import Path
            reviewed = json.loads((Path(__file__).resolve().parents[1] /
                                   "data/reviewed-fidenza-rovereto-csa.json").read_text())
            matches = {r["composer"] for r in reviewed["productions"]
                       if r["source_url"] == url and
                       r["title"].casefold() == heading.casefold()}
        if len(matches) != 1:
            raise ValueError("official composer credit missing or ambiguous")
        credit = matches.pop()
    title, composer = identity(heading, credit, registry)
    return [{"event_title": title, "composer": composer, "venue": venue,
             "date": day, "starts_at": clock} for day, clock in schedule]
