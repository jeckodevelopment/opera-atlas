"""Replay the bounded 2026 Rovigo editorial review, not a municipal HTML fetch."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone

from scripts.build_verified_catalog import official_local_time
from scripts.collect_candidate_details import OUTPUT as EVIDENCE, PUBLIC as PUBLIC_EVIDENCE
from scripts.daily_ingest import _write_atomic
from scripts.discover_season_indexes import OUTPUT as CANDIDATES, PUBLIC as PUBLIC_CANDIDATES, eligible
from scripts.publish_catalog_v2 import ROOT

REVIEW = ROOT / "data/rovigo-season-review-evidence.json"
KEY = "rovigo-sociale-opera-2026-27"
PREFIX = "https://www.comune.rovigo.it/teatrosociale/dettaglio-teatro/eventi/"
PIMPINONE_URL = PREFIX + "pimpinone"
PROGRAM_URL = PREFIX + "the-telephone"
REGION_URL = "https://www.culturaveneto.it/spettacoli/musica/c5282fa0-ff94-45e4-aeb5-d46e2ab956d6"
ORCHESTRA_URL = "https://www.filarmoniaveneta.it/evento/the-telephone-%C2%B7-trouble-in-tahiti/"
ISSUER_URL = "https://artbonus.gov.it/1319-comune-di-rovigo.html"
PARTS = [{"title": "The Telephone", "composer": "Gian Carlo Menotti"},
         {"title": "Trouble in Tahiti", "composer": "Leonard Bernstein"}]
HEADING = "The Telephone di Gian Carlo Menotti / Trouble in Tahiti di Leonard Bernstein"
SCHOOL = [{"date": "2026-12-11", "time": "11:00"},
          {"date": "2026-12-12", "time": "11:00"}]


def reviewed_cases(doc):
    if (doc.get("schema_version") != 1 or doc.get("city") != "Rovigo"
            or doc.get("season") != "2026/27"
            or doc.get("audit_reviewed_on") != "2026-12-07"
            or doc.get("official_repertoire_source_url") != ISSUER_URL):
        raise ValueError("unapproved Rovigo review")
    for title, venue, dates, clocks, proof_field, proof, url, parts in (
        ("Pimpinone", "Ridotto del Teatro Sociale", ["2026-11-26", "2026-11-28"],
         ["20:30", "18:00"], "institutional_schedule_url", REGION_URL, PIMPINONE_URL,
         [{"title": "Pimpinone", "composer": "Tomaso Albinoni"}]),
        ("The Telephone / Trouble in Tahiti", "Teatro Sociale", ["2026-12-13"],
         ["16:00"], "performing_partner_schedule_url", ORCHESTRA_URL, PROGRAM_URL, PARTS),
    ):
        matches = [r for r in doc["programmes"] if r.get("title") == title]
        if len(matches) != 1:
            raise ValueError("missing or duplicate Rovigo review")
        case = matches[0]
        if (case.get("actual_venue") != venue or case.get("performance_dates") != dates
                or case.get("performance_times") != clocks or case.get(proof_field) != proof
                or not eligible(KEY, url) or
                (url == PIMPINONE_URL and case.get("composer") != parts[0]["composer"])
                or (url == PROGRAM_URL and case.get("excluded_school_sessions") != SCHOOL)):
            raise ValueError("modified Rovigo public schedule or identity")
        yield url, proof, case, parts, [
            {"event_title": part["title"], "composer": part["composer"],
             "venue": venue, "date": day, "starts_at": official_local_time(day, clock)}
            for day, clock in zip(dates, clocks) for part in parts]


def apply(doc, candidates, evidence, *, now):
    cand = {x["id"]: dict(x) for x in candidates["candidates"]}
    observed = {x["candidate_id"]: dict(x) for x in evidence["evidence"]}
    for url, proof, case, parts, facts in reviewed_cases(doc):
        cid = "oa-index-" + hashlib.sha256((KEY + "|" + url).encode()).hexdigest()[:20]
        previous = cand.get(cid)
        if previous and (previous.get("source_key") != KEY or previous.get("official_url") != url):
            raise ValueError("conflicting Rovigo candidate")
        old = observed.get(cid)
        if old and (old.get("source_key") != KEY or old.get("source_url") != url):
            raise ValueError("conflicting Rovigo evidence")
        status = "needs_program_review" if url == PROGRAM_URL else "needs_editorial_review"
        if previous and previous.get("status") == "excluded_nonopera":
            raise ValueError("Rovigo genre conflicts with reviewed opera")
        cand[cid] = previous or {"id": cid, "source_key": KEY, "official_url": url,
                                 "status": "needs_review", "first_seen": now, "last_seen": now}
        if old and old.get("status") == status and old.get("event_facts") == facts:
            # Preserve stronger live evidence and avoid changing a checkpoint on replay.
            if url != PROGRAM_URL or (old.get("program_components") == PARTS
                                      and old.get("program_heading") == HEADING
                                      and old.get("program_heading_source_url") in (url, ORCHESTRA_URL)):
                continue
        if old and old.get("status") in ("needs_editorial_review", "needs_program_review"):
            raise ValueError("live Rovigo evidence disagrees with editorial review")
        record = {"candidate_id": cid, "source_key": KEY, "source_url": url,
                  "content_sha256": hashlib.sha256(json.dumps(case, sort_keys=True,
                      ensure_ascii=False, separators=(",", ":")).encode()).hexdigest(),
                  "content_hash_scope": "reviewed_schedule_not_municipal_html",
                  "reviewed_on": doc["audit_reviewed_on"], "status": status, "event_facts": facts,
                  "corroboration": {"method": "reviewed_issuer_repertoire_and_public_schedule",
                      "official_event_page_retrieved": False, "issuer_url": ISSUER_URL,
                      "schedule_source_url": proof, "reviewed_on": doc["audit_reviewed_on"]}}
        if url == PROGRAM_URL:
            record.update(program_heading=HEADING, program_heading_source_url=ORCHESTRA_URL,
                          program_components=parts)
            record["corroboration"]["excluded_school_sessions"] = SCHOOL
        observed[cid] = record
    return ({**candidates, "candidates": sorted(cand.values(), key=lambda x: x["id"])},
            {**evidence, "evidence": sorted(observed.values(), key=lambda x: x["candidate_id"])})


def main():
    read = lambda path: json.loads(path.read_text(encoding="utf-8"))
    candidates, evidence = apply(read(REVIEW), read(CANDIDATES), read(EVIDENCE),
                                 now=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    for path, value in ((CANDIDATES, candidates), (PUBLIC_CANDIDATES, candidates),
                        (EVIDENCE, evidence), (PUBLIC_EVIDENCE, evidence)):
        _write_atomic(path, value)


if __name__ == "__main__":
    main()
