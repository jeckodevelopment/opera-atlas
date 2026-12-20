"""Recognize a newer published source checkpoint without losing candidate URLs."""
import json
import subprocess
import sys
from datetime import datetime

from scripts.safe_push_catalog import SOURCE_HEALTH_INPUT_PREFIXES


def superseded(local_health, upstream_health, local_candidates, upstream_candidates, changed):
    if any(path.startswith(SOURCE_HEALTH_INPUT_PREFIXES) for path in changed):
        return False
    try:
        local = datetime.fromisoformat(local_health["checked_at"].replace("Z", "+00:00"))
        upstream = datetime.fromisoformat(upstream_health["checked_at"].replace("Z", "+00:00"))
        if local.tzinfo is None or upstream.tzinfo is None or upstream < local:
            return False
        def identities(registry):
            return {(c["source_key"], c["official_url"]) for c in registry["candidates"]}
        return identities(local_candidates) <= identities(upstream_candidates)
    except (KeyError, TypeError, ValueError, AttributeError):
        return False


def main(base, local, upstream):
    def git(*args):
        return subprocess.check_output(["git", *args], text=True)
    def read(rev, path):
        return json.loads(git("show", f"{rev}:{path}"))
    try:
        changed = git("diff", "--name-only", base, upstream).splitlines()
        health = "data/season-index-health.json"
        candidates = "data/season-index-candidates.json"
        ok = superseded(read(local, health), read(upstream, health),
                        read(local, candidates), read(upstream, candidates), changed)
        return 0 if ok else 1
    except (subprocess.CalledProcessError, ValueError):
        return 1


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
