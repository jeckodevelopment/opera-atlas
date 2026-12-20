"""Publish the narrowly reviewed Pordenone and Sabbioneta corrections offline."""
import json
from datetime import date

from scripts.auto_catalogue import promote, SOURCE_ALLOWLIST
from scripts.build_verified_catalog import MANIFEST, TIME_EVIDENCE, validate_auto_sources, validate_time_evidence
from scripts.collect_candidate_details import OUTPUT as DETAILS
from scripts.discover_season_indexes import OUTPUT as INDEX
from scripts.publish_catalog_v2 import REGISTRY, assemble
from scripts.daily_ingest import _write_atomic
from scripts.review_pordenone_udine import (
    PORDENONE, REDUCTION_KEY, reviewed_evidence, exclude_reduction)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def main():
    original, registry = read(MANIFEST), read(REGISTRY)
    facts, registry, removed = exclude_reduction(original, registry)
    candidates = read(INDEX)
    evidence = reviewed_evidence(read(DETAILS), candidates)
    evidence["evidence"] = [e for e in evidence["evidence"]
                             if e.get("source_url") in PORDENONE]
    selected = {"candidates": [c for c in candidates["candidates"]
                                if c.get("official_url") in PORDENONE]}
    urls = read(SOURCE_ALLOWLIST)["urls"]
    after, ids, urls, report = promote(facts, registry, evidence, selected, urls, today=date.today())
    # Never publish a partial batch or unrelated changes.
    expected = {(title, "Pordenone", day, clock)
                for title, _, day, clock in PORDENONE.values()}
    observed = {(p["title"], p["municipality"], day, clock)
                for p in after["productions"] for day, clock in p["dates"]
                if p["municipality"] == "Pordenone"}
    if not expected <= observed:
        raise ValueError(f"Unpublished reviewed dates: {expected - observed}; {report}")
    before_other = {p["key"]: p for p in facts["productions"]
                    if p["municipality"] != "Pordenone"}
    after_other = {p["key"]: p for p in after["productions"]
                   if p["municipality"] != "Pordenone"}
    if before_other != after_other:
        raise ValueError("Unexpected unrelated catalog changes")
    times = read(TIME_EVIDENCE)
    if removed:
        times["times"].pop(REDUCTION_KEY + "|2026-11-14", None)
    validate_auto_sources(urls)
    validate_time_evidence(after, times)
    assemble(after, ids, approved_extra=set(urls), time_evidence=times)
    _write_atomic(MANIFEST, after)
    _write_atomic(REGISTRY, ids)
    _write_atomic(SOURCE_ALLOWLIST, {"schema_version": 1, "urls": urls})
    _write_atomic(TIME_EVIDENCE, times)
    print(json.dumps({"reviewed_dates": len(expected), "withdrawn": removed}))


if __name__ == "__main__":
    main()
