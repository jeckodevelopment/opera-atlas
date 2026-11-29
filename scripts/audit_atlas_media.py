"""Produce a per-source editorial queue. Never approve copying from a credit alone."""
from __future__ import annotations
import argparse
from collections import Counter
import json
from pathlib import Path
from urllib.parse import quote

from scripts.stage_atlas_media import ROOT, MEDIA_PATHS
from scripts.refresh_composer_portraits import atomic_json


def review_queue(root, report):
    by_url = {}
    def visit(obj, composer_id=None, program=None):
        if isinstance(obj, list):
            for value in obj:
                visit(value, composer_id, program)
        elif isinstance(obj, dict):
            if isinstance(obj.get("id"), str) and obj["id"].startswith("oa-p-") and isinstance(obj.get("components"), list):
                program = {"program_id":obj["id"], "component_titles":[c["title"] for c in obj["components"] if isinstance(c,dict) and isinstance(c.get("title"),str)]}
            for key in ("image_url", "photo_url", "url"):
                url = obj.get(key)
                if isinstance(url, str) and url in report["external_review"]:
                    by_url.setdefault(url, []).append({
                        k: obj[k] for k in ("id", "work_id", "name", "title", "alt", "photo_alt",
                                           "source_url", "photo_source_url", "author", "photo_credit",
                                           "credit", "license", "photo_license", "license_url",
                                           "rights_source_url", "rights_evidence", "usage", "media_kind",
                                           "preserve_integrity", "verified") if k in obj} | ({"composer_id":composer_id} if composer_id else {}) | (program or {}))
            for key, value in obj.items():
                if isinstance(value, (dict, list)):
                    visit(value, key if key.startswith("oa-c-") else composer_id, program)
    for name in MEDIA_PATHS:
        path = root / name
        if path.is_file():
            visit(json.loads(path.read_text()))
    path = root / "data/media-replacement-candidates.json"
    registry = json.loads(path.read_text()) if path.is_file() else {}
    alternatives = registry.get("commons", {})
    external_alternatives = registry.get("external", {})

    def options_for(items):
        return [{**candidate, "acquisition_status": report["entries"].get(candidate["file"], {}).get("status","not_attempted")}
                for candidate in items]
    commons = {}
    for name, record in sorted(report["entries"].items()):
        if name.startswith("external:") or record["status"] == "staged":
            continue
        if all(o.startswith("review_candidate:") for o in record["origins"]):
            continue
        options = options_for(alternatives.get(name, []))
        commons[name] = {"source": "https://commons.wikimedia.org/wiki/File:" + quote(name.replace(" ", "_")),
                         "origins": record["origins"], "status": record["status"], "reason": record.get("reason"),
                         "evidence": record.get("rights_audit", {}), "attempts": record.get("attempts", []),
                         "alternatives": options, "decision": "review_before_copy"}
    external = {}
    for url, origins in sorted(report["external_review"].items()):
        records = by_url.get(url, [])
        if "Teatro-Sanbapolis_reference.jpg" in url and "flyimg.opencityitalia.it/" in url:
            action = "already_local_verify_reference"
        elif url == "https://www.comune.palermo.it/wp-content/uploads/2025/01/ed028fbe-7149-4fc8-8f34-9f0fd415ffb6.jpg" and any(r.get("rights_evidence") == "municipal_cc_by_4_0_terms" for r in records):
            action = "institutional_license_candidate"
        elif any(r.get("media_kind") == "archival_document" and r.get("verified") is True for r in records):
            action = "document_page_candidate"
        elif any(r.get("preserve_integrity") is True for r in records):
            action = "restricted_editorial_review_no_conversion"
        else:
            action = "permission_or_open_alternative_required"
        institutional = report.get("institutional_review", {}).get(url, {})
        if institutional.get("status") == "staged":
            action = "institutional_public_staged"
        elif institutional.get("status") == "site_only_validated":
            action = "institutional_site_only_validated"
        options = options_for(external_alternatives.get(url, []))
        external[url] = {"origins": origins, "records": records, "decision": action,
                         "alternatives": options,
                         "acquisition": institutional, "copy_allowed": institutional.get("status") == "staged"}
    documents = {name: {k: record[k] for k in ("status","phase","reason","detail","url_diagnostic","document_page","document_page_count","document_sha1","source_url") if k in record}
                 for name, record in sorted(report["entries"].items()) if name.endswith(".pdf")}
    return {"schema_version": 1, "commons": commons, "external": external, "documents": documents,
            "summary": {"commons": len(commons), "external": len(external),
                        "document_status": dict(Counter(r["status"] for r in documents.values())),
                        "commons_with_ready_alternative": sum(any(x["acquisition_status"]=="staged" for x in r["alternatives"]) for r in commons.values()),
                        "external_with_ready_alternative": sum(any(x["acquisition_status"]=="staged" for x in r["alternatives"]) for r in external.values()),
                        "external_decisions": dict(Counter(r["decision"] for r in external.values())),
                        "commons_reasons": dict(Counter(r["reason"] or "unknown" for r in commons.values()))}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = review_queue(args.root, json.loads(args.report.read_text()))
    atomic_json(args.output, result)
    print(json.dumps(result["summary"], ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
