"""Advance theatre season indexes automatically after verifying the next season.

No inferred page is activated unless its exact official HTTPS URL passes the
usual fresh robots gate AND yields a complete, nonempty production index.
The last known working season remains unchanged on any failure.
"""
from __future__ import annotations
import argparse
import json
import re
from datetime import date,datetime,timezone
from urllib.parse import urlsplit
from opera_atlas.controlled_fetch import AccessDenied,FetchUnavailable,fetch_official_html
from opera_atlas.db import connect,migrate
from scripts.discover_season_indexes import CONFIG,validate_config,extract
from scripts.daily_ingest import _write_atomic
from scripts.publish_catalog_v2 import ROOT

HEALTH=ROOT/"data"/"season-rollover-health.json"
from opera_atlas.umbria_tour import VENUES as UMBRIA_VENUES, season_year as umbria_year
ROLLOVER_KEYS={
    *UMBRIA_VENUES,
    "cilea-reggio-rolling-opera",
    "lirico-gaber-milano-rolling-opera",
    "pesaro-rof-2026",
    "martina-valle-itria-2026",
    "trapani-luglio-musicale-2026",
    "scala-season-2026-27",
    "fenice-opera-2026-27",
    "massimo-season-2026-27",
    "maggio-fiorentino-calendar-2027",
    "piacenza-opera-2026-27",
    "spoleto-tls-lirica-2026",
    "puccini-torre-del-lago-2027",
    "giglio-lucca-opera-2026-27",
    "carlo-felice-season-2026-27",
    "messina-vittorio-opera-2026-27",
    "petruzzelli-opera-2027",
    "donizetti-opera-2027",
    "jesi-opera-season-2027",
    "ancona-opera-season-2027",
    "ferrara-season-opera-2027-28",
    "chieti-marrucino-season-2027",
    "modena-municipal-opera-2027-28",
    "rovigo-sociale-season-2027-28",
    "treviso-del-monaco-season-2027-28",
    "padova-verdi-season-2027",
    "lecce-provincia-season-2027",
    "festival-verdi-rolling",
    "macerata-festival-rolling",
}

