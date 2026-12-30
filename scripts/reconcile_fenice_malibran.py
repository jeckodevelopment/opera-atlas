"""One reviewed catalogue reconciliation for actual Teatro Malibran recitals.

Evidence: first-party individual event pages, including public ticket dates
only, checked 30 December 2026. Historic imports do not modify discovery
policy and repeated runs do not allocate new IDs or resurrect duplicates.
"""
from __future__ import annotations
import copy
import json
from scripts.build_verified_catalog import MANIFEST, replica_registry_key, validate_auto_sources
from scripts.publish_catalog_v2 import REGISTRY, assemble
from scripts.auto_catalogue import SOURCE_ALLOWLIST, next_staging_id
from scripts.daily_ingest import _next_replica_id

BASE="https://www.teatrolafenice.it/event/"
CITY,VENUE,REGION="Venezia","Teatro Malibran","Veneto"
WRONG_VENUE="Teatro La Fenice"
VENUE_ID="oa-v-000021"
REASSIGN={
    "auto-3fa0cb85b2727f9e":("partenope/","Partenope","Georg Friedrich Händel","oa-w-000029",
         "oa-s-000060", [("2027-09-02","19:00"),("2027-09-04","17:00"),("2027-09-07","19:00"),("2027-09-09","19:00"),("2027-09-12","17:00")]),
    "auto-97514cec9448be1a":("nozze-istriane/","Nozze istriane","Antonio Smareglia","oa-w-000032",
         "oa-s-000063", [("2027-06-18","19:00"),("2027-06-20","17:00"),("2027-06-22","19:00"),("2027-06-24","19:00"),("2027-06-27","17:00")]),
}
ADDITIONS=(
    ("reviewed-fenice-malibran-2026-elisir","stagione-25-26-lelisir-damore/","L’elisir d’amore","Gaetano Donizetti",
     "2025-2026", [("2026-08-26","19:00"),("2026-08-28","19:00"),("2026-08-30","17:00"),("2026-09-01","19:00")]),
    ("reviewed-fenice-malibran-2026-pagliacci","stagione-25-26-pagliacci/","Pagliacci","Ruggero Leoncavallo",
     "2025-2026", [("2026-09-18","19:00"),("2026-09-20","17:00"),("2026-09-22","19:00"),("2026-09-24","19:00"),("2026-09-26","17:00")]),
    ("reviewed-fenice-malibran-2026-piccolo-orso","evento-25-26-piccolo-orso-e-la-montagna-di-ghiaccio/","Piccolo Orso e la montagna di ghiaccio","Giovanni Sollima",
     "2025-2026",[("2026-01-31","15:30"),("2026-02-01","11:00")]),
    ("reviewed-fenice-malibran-2027-piccolo-orso","piccolo-orso-e-la-montagna-di-ghiaccio/","Piccolo Orso e la montagna di ghiaccio","Giovanni Sollima",
     "2026-2027",[("2027-01-23","15:30")]),
)


