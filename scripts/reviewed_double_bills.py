"""Exact, reviewed migration of four historical Cavalleria/Pagliacci bills.

One ticket, two compositions. Only the eight identified legacy stagings
and their 30 immutable recital IDs may be retired. No network access.
"""
from __future__ import annotations

import copy
import hashlib

PARTS = (("Cavalleria rusticana", "Pietro Mascagni", "oa-w-000005"),
         ("Pagliacci", "Ruggero Leoncavallo", "oa-w-000006"))
CIRCUIT = "https://www.operalombardia.it/calendario/"
REGIO = "https://www.teatroregio.torino.it/opera-e-balletto-2026-2027/"
PAVIA = "https://www.teatrofraschini.it/programma/cavalleria-rusticana-pagliacci/"
COMO = "https://teatrosocialecomo.it/spettacoli/abbonamento-opera-2026-27/"
CREMONA = "https://www.teatroponchielli.it/spettacolo/cavalleria-rusticana-pagliacci/"

# Each case records exact original staging keys, original IDs, first recital
# IDs (the IDs are consecutive in date order), and reviewed local clocks.
CASES = (
    ("torino", "Torino", "Teatro Regio", "Piemonte", "oa-v-000001",
     REGIO + "cavalleria-rusticana", (REGIO + "cavalleria-rusticana", REGIO + "pagliacci"),
     ("regio-cavalleria-rusticana-2026", "regio-pagliacci-2026"),
     (8, 9), (33, 42),
     (("2026-10-13", "20:00"), ("2026-10-15", "19:00"),
      ("2026-10-18", "15:00"), ("2026-10-22", "20:00"),
      ("2026-10-24", "15:00"), ("2026-10-30", "20:00"),
      ("2026-11-07", "20:00"), ("2026-11-14", "20:00"), ("2026-11-21", "20:00"))),
    ("pavia", "Pavia", "Teatro Fraschini", "Lombardia", "oa-v-000003",
     PAVIA, (PAVIA, PAVIA), ("lombardia-cavalleria-pavia", "lombardia-pagliacci-pavia"),
     (15, 16), (84, 86), (("2026-10-30", "20:00"), ("2026-10-31", "20:00"))),
    ("como", "Como", "Teatro Sociale", "Lombardia", "oa-v-000002",
     COMO, (CIRCUIT, CIRCUIT), ("lombardia-cavalleria-como", "lombardia-pagliacci-como"),
     (40, 43), (191, 197), (("2026-12-04", "20:00"), ("2026-12-06", "15:30"))),
    ("cremona", "Cremona", "Teatro Ponchielli", "Lombardia", "oa-v-000005",
     CREMONA, (CIRCUIT, CIRCUIT), ("lombardia-cavalleria-cremona", "lombardia-pagliacci-cremona"),
     (42, 45), (195, 201), (("2027-01-22", "20:00"), ("2027-01-24", "16:00"))),
)
COMO_SCHEDULE = (
    "https://teatrosocialecomo.it/evento/cavalleria-rusticana-e-pagliacci/2026-12-04/",
    "https://teatrosocialecomo.it/under30/",
)


# Teatro Incontro sells each pair as one evening. Both works retain their
# independent composition identities, with the old recital IDs redirected.
PINEROLO_PARTS = {
    "pinerolo-march": (("Suor Angelica", "Giacomo Puccini", "oa-w-000092"),
                       ("Cavalleria rusticana", "Pietro Mascagni", "oa-w-000005")),
    "pinerolo-april": (("La serva padrona", "Giovanni Battista Pergolesi", "oa-w-000161"),
                       ("Gianni Schicchi", "Giacomo Puccini", "oa-w-000093")),
}
_MARCH_URL = "https://teatro.arteinvitapinerolo.it/eventi/2027-03-13-suor-angelica-e-cavalleria-rusticana"
_APRIL_URL = "https://teatro.arteinvitapinerolo.it/eventi/2027-04-10-la-serva-padrona-e-gianni-schicchi"
CASES += (
    ("pinerolo-march", "Pinerolo", "Teatro Incontro", "Piemonte", "oa-v-000080",
     _MARCH_URL, (_MARCH_URL, _MARCH_URL),
     ("pinerolo-2027-suor-angelica", "pinerolo-2027-cavalleria"),
     (402, 403), (1568, 1569), (("2027-03-13", "20:45"),)),
    ("pinerolo-april", "Pinerolo", "Teatro Incontro", "Piemonte", "oa-v-000080",
     _APRIL_URL, (_APRIL_URL, _APRIL_URL),
     ("pinerolo-2027-serva-padrona", "pinerolo-2027-gianni-schicchi"),
     (404, 405), (1570, 1571), (("2027-04-10", "20:45"),)),
)