def next_index(source:dict,*,today:date,allow_early:bool=False)->str|None:
    key=source["key"]
    if key not in ROLLOVER_KEYS or source["access_status"]!="approved":
        return None
    url=urlsplit(source["url"])
    if key=="cilea-reggio-rolling-opera":
        from opera_atlas.cilea_opera import year as cilea_year
        try: year=cilea_year(source["url"])
        except ValueError:return None
        if year>=2099 or (not allow_early and today<date(year,10,1)):return None
        return f"https://www.catonateatro.it/edizione/teatro-cilea-{year+1}/"
    if key in UMBRIA_VENUES:
        try: year=umbria_year(source["url"])
        except ValueError: return None
        if year>=2099 or (not allow_early and today<date(year,10,1)):return None
        return f"https://www.tls-belli.it/stagione-lirica-{year+1}/"
    if key=="lirico-gaber-milano-rolling-opera":
        match=re.fullmatch(r"/stagione-(20\d{2})-(20\d{2})/",url.path)
        if (not match or url.hostname!="teatroliricogiorgiogaber.it"
                or int(match[2])!=int(match[1])+1 or not 2026<=int(match[1])<2098):
            return None
        start=int(match[1])
        if not allow_early and today<date(start+1,6,1):
            return None
        return f"https://{url.hostname}/stagione-{start+1}-{start+2}/"
    if key=="pesaro-rof-2026":
        m=re.fullmatch(r"/archivio/stagione-(20\d{2})/",url.path)
        if not m or url.hostname!="www.rossinioperafestival.it":return None
        year=int(m[1])
        if year<2026 or year>=2099 or (
            not allow_early and today<date(year,9,1)):
            return None
        return f"https://www.rossinioperafestival.it/archivio/stagione-{year+1}/"
    if key=="martina-valle-itria-2026":
        match=re.fullmatch(r"/programma-(20\d{2})",url.path)
        if not match or url.hostname!="www.festivaldellavalleditria.it":return None
        year=int(match[1])
        if year<2026 or year>=2099 or (
            not allow_early and today<date(year,9,1)):
            return None
        return f"https://www.festivaldellavalleditria.it/programma-{year+1}"
    if key=="trapani-luglio-musicale-2026":
        m=re.fullmatch(r"/it/luglio-musicale-stagioni/stagione-(20\d{2})/",url.path)
        if not m or url.hostname!="www.lugliomusicale.it":return None
        year=int(m[1])
        if year<2026 or year>=2099 or (
            not allow_early and today<date(year,10,1)):
            return None
        return (f"https://www.lugliomusicale.it/it/luglio-musicale-stagioni/"
                f"stagione-{year+1}/")
    if key=="festival-verdi-rolling":
        from opera_atlas.festival_verdi_future import edition_year,next_edition
        try: year=edition_year(source["url"])
        except ValueError: return None
        if not allow_early and today<date(year,9,1):
            return None
        return next_edition(source["url"])
    if key=="macerata-festival-rolling":
        from opera_atlas.macerata_future_parser import edition_year,next_edition
        try:year=edition_year(source["url"])
        except ValueError:return None
        if not allow_early and today<date(year,9,1):
            return None
        return next_edition(source["url"])
    if key in {
            "chieti-marrucino-season-2027","modena-municipal-opera-2027-28",
            "rovigo-sociale-season-2027-28","treviso-del-monaco-season-2027-28",
            "padova-verdi-season-2027","lecce-provincia-season-2027"}:
        from opera_atlas.six_future_seasons import next_url
        return next_url(key,source["url"],today=today,allow_early=allow_early)
    if key=="ferrara-season-opera-2027-28":
        match=re.fullmatch(
            r"/it/rassegna/teatro-comunale-ferrara-opera-danza-(20\d{2})-(20\d{2})/",
            url.path)
        if not match:return None
        start,end=map(int,match.groups())
        if (start<2027 or start>=2098 or end!=start+1
                or (not allow_early and today<date(end,6,1))):
            return None
        return (f"https://{url.hostname}/it/rassegna/"
                f"teatro-comunale-ferrara-opera-danza-{start+1}-{end+1}/")
    if key in ("jesi-opera-season-2027","ancona-opera-season-2027"):
        pattern=(r"/lirica/programma-stagione-lirica-(20\d{2})/"
                 if key.startswith("jesi-") else r"/stagione-lirica-(20\d{2})/")
        match=re.fullmatch(pattern,url.path)
        if not match:return None
        year=int(match[1])
        if (year<2027 or year>=2099
                or (not allow_early and today<date(year,9,1))):
            return None
        path=(f"/lirica/programma-stagione-lirica-{year+1}/"
              if key.startswith("jesi-") else f"/stagione-lirica-{year+1}/")
        return f"https://{url.hostname}{path}"
    if key=="donizetti-opera-2027":
        match=re.fullmatch(r"/it/opere-(20\d{2})/",url.path)
        if not match:return None
        year=int(match[1])
        if (year<2027 or year>=2099
                or (not allow_early and today<date(year,9,1))):
            return None
        return f"https://{url.hostname}/it/opere-{year+1}/"
    if key=="petruzzelli-opera-2027":
        match=re.fullmatch(r"/opera-e-balletto-(20\d{2})/",url.path)
        if not match:return None
        year=int(match[1])
        if (year<2027 or year>=2099
                or (not allow_early and today<date(year,9,1))):
            return None
        return f"https://{url.hostname}/opera-e-balletto-{year+1}/"
    if key=="messina-vittorio-opera-2026-27":
        match=re.fullmatch(r"/event_listing_type/opera-(\d{2})-(\d{2})/",url.path)
        if not match:return None
        start=2000+int(match[1])
        if (start<2026 or int(match[2])!=(start+1)%100 or start>=2098
                or (not allow_early and today<date(start+1,6,1))):
            return None
        return (f"https://{url.hostname}/event_listing_type/"
                f"opera-{(start+1)%100:02d}-{(start+2)%100:02d}/")
    if key=="carlo-felice-season-2026-27":
        match=re.fullmatch(
            r"/rassegna-stagione-opera-danza-musical-(20\d{2})-(\d{2})/",
            url.path)
        if not match:return None
        start=int(match[1])
        if (int(match[2])!=(start+1)%100 or start>=2098
                or (not allow_early and today<date(start+1,6,1))):
            return None
        return (f"https://{url.hostname}/"
                f"rassegna-stagione-opera-danza-musical-{start+1}-{(start+2)%100:02d}/")
    if key=="giglio-lucca-opera-2026-27":
        match=re.fullmatch(r"/it/cartellone/lirica/stagione-(20\d{2})-(20\d{2})/",url.path)
        if not match:return None
        start=int(match[1])
        if (int(match[2])!=start+1
                or (not allow_early and today<date(start+1,6,1)) or start>=2098):
            return None
        return (f"https://{url.hostname}/it/cartellone/lirica/"
                f"stagione-{start+1}-{start+2}/")
    if key=="puccini-torre-del-lago-2027":
        m=re.fullmatch(r"/en/(\d{2,3})(?:st|nd|rd|th)-puccini-festival-(20\d{2})/",url.path)
        if not m:return None
        edition,year=int(m[1]),int(m[2])
        if edition!=year-1954 or year>=2099 or (
            not allow_early and today<date(year,9,1)):
            return None
        nxt=edition+1
        suffix=("th" if nxt%100 in (11,12,13) else
                {1:"st",2:"nd",3:"rd"}.get(nxt%10,"th"))
        return f"https://{url.hostname}/en/{nxt}{suffix}-puccini-festival-{year+1}/"
    if key=="spoleto-tls-lirica-2026":
        match=re.fullmatch(r"/stagione-lirica-(20\d{2})/",url.path)
        if not match:return None
        year=int(match[1])
        if (not allow_early and today<date(year,10,1)) or year>=2099:return None
        return f"https://{url.hostname}/stagione-lirica-{year+1}/"
    if key=="piacenza-opera-2026-27":
        match=re.fullmatch(r"/stagioni/stagione-(\d{2})-(\d{2})/",url.path)
        if not match:return None
        start=2000+int(match[1])
        if (int(match[2])!=(start+1)%100
                or (not allow_early and today<date(start+1,6,1)) or start>=2098):
            return None
        return (f"https://{url.hostname}/stagioni/"
                f"stagione-{(start+1)%100:02d}-{(start+2)%100:02d}/")
    if key=="maggio-fiorentino-calendar-2027":
        match=re.fullmatch(r"/calendario/(20\d{2})/01/opera",url.path)
        if not match:return None
        year=int(match[1])
        if (not allow_early and today<date(year,6,1)) or year>=2099:return None
        return f"https://{url.hostname}/calendario/{year+1}/01/opera"
    if key=="scala-season-2026-27":
        match=re.fullmatch(r"/it/stagione/(20\d{2})-(20\d{2})/index\.html",url.path)
    elif key=="fenice-opera-2026-27":
        match=re.fullmatch(r"/event-category/opera-(20\d{2})-(\d{2})/",url.path)
    else:
        match=re.fullmatch(r"/la-stagione-(20\d{2})-(\d{2})/",url.path)
    if not match:return None
    start=int(match[1])
    if ((not allow_early and today<date(start+1,6,1)) or start>=2098):
        return None
    next_start=start+1
    if key=="scala-season-2026-27":
        path=f"/it/stagione/{next_start}-{next_start+1}/index.html"
    elif key=="fenice-opera-2026-27":
        path=f"/event-category/opera-{next_start}-{(next_start+1)%100:02d}/"
    else:
        path=f"/la-stagione-{next_start}-{(next_start+1)%100:02d}/"
    return f"https://{url.hostname}{path}"

