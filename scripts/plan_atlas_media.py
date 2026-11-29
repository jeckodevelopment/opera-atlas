"""Build a non-deploying, deterministic media resolution preview from the durable archive."""
from __future__ import annotations
import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.archive_atlas_media import manifest, validate
from scripts.refresh_composer_portraits import atomic_json
from scripts.stage_atlas_media import ROOT, inventory


def build(root, archive, audit):
    entries = manifest(archive / "media-manifest.json")
    candidates = json.loads((root/"data/media-replacement-candidates.json").read_text())
    chosen = json.loads((root/"data/media-resolution-selections.json").read_text())
    if candidates.get("schema_version") != 1 or chosen.get("schema_version") != 1:
        raise ValueError("Unknown selection schema")
    if not entries:
        raise ValueError("Missing durable media archive")
    # Validate referenced file bytes and license/provenance before planning any local URL.
    checked = set()
    def asset(key):
        record = entries[key]
        if key not in checked:
            validate(record, archive, decode=False)
            checked.add(key)
        return {**record, "archive_key":key}
    inventory_rows = inventory(root)
    resolutions = {"commons":{}, "external":{}}
    credits = {}
    def select(group, source, row):
        chosen_row = chosen.get(group,{}).get(source)
        if not chosen_row:
            return None
        options = [o for o in candidates.get(group,{}).get(source,[]) if o["file"] == chosen_row["file"]]
        if len(options) != 1 or not chosen_row.get("alt") or not chosen_row.get("kind"):
            raise ValueError("Invalid editorial selection: "+source)
        if group == "external":
            identities = [k for k in ("composer_id","work_id","program_id") if chosen_row.get(k)]
            if len(identities) != 1:
                return {"status":"identity_review", "reason":"Exactly one entity ID required"}
            identity = identities[0]
            expected = chosen_row[identity]
            matched = [r for r in row.get("records", []) if r.get(identity) == expected]
            if options[0].get(identity) != expected or not matched:
                return {"status":"identity_review", "reason":"Entity ID not confirmed in current audit"}
            if identity == "composer_id":
                archival = (chosen_row["kind"] == "archival_document"
                            and any(r.get("media_kind") == "archival_document" and r.get("verified") is True for r in matched))
                # Individually reviewed photograph, identified by its source caption.
                documentary = (expected == "oa-c-000058"
                               and chosen_row["file"] == "EEG piano duel.jpg"
                               and chosen_row["kind"] == "documentary_photo"
                               and options[0].get("kind") == "documentary_photo"
                               and any(r.get("name") == "Orazio Sciortino" and r.get("media_kind") == "portrait" for r in matched))
                if not (archival or documentary):
                    return {"status":"identity_review", "reason":"Verified composer media not confirmed"}
            if identity == "program_id":
                component = chosen_row.get("component_title")
                if (chosen_row["kind"] != "historical_program_component"
                        or options[0].get("kind") != chosen_row["kind"]
                        or not component or options[0].get("component_title") != component
                        or not any(component in r.get("component_titles", []) for r in matched)):
                    return {"status":"identity_review", "reason":"Program component not confirmed"}
        if chosen_row["file"] not in entries:
            return {"status":"unresolved","reason":"Selected alternative not in durable archive"}
        return {"status":"alternative_ready","asset":asset(chosen_row["file"]),
                **{k:v for k,v in chosen_row.items() if k != "file"}}
    for group, source_group in (("commons","commons"),("external","external_review")):
        for source, origins in inventory_rows[source_group].items():
            if group == "commons" and all(o.startswith("review_candidate:") for o in origins):
                continue
            row = audit.get(group,{}).get(source,{})
            original_key = source if group == "commons" else next(
                (k for k,v in entries.items() if k.startswith("external:") and v.get("original_url")==source), None)
            if original_key in entries:
                result = {"status":"original_ready","asset":asset(original_key)}
            else:
                result = select(group,source,row)
                if result is None:
                    # No remote fallback and no automatic approval of press material.
                    result = {"status":"unresolved","reason":row.get("decision") or row.get("reason") or "Review required"}
                    if row.get("decision") == "already_local_verify_reference":
                        result = {"status":"local_reference_review","reason":"Confirm local file and existing credits before release"}
            result["origins"] = origins
            resolutions[group][source] = result
            if "asset" in result:
                # Do not merge distinct source/license records solely by byte hash.
                record = result["asset"]
                key = record["archive_key"]
                credit = credits.setdefault(key, {k:record[k] for k in
                    ("path","source_url","author","license","license_url","credit","modifications")})
                if record.get("rights_source_url"):
                    credit["rights_source_url"] = record["rights_source_url"]
                credit.setdefault("uses",[]).append({"source":source,"group":group,"origins":origins})
    register_path = root / "data/media-rights-pending.json"
    register = json.loads(register_path.read_text()) if register_path.is_file() else {}
    pending = {"commons": {}, "external": {}}
    for group, records in resolutions.items():
        for source, result in records.items():
            if "asset" in result:
                continue
            review = register.get(group, {}).get(source)
            pending[group][source] = {"status": result["status"], "reason": result.get("reason"),
                                       "review": review or {"decision":"review_required"},
                                       "origins": result["origins"]}
    summary = {group:dict(Counter(r["status"] for r in records.values())) for group,records in resolutions.items()}
    return {"schema_version":1,"release_enabled":False,"summary":summary,
            "resolutions":resolutions,"credits":credits,"pending_rights":pending}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,default=ROOT)
    p.add_argument("--archive",type=Path,required=True)
    p.add_argument("--audit",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    args = p.parse_args()
    report = build(args.root,args.archive,json.loads(args.audit.read_text()))
    atomic_json(args.output,report)
    print(json.dumps(report["summary"],ensure_ascii=False,sort_keys=True))


if __name__=="__main__":
    main()
