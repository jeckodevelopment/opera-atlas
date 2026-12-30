"""Offline, idempotent editorial corrections, separate from source crawling.

Registry phases preserve the existing validated publication order. These
operations are deliberately required: corrupted canonical identity or invalid
review evidence must stop publication, not be classified as a source outage.
"""
from __future__ import annotations

import argparse

from scripts import (
    repair_livorno_mascagni_staging,
    repair_petruzzelli_mixed_program,
    reconcile_fenice_malibran,
    reconcile_catania_metropolitan,
    apply_rovigo_additional_reviewed,
    apply_rovigo_public_reviewed,
    reviewed_dated_exclusions,
)

PHASES = {
    "cached-preflight": (repair_livorno_mascagni_staging.main, reviewed_dated_exclusions.main),
    "acquisition-review": (apply_rovigo_additional_reviewed.main, apply_rovigo_public_reviewed.main),
    "canonical-repair": (repair_petruzzelli_mixed_program.main, reconcile_fenice_malibran.main, reconcile_catania_metropolitan.main, reviewed_dated_exclusions.main),
    "cached-review": (apply_rovigo_public_reviewed.main,),
}


def run(phase):
    for apply in PHASES[phase]:
        print(f"::group::{apply.__module__}", flush=True)
        try:
            apply()
        finally:
            print("::endgroup::", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", choices=PHASES, required=True)
    args = parser.parse_args()
    run(args.phase)


if __name__ == "__main__":
    main()
