"""Reconcile the venue directory against configured and recently checked official connectors.

Statuses are evidence-based: an 'acquired' venue page is not proof of
automation. A season index success is not proof of complete recite coverage.
"""
from __future__ import annotations
import argparse
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit
from opera_atlas.source_failure_history import GRACE_HOURS, outage

ROOT = Path(__file__).resolve().parents[1]
DIRECTORY = ROOT / "data/venue-directory.json"
DAILY = ROOT / "data/daily-source-config.json"
DAILY_HEALTH = ROOT / "data/catalog-source-health.json"
INDEX = ROOT / "data/season-index-config.json"
INDEX_HEALTH = ROOT / "data/season-index-health.json"
OUT = ROOT / "public/catalog/source-automation.json"
SAN_CARLO_SECONDARY = ROOT / "data/san-carlo-secondary-health.json"
SAN_CARLO_CANONICAL = ROOT / "data/san-carlo-canonical-review-health.json"
SAN_CARLO_CANDIDATES = ROOT / "data/season-index-candidates.json"
SAN_CARLO_PUBLIC = ROOT / "site/performances.json"
SAN_CARLO_EVIDENCE = ROOT / "data/candidate-detail-evidence.json"
CANDIDATE_REGISTRY = ROOT / "data/season-index-candidates.json"

