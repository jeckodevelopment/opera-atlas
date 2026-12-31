"""Publish one source-verified ticket per multi-work program date.

Independent, immutable public companion feed. Existing v2 opera IDs and
performance counts remain untouched. No scraping, guessing or paid services.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
from urllib.parse import urlsplit

from opera_atlas.programs import program_from_evidence
from scripts.auto_catalogue import VENUE_BY_SOURCE
from scripts.build_verified_catalog import MANIFEST
from scripts.collect_candidate_details import OUTPUT as EVIDENCE
from scripts.discover_season_indexes import CONFIG,OUTPUT as CANDIDATES,validate_config,eligible
from scripts.publish_catalog_v2 import REGISTRY,ROOT,slugify
from scripts.daily_ingest import _write_atomic

# Reviewed artwork is scoped to the permanent program ID and its official source.
PROGRAM_ARTWORK = {
    "oa-p-f017f07675f24fa5": {
        "image_url": "https://www.fondazioneteatrococcia.it/images/spettacoli/stagione-26/1920x950_SIGNOR_BRUSCHINO.png",
        "source_url": "https://www.fondazioneteatrococcia.it/stagione-26-dna-italia-azzardo-figlio-signor-bruschino.html",
        "credit": "Fondazione Teatro Carlo Coccia di Novara",
        "alt": "Grafica ufficiale di L’azzardo per un figlio / Il signor Bruschino",
        "kind": "official_program_image",
        "license": "Diritti non specificati — immagine dal sito ufficiale"
    },
    "oa-p-dd7baa45131b35e4": {
        "image_url": "https://www.lugliomusicale.it/public/360w/260617-lug-manifesti-generale-18.jpg",
        "source_url": "https://www.lugliomusicale.it/it/luglio-musicale-stagioni/stagione-2026/l-opera-forse-di-francesco-filidei-infinito-nero-di-salvatore-sciarrino/",
        "credit": "Ente Luglio Musicale Trapanese",
        "alt": "Manifesto ufficiale di L’opera (forse) / Infinito nero",
        "kind": "official_program_image",
        "license": "Diritti non specificati — immagine dal sito ufficiale"
    }
}

OUTPUT=ROOT/"public"/"catalog"/"programs.json"
REVIEWED_WORKS=ROOT/"data"/"reviewed-program-work-editorials.json"


def load_reviewed_work_editorials(document:dict)->dict:
    """Validated editorial profiles; never fabricate permanent work IDs."""
    from scripts.publish_work_editorial import validate_history
    from scripts.publish_catalog_v2 import normalized
    if document.get("schema_version")!=1 or not isinstance(document.get("works"),list):
        raise ValueError("invalid reviewed component editorial file")
    by_identity={}
    for entry in document["works"]:
        if not isinstance(entry,dict):raise ValueError("invalid reviewed work entry")
        title,composer,summary=(entry.get(k) for k in ("title","composer","synopsis"))
        if (not isinstance(title,str) or not title.strip()
            or not isinstance(composer,str) or not composer.strip()
            or not isinstance(summary,str) or not 35<=len(summary.strip())<=300
            or not validate_history(entry.get("history"))):
            raise ValueError("incomplete reviewed work editorial")
        key=(normalized(title),normalized(composer))
        if key in by_identity:raise ValueError("duplicate reviewed work identity")
        by_identity[key]={"synopsis":summary.strip(),"history":entry["history"]}
    return by_identity


def assemble_programs(candidates:dict,evidence:dict,registry:dict,
                      facts:dict,config:list[dict],
                      reviewed:dict|None=None)->dict:
    from scripts.publish_catalog_v2 import normalized
    reviewed_by_identity=load_reviewed_work_editorials(reviewed) if reviewed is not None else {}
    approved={s["key"]:s for s in validate_config(config)
              if s["access_status"]=="approved"}
    # Published programs must remain present and be regenerated/validated at
    # every refresh; finalization marks them catalogued, not permanently hidden.
    candidates_by_id={c["id"]:c for c in candidates["candidates"]
                      if c.get("status") in ("needs_review","already_catalogued")}
    # Frozen, individually reviewed official 2026 evidence. The source was
    # checked independently of the rolling 2027 index; do not invent HTML hashes.
    # A refreshed verified adapter row takes precedence over this baseline.
    historical_url="https://www.fondazioneteatrococcia.it/stagione-26-dna-italia-azzardo-figlio-signor-bruschino.html"
    historical_key="coccia-novara-rolling-opera"
    historical_id="oa-index-f017f07675f24fa50e21"
    historical_parts=[{"title":"L’azzardo per un figlio","composer":"Claudio Scannavini"},
                      {"title":"Il signor Bruschino","composer":"Gioachino Rossini"}]
    historical_heading="L’azzardo per un figlio/Il signor Bruschino di Claudio Scannavini/Gioachino Rossini"
    historical_dates=[("2026-12-11","20:30"),("2026-12-13","16:00")]
    rows=list(evidence.get("evidence",[]))
    if not any(x.get("source_url")==historical_url for x in rows):
        from scripts.build_verified_catalog import official_local_time
        candidates_by_id[historical_id]={"id":historical_id,"source_key":historical_key,
            "official_url":historical_url,"status":"needs_review"}
        rows.append({"candidate_id":historical_id,"source_key":historical_key,
            "source_url":historical_url,"status":"needs_program_review",
            "program_heading":historical_heading,"program_heading_source_url":historical_url,
            "program_components":historical_parts,
            "event_facts":[{"event_title":p["title"],"composer":p["composer"],
                "venue":"Teatro Coccia","date":day,"starts_at":official_local_time(day,clock)}
                for day,clock in historical_dates for p in historical_parts]})
    # Explicitly reviewed Rome 2025/26 operetta double bill. The archived
    # exclusion was a season-index mismatch, not a genre exclusion.
    rome_url="https://www.operaroma.it/spettacoli/fabbrica-offenbach/"
    rome_key="opera-roma-season-2026-27"
    rome_id="oa-index-67ef6842ba33e2d6015d"
    rome_parts=[{"title":"La chatte métamorphosée en femme","composer":"Jacques Offenbach"},{"title":"Un mari à la porte","composer":"Jacques Offenbach"}]
    rome_heading="La chatte métamorphosée en femme di Jacques Offenbach / Un mari à la porte di Jacques Offenbach"
    if not any(x.get("source_url")==rome_url and x.get("status")=="needs_program_review" for x in rows):
        from scripts.build_verified_catalog import official_local_time
        candidates_by_id[rome_id]={"id":rome_id,"source_key":rome_key,
            "official_url":rome_url,"status":"needs_review"}
        rows.append({"candidate_id":rome_id,"source_key":rome_key,
            "source_url":rome_url,"status":"needs_program_review",
            "program_heading":rome_heading,"program_heading_source_url":rome_url,
            "program_components":rome_parts,
            "event_facts":[{"event_title":p["title"],"composer":p["composer"],
                "venue":"Teatro Nazionale","date":day,
                "starts_at":official_local_time(day,"20:00")}
                for day in ("2026-01-22","2026-01-23") for p in rome_parts]})
    from scripts.reviewed_double_bills import programs as reviewed_double_bills
    items=reviewed_double_bills(registry, facts)
    # Euritmus sells this double bill as a single ticket. Preserve both
    # independently credited works and the one public performance.
    from scripts.build_verified_catalog import official_local_time
    rovereto_key="rovereto-rosmini-rolling-opera"
    rovereto_url="https://www.euritmus.com/2756-2/"
    rovereto_parts=[{"title":"La serva padrona","composer":"Giovanni Battista Pergolesi"},
                    {"title":"La serva ladrona","composer":"Alessandro Meacci"}]
    rovereto_heading="La serva padrona di Giovanni Battista Pergolesi / La serva ladrona di Alessandro Meacci"
    rovereto_detail={"source_key":rovereto_key,"source_url":rovereto_url,
        "status":"needs_program_review","program_heading":rovereto_heading,
        "program_components":rovereto_parts,
        "event_facts":[{"event_title":part["title"],"composer":part["composer"],
            "venue":"Teatro Rosmini","date":"2026-12-03",
            "starts_at":official_local_time("2026-12-03","20:30")} for part in rovereto_parts]}
    # Replace the raw spelling "Giovan Battista" with the reviewed canonical credit.
    rows=[x for x in rows if x.get("source_url")!=rovereto_url]
    rovereto=program_from_evidence(heading=rovereto_heading,source_key=rovereto_key,
        source_url=rovereto_url,candidate={"source_key":rovereto_key,"official_url":rovereto_url},
        detail=rovereto_detail,registry=registry,venue="Teatro Rosmini",
        city="Rovereto",region="Trentino-Alto Adige")
    for part in rovereto["components"]:
        profile=reviewed_by_identity.get((normalized(part["title"]),normalized(part["composer"])))
        if profile is not None:part["editorial"]=profile
    items.append(rovereto)
    from scripts.reviewed_haydn_programmes import assemble as haydn_programmes
    haydn,consumed=haydn_programmes(rows,candidates_by_id,registry,facts)
    for programme in haydn:
        for part in programme["components"]:
            profile=reviewed_by_identity.get((normalized(part["title"]),normalized(part["composer"])))
            if profile is not None:part["editorial"]=profile
    items.extend(haydn)
    rows=[row for row in rows if row.get("candidate_id") not in consumed]
    program_ids={p["id"] for p in items}
    performances={r["id"] for p in items for r in p["performances"]}
    # Historical observations are assembled first; independent rechecks
    # then compare and extend or create a distinct programme instance.
    def observation_order(item):
        c=candidates_by_id.get(item.get("candidate_id"),{})
        return (bool(c.get("reobserves")),c.get("first_seen","") if c.get("reobserves") else "",
                item.get("candidate_id",""))
    for item in sorted(rows,key=observation_order):
        if item.get("status")!="needs_program_review" or not item.get("program_heading"):
            continue
        key=item.get("source_key")
        source=approved.get(key)
        candidate=candidates_by_id.get(item.get("candidate_id"))
        url=item.get("source_url")
        from scripts.apply_rovigo_public_reviewed import (
            KEY as ROVIGO_KEY, PROGRAM_URL as ROVIGO_PROGRAM_URL, ORCHESTRA_URL,
            ISSUER_URL, SCHOOL, HEADING, PARTS)
        corroboration = item.get("corroboration") or {}
        # The performing orchestra explicitly links the municipality event
        # and supplies both credits and the sole general-public showtime.
        reviewed_rovigo = (
            key == ROVIGO_KEY and url == ROVIGO_PROGRAM_URL
            and item.get("program_heading_source_url") == ORCHESTRA_URL
            and item.get("program_heading") == HEADING
            and item.get("program_components") == PARTS
            and corroboration.get("issuer_url") == ISSUER_URL
            and corroboration.get("schedule_source_url") == ORCHESTRA_URL
            and corroboration.get("official_event_page_retrieved") is False
            and corroboration.get("excluded_school_sessions") == SCHOOL
            and item.get("event_facts") == [
                {"event_title": part["title"], "composer": part["composer"],
                 "venue": "Teatro Sociale", "date": "2026-12-13",
                 "starts_at": "2026-12-13T16:00:00+01:00"} for part in PARTS])
        if (not source or not candidate or key not in VENUE_BY_SOURCE
            or (item.get("program_heading_source_url")!=url and not reviewed_rovigo)
            or not isinstance(url,str) or not eligible(key,url)
            or urlsplit(url).hostname!=urlsplit(source["official_url"]).hostname):
            raise ValueError("unverified source or heading for composite program")
        city,venue=VENUE_BY_SOURCE[key]
        # Trapani's approved opera/chamber-opera parser distinguishes the
        # outdoor Di Stefano theatre from the indoor Tonino Pardo. Never
        # silently attribute a verified chamber programme to the default.
        if key in ("trapani-luglio-musicale-2026","opera-roma-season-2026-27"):
            from scripts.auto_catalogue import verified_venue
            physically_verified=verified_venue(
                key,item.get("event_facts",[]),registry)
            if physically_verified is None or physically_verified[0]!=city:
                raise ValueError("unverified programme venue")
            city,venue=physically_verified[:2]
        # The venue is independently canonical and must not be invented.
        venue_entries=[x for x in registry["venues"].values()
                       if x.get("name")==venue and x.get("city")==city]
        # Resolve by canonical venue record, allowing legacy field names.
        if len(venue_entries)!=1:
            venue_entries=[x for x in registry["venues"].values()
                           if x.get("slug")==slugify(venue)
                           and x.get("city_slug")==slugify(city)]
        if len(venue_entries)!=1:
            # A programme may be the first canonical event at a directory
            # theatre. Reuse the independently curated Atlas venue directory;
            # never invent a venue from the discovery source or its city.
            from scripts.source_automation import DIRECTORY
            directory=json.loads(DIRECTORY.read_text(encoding="utf-8"))
            venue_entries=[x for x in directory.get("venues",[])
                           if x.get("city")==city and x.get("name")==venue
                           and isinstance(x.get("region"),str)
                           and x.get("region")]
        if len(venue_entries)!=1:
            # Exact first-party chamber venue may precede its editorial
            # theatre-directory profile. Its physical identity was checked
            # by the strict, genre-specific source adapter above; use only
            # the already reviewed city's region, never infer a location
            # from the URL or an unrelated theatre.
            if not (key=="trapani-luglio-musicale-2026"
                    and venue=="Teatro M° Tonino Pardo"):
                raise ValueError("ambiguous or unknown program theatre")
            regions={x["region"] for x in directory.get("venues",[])
                     if x.get("city")==city and x.get("region")}
            if len(regions)!=1:
                raise ValueError("unverified programme region")
            place={"region":next(iter(regions))}
        else:
            place=venue_entries[0]
        program=program_from_evidence(
            heading=item["program_heading"],source_key=key,source_url=url,
            candidate=candidate,detail=item,registry=registry,
            venue=venue,city=city,region=place["region"])
        if reviewed_rovigo:
            program["schedule_source_url"] = ORCHESTRA_URL
        for part in program["components"]:
            profile=reviewed_by_identity.get((normalized(part["title"]),
                                               normalized(part["composer"])))
            if profile is not None:
                part["editorial"]=profile
        target=None
        if candidate.get("reobserves"):
            import hashlib
            from opera_atlas.reobservations import edition_match
            prior=[p for p in items if p["source_key"]==key and p["source_url"]==url]
            identity=lambda p: [(normalized(c["title"]),normalized(c["composer"])) for c in p["components"]]
            dates=lambda p: {r["local_date"]:r["starts_at"] for r in p["performances"]}
            new_dates=dates(program)
            same=[p for p in prior if p["venue"]==venue and identity(p)==identity(program)]
            if any(set(dates(p)) & set(new_dates) for p in prior if p not in same):
                continue  # overlapping distinct programme requires editorial review
            if same:
                lookup=[{"id":p["id"],"dates":list(dates(p).items())} for p in same]
                found,outcome=edition_match(lookup,new_dates,candidate.get("observation_index_url"))
                if outcome=="ambiguous":continue
                if found:
                    target=next(p for p in same if p["id"]==found["id"])
                    if any(dates(target).get(day,start)!=start for day,start in new_dates.items()):
                        continue
            if prior:
                if target:
                    pid=target["id"]
                else:
                    pid="oa-p-"+hashlib.sha256(
                        (key+"|"+url+"|"+program["title"]+"|"+venue+"|"+min(new_dates)).encode()
                    ).hexdigest()[:16]
                    program["route_slug"]+="-" + min(new_dates)
                program["id"]=pid
                program["performances"]=[
                    {**r,"program_id":pid,
                     "id":"oa-pr-"+hashlib.sha256((pid+"|"+r["local_date"]).encode()).hexdigest()[:16]}
                    for r in program["performances"]
                    if not target or r["local_date"] not in dates(target)]
            # If changed evidence conflicts with a standalone publication,
            # retain the last good programme and leave the new one pending.
            members={(normalized(part["title"]),normalized(part["composer"]))
                     for part in program["components"]}
            if any(p["municipality"]==city and p["venue"]==venue
                   and (normalized(p["title"]),normalized(p["composer"])) in members
                   and r["local_date"] in {day for day,_ in p["dates"]}
                   for r in program["performances"] for p in facts["productions"]):
                continue
        if target is None:
            if program["id"] in program_ids:raise ValueError("duplicate program identity")
            program_ids.add(program["id"])
        for recital in program["performances"]:
            if recital["id"] in performances:raise ValueError("duplicated program recita")
            performances.add(recital["id"])
            # One ticket at a theatre cannot also be published as separate
            # performances of its component operas, even from a second
            # circuit-wide source URL. Distinct dates/venues remain valid.
            members={(normalized(part["title"]),normalized(part["composer"]))
                     for part in program["components"]}
            if any(p["municipality"]==city and p["venue"]==venue
                   and (normalized(p["title"]),normalized(p["composer"])) in members
                   and recital["local_date"] in {day for day,_ in p["dates"]}
                   for p in facts["productions"]):
                raise ValueError("composite program already published as solo work")
        if target is not None:
            target["performances"].extend(program["performances"])
            target["performances"].sort(key=lambda r:r["local_date"])
            continue
        artwork=PROGRAM_ARTWORK.get(program["id"])
        if artwork and artwork["source_url"]==program["source_url"]:
            program["artwork"]=dict(artwork)
        items.append(program)
    return {"schema_version":1,"programs":items}

def publish(*,check:bool=False)->dict:
    read=lambda path:json.loads(path.read_text(encoding="utf-8"))
    result=assemble_programs(read(CANDIDATES),read(EVIDENCE),
                             read(REGISTRY),read(MANIFEST),read(CONFIG),
                             read(REVIEWED_WORKS))
    if check:
        if not OUTPUT.exists() or read(OUTPUT)!=result:
            raise ValueError("public program feed differs from verified source facts")
    else:
        _write_atomic(OUTPUT,result)
    return result

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--check",action="store_true")
    args=parser.parse_args()
    result=publish(check=args.check)
    print(json.dumps({"published_programs":len(result["programs"]),
        "program_recite":sum(len(x["performances"]) for x in result["programs"])}))

if __name__=="__main__":
    main()
