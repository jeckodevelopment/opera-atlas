"""Reuse a recent full source-health acquisition explicitly linked to this job."""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import re

from opera_atlas.source_failure_history import instant
from scripts.daily_ingest import _write_atomic
from scripts.discover_season_indexes import CONFIG, HEALTH, OUTPUT, INDEX_SCAN_MAX_AGE, validate_config
from scripts.publish_catalog_v2 import ROOT
from scripts.recover_source_evidence import indexed
from scripts.replay_source_health import compatible_inputs
from scripts.safe_push_catalog import git

# Same as the ordinary three-hour source acquisition cadence.
MAX_AGE = INDEX_SCAN_MAX_AGE


def reusable(config, health, candidates, observed_config, observed_health,
             observed_candidates, *, changed, now):
    if not compatible_inputs(changed) or config != observed_config or health != observed_health:
        return False
    try:
        # All configured sources were actually observed in this acquisition.
        # Failures are retained as failures, not treated as fresh successes.
        keys = {x["key"] for x in validate_config(config)}
        checks = indexed(health, "sources", "key")
        checked_at = instant(health["checked_at"])
        if checked_at is None or not timedelta(0) <= now - checked_at <= MAX_AGE:
            return False
        if set(checks) != keys:
            return False
        for row in checks.values():
            stamp = instant(row.get("last_attempt_at"))
            if stamp is None or not timedelta(0) <= now - stamp <= MAX_AGE:
                return False
        current = indexed(candidates, "candidates", "id")
        prior = indexed(observed_candidates, "candidates", "id")
        # No discovery is lost or downgraded by the reused source run.
        identity = ("source_key","official_url","reobserves",
                    "observation_index_url","observation_month")
        return all(ident in current and all(current[ident].get(k)==row.get(k)
                                           for k in identity)
                   for ident,row in prior.items())
    except (KeyError, TypeError, ValueError):
        return False


def prepare(revision, output):
    if not re.fullmatch(r"[a-f0-9]{40}",revision or ""):
        return False
    # The dispatch only supplies an existing revision from this repository.
    # No URLs, commands, or content are accepted from the event payload.
    # Checkout is shallow; fetch the referenced commit before comparing.
    if git(ROOT,"cat-file","-e",f"{revision}^{{commit}}",check=False).returncode:
        if git(ROOT,"fetch","--no-tags","--depth=1","origin",revision,check=False).returncode:
            return False
    def read_at(path):
        return json.loads(git(ROOT,"show",f"{revision}:{path.relative_to(ROOT)}").stdout)
    def read(path):
        return json.loads(path.read_text(encoding="utf-8"))
    try:
        changed=git(ROOT,"diff","--name-only",revision,"HEAD").stdout.splitlines()
        config,health,candidates=(read(p) for p in (CONFIG,HEALTH,OUTPUT))
        ok=reusable(config,health,candidates,read_at(CONFIG),read_at(HEALTH),
                    read_at(OUTPUT),changed=changed,now=datetime.now(timezone.utc))
        if not ok:
            return False
        _write_atomic(output,{"schema_version":1,"config":config,"health":health})
        print(json.dumps({"reused_index_checkpoint":revision,
                          "checked_at":health["checked_at"],"sources":len(health["sources"])}))
        return True
    except (RuntimeError, ValueError, OSError):
        return False


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revision",default="")
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    if not prepare(args.revision,args.output):
        print("No compatible recent full source acquisition; use ordinary index scan.")
        raise SystemExit(1)


if __name__=="__main__":
    main()