def parts_for(case):
    return PINEROLO_PARTS.get(case[0], PARTS)


def source_key(slug):
    return "reviewed-double-bill-" + slug


def eligible(key, url):
    return any(key == source_key(case[0]) and url == case[5] for case in CASES)


def program_id(case):
    return "oa-p-" + hashlib.sha256((source_key(case[0]) + "|" + case[5]).encode()).hexdigest()[:16]


def recital_id(case, day):
    return "oa-pr-" + hashlib.sha256((program_id(case) + "|" + day).encode()).hexdigest()[:16]


def stage_id(number):
    return f"oa-s-{number:06d}"


def old_recital_id(number):
    return f"oa-r-{number:06d}"


def retired_entries(case):
    slug, city, venue, region, vid, url, originals, keys, stages, starts, dates = case
    stagings, recite = {}, {}
    for i, (title, composer, wid) in enumerate(parts_for(case)):
        sid = stage_id(stages[i])
        stagings[sid] = {"canonical_id": program_id(case), "reason": "verified_composite_ticket",
                         "legacy_key": keys[i], "work_id": wid, "venue_id": vid,
                         "source_url": originals[i]}
        for n, (day, hour) in enumerate(dates):
            rid = old_recital_id(starts[i] + n)
            recite[rid] = {"canonical_id": recital_id(case, day),
                           "reason": "verified_composite_ticket", "staging_id": sid,
                           "legacy_id": "curated:" + keys[i] + ":" + day,
                           "original_date": day, "source_url": originals[i]}
    return stagings, recite


def is_migrated(registry, case):
    stages, recite = retired_entries(case)
    return (all(registry.get("retired_stagings", {}).get(k) == v for k, v in stages.items())
            and all(registry.get("retired_performances", {}).get(k) == v for k, v in recite.items()))


def migrate(facts, registry):
    """Validate all originals or the exact tombstones, then retire atomically in memory."""
    out, ids = copy.deepcopy(facts), copy.deepcopy(registry)
    by_key = {p["key"]: p for p in out["productions"]}
    if len(by_key) != len(out["productions"]):
        raise ValueError("duplicate legacy production keys")
    removed = 0
    for case in CASES:
        slug, city, venue, region, vid, url, originals, keys, stages, starts, dates = case
        archived_stages, archived_recite = retired_entries(case)
        if is_migrated(ids, case):
            if any(k in by_key or k in ids["stagings"] for k in keys) or any(
                    k.split("|", 1)[0] in keys for k in ids["performances"]):
                raise ValueError("retired double bill was recreated")
            continue
        if (set(archived_stages) & set(ids.get("retired_stagings", {})) or
                set(archived_recite) & set(ids.get("retired_performances", {}))):
            raise ValueError("partial double bill migration")
        for i, (title, composer, wid) in enumerate(parts_for(case)):
            key, sid, source = keys[i], stage_id(stages[i]), originals[i]
            p, stage = by_key.get(key), ids["stagings"].get(key)
            expected = [[day, None if slug in ("como", "cremona") else hour] for day, hour in dates]
            if (not p or (p["title"], p["composer"], p["municipality"], p["venue"], p["region"], p["source_url"])
                    != (title, composer, city, venue, region, source)
                    or p["dates"] != expected or not stage
                    or (stage["id"], stage["work_id"], stage["venue_id"], stage["source_url"])
                    != (sid, wid, vid, source)):
                raise ValueError("unexpected historical double bill: " + key)
            expected_keys = {key + "|" + day for day, _ in dates}
            actual = {k for k, row in ids["performances"].items() if row["staging_id"] == sid}
            if actual != expected_keys:
                raise ValueError("unexpected legacy recital set: " + key)
            for n, (day, _) in enumerate(dates):
                row = ids["performances"][key + "|" + day]
                if (row["id"], row["original_date"], row["source_url"]) != (
                        old_recital_id(starts[i] + n), day, source):
                    raise ValueError("unexpected immutable recital identity")
        for key in keys:
            del ids["stagings"][key]
            for day, _ in dates:
                del ids["performances"][key + "|" + day]
                removed += 1
        out["productions"] = [p for p in out["productions"] if p["key"] not in keys]
        ids.setdefault("retired_stagings", {}).update(archived_stages)
        ids.setdefault("retired_performances", {}).update(archived_recite)
    # A component with no remaining standalone staging stays a canonical
    # work, with its existing ID and separately reviewed editorial profile.
    for title, composer, wid in (part for parts in PINEROLO_PARTS.values() for part in parts):
        key = title.casefold() + "|" + composer.casefold()
        if key in ids["works"] and not any(
                stage["work_id"] == wid for stage in ids["stagings"].values()):
            record = ids["works"].pop(key)
            record["status"] = "editorial_verified_pending_staging"
            ids.setdefault("reserved_works", {})[key] = record
    return out, ids, removed


