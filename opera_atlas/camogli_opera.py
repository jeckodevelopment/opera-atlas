"""Official Camogli opera listings. Each ticket page describes one performance."""
from datetime import date
from html.parser import HTMLParser
import re
from urllib.parse import urljoin, urlsplit

INDEX = "https://www.teatrosocialecamogli.it/programma-stagione/"
SPAZIO_MUSICA = INDEX + "spazio-musica/"
VENUE = "Teatro Sociale di Camogli"
# Public opera tickets for the 2026 Spazio Musica season.
REVIEWED_ARCHIVE = frozenset(
    "https://www.teatrosocialecamogli.it/evento/giuseppe-verdi-opera-rigoletto"+suffix+"/"
    for suffix in ("", "-2", "-3")) | frozenset(
    "https://www.teatrosocialecamogli.it/evento/wolfgang-amadeus-mozart-opera-cosi-fan-tutte"+suffix+"/"
    for suffix in ("", "-2", "-3"))
MONTHS = dict(zip("gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre".split(), range(1, 13)))
CREDIT = re.compile(r'^(.+?)\s+Opera\s+[“"«](.+?)[”"»]\s*$', re.I)
DAY = re.compile(r'\b(\d{1,2})\s+(' + "|".join(MONTHS) + r')\s+(20\d{2})\s+Ora\s+([01]?\d|2[0-3]):([0-5]\d)\s+Categoria\s*(.*?)\s*Sede\s+Teatro Sociale di Camogli\b', re.I)

def eligible_detail(url):
    p = urlsplit(url)
    return (p.scheme == "https" and p.hostname == "www.teatrosocialecamogli.it"
            and p.port is None and not p.username and not p.password
            and not p.query and not p.fragment
            and bool(re.fullmatch(r"/evento/[a-z0-9-]+/", p.path)))

class Links(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.heading = None
        self.in_heading = False
        self.anchor = None
        self.links = []
    def handle_starttag(self, tag, attrs):
        if tag == "h1" and self.heading is None:
            self.in_heading = True
            self.heading = ""
        if tag == "a":
            self.anchor = [dict(attrs).get("href", ""), ""]
    def handle_data(self, data):
        if self.in_heading:
            self.heading += data
        if self.anchor is not None:
            self.anchor[1] += data
    def handle_endtag(self, tag):
        if tag == "h1":
            self.in_heading = False
        if tag == "a" and self.anchor is not None:
            self.links.append(self.anchor)
            self.anchor = None

def extract_index(html, *, url, min_links):
    if url not in (INDEX, SPAZIO_MUSICA):
        raise ValueError("unapproved Camogli index")
    parser = Links()
    parser.feed(html)
    if (parser.heading or "").strip() not in ("Stagione", "Spazio Musica"):
        raise ValueError("Camogli programme heading missing")
    # Mixed programmes may contain no operas. Only explicitly credited
    # opera cards become candidates; every detail must verify its venue.
    links = set()
    for href, label in parser.links:
        target = urljoin(url, href)
        label = " ".join(label.split())
        # Mixed seasons also publish plain titles. Discover those leads and
        # require independent opera credits and venue evidence on the detail.
        if (eligible_detail(target) and label
            and label.casefold() not in {"dettagli eventoscorpi di più", "scopri di più"}
            and not label.casefold().startswith("dettagli evento")
            and not re.search(r"(?i)\b(?:musical|concerto|capodanno|cabaret|laboratorio|bambini)\b", label)):
            links.add(target)
    # Official archived tickets verified individually on the theatre site.
    links.update(REVIEWED_ARCHIVE)
    return sorted(links)

def parse_detail(html, *, url, registry):
    if not eligible_detail(url):
        raise ValueError("unapproved Camogli event")
    parser = Links()
    parser.feed(html)
    match = CREDIT.fullmatch(" ".join((parser.heading or "").split()))
    from opera_atlas.national_detail_parser import clean
    from opera_atlas.credited_work import identity, composer_credit
    visible = clean(html)
    if match:
        title, composer = identity(match[2], match[1], registry)
    else:
        heading = " ".join((parser.heading or "").split())
        if not re.search(r"(?i)\b(?:opera lirica|opera in |dramma lirico|melodramma)\b", visible):
            raise ValueError("explicit opera classification missing")
        title, composer = identity(heading, composer_credit(visible, title=heading), registry)
    if re.search(r"(?i)\b(?:annullat[oa]|rinviat[oa]|cancellat[oa]|prova generale|scuole)\b", visible):
        raise ValueError("cancelled or restricted event")
    matches = list(DAY.finditer(visible))
    if len(matches) != 1:
        raise ValueError("unique Camogli date, time and venue missing")
    m = matches[0]
    day = date(int(m[3]), MONTHS[m[2].lower()], int(m[1])).isoformat()
    return title, composer, VENUE, day, f"{int(m[4]):02d}:{m[5]}"
