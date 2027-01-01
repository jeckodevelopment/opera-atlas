"""Build the Joomla-facing index from files staged in the same release."""
import json
import re
from urllib.parse import unquote, urlsplit
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LICENSES = {"Public Domain", "CC0-1.0", "CC-BY-4.0", "CC-BY-SA-4.0", "CC-BY-3.0", "CC-BY-SA-3.0"}


def local_image(image, registry, folder):
    if not isinstance(image, dict):
        return None
    # Retain the integration's existing portrait semantics and rights policy.
    record = registry["external"].get(image.get("url"))
    source = urlsplit(image.get("source_url") or "")
    if not record and source.hostname == "commons.wikimedia.org" and source.path.startswith("/wiki/File:"):
        name = unquote(source.path.removeprefix("/wiki/File:")).replace("_", " ")
        record = registry["commons"].get(name)
    if not record or record.get("license") not in LICENSES or record.get("usage_scope", "general") != "general":
        return None
    # A replacement is only acceptable when it is an identified portrait;
    # never substitute a production photograph for a composer.
    if record.get("kind") and record["kind"] not in {"portrait", "composer_portrait"}:
        return None
    path = record.get("path", "")
    if not re.fullmatch(r"/atlas/assets/images/media/[0-9a-f]{64}\.(webp|jpg|png)", path):
        return None
    if not (folder / path.removeprefix("/atlas/")).is_file():
        return None
    if not all(record.get(k) for k in ("author", "credit", "source_url", "license_url")):
        return None
    return {**image, **record, "url": "https://opera.plus" + path,
            "alt": record.get("alt") or image.get("alt")}


def staged_entity_image(record, folder, *, scope, kind, alt):
    if not isinstance(record, dict):
        return None
    path = record.get("path", "")
    if not re.fullmatch(r"/atlas/assets/images/media/[0-9a-f]{64}\.(webp|jpg|png)", path):
        return None
    if not (folder / path.removeprefix("/atlas/")).is_file():
        return None
    if not all(isinstance(record.get(k), str) and record[k].strip()
               for k in ("credit", "source_url", "license", "license_url")):
        return None
    for field in ("source_url", "license_url"):
        parsed = urlsplit(record[field])
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
            return None
    return {**record, "url": "https://opera.plus" + path,
            "alt": record.get("alt") or alt, "media_kind": kind,
            "usage_scope": scope}


def venue_image(venue, reviewed, registry, folder):
    if not venue:
        return None
    vid = venue.get("canonical_venue_id") or venue["id"]
    source = venue.get("photo_source_url")
    pin = reviewed.get(vid) or reviewed.get(venue["id"])
    record = None
    if pin and pin.get("source_url") == source:
        license_name = pin.get("license", "").replace("CC BY", "CC-BY").replace(" ", "-")
        license_urls = {
            "CC-BY-4.0": "https://creativecommons.org/licenses/by/4.0/",
            "CC-BY-SA-3.0": "https://creativecommons.org/licenses/by-sa/3.0/",
            "CC-BY-SA-4.0": "https://creativecommons.org/licenses/by-sa/4.0/",
            "Public-Domain": pin.get("license_url"),
        }
        digest = pin.get("sha256", "")
        if license_urls.get(license_name) and re.fullmatch(r"[a-f0-9]{64}", digest):
            record = {**pin, "path": f"/atlas/assets/images/media/{digest}.jpg",
                      "license": "Public Domain" if license_name == "Public-Domain" else license_name,
                      "license_url": license_urls[license_name]}
    if not record and venue.get("photo_file"):
        record = registry["commons"].get(venue["photo_file"])
    if not record and venue.get("photo_url"):
        record = registry["external"].get(venue["photo_url"])
    if (not record or record.get("license") not in LICENSES
            or record.get("usage_scope", "general") != "general"):
        return None
    return staged_entity_image(record, folder, scope="general", kind="venue_photo",
                               alt=venue.get("photo_caption") or "Fotografia di " + venue["name"])


