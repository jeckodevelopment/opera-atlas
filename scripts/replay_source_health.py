"""Replay a completed discovery checkpoint on current main, without fetching sites.

The scanner's code/configuration must be compatible. Use the newer
observation for each source and preserve upstream candidate decisions.
Only source health and review-only candidate links are written.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from opera_atlas.reobservations import base_id, valid_observation
from opera_atlas.source_failure_history import instant
from scripts.daily_ingest import _write_atomic
from scripts.discover_season_indexes import (
    CONFIG, HEALTH, OUTPUT, PUBLIC, classify, eligible, reviewed_source_urls,
    source_health_history, validate_config,
)
from scripts.recover_source_evidence import indexed
from scripts.safe_push_catalog import SOURCE_HEALTH_INPUT_PREFIXES, git
from scripts.publish_catalog_v2 import ROOT


def compatible_inputs(changed):
    return not any(path.startswith(SOURCE_HEALTH_INPUT_PREFIXES) or
                   path == "data/evergreen-reusability-audit.json" for path in changed)


def timestamp(value):
    dt = instant(value)
    if dt is None:
        raise ValueError("invalid source observation timestamp")
    return dt


def replay(config, current_health, local_health, current_candidates,
           local_candidates, base_candidates, *, reviewed):
    approved = {x["key"] for x in validate_config(config)
                if x["access_status"] == "approved"}
    all_keys = {x["key"] for x in validate_config(config)}
    original = indexed(current_health, "sources", "key")
    scanned = indexed(local_health, "sources", "key")
    if set(scanned) != all_keys or set(original) - all_keys:
        raise ValueError("source checkpoint coverage differs from current configuration")
    timestamp(local_health["checked_at"])
    timestamp(current_health["checked_at"])

    current = indexed(current_candidates, "candidates", "id")
    observed = indexed(local_candidates, "candidates", "id")
    baseline = indexed(base_candidates, "candidates", "id")
    added = 0
    # Parents must be present before independent re-observations.
    for ident, row in sorted(observed.items(),
                             key=lambda item: (bool(item[1].get("reobserves")), item[0])):
        existing = current.get(ident)
        if baseline.get(ident) == row:
            continue
        if existing is None and ident in baseline:
            # A row removed by the current registry must not be resurrected.
            continue
        if existing is not None:
            immutable = ("source_key", "official_url", "reobserves",
                         "observation_index_url", "observation_month")
            if any(row.get(k) != existing.get(k) for k in immutable):
                raise ValueError("conflicting discovery identity")
            # A local needs_review row must not reverse a newer editorial
            # decision. Only extend observation time for still-pending rows.
            if (existing.get("status") == row.get("status") == "needs_review"
                    and timestamp(row["last_seen"]) > timestamp(existing["last_seen"])):
                current[ident] = {**existing, "last_seen": row["last_seen"]}
            continue
        key, url = row["source_key"], row["official_url"]
        if key not in approved or not eligible(key, url):
            raise ValueError("new discovery outside approved scope")
        if row.get("reobserves"):
            if not valid_observation(row, current):
                raise ValueError("invalid independent re-observation")
            status = "needs_review"
        else:
            if ident != base_id(key, url):
                raise ValueError("invalid discovery identity")
            status = classify(key, url, reviewed)
        current[ident] = {**row, "status": status}
        added += 1

    # Rebuild history against main rather than copying stale failure counts.
    # A newer main observation always wins; skipped/failed rows are not
    # converted into success and no fictitious extra observation is added.
    merged = dict(original)
    renewed = 0
    for key, row in scanned.items():
        old = original.get(key, {})
        observed_at = row.get("last_attempt_at") or local_health["checked_at"]
        if old and timestamp(old.get("last_attempt_at") or current_health["checked_at"]) >= timestamp(observed_at):
            continue
        merged[key] = source_health_history([row], current_health,
                                            checked_at=observed_at)[0]
        renewed += 1
    # Candidate count is current registry state, not a local stale total.
    for key, row in merged.items():
        if "new_review_candidates" in row:
            merged[key] = {**row, "new_review_candidates": sum(
                c["source_key"] == key and c["status"] == "needs_review"
                for c in current.values())}
    latest = max((current_health["checked_at"], local_health["checked_at"]),
                 key=timestamp)
    return ({"schema_version": 1, "checked_at": latest,
             "sources": [merged[k] for k in sorted(merged)]},
            {"schema_version": 1, "candidates": [current[k] for k in sorted(current)]},
            {"source_observations_replayed": renewed, "new_candidates": added})


def apply(base, checkpoint):
    changed = git(ROOT, "diff", "--name-only", base, "HEAD").stdout.splitlines()
    if not compatible_inputs(changed):
        raise ValueError("source configuration or scanner changed; fresh scan required")
    def read_at(path, revision=checkpoint):
        return json.loads(git(ROOT, "show", f"{revision}:{path.relative_to(ROOT)}").stdout)
    def read(path):
        return json.loads(path.read_text(encoding="utf-8"))
    config = read(CONFIG)
    if config != read_at(CONFIG):
        raise ValueError("source configuration differs")
    health, candidates, report = replay(config, read(HEALTH), read_at(HEALTH),
                                         read(OUTPUT), read_at(OUTPUT), read_at(OUTPUT, base),
                                         reviewed=reviewed_source_urls())
    _write_atomic(HEALTH, health)
    _write_atomic(OUTPUT, candidates)
    _write_atomic(PUBLIC, candidates)
    print(json.dumps(report))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True)
    parser.add_argument("--checkpoint", required=True)
    args = parser.parse_args()
    apply(args.base, args.checkpoint)


if __name__ == "__main__":
    main()
