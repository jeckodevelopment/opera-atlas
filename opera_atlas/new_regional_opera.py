"""Rolling, title-independent readers for three regional opera programmes.

Index links are candidates only. Each detail must establish its venue, genre,
credit and date. No titles or future seasons are maintained in this module.
"""
from datetime import date
from html.parser import HTMLParser
import re
from urllib.parse import urljoin, urlsplit

from opera_atlas.national_detail_parser import clean

SOURCES = {
    "fidenza-magnani-rolling-opera": (
        "https://visitfidenza.it/events/category/teatro/opera/", "Fidenza",
        ("Teatro Girolamo Magnani",)),
    "rovereto-zandonai-rolling-opera": (
        "https://www.euritmus.com/progetto-opera/", "Rovereto",
        ("Teatro Zandonai",)),
    "rovereto-rosmini-rolling-opera": (
        "https://www.euritmus.com/progetto-opera/", "Rovereto", ("Teatro Rosmini",)),
    "csa-music-rolling-opera": (
        "https://visitcittasantangelo.it/eventi/", "Città Sant’Angelo",
        ("Teatro Comunale",)),
}


class Links(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links = []
    def handle_starttag(self, tag, attrs):
        if tag == "a":
            href = dict(attrs).get("href")
            if href:
                self.links.append(href)


def eligible_detail(key, url):
    if key not in SOURCES:
        return False
    u, base = urlsplit(url), urlsplit(SOURCES[key][0])
    if (u.scheme != "https" or u.netloc != base.netloc or u.query or u.fragment):
        return False
    pattern = {
        "fidenza-magnani-rolling-opera": r"/event/[a-z0-9-]+/",
        "rovereto-zandonai-rolling-opera": r"/(?:pro[0-9]{2}_[a-z0-9_]+|[0-9]+(?:-[0-9]+)?)/",
        "rovereto-rosmini-rolling-opera": r"/(?:pro[0-9]{2}_[a-z0-9_]+|[0-9]+(?:-[0-9]+)?)/",
        "csa-music-rolling-opera": r"/evento/citta-santangelo-music-festival-20[0-9]{2}-20[0-9]{2}(?:-(?:[2-9]|[1-9][0-9]+))?/",
    }[key]
    return bool(re.fullmatch(pattern, u.path))


def extract_index(key, html, *, url, min_links=1):
    if key not in SOURCES or url != SOURCES[key][0]:
        raise ValueError("unapproved regional index")
    reader = Links()
    reader.feed(html)
    links = sorted({target for href in reader.links
                    if eligible_detail(key, target := urljoin(url, href))})
    if key.startswith("rovereto-"):
        # Euritmus links its season overview from the project page as well.
        # It is not a dated production and must never enter the review queue.
        links = [u for u in links if urlsplit(u).path != "/2454-2/"]
        links = [u for u in links if not urlsplit(u).path.startswith("/pro")
                 or int(urlsplit(u).path[4:6]) >= date.today().year % 100 - 1]
    if len(links) < min_links:
        raise ValueError("regional programme links unavailable")
    return links


MONTHS = dict(zip(
    "gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre".split(),
    range(1, 13)))
MONTH = "(?:" + "|".join(MONTHS) + ")"
DAY = r"(?:lunedì|martedì|mercoledì|giovedì|venerdì|sabato|domenica)"
CLOCK = r"([01]?\d|2[0-3])[:.,]([0-5]\d)"


class Paragraphs(HTMLParser):
    """Preserve line boundaries in programme cards."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.paragraphs = []
        self.current = None
    def handle_starttag(self, tag, attrs):
        if tag == "p":
            self.current = [""]
        elif tag == "br" and self.current is not None:
            self.current.append("")
    def handle_data(self, text):
        if self.current is not None:
            self.current[-1] += text
    def handle_endtag(self, tag):
        if tag == "p" and self.current is not None:
            self.paragraphs.append([" ".join(x.split()) for x in self.current if x.strip()])
            self.current = None


def stamp(day, month, year, hour, minute):
    return date(int(year), MONTHS[month.casefold()], int(day)).isoformat(), f"{int(hour):02}:{minute}"


def parse_csa(html):
    text = clean(html)
    season = re.search(r"Stagione\s+(20\d\d)\s*/\s*(20\d\d)", text, re.I)
    if not season or int(season[2]) != int(season[1]) + 1:
        raise ValueError("missing CSA season")
    parser = Paragraphs()
    parser.feed(html)
    rows = []
    slot = re.compile(r"(?i)" + DAY + r"\s+(\d{1,2})\s+(" + MONTH + r")\s*//\s*" + CLOCK)
    for lines in parser.paragraphs:
        if "Opera lirica" not in lines or "Al Teatro Comunale" not in lines:
            continue
        i = lines.index("Opera lirica")
        if i < 2 or i + 2 >= len(lines) or lines[i-1] != "Al Teatro Comunale":
            continue
        title, composer = lines[i+1:i+3]
        if not title or not composer or re.search(r"(?i)scuol|famigl|anteprima|balletto", " ".join(lines)):
            continue
        matches = list(slot.finditer(" ".join(lines[:i-1])))
        for m in matches:
            # The programme is printed in chronological order across the
            # named autumn-to-spring season. Require the initial dated
            # event's full year as an independent season anchor.
            anchor = re.search(r"\b\d{1,2}\s+dicembre\s*\(" + season[1] + r"\)", text, re.I)
            # Some tourism cards carry the year in their event metadata.
            # The first full ISO date anchors the printed season.
            year = season[1] if MONTHS[m[2].casefold()] >= 9 else season[2]
            day, clock = stamp(m[1], m[2], year, m[3], m[4])
            # Individual WordPress event pages carry their own ISO start
            # date instead of the December season-opening event metadata.
            # Accept that date only when it corroborates the printed slot.
            if (not anchor and not re.search(r"\b" + season[1] + r"-12-\d\d\b", html)
                    and not re.search(r"(?:title|content|datetime)=[\x22']" +
                                      re.escape(day) + r"(?:[\x22']|T)", html)):
                raise ValueError("unanchored CSA season dates")
            rows.append((title, composer, "Teatro Comunale", day, clock))
    return sorted(set(rows))


def parse_rovereto(html):
    text = clean(html)
    # Euritmus labels each dated card with its actual venue and an explicit
    # title/composer followed by the genre. Concerts and guides cannot match.
    venues = r"Teatro (?:Zandonai|Rosmini) di Rovereto"
    rows = []
    slots = list(re.finditer(r"(?i)" + DAY + r"\s+(\d{1,2})\s+(" + MONTH +
                              r")\s+(20\d\d)\s+ore\s+" + CLOCK, text))
    for i, m in enumerate(slots):
        block = text[m.end():slots[i+1].start() if i+1 < len(slots) else len(text)]
        prefix = text[max(0, m.start()-45):m.start()]
        if re.search(r"(?i)(?:per le scuole|anteprima|prova aperta)\s*$", prefix):
            continue
        block = re.split(r"(?i)\bINGRESSO\b", block, maxsplit=1)[0]
        venue = re.match(r"(?i)\s*(" + venues + r")\s+(.+)", block)
        if not venue or re.search(r"(?i)scuol|famigl|anteprima|prova aperta", block[:350]):
            continue
        body = venue[2]
        # Two layouts: TITLE di COMPOSER Opera in ... or
        # TITLE Opera buffa ... musica di COMPOSER.
        direct = re.match(r"(?i)(.{2,140})\s+di\s+([A-Za-zÀ-ÿ’' .-]{4,90}?)"
                          r"\s+Opera\s+in\s+", body)
        if direct:
            title, composer = direct[1].strip(), direct[2].strip()
        else:
            title_match = re.match(r"(?i)(.{2,140}?)\s+(?:Opera\s+(?:buffa|seria|lirica|in\s+\w+)|"
                                   r"Dramma\s+(?:lirico|giocoso|per musica))\b", body)
            credit = re.search(r"(?i)\bmusica\s+di\s+([A-Za-zÀ-ÿ’' .-]{4,90}?)"
                               r"(?=\s*$|\s+Biglietti\b)", body)
            if not title_match or not credit:
                continue
            title, composer = title_match[1].strip(), credit[1].strip()
        day, clock = stamp(m[1], m[2], m[3], m[4], m[5])
        rows.append((title, composer, venue[1].split(" di Rovereto")[0], day, clock))
    return sorted(set(rows))


def csa_is_public_opera(html):
    """Distinguish explicitly non-operatic cards from an unverified programme."""
    rows = parse_csa(html)
    if rows:
        return True
    parser = Paragraphs()
    parser.feed(html)
    labels = {line.casefold() for paragraph in parser.paragraphs for line in paragraph}
    if labels.intersection({"concerto sinfonico", "concerto da camera",
                            "opera in forma di concerto", "teatro musicale",
                            "conversazioni musicali"}):
        return False
    raise ValueError("CSA event genre or public venue unverified")


def select_csa_programmes(pages):
    """Several ticket entries repeat the same season text. Keep unique coverage."""
    programmes = []
    for url, html in pages:
        if csa_is_public_opera(html):
            programmes.append((url, set(parse_csa(html))))
    covered, selected = set(), []
    for url, rows in sorted(programmes, key=lambda p: (-len(p[1]), len(p[0]), p[0])):
        if rows - covered:
            selected.append(url)
            covered.update(rows)
    return sorted(selected)


def rovereto_composite(html):
    """Read explicit composer/title groups of a single dated double bill."""
    parser = Paragraphs()
    parser.feed(html)
    lines = [" ".join(p) for p in parser.paragraphs if p]
    slot = re.search(r"(?i)Rovereto,\s*Teatro (Zandonai|Rosmini),\s*" + DAY +
                     r"\s+(\d{1,2})\s+(" + MONTH + r")\s+(20\d\d),?\s*ore\s+" + CLOCK, clean(html))
    if not slot or not any(x.casefold() == "dittico" for x in lines):
        return None
    groups = []
    for i, line in enumerate(lines[:-2]):
        if re.match(r"(?i)^libretto di\s+", lines[i+2]):
            composer, title = line.strip(), lines[i+1].strip()
            if (not re.fullmatch(r"[A-Za-zÀ-ÿ’' .-]{4,90}", composer)
                or not re.fullmatch(r"[A-Za-zÀ-ÿ’' .-]{2,140}", title)):
                return None
            groups.append((title, composer))
    if not 2 <= len(groups) <= 8 or len(set(groups)) != len(groups):
        return None
    day, clock = stamp(slot[2], slot[3], slot[4], slot[5], slot[6])
    venue = "Teatro " + slot[1].capitalize()
    return [(title, composer, venue, day, clock) for title, composer in groups]


def parse_fidenza(html, registry):
    if "tribe_events_cat-opera" not in html:
        raise ValueError("missing Fidenza opera category")
    from scripts.collect_candidate_details import FirstHeading
    heading = FirstHeading()
    heading.feed(html)
    match = re.fullmatch(r'[“"«](.+?)[”"»]\s+al Teatro Magnani di Fidenza', heading.first or "", re.I)
    if not match:
        raise ValueError("missing Fidenza work heading")
    title = match[1].strip()
    # A verified first-party full credit is sufficient to enter identity
    # research, even for an unregistered title. Retain the prior canonical
    # fallback for the theatre's already reviewed title-only tickets.
    from opera_atlas.credited_work import composer_credit,identity
    text=clean(html)
    if re.search(r"(?i)\bmusica\s+di\s+",text):
        credit_text=re.split(r"(?i)\b"+DAY+r"\s+\d{1,2}\s+"+MONTH,text,maxsplit=1)[0]
        composer=composer_credit(credit_text,title=title)
        title,composer=identity(title,composer,registry)
    else:
        norm=lambda s: " ".join(s.casefold().replace("’","'").split())
        works=[w for w in registry.get("works",{}).values() if norm(w["title"])==norm(title)]
        if len(works)!=1:
            raise ValueError("Fidenza composer requires independent verification")
        title,composer=works[0]["title"],works[0]["composer"]
    rx = re.compile(r"(?i)" + DAY + r"\s+(\d{1,2})\s+(" + MONTH +
                    r")\s+(20\d\d)\s+Ore\s+" + CLOCK +
                    r"\s*[-–]\s*Teatro Girolamo Magnani di Fidenza\b")
    matches = list(rx.finditer(text))
    if len(matches) != 1:
        raise ValueError("missing or ambiguous Fidenza public date")
    m = matches[0]
    day, clock = stamp(m[1], m[2], m[3], m[4], m[5])
    return [(title,composer,"Teatro Girolamo Magnani",day,clock)]


def parse_detail(key, url, html, registry):
    if not eligible_detail(key, url):
        raise ValueError("unapproved regional detail")
    if key == "fidenza-magnani-rolling-opera":
        rows = parse_fidenza(html, registry)
    elif key.startswith("rovereto-"):
        rows = [r for r in (rovereto_composite(html) or parse_rovereto(html)) if r[2] in SOURCES[key][2]]
    else:
        rows = parse_csa(html)
    if not rows or any(row[2] not in SOURCES[key][2] for row in rows):
        raise ValueError("no verified public regional opera performances")
    return rows

# First-party calendars remain independently readable when Euritmus is down.
# Their scope is the published homepage, not the complete season archive.
ROVERETO_CALENDARS = {
    "rovereto-rosmini-rolling-opera": (
        "https://www.teatrorosminirovereto.it/", "teatrorosminirovereto.it"),
    "rovereto-zandonai-rolling-opera": (
        "https://www.teatro-zandonai.it/", "teatro-zandonai.it"),
}

def rovereto_homepage(html, *, key, url):
    if key not in ROVERETO_CALENDARS or url != ROVERETO_CALENDARS[key][0]:
        raise ValueError("unapproved Rovereto calendar")
    body = clean(html).casefold()
    if "rosmini" in key:
        season=re.search(r"\beventi\s+(20\d{2})/(\d{2})\b",body)
        if (not season or int(season[1])<2026 or int(season[2])!=(int(season[1])+1)%100
                or not all(x in body for x in ("prossimi eventi","via paganini 14","rovereto"))):
            raise ValueError("Rosmini official calendar unverified")
    else:
        if not all(x in body for x in ("programmazione", "teatro zandonai",
                                        "corso bettini", "rovereto")):
            raise ValueError("Zandonai official calendar unverified")
        if not re.search(r"\b\d{1,2}\s+" + MONTH + r"\s+20\d{2}\b", body):
            raise ValueError("Zandonai dated calendar unverified")
    reader = Links()
    reader.feed(html)
    # Only the existing approved Euritmus event URLs can enter discovery.
    # Generic agency links and the season overview are excluded.
    return sorted({target for href in reader.links
                   if eligible_detail(key, target := urljoin(url, href))
                   and urlsplit(target).path != "/2454-2/"})
