"""Read work identities from local first-party credits before catalog matching."""
from __future__ import annotations

import re
from html.parser import HTMLParser

from opera_atlas.work_identity import resolve_work

# Stop before programme labels and other credits in flattened page text.
STOP = {"teatro", "sala", "orario", "orari", "date", "data", "musica",
        "libretto", "regia", "direttore", "direzione", "scena", "scene",
        "opera", "dramma", "melodramma", "stagione", "cast", "interpreti",
        "biglietti", "ore", "festival", "programma", "titolo", "prima", "rappresentazione", "categoria", "dettagli"}


def name_after(text: str, offset: int) -> str:
    """Read a bounded, capitalized personal name immediately after a label."""
    rest = text[offset:].lstrip(" |:–-")
    tokens = []
    for match in re.finditer(r"[^\W\d_]+(?:['’.-][^\W\d_]+)*\.?|[^\s]", rest, re.UNICODE):
        token = match[0]
        if token.casefold().rstrip(".") in STOP:
            break
        if not (token[0].isupper() or token in {"de", "di", "von", "van", "del", "della"}):
            break
        tokens.append(token)
        if len(tokens) == 6:
            break
    if len(tokens) < 2:
        raise ValueError("explicit composer name missing")
    return " ".join(tokens).rstrip(".")


def composer_credit(text: str, *, title: str | None = None) -> str:
    """Accept labelled music credits, or a credit directly beside the title."""
    matches = list(re.finditer(r"(?i)\bmusica\s+di\s+", text))
    if not matches and title:
        matches = list(re.finditer(re.escape(title) + r"(?i:\s*(?:di\s*\|?|\|)\s+)", text))
        # A standalone 'di' immediately after an h1 is also common.
        if not matches:
            matches = list(re.finditer(re.escape(title) + r"(?i:\s+di\s+)", text))
    if not matches:
        raise ValueError("source composer credit missing")
    names = {name_after(text, m.end()) for m in matches}
    if len(names) != 1:
        raise ValueError("source composer credit ambiguous")
    return names.pop()


# Reviewed spelling/initial expansions, not an admission list: every other
# explicit first-party credit is returned unchanged for identity research.
_CREDIT_ALIASES = {
    "g. rossini": "Gioachino Rossini",
    "b. galuppi": "Baldassare Galuppi",
    "baldassarre galuppi": "Baldassare Galuppi",
    "w. a. mozart": "Wolfgang Amadeus Mozart",
    "w.a. mozart": "Wolfgang Amadeus Mozart",
    "c. monteverdi": "Claudio Monteverdi",
    "g. verdi": "Giuseppe Verdi",
    "g. puccini": "Giacomo Puccini",
    "g. donizetti": "Gaetano Donizetti",
    "v. bellini": "Vincenzo Bellini",
}


def normalize_credit(name: str) -> str:
    name = " ".join(name.split())
    key = name.casefold()
    return _CREDIT_ALIASES.get(key, " ".join(
        token.title() if token.isupper() and len(token) > 2 else token
        for token in name.split()))


CREDIT_BLOCK_TAGS = {"p", "div", "section", "article", "li", "h1", "h2",
                     "h3", "h4", "h5", "h6", "td", "th", "footer", "nav"}


def credit_blocks(parts, groups, *, start, max_parts, max_chars):
    """Join inline text only inside the same HTML block, with bounded scope."""
    result = []
    previous = None
    remaining = max_chars
    for part, group in zip(parts[start:start+max_parts], groups[start:start+max_parts]):
        if remaining <= 0 or "Evento Navigazione" in part:
            break
        value = part[:remaining]
        if result and group == previous:
            result[-1] += " " + value
        else:
            result.append(value)
        previous = group
        remaining -= len(value) + 1
    return result


