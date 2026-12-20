"""First-party review of Pordenone public dates and the Sabbioneta piano reduction."""
from copy import deepcopy

PORDENONE = {
    "https://teatroverdipordenone.it/spettacolo/norma/":
        ("Norma", "Vincenzo Bellini", "2027-06-25", "20:00"),
    "https://teatroverdipordenone.it/spettacolo/aida/":
        ("Aida", "Giuseppe Verdi", "2027-05-27", "20:00"),
}
REDUCTION_KEY = "historical-2026-sabbioneta-il-barbiere-di-siviglia"
REDUCTION_URL = "https://www.comune.sabbioneta.mn.it/it/news/il-barbiere-di-siviglia-al-teatro-allantica"
FESTIVAL_URL = "https://sabbionetaoperafestival.it/evento/il-barbiere-di-siviglia-di-g-rossini/"
SCHOOL_DATES = {("https://www.teatroudine.it/evento/don-giovanni-5/2027-02-26/", "2027-02-26"),
                ("https://www.teatroudine.it/evento/aida-2/2027-05-21/", "2027-05-21")}


def reviewed_evidence(evidence, candidates):
    """Replace only the two exact Pordenone entries with verified public showtimes."""
    result = deepcopy(evidence)
    by_url = {c["official_url"]: c for c in candidates["candidates"]
              if c.get("source_key") == "pordenone-verdi-rolling"}
    for url, (title, composer, day, clock) in PORDENONE.items():
        candidate = by_url.get(url)
        if not candidate or candidate.get("status") != "needs_review":
            continue
        result["evidence"] = [e for e in result.get("evidence", [])
                              if e.get("candidate_id") != candidate["id"]]
        result["evidence"].append({
            "candidate_id": candidate["id"], "source_key": candidate["source_key"],
            "source_url": url, "status": "needs_editorial_review",
            "event_facts": [{"event_title": title, "composer": composer,
                "venue": "Teatro comunale Giuseppe Verdi", "date": day,
                "starts_at": day + "T" + clock + ":00+02:00"}]})
    return result


def exclude_reduction(facts, registry):
    """Withdraw the verified piano reduction while retaining its retired IDs."""
    facts, registry = deepcopy(facts), deepcopy(registry)
    rows = [p for p in facts["productions"] if p["key"] == REDUCTION_KEY]
    if not rows:
        return facts, registry, 0
    if len(rows) != 1 or rows[0]["source_url"] != REDUCTION_URL or rows[0]["dates"] != [["2026-11-14", "20:30"]]:
        raise ValueError("unexpected Sabbioneta reduction identity")
    stage = registry["stagings"][REDUCTION_KEY]
    perf_key = REDUCTION_KEY + "|2026-11-14"
    perf = registry["performances"][perf_key]
    if perf["staging_id"] != stage["id"]:
        raise ValueError("unexpected Sabbioneta performance identity")
    registry.setdefault("retired_stagings", {})[stage["id"]] = {
        "reason": "excluded_piano_reduction", "legacy_key": REDUCTION_KEY,
        "work_id": stage["work_id"], "venue_id": stage["venue_id"], "source_url": REDUCTION_URL}
    registry.setdefault("retired_performances", {})[perf["id"]] = {
        "reason": "excluded_piano_reduction", "staging_id": stage["id"],
        "legacy_id": REDUCTION_KEY + ":2026-11-14", "original_date": "2026-11-14",
        "source_url": REDUCTION_URL}
    del registry["stagings"][REDUCTION_KEY]
    del registry["performances"][perf_key]
    facts["productions"] = [p for p in facts["productions"] if p["key"] != REDUCTION_KEY]
    return facts, registry, 1