# Explicit links between sources and venues; never match unrelated theatres
# sharing a city, name, or festival organizer. Grouped sources are intentional.
INDEX_VENUES = {
    "livorno-visit-opera-oggi":("Livorno|La Goldonetta",),
    "livorno-hortus-harmonicus-rolling":("Livorno|Teatro Goldoni",),
    "monteverdi-festival-archive-rolling":("Cremona|Teatro Ponchielli","Mantova|Teatro Bibiena","Cremona|Chiesa di Sant’Agostino"),
    "monteverdi-festival-current-rolling":("Cremona|Teatro Ponchielli","Mantova|Teatro Bibiena","Cremona|Chiesa di Sant’Agostino"),
    "bellini-international-context-rolling":("Catania|Teatro Metropolitan","Catania|Teatro Massimo Bellini","Catania|Teatro Sangiorgi"),
    "ravenna-festival-rolling-opera":("Ravenna|Teatro Dante Alighieri",),
    "ravenna-alighieri-rolling-opera":("Ravenna|Teatro Dante Alighieri",),
    "padova-castello-festival-rolling": ("Padova|Piazza Eremitani",),
    "roma-santa-cecilia-rolling-opera": ("Roma|Auditorium Parco della Musica Ennio Morricone",),
    "gregorianum-milano-rolling-opera": ("Milano|Teatro Gregorianum",),
    "pime-milano-rolling-opera": ("Milano|Teatro PIME",),
    "voghera-valentino-rolling-opera": ("Voghera|Teatro Valentino Garavani",),
    "lirico-gaber-milano-rolling-opera": ("Milano|Teatro Lirico Giorgio Gaber",),
    "arezzo-camu-rolling-opera": ("Arezzo|Casa della Musica",),
    "matera-guerrieri-rolling-opera": ("Matera|Cineteatro Comunale Gerardo Guerrieri",),
    "arezzo-petrarca-rolling-opera": ("Arezzo|Teatro Petrarca",),
    "luni-anfiteatro-rolling-opera": ("Luni|Anfiteatro Romano di Luni",),
    "spoleto-nuovo-tls-rolling": ("Spoleto|Teatro Nuovo Gian Carlo Menotti",),
    "spoleto-caio-tls-rolling": ("Spoleto|Teatro Caio Melisso",),
    "todi-comunale-tls-rolling": ("Todi|Teatro Comunale",),
    "cilea-reggio-rolling-opera": ("Reggio Calabria|Teatro Francesco Cilea",),
    "assisi-lyrick-tls-rolling": ("Assisi|Teatro Lyrick",),
    "perugia-morlacchi-tls-rolling": ("Perugia|Teatro Morlacchi",),
    "citta-castello-illuminati-tls-rolling": ("Città di Castello|Teatro degli Illuminati",),
    "pordenone-verdi-rolling": ("Pordenone|Teatro comunale Giuseppe Verdi",),
    "udine-nuovo-rolling": ("Udine|Teatro Nuovo Giovanni da Udine",),
    "taranto-opera-rolling": ("Taranto|Teatro Orfeo",),
    "pinerolo-incontro-rolling": ("Pinerolo|Teatro Incontro",),
    "camogli-spazio-musica-rolling": ("Camogli|Teatro Sociale di Camogli",),
    "fidenza-magnani-rolling-opera": ("Fidenza|Teatro Girolamo Magnani",),
    "rovereto-zandonai-rolling-opera": ("Rovereto|Teatro Zandonai",),
    "rovereto-rosmini-rolling-opera": ("Rovereto|Teatro Rosmini",),
    "csa-music-rolling-opera": ("Città Sant’Angelo|Teatro Comunale",),
    "regio-torino-rolling-opera": ("Torino|Teatro Regio di Torino",),
    "rho-rolling-opera": ("Rho|Teatro Civico Roberto de Silva",),
    "rete-marche-rolling-fano": ("Fano|Teatro della Fortuna",),
    "rete-marche-rolling-fermo": ("Fermo|Teatro dell’Aquila",),
    "rete-marche-rolling-ascoli": ("Ascoli Piceno|Teatro Ventidio Basso",),
    "cosenza-inprimafila-rolling-opera": ("Cosenza|Teatro Alfonso Rendano",),
    "taormina-arte-rolling-opera": ("Taormina|Teatro Antico di Taormina",),
    "taormina-opera-festival-rolling": ("Taormina|Teatro Antico di Taormina",),
    "taormina-fondazione-rolling-opera": ("Taormina|Teatro Antico di Taormina",),
    "sabbioneta-antica-rolling-opera": ("Sabbioneta|Teatro all\u0027Antica",),
    "vicenza-olimpico-rolling-opera": ("Vicenza|Teatro Olimpico", "Lonigo|Villa Pisani Bonetti"),
    "cosenza-rendano-rolling-opera": ("Cosenza|Teatro Alfonso Rendano",),
    "mantova-sociale-rolling-opera": ("Mantova|Teatro Sociale di Mantova",),
    "napoli-san-carlo-rolling-opera": ("Napoli|Teatro di San Carlo",),
    "pesaro-rof-2026": ("Pesaro|Teatro Gioachino Rossini",
                        "Pesaro|Auditorium Scavolini"),
    "martina-valle-itria-2026": ("Martina Franca|Palazzo Ducale di Martina Franca",
                              "Martina Franca|Chiostro del Carmine"),
    # Both physical venues are explicitly identified by the official programme parser.
    # Do not infer additional venues solely from the shared festival organizer.
    "trapani-luglio-musicale-2026": ("Trapani|Teatro Giuseppe Di Stefano",
                                     "Trapani|Teatro M° Tonino Pardo"),
    "haydn-rolling-opera": ("Bolzano|Teatro Comunale di Bolzano", "Trento|Teatro Sociale", "Trento|Sanbàpolis"),
    "asti-alfieri-rolling-opera": ("Asti|Teatro Alfieri",),
    "cesena-bonci-rolling-opera":("Cesena|Teatro Alessandro Bonci",),
    "massa-guglielmi-rolling-opera":("Massa|Teatro Guglielmi",),
    "carpi-comunale-rolling-opera":("Carpi|Teatro Comunale",),
    "aosta-splendor-rolling-opera":("Aosta|Teatro Splendor",),
    "rimini-galli-rolling-opera":("Rimini|Teatro Amintore Galli",),
    "savona-giocosa-rolling-opera": ("Savona|Teatro Gabriello Chiabrera","Savona|Fortezza del Priamar"),
    "sassari-de-carolis-opera-2026": ("Sassari|Teatro Comunale di Sassari",),
    "sassari-de-carolis-rolling-opera": ("Sassari|Teatro Comunale di Sassari",
                                        "Alghero|Forte della Maddalena"),
    "messina-vittorio-opera-2026-27": ("Messina|Teatro Vittorio Emanuele",),
    "chieti-marrucino-season-2027": ("Chieti|Teatro Marrucino",),
    "modena-municipal-opera-2027-28": ("Modena|Teatro Comunale Pavarotti-Freni",),
    "ferrara-season-opera-2027-28": ("Ferrara|Teatro Comunale Claudio Abbado",),
    "jesi-opera-season-2027": ("Jesi|Teatro Giovan Battista Pergolesi",),
    "ancona-opera-season-2027": ("Ancona|Teatro delle Muse",),
    "treviso-del-monaco-season-2027-28": ("Treviso|Teatro Comunale Mario del Monaco",),
    "padova-verdi-season-2027": ("Padova|Teatro Verdi",),
    "lecce-provincia-season-2027": ("Lecce|Teatro Politeama Greco", "Lecce|Teatro Apollo"),
    "lecce-apollo-pinocchio-2026": ("Lecce|Teatro Apollo",),
    "lecce-politeama-opera-2026": ("Lecce|Teatro Politeama Greco",),
    "lecce-provincia-politeama-2026": ("Lecce|Teatro Politeama Greco",),
    "rovigo-regione-programma-2026-27": ("Rovigo|Teatro Sociale",),
    "rovigo-sociale-opera-2026-27": ("Rovigo|Teatro Sociale",),
    "rovigo-sociale-season-2027-28": ("Rovigo|Teatro Sociale",),
    "padova-verdi-opera-2026": ("Padova|Teatro Verdi",),
    "treviso-del-monaco-opera-2026-27": ("Treviso|Teatro Comunale Mario del Monaco",),
    "ravenna-alighieri-cherubini-2027": ("Ravenna|Teatro Dante Alighieri",),
    "ravenna-cherubini-rolling-opera": ("Ravenna|Teatro Dante Alighieri",),
    "coccia-novara-opera-2027": ("Novara|Teatro Coccia",),
    "coccia-novara-rolling-opera": ("Novara|Teatro Coccia",
                                    "Novara|Giardini di Palazzo Natta"),
    # Fondazione Arena explicitly separates the Teatro Filarmonico season from Arena amphitheatre events.
    "filarmonico-verona-rolling-opera": ("Verona|Teatro Filarmonico",),
    "filarmonico-verona-opera-2027": ("Verona|Teatro Filarmonico",),
    "pisa-verdi-opera-2026-27": ("Pisa|Teatro Verdi",),
    "pisa-future-calendar": ("Pisa|Teatro Verdi",),
    "salerno-verdi-opera-2026": ("Salerno|Teatro Municipale Giuseppe Verdi",),
    "salerno-verdi-rolling-opera": ("Salerno|Teatro Municipale Giuseppe Verdi",),
    "festival-verdi-rolling": ("Parma|Teatro Regio di Parma", "Busseto|Teatro Giuseppe Verdi",
                               "Parma|Teatro Farnese"),
    # The 2027 MOF season is explicitly hosted at the Arena Sferisterio on the official festival site.
    # This is a diagnostic source association, not a claim of season completeness.
    "macerata-festival-rolling": ("Macerata|Arena Sferisterio",),
    "macerata-festival-2027": ("Macerata|Arena Sferisterio",),
    "scala-season-2026-27": ("Milano|Teatro alla Scala",),
    "verdi-trieste-season-2026-27": ("Trieste|Teatro Lirico Giuseppe Verdi",),
    "lirico-cagliari-opera-2027": ("Cagliari|Teatro Lirico di Cagliari",),
    # Both Sangiorgi productions already have official Bellini event URLs
    # and individual recite in the immutable published catalog.
    "bellini-catania-opera-2026-27": ("Catania|Teatro Massimo Bellini",
                                      "Catania|Teatro Sangiorgi", "Catania|Teatro Metropolitan"),
    "modena-teatro-opera-2026-27": ("Modena|Teatro Comunale Pavarotti-Freni",),
    "puccini-torre-del-lago-2027": ("Torre del Lago Puccini|Gran Teatro Giacomo Puccini",),
    "spoleto-tls-lirica-2026": ("Spoleto|Teatro Nuovo Gian Carlo Menotti",),
    "chieti-marrucino-lirica-2026": ("Chieti|Teatro Marrucino",),
    "modena-opera-2026-27": ("Modena|Teatro Comunale Pavarotti-Freni",),
    "giglio-lucca-opera-2026-27": ("Lucca|Teatro del Giglio Giacomo Puccini",),
    "piacenza-opera-2026-27": ("Piacenza|Teatro Municipale",),
    # Veleno is officially published at Teatro Ariosto by I Teatri.
    "reggio-valli-opera-2026-27": ("Reggio Emilia|Teatro Valli",
                                   "Reggio Emilia|Teatro Ariosto"),
    "jesi-trittico-opera-2026": ("Jesi|Teatro Giovan Battista Pergolesi",),
    "jesi-don-pasquale-opera-2026": ("Jesi|Teatro Giovan Battista Pergolesi",),
    "jesi-esecuzione-opera-2026": ("Jesi|Teatro Giovan Battista Pergolesi",),
    "jesi-nabucco-opera-2026": ("Jesi|Teatro Giovan Battista Pergolesi",),
    "ancona-elisir-opera-2026": ("Ancona|Teatro delle Muse",),
    "ancona-cavalleria-program-2026": ("Ancona|Teatro delle Muse",),
    "goldoni-livorno-dido-2026-27": ("Livorno|Teatro Goldoni",),
    "goldoni-livorno-rolling-lirica": ("Livorno|Teatro Goldoni",
                                      "Livorno|Piazza Goldoni"),
    "goldoni-livorno-otello-2026-27": ("Livorno|Teatro Goldoni",),
    "goldoni-livorno-elisir-2026-27": ("Livorno|Teatro Goldoni",),
    "ferrara-macbeth-opera-2026-27": ("Ferrara|Teatro Comunale Claudio Abbado",),
    "ferrara-barbiere-opera-2026-27": ("Ferrara|Teatro Comunale Claudio Abbado",),
    "ferrara-dido-opera-2026-27": ("Ferrara|Teatro Comunale Claudio Abbado",),
    "ferrara-clemenza-opera-2026-27": ("Ferrara|Teatro Comunale Claudio Abbado",),
    "ferrara-boccanegra-opera-2026-27": ("Ferrara|Teatro Comunale Claudio Abbado",),
    "arena-festival-2027": ("Verona|Arena di Verona",),
    "fenice-opera-2026-27": ("Venezia|Teatro La Fenice", "Venezia|Teatro Malibran"),
    "parma-opera-2027": ("Parma|Teatro Regio di Parma",),
    "massimo-season-2026-27": ("Palermo|Teatro Massimo",),
    "carlo-felice-season-2026-27": ("Genova|Teatro Carlo Felice",),
    "donizetti-opera-2026": ("Bergamo|Teatro Donizetti",
                             "Bergamo|Teatro Sociale"),
    "donizetti-opera-2027": ("Bergamo|Teatro Donizetti","Bergamo|Teatro Sociale"),
    "donizetti-poliuto-opera-2027": ("Bergamo|Teatro Donizetti",),
    "donizetti-fille-opera-2027": ("Bergamo|Teatro Donizetti",),
    "teatro-grande-opera-2026": ("Brescia|Teatro Grande",),
    "maggio-fiorentino-calendar-2027": ("Firenze|Teatro del Maggio Musicale Fiorentino", "Firenze|Teatro Goldoni"),
    # Official production pages already identify both distinct venues:
    # Code: Unknown at Teatro Nazionale; La Cenerentola at Teatro Valle.
    "opera-roma-season-2026-27": ("Roma|Teatro dell'Opera di Roma",
                                   "Roma|Teatro Nazionale",
                                   "Roma|Teatro Valle Franca Valeri",
                                   "Roma|Circo Massimo",
                                   "Roma|Terme di Caracalla"),
    "petruzzelli-opera-2026": ("Bari|Teatro Petruzzelli",),
    "petruzzelli-opera-2027": ("Bari|Teatro Petruzzelli",),
    "bologna-comunale-opera-2026": ("Bologna|Teatro Comunale di Bologna", "Bologna|Teatro Auditorium Manzoni"),
    "bologna-comunale-opera-2027": ("Bologna|Teatro Comunale di Bologna", "Bologna|Teatro Auditorium Manzoni"),
}
DAILY_VENUES = {
    "rete_lirica_marche": ("Ascoli Piceno|Teatro Ventidio Basso",
                           "Fermo|Teatro dell’Aquila", "Fano|Teatro della Fortuna"),
    "regio": ("Torino|Teatro Regio di Torino",),
    "operalombardia": ("Como|Teatro Sociale", "Pavia|Teatro Fraschini",
                       "Brescia|Teatro Grande", "Cremona|Teatro Ponchielli"),
    "operalombardia_calendar": ("Como|Teatro Sociale", "Pavia|Teatro Fraschini",
                                "Brescia|Teatro Grande", "Cremona|Teatro Ponchielli"),
    "fraschini": ("Pavia|Teatro Fraschini",),
    "scala": ("Milano|Teatro alla Scala",),
    "arena": ("Verona|Arena di Verona",),
}


