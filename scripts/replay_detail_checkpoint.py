"""Reconcile completed national detail observations without fetching pages again.

Only review-only evidence is replayed. Keep newer main rows, validate source
scope and observation identity with the existing evidence recovery contract,
and never claim a stale/partial health document is the newest national scan.
"""
from __future__ import annotations

import argparse
import json

from opera_atlas.source_failure_history import instant
from scripts.daily_ingest import _write_atomic
from scripts.collect_candidate_details import HEALTH, OUTPUT, PUBLIC
from scripts.discover_season_indexes import CONFIG, OUTPUT as INDEX, reviewed_source_urls
from scripts.publish_catalog_v2 import ROOT
from scripts.recover_source_evidence import delta, read_at, recover
from scripts.safe_push_catalog import git


def replay(config, current_candidates, current_evidence, current_health,
           original_config, base_evidence, local_evidence, local_health,
           *, reviewed):
    if config != original_config:
        raise ValueError("detail source configuration changed; fresh scan required")
    bundle = {"schema_version": 1, "config": original_config, "changes": {
        "candidates": [],
        "evidence": delta(base_evidence, local_evidence, "evidence", "candidate_id"),
    }}
    _, evidence, report = recover(bundle, config, current_candidates,
                                  current_evidence, reviewed=reviewed)
    def stamp(document):
        t = instant(document.get("checked_at"))
        if document.get("schema_version") != 1 or document.get("scope") != "national" or t is None:
            raise ValueError("invalid national detail health checkpoint")
        return t
    publish_health = stamp(local_health) > stamp(current_health) and not report["withheld"]
    return evidence, local_health if publish_health else current_health, {
        **report, "health_replayed": publish_health,
    }


def apply(base, checkpoint):
    changed = git(ROOT, "diff", "--name-only", base, "HEAD", "--",
                  "scripts/", "opera_atlas/", "data/reviewed-performance-decisions.json",
                  "data/reviewed-non-opera-candidates.json",
                  "data/season-index-config.json").stdout.strip()
    if changed:
        raise ValueError("detail collection code or policy changed; fresh scan required")
    def read(path):
        return json.loads(path.read_text(encoding="utf-8"))
    evidence, health, report = replay(
        read(CONFIG), read(INDEX), read(OUTPUT), read(HEALTH),
        read_at(checkpoint, CONFIG), read_at(base, OUTPUT),
        read_at(checkpoint, OUTPUT), read_at(checkpoint, HEALTH),
        reviewed=reviewed_source_urls(),
    )
    _write_atomic(OUTPUT, evidence)
    _write_atomic(PUBLIC, evidence)
    _write_atomic(HEALTH, health)
    if report["withheld"]:
        print("::warning::Some detail observations conflict with newer main; original checkpoint retained for review.")
    print(json.dumps(report))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True)
    parser.add_argument("--checkpoint", required=True)
    args = parser.parse_args()
    apply(args.base, args.checkpoint)


if __name__ == "__main__":
    main()
