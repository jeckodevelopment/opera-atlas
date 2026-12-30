"""Generate human-readable GitHub job summaries from actual acquisition snapshots.

Compare with the checkout baseline, not a fixed historical number. A local
candidate or performance delta is not a claim of publication. Reports are
read-only and never access a network source.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import html
import json
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
INDEX_HEALTH = "data/season-index-health.json"
DAILY_HEALTH = "data/catalog-source-health.json"
DETAIL_HEALTH = "data/candidate-detail-health.json"
CANDIDATES = "data/season-index-candidates.json"
EVIDENCE = "data/candidate-detail-evidence.json"
REGISTRY = "data/identity-registry.json"
DISCOVERY = "data/discovery-candidates.json"
DETAIL_EARLY = "candidate-detail-health-early.json"
FILES = (INDEX_HEALTH, DAILY_HEALTH, DETAIL_HEALTH, CANDIDATES, EVIDENCE, REGISTRY, DISCOVERY)
JOBS = {
    "catalog": "Acquisizione completa",
    "health": "Scansione degli indici",
    "detail": "Acquisizione dettagli",
    "recovery": "Recupero e pubblicazione offline",
}
STATUS = {"success": "Riuscito", "failure": "Fallito", "cancelled": "Annullato"}
CANDIDATE_LABELS = {
    "already_catalogued": "Già a catalogo", "needs_review": "Da verificare",
    "excluded_nonopera": "Escluse (non opera)", "not_in_official_season": "Fuori perimetro",
    "not_at_venue": "Altra sede",
}


def safe(value):
    return html.escape(str(value)).replace("|", "&#124;").replace("\n", " ").replace("\r", " ")


def read(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None


def read_base(root, sha, path):
    if not sha:
        return None
    run = subprocess.run(["git", "show", f"{sha}:{path}"], cwd=root,
                         capture_output=True, text=True, check=False)
    return json.loads(run.stdout) if run.returncode == 0 else None


def rows(doc, name, key):
    return {x[key]: x for x in (doc or {}).get(name, [])}


def duration(start, end):
    if not start:
        return "Non rilevata"
    seconds = max(0, int((end - datetime.fromisoformat(start.replace("Z", "+00:00"))).total_seconds()))
    return f"{seconds // 60}m {seconds % 60:02d}s"


def fresh_rows(before, after):
    previous = rows(before, "sources", "key")
    current = rows(after, "sources", "key")
    return [r for key, r in current.items()
            if key not in previous or r.get("last_attempt_at") != previous[key].get("last_attempt_at")]


def health_section(lines, title, before, now):
    lines.extend(["", f"### {title}"])
    if not now or not before:
        lines.append("Verifica non misurabile: manca il checkpoint di confronto.")
        return
    observed = fresh_rows(before, now)
    reused = len(now.get("sources", [])) - len(observed)
    if not observed:
        lines.append(f"Nessuna nuova osservazione registrata in questo job. Ultimo checkpoint: {safe(now.get('checked_at','n/d'))}.")
        return
    counts = Counter()
    issues = []
    for row in observed:
        state = row.get("status", row.get("outcome"))
        if row.get("diagnostic") == "future_official_programme_unverified":
            category = "Programma futuro non verificato"
        elif state == "success" or row.get("current_scan_verified"):
            category = "Riuscite"
        elif state in ("skipped", "not_due"):
            category = "Non eseguite"
        else:
            category = "Anomalie"
            issues.append(row)
        counts[category] += 1
    lines.append(f"**Osservazioni nuove:** {len(observed)} · **Checkpoint precedenti/riusati:** {reused}")
    lines.append(" · ".join(f"**{label}:** {counts[label]}" for label in
                         ("Riuscite", "Programma futuro non verificato", "Anomalie", "Non eseguite")))
    reused_robots = sum(row.get("robots_policy_reuses", 0) for row in observed)
    reused_pages = sum(row.get("shared_fetch_reuses", 0) for row in observed)
    if reused_robots or reused_pages:
        lines.append(f"**Richieste evitate nel ciclo:** pagine {reused_pages} · robots già verificati/assenti {reused_robots}")
    if issues:
        lines.extend(["", "| Fonte | Esito / motivo | Durata |", "|---|---|---:|"])
        for row in sorted(issues, key=lambda x: x["key"]):
            reason = row.get("diagnostic") or row.get("outcome") or row.get("status")
            detail = row.get("failure_category") or row.get("validation_stage") or row.get("reason")
            if detail and detail!=reason:
                reason = f"{reason} · {detail}"
            if row.get("http_status"):
                reason = f"{reason} (HTTP {row['http_status']})"
            ms = row.get("duration_ms")
            elapsed = f"{ms/1000:.1f} s" if isinstance(ms, (int, float)) else "n/d"
            lines.append(f"| {safe(row['key'])} | {safe(reason)} | {elapsed} |")
    slow = sorted((r for r in observed if isinstance(r.get("duration_ms"), (int, float))),
                  key=lambda r: r["duration_ms"], reverse=True)[:5]
    if slow:
        lines += ["", "**Fonti più lente:** " + " · ".join(
            f"{safe(r['key'])}: {r['duration_ms']/1000:.1f}s" for r in slow)]


def detail_section(lines, before, now, candidates, early=None):
    lines.extend(["", "### Dettagli delle candidate"])
    if not before or not now or now.get("checked_at") == before.get("checked_at"):
        lines.append("Nessuna nuova scansione nazionale dei dettagli registrata in questo job.")
        return
    outcomes = now.get("outcomes", [])
    prior = early if early and early.get("checked_at") != now.get("checked_at") else {}
    attempts = prior.get("attempted", 0) + now.get("attempted", 0)
    # A failed early observation can be retried; show the latest outcome for
    # each distinct candidate while keeping the actual sum of fetch attempts.
    outcomes = list({r["candidate_id"]: r for r in prior.get("outcomes", []) + outcomes}.values())
    counts = Counter(r.get("outcome", "sconosciuto") for r in outcomes)
    lines.append(f"**Tentativi complessivi:** {attempts} · **Riuso nel ciclo:** {now.get('reused_in_run', 0)} · **Con fatti strutturati:** {counts['facts_found']}")
    incomplete = [r for r in outcomes if r.get("outcome") != "facts_found"  ]
    lines.append(f"**Senza fatti verificati o con anomalie:** {len(incomplete)}")
    if incomplete:
        known = rows(candidates, "candidates", "id")
        lines.extend(["", "| Fonte | Candidata | Motivo |", "|---|---|---|"])
        for r in incomplete:
            ident = r.get("candidate_id", "?")
            lines.append(f"| {safe(known.get(ident,{}).get('source_key','n/d'))} | {safe(ident)} | {safe(r.get('reason') or r.get('outcome','n/d'))} |")


def report(before, after, *, observed=None, job, status, publish, started=None, now=None):
    observed = observed or after
    now = now or datetime.now(timezone.utc)
    lines = [f"## {JOBS[job]}", "",
             f"**Esito:** {STATUS.get(status,status)} · **Durata dal checkout:** {duration(started,now)}",
             f"**Checkpoint Git:** {safe(publish)}. Non indica il deploy del sito."]
    if job in ("catalog", "health"):
        health_section(lines, "Indici stagione", before.get(INDEX_HEALTH), observed.get(INDEX_HEALTH))
    if job == "catalog":
        health_section(lines, "Fonti giornaliere", before.get(DAILY_HEALTH), observed.get(DAILY_HEALTH))
    if job in ("catalog", "detail"):
        detail_section(lines, before.get(DETAIL_HEALTH), observed.get(DETAIL_HEALTH), observed.get(CANDIDATES), observed.get(DETAIL_EARLY))
    supplemental = observed.get("supplemental")
    if job == "catalog" and supplemental:
        lines += ["", "### Capacità supplementari dei connettori",
                  "| Capacità | Esito | Durata | Motivo |", "|---|---|---:|---|"]
        for key, row in supplemental.get("results", {}).items():
            lines.append(f"| {safe(key)} | {safe(row.get('outcome','n/d'))} | "
                         f"{row.get('duration_ms',0)/1000:.1f}s | {safe(row.get('reason',''))} |")
    lines += ["", "### Candidate ed evidenze"]
    if before.get(CANDIDATES) is not None and observed.get(CANDIDATES) is not None:
        old = rows(before[CANDIDATES], "candidates", "id")
        scanned = rows(observed[CANDIDATES], "candidates", "id")
        current = rows(after.get(CANDIDATES), "candidates", "id")
        discovered = set(scanned) - set(old)
        new_review = sum(scanned[k].get("status") == "needs_review" for k in discovered)
        reobserved = sum(bool(scanned[k].get("reobserves")) for k in discovered)
        changes = sum(old[k].get("status") != scanned[k].get("status") for k in set(old)&set(scanned))
        lines.append(f"**Nuove identità candidate:** {len(discovered)} (da verificare: {new_review}; riletture di URL già noti: {reobserved})")
        lines.append(f"**Stati modificati:** {changes} · **Candidate da verificare a fine job (locale):** {sum(r.get('status')=='needs_review' for r in current.values())}")
        counts = Counter(r.get("status", "?") for r in current.values())
        lines += ["", "| Stato a fine job (locale) | Numero |", "|---|---:|"]
        for state, count in sorted(counts.items()):
            lines.append(f"| {safe(CANDIDATE_LABELS.get(state,state))} | {count} |")
    else:
        lines.append("Candidate: confronto non disponibile.")
    if before.get(EVIDENCE) is not None and observed.get(EVIDENCE) is not None:
        old = rows(before[EVIDENCE],"evidence","candidate_id")
        current = rows(observed[EVIDENCE],"evidence","candidate_id")
        new = set(current) - set(old)
        revised = sum(old[k].get("event_facts") != current[k].get("event_facts") for k in set(old)&set(current))
        lines.append(f"**Nuove evidenze strutturate:** {len(new)} · **Evidenze con fatti modificati:** {revised} (non conta il solo timestamp)")
    if job in ("catalog", "recovery") and before.get(DISCOVERY) is not None and after.get(DISCOVERY) is not None:
        previous = rows(before[DISCOVERY], "candidates", "id")
        discovery = rows(after[DISCOVERY], "candidates", "id")
        lines.append(f"**Altre candidate (registro discovery):** {len(set(discovery)-set(previous))} nuove; {sum(r.get('status')=='needs_review' for r in discovery.values())} da verificare.")
    if job in ("catalog", "recovery"):
        lines += ["", "### Variazioni del catalogo locale"]
        if before.get(REGISTRY) is None or after.get(REGISTRY) is None:
            lines.append("Confronto non disponibile: manca il registro canonico.")
        else:
            lines += ["| Entità canonica | Nuove | Ritirate | Totale |", "|---|---:|---:|---:|"]
            for field, label in (("works","Opere"),("stagings","Produzioni"),("performances","Recite")):
                a = {x["id"] for x in before[REGISTRY].get(field,{}).values()}
                b = {x["id"] for x in after[REGISTRY].get(field,{}).values()}
                lines.append(f"| {label} | {len(b-a)} | {len(a-b)} | {len(b)} |")
            lines.append("I valori si riferiscono al registro locale rispetto al checkout iniziale; un checkpoint differito non è ancora pubblicato.")
    return "\n".join(lines)+"\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--job", choices=JOBS, required=True)
    parser.add_argument("--base", default="")
    parser.add_argument("--started", default="")
    parser.add_argument("--status", required=True)
    parser.add_argument("--publish", required=True)
    parser.add_argument("--observed-dir", type=Path)
    parser.add_argument("--supplemental-state", type=Path)
    args = parser.parse_args()
    before = {p:read_base(ROOT,args.base,p) for p in FILES}
    after = {p:read(ROOT/p) for p in FILES}
    observed = {p:(read(args.observed_dir/Path(p).name) if args.observed_dir else None) or after[p] for p in FILES}
    if args.observed_dir:
        observed[DETAIL_EARLY] = read(args.observed_dir/DETAIL_EARLY)
    if args.supplemental_state:
        observed["supplemental"] = read(args.supplemental_state)
    summary = report(before,after,observed=observed,job=args.job,status=args.status,
                     publish=args.publish,started=args.started)
    output = os.environ.get("GITHUB_STEP_SUMMARY")
    if output:
        with open(output,"a",encoding="utf-8") as stream:
            stream.write(summary)
    else:
        print(summary)

if __name__ == "__main__":
    main()