def san_carlo_verified_fallback(secondary: dict, canonical: dict,
                                candidates: dict, public: dict, evidence: dict) -> dict | None:
    """Credit exact published evidence even if the latest secondary scan is partial.

    Scan totals describe the latest observation, not the historical catalogue.
    Every credited production and recital still needs source-bound evidence.
    """
    source_key = "napoli-san-carlo-rolling-opera"
    venue = "Teatro di San Carlo"
    # The source credits Gioacchino, while the canonical catalogue uses Gioachino.
    # This is a documented spelling variant of the same composer.
    def composer_key(value):
        return "Gioachino Rossini" if value == "Gioacchino Rossini" else value

    if (secondary.get("schema_version") != 1
        or secondary.get("source_key") != source_key
        or secondary.get("outcome") != "acquired_pending_primary_corroboration"
        or canonical.get("schema_version") != 1
        or evidence.get("schema_version") != 1
        or not isinstance(canonical.get("productions"), list)
        or not isinstance(candidates.get("candidates"), list)
        or not isinstance(public.get("performances"), list)
        or not isinstance(evidence.get("evidence"), list)):
        return None
    checked_at = secondary.get("checked_at")
    completed_at = canonical.get("checked_at")
    try:
        acquisition = datetime.fromisoformat(checked_at.replace("Z", "+00:00"))
        completed = datetime.fromisoformat(completed_at.replace("Z", "+00:00"))
        if (acquisition.tzinfo is None or completed.tzinfo is None
            or completed < acquisition):
            return None
    except (AttributeError, ValueError, TypeError):
        return None
    local = [c for c in candidates["candidates"] if c.get("source_key") == source_key]
    if (not local or not all(c.get("status") == "already_catalogued" for c in local)
        or len({c.get("id") for c in local}) != len(local)
        or len({c.get("official_url") for c in local}) != len(local)):
        return None
    by_id = {c["id"]: c["official_url"] for c in local}
    proven = {}
    counts = Counter()
    seen_ids = set()
    for row in evidence["evidence"]:
        if row.get("source_key") != source_key or row.get("candidate_id") not in by_id:
            continue
        cid = row["candidate_id"]
        url = by_id[cid]
        facts = row.get("event_facts")
        proof = row.get("corroboration") or {}
        if (cid in seen_ids or row.get("source_url") != url
            or row.get("status") != "needs_editorial_review"
            or proof.get("method") not in (
                "issuer_press_repertoire_plus_two_secondary_clocks",
                "primary_official_event_schedule_precedence")
            or not isinstance(facts, list) or not facts
            or proof.get("showtimes_confirmed") != len(facts)):
            return None
        seen_ids.add(cid)
        titles = {fact.get("event_title") for fact in facts}
        if len(titles) != 1 or None in titles:
            return None
        for fact in facts:
            title = fact.get("event_title")
            composer = composer_key(fact.get("composer"))
            day = fact.get("date")
            starts = fact.get("starts_at")
            key = (title, composer, day, starts)
            if (not all(isinstance(v, str) and v for v in key)
                or fact.get("venue") != venue or not starts.startswith(day + "T")
                or key in proven):
                return None
            proven[key] = url
            counts[title] += 1
    if seen_ids != set(by_id) or len(counts) != len(local):
        return None
    recite = [p for p in public["performances"]
              if p.get("venue") == venue and p.get("municipality") == "Napoli"]
    observed = set()
    # The bridge covers the corroborated season, not unrelated historical
    # performances added by a separate catalogue reconciliation. Exclude only
    # earlier, already-past records with no source in this bridge. Unexpected
    # records in the covered period still require review.
    first_proven_day = min(key[2] for key in proven)
    historical_cutoff = min(first_proven_day, acquisition.date().isoformat())
    bridge_urls = set(proven.values())
    for p in recite:
        day = p.get("local_date")
        if (isinstance(day, str) and day < historical_cutoff
            and isinstance(p.get("sources"), list) and p["sources"]
            and not bridge_urls.intersection(p["sources"])):
            continue
        key = (p.get("title"), composer_key(p.get("composer")), day, p.get("starts_at"))
        if (p.get("time_known") is not True or key not in proven
            or proven[key] not in p.get("sources", []) or key in observed):
            return None
        observed.add(key)
    if observed != set(proven):
        return None
    processed = canonical["productions"]
    titles = {p.get("title") for p in processed}
    if (not processed or len(titles) != len(processed)
        or not titles.issubset(counts)
        or not all(p.get("status") == "already_processed" for p in processed)
        or secondary.get("production_count") != len(processed)
        or secondary.get("performance_count") != sum(counts[title] for title in titles)):
        return None
    return {"source_key": "napoli-san-carlo-secondary-corroborated",
            "type": "secondary_cross_source_canonical",
            "configured": True, "last_status": "published_verified",
            "recent_success": True, "failure_reason": None,
            "last_attempt_at": completed_at,
            "published_productions": len(counts), "published_performances": len(observed),
            "latest_scan_productions": len(processed),
            "latest_scan_performances": secondary["performance_count"],
            "latest_scan_partial": titles != set(counts),
            "direct_official_scan_verified": False}


