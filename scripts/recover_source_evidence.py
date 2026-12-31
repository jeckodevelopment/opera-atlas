"""Transfer committed review evidence between runners without replaying stale canon.

Transfer review registries and completed season health, not canonical IDs. Merge row-wise against the
original base, keeping upstream edits and withholding conflicts. Changes to
scanner code or the relevant source policy require fresh review. The handoff
artifact remains available even when automatic import is unsafe.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path

from scripts.daily_ingest import _write_atomic
from scripts.discover_season_indexes import (
    CONFIG, HEALTH, OUTPUT as INDEX, PUBLIC as INDEX_PUBLIC,
    validate_config, eligible, classify, reviewed_source_urls,
)
from scripts.collect_candidate_details import OUTPUT as EVIDENCE, PUBLIC as EVIDENCE_PUBLIC
from scripts.publish_catalog_v2 import ROOT
from scripts.safe_push_catalog import EVIDENCE_NON_INPUT_FILES, git

REGISTRIES=(("candidates","id",INDEX,INDEX_PUBLIC),
            ("evidence","candidate_id",EVIDENCE,EVIDENCE_PUBLIC))


def read_at(revision, path):
    return json.loads(git(ROOT,"show",f"{revision}:{path.relative_to(ROOT).as_posix()}").stdout)


def indexed(document, field, key):
    if document.get("schema_version")!=1 or not isinstance(document.get(field),list):
        raise ValueError("invalid review registry")
    rows={}
    for row in document[field]:
        ident=row[key]
        if not isinstance(ident,str) or ident in rows:
            raise ValueError("invalid or duplicate review identity")
        rows[ident]=row
    return rows


def delta(before, after, field, key):
    old=indexed(before,field,key)
    new=indexed(after,field,key)
    return [{"before":old.get(ident),"after":row}
            for ident,row in sorted(new.items()) if old.get(ident)!=row]


def export(base, path):
    head=git(ROOT,"rev-parse","HEAD").stdout.strip()
    if git(ROOT,"merge-base","--is-ancestor",base,head,check=False).returncode:
        # A safe rebase can change the original checkout ancestry. The
        # original base still identifies the common observed input.
        base=git(ROOT,"merge-base",base,head).stdout.strip()
    bundle={"schema_version":1,"base":base,"head":head,
            "config":read_at(head,CONFIG),"changes":{}}
    for field,key,local,_ in REGISTRIES:
        bundle["changes"][field]=delta(read_at(base,local),read_at(head,local),field,key)
    # Include the committed diagnostic snapshot even when no new candidate
    # or detail rows exist. A conflict at publication must not lose a real scan.
    before_health, observed_health = read_at(base, HEALTH), read_at(head, HEALTH)
    if before_health != observed_health:
        bundle["season_health"] = observed_health
    ready=any(bundle["changes"].values()) or "season_health" in bundle
    if ready:
        _write_atomic(path,bundle)
    output=os.environ.get("GITHUB_OUTPUT")
    if output:
        with open(output,"a",encoding="utf-8") as stream:
            stream.write(f"ready={str(ready).lower()}\n")
    print(json.dumps({"handoff_ready":ready,
                      "changes":{k:len(v) for k,v in bundle["changes"].items()},
                      "has_season_health":"season_health" in bundle}))


def recover(bundle, config, candidates, evidence, *, reviewed, compatible=True):
    """Return updated review documents and counts; never delete existing rows."""
    if bundle.get("schema_version")!=1:
        raise ValueError("invalid evidence handoff")
    current={x["key"]:x for x in validate_config(config)}
    original={x["key"]:x for x in validate_config(bundle["config"], require_complete=False)}
    c=indexed(candidates,"candidates","id")
    e=indexed(evidence,"evidence","candidate_id")
    report={"imported_candidates":0,"imported_evidence":0,"withheld":0}
    changes=bundle["changes"]

    from opera_atlas.reobservations import valid_observation
    def allowed(row, url_field, id_field):
        key=row.get("source_key")
        url=row.get(url_field)
        ident=row.get(id_field)
        return (compatible and key in current and current[key]==original.get(key)
                and current[key]["access_status"]=="approved"
                and isinstance(url,str) and eligible(key,url)
                and (ident=="oa-index-"+hashlib.sha256((key+"|"+url).encode()).hexdigest()[:20]
                     or valid_observation(row if id_field=="id" else c.get(ident,{}),c)))

    for change in changes["candidates"]:
        row=change["after"]
        ident=row["id"]
        existing=c.get(ident)
        if existing==row:
            continue
        if not allowed(row,"official_url","id") or existing!=change["before"]:
            report["withheld"]+=1
            continue
        # Never inherit a stale canonical classification from a local
        # promotion whose permanent IDs have not reached main.
        c[ident]={**row,"status":("needs_review" if row.get("reobserves") else
                                classify(row["source_key"],row["official_url"],reviewed))}
        report["imported_candidates"]+=1

    for change in changes["evidence"]:
        row=change["after"]
        ident=row["candidate_id"]
        existing=e.get(ident)
        if existing==row:
            continue
        candidate=c.get(ident,{})
        if (not allowed(row,"source_url","candidate_id") or existing!=change["before"]
                or candidate.get("source_key")!=row["source_key"]
                or candidate.get("official_url")!=row["source_url"]
                or candidate.get("status") not in ("needs_review","already_catalogued")):
            report["withheld"]+=1
            continue
        e[ident]=row
        report["imported_evidence"]+=1
    return ({"schema_version":1,"candidates":[c[k] for k in sorted(c)]},
            {"schema_version":1,"evidence":[e[k] for k in sorted(e)]},report)


def recover_health(bundle, config, current_health, candidates, *, reviewed, changed):
    """Reuse the completed source observations without replaying candidate edits.

    Old handoff artifacts without health remain supported. An incompatible
    scanner/configuration leaves the current diagnostic snapshot untouched.
    """
    from scripts.replay_source_health import compatible_inputs, replay
    observed = bundle.get("season_health")
    if observed is None:
        return current_health, {"source_observations_replayed": 0}
    if config != bundle["config"] or not compatible_inputs(changed):
        return current_health, {"source_observations_replayed": 0,
                                "season_health_withheld": "source_input_changed"}
    try:
        # Candidate recovery has already resolved row conflicts; do not run
        # its edits a second time. Recompute pending counts from latest state.
        health, _, report = replay(config, current_health, observed,
                                   candidates, candidates, candidates, reviewed=reviewed)
    except ValueError:
        return current_health, {"source_observations_replayed": 0,
                                "season_health_withheld": "invalid_or_incomplete_health"}
    return health, {"source_observations_replayed": report["source_observations_replayed"]}


def compatible_evidence_inputs(changed):
    return not any((p.startswith(("scripts/", "opera_atlas/"))
                    and p not in EVIDENCE_NON_INPUT_FILES) or p in (
        "data/reviewed-performance-decisions.json", "data/rovigo-reviewed-additional-productions.json",
        "data/corroborated-performance-config.json") for p in changed)


def import_handoff(path):
    bundle=json.loads(path.read_text(encoding="utf-8"))
    # Compare against the actual acquisition code, not just its start date.
    # No stale parser output is replayed after a scanner or policy code change.
    import re
    head=bundle.get("head","")
    base=bundle.get("base","")
    if not all(isinstance(x,str) and re.fullmatch(r"[a-f0-9]{40}",x) for x in (head,base)):
        raise ValueError("invalid handoff revisions")
    # The local acquisition head may not exist on the new runner; compare
    # the original checkout revision (known on main) with current code.
    git(ROOT,"fetch","--no-tags","origin",base)
    changed=git(ROOT,"diff","--name-only",base,"HEAD").stdout.splitlines()
    evidence_code_changed = not compatible_evidence_inputs(changed)
    def read(p):
        return json.loads(p.read_text(encoding="utf-8"))
    config, reviewed = read(CONFIG), reviewed_source_urls()
    candidates,evidence,report=recover(bundle,config,read(INDEX),read(EVIDENCE),
                                      reviewed=reviewed,compatible=not evidence_code_changed)
    if report["imported_candidates"]:
        _write_atomic(INDEX,candidates)
        _write_atomic(INDEX_PUBLIC,candidates)
    if report["imported_evidence"]:
        _write_atomic(EVIDENCE,evidence)
        _write_atomic(EVIDENCE_PUBLIC,evidence)
    current_health = read(HEALTH)
    health, health_report = recover_health(bundle, config, current_health, candidates,
                                           reviewed=reviewed, changed=changed)
    if health != current_health:
        _write_atomic(HEALTH, health)
    report.update(health_report)
    if report.get("season_health_withheld"):
        print("::warning::Completed season health not replayed; original handoff artifact retained.")
    if report["withheld"]:
        print("::warning::Some deferred observations need review; original handoff artifact retained.")
    print(json.dumps(report))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode",choices=("export","import"))
    parser.add_argument("--file",type=Path,required=True)
    parser.add_argument("--base")
    args=parser.parse_args()
    if args.mode=="export":
        if not args.base:
            parser.error("export requires --base")
        export(args.base,args.file)
    else:
        import_handoff(args.file)


if __name__=="__main__":
    main()