def production_schedules(works, venues, stages, events, groups, programs):
    """Project dated recitals onto the existing canonical production identities."""
    by_work = {w["id"]: w for w in works}
    by_venue = {v["id"]: v for v in venues}
    by_stage = {s["id"]: s for s in stages}
    group_by_stage = {s: g["id"] for g in groups for s in g["staging_ids"]}
    replaced = {ref for p in programs for r in p["performances"]
                for ref in r.get("legacy_performance_ids", [])}
    schedules = {}

    def add(key, event, title, composer, venue, city, region):
        if event.get("status", "announced") in ("cancelled", "canceled"):
            return
        schedules.setdefault(key, []).append({
            "date": event["local_date"], "starts_at": event.get("starts_at") if event.get("time_known", True) else None,
            "title": title, "composer": composer, "venue": venue,
            "municipality": city, "region": region,
        })

    for event in events:
        if event["id"] in replaced:
            continue
        stage = by_stage[event["staging_id"]]
        work, venue = by_work[stage["work_id"]], by_venue[stage["venue_id"]]
        add(group_by_stage.get(stage["id"], stage["id"]), event,
            work["title"], work["composer"], venue.get("display_name") or venue["name"],
            venue["city"], venue["region"])
    for program in programs:
        composer = " · ".join(dict.fromkeys(c["composer"] for c in program["components"]))
        for event in program["performances"]:
            add(program["id"], event, program["title"], composer, program["venue"],
                program["municipality"], program["region"])
    for rows in schedules.values():
        rows.sort(key=lambda r: (r["date"], r["starts_at"] is None, r["starts_at"] or "", r["municipality"], r["venue"]))
    return schedules


def load_production_schedules(catalog):
    # Reuse the integration publisher's verified content-addressed channels.
    from scripts.publish_integration_index import channel
    base = catalog / "v2"
    manifest = json.loads((base / "manifest.json").read_text())
    works, venues, stages, events = (channel(base, manifest, k)
                                     for k in ("works", "venues", "stagings", "performances"))
    groups = json.loads((base / "production-groups.json").read_text())["groups"]
    programs = json.loads((catalog / "programs.json").read_text())["programs"]
    return production_schedules(works, venues, stages, events, groups, programs)


def build(folder, index=None, *, venues=None, reviewed_venues=None):
    schedules = load_production_schedules(ROOT / "public/catalog") if index is None else {}
    if index is None:
        index = json.loads((ROOT / "public/integrations/v1/entities.json").read_text())
    registry = json.loads((folder / "media-local-resolutions.json").read_text())
    if venues is None:
        venues = json.loads((ROOT / "public/catalog/venue-directory.json").read_text())["venues"]
    if reviewed_venues is None:
        reviewed_venues = json.loads((ROOT / "data/reviewed-venue-media.json").read_text())["venues"]
    by_venue = {v.get("canonical_venue_id") or v["id"]: v for v in venues}
    entities = []
    for entity in index["entities"]:
        item = dict(entity)
        for field in ("image", "fallback_image"):
            item[field] = local_image(item.get(field), registry, folder)
        if item.get("type") == "opera":
            record = registry.get("works", {}).get(item["id"])
            if isinstance(record, dict) and record.get("work_id") == item["id"]:
                cover = staged_entity_image(record, folder, scope="opera_plus",
                                            kind="work_cover", alt="Copertina di " + item["title"])
                if cover:
                    item["fallback_image"] = item["image"] or item["fallback_image"]
                    item["image"] = cover
        elif item.get("type") == "theatre":
            item["image"] = venue_image(by_venue.get(item["id"]), reviewed_venues, registry, folder)
        # These are external editorial references, not approved module images.
        item.pop("editorial_image", None)
        if item.get("type") == "production" and item["id"] in schedules:
            item["schedule"] = schedules[item["id"]]
        entities.append(item)
    (folder / "entities-local.json").write_text(json.dumps({**index, "entities": entities}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
