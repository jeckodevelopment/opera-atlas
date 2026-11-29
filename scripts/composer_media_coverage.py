"""Report the actual composer images staged for publication, not just Git manifests."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def coverage(folder, registry=None):
    if registry is None:
        registry = json.loads((ROOT / "data/composer-registry.json").read_text())
    portraits = json.loads((folder / "composer-local-media.json").read_text())["portraits"]
    result = {"portrait": [], "documentary_photo": [], "archival_document": [], "editorial_cover": [], "missing": []}
    for composer in registry["composers"]:
        cid = composer["id"]
        record = portraits.get(cid)
        # Only the composer-local manifest is consumed by composer-client.js.
        # An archived file with no public entity association is not coverage.
        kind = (record or {}).get("media_kind") or "portrait"
        path = (record or {}).get("url", "")
        if (not re.fullmatch(r"/atlas/assets/images/media/[0-9a-f]{64}\.(?:webp|jpg|png)", path)
                or (record or {}).get("path") != path
                or not (folder / path.removeprefix("/atlas/")).is_file()):
            kind = "missing"
        if kind not in result:
            kind = "missing"
        result[kind].append(composer["name"])
    return result

def report(folder):
    result = coverage(folder)
    print("Composer image coverage (staged release):", json.dumps(
        {kind: len(names) for kind, names in result.items()}, ensure_ascii=False))
    for kind in ("documentary_photo", "archival_document", "editorial_cover", "missing"):
        print("Composer " + kind + ": " + (", ".join(result[kind]) or "none"))
    return result
