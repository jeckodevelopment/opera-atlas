"""Extend reviewed composer media with newly archived, verified portraits."""
import json
from pathlib import Path
from scripts.local_joomla_index import local_image, ROOT
from scripts.refresh_composer_portraits import atomic_json


def merge(folder: Path, index=None):
    if index is None:
        index = json.loads((ROOT / "public/integrations/v1/entities.json").read_text())
    path = folder / "composer-local-media.json"
    portraits = json.loads(path.read_text())
    registry = json.loads((folder / "media-local-resolutions.json").read_text())
    for entity in index["entities"]:
        if entity.get("type") != "composer":
            continue
        source = entity.get("image")
        if not isinstance(source, dict) or source.get("media_kind") != "portrait":
            continue
        # Generic approved portrait policy only; preserve individually reviewed
        # site-only records and never promote a documentary photo to a portrait.
        record = local_image(source, registry, folder)
        if record is None:
            continue
        cid = entity["id"]
        if cid not in portraits["portraits"]:
            portraits["portraits"][cid] = {**record, "url": record["path"],
                                           "media_kind": "portrait"}
    atomic_json(path, portraits)
    return portraits
