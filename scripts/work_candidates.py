"""Scope independent works on a shared official season page for research."""
import hashlib
from scripts.publish_catalog_v2 import normalized


def expand_work_candidates(candidates: dict, evidence: dict) -> tuple[dict, dict]:
    """Keep provenance while giving each independently ticketed work a stable ID.

    Shared-ticket programmes and incomplete or contradictory observations remain
    untouched. The original acquisition index and evidence are never modified.
    """
    by_id={x.get("id"):x for x in candidates.get("candidates",[])
           if isinstance(x,dict)}
    replacements={}
    expanded=[]
    for record in evidence.get("evidence",[]):
        cid=record.get("candidate_id")
        candidate=by_id.get(cid)
        if (not candidate or record.get("status")!="needs_editorial_review"
            or candidate.get("status")!="needs_review"
            or candidate.get("source_key")!=record.get("source_key")
            or candidate.get("official_url")!=record.get("source_url")):
            expanded.append(record)
            continue
        rows=record.get("event_facts")
        groups={}
        tickets={}
        valid=isinstance(rows,list) and bool(rows)
        for row in rows if valid else []:
            if not isinstance(row,dict) or not all(
                isinstance(row.get(k),str) and row[k].strip()
                for k in ("event_title","composer","venue","date","starts_at")):
                valid=False
                break
            identity=(normalized(row["event_title"]),normalized(row["composer"]))
            ticket=(row["venue"],row["date"],row["starts_at"])
            if ticket in tickets:
                valid=False
                break
            tickets[ticket]=identity
            groups.setdefault(identity,[]).append(row)
        if not valid or len(groups)<2:
            expanded.append(record)
            continue
        children=[]
        for identity,group in sorted(groups.items()):
            digest=hashlib.sha256(("|".join(identity)).encode()).hexdigest()[:20]
            child_id=cid+"--work-"+digest
            children.append({**candidate,"id":child_id,"parent_candidate_id":cid})
            expanded.append({**record,"candidate_id":child_id,
                             "parent_candidate_id":cid,"event_facts":group})
        replacements[cid]=children
    return ({**candidates,"candidates":[child for candidate in candidates.get("candidates",[])
             for child in replacements.get(candidate.get("id"),[candidate])]},
            {**evidence,"evidence":expanded})
