"""Stage only reviewed content-addressed composer images from the local archive."""
import hashlib
import json
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def stage(destination, archive):
    registry = json.loads((ROOT / "data/composer-local-media.json").read_text())
    for cid, record in registry["portraits"].items():
        relative = record["url"].removeprefix("/atlas/")
        if not re.fullmatch(r"oa-c-\d{6}", cid) or not re.fullmatch(r"assets/images/media/[0-9a-f]{64}\.(webp|jpg|png)", relative):
            raise ValueError("Unsafe composer media entry")
        source = archive / relative
        if not source.is_file() or source.is_symlink() or any(p.is_symlink() for p in source.parents):
            raise ValueError("Missing or unsafe reviewed composer image")
        if hashlib.sha256(source.read_bytes()).hexdigest() != Path(relative).stem:
            raise ValueError("Composer media checksum mismatch")
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
    (destination / "composer-local-media.json").write_text(json.dumps(registry, ensure_ascii=False), encoding="utf-8")
