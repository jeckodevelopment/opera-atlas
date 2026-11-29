"""Atlas-only reuse policy. Does not extend the generic Joomla integration policy."""
from __future__ import annotations

import re

from scripts.refresh_composer_portraits import LICENSES, canonical_cc_url

ATLAS_LICENSES = dict(LICENSES)
# Exact civic photograph: CC BY 1.0 is a valid commercial/reuse license.
ATLAS_LICENSES['CC BY 1.0'] = ('CC-BY-1.0', 'https://creativecommons.org/licenses/by/1.0/')
for family in ("BY-NC", "BY-NC-SA", "BY-ND", "BY-NC-ND"):
    for version in ("2.0", "2.5", "3.0", "4.0"):
        label = f"CC {family} {version}"
        ATLAS_LICENSES[label] = (f"CC-{family}-{version}",
                                 f"https://creativecommons.org/licenses/{family.lower()}/{version}/")
CANONICAL = {v[0]: v[1] for v in ATLAS_LICENSES.values()}
ALLOWED_LICENSES = set(CANONICAL) | {"Public Domain"}
POLICY_VERSION = "atlas-rights-v2"
UNKNOWN_AUTHOR = re.compile(r"(?:(?:unknown(?: author)?|anonymous|unattributed|sconosciuto)[\s,;/]*)+", re.I)


def preserve_integrity(license):
    return "-ND-" in license


def public_license(short, url):
    record = ATLAS_LICENSES.get(short)
    return record if record and canonical_cc_url(url) == record[1] else None


def scope(license):
    if license not in ALLOWED_LICENSES:
        raise ValueError("unsupported Atlas license")
    return "noncommercial" if "-NC-" in license else "general"


def anonymous_public_domain(author, *, confirmed, categories):
    """Only after territorial PD evidence; never relax CC attribution."""
    if confirmed and categories and (not author or UNKNOWN_AUTHOR.fullmatch(author)):
        return "Autore non identificato dalla fonte"
    return None
