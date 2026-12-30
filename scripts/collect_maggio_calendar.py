"""Official Florence monthly opera calendars -> individually verified recite.

The source publishes exact date, clock, opera, composer and auditorium in
each linked calendar entry. Only independently canonical known works can
become promotable facts. Unknown works stay outside the canonical catalog.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from datetime import date, datetime, timezone
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

from opera_atlas.controlled_fetch import AccessDenied, FetchUnavailable, fetch_official_html
from opera_atlas.db import connect, migrate
from scripts.build_verified_catalog import official_local_time
from scripts.daily_ingest import _write_atomic
from scripts.discover_season_indexes import CONFIG, OUTPUT as INDEX, PUBLIC as INDEX_PUBLIC, eligible, validate_config
from scripts.collect_candidate_details import OUTPUT as EVIDENCE, PUBLIC as EVIDENCE_PUBLIC
from scripts.publish_catalog_v2 import ROOT, REGISTRY, normalized

SOURCE="maggio-fiorentino-calendar-2027"
ORIGIN="https://www.maggiofiorentino.com/"
VENUE_LABEL="Teatro del Maggio - Sala Grande"
VENUE="Teatro del Maggio Musicale Fiorentino"
VENUES={VENUE_LABEL:VENUE,"Cavea del Teatro del Maggio":VENUE,"Teatro Goldoni":"Teatro Goldoni"}
HEALTH=ROOT/"data"/"maggio-calendar-health.json"
MONTHS={"january":1,"february":2,"march":3,"april":4,"may":5,"june":6,
        "july":7,"august":8,"september":9,"october":10,"november":11,"december":12,
        "gennaio":1,"febbraio":2,"marzo":3,"aprile":4,"maggio":5,"giugno":6,
        "luglio":7,"agosto":8,"settembre":9,"ottobre":10,"novembre":11,"dicembre":12}
DAYWORDS={"monday","tuesday","wednesday","thursday","friday","saturday","sunday",
          "lunedì","martedì","mercoledì","giovedì","venerdì","sabato","domenica"}
CARD=re.compile(
    r"^Opera\s+([0-3]?\d)\s+([A-Za-zÀ-ÿ]+)\s+([A-Za-zÀ-ÿ]+)\s+"
    r"([01]?\d|2[0-3]):([0-5]\d)\s+"
    r"(Teatro del Maggio\s*-\s*Sala Grande|Cavea del Teatro del Maggio|Teatro Goldoni)\s+(.+)$",re.I)

class Anchors(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.link=None
        self.parts=[]
        self.items=[]
    def handle_starttag(self,tag,attrs):
        if tag=="a" and self.link is None:
            self.link=dict(attrs).get("href")
            self.parts=[]
    def handle_data(self,data):
        if self.link is not None:self.parts.append(' '+data+' ')
    def handle_endtag(self,tag):
        if tag=="a" and self.link is not None:
            self.items.append((self.link," ".join("".join(self.parts).split())))
            self.link=None
            self.parts=[]

def month_url(year:int,month:int)->str:
    if not 2026<=year<=2098 or not 1<=month<=12:
        raise ValueError("invalid Florence calendar month")
    return f"{ORIGIN}calendario/{year}/{month:02d}/opera"

def months_from(today:date,*,count:int=8)->list[str]:
    if not 1<=count<=13:raise ValueError("invalid bounded month count")
    return [month_url((today.year*12+today.month-1+i)//12,
                      (today.year*12+today.month-1+i)%12+1)
            for i in range(count)]

def canonical_key(value:str)->str:
    return " ".join(normalized(value).replace("’","'").split())

def matches_published_reobservation(observation:dict, manifest:dict)->bool:
    """Recognize only already-published Florence slots, even without a credit.

    The official detail can omit the composer. This is not sufficient for
    promotion; it can only close a repeat of an exact, uniquely matched
    production. A new date, clock, title, venue or conflicting credit stays
    in review. Never erase dates absent from the latest detail.
    """
    from zoneinfo import ZoneInfo
    url=observation.get("source_url")
    facts=observation.get("event_facts")
    if (observation.get("source_key")!=SOURCE
            or observation.get("status")!="needs_editorial_review"
            or not isinstance(url,str) or not eligible(SOURCE,url)
            or not re.fullmatch(r"[a-f0-9]{64}",str(observation.get("content_sha256","")))
            or not isinstance(facts,list) or not facts):
        return False

    def matches(p):
        if (p.get("source_url")!=url or p.get("municipality")!="Firenze"
                or not p.get("composer") or not p.get("title")):
            return False
        slots={tuple(x) for x in p.get("dates",[])}
        for fact in facts:
            try:
                local=datetime.fromisoformat(fact["starts_at"])
                if local.utcoffset() is None:return False
                local=local.astimezone(ZoneInfo("Europe/Rome"))
                if local.date().isoformat()!=fact["date"]:return False
                if (fact["date"],local.strftime("%H:%M")) not in slots:return False
                if canonical_key(fact["event_title"])!=canonical_key(p["title"]):return False
                venue=VENUES.get(fact["venue"],fact["venue"])
                if venue not in VENUES.values() or venue!=p["venue"]:return False
                credit=fact.get("composer")
                if credit and canonical_key(credit)!=canonical_key(p["composer"]):return False
            except (KeyError,TypeError,ValueError,AttributeError):
                return False
        return True

    return sum(matches(p) for p in manifest.get("productions",[]))==1


def parse_month(html:str,*,url:str,registry:dict,today:date,
                evidence:dict|None=None, observed_links:set|None=None)->list[dict]:
    target=urlsplit(url)
    match=re.fullmatch(r"/calendario/(20\d{2})/(\d{2})/opera",target.path)
    if (target.scheme!="https" or target.hostname!="www.maggiofiorentino.com"
        or target.port is not None or target.username or target.password
        or target.query or target.fragment or not match):
        raise ValueError("untrusted Florence monthly source")
    year,month=int(match[1]),int(match[2])
    if not 2026<=year<=2098 or not 1<=month<=12:
        raise ValueError("unsupported Florence calendar year/month")
    known=list(registry.get("works",{}).values())
    # Official performance H1 and venue from detail identify the new title;
    # calendar cards independently credit its composer. Never parse URL slugs.
    credited={}
    for entry in (evidence or {}).get("evidence",[]):
        urlref=entry.get("source_url")
        if (entry.get("source_key")!=SOURCE or
            entry.get("status")!="needs_editorial_review" or
            not isinstance(urlref,str) or not eligible(SOURCE,urlref)):
            continue
        entries=entry.get("event_facts",[])
        if not isinstance(entries,list) or not entries or not all(
            isinstance(x,dict) for x in entries):continue
        titles={x.get("event_title") for x in entries}
        venues={x.get("venue") for x in entries}
        composers={x.get("composer") for x in entries if
                   isinstance(x.get("composer"),str) and x["composer"].strip()}
        if len(titles)!=1 or len(venues)!=1 or len(composers)>1:continue
        title=next(iter(titles))
        venue=next(iter(venues))
        if (not isinstance(title,str) or not title.strip() or
            venue not in VENUES.values()):continue
        slots={(r.get("date"),r.get("starts_at")) for r in entries
               if r.get("date") and r.get("starts_at")}
        credited.setdefault(urlref,[]).append((title,venue,next(iter(composers)) if composers else None,slots))
    reader=Anchors()
    reader.feed(html)
    rows={}
    for href,label in reader.items:
        detail=urljoin(url,href)
        candidate=urlsplit(detail)
        if (candidate.scheme!="https" or candidate.hostname!="www.maggiofiorentino.com"
            or candidate.query or candidate.fragment or candidate.port is not None
            or candidate.username or candidate.password
            or not eligible(SOURCE,detail)):
            continue
        found=CARD.fullmatch(label)
        if not found:continue
        daytext,monthname,weekday,hh,mm,venue_label,credit=found.groups()
        if MONTHS.get(monthname.casefold())!=month or weekday.casefold() not in DAYWORDS:
            continue
        venue=VENUES.get(next((v for v in VENUES if v.casefold()==venue_label.casefold()),""))
        if venue is None:continue
        try:
            day=date(year,month,int(daytext))
        except ValueError:
            continue
        if day<today:continue
        if observed_links is not None:
            observed_links.add((detail,url))
        # Explicit source card must state BOTH full title and composer,
        # immediately together in either order before any staff credits.
        credit=canonical_key(credit)
        matches=[]
        for work in known:
            title=canonical_key(work["title"])
            composer=canonical_key(work["composer"])
            if (credit.startswith(title+" "+composer)
                or credit.startswith(composer+" "+title)):
                matches.append(work)
        if len(matches)>1:continue
        if len(matches)==1:
            work=matches[0]
            title,composer=work["title"],work["composer"]
        else:
            # Recycled URLs can contain multiple retained observations.
            # Independently corroborate the exact dated local slot, venue
            # and title; never treat an old title as the new card's prefix.
            clock=official_local_time(day.isoformat(),f"{int(hh):02d}:{mm}")
            verified=set()
            for title,place,old_composer,slots in credited.get(detail,[]):
                if place!=venue or (day.isoformat(),clock) not in slots:
                    continue
                primary=canonical_key(title)
                if not credit.startswith(primary+" "):continue
                author=credit[len(primary)+1:]
                if (not re.fullmatch(r"[a-zà-ÿ][\w'’.-]+(?:\s+[a-zà-ÿ][\w'’.-]+){1,4}",author,re.I)
                    or author.split()[0] in {"direttore","regia","maestro","soprano",
                                              "tenore","baritono","coro","orchestra"}):
                    continue
                if old_composer and canonical_key(old_composer)!=author:continue
                verified.add((title,old_composer or " ".join(token.capitalize() for token in author.split())))
            if len(verified)!=1:continue
            title,composer=verified.pop()
        key=(detail,day.isoformat())
        row={"official_url":detail,"event_title":title,
             "composer":composer,"venue":venue,
             "date":day.isoformat(),
             "starts_at":official_local_time(day.isoformat(),f"{int(hh):02d}:{mm}")}
        if key in rows and rows[key]!=row:
            raise ValueError("conflicting official Florence ticket card")
        rows[key]=row
    return sorted(rows.values(),key=lambda x:(x["official_url"],x["date"]))

class ObservationConflict(ValueError):
    """Conflicting source observations require review, not a catalog rollback."""


def combine(candidates:dict,evidence:dict,observations:list[dict],*,at:str):
    """Atomically add official facts while retaining previous verified data."""
    if candidates.get("schema_version")!=1 or evidence.get("schema_version")!=1:
        raise ValueError("invalid existing candidate catalog")
    updated={x["id"]:dict(x) for x in candidates.get("candidates",[])}
    facts={x["candidate_id"]:dict(x) for x in evidence.get("evidence",[])}
    by_url={}
    for item in observations:
        if item["date"]!=item["starts_at"][:10] or not eligible(SOURCE,item["official_url"]):
            raise ValueError("invalid official Florence observation")
        by_url.setdefault(item["official_url"],[]).append(item)
    from opera_atlas.reobservations import base_id, observation_id, edition_match, split_distant_recitals
    for url,rows in sorted(by_url.items()):
        original=base_id(SOURCE,url)
        prev=updated.get(original)
        if prev and (prev.get("source_key")!=SOURCE or prev.get("official_url")!=url):
            raise ValueError("candidate identifier collision")
        if not prev:
            updated[original]={"id":original,"source_key":SOURCE,"official_url":url,
                               "first_seen":at,"last_seen":at,"status":"needs_review"}
        identities={}
        for row in rows:
            identity=(row["event_title"],row["composer"],row["venue"])
            identities.setdefault(identity,[]).append(row)
        for identity,group in sorted(identities.items()):
            for subset in split_distant_recitals({"event_facts":group}):
                incoming=subset["event_facts"]
                days={r["date"] for r in incoming}
                index=month_url(int(min(days)[:4]),int(min(days)[5:7]))
                previous_rows=[r for r in facts.values()
                               if r.get("source_key")==SOURCE and r.get("source_url")==url]
                matching=[]
                for record in previous_rows:
                    old=record.get("event_facts",[])
                    if not old:continue
                    same=all(canonical_key(r.get("event_title",""))==canonical_key(identity[0])
                             and r.get("venue")==identity[2]
                             and (not r.get("composer") or canonical_key(r["composer"])==canonical_key(identity[1]))
                             for r in old)
                    if same:
                        matching.append({"id":record["candidate_id"],
                                         "dates":[(r["date"],r["starts_at"]) for r in old]})
                    elif any(r["date"] in days for r in old):
                        raise ObservationConflict("conflicting work on previously verified day")
                chosen=None
                if matching:
                    found,outcome=edition_match(matching,days,index)
                    if outcome=="ambiguous":
                        raise ObservationConflict("ambiguous Florence edition identity")
                    if found:chosen=found["id"]
                if chosen is None:
                    if not previous_rows and updated[original]["status"]!="already_catalogued":
                        chosen=original
                    else:
                        # Keep earlier observations and their permanent
                        # publication identities. Use a distinct source-bound
                        # candidate for the new dated programme instance.
                        month=at[:7]
                        chosen=observation_id(SOURCE,url,index,month)
                        existed=updated.get(chosen)
                        if existed and chosen in facts:
                            raise ObservationConflict("multiple distinct editions in same observation window")
                        updated[chosen]={**(existed or {"id":chosen,"source_key":SOURCE,
                            "official_url":url,"first_seen":at,"reobserves":original,
                            "observation_index_url":index,"observation_month":month}),
                            "status":"needs_review","last_seen":at}
                c=updated.get(chosen)
                if c is None or c.get("source_key")!=SOURCE or c.get("official_url")!=url:
                    raise ValueError("official detail identifier collision")
                updated[chosen]={**c,"status":"needs_review","last_seen":at}
                previous=facts.get(chosen)
                merged={}
                for item in (previous or {}).get("event_facts",[]):
                    if item["date"] in merged:raise ValueError("duplicate previously verified date")
                    merged[item["date"]]=item
                for item in incoming:
                    fact={key:item[key] for key in ("event_title","composer","venue","date","starts_at")}
                    day=item["date"]
                    if day in merged and merged[day]!=fact:
                        former=merged[day]
                        only_missing_credit=(not former.get("composer") and
                            all(former.get(field)==fact.get(field) for field in
                                ("event_title","venue","date","starts_at")))
                        if not only_missing_credit:
                            raise ObservationConflict("conflicting published source timing requires review")
                    merged[day]=fact
                facts[chosen]={"candidate_id":chosen,"source_key":SOURCE,"source_url":url,
                              "checked_at":at,"status":"needs_editorial_review",
                              "event_facts":[merged[day] for day in sorted(merged)]}
    return ({"schema_version":1,"candidates":sorted(updated.values(),key=lambda x:x["id"])},
            {"schema_version":1,"evidence":sorted(facts.values(),key=lambda x:x["candidate_id"])})

def combine_independent_productions(candidates:dict,evidence:dict,observations:list[dict],*,at:str):
    """Quarantine a conflicting production without discarding other observations.

    Registry corruption, identifier collisions and invalid input still fail
    closed. All dates from one production are accepted or withheld together.
    """
    if candidates.get("schema_version")!=1 or evidence.get("schema_version")!=1:
        raise ValueError("invalid existing candidate catalog")
    groups={}
    for item in observations:
        groups.setdefault(item["official_url"],[]).append(item)
    conflicts=[]
    accepted=0
    for url,rows in sorted(groups.items()):
        try:
            candidates,evidence=combine(candidates,evidence,rows,at=at)
        except ObservationConflict:
            conflicts.append({"official_url":url,"status":"review_required",
                              "reason":"conflicting_source_timing"})
        else:
            accepted+=len(rows)
    return candidates,evidence,conflicts,accepted


def scan(*,today:date,fetcher=fetch_official_html,network_enabled:bool=False,
         horizon:int=13):
    from opera_atlas.controlled_fetch import scoped_robots_fetcher
    fetcher=scoped_robots_fetcher(fetcher)
    config=json.loads(CONFIG.read_text(encoding="utf-8"))
    source=next(x for x in validate_config(config) if x["key"]==SOURCE)
    if source["access_status"]!="approved":
        raise AccessDenied("Florence source not approved")
    registry=json.loads(REGISTRY.read_text(encoding="utf-8"))
    candidates=json.loads(INDEX.read_text(encoding="utf-8"))
    evidence=json.loads(EVIDENCE.read_text(encoding="utf-8"))
    timestamp=datetime.now(timezone.utc).isoformat(timespec="seconds")
    db=connect()
    observations=[]
    observed_links=set()
    status=[]
    try:
        migrate(db)
        db.execute("INSERT OR IGNORE INTO sources(official_url,access_status) VALUES (?, 'approved')",
                   (ORIGIN,))
        sid=db.execute("SELECT id FROM sources WHERE official_url=?",(ORIGIN,)).fetchone()["id"]
        for url in months_from(today,count=horizon):
            try:
                if not network_enabled:raise AccessDenied("network disabled")
                page=fetcher(db,source_id=sid,url=url,network_enabled=True)
                month_links=set()
                parsed=parse_month(page.html,url=url,registry=registry,
                                   today=today,evidence=evidence,observed_links=month_links)
                observed_links.update(month_links)
                observations.extend(parsed)
                status.append({"url":url,"status":"verified","known_recite":len(parsed)})
            except (AccessDenied,FetchUnavailable,ValueError) as exc:
                status.append({"url":url,"status":"unavailable_or_unstructured",
                               "reason":type(exc).__name__})
    finally:
        db.close()
    # Discovery must also retain unfamiliar opera cards from every month of
    # the rolling horizon, not just known works or the January index.
    from opera_atlas.reobservations import base_id, schedule
    from scripts.discover_season_indexes import classify, reviewed_source_urls
    seen={x["id"]:dict(x) for x in candidates["candidates"]}
    reviewed=reviewed_source_urls()
    for detail,index in sorted(observed_links):
        cid=base_id(SOURCE,detail)
        if cid not in seen:
            seen[cid]={"id":cid,"source_key":SOURCE,"official_url":detail,
                       "status":classify(SOURCE,detail,reviewed),
                       "first_seen":timestamp,"last_seen":timestamp}
    schedule(seen,[(SOURCE,detail,index,False) for detail,index in observed_links],at=timestamp)
    candidates={**candidates,"candidates":sorted(seen.values(),key=lambda row:row["id"])}
    next_candidates,next_evidence,conflicts,accepted=combine_independent_productions(
        candidates,evidence,observations,at=timestamp)
    return next_candidates,next_evidence,{"schema_version":1,"checked_at":timestamp,
                                          "sources":status,"observed_recite":accepted,
                                          "parsed_recite":len(observations),
                                          "production_conflicts":conflicts}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--allow-network",action="store_true")
    args=parser.parse_args()
    candidates,evidence,health=scan(today=date.today(),network_enabled=args.allow_network)
    _write_atomic(INDEX,candidates)
    _write_atomic(INDEX_PUBLIC,candidates)
    _write_atomic(EVIDENCE,evidence)
    _write_atomic(EVIDENCE_PUBLIC,evidence)
    _write_atomic(HEALTH,health)
    print(json.dumps({"florence_known_recite":health["observed_recite"],
                      "monthly_results":health["sources"],
                      "production_conflicts":health["production_conflicts"]},ensure_ascii=False))

if __name__=="__main__":
    main()
