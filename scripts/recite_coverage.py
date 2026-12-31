"""Measure published vs independently observed official showtimes by venue.

The denominator is *observed to date*, not proof of an exhaustive season.
Source production URLs alone are never counted as performances.
"""
from __future__ import annotations

import argparse
import json
import re
import unicodedata
from collections import defaultdict
from urllib.parse import urlsplit

from scripts.build_verified_catalog import MANIFEST
from scripts.publish_catalog_v2 import REGISTRY, ROOT, payload

EVIDENCE = ROOT / "data/candidate-detail-evidence.json"
OUT = ROOT / "public/catalog/recite-coverage.json"
CANDIDATES = ROOT / "data/season-index-candidates.json"
PROGRAMS = ROOT / "public/catalog/programs.json"
REGIO_REVIEW = ROOT / "data/regio-torino-reviewed-schedule.json"

# Aliases are local to the physical city, never global theatre names.
ALIASES = {
    ("torino", "teatro regio di torino"): "teatro regio",
    ("bologna", "teatro comunale"): "teatro comunale di bologna",
    ("bologna", "teatro comunale bologna"): "teatro comunale di bologna",
    ("mantova", "teatro sociale"): "teatro sociale di mantova",
    ("savona", "teatro chiabrera"): "teatro gabriello chiabrera",
}


