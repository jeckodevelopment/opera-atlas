"""Publish fully verified stored recite before slow live scans.

Offline-only: never invents new work identity or bypasses source verification.
Generated public JSON remains checked by the regular workflow before pushing.
"""
from __future__ import annotations
import json
from datetime import date
from scripts.auto_catalogue import (
    promote,enrich_existing_times,enrich_double_bill_times,SOURCE_ALLOWLIST
)
from scripts.build_verified_catalog import (
    MANIFEST,TIME_EVIDENCE,validate_auto_sources,validate_time_evidence
)
from scripts.publish_catalog_v2 import REGISTRY,assemble
from scripts.collect_candidate_details import OUTPUT as DETAILS
from scripts.discover_season_indexes import OUTPUT as INDEX
from scripts.publish_work_editorial import EDITORIAL,HISTORY,build_editorial
from scripts.daily_ingest import _write_atomic

def prepare(facts,registry,evidence,candidates,authorized,verified_times,*,today):
    after,ids,urls,report=promote(
        facts,registry,evidence,candidates,authorized,today=today)
    updated_times,enriched=enrich_existing_times(
        after,evidence,candidates,verified_times)
    updated_times,double=enrich_double_bill_times(
        after,evidence,candidates,updated_times)
    validate_auto_sources(urls)
    validate_time_evidence(after,updated_times)
    assemble(after,ids,approved_extra=set(urls))
    editorial=json.loads(EDITORIAL.read_text(encoding="utf-8"))
    history=json.loads(HISTORY.read_text(encoding="utf-8"))
    build_editorial(after,ids,editorial,
                    approved_extra=set(urls),history=history)
    report["enriched_recite_times"]=enriched+double
    return after,ids,urls,updated_times,report

def promote_cached_verified_new_works(facts,registry,evidence,candidates,
                                    approved,*,today,editorial_snapshot=None,history_snapshot=None):
    """Publish only fully researched first-party works in the Maggio feed.

    No new factual claims are generated: all the details have been reviewed,
    the composer attributed from the theatre's official calendar, the work
    identity backed by Wikidata and the original synopsis/history recorded.
    Every canonical graph is validated *before* writing.
    """
    from scripts.auto_catalogue import promote_new_works
    from scripts.auto_work_research import OUT as RESEARCH
    intelligence=json.loads(RESEARCH.read_text(encoding="utf-8"))
    selected={"schema_version":1,"works":[x for x in intelligence.get("works",[])
              if x.get("source_key")=="maggio-fiorentino-calendar-2027"
              and x.get("wikidata_id") and x.get("history")
              and x.get("synopsis")]}
    editorial=(editorial_snapshot if editorial_snapshot is not None else
               json.loads(EDITORIAL.read_text(encoding="utf-8")))
    historical=(history_snapshot if history_snapshot is not None else
                json.loads(HISTORY.read_text(encoding="utf-8")))
    after,ids,urls,new_editorial,new_history,report=promote_new_works(
        facts,registry,evidence,candidates,selected,editorial,approved,
        today=today,history=historical)
    validate_auto_sources(urls)
    assemble(after,ids,approved_extra=set(urls))
    build_editorial(after,ids,new_editorial,approved_extra=set(urls),
                    history=new_history)
    return after,ids,urls,new_editorial,new_history,report


def promote_cached_brochure_works(facts,registry,evidence,candidates,approved,*,today,editorial_snapshot,history_snapshot):
    # A fully reviewed new work from a shared first-party season document
    # can be published from cached facts without another national scan.
    # Scope the identity gate to the Bellini's linked brochure adapter.
    from opera_atlas.catania_season_brochure import KEY, brochure_url
    from scripts.auto_catalogue import official_identity_candidates,promote_new_works
    from scripts.work_candidates import expand_work_candidates
    scoped_candidates={"schema_version":1,"candidates":[row for row in candidates.get("candidates",[])
        if row.get("source_key")==KEY and brochure_url(row.get("official_url",""))]}
    if not scoped_candidates["candidates"]:
        return facts,registry,approved,editorial_snapshot,history_snapshot,{"new_works":0,"new_stagings":0,"new_recite":0,"auto_skipped":[]}
    scoped_ids={row["id"] for row in scoped_candidates["candidates"]}
    scoped_evidence={"schema_version":1,"evidence":[row for row in evidence.get("evidence",[])
        if row.get("candidate_id") in scoped_ids]}
    child_candidates,child_evidence=expand_work_candidates(scoped_candidates,scoped_evidence)
    verified=official_identity_candidates(child_evidence,child_candidates,
                                          {"schema_version":1,"works":[]},quarantine=[])
    after,ids,urls,new_editorial,new_history,brochure=promote_new_works(
        facts,registry,child_evidence,child_candidates,verified,editorial_snapshot,approved,
        today=today,history=history_snapshot,require_editorial=True,require_image=True)

    validate_auto_sources(urls)
    assemble(after,ids,approved_extra=set(urls))
    build_editorial(after,ids,new_editorial,approved_extra=set(urls),
                    history=new_history)
    return after,ids,urls,new_editorial,new_history,brochure


def main():
    facts=json.loads(MANIFEST.read_text(encoding="utf-8"))
    registry=json.loads(REGISTRY.read_text(encoding="utf-8"))
    candidates=json.loads(INDEX.read_text(encoding="utf-8"))
    evidence=json.loads(DETAILS.read_text(encoding="utf-8"))
    allowlist=json.loads(SOURCE_ALLOWLIST.read_text(encoding="utf-8"))
    old_times=json.loads(TIME_EVIDENCE.read_text(encoding="utf-8"))
    after,ids,urls,times,report=prepare(
        facts,registry,evidence,candidates,allowlist["urls"],old_times,
        today=date.today())
    after,ids,urls,editorial,history,new_works=promote_cached_verified_new_works(
        after,ids,evidence,candidates,urls,today=date.today())
    after,ids,urls,editorial,history,brochure=promote_cached_brochure_works(
        after,ids,evidence,candidates,urls,today=date.today(),
        editorial_snapshot=editorial,history_snapshot=history)
    for key in ("new_works","new_stagings","new_recite"):
        new_works[key]+=brochure[key]
    report["new_works"]=new_works["new_works"]
    report["new_recite"]+=new_works["new_recite"]
    report["new_stagings"]+=new_works["new_stagings"]
    if report["new_recite"]:
        _write_atomic(MANIFEST,after)
        _write_atomic(REGISTRY,ids)
        _write_atomic(SOURCE_ALLOWLIST,{"schema_version":1,"urls":urls})
    if report.get("new_works"):
        _write_atomic(EDITORIAL,editorial)
        _write_atomic(HISTORY,history)
    if report["enriched_recite_times"]:
        _write_atomic(TIME_EVIDENCE,times)
    print(json.dumps({"cached_verified":report},ensure_ascii=False))

if __name__=="__main__":
    main()
