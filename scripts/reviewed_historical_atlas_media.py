"""Narrow Atlas-only review of individual, historically published public-domain files.

Each exception is tied to the reviewed file identity and revision, not a general
permission to ignore missing attribution. Conflicting current rights always win.
"""
from urllib.parse import unquote, urlsplit
import re

PINS = {
    "Ariadne Auf Naxos.jpg": {
        "author": "Ernst Stern († 1954)", "sha1": "c788aceab5c3a2852bfade6569307a3df9d4c234",
        "basis": "Boston Public Library, title page published 1912; author died 1954 (life+70 expired); US pre-1931 publication.",
    },
    "Giuseppe Verdi, Simon Boccanegra first edition libretto for the 1881 revision of the opera.jpg": {
        "author": "Uncredited (Edizioni Ricordi)", "sha1": "13c303417905334114e2568981b41516202b732b",
        "basis": "Harvard Library Merritt Mus 589.350.9 PHI; anonymous cover published 1881; PD-anon-expired.",
    },
    "Mozart Die Entführung aus dem Serail Uraufführung 1782.jpg": {
        "author": "Unknown author Unknown author", "sha1": "be313e90e7cb168de52b68a1db7e2b619ddc55c3",
        "credit_author": "Autore non identificato — locandina del Burgtheater, 1782",
        "basis": "Faithful reproduction of the 1782 premiere playbill; anonymous historical publication and PD-Art.",
    },
    "Pagliacci Original Score Cover.jpg": {
        "author": "Artist: Unknown", "sha1": "b7501f036acaa266761cf592d107f63b93b978e4",
        "credit_author": "Illustratore non identificato — Casa Sonzogno",
        "basis": "First edition score cover published by E. Sonzogno, Milan, 1892; anonymous historical publication, US pre-1931.",
    },
    "Poster Otello by Giuseppe Verdi.jpg": {
        "author": "Illustrazione Italiana", "revision_minute": "2018-07-26T19:19",
        "basis": "1887 issue of L'Illustrazione Italiana, Archivio Storico Ricordi; VRT ticket 2022031410007974; Commons PD Italy and PD US expired.",
    },
    "Jenufa.jpg": {
        "author": "Unknown author Unknown author", "revision_minute": "2007-04-07T09:17",
        "credit_author": "Autore non identificato — locandina della prima del 1904",
        "basis": "Anonymous premiere poster published in Brno in 1904; historical anonymous publication and US pre-1931; Commons PD mark.",
    },
    "Locandina Nozze di Figaro.jpg": {
        "author": "Unknown author Unknown author The original uploader was TheLoneRanger at English Wikipedia .",
        "revision_minute": "2024-05-11T23:13",
        "credit_author": "Autore non identificato — locandina del Burgtheater, 1786",
        "basis": "Historic anonymous premiere playbill published in Vienna in 1786, faithful reproduction; Commons PD mark.",
    },
}


def normalized_sha1(value):
    if not isinstance(value, str):
        return None
    if re.fullmatch(r"[0-9a-f]{40}", value):
        return value
    if re.fullmatch(r"[0-9a-z]{1,31}", value):
        number = int(value, 36)
        if number < 2**160:
            return f"{number:040x}"
    return None


def reviewed_pd(filename, source, original, image, field, blocked):
    pin = PINS.get(filename)
    if not pin:
        return None
    if (not source or not original or image.get("mime") != "image/jpeg"
            or unquote(urlsplit(source).path) != "/wiki/File:" + filename.replace(" ", "_")
            or unquote(urlsplit(original).path).rsplit("/", 1)[-1] != filename.replace(" ", "_")
            or field("Artist") != pin["author"]
            or field("Copyrighted").casefold() != "false"
            or field("License").casefold() != "pd"
            or field("LicenseShortName").casefold() != "public domain"
            or field("LicenseUrl") not in ("", "https://creativecommons.org/publicdomain/mark/1.0/")
            or field("Restrictions")
            or blocked - {"Category:Template Unknown (author)", "Category:Files with no machine-readable author"}):
        return None
    sha1 = normalized_sha1(image.get("sha1"))
    if not sha1 or (pin.get("sha1") and sha1 != pin["sha1"]):
        return None
    if pin.get("revision_minute") and not str(image.get("timestamp", "")).startswith(pin["revision_minute"] + ":"):
        return None
    return {"author": pin.get("credit_author", pin["author"]), "sha1": sha1, "basis": pin["basis"]}