def classify_index_scan(check: dict) -> str:
    """Distinguish technical failures from future programmes not yet verified."""
    if check.get("status") == "success" and check.get("current_scan_verified") is True:
        return "verified_success"
    if check.get("status") not in ("unavailable_or_invalid", "partial_pagination", "success"):
        return "not_checked"
    diagnostic = check.get("diagnostic")
    if diagnostic == "future_official_programme_unverified":
        return "future_programme_not_verified"
    if diagnostic in ("official_anti_bot_challenge", "access_denied_or_robots_disallowed"):
        return "access_blocked"
    if diagnostic == "partial_page_access_denied":
        return "partial_access_blocked"
    if diagnostic == "official_http_access_denied":
        return "access_blocked"
    if diagnostic == "official_http_rate_limited":
        return "rate_limited"
    if diagnostic in ("official_html_unavailable_or_invalid",
                      "official_robots_unavailable_or_invalid"):
        return "fetch_unavailable"
    if diagnostic == "rovigo_fallback_content_unverified":
        return "source_content_not_verified"
    return "parser_or_source_validation_failed"


def scan_attention(index: dict, index_health: dict, *, candidates: dict | None = None) -> dict:
    """Explain scan failures without disguising fallback coverage as a success.

    A missing future programme is not proof the season has been cancelled
    or published; alternate healthy feeds do not repair broken source URLs.
    """
    rows = {x["key"]: x for x in index_health.get("sources", [])}
    if len(rows) != len(index_health.get("sources", [])):
        raise ValueError("duplicate indexed scan health key")
    # A successful crawl reports links, not a confirmed count of operas.
    # Candidate states are independent and can remain in review even when
    # the index scan itself succeeded.
    candidate_counts = {}
    if candidates is not None:
        if candidates.get("schema_version") != 1 or not isinstance(candidates.get("candidates"), list):
            raise ValueError("invalid source candidate registry")
        for entry in candidates["candidates"]:
            if not isinstance(entry, dict) or not isinstance(entry.get("source_key"), str):
                raise ValueError("invalid candidate entry")
            state = entry.get("status")
            if state not in ("needs_review", "already_catalogued",
                             "excluded_nonopera", "not_in_official_season", "not_at_venue"):
                raise ValueError("unknown candidate status")
            candidate_counts.setdefault(entry["source_key"], Counter())[state] += 1
    seen = set()
    items = []
    for source in index["sources"]:
        key = source["key"]
        if key in seen:
            raise ValueError("duplicate configured index key")
        seen.add(key)
        record = rows.get(key, {})
        category = classify_index_scan(record)
        venues = set(INDEX_VENUES.get(key, ()))
        alternatives = sorted(
            other["key"] for other in index["sources"]
            if other["key"] != key and
            set(INDEX_VENUES.get(other["key"], ())) & venues and
            classify_index_scan(rows.get(other["key"], {})) == "verified_success"
        ) if venues else []
        # A healthy index for the same venue does not prove that any opera
        # has passed canonical reconciliation. Track it separately.
        catalogued_alternatives = [
            other_key for other_key in alternatives
            if candidate_counts.get(other_key, {}).get("already_catalogued", 0) > 0
        ] if candidates is not None else []
        items.append({
            "source_key": key,
            "scan_classification": category,
            "status": record.get("status", "not_checked"),
            "diagnostic": record.get("diagnostic"),
            **({"independent_pages_denied":record.get("independent_pages_denied",0),
                "independent_pages_checked":record.get("independent_pages_checked",0)}
               if record.get("diagnostic")=="partial_page_access_denied" else {}),
            "programme_state": record.get("programme_state"),
            "observed_season_year": record.get("observed_season_year"),
            "official_programme_url": record.get("official_programme_url"),
            "http_status": record.get("http_status"),
            **({"validation_stage":record["validation_stage"]} if record.get("validation_stage") else {}),
            **({"failure_category":record["failure_category"]} if record.get("failure_category") else {}),
            "reason": record.get("reason"),
            "last_attempt_at": record.get("last_attempt_at"),
            "last_success_at": record.get("last_success_at"),
            **({"duration_ms":record["duration_ms"]}
               if type(record.get("duration_ms")) is int and record["duration_ms"]>=0 else {}),
            "other_successful_official_sources": alternatives,
            "has_healthy_alternative": bool(alternatives),
            "other_successful_catalogued_sources": catalogued_alternatives,
            "has_catalogued_alternative": bool(catalogued_alternatives),
            # This is candidate-registry evidence, not a deployed-site proof.
            "catalogued_alternative_evidence": "candidate_registry_only",
            "candidate_yield": (
                {"total": sum(candidate_counts.get(key, {}).values()),
                 "already_catalogued": candidate_counts.get(key, {}).get("already_catalogued", 0),
                 "needs_review": candidate_counts.get(key, {}).get("needs_review", 0),
                 "excluded_nonopera": candidate_counts.get(key, {}).get("excluded_nonopera", 0),
                 "not_in_official_season": candidate_counts.get(key, {}).get("not_in_official_season", 0)}
                if candidates is not None else None),
            **outage(record),
            # Software defects warrant attention immediately; this does not
            # change the separate elapsed-time classification of the outage.
            **({"requires_technical_attention":True}
               if record.get("diagnostic")=="connector_execution_error" else {}),
        })
    counts = Counter(r["scan_classification"] for r in items)
    return {
        "total": len(items), "classifications": dict(sorted(counts.items())),
        "technical_attention": sum(r["requires_technical_attention"] for r in items),
        "transient_failures": sum(r["failure_state"]=="transient" for r in items),
        "failure_grace_hours": GRACE_HOURS,
        "future_programmes_not_verified": counts["future_programme_not_verified"] + sum(
            r["scan_classification"]=="verified_success" and r.get("programme_state")=="awaiting_official_programme" for r in items),
        "sources_with_unresolved_candidates": sum(
            (r["candidate_yield"] or {}).get("needs_review", 0) > 0 for r in items),
        "sources": items,
    }


