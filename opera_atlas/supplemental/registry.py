"""Explicit, code-registered capabilities; no config-provided commands."""
from opera_atlas.supplemental.napoli import ADAPTER as NAPOLI
from opera_atlas.supplemental.firenze import ADAPTER as FIRENZE

ADAPTERS = (NAPOLI, FIRENZE)
