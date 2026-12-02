"""Validate and stage the authoritative media archive for SFTP publication."""
import json
import shutil
import re
from pathlib import Path
from urllib.parse import urlsplit
from pathlib import Path

from scripts.archive_atlas_media import manifest, validate
from scripts.refresh_composer_portraits import atomic_json


ROOT = Path(__file__).resolve().parents[1]
LOCAL_ASSET = re.compile(r"/atlas/assets/images/media/[0-9a-f]{64}\.(?:webp|jpg|png)")


def work_resolutions(destination, registry, posters):
    """Bind the same release's verified local artwork to permanent work IDs.

    Use only the canonical poster feed and already validated staged assets.
    Never infer a work from its title or admit a remote browser fallback.
    """
    from scripts.stage_atlas_media import commons_name
    if posters.get("schema_version") != 2 or not isinstance(posters.get("works"), dict):
        raise ValueError("Invalid canonical work poster feed")
    result = {}
    for wid, poster in posters["works"].items():
        if not re.fullmatch(r"oa-w-\d{6}", wid) or poster.get("work_id") != wid:
            raise ValueError("Invalid canonical poster identity")
        source = poster.get("image_url", "")
        record = registry["external"].get(source)
        if not record and urlsplit(source).hostname == "commons.wikimedia.org":
            record = registry["commons"].get(commons_name(source))
        if not record:
            continue
        path = record.get("path", "")
        if not LOCAL_ASSET.fullmatch(path) or not (destination / path.removeprefix("/atlas/")).is_file():
            raise ValueError("Missing staged canonical artwork: " + wid)
        result[wid] = {
            "work_id": wid, "path": path,
            "alt": record.get("alt") or poster.get("alt", ""),
            "kind": record.get("kind") or poster["kind"],
            "source_url": record["source_url"], "credit": record["credit"],
            "license": record["license"], "license_url": record["license_url"],
            "modifications": record.get("modifications", ""),
        }
    return result


def stage(destination, archive, *, posters=None):
    entries = manifest(archive / "media-manifest.json")
    preview = json.loads((archive / "media-resolution-preview.json").read_text())
    if not entries or preview.get("schema_version") != 1:
        raise ValueError("Missing authoritative media archive")
    public = {"schema_version": 1, "commons": {}, "external": {}}
    for group in ("commons", "external"):
        for source, row in preview["resolutions"][group].items():
            if row.get("status") not in ("original_ready", "alternative_ready"):
                continue
            record = dict(row["asset"])
            key = record.pop("archive_key")
            if entries.get(key) != record:
                raise ValueError("Media preview differs from archive: " + key)
            path = validate(record, archive)
            target = destination / record["path"].removeprefix("/atlas/")
            target.parent.mkdir(parents=True, exist_ok=True)
            if not target.exists():
                shutil.copyfile(path, target)
            public[group][source] = {**record, **{k: row[k] for k in ("alt", "kind") if k in row}}
    if not public["commons"] or not public["external"]:
        raise ValueError("Incomplete media resolution")
    if posters is None:
        posters = json.loads((ROOT / "public/catalog/work-posters.json").read_text())
    public["works"] = work_resolutions(destination, public, posters)
    atomic_json(destination / "media-local-resolutions.json", public)
    return public