def reconcile(facts,registry,urls):
    f,r=copy.deepcopy(facts),copy.deepcopy(registry)
    approved=set(urls)
    report={"new_stagings":0,"new_recite":0,"moved_stagings":0,"retired_duplicate_recite":0}
    venue=r["venues"][CITY+"|"+VENUE]
    if venue["id"]!=VENUE_ID:raise ValueError("Malibran canonical venue identity changed")
    for key,(path,title,composer,wid,sid,slots) in REASSIGN.items():
        url=BASE+path
        rows=[p for p in f["productions"] if p["key"]==key]
        if len(rows)!=1:raise ValueError("Missing or ambiguous reviewed Fenice staging")
        canonical=rows[0];stage=r["stagings"][key]
        if (canonical["title"],canonical["composer"],canonical["municipality"],canonical["source_url"],
            stage["work_id"],stage["id"])!=(title,composer,CITY,url,wid,sid):
            raise ValueError("Fenice reviewed identity changed")
        if (canonical["venue"] not in (WRONG_VENUE,VENUE) or
            (canonical["venue"]==WRONG_VENUE and sorted(map(tuple,canonical["dates"]))!=slots)):
            raise ValueError("Fenice reviewed recite/venue conflict")
        if canonical["venue"]==WRONG_VENUE:
            if stage["venue_id"]!=r["venues"][CITY+"|"+WRONG_VENUE]["id"]:raise ValueError("Fenice staging venue mismatch")
            canonical["venue"]=VENUE;stage["venue_id"]=VENUE_ID;report["moved_stagings"]+=1
        elif stage["venue_id"]!=VENUE_ID:raise ValueError("Malibran staged venue mismatch")
        # Retain this editorial correction separately from the immutable
        # original observation. The coverage report can now reconcile only
        # the reviewed slots, with their original source identity.
        from opera_atlas.reobservations import base_id
        source_key="fenice-opera-2026-27"
        observation=base_id(source_key,url)
        correction={"source_key":source_key,"source_url":url,"staging_id":sid,
                    "previous_venue_id":r["venues"][CITY+"|"+WRONG_VENUE]["id"],
                    "venue_id":VENUE_ID,"slots":[list(slot) for slot in slots]}
        corrections=r.setdefault("reviewed_venue_corrections",{})
        if observation in corrections and corrections[observation]!=correction:
            raise ValueError("Conflicting reviewed venue correction")
        corrections[observation]=correction
        # A re-observation can have created a duplicate under the correct
        # venue. Retire only provably identical recite and retain older IDs.
        for duplicate in list(f["productions"]):
            if (duplicate["key"]==key or duplicate["source_url"]!=url or
                duplicate["title"]!=title or duplicate["composer"]!=composer or
                duplicate["municipality"]!=CITY):continue
            if not set(map(tuple,duplicate["dates"])) & set(slots):continue
            if (duplicate["venue"]!=VENUE or sorted(map(tuple,duplicate["dates"]))!=slots):
                raise ValueError("Conflicting Fenice duplicate requires editorial review")
            dupkey=duplicate["key"];dupstage=r["stagings"].get(dupkey)
            if (not dupstage or dupstage["work_id"]!=wid or dupstage["venue_id"]!=VENUE_ID
                or dupstage["source_url"]!=url):raise ValueError("Unexpected duplicate identity")
            r.setdefault("retired_stagings",{})[dupstage["id"]]={"canonical_id":sid,
                "reason":"verified_fenice_venue_correction","source_url":url}
            for day,hour in slots:
                dk=replica_registry_key(duplicate,day,hour)
                ck=replica_registry_key(canonical,day,hour)
                duplicate_perf=r["performances"][dk];retained=r["performances"][ck]
                if (duplicate_perf["staging_id"]!=dupstage["id"] or retained["staging_id"]!=sid
                    or duplicate_perf["original_date"]!=day or retained["original_date"]!=day
                    or duplicate_perf["source_url"]!=url or retained["source_url"]!=url):
                    raise ValueError("Duplicate recital evidence changed")
                r.setdefault("retired_performances",{})[duplicate_perf["id"]]={"canonical_id":retained["id"],
                    "reason":"verified_fenice_venue_correction","source_url":url,"original_date":day}
                del r["performances"][dk];report["retired_duplicate_recite"]+=1
            del r["stagings"][dupkey];f["productions"].remove(duplicate)
    for key,path,title,composer,season,slots in ADDITIONS:
        url=BASE+path
        approved.add(url)
        matches=[w for w in r["works"].values() if (w["title"],w["composer"])==(title,composer)]
        if len(matches)!=1:raise ValueError("Missing unique reviewed work")
        work=matches[0]
        exists=[x for x in f["productions"] if x["source_url"]==url and
               set(map(tuple,x["dates"]))&set(slots)]
        if exists:
            if (len(exists)!=1 or exists[0]["venue"]!=VENUE or exists[0]["title"]!=title
                or exists[0]["composer"]!=composer or not set(slots)<=set(map(tuple,exists[0]["dates"]))):
                raise ValueError("Reviewed Malibran recita conflict")
            continue
        if key in r["stagings"]:raise ValueError("Duplicate reviewed Malibran key")
        sid=next_staging_id(r)
        entry={"key":key,"title":title,"composer":composer,"venue":VENUE,"municipality":CITY,
               "region":REGION,"source_url":url,"dates":[list(x) for x in slots]}
        r["stagings"][key]={"id":sid,"work_id":work["id"],"venue_id":VENUE_ID,
            "slug":work["slug"],"source_url":url,"season":season}
        if any(s["work_id"]==work["id"] and s["venue_id"]==VENUE_ID and k!=key
               for k,s in r["stagings"].items()):
            r["stagings"][key]["route_slug"]=work["slug"]+"-"+slots[0][0]
        for day,hour in slots:
            pk=replica_registry_key(entry,day,hour)
            r["performances"][pk]={"id":f"oa-r-{_next_replica_id(r):06d}","staging_id":sid,
                                   "original_date":day,"source_url":url}
        f["productions"].append(entry);report["new_stagings"]+=1;report["new_recite"]+=len(slots)
    return f,r,sorted(approved),report


def main():
    from scripts.discover_season_indexes import _write_atomic
    f=json.loads(MANIFEST.read_text())
    r=json.loads(REGISTRY.read_text())
    a=json.loads(SOURCE_ALLOWLIST.read_text())
    nf,nr,urls,report=reconcile(f,r,a["urls"])
    validate_auto_sources(urls)
    assemble(nf,nr,approved_extra=set(urls))
    if (nf,nr,urls)!=(f,r,a["urls"]):
        _write_atomic(MANIFEST,nf)
        _write_atomic(REGISTRY,nr)
        _write_atomic(SOURCE_ALLOWLIST,{"schema_version":1,"urls":urls})
    print(json.dumps({"malibran_reconciliation":report}))

if __name__=="__main__":main()
