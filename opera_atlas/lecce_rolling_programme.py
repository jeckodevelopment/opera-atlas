"""Read source-credited Lecce programme blocks without guessing a venue.

The provincial announcement can cover both theatres. Explicit venue
headings/production-local venue credits are evidence; a venue mentioned
elsewhere in the article is not. The verified season year can qualify dates
without a year, but never supplies a missing month or start time.
"""
from datetime import date
import re
from html.parser import HTMLParser

from opera_atlas.credited_work import programme_credits, identity
from opera_atlas.national_detail_parser import MONTHS, clean

VENUES = {
    "Teatro Politeama Greco": re.compile(r"(?i)\bTeatro Politeama(?: Greco)?\b"),
    "Teatro Apollo": re.compile(r"(?i)\bTeatro Apollo\b"),
}
MONTH = "|".join(MONTHS)
DAYS = ("lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato", "domenica")
RX = re.compile(
    r"(?i)\b(?:(?P<weekday>"+"|".join(DAYS)+r")\s+)?"
    r"(?P<day>\d{1,2})(?:\s+(?P<month>"+MONTH+r"))?"
    r"(?:\s+(?P<year>20\d{2}))?\s*(?:[,–-]\s*)?\(?\s*"
    r"(?:alle\s+)?ore\s+(?P<hour>[01]?\d|2[0-3])"
    r"(?:[.:](?P<minute>[0-5]\d))?\b"
)
EXCLUDED = re.compile(
    r"(?i)\b(?:annullat[oaie]|rinviat[oaie]|cancellat[oaie]|"
    r"scuole|scolastic[oaie]|anteprim[ae]|riduzion[ei]|opera breve|musical|concerto)\b")
GENRE_PREFIX = re.compile(r"(?i)^(?:l[’']opera\s+(?:contemporanea\s+)?|opera lirica\s+)")


def _venues(text):
    return {name for name, pattern in VENUES.items() if pattern.search(text)}


class _Blocks(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.hidden = 0
        self.tag = None
        self.parts = []
        self.blocks = []
    def handle_starttag(self, tag, attrs):
        if tag in ("nav", "footer", "script", "style", "noscript"):
            self.hidden += 1
        if self.hidden:
            return
        if self.tag is None and tag in ("p", "h2", "h3", "h4", "li"):
            self.tag, self.parts = tag, []
        elif self.tag is not None:
            self.parts.append(self.get_starttag_text())
    def handle_endtag(self, tag):
        if tag in ("nav", "footer", "script", "style", "noscript"):
            self.hidden = max(0, self.hidden-1)
        if self.hidden or self.tag is None:
            return
        if tag == self.tag:
            self.blocks.append((self.tag, "".join(self.parts)))
            self.tag = None
        else:
            self.parts.append(f"</{tag}>")
    def handle_data(self, data):
        if self.tag is not None and not self.hidden:
            self.parts.append(data)
    def handle_entityref(self, name):
        self.handle_data(f"&{name};")
    def handle_charref(self, name):
        self.handle_data(f"&#{name};")


def _dates(text, year):
    # Exclude explicitly restricted preview clauses before reading dates.
    text = re.sub(r"\([^()]*\)", lambda m: "" if EXCLUDED.search(m[0]) else m[0], text)
    if EXCLUDED.search(text):
        return []
    matches = list(RX.finditer(text))
    months = {m["month"].lower() for m in matches if m["month"]}
    rows = []
    for m in matches:
        month = m["month"].lower() if m["month"] else (next(iter(months)) if len(months)==1 else None)
        if month is None or (not m["month"] and not m["weekday"]):
            continue
        if m["year"] and int(m["year"]) != year:
            raise ValueError("Lecce performance outside official season")
        dt = date(year, MONTHS[month], int(m["day"]))
        if m["weekday"] and dt.weekday() != DAYS.index(m["weekday"].lower()):
            raise ValueError("Lecce weekday/date contradiction")
        rows.append((dt.isoformat(), f'{int(m["hour"]):02d}:{m["minute"] or "00"}'))
    if len(set(rows)) != len(rows):
        raise ValueError("duplicate provincial recital")
    return rows


def parse_programme(html, *, year, registry):
    reader = _Blocks()
    reader.feed(html)
    heading_venue = None
    subscription_venue = None
    subscription_open = False
    results = []
    for tag, block in reader.blocks:
        plain=clean(block)
        # The observed provincial layout explicitly identifies the theatre
        # of the subscription programme in its introductory sentence.
        # This is not a general default: it authorizes only the bounded
        # opening/numbered subscription-programme paragraphs.
        subscription = re.search(r"(?i)\bopere in abbonamento\s*\(\s*(Teatro Politeama(?: Greco)?|Teatro Apollo)\b",plain)
        if subscription:
            found=_venues(subscription[1])
            if len(found)==1:
                subscription_venue=next(iter(found))
        if re.search(r"(?i)\bcampagna abbonamenti\b|\bfuori abbonamento\b",plain) and not subscription:
            subscription_open=False
        if subscription_venue and re.search(rf"(?i)\b(?:la )?stagione {year} si aprir",plain):
            subscription_open=True
        if tag in ("h2","h3","h4"):
            venues = _venues(clean(block))
            heading_venue = next(iter(venues)) if len(venues)==1 else None
            continue
        text, credits = programme_credits(block)
        for i, (title, composer, start, end) in enumerate(credits):
            # For prose, a date may precede the title (opening performance).
            # Only take that prefix for a unique work in the paragraph.
            begin = 0 if i==0 else start
            stop = credits[i+1][2] if i+1<len(credits) else len(text)
            scope = text[begin:stop]
            venues = _venues(scope)
            if len(venues)>1:
                continue
            venue = next(iter(venues)) if venues else heading_venue
            if (venue is None and subscription_open and subscription_venue
                    and re.search(r"(?i)\btitolo in cartellone\b|\bper la \w+ serata\b",plain)):
                venue=subscription_venue
            if venue is None:
                continue
            # Explicit conflicting scope is never resolved by assumption.
            if heading_venue and venues and venue!=heading_venue:
                continue
            title = GENRE_PREFIX.sub("", title).strip()
            title, composer = identity(title, composer, registry)
            for day, clock in _dates(scope, year):
                results.append((title, composer, venue, day, clock))
    return sorted(set(results))
