"""Bounded re-observation of already catalogued live event URLs.

A new observation has its own discovery/evidence ID; the previous observation
and the permanent publication identities are not rewritten.
"""
from datetime import datetime, timedelta, timezone
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
INTERVAL = timedelta(days=30)
MAX_NEW = 8


def base_id(key, url):
    return "oa-index-" + hashlib.sha256((key + "|" + url).encode()).hexdigest()[:20]


def observation_id(key, url, index, month):
    return "oa-index-" + hashlib.sha256(
        (key + "|" + url + "|reobserve|" + index + "|" + month).encode()
    ).hexdigest()[:20]


def stamp(value):
    try:
        dt = datetime.fromisoformat(value)
        return dt.astimezone(timezone.utc) if dt.tzinfo else None
    except (ValueError, TypeError):
        return None


@lru_cache(maxsize=1)
def live_sources():
    policy = json.loads((ROOT / "data/season-lifecycle-policy.json").read_text())["sources"]
    audits = json.loads((ROOT / "data/evergreen-reusability-audit.json").read_text())["sources"]
    dynamic = {r["source_key"] for r in audits if r["scope"] == "dynamic_category"}
    rolling = {k for k, row in policy.items() if row["strategy"] == "verified_rollover"}
    # Florence's monthly collector already re-opens observations itself.
    return (dynamic | rolling) - {"maggio-fiorentino-calendar-2027"}


def valid_observation(row, candidates):
    """Check deterministic identity and the immutable parent/source pair."""
    key, url = row.get("source_key"), row.get("official_url")
    index, month = row.get("observation_index_url"), row.get("observation_month")
    if not all(isinstance(v, str) for v in (key, url, index, month)):
        return False
    first=stamp(row.get("first_seen"))
    if (not re.fullmatch(r"20\d{2}-(?:0[1-9]|1[0-2])", month)
            or first is None or first.strftime("%Y-%m")!=month):
        return False
    parent = candidates.get(row.get("reobserves"), {})
    if (row.get("reobserves") != base_id(key, url) or
            parent.get("source_key") != key or parent.get("official_url") != url or
            parent.get("reobserves") is not None):
        return False
    # The index and its detail must remain on the approved origin. Some
    # source adapters use a distinct approved host; those are not widened here.
    try:
        p, q = urlsplit(index), urlsplit(url)
        port=p.port
    except ValueError:
        return False
    return (p.scheme == "https" and p.hostname == q.hostname
            and not p.username and not p.password and not p.fragment
            and port is None
            and row.get("id") == observation_id(key, url, index, month))


def schedule(seen, observations, *, at, limit=MAX_NEW):
    """Open at most one due URL per source and a bounded total per scan.

    observations contains (source key, event URL, verified index URL, is
    future-index). No request is scheduled from a failed index or an excluded
    link. Pending observations are not duplicated on another scan.
    """
    now = stamp(at)
    if now is None:
        return []
    active = live_sources()
    prev = {}
    for row in seen.values():
        if row.get("reobserves"):
            prev.setdefault(row["reobserves"], []).append(row)
    options = {}
    for key, url, index, future in observations:
        if key not in active:
            continue
        parent = seen.get(base_id(key, url))
        if not parent or parent.get("status") != "already_catalogued":
            continue
        history = prev.get(parent["id"], [])
        if any(r.get("status") == "needs_review" for r in history):
            continue
        last = max((x for x in
                    [stamp(parent.get("last_seen")), stamp(parent.get("first_seen")),
                     *(stamp(r.get("first_seen")) for r in history)] if x),
                   default=now)
        # A rollover may have completed before this scan. Detect a genuinely
        # later explicit season using its starting year (not its end year).
        explicit_years=re.findall(r"(?<!\d)(20\d{2})(?!\d)",urlsplit(index).path)
        index_advanced=bool(explicit_years and int(explicit_years[0])>last.year)
        new_index = (future or index_advanced) and not any(
            r.get("observation_index_url") == index for r in history)
        if not new_index and now - last < INTERVAL:
            continue
        month = now.strftime("%Y-%m")
        row = {"id": observation_id(key, url, index, month), "source_key":key,
               "official_url":url, "status":"needs_review", "first_seen":at,
               "last_seen":at, "reobserves":parent["id"],
               "observation_index_url":index, "observation_month":month}
        if row["id"] in seen or not valid_observation(row, seen):
            continue
        # Prefer specific next-season rediscovery over routine sampling.
        priority = (not new_index, last, key, url)
        former = options.get(parent["id"])
        if former is None or priority < former[0]:
            options[parent["id"]] = (priority, row)
    result, sources = [], set()
    for _, row in sorted(options.values(), key=lambda x:x[0]):
        if len(result) >= limit:
            break
        if row["source_key"] not in sources:
            seen[row["id"]] = row
            sources.add(row["source_key"])
            result.append(row["id"])
    return result


def edition_match(existing, days, index_url=None):
    """Return a unique matching edition or a verified separation.

    The caller supplies already source-credited local dates. Shared dates
    identify a production; nearby additional dates can extend it. A full
    year of separation, or distinct dated season index with >=180 days of
    separation, denotes a separate programme instance, not a page identity.
    Ambiguous intermediate gaps remain in review.
    """
    from datetime import date
    incoming = {date.fromisoformat(d) for d in days}
    if not incoming:
        return None, "ambiguous"
    prior = [(p,{date.fromisoformat(d) for d,_ in p["dates"]}) for p in existing]
    overlap = [p for p, dates in prior if dates & incoming]
    if len(overlap) == 1:
        return overlap[0], "existing"
    if overlap:
        return None, "ambiguous"
    gaps = [(min(abs((a-b).days) for a in dates for b in incoming), p, dates)
            for p, dates in prior if dates]
    if not gaps:
        return None,"ambiguous"
    near = [p for gap,p,_ in gaps if gap < 180]
    if len(near) == 1:
        return near[0], "existing"
    if near:
        return None, "ambiguous"
    # Verified explicit year in an official new season route (e.g. 2028,
    # stagione-28-29, edizione-28). A date itself proves time, not season.
    years = set()
    if index_url:
        path = urlsplit(index_url).path
        years.update(int(y) for y in re.findall(r"(?<!\d)(20\d{2})(?!\d)",path))
        years.update(2000+int(y) for y in re.findall(r"(?:stagione|edizione|opera)[-/](\d{2})(?!\d)",path))
    explicit = bool(years & {d.year for d in incoming})
    if all(gap >= 365 or (explicit and all(a.year!=b.year for a in dates for b in incoming))
           for gap,_,dates in gaps):
        return None, "new"
    return None,"ambiguous"

def split_distant_recitals(record):
    """Keep distinct explicitly dated annual groups, allowing multi-month runs."""
    from datetime import date
    rows=record.get("event_facts",[])
    try:
        by_day=sorted({date.fromisoformat(x["date"]) for x in rows})
    except (ValueError,TypeError,KeyError):
        return [record]
    groups=[]
    for day in by_day:
        if not groups or (day-groups[-1][-1]).days>=365:
            groups.append([])
        groups[-1].append(day)
    if len(groups)<2:
        return [record]
    return [{**record,"event_facts":[r for r in rows if
                date.fromisoformat(r["date"]) in group]} for group in groups]
