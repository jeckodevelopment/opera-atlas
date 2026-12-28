"""Future Teatro Verdi Salerno productions, independent of 2026 work allowlist.

Important: the municipal source labels some *ballets* as Opera, including
La vie en rose / Bolero. The card taxonomy is not authoritative; a dated
production enters Atlas only when the first-party event's own synopsis
explicitly identifies an opera/operetta and credits its composer.
"""
from __future__ import annotations

from datetime import date
from html.parser import HTMLParser
import re
from urllib.parse import urljoin, urlsplit

from opera_atlas.national_detail_parser import MONTHS, clean
from opera_atlas.salerno_opera_parser import WEEKDAYS, VENUE

HOST = "cultura.comune.salerno.it"
INDEX = f"https://{HOST}/eventi/?filtro_cat=opera"
ARCHIVE = f"https://{HOST}/categoria-evento/rassegne/stagione-lirica-teatro-verdi/"
EVENT = re.compile(r"/eventi/([a-z0-9-]+)/?")
SLUG_YEAR = re.compile(r"-(20\d{2})$")
RECITE = re.compile(
    r"(?i)\b(luned[iì]|marted[iì]|mercoled[iì]|gioved[iì]|"
    r"venerd[iì]|sabato|domenica)\s+(\d{1,2})\s+"
    r"(gennaio|febbraio|marzo|aprile|maggio|giugno|luglio|agosto|"
    r"settembre|ottobre|novembre|dicembre),?\s+ore\s+"
    r"(2[0-3]|1\d|0?\d)[:.]([0-5]\d)\b"
)
DECLARED = re.compile(
    r"(?i)\b(?:luned[iì]|marted[iì]|mercoled[iì]|gioved[iì]|"
    r"venerd[iì]|sabato|domenica)\s+\d{1,2}\s+"
    r"(?:gennaio|febbraio|marzo|aprile|maggio|giugno|luglio|agosto|"
    r"settembre|ottobre|novembre|dicembre)\b"
)
OPERA = re.compile(r"(?i)\b(?:opera|operetta|melodramma|dramma lirico)\b")
NONOPERA = re.compile(
    r"(?i)\b(?:balletto|coreograf[iaie]|danza|musical|concerto|"
    r"pop|crossover|musica d.artista)\b"
)
CANCEL = re.compile(r"(?i)\b(?:annullat[oaie]|rinviat[oaie]|cancellat[oaie])\b")


class FutureSalernoSeasonNotYetVerified(ValueError):
    """Exact official season year is earlier than all eligible rolling dates."""



def eligible_detail(url: str) -> bool:
    p = urlsplit(url)
    m = EVENT.fullmatch(p.path)
    return bool(p.scheme == "https" and p.hostname == HOST and m
                and (not (year := SLUG_YEAR.search(m[1])) or 2027 <= int(year[1]) <= 2099)
                and not p.query and not p.fragment
                and not p.username and not p.password and p.port is None)