def roll(config:dict,*,today:date,network_enabled:bool=False,
         fetcher=fetch_official_html)->tuple[dict,list[dict]]:
    entries=validate_config(config)
    updated=json.loads(json.dumps(config))
    statuses=[]
    db=connect()
    try:
        migrate(db)
        for item in updated["sources"]:
            prospective=next_index(item,today=today)
            if prospective is None:continue
            if not network_enabled:
                statuses.append({"key":item["key"],"status":"network_disabled"})
                continue
            try:
                db.execute("INSERT OR IGNORE INTO sources(official_url,access_status) VALUES (?, 'approved')",
                           (item["official_url"],))
                source_id=db.execute("SELECT id FROM sources WHERE official_url=?",
                              (item["official_url"],)).fetchone()["id"]
                page=fetcher(db,source_id=source_id,url=prospective,network_enabled=True)
                links=extract(item["key"],prospective,page.html,item["min_links"])
                if item["key"] == "cilea-reggio-rolling-opera":
                    # The mixed Cilea index alone cannot establish an opera
                    # season. Verify at least one first-party detail before
                    # switching the last known working index.
                    from opera_atlas.cilea_opera import parse as parse_cilea, year as cilea_year
                    from scripts.publish_catalog_v2 import REGISTRY
                    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
                    verified = False
                    for link in links[:12]:
                        try:
                            detail = fetcher(db, source_id=source_id, url=link, network_enabled=True)
                            rows = parse_cilea(detail.html, link, registry)
                            verified = any(int(row["date"][:4]) == cilea_year(prospective) for row in rows)
                        except (AccessDenied, FetchUnavailable, ValueError, OSError):
                            continue
                        if verified:
                            break
                    if not verified:
                        raise ValueError("Cilea future opera detail not verified")
                # Index content must be structured and from the requested
                # official season, not a generic redirect or legacy index.
                if item["key"]=="scala-season-2026-27":
                    expected=urlsplit(prospective).path.replace("/index.html","/opera/")
                    if not all(urlsplit(x).path.startswith(expected) for x in links):
                        raise ValueError("mixed Scala season results")
                item["url"]=prospective
                statuses.append({"key":item["key"],"status":"rolled",
                                 "new_index_url":prospective,"links":len(links)})
            except (AccessDenied,FetchUnavailable,ValueError,OSError) as exc:
                statuses.append({"key":item["key"],"status":"kept_last_known_good",
                                 "reason":type(exc).__name__})
    finally:
        db.close()
    validate_config(updated)
    return updated,statuses

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--allow-network",action="store_true")
    args=parser.parse_args()
    config=json.loads(CONFIG.read_text(encoding="utf-8"))
    updated,statuses=roll(config,today=date.today(),network_enabled=args.allow_network)
    if updated!=config:_write_atomic(CONFIG,updated)
    _write_atomic(HEALTH,{"schema_version":1,"checked_at":datetime.now(timezone.utc).isoformat(
        timespec="seconds"),"outcomes":statuses})
    print(json.dumps({"rollovers":sum(x["status"]=="rolled" for x in statuses),
                      "outcomes":statuses}))
if __name__=="__main__":
    main()