def build(directory: dict, daily: dict, daily_health: dict, index: dict,
          index_health: dict, *, san_carlo_fallback: dict | None = None,
          candidates: dict | None = None) -> dict:
    venues = directory["venues"]
    profiles = {v["city"] + "|" + v["name"]: v for v in venues}
    if len(profiles) != len(venues):
        raise ValueError("ambiguous duplicate venue profiles")
    for source, targets in INDEX_VENUES.items():
        for key in targets:
            if key not in profiles:
                raise ValueError(f"unknown mapped venue {source}: {key}")
    for adapter, targets in DAILY_VENUES.items():
        for key in targets:
            if key not in profiles:
                raise ValueError(f"unknown mapped adapter venue {adapter}: {key}")
    indexed = {x["key"]: x for x in index["sources"]}
    index_checks = {x["key"]: x for x in index_health.get("sources", [])}
    direct_checks = {x["key"]: x for x in daily_health.get("sources", [])}
    assignments = {key: [] for key in profiles}
    for entry in index["sources"]:
        for key in INDEX_VENUES.get(entry["key"], ()):
            check = index_checks.get(entry["key"], {})
            assignments[key].append({
                "source_key": entry["key"], "type": "season_index",
                "configured": entry.get("access_status") == "approved",
                "last_status": check.get("status", "not_checked"),
                "recent_success": bool(check.get("current_scan_verified")
                                       and check.get("status") == "success"),
                "failure_reason": (check.get("diagnostic") or check.get("reason")
                                   if check.get("status") not in (None, "success") else None),
                **({"partial_access":True,
                    "independent_pages_denied":check.get("independent_pages_denied",0)}
                   if check.get("status")=="partial_pagination" and
                      check.get("diagnostic")=="partial_page_access_denied" else {}),
                "http_status": check.get("http_status"),
                **({"validation_stage":check["validation_stage"]} if check.get("validation_stage") else {}),
                **({"failure_category":check["failure_category"]} if check.get("failure_category") else {}),
                "programme_state": check.get("programme_state"),
                "observed_season_year": check.get("observed_season_year"),
                "official_programme_url": check.get("official_programme_url"),
                "last_attempt_at": check.get("last_attempt_at"),
                **({"duration_ms":check["duration_ms"]}
                   if type(check.get("duration_ms")) is int and check["duration_ms"]>=0 else {}),
                **outage(check),
                **({"requires_technical_attention":True}
                   if check.get("diagnostic")=="connector_execution_error" else {}),
            })
    for entry in daily["sources"]:
        for key in DAILY_VENUES.get(entry["adapter"], ()):
            check = direct_checks.get(entry["key"], {})
            assignments[key].append({
                "source_key": entry["key"], "type": "detail_or_calendar",
                "configured": entry.get("access_status") == "approved",
                "last_status": check.get("outcome", "not_checked"),
                "recent_success": check.get("outcome") == "success",
                "failure_reason": (check.get("reason") or check.get("error")
                                   if check.get("outcome") not in (None, "success") else None),
                "last_attempt_at": check.get("last_attempt_at") or daily_health.get("checked_at"),
                **outage(check,field="outcome"),
            })
    if san_carlo_fallback:
        assignments["Napoli|Teatro di San Carlo"].append(san_carlo_fallback)
    rows = []
    for key, venue in profiles.items():
        sources = assignments[key]
        successful = [s for s in sources if s["configured"] and s["recent_success"]]
        approved = [s for s in sources if s["configured"]]
        partial = [s for s in approved if s.get("partial_access")]
        accessible = bool(successful or partial)
        if accessible:
            status = "operational"
        elif approved:
            status = "configured_not_operational"
        else:
            status = "not_automated"
        # A successful alternative keeps the venue operational. Otherwise
        # a persistent failure remains visible even alongside fresh failures.
        transient=any(s.get("failure_state")=="transient" for s in approved)
        persistent=any(s.get("failure_state")=="persistent" for s in approved)
        alert=bool(not accessible and persistent)
        # Programme availability is orthogonal to technical source health.
        # Only a successfully validated index may mark an empty programme
        # as technically operational. An old guessed 404 is not a success.
        explicit_wait = any(s.get("programme_state")=="awaiting_official_programme" for s in successful)
        explicit_announced = any(s.get("programme_state")=="announced" for s in successful)
        awaiting_unverified = bool(not successful and approved and all(
            s["failure_reason"]=="future_official_programme_unverified" for s in approved))
        programme_state = ("announced" if explicit_announced else "awaiting_official_programme"
                           if explicit_wait or awaiting_unverified else "not_measured")
        rows.append({
            "venue_id": venue["id"],
            "requires_technical_attention":alert,
            "outage_state":("none" if accessible else "persistent" if alert else
                            "transient" if transient else "not_verified"),
            "venue": venue["name"],
            "city": venue["city"],
            "region": venue["region"],
            "status": status,
            "programme_state": programme_state,
            "configured_connectors": len(approved),
            "recent_successful_connectors": len(successful),
            "source_attention": ("partial_access" if partial else "none" if successful else
                                 "awaiting_official_programme" if approved and all(
                                     s["failure_reason"] == "future_official_programme_unverified"
                                     for s in approved) else
                                 "not_checked" if approved and all(
                                     s["last_status"] == "not_checked" for s in approved) else
                                 "scan_failed" if approved else "not_configured"),
            "sources": sources,
        })
    rows.sort(key=lambda v: (v["region"], v["city"], v["venue"]))
    counts = Counter(row["status"] for row in rows)
    awaiting = sum(row["source_attention"] == "awaiting_official_programme" for row in rows)
    return {
        "schema_version": 1,
        "reviewed_on": directory.get("reviewed_on"),
        "scope": "structured_venue_directory",
        "definition": "Operational means a successful approved scan, an explicitly partial scan of independently accessible pages, or a source-specific corroborated acquisition whose exact performances are already published and verified; partial access does not imply full site or future season coverage.",
        "total_venues": len(rows),
        "operational": counts["operational"],
        "configured_not_operational": counts["configured_not_operational"],
        "not_automated": counts["not_automated"],
        "automated": len(rows) - counts["not_automated"],
        # Legacy field is a non-operational partition only. Programme
        # totals are independent of the technical partition.
        "awaiting_official_programme": awaiting,
        "programmes_awaiting": sum(row["programme_state"]=="awaiting_official_programme" for row in rows),
        "operational_awaiting_programme": sum(row["status"]=="operational" and row["programme_state"]=="awaiting_official_programme" for row in rows),
        "configured_without_verified_scan": counts["configured_not_operational"] - awaiting,
        "automation_remaining": counts["not_automated"],
        "failure_grace_hours": GRACE_HOURS,
        "venues_with_persistent_failures": sum(r["requires_technical_attention"] for r in rows),
        "venues_with_transient_failures": sum(r["outage_state"]=="transient" for r in rows),
        "venues_with_partial_access": sum(r["source_attention"]=="partial_access" for r in rows),
        "index_scan_attention": scan_attention(index, index_health, candidates=candidates),
        "venues": rows,
    }


