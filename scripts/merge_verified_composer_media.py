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
    # Exact reviewed group photograph, only as a documentary fallback on Atlas.
    # Do not replace a successfully staged individual portrait.
    cid = "oa-c-000038"
    if cid not in portraits["portraits"]:
        source = next((e.get("image") for e in index["entities"]
                       if e.get("type") == "composer" and e.get("id") == cid), None)
        filename = "Мастера Музыки 2013.jpg"
        expected_source = "https://commons.wikimedia.org/wiki/File:%D0%9C%D0%B0%D1%81%D1%82%D0%B5%D1%80%D0%B0_%D0%9C%D1%83%D0%B7%D1%8B%D0%BA%D0%B8_2013.jpg"
        asset = registry["commons"].get(filename)
        if (isinstance(source, dict) and source.get("media_kind") == "documentary_photo"
                and source.get("source_url") == expected_source
                and isinstance(asset, dict) and asset.get("license") == "CC-BY-SA-4.0"
                and asset.get("source_url") == expected_source):
            record = local_image(source, registry, folder)
            if record is not None:
                portraits["portraits"][cid] = {**record, "url": record["path"],
                    "media_kind": "documentary_photo", "alt": source["alt"]}
    atomic_json(path, portraits)
    return portraits
