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