class _OfficialCards(HTMLParser):
    """The municipal event archive uses article.guten-post and title links."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.card = None
        self.in_title = False
        self.cards = []

    def handle_starttag(self, tag, attrs):
        attr = dict(attrs)
        classes = attr.get("class", "").split()
        if tag == "article" and "type-evento" in classes:
            self.card = {"href": None, "text": []}
        if self.card is not None and tag == "h3" and "guten-post-title" in classes:
            self.in_title = True
        if self.card is not None and self.in_title and tag == "a":
            self.card["href"] = attr.get("href")

    def handle_data(self, data):
        if self.card is not None:
            self.card["text"].append(data)

    def handle_endtag(self, tag):
        if tag == "h3":
            self.in_title = False
        if tag == "article" and self.card is not None:
            self.cards.append(self.card)
            self.card = None


def extract_index(html: str, *, url: str, min_links: int) -> list[str]:
    if url != INDEX:
        raise ValueError("unapproved municipal Salerno opera index")
    text = clean(html)
    if ("Filtra eventi" not in text or "Tipo di evento:" not in text
            or "Comune di Salerno" not in text):
        raise ValueError("official Salerno event-filter identity missing")
    cards = _OfficialCards()
    cards.feed(html)
    out = set()
    valid_cards = 0
    for card in cards.cards:
        if not card["href"]:
            raise ValueError("municipal Salerno event card title link missing")
        target = urljoin(url, card["href"])
        parsed = urlsplit(target)
        if parsed.scheme != "https" or parsed.hostname != HOST or not EVENT.fullmatch(parsed.path):
            raise ValueError("invalid municipal Salerno event card")
        valid_cards += 1
        if eligible_detail(target) and VENUE.casefold() in " ".join(card["text"]).casefold():
            out.add(target)
    if len(out) >= min_links:
        return sorted(out)
    # The public, filtered calendar explicitly displays an empty state once
    # the current programme ends. A valid list with no Teatro Verdi events
    # is also not a parser error. Missing layout without either is an error.
    empty = re.search(r'(?is)<div\b[^>]*class=["\'][^"\']*\bguten-empty\b[^"\']*["\'][^>]*>\s*Nessun evento in programma\.\s*</div>', html)
    if not out and (valid_cards or empty):
        raise FutureSalernoSeasonNotYetVerified("future_salerno_season_not_yet_verified")
    raise ValueError("municipal Salerno opera calendar not validated")


def parse_detail(html: str, *, url: str):
    if not eligible_detail(url):
        raise ValueError("unapproved future Salerno event")
    slug = EVENT.fullmatch(urlsplit(url).path)[1]
    suffix_year = SLUG_YEAR.search(slug)
    heading = re.search(r"(?is)<h1\b[^>]*>(.*?)</h1>", html)
    if not heading:
        raise ValueError("official Salerno title missing")
    heading_text = clean(heading[1])
    match = re.fullmatch(r"(.+?)\s*[|\u2013-]\s*(20\d{2})", heading_text)
    if not match or (suffix_year and match[2] != suffix_year[1]) or int(match[2]) < 2027:
        raise ValueError("Salerno event heading/year mismatch")
    year = int(match[2])
    title = match[1].strip()
    if not title or len(title) > 160 or NONOPERA.search(title):
        raise ValueError("Salerno event not a credible opera title")

    text = clean(html)
    source = re.search(
        r"(?is)\bDescrizione breve\b(.*?)\b(?:Evento|Organizzatore|Descrizione completa)\b",
        text)
    if not source:
        raise ValueError("missing bounded official Salerno opera description")
    description = source[1].strip()
    if not OPERA.search(description[:180]) or NONOPERA.search(description[:180]):
        raise ValueError("Salerno event synopsis does not confirm an opera")
    # First-party type + credited composer, not a cast name, soundtrack,
    # generic footer 'OPERA' price table, or related-show link.
    composer_match = re.search(
        r"(?i)\b(?:opera|operetta|melodramma|dramma lirico)\b.{0,150}?"
        r"\bdi\s+([A-Za-zÀ-ÿ][A-Za-zÀ-ÿ'.\u2019-]*(?:\s+[A-Za-zÀ-ÿ][A-Za-zÀ-ÿ'.\u2019-]*){1,3})"
        r"(?=\s+(?:Libretto|Prima|Direttore|Regia|lasciata|incompiuta)\b|[.;]|$)",
        description,
    )
    if not composer_match:
        raise ValueError("first-party Salerno opera composer not uniquely credited")
    composer = composer_match[1].strip()
    # Reject placeholders and multi-author credits rather than treating a
    # generic phrase as a composer's personal name.
    tokens = composer.casefold().split()
    if (any(word in {"un","uno","una","artista","ignoto","ignota",
                     "sconosciuto","sconosciuta","identificato","identificata",
                     "non","vari","diversi","anonimo","anonima","e"} for word in tokens)
            or len(tokens)>4):
        raise ValueError("ambiguous or uncredited future Salerno composer")
    if VENUE.casefold() not in text[:text.find("APPUNTAMENTI")].casefold():
        raise ValueError("Teatro Municipale Verdi source venue absent")
    section = re.search(
        r"(?is)\bAPPUNTAMENTI\b(.*?)(?:\bLuoghi collegati\b|\bData inizio\b)",
        text)
    if not section:
        raise ValueError("missing bounded future Salerno showtimes")
    block = section[1]
    if CANCEL.search(block):
        raise ValueError("cancelled or postponed future Salerno production")
    matches = list(RECITE.finditer(block))
    if not matches or len(matches) != len(DECLARED.findall(block)) or len(matches) > 24:
        raise ValueError("Salerno future official recite dates incomplete")
    rows = []
    for row in matches:
        weekday, day, month, hour, minute = row.groups()
        observed = date(year, MONTHS[month.casefold()], int(day))
        if observed.weekday() != WEEKDAYS[weekday.casefold()]:
            raise ValueError("Salerno weekday and year disagree")
        rows.append((observed.isoformat(), f"{int(hour):02d}:{minute}"))
    if len(rows) != len(set(rows)):
        raise ValueError("duplicate Salerno future recite")
    return title, composer, VENUE, sorted(rows)
