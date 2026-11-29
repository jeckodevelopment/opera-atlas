"""Report the actual composer images staged for publication, not just Git manifests."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def coverage(folder, registry=None):
    if registry is None:
        registry = json.loads((ROOT / "data/composer-registry.json").read_text())
    portraits = json.loads((folder / "composer-local-media.json").read_text())["portraits"]
    resolutions = json.loads((folder / "media-local-resolutions.json").read_text())
    source = json.loads((ROOT / "data/composer-portraits.json").read_text())["portraits"]
    result = {"portrait": [], "documentary_photo": [], "archival_document": [], "missing": []}
    for composer in registry["composers"]:
        cid = composer["id"]
        record = portraits.get(cid)
        if not record:
            original = source.get(cid, {})
            if original.get("commons_file"):
                record = resolutions["commons"].get(original["commons_file"])
            if not record and original.get("url"):
                record = resolutions["external"].get(original["url"])
            kind = (record or {}).get("kind") or original.get("media_kind") or "portrait"
        else:
            kind = record.get("media_kind") or "portrait"
        path = (record or {}).get("path", "")
        if (not path.startswith("/atlas/assets/images/media/") or
                not (folder / path.removeprefix("/atlas/")).is_file()):
            kind = "missing"
        if kind not in result:
            kind = "missing"
        result[kind].append(composer["name"])
    return result

def report(folder):
    result = coverage(folder)
    print("Composer image coverage (staged release):", json.dumps(
        {kind: len(names) for kind, names in result.items()}, ensure_ascii=False))
    for kind in ("documentary_photo", "archival_document", "missing"):
        print("Composer " + kind + ": " + (", ".join(result[kind]) or "none"))
    return result
