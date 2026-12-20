"""Discover Commons leads for missing work artwork; never auto-approve a file."""
from __future__ import annotations

import json
from datetime import datetime, timezone

from scripts.publish_work_posters import ROOT, HEALTH
from scripts.refresh_composer_portraits import api, COMMONS, WikimediaError, atomic_json

OUT = ROOT / "data" / "work-artwork-review.json"
MAX_WORKS = 12


def research(missing, previous, *, lookup=api, limit=MAX_WORKS):
    old = {item["work_id"]: item for item in previous}
    rows = []
    ordered = sorted(missing, key=lambda w: (
        old.get(w["work_id"], {}).get("checked_at", ""), w["work_id"]))
    for index, work in enumerate(ordered):
        wid = work["work_id"]
        row = dict(work)
        prior = old.get(wid, {})
        # Preserve explicit editorial decisions across automated searches.
        if (prior.get("publication_without_artwork") is True
                and prior.get("status") == "no_commons_match"
                and prior.get("source_url", "").startswith("https://")
                and all(prior.get(k) == work.get(k) for k in ("title", "composer"))):
            rows.append(prior)
            continue
        if index >= limit:
            rows.append(old.get(wid, {**row, "status": "queued"}))
            continue
        row["checked_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        try:
            result = lookup(COMMONS, action="query", list="search", srnamespace=6,
                            srsearch=f'"{work["title"]}" "{work["composer"].split()[-1]}"',
                            srlimit=5)
            row["candidates"] = [
                {"file": hit["title"], "page_id": hit["pageid"]}
                for hit in result.get("query", {}).get("search", [])
                if hit.get("title", "").startswith("File:")
                and hit.get("pageid")
            ]
            row["status"] = "review_required" if row["candidates"] else "no_commons_match"
        except (WikimediaError, OSError, ValueError, KeyError) as exc:
            row["status"] = "retry_required"
            row["reason"] = type(exc).__name__
            row["candidates"] = old.get(wid, {}).get("candidates", [])
        rows.append(row)
    return sorted(rows, key=lambda row: row["work_id"])


def main():
    missing = json.loads(HEALTH.read_text(encoding="utf-8"))["missing_works"]
    previous = json.loads(OUT.read_text(encoding="utf-8"))["works"] if OUT.exists() else []
    rows = research(missing, previous)
    atomic_json(OUT, {"schema_version": 1, "works": rows})
    print(json.dumps({"missing": len(missing), "review_required": len(rows)}))


if __name__ == "__main__":
    main()
