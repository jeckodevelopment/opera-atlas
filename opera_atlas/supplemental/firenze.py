"""Monthly first-party calendar, kept distinct from season index discovery.

The collector already records failed months independently; a failure of the
whole command is an integrity/storage failure rather than a successful scan.
"""
from opera_atlas.supplemental.contract import Adapter, Capability

ADAPTER = Adapter("firenze-monthly-calendar", (
    Capability("firenze-monthly", "after-national-details", "scripts.collect_maggio_calendar",
               ("--allow-network",)),
), (
    ("after-national-details", (
        "data/maggio-calendar-health.json",
    )),
))
