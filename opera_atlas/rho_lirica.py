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
        stop=matches[i+1].start() if i+1<len(matches) else len(text)
        block=text[end:min(end+500,stop)].lstrip()
        genre=re.search(r"(?i)\bOpera in (?:uno|due|tre|quattro|cinque|un)\b",block)
        if not genre or not 2<=len(block[:genre.start()].strip())<=150:
            continue
        title=block[:genre.start()].strip(" |:–-")
        from opera_atlas.credited_work import composer_credit, identity
        try:
            composer=composer_credit(block[genre.end():])
            title,composer=identity(title,composer,{"works":works} if works is not None else None)
        except ValueError:
            continue
        for slot in group:
            day, month, year, hour, minute = slot.groups()
            stamp = datetime(int(year), MONTHS[month.upper()], int(day), int(hour), int(minute))
            result.append((title, composer, VENUE, stamp.date().isoformat(), stamp.strftime("%H:%M")))
    return list(dict.fromkeys(result))

# The theatre blocks automated requests. The municipality independently
# publishes the exact 2026 performances. This corroborates existing records
# only and is never treated as a rolling theatre programme.
MUNICIPAL_ORIGIN = "https://www.comune.rho.mi.it/"
MUNICIPAL_URL = (MUNICIPAL_ORIGIN + "en-us/novita/avvisi/2026/comunicati-stampa/"
                 "terza-stagione-lirica-al-teatro-civico-in-scena-boheme-e-traviata-403267-1-8635b2e557294a547528637cf83bc1de")
RHO_EVIDENCE = {
    "rho-2026-boheme": ("la bohème", "giacomo puccini",
                        (("2026-11-28","20:30"),("2026-11-29","15:30"))),
    "rho-2026-traviata": ("la traviata", "giuseppe verdi",
                          (("2026-12-11","20:30"),("2026-12-13","15:30"))),
}

def verify_municipal(html, *, url):
    from opera_atlas.national_detail_parser import clean
    if url != MUNICIPAL_URL:
        raise ValueError("unapproved Rho municipal source")
    text = clean(html).casefold().replace("’", "'")
    if not ("teatro civico di rho" in text and "piazza jannacci 1" in text
            and "ottobre 2026" in text):
        raise ValueError("Rho municipal venue or year unverified")
    patterns = (
        r"la boh[èe]me[^\w]{0,4}\s+di giacomo puccini.{0,30}28 novembre alle(?: ore)? 20[.:]30\s+e il 29 novembre alle(?: ore)? 15[.:]30",
        r"la traviata[^\w]{0,4}\s+di giuseppe verdi.{0,40}11 dicembre alle(?: ore)? 20[.:]30\s+e il 13 dicembre alle(?: ore)? 15[.:]30",
    )
    if not all(re.search(pattern, text) for pattern in patterns):
        raise ValueError("Rho municipal performances unverified")
    return True