def labelled_music_credits(parts, *, standalone_di=False):
    """Read music credits in bounded visible blocks, never across blocks.

    Bare 'di' is accepted only at the start of a credit block on layouts with
    that convention. Do not search arbitrary 'di' in biographies.
    """
    names = set()
    for part in parts:
        pattern = r"(?i)\bmusica\s+di\s*"
        if standalone_di:
            pattern += r"|^di\s+"
        for label in re.finditer(pattern, part, re.I):
            value = part[label.end():].strip()
            # A sentence boundary is not part of a name (initials are).
            value = re.split(r"(?<=\w\w)\.(?=\s|$)|[;:!?]", value, maxsplit=1)[0]
            name = name_after(value, 0)
            remainder = value[len(name):]
            if re.match(r"(?i)\s*(?:e\s+|&\s*|/\s*)(?:[A-ZÀ-ÖØ-Ý])", remainder):
                raise ValueError("source composer credit ambiguous")
            names.add(normalize_credit(name))
    return names


def heading_music_credit(heading: str, labelled=()):
    """Split an explicit final 'di <personal name>' from an event heading."""
    for match in reversed(list(re.finditer(r"(?i)\s+di\s+", heading))):
        suffix = heading[match.end():].strip()
        try:
            name = name_after(suffix, 0)
        except ValueError:
            continue
        if name != suffix.rstrip("."):
            continue
        title = heading[:match.start()].strip("“”\" ")
        # A bare title may itself end in a personal name ("La morte di
        # Maria Stuarda"). Only strip quoted titles, explicit initials, or
        # credits independently confirmed by the production body.
        credit = normalize_credit(name)
        quoted = heading[:match.start()].strip().endswith(("”", '"'))
        if title and (quoted or re.match(r"^[A-Z]\.", suffix) or credit in labelled):
            return title, credit
    return heading.strip("“”\" "), None


def identity(title: str, composer: str, registry: dict | None) -> tuple[str, str]:
    title = " ".join(title.strip(" |–-:").split())
    if not 2 <= len(title) <= 150 or re.search(
            r"(?i)\b(?:balletto|concerto|musical|gala|galà|crossover)\b|\s[/+]\s", title):
        raise ValueError("invalid or composite opera heading")
    # Canonical spelling is optional. Unknown identities are passed to
    # authority research with their original first-party credits.
    record = resolve_work(registry, title, composer) if isinstance(registry, dict) else None
    if record:
        return record["title"], record["composer"]
    return (title.title() if title.isupper() else title,
            composer.title() if composer.isupper() else composer)


class _TextNodes(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "nav", "footer", "noscript"):
            self.hidden += 1

    def handle_endtag(self, tag):
        if tag in ("script", "style", "nav", "footer", "noscript"):
            self.hidden = max(0, self.hidden - 1)

    def handle_data(self, data):
        if not self.hidden and (value := " ".join(data.split())):
            self.parts.append(value)


def programme_credits(html: str):
    """Return local title/credit pairs and offsets in the visible programme.

    A pair must occur in one text node or in adjacent title and credit nodes.
    Callers still bind dated performances to each pair and validate the venue.
    """
    reader = _TextNodes()
    reader.feed(html)
    text = " ".join(reader.parts)
    pairs = []
    offset = 0
    for i, part in enumerate(reader.parts):
        for label in reversed(list(re.finditer(r"(?i)\b(?:musica\s+(?:di\s+)?|di\s+)", part))):
            prefix = part[:label.start()].strip(" |:–-")
            if prefix.casefold().endswith(("libretto", "regia", "direzione")):
                continue
            title = (prefix.rsplit(". ", 1)[-1] if prefix else
                     (reader.parts[i-1] if i else ""))
            if not title or len(title) > 150 or re.search(
                    r"(?i)\b(?:ore|stagione|teatro|novembre|dicembre|gennaio|"
                    r"febbraio|marzo|aprile|maggio|giugno|luglio|agosto|settembre|ottobre)\b|\d",
                    title):
                continue
            try:
                composer = name_after(part, label.end())
                title, composer = identity(title, composer, None)
            except ValueError:
                continue
            pairs.append((title, composer, offset + label.start() - len(title) if prefix else offset,
                          offset + label.end() + len(composer)))
            break
        offset += len(part) + 1
    return text, pairs
