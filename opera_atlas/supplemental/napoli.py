"""Complementary San Carlo observations and corroborated review.

All underlying scope/robots checks and the central review-only bridge are
unchanged. The comparison and bridge require observations from this run.
"""
from opera_atlas.supplemental.contract import Adapter, Capability

ADAPTER = Adapter("napoli-san-carlo-complementary", (
    Capability("napoli-secondary", "before-details", "scripts.scan_san_carlo_secondary",
               ("--allow-network", "--sync-candidates"), optional=True),
    Capability("napoli-corroboration", "before-details", "scripts.corroborate_san_carlo_secondary",
               ("--allow-network", "--sync-review"), requires=("napoli-secondary",), optional=True),
    Capability("napoli-future", "before-details", "scripts.discover_san_carlo_future",
               ("--allow-network",), optional=True, timeout=240),
    Capability("napoli-review", "after-details", "scripts.apply_san_carlo_corroborated",
               requires=("napoli-secondary", "napoli-corroboration"), optional=True),
), (
    ("after-details", (
        "data/san-carlo-secondary-candidates.json",
        "data/san-carlo-secondary-health.json",
        "public/catalog/san-carlo-secondary-candidates.json",
        "data/san-carlo-secondary-corroboration.json",
        "public/catalog/san-carlo-secondary-corroboration.json",
        "data/san-carlo-future-review.json",
        "public/catalog/san-carlo-future-review.json",
        "data/san-carlo-canonical-review-health.json",
    )),
))
