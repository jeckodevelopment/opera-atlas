"""Reviewed local venue media, with optional backward-compatible public aliases."""
import hashlib
from functools import lru_cache
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "data/reviewed-venue-media.json"
ALIAS = re.compile(r"assets/images/venues/[a-z0-9][a-z0-9-]*\.jpg")


@lru_cache(maxsize=1)
def manifest():
    doc=json.loads(REGISTRY.read_text(encoding="utf-8"))
    if doc.get("schema_version")!=1 or not isinstance(doc.get("venues"),dict):
        raise ValueError("Invalid reviewed venue media")
    aliases=set()
    for record in doc["venues"].values():
        alias=record.get("public_alias")
        if alias is None:
            continue
        if not isinstance(alias,str) or not ALIAS.fullmatch(alias) or alias in aliases:
            raise ValueError("Invalid or duplicate venue media alias")
        if not all(record.get(k) for k in ("label","alt","source_url","credit","license","license_url")):
            raise ValueError("Incomplete credited venue alias")
        aliases.add(alias)
    return doc["venues"]


def aliases():
    return {row["public_alias"]:row for row in manifest().values() if row.get("public_alias")}


def stage(destination: Path):
    for record in manifest().values():
        path=Path(record["file"])
        if path.parent!=Path("data/editorial-media/reviewed") or (ROOT/path).is_symlink():
            raise ValueError("Invalid reviewed venue photo path")
        data=(ROOT/path).read_bytes()
        digest=hashlib.sha256(data).hexdigest()
        if (digest!=record["sha256"] or not data.startswith(b"\xff\xd8\xff")
                or not data.endswith(b"\xff\xd9")):
            raise ValueError("Invalid reviewed venue photo")
        names=["assets/images/media/"+digest+".jpg"]
        if record.get("public_alias"):
            names.append(record["public_alias"])
        for name in names:
            target=destination/name
            target.parent.mkdir(parents=True,exist_ok=True)
            target.write_bytes(data)
