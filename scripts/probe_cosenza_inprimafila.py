"""Read-only targeted check of currently advertised official ticket URLs.

Historical titles and recital counts are checked by parser unit tests, not
required to remain online. A new unclassified detail is reported for review.
No writes to source health, candidates or catalogue are performed.
"""
from __future__ import annotations
import json
import re
from urllib.parse import urlsplit
from opera_atlas.cosenza_inprimafila_opera import KEY, INDEX, HOST, extract_index, parse_detail, parse_season_summary


def probe(fetch, classify):
    links=extract_index(fetch(INDEX),url=INDEX,min_links=1)
    results=[]; summaries={}; details={}
    for url in links:
        state=classify(url)
        if state=="excluded_nonopera":
            results.append({"url":url,"status":"excluded_nonopera"});continue
        html=fetch(url)
        is_summary=bool(re.search(r"/stagione-lirica-20\d{2}-cosenza/?$",urlsplit(url).path,re.I))
        try:
            productions=(parse_season_summary(html,url=url) if is_summary else [parse_detail(html,url=url)])
        except ValueError as exc:
            if state=="already_catalogued":
                raise ValueError(f"Published source still linked but not validated: {url}") from exc
            results.append({"url":url,"status":"requires_editorial_review","reason":str(exc)});continue
        for title,composer,venue,recite in productions:
            target=summaries if is_summary else details
            target.setdefault((title,composer,venue),set()).update(recite)
        results.append({"url":url,"status":"verified_opera_evidence","productions":len(productions),"recite":sum(len(row[3]) for row in productions)})
    # Compare independently present summary and individual pages by work, venue
    # and shared day. Retired ticket URLs are not a failure; unrelated or
    # separately advertised dates may legitimately be present in only one.
    for key in summaries.keys() & details.keys():
        a,b=summaries[key],details[key]
        for day in {d for d,_ in a}&{d for d,_ in b}:
            x={t for d,t in a if d==day}; y={t for d,t in b if d==day}
            if not (x<=y or y<=x):
                raise ValueError(f"Conflicting official recital times for {key[0]} on {day}")
    return {"index_verified":True,"eligible_links":len(links),"verified_opera_sources":sum(r["status"]=="verified_opera_evidence" for r in results),"review_required":sum(r["status"]=="requires_editorial_review" for r in results),"excluded_nonopera":sum(r["status"]=="excluded_nonopera" for r in results),"sources":results}


def main():
    from opera_atlas.db import connect,migrate
    from opera_atlas.controlled_fetch import scoped_robots_fetcher
    fetcher=scoped_robots_fetcher()
    from scripts.discover_season_indexes import classify,reviewed_source_urls
    with connect() as db:
        migrate(db)
        origin=f"https://{HOST}/"
        db.execute("INSERT OR IGNORE INTO sources(official_url,access_status) VALUES (?, 'approved')",(origin,))
        sid=db.execute("SELECT id FROM sources WHERE official_url=?",(origin,)).fetchone()["id"]
        reviewed=reviewed_source_urls()
        report=probe(lambda url:fetcher(db,source_id=sid,url=url,network_enabled=True).html,
                     lambda url:classify(KEY,url,reviewed))
        print(json.dumps(report,ensure_ascii=False))
        if report["review_required"]:
            print("::warning::New unclassified ticket events require editorial review; no catalogue data is published by this check.")

if __name__=="__main__":
    main()
