"""Read the public regional section of the TLS annual opera programme.

A venue is accepted only with its own dated public slot and a uniquely credited
canonical work. School matinees and cancelled stops are never inferred.
"""
from datetime import date
import re
from urllib.parse import urlsplit
from opera_atlas.national_detail_parser import clean, MONTHS
from opera_atlas.spoleto_tls_parser import DATE_ROW, WEEKDAY
from opera_atlas.credited_work import programme_credits, identity

NUOVO = "spoleto-nuovo-tls-rolling"
VENUES = {
    NUOVO: ("Spoleto", "Teatro Nuovo Gian Carlo Menotti"),
    "spoleto-caio-tls-rolling": ("Spoleto", "Teatro Caio Melisso"),
    "todi-comunale-tls-rolling": ("Todi", "Teatro Comunale"),
    "assisi-lyrick-tls-rolling": ("Assisi", "Teatro Lyrick"),
    "perugia-morlacchi-tls-rolling": ("Perugia", "Teatro Morlacchi"),
    "citta-castello-illuminati-tls-rolling": ("Città di Castello", "Teatro degli Illuminati"),
}
HOST = "tls-belli.it"
INDEX = "https://" + HOST + "/stagione-lirica-2027/"

def season_year(url):
    p = urlsplit(url)
    m = re.fullmatch(r"/stagione-lirica-(20\d{2})/", p.path)
    if (p.scheme != "https" or p.netloc != HOST or p.query or p.fragment
            or not m or not 2027 <= int(m[1]) <= 2099):
        raise ValueError("unapproved TLS regional season")
    return int(m[1])

def parse(html, *, key, url, registry):
    from opera_atlas.umbria_rolling import announcement_url, parse_announcement
    if announcement_url(url):
        rows = parse_announcement(html, key=key, url=url, registry=registry)
        if not rows:
            raise ValueError("TLS annual article has no verified slots for venue")
        return rows
    year = season_year(url)
    city, venue = VENUES[key]
    # Keep offsets in the same visible-text representation as the credit reader.
    text, credits = programme_credits(html)
    regional = re.search(r"(?i)\bSTAGIONE REGIONALE\b", text)
    if key in ("spoleto-caio-tls-rolling", NUOVO):
        start, end = 0, regional.start() if regional else len(text)
    else:
        if not regional:
            raise ValueError("TLS regional programme not published")
        start, end = regional.end(), len(text)
    # A title/credit pair owns only the text before the next credited work.
    credits = sorted(set(credits), key=lambda x: x[2])
    locations = re.compile(
        r"(?i)\b(?:SPOLETO\s+Teatro Nuovo(?: Gian Carlo Menotti)?|SPOLETO\s+Teatro Caio Melisso|ASSISI\s+Teatro Lyrick|"
        r"PERUGIA\s+Teatro Morlacchi|CITTÀ DI CASTELLO\s+Teatro degli Illuminati|"
        r"TODI\s+Teatro Comunale|ORVIETO\s+Teatro[^,;]*?)\b"
    )
    row_pattern = re.compile(DATE_ROW.pattern.replace("(?:ore|alle)", "(?:alle\\s+ore|ore|alle)"), re.I)
    rows = {}
    for i, (title, composer, _, credit_end) in enumerate(credits):
        if credit_end >= end:
            continue
        stop = min(end, credits[i + 1][2] if i + 1 < len(credits) else end)
        section_start = max(start, credit_end)
        if section_start >= stop:
            continue
        section = text[section_start:stop]
        locations_found = list(locations.finditer(section))
        for j, location in enumerate(locations_found):
            venue_pattern = r"Teatro Nuovo(?: Gian Carlo Menotti)?\b" if key==NUOVO else re.escape(venue)+r"\b"
            if not re.search(venue_pattern, location[0], re.I):
                # Some official panels omit the city, so match the exact
                # theatre below only when no city-labelled panel was found.
                continue
            panel = section[location.end():locations_found[j + 1].start()
                            if j + 1 < len(locations_found) else len(section)]
            if re.search(r"(?i)\b(?:annullat[oa]|cancellat[oa]|rinviat[oa])\b", panel):
                continue
            title, composer = identity(title, composer, registry)
            for weekday, day, month, hour, minute in row_pattern.findall(panel):
                dt = date(year, MONTHS[month.casefold()], int(day))
                if dt.weekday() != WEEKDAY[weekday.casefold().replace("ì", "i")]:
                    raise ValueError("TLS regional weekday mismatch")
                # A school label attached to this date excludes that slot.
                match = next(m for m in row_pattern.finditer(panel)
                             if m.groups() == (weekday, day, month, hour, minute))
                suffix = panel[match.end():]
                next_row = row_pattern.search(suffix)
                suffix = suffix[:next_row.start()] if next_row else suffix
                if re.search(r"(?i)\b(?:scuole|scolastic[ah]e?|annullat[oa]|cancellat[oa]|rinviat[oa])\b", suffix):
                    continue
                row = {"event_title": title, "composer": composer, "venue": venue,
                       "date": dt.isoformat(), "starts_at": f"{int(hour):02d}:{minute}"}
                slot = (dt.isoformat(), row["starts_at"])
                if slot in rows and rows[slot] != row:
                    raise ValueError("conflicting TLS regional show identity")
                rows[slot] = row
    if not rows:
        raise ValueError("TLS regional public dates or credits missing")
    return [rows[slot] for slot in sorted(rows)]
