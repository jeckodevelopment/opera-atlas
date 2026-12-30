"""Run the regression suite on an expanded, offline copy of the live registry.

Every compatible published URL with original detail evidence receives one
additional, independent observation with the same verified facts. The
original record and IDs remain unchanged; parent metadata is deliberately
absent from the copied detail, as in historical crawler output. Never commit
these synthetic records; restore all four input/output files even on failure.
"""
import copy
import json
import subprocess
import sys
from pathlib import Path

from opera_atlas.reobservations import (
    base_id, live_sources, observation_id, valid_observation,
)
from scripts.collect_candidate_details import OUTPUT as E, PUBLIC as E_PUBLIC
from scripts.discover_season_indexes import CONFIG, OUTPUT as C, PUBLIC as C_PUBLIC


def expand(evidence, candidates, config):
    indexes={x["key"]:x["url"] for x in config["sources"]}
    parents={x["id"]:x for x in candidates["candidates"]}
    # Pick a synthetic month after all known observations, independent of
    # calendar/server time and valid against the real re-observation rules.
    last=max(x.get("last_seen","2026-01")[:7] for x in parents.values())
    year,month=map(int,last.split("-"))
    year,month=(year+1,1) if month==12 else (year,month+1)
    if year>2099:raise ValueError("synthetic observation year outside supported range")
    observation_month=f"{year:04d}-{month:02d}"
    stamp=observation_month+"-02T12:00:00+00:00"
    sources=set()
    count=0
    for row in list(evidence["evidence"]):
        old=parents.get(row["candidate_id"])
        if not old or old.get("status")!="already_catalogued" or not row.get("event_facts"):
            continue
        key,url=old["source_key"],old["official_url"]
        if key not in live_sources() or old["id"]!=base_id(key,url) or key not in indexes:
            continue
        ident=observation_id(key,url,indexes[key],observation_month)
        if ident in parents:raise ValueError("synthetic observation identity collision")
        candidate={**old,"id":ident,"reobserves":old["id"],
                   "observation_month":observation_month,"observation_index_url":indexes[key],
                   "first_seen":stamp,"last_seen":stamp,"status":"already_catalogued"}
        if not valid_observation(candidate,parents):
            continue  # Some supplementary sources are not same-origin rolling URLs.
        detail={**copy.deepcopy(row),"candidate_id":ident}
        detail.pop("parent_candidate_id",None)
        candidates["candidates"].append(candidate)
        evidence["evidence"].append(detail)
        parents[ident]=candidate
        sources.add(key)
        count+=1
    if not count:raise ValueError("no compatible canonical observations exercised")
    print(f"Repeat URL stress: {count} observations across {len(sources)} sources",flush=True)


def main():
    paths=(E,C,E_PUBLIC,C_PUBLIC)
    saved={p:p.read_bytes() for p in paths}
    try:
        evidence=json.loads(saved[E])
        candidates=json.loads(saved[C])
        expand(evidence,candidates,json.loads(CONFIG.read_text()))
        for path,doc in ((E,evidence),(E_PUBLIC,evidence),(C,candidates),(C_PUBLIC,candidates)):
            path.write_text(json.dumps(doc,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        return subprocess.call([sys.executable,"-m","unittest","discover","-s","tests","-q"])
    finally:
        for path,data in saved.items():path.write_bytes(data)


if __name__=="__main__":
    raise SystemExit(main())