def programs(registry, facts):
    """Emit the normal composite contract, with permanent legacy ID aliases."""
    from scripts.build_verified_catalog import official_local_time
    from opera_atlas.programs import program_from_evidence
    from scripts.publish_catalog_v2 import slugify
    result = []
    for case in CASES:
        if not is_migrated(registry, case):
            continue
        slug, city, venue, region, vid, url, originals, keys, stages, starts, dates = case
        if registry["venues"].get(city + "|" + venue, {}).get("id") != vid:
            raise ValueError("reviewed double bill venue identity mismatch")
        if any(p["municipality"] == city and p["venue"] == venue
               and (p["title"], p["composer"]) in {(t, c) for t, c, _ in parts_for(case)}
               and set(d for d, _ in p["dates"]) & set(d for d, _ in dates)
               for p in facts["productions"]):
            raise ValueError("reviewed double bill also published as solo work")
        key = source_key(slug)
        parts = [{"title": t, "composer": c} for t, c, _ in parts_for(case)]
        heading = "/".join(p["title"] for p in parts) + " di " + "/".join(p["composer"] for p in parts)
        detail = {"source_key": key, "source_url": url, "status": "needs_program_review",
                  "program_heading": heading, "program_components": parts,
                  "event_facts": [{"event_title": t, "composer": c, "venue": venue,
                                   "date": day, "starts_at": official_local_time(day, hour)}
                                  for day, hour in dates for t, c, _ in parts_for(case)]}
        candidate = {"source_key": key, "official_url": url}
        program = program_from_evidence(heading=heading, source_key=key, source_url=url,
                                        candidate=candidate, detail=detail, registry=registry,
                                        venue=venue, city=city, region=region)
        program["source_urls"] = list(dict.fromkeys((url, *originals,
                                  *(COMO_SCHEDULE if slug == "como" else ()))))
        for i, part in enumerate(program["components"]):
            if part["work_id"] != parts_for(case)[i][2]:
                raise ValueError("reviewed double bill work identity mismatch")
            part["legacy_staging_id"] = stage_id(stages[i])
            part["legacy_staging_url"] = "/" + registry["venues"][city + "|" + venue]["city_slug"] + "/" + registry["venues"][city + "|" + venue]["slug"] + "/" + slugify(parts_for(case)[i][0]) + "/"
        for n, row in enumerate(program["performances"]):
            row["legacy_performance_ids"] = [old_recital_id(start + n) for start in starts]
            row["legacy_ids"] = ["curated:" + k + ":" + row["local_date"] for k in keys]
            if slug == "torino" and row["local_date"] == "2026-10-13":
                row["audience_note"] = "Anteprima Giovani"
        result.append(program)
    return result


def reviewed_slot(registry, city, venue, title, composer, day):
    """Exact title/composer, city, venue and date only; never suppress another season."""
    for case in CASES:
        if not is_migrated(registry, case):
            continue
        if (city, venue) != case[1:3] or not any(
                title.casefold() == t.casefold() and composer.casefold() == c.casefold()
                for t, c, _ in parts_for(case)):
            continue
        if day in dict(case[-1]):
            return dict(case[-1])[day]
    return None
