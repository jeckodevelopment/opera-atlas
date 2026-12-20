"""Consolidate the reviewed individual Camogli tickets into two stagings.

The theatre publishes one page per date. Preserve every recita ID and its
original ticket URL when migrating the previously separate staging records.
"""
from __future__ import annotations

import copy

GROUPS = (
    ("Così fan tutte", "wolfgang-amadeus-mozart-opera-cosi-fan-tutte",
     (("2026-07-30", ""), ("2026-07-31", "-2"), ("2026-08-01", "-3"))),
    ("Rigoletto", "giuseppe-verdi-opera-rigoletto",
     (("2026-08-27", ""), ("2026-08-28", "-2"), ("2026-08-29", "-3"))),
)


def consolidate(facts: dict, registry: dict) -> tuple[dict, dict, int]:
    result, ids = copy.deepcopy(facts), copy.deepcopy(registry)
    retired = 0
    for title, slug, dates in GROUPS:
        urls = {day: f"https://www.teatrosocialecamogli.it/evento/{slug}{suffix}/"
                for day, suffix in dates}
        rows = [p for p in result["productions"] if p.get("source_url") in urls.values()]
        if not rows:
            continue
        if any(p.get("title") != title or p.get("venue") != "Teatro Sociale di Camogli"
               or p.get("municipality") != "Camogli" for p in rows):
            continue
        # Already consolidated is a no-op. Only migrate the exact reviewed
        # complete set of independent one-date records.
        if len(rows) != len(dates) or any(
                p.get("dates") != [[day, "20:00"]]
                for day, url in urls.items() for p in rows if p["source_url"] == url):
            continue
        by_url = {p["source_url"]: p for p in rows}
        if set(by_url) != set(urls.values()):
            continue
        triples = []
        for day, url in urls.items():
            p = by_url[url]
            stage = ids["stagings"].get(p["key"], {})
            perf = ids["performances"].get(p["key"] + "|" + day, {})
            if (not stage or not perf or stage.get("source_url") != url
                    or perf.get("source_url") != url
                    or perf.get("staging_id") != stage.get("id")
                    or perf.get("original_date") != day
                    or stage.get("season") != "2026"):
                break
            triples.append((day, p, stage, perf))
        if (len(triples) != len(dates)
                or len({t[2]["work_id"] for t in triples}) != 1
                or len({t[2]["venue_id"] for t in triples}) != 1
                or len({t[1]["composer"] for t in triples}) != 1):
            continue
        _, canonical, stage, _ = min(triples, key=lambda t: t[2]["id"])
        target = canonical["key"]
        if any(target + "|" + day in ids["performances"]
               for day, p, _, _ in triples if p["key"] != target):
            continue
        canonical["dates"] = [[day, "20:00"] for day, _ in dates]
        for day, p, old_stage, perf in triples:
            if p["key"] == target:
                continue
            del ids["performances"][p["key"] + "|" + day]
            perf["staging_id"] = stage["id"]
            perf["original_ticket_source_url"] = perf["source_url"]
            perf["source_url"] = canonical["source_url"]
            ids["performances"][target + "|" + day] = perf
            del ids["stagings"][p["key"]]
            result["productions"].remove(p)
            retired += 1
    return result, ids, retired
