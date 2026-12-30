"""Explicit, dated editorial exclusions. A disappeared page is never evidence."""
from __future__ import annotations
import copy
import json
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo
from scripts.publish_catalog_v2 import normalized

ROOT=Path(__file__).resolve().parents[1]
CONFIG=ROOT/"data/reviewed-dated-exclusions.json"

@lru_cache(maxsize=1)
def decisions():
    document=json.loads(CONFIG.read_text(encoding="utf-8"))
    if document.get("schema_version")!=1:
        raise ValueError("invalid dated editorial decisions")
    return document["decisions"]

def reviewed_urls():
    return {row["source_url"] for row in decisions()}

def excludes_fact(item,fact):
    """Match the exact source, identity, physical venue, date and hour."""
    try:
        stamp=datetime.fromisoformat(fact["starts_at"])
        if stamp.tzinfo is None:return False
        local=stamp.astimezone(ZoneInfo("Europe/Rome"))
        slot=[fact["date"],local.strftime("%H:%M")]
        if local.date().isoformat()!=slot[0]:return False
        for row in decisions():
            if (item.get("source_key")==row["source_key"] and item.get("source_url")==row["source_url"]
                and normalized(fact["event_title"])==normalized(row["title"])
                and normalized(fact["composer"])==normalized(row["composer"])
                and fact["venue"] in (row["venue"],row.get("source_venue",row["venue"])) and slot in row["slots"]):
                return True
    except (KeyError,TypeError,ValueError,AttributeError):
        return False
    return False

def excluded_observations(evidence):
    return {item["candidate_id"] for item in evidence.get("evidence",[])
            if item.get("status")=="needs_editorial_review"
            and item.get("event_facts") and
            all(excludes_fact(item,fact) for fact in item["event_facts"])}

def retire(facts,registry):
    """Keep retired public IDs and source evidence; withdraw only reviewed slots."""
    facts,ids=copy.deepcopy(facts),copy.deepcopy(registry)
    removed=0
    for decision in decisions():
        for product in list(facts["productions"]):
            if (product["source_url"],product["title"],product["composer"],product["municipality"],product["venue"])!=(
                decision["source_url"],decision["title"],decision["composer"],decision["city"],decision["venue"]):
                continue
            affected=[slot for slot in product["dates"] if slot in decision["slots"]]
            if not affected:continue
            key=product["key"]
            stage=ids["stagings"][key]
            for day,hour in affected:
                pk=key+"|"+day
                perf=ids["performances"][pk]
                if perf["staging_id"]!=stage["id"] or perf["original_date"]!=day:
                    raise ValueError("reviewed exclusion recital ID mismatch")
                ids.setdefault("retired_performances",{})[perf["id"]]={
                    "reason":decision["reason"],"staging_id":stage["id"],
                    "legacy_id":pk,"original_date":day,"source_url":decision["source_url"]}
                del ids["performances"][pk]
                removed+=1
            product["dates"]=[slot for slot in product["dates"] if slot not in affected]
            if not product["dates"]:
                ids.setdefault("retired_stagings",{})[stage["id"]]={
                    "reason":decision["reason"],"legacy_key":key,"work_id":stage["work_id"],
                    "venue_id":stage["venue_id"],"source_url":decision["source_url"]}
                del ids["stagings"][key]
                facts["productions"].remove(product)
    return facts,ids,removed

def main():
    from scripts.auto_catalogue import SOURCE_ALLOWLIST
    from scripts.build_verified_catalog import MANIFEST
    from scripts.daily_ingest import _write_atomic
    from scripts.publish_catalog_v2 import REGISTRY,assemble
    facts,registry,urls=(json.loads(p.read_text(encoding="utf-8")) for p in (MANIFEST,REGISTRY,SOURCE_ALLOWLIST))
    new,ids,count=retire(facts,registry)
    assemble(new,ids,approved_extra=set(urls["urls"]))
    if count:
        _write_atomic(MANIFEST,new)
        _write_atomic(REGISTRY,ids)
    print(json.dumps({"reviewed_recite_retired":count}))

if __name__=="__main__":main()
