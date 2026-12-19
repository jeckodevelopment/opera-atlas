"""Official Rho lyric page. Require explicit dates, title and composer credit."""
import re
from opera_atlas.national_detail_parser import clean

URL = "https://www.teatrocivicorho.com/glispettacoli/lalirica"
VENUE = "Teatro Civico Roberto de Silva"
MONTHS = dict(zip("GEN FEB MAR APR MAG GIU LUG AGO SET OTT NOV DIC".split(), range(1, 13)))
SLOT = re.compile(r"\b(\d{1,2})\s+(GEN|FEB|MAR|APR|MAG|GIU|LUG|AGO|SET|OTT|NOV|DIC)\s+(20\d{2})\s+ore\s+([0-2]?\d)[,:.](\d{2})\b", re.I)

def parse(html, url, works):
    from datetime import datetime
    if url != URL:
        raise ValueError("unapproved Rho page")
    text = clean(html)
    if "Teatro Civico Roberto de Silva" not in text:
        raise ValueError("missing theatre identity")
    # Each title must immediately follow its own date block and carry
    # an explicit music credit before the synopsis.
    matches = list(SLOT.finditer(text))
    result = []
    for i, match in enumerate(matches):
        end = match.end()
        if i + 1 < len(matches) and not text[end:matches[i+1].start()].strip():
            continue
        group = [match]
        j = i - 1
        while j >= 0 and not text[matches[j].end():group[0].start()].strip():
            group.insert(0, matches[j])
            j -= 1
        block = text[end:end+500].lstrip()
        credit = re.search(r"Musica di ([A-Za-zÀ-ÿ’' .-]+?)(?=\s+(?:una |Una |Libretto|libretto|CAST)|$)", block)
        if not credit or not re.search(r"Opera in (?:uno|due|tre|quattro|cinque|un)\b", block[:credit.start()], re.I):
            continue
        title_part = block[:credit.start()]
        for work in works.values():
            title, composer = work["title"], work["composer"]
            if not title_part.casefold().startswith(title.casefold() + " "):
                continue
            if credit[1].strip().casefold() != composer.casefold():
                continue
            for slot in group:
                day, month, year, hour, minute = slot.groups()
                stamp = datetime(int(year), MONTHS[month.upper()], int(day), int(hour), int(minute))
                result.append((title, composer, VENUE, stamp.date().isoformat(), stamp.strftime("%H:%M")))
    return list(dict.fromkeys(result))