def publish(check: bool = False) -> dict:
    def read(path):
        return json.loads(path.read_text(encoding="utf-8"))
    fallback = None
    if all(p.exists() for p in (SAN_CARLO_SECONDARY, SAN_CARLO_CANONICAL,
                                SAN_CARLO_CANDIDATES, SAN_CARLO_PUBLIC,
                                SAN_CARLO_EVIDENCE)):
        fallback = san_carlo_verified_fallback(
            read(SAN_CARLO_SECONDARY), read(SAN_CARLO_CANONICAL),
            read(SAN_CARLO_CANDIDATES), read(SAN_CARLO_PUBLIC),
            read(SAN_CARLO_EVIDENCE))
    report = build(read(DIRECTORY), read(DAILY), read(DAILY_HEALTH),
                   read(INDEX), read(INDEX_HEALTH),
                   san_carlo_fallback=fallback,
                   candidates=read(CANDIDATE_REGISTRY) if CANDIDATE_REGISTRY.exists() else None)
    serialized = (json.dumps(report, ensure_ascii=False, sort_keys=True,
                             separators=(",", ":")) + "\n").encode("utf-8")
    if check:
        if not OUT.exists() or OUT.read_bytes() != serialized:
            raise ValueError("source automation feed is out of sync")
    else:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_bytes(serialized)
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = publish(check=args.check)
    print(json.dumps({k: result[k] for k in (
        "total_venues", "operational", "configured_not_operational",
        "not_automated", "automated", "awaiting_official_programme",
        "configured_without_verified_scan", "automation_remaining")}))


if __name__ == "__main__":
    main()
