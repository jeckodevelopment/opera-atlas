"""Publish genuinely multi-opera Haydn tickets, grouping exact production credits."""
from datetime import date, datetime
from hashlib import sha256
import json,re
from pathlib import Path
from urllib.parse import urlsplit
from opera_atlas.haydn_rolling_opera import eligible_detail
from opera_atlas.programs import program_from_evidence
from scripts.build_verified_catalog import official_local_time

KEY="haydn-rolling-opera"
REGISTRY=Path(__file__).resolve().parents[1]/"data/reviewed-haydn-programmes.json"

def historical_rows():
    doc=json.loads(REGISTRY.read_text())
    if doc.get("schema_version")!=1:raise ValueError("invalid reviewed Haydn programmes")
    rows=[]
    for r in doc["records"]:
        city,venue=r["city"],r["venue"]
        if ((city,venue) not in {("Bolzano","Teatro Comunale di Bolzano"),("Trento","Teatro Sociale")}
                or not eligible_detail(r["source_url"]) or not re.fullmatch(r"[a-f0-9]{64}",r["source_sha256"])
                or not "2026-01-01"<=r["day"]<r["reviewed_on"] or not r["day"].startswith("2026")
                or not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d",r["clock"])
                or not r["corroborating_url"].startswith("https://")
                or urlsplit(r["corroborating_url"]).hostname=="www.haydn.it"):
            raise ValueError("invalid reviewed Haydn historical ticket")
        rows.append({"source_key":KEY,"source_url":r["source_url"],"status":"needs_program_review",
            "program_heading":r["heading"],"program_heading_source_url":r["source_url"],
            "program_components":r["parts"],"haydn_composite_signature":r["signature"],
            "event_facts":[{"event_title":part["title"],"composer":part["composer"],"venue":venue,
                "date":r["day"],"starts_at":official_local_time(r["day"],r["clock"])} for part in r["parts"]],
            "content_sha256":r["source_sha256"]})
    return rows

def assemble(rows,candidates,registry,facts):
    """Preserve historical facts; group only identical verified full credits."""
    historical=historical_rows()
    entries=historical+[r for r in rows if r.get("source_key")==KEY and r.get("haydn_composite_signature")]
    grouped={}
    consumed=set()
    for r in entries:
        url=r.get("source_url");sig=r.get("haydn_composite_signature");cid=r.get("candidate_id")
        if not (eligible_detail(url or "") and re.fullmatch(r"[a-f0-9]{64}",str(sig or ""))
                and r.get("status")=="needs_program_review" and r.get("program_heading_source_url")==url):
            raise ValueError("unverified Haydn programme observation")
        if cid:
            candidate=candidates.get(cid)
            if not candidate or candidate.get("source_key")!=KEY or candidate.get("official_url")!=url:
                raise ValueError("unverified Haydn programme candidate")
            consumed.add(cid)
        venues={f.get("venue") for f in r.get("event_facts",[])}
        if len(venues)!=1:raise ValueError("mixed Haydn programme venues")
        venue=next(iter(venues));city={"Teatro Comunale di Bolzano":"Bolzano","Teatro Sociale":"Trento"}.get(venue)
        if not city:raise ValueError("unverified Haydn composite venue")
        # Validate every independently fetched ticket before aggregating it.
        ticket=program_from_evidence(heading=r["program_heading"],source_key=KEY,source_url=url,
            candidate={"source_key":KEY,"official_url":url},detail=r,registry=registry,
            venue=venue,city=city,region="Trentino-Alto Adige")
        identity=(city,venue,sig);g=grouped.setdefault(identity,{"first":ticket,"slots":{},"sources":set(),"ticket_sources":{}})
        if ticket["components"]!=g["first"]["components"]:raise ValueError("conflicting Haydn composite credits")
        for slot in ticket["performances"]:
            day=slot["local_date"];stamp=slot["starts_at"]
            prior=g["slots"].get(day)
            if prior is not None and prior!=stamp:continue
            # A conflicting solo publication or impossible same physical slot
            # retains its prior catalog record for editorial reconciliation.
            if any(p["municipality"]==city and p["venue"]==venue
                   and any(p["title"].casefold()==x["title"].casefold() and p["composer"].casefold()==x["composer"].casefold() for x in ticket["components"])
                   and any(d==day for d,_ in p["dates"]) for p in facts["productions"]):
                continue
            g["slots"][day]=stamp;g["sources"].add(url);g["ticket_sources"].setdefault(day,url)
    result=[]
    occupied=set()
    for (city,venue,sig),g in grouped.items():
        if not g["slots"]:continue
        programme=g["first"]
        pid="oa-p-"+sha256((KEY+"|"+city+"|"+venue+"|"+sig).encode()).hexdigest()[:16]
        programme.update(id=pid,source_url=g["ticket_sources"][min(g["slots"])],source_urls=sorted(g["sources"]),ticket_source_urls=g["ticket_sources"],haydn_composite_signature=sig,performances=[])
        for day,stamp in sorted(g["slots"].items()):
            slot=(city,venue,day,stamp)
            if slot in occupied:continue
            occupied.add(slot)
            programme["performances"].append({"id":"oa-pr-"+sha256((pid+"|"+day).encode()).hexdigest()[:16],"program_id":pid,"local_date":day,"starts_at":stamp,"source_url":g["ticket_sources"][day]})
        if programme["performances"]:result.append(programme)
    return result,consumed
