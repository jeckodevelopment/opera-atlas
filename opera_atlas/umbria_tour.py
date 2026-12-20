"""Read the public regional section of the TLS annual opera programme.

A venue is accepted only with its own dated public slot and a uniquely credited
canonical work. School matinees and cancelled stops are never inferred.
"""
from datetime import date
import re
from urllib.parse import urlsplit
from opera_atlas.national_detail_parser import clean, MONTHS
from opera_atlas.spoleto_tls_parser import DATE_ROW, WEEKDAY

VENUES = {
    "spoleto-caio-tls-rolling": ("Spoleto", "Teatro Caio Melisso"),
    "todi-comunale-tls-rolling": ("Todi", "Teatro Comunale"),
    "assisi-lyrick-tls-rolling": ("Assisi", "Teatro Lyrick"),
    "perugia-morlacchi-tls-rolling": ("Perugia", "Teatro Morlacchi"),
    "citta-castello-illuminati-tls-rolling": ("Città di Castello", "Teatro degli Illuminati"),
}
HOST = "www.tls-belli.it"
INDEX = "https://" + HOST + "/stagione-lirica-2027/"

def season_year(url):
    p = urlsplit(url)
    m = re.fullmatch(r"/stagione-lirica-(20\d{2})/", p.path)
    if (p.scheme != "https" or p.netloc != HOST or p.query or p.fragment
            or not m or not 2027 <= int(m[1]) <= 2099):
        raise ValueError("unapproved TLS regional season")
    return int(m[1])

def parse(html, *, key, url, registry):
    year = season_year(url)
    city, venue = VENUES[key]
    text = " ".join(clean(html).split())
    # Caio Melisso may appear in the main season. The other stops must
    # occur in the explicitly labelled regional section.
    if key == "spoleto-caio-tls-rolling":
        section = text.split("STAGIONE REGIONALE")[0]
    else:
        sections = re.split(r"(?i)\bSTAGIONE REGIONALE\b", text, maxsplit=1)
        if len(sections) != 2:
            raise ValueError("TLS regional programme not published")
        section = sections[1]
    matches = list(re.finditer(re.escape(venue) + r"\b", section, re.I))
    if len(matches) != 1:
        raise ValueError("TLS regional venue missing or ambiguous")
    at = matches[0]
    # The work heading must precede the venue in the regional section and
    # its composer must be explicitly credited in the same programme.
    before = (text[:text.index(section)] + section[:at.start()])[-2400:]
    works = list(registry.get("works", {}).values())
    def norm(s): return s.casefold().replace("’", "'").replace("æ", "ae")
    normalized = norm(before)
    hits = []
    for work in works:
        title = norm(work["title"])
        pos = normalized.rfind(title)
        if pos < 0: continue
        credit = re.escape(work["composer"].split()[-1].casefold())
        if re.search(r"\b" + credit + r"\b", norm(text[:text.index("STAGIONE REGIONALE")]) if "STAGIONE REGIONALE" in text else norm(text)):
            hits.append((pos, work))
    if not hits: raise ValueError("TLS regional work not credited")
    last = max(x[0] for x in hits)
    selected = [w for p,w in hits if p == last]
    if len(selected) != 1: raise ValueError("ambiguous TLS regional work")
    work = selected[0]
    after = section[at.end():]
    # Stop at the next venue, and reject cancellation or school-only notices.
    end = re.search(r"(?i)\b(?:ASSISI|PERUGIA|CITTÀ DI CASTELLO|ORVIETO|TODI|SPOLETO|La stagione|I protagonisti)\b", after)
    if end: after = after[:end.start()]
    if re.search(r"(?i)\b(?:annullat[oa]|cancellat[oa]|rinviat[oa]|scuole)\b", after):
        raise ValueError("unverified TLS public stop")
    rows = []
    row_pattern = re.compile(DATE_ROW.pattern.replace("(?:ore|alle)", "(?:alle\\s+ore|ore|alle)"), re.I)
    for weekday, day, month, hour, minute in row_pattern.findall(after):
        dt = date(year, MONTHS[month.casefold()], int(day))
        if dt.weekday() != WEEKDAY[weekday.casefold().replace("ì","i")]:
            raise ValueError("TLS regional weekday mismatch")
        rows.append({"event_title":work["title"], "composer":work["composer"],
                     "venue":venue, "date":dt.isoformat(),
                     "starts_at":f"{int(hour):02d}:{minute}"})
    if not rows or len(rows) != len({r["date"] for r in rows}):
        raise ValueError("TLS regional public dates missing or ambiguous")
    return rows
