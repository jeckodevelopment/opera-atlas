"""Validate and stage the authoritative media archive for SFTP publication."""
import json
import shutil
from pathlib import Path

from scripts.archive_atlas_media import manifest, validate
from scripts.refresh_composer_portraits import atomic_json


def stage(destination, archive):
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
    atomic_json(destination / "media-local-resolutions.json", public)
    return public
