"""Read-only F1 audit of configured index sources and canonical physical venues.

Never infer a venue from a city, source URL, title, or festival organiser.
This tool performs no network calls and never rewrites the catalog.
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit

from scripts.source_automation import INDEX_VENUES, DAILY_VENUES, ROOT, classify_index_scan


def audit(directory: dict, indexes: dict, daily: dict, health: dict,
          *, index_venues: dict | None = None,
          daily_venues: dict | None = None,
          daily_health: dict | None = None) -> dict:
    index_venues = INDEX_VENUES if index_venues is None else index_venues
    daily_venues = DAILY_VENUES if daily_venues is None else daily_venues
    venues = directory["venues"]
    configured = indexes["sources"]
    details = daily["sources"]
    checks = health["sources"]
    profiles = [v["city"] + "|" + v["name"] for v in venues]
    ids = [v["id"] for v in venues]
    index_keys = [s["key"] for s in configured]
    detail_keys = [s["key"] for s in details]
    health_keys = [s["key"] for s in checks]

    def duplicates(items):
        return sorted(k for k, n in Counter(items).items() if n > 1)

    index_set = set(index_keys)
    venue_set = set(profiles)
    detail_adapters = {s["adapter"] for s in details}
    index_missing_mapping = sorted(index_set - set(index_venues))
    index_stale_mapping = sorted(set(index_venues) - index_set)
    index_unknown_venues = sorted(
        (key, venue)
        for key, targets in index_venues.items()
        if key in index_set
        for venue in targets
        if venue not in venue_set
    )
    daily_unknown_adapters = sorted(detail_adapters - set(daily_venues))
    daily_unknown_venues = sorted(
        (adapter, venue)
        for adapter, targets in daily_venues.items()
        if adapter in detail_adapters
        for venue in targets
        if venue not in venue_set
    )
    invalid_urls = sorted(
        (s["key"], field)
        for s in configured
        for field in ("url", "official_url")
        if not _http_url(s.get(field))
    )
    health_missing = sorted(index_set - set(health_keys))
    health_stale = sorted(set(health_keys) - index_set)
    health_by_key = {row["key"]: row for row in checks}
    unmapped_index_evidence = []
    for source in sorted(configured, key=lambda row: row["key"]):
        if source["key"] not in index_missing_mapping:
            continue
        check = health_by_key.get(source["key"], {})
        unmapped_index_evidence.append({
            "source_key": source["key"],
            "official_url": source.get("official_url"),
            "calendar_url": source.get("url"),
            "access_status": source.get("access_status"),
            "scan_status": check.get("status", "not_checked"),
            "diagnostic": check.get("diagnostic"),
            "verified_success": (check.get("status") == "success"
                                 and check.get("current_scan_verified") is True),
            "last_attempt_at": check.get("last_attempt_at"),
            "mapping_action": "requires_verified_physical_venue_evidence",
            "scan_classification": classify_index_scan(check),
            "review_disposition": _mapping_review_disposition(check),
            "last_success_at": check.get("last_success_at"),
        })
    # Keep configured approval, observed scan outcome and venue association
    # distinct. An approved policy is not proof of robots permission or terms.
    profiles_by_name = {v["city"] + "|" + v["name"]: v for v in venues}
    daily_checks = {row["key"]: row for row in (daily_health or {}).get("sources", [])}
    evidence = []
    for kind, sources, records, mapping in (
        ("season_index", configured, health_by_key, index_venues),
        ("detail_or_calendar", details, daily_checks, daily_venues),
    ):
        for source in sorted(sources, key=lambda row: row["key"]):
            key = source["key"]
            targets = mapping.get(key if kind == "season_index" else source["adapter"], ())
            check = records.get(key, {})
            evidence.append({
                "source_type": kind,
                "source_key": key,
                "official_url": source.get("official_url"),
                "calendar_or_detail_url": source.get("url"),
                "access_status": source.get("access_status", "not_recorded"),
                "approval_evidence": source.get("approval_evidence"),
                "configured_policy": indexes.get("policy") if kind == "season_index" else daily.get("policy"),
                "mapped_venues": [
                    {"profile": target, "venue_id": profiles_by_name[target]["id"],
                     "region": profiles_by_name[target]["region"]}
                    for target in sorted(set(targets)) if target in profiles_by_name
                ],
                "unknown_venue_targets": sorted(set(targets) - set(profiles_by_name)),
                "mapping_status": "explicit" if targets else "unverified",
                "mapping_scope": "source" if kind == "season_index" else "adapter",
                "scan_status": check.get("status", check.get("outcome", "not_checked")),
                "last_attempt_at": check.get("last_attempt_at"),
                "last_success_at": check.get("last_success_at"),
                "diagnostic": check.get("diagnostic") or check.get("reason") or check.get("error"),
                "verified_scan_success": (
                    check.get("status") == "success" and check.get("current_scan_verified") is True
                    if kind == "season_index" else check.get("outcome") == "success"
                ),
                "terms_review": "not_attested_by_this_audit",
            })
    return {
        "source_evidence": evidence,
        "source_evidence_summary": {
            "configured_sources": len(evidence),
            "explicit_mapping": sum(r["mapping_status"] == "explicit" for r in evidence),
            "unverified_mapping": sum(r["mapping_status"] == "unverified" for r in evidence),
            "verified_scan_success": sum(r["verified_scan_success"] for r in evidence),
            "missing_attempt_timestamp": sum(not r["last_attempt_at"] for r in evidence),
        },
        "daily_missing_health": sorted(set(detail_keys) - set(daily_checks)) if daily_health is not None else None,
        "daily_stale_health": sorted(set(daily_checks) - set(detail_keys)) if daily_health is not None else None,
        "scope": "read_only_source_to_venue_mapping",
        "venues": len(venues),
        "index_sources": len(configured),
        "detail_sources": len(details),
        "regions": len({v["region"] for v in venues}),
        "duplicate_venue_ids": duplicates(ids),
        "duplicate_venue_profiles": duplicates(profiles),
        "duplicate_index_keys": duplicates(index_keys),
        "duplicate_detail_keys": duplicates(detail_keys),
        "duplicate_health_keys": duplicates(health_keys),
        "index_missing_explicit_mapping": index_missing_mapping,
        "unmapped_index_evidence": unmapped_index_evidence,
        "unmapped_index_review_summary": dict(sorted(Counter(
            row["review_disposition"] for row in unmapped_index_evidence
        ).items())),
        "index_stale_mapping": index_stale_mapping,
        "index_unknown_venue_targets": index_unknown_venues,
        "daily_unmapped_adapters": daily_unknown_adapters,
        "daily_unknown_venue_targets": daily_unknown_venues,
        "index_invalid_urls": invalid_urls,
        "index_missing_health": health_missing,
        "index_stale_health": health_stale,
        "checked_at": health.get("checked_at"),
        "note": (
            "Unmapped source does not imply an inoperative venue; "
            "no association is inferred or changed."
        ),
    }


def _mapping_review_disposition(check: dict) -> str:
    """Route evidence gaps without assigning a venue or claiming completeness."""
    classification = classify_index_scan(check)
    if classification == "future_programme_not_verified":
        return "await_official_programme"
    if classification == "verified_success":
        return "review_physical_venue_evidence"
    if classification == "not_checked":
        return "await_verified_scan"
    return "technical_diagnostic_review"


def _http_url(url: object) -> bool:
    if not isinstance(url, str):
        return False
    parsed = urlsplit(url)
    return parsed.scheme in ("https", "http") and bool(parsed.hostname)


def main() -> None:
    def load(relative: str) -> dict:
        return json.loads((ROOT / relative).read_text(encoding="utf-8"))
    result = audit(
        load("data/venue-directory.json"),
        load("data/season-index-config.json"),
        load("data/daily-source-config.json"),
        load("data/season-index-health.json"),
        daily_health=load("data/catalog-source-health.json"),
    )
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
