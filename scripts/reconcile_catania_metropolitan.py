"""Preserve Carmen's immutable staging and recite IDs after the verified venue change.

The first-party Bellini detail was re-observed on 30 December 2026. A
changed venue is not a second production. Only the exact existing staging
and its seven verified ticket slots may be relocated by this review.
"""
from __future__ import annotations
import copy
import json
import re
from scripts.auto_catalogue import ensure_venue, SOURCE_ALLOWLIST
from scripts.build_verified_catalog import MANIFEST, official_local_time
from scripts.collect_candidate_details import OUTPUT as DETAILS
from scripts.publish_catalog_v2 import REGISTRY, assemble
from scripts.daily_ingest import _write_atomic

SOURCE="bellini-catania-opera-2026-27"
URL="https://www.teatromassimobellini.it/eventi/carmen-2026/"
KEY="auto-6ad3d8aa3ac55b14"
OBSERVATION="oa-index-1b8efaff8ae212c11d83"
BASE="oa-index-6ad3d8aa3ac55b149e99"
CITY="Catania"
OLD="Teatro Massimo Bellini"
NEW="Teatro Metropolitan"
SLOTS=(("2027-02-14","20:30"),("2027-02-16","17:30"),("2027-02-17","20:30"),
       ("2027-02-18","17:30"),("2027-02-19","17:30"),("2027-02-20","17:30"),("2027-02-21","17:30"))


def reconcile(facts, registry, evidence):
    f,r=copy.deepcopy(facts),copy.deepcopy(registry)
    matches=[p for p in f["productions"] if p["key"]==KEY]
    if len(matches)!=1:raise ValueError("Carmen reviewed staging missing or ambiguous")
    p=matches[0]; stage=r["stagings"][KEY]
    if (p["title"],p["composer"],p["municipality"],p["source_url"],stage["id"],stage["work_id"]) != ("Carmen","Georges Bizet",CITY,URL,"oa-s-000140","oa-w-000009"):
        raise ValueError("Carmen reviewed identity changed")
    if p["venue"]==NEW:
        if stage["venue_id"]!=r["venues"][CITY+"|"+NEW]["id"]:
            raise ValueError("Carmen canonical venue mismatch")
        return f,r,0
    if p["venue"]!=OLD or stage["venue_id"]!=r["venues"][CITY+"|"+OLD]["id"] or sorted(map(tuple,p["dates"]))!=list(SLOTS):
        raise ValueError("Carmen original venue or slots changed")
    observed=[e for e in evidence.get("evidence",[]) if e.get("candidate_id")==OBSERVATION]
    expected=[{"event_title":"Carmen","composer":"Georges Bizet","venue":NEW,
               "date":day,"starts_at":official_local_time(day,hour)} for day,hour in SLOTS]
    if (len(observed)!=1 or observed[0].get("source_key")!=SOURCE or observed[0].get("source_url")!=URL
        or not re.fullmatch(r"[0-9a-f]{64}",str(observed[0].get("content_sha256","")))
        or observed[0].get("status")!="needs_editorial_review" or observed[0].get("event_facts")!=expected):
        raise ValueError("Carmen relocation needs complete verified first-party observation")
    # Never retire an unrelated run or erase history. A concurrent duplicate
    # must be reconciled explicitly, not silently deleted here.
    if any(x["key"]!=KEY and x["source_url"]==URL and set(map(tuple,x["dates"])) & set(SLOTS) for x in f["productions"]):
        raise ValueError("Carmen conflicting duplicate staging")
    old_id=stage["venue_id"]
    new=ensure_venue(r,CITY,NEW,r["venues"].get(CITY+"|"+NEW))
    p["venue"]=NEW;stage["venue_id"]=new["id"]
    corrections=r.setdefault("reviewed_venue_corrections",{})
    correction={"source_key":SOURCE,"source_url":URL,"staging_id":stage["id"],
                "previous_venue_id":old_id,"venue_id":new["id"],"slots":[list(x) for x in SLOTS]}
    if BASE in corrections and corrections[BASE]!=correction:
        raise ValueError("conflicting Carmen historical correction")
    corrections[BASE]=correction
    return f,r,len(SLOTS)


def main():
    f=json.loads(MANIFEST.read_text());r=json.loads(REGISTRY.read_text());e=json.loads(DETAILS.read_text())
    nf,nr,moved=reconcile(f,r,e)
    assemble(nf,nr,approved_extra=set(json.loads(SOURCE_ALLOWLIST.read_text())["urls"]))
    if moved:
        _write_atomic(MANIFEST,nf);_write_atomic(REGISTRY,nr)
    print(json.dumps({"catania_metropolitan_recite_reassigned":moved}))

if __name__=="__main__":main()