def canonical(value: str) -> str:
    value = unicodedata.normalize("NFKD", value.casefold())
    value = "".join(c for c in value if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", " ", value).strip()


def venue_pair(city: str, venue: str) -> tuple[str, str]:
    city_key, name_key = canonical(city), canonical(venue)
    return city_key, ALIASES.get((city_key, name_key), name_key)


def normalized_url(value: str) -> str:
    parsed = urlsplit(value)
    return (parsed.hostname or "").lower().removeprefix("www.") + parsed.path.rstrip("/").lower()


def detect(published: dict, observations: dict, programs: dict | None = None, candidates: dict | None = None, registry: dict | None = None) -> dict:
    # Only confirmed official dates with an identified physical venue qualify.
    # Index candidate count is NOT a performance count.
    state = defaultdict(lambda: {"published": set(), "observed": set(),
                                 "name": "", "city": "", "region": "",
                                 "independent_evidence": 0,
                                 "reviewed_schedule": set(),
                                 "ambiguous": 0})
    # Reuse the canonical acquisition resolver, including touring and offsite
    # venues. Do not allocate IDs or change the registry in this report.
    from scripts.auto_catalogue import VENUE_BY_SOURCE, verified_venue

    registry = registry or {"venues": {}, "stagings": {}}
    known = defaultdict(set)
    url_venues = defaultdict(set)
    records = {}
    published_stagings = {}
    reviewed_corrections = registry.get("reviewed_venue_corrections", {})

    def register(city, venue, region="", venue_id=None):
        pair = venue_pair(city, venue)
        key = venue_id or "local:" + "|".join(pair)
        records.setdefault(key, (city, venue, region))
        known[pair].add(key)
        return key

    for record in registry["venues"].values():
        key = register(record["city"], record["name"], record["region"], record["id"])
        if record.get("display_name"):
            known[venue_pair(record["city"], record["display_name"])].add(key)

    def locate(city, venue, region=""):
        matches = known[venue_pair(city, venue)]
        if len(matches) == 1:
            return next(iter(matches))
        return register(city, venue, region)

    def row_for(key):
        city, name, region = records[key]
        row = state[key]
        row["name"], row["city"], row["region"] = name, city, region
        return row

    for p in published["productions"]:
        stage = registry.get("stagings", {}).get(p.get("key"), {})
        key = stage.get("venue_id")
        if key not in records:
            key = locate(p["municipality"], p["venue"], p["region"])
        if p.get("source_url"):
            url_venues[normalized_url(p["source_url"])].add(key)
        s = row_for(key)
        if stage.get("id"):
            published_stagings[stage["id"]] = (p, key)
        for day, hour in p["dates"]:
            token = (day, hour or "")
            s["published"].add(token)
    # Composite programmes are one ticketed performance, not one per work.
    # Include already-published programme dates in the coverage numerator.
    for program in (programs or {}).get("programs", []):
        venue = program.get("venue")
        if not venue:
            continue
        key = locate(program.get("municipality", ""), venue, program.get("region", ""))
        for url in {program.get("source_url"),*program.get("ticket_source_urls",{}).values()}:
            if url:url_venues[normalized_url(url)].add(key)
        s = row_for(key)
        for performance in program.get("performances", []):
            day = performance.get("local_date")
            stamp = performance.get("starts_at")
            if not isinstance(day, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", day):
                continue
            hour = stamp[11:16] if isinstance(stamp, str) and stamp.startswith(day + "T") else ""
            dated = {(d, h) for d, h in s["published"] if d == day}
            if (day, hour) in dated:
                continue
            if len(dated) == 1 and ((day, "") in dated or not hour):
                s["published"].difference_update(dated)
            s["published"].add((day, hour))
    # The same official performance can be found more than once or in a
    # multi-work programme: key by venue/date/time, not work title.
    excluded = {item["id"] for item in (candidates or {}).get("candidates", [])
                if item.get("status") == "excluded_nonopera"}
    for page in observations.get("evidence", []):
        if page.get("candidate_id") in excluded:
            continue
        if page.get("status") in {"excluded_nonopera", "invalid_source"}:
            continue
        seen = set()
        from scripts.reviewed_dated_exclusions import excludes_fact
        for fact in page.get("event_facts", []):
            if excludes_fact(page,fact):continue
            venue, day = fact.get("venue"), fact.get("date")
            timestamp = fact.get("starts_at")
            if not venue or not day or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", day):
                continue
            if timestamp and not timestamp.startswith(day + "T"):
                continue
            source_key = page.get("source_key") or ""
            city = fact.get("municipality") or fact.get("city") or ""
            key = None
            # Historical TCBO checkpoints used the short venue label.
            # Apply exactly the same source-bound normalization as acquisition.
            if source_key in ("bologna-comunale-opera-2026", "bologna-comunale-opera-2027"):
                from opera_atlas.bologna_detail_parser import normalize_event_fact
                fact = normalize_event_fact(fact)
                venue = fact["venue"]
            resolved = verified_venue(source_key, [fact], registry)
            if resolved:
                resolved_city, resolved_name, record = resolved
                if not city or canonical(city) == canonical(resolved_city):
                    key = record["id"] if record else locate(resolved_city, resolved_name)
            elif source_key not in VENUE_BY_SOURCE:
                if city:
                    key = locate(city, venue, fact.get("region") or "")
                else:
                    # An exact published production URL and matching venue
                    # name can identify legacy evidence from another adapter.
                    matching = {k for k in url_venues.get(normalized_url(page.get("source_url") or ""), set())
                                if venue_pair(records[k][0], venue) ==
                                venue_pair(records[k][0], records[k][1])}
                    if len(matching) == 1:
                        key = next(iter(matching))
                    elif not source_key:
                        # Compatibility for callers supplying anonymous
                        # observations: only an unambiguous known name.
                        matching = {k for k, (c, n, _) in records.items()
                                    if c and venue_pair(c, venue) == venue_pair(c, n)}
                        if len(matching) == 1:
                            key = next(iter(matching))
            if key is None:
                # Do not silently drop a date or credit a homonym. Keep
                # unresolved evidence separately for explicit review.
                key = "unresolved:" + source_key + "|" + canonical(venue)
                records.setdefault(key, ("", venue, ""))
            hour = timestamp[11:16] if timestamp else ""
            token = (day, hour)
            # An explicitly reviewed correction of a historical observation
            # may supersede its former venue. Match the exact observation,
            # source, work, reviewed slot and still-published destination.
            # Do not infer reassignment from URL or city alone: an unreviewed
            # conflicting venue or changed date/clock must remain visible.
            correction=reviewed_corrections.get(page.get("candidate_id"),{})
            target=published_stagings.get(correction.get("staging_id"))
            if (target and correction.get("source_key")==source_key
                    and correction.get("source_url")==page.get("source_url")
                    and correction.get("previous_venue_id")==key
                    and list(token) in correction.get("slots",[])):
                production,destination=target
                if (destination==correction.get("venue_id")
                        and production.get("source_url")==page.get("source_url")
                        and fact.get("event_title") and fact.get("composer")
                        and canonical(fact["event_title"])==canonical(production.get("title",""))
                        and canonical(fact["composer"])==canonical(production.get("composer",""))
                        and list(token) in production["dates"]):
                    key=destination
            s = row_for(key)
            if (key, token) in seen:
                continue
            seen.add((key, token))
            s["observed"].add(token)
            if page.get("status") == "reviewed_official_schedule":
                s["reviewed_schedule"].add(token)
            s["independent_evidence"] += 1
    rows = []
    for key, s in state.items():
        published_dates = s["published"]
        remaining = set(s["observed"])
        # Same exact showtime is definitively the same recita. If the
        # published record lacks time and there is exactly one candidate
        # on that day, it can safely be reconciled by date.
        for day, hour in sorted(published_dates):
            if (day, hour) in remaining:
                remaining.remove((day, hour))
                continue
            options = [v for v in remaining if v[0] == day]
            if not hour and len(options) == 1:
                remaining.remove(options[0])
            elif hour and (day, "") in remaining:
                remaining.remove((day, ""))
        found = len(published_dates) + len(remaining)
        posted = len(published_dates)
        if not found:
            continue
        rows.append({
            "venue_key": key,
            "venue": s["name"],
            "city": s["city"] or None,
            "region": s["region"] or None,
            "published": posted,
            "found": found,
            "missing": len(remaining),
            "percent": round(100 * posted / found, 1),
            "independent_observations": len(s["observed"]),
            "scope": ("unresolved_venue_identity" if key.startswith("unresolved:")
                      else "observed_official_dates_not_full_season"),
            "source_evidence": ("official_candidate_detail_reviewed_schedule_and_published"
                                if s["reviewed_schedule"] else "official_candidate_detail_and_published"),
        })
    rows.sort(key=lambda row: (row["city"] or "zz", row["venue"]))
    return {
        "schema_version": 1,
        "reviewed_on": published["reviewed_on"],
        "definition": "Published / distinct official showtimes found so far. Not a guarantee of complete season coverage.",
        "venues": rows,
    }


def regio_review_observations(review: dict, historical: dict) -> list[dict]:
    """Independently reviewed official calendars, not simulated crawler output."""
    from scripts.build_verified_catalog import approved_historical_h1, official_local_time
    base = "https://www.teatroregio.torino.it/opera-e-balletto-2026-2027/"
    slugs = {"cavalleria-rusticana", "la-boheme", "iris", "edgar",
             "la-traviata", "salome", "carmen", "evgenij-onegin"}
    if (review.get("schema_version") != 1 or review.get("city") != "Torino"
            or review.get("venue") != "Teatro Regio" or review.get("venue_id") != "oa-v-000001"
            or review.get("season") != "2026-2027"
            or review.get("evidence_kind") != "manual_review_of_official_detail_calendars"
            or review.get("season_source_url") != "https://www.teatroregio.torino.it/calendario/opera"):
        raise ValueError("invalid Regio independent review")
    records = review["records"]
    if {r["source_url"] for r in records} != {base + slug for slug in slugs} or len(records) != len(slugs):
        raise ValueError("unexpected Regio reviewed programme")
    rows = []
    def add(url, title, composer, dates):
        if not title or not composer or len(set(map(tuple, dates))) != len(dates):
            raise ValueError("ambiguous reviewed dates")
        rows.append({"source_key": "reviewed-regio-torino-audit",
                     "source_url": url, "status": "reviewed_official_schedule",
                     "event_facts": [{"city": "Torino", "region": "Piemonte", "venue": "Teatro Regio",
                                      "event_title": title, "composer": composer,
                                      "date": day, "starts_at": official_local_time(day, hour)}
                                     for day, hour in dates]})
    for r in records:
        if not all("2026-10-01" <= day <= "2027-06-30" for day, _ in r["dates"]):
            raise ValueError("outside reviewed Regio season")
        add(r["source_url"], r["title"], r["composer"], r["dates"])
    if sum(len(r["event_facts"]) for r in rows) != 64:
        raise ValueError("unexpected number of reviewed main-stage slots")
    # The historical registry is separately validated by the canonical
    # publisher. Ordinary dates and age-restricted public tickets remain
    # distinct in its provenance; school/family performances are not added.
    approved = approved_historical_h1()
    for r in historical["records"]:
        if r.get("city") != "Torino" or r.get("venue_id") != "oa-v-000001":
            continue
        entry = approved.get(r["source_url"])
        if not entry or entry["canonical_title"] != r["title"] or entry["composer"] != r["composer"]:
            raise ValueError("unapproved historical Regio observation")
        add(r["source_url"], r["title"], r["composer"], entry["dates"])
    return rows


def publish(check: bool = False) -> dict:
    published = json.loads(MANIFEST.read_text(encoding="utf-8"))
    observations = json.loads(EVIDENCE.read_text(encoding="utf-8"))
    review = json.loads(REGIO_REVIEW.read_text(encoding="utf-8"))
    historical = json.loads((ROOT / "data/historical-2026-official-evidence.json").read_text(encoding="utf-8"))
    observations["evidence"].extend(regio_review_observations(review, historical))
    programs = json.loads(PROGRAMS.read_text(encoding="utf-8"))
    candidates = json.loads(CANDIDATES.read_text(encoding="utf-8"))
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    report = detect(published, observations, programs, candidates, registry)
    expected = payload(report)
    if check:
        if not OUT.exists() or OUT.read_bytes() != expected:
            raise ValueError("Recite coverage feed is out of sync")
    else:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_bytes(expected)
    return report


def main() -> None:
    args = argparse.ArgumentParser()
    args.add_argument("--check", action="store_true")
    opts = args.parse_args()
    report = publish(check=opts.check)
    print(json.dumps({"venues": len(report["venues"]),
                      "published": sum(x["published"] for x in report["venues"]),
                      "found": sum(x["found"] for x in report["venues"])}))


if __name__ == "__main__":
    main()
