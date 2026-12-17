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
    pin = reviewed.get(vid)
    record = None
    if pin and pin.get("source_url") == source:
        license_name = pin.get("license", "").replace("CC BY", "CC-BY").replace(" ", "-")
        license_urls = {
            "CC-BY-4.0": "https://creativecommons.org/licenses/by/4.0/",
            "CC-BY-SA-3.0": "https://creativecommons.org/licenses/by-sa/3.0/",
            "CC-BY-SA-4.0": "https://creativecommons.org/licenses/by-sa/4.0/",
        }
        digest = pin.get("sha256", "")
        if license_name in license_urls and re.fullmatch(r"[a-f0-9]{64}", digest):
            record = {**pin, "path": f"/atlas/assets/images/media/{digest}.jpg",
                      "license": license_name, "license_url": license_urls[license_name]}
    if not record and venue.get("photo_file"):
        record = registry["commons"].get(venue["photo_file"])
    if not record and venue.get("photo_url"):
        record = registry["external"].get(venue["photo_url"])
    if (not record or record.get("license") not in LICENSES
            or record.get("usage_scope", "general") != "general"):
        return None
    return staged_entity_image(record, folder, scope="general", kind="venue_photo",
                               alt=venue.get("photo_caption") or "Fotografia di " + venue["name"])


def build(folder, index=None, *, venues=None, reviewed_venues=None):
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
        entities.append(item)
    (folder / "entities-local.json").write_text(json.dumps({**index, "entities": entities}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
