"""Stage only the exact verified v2 blobs referenced by the recovery manifest."""
import hashlib
import json
import re
import subprocess
from pathlib import Path

from scripts.publish_catalog_v2 import CHANNELS, ROOT


def recovery_paths(root: Path) -> list[str]:
    public=root/"public/catalog/v2"
    manifest=json.loads((public/"manifest.json").read_text(encoding="utf-8"))
    if manifest.get("schema_version")!=2 or set(manifest.get("files",{}))!=set(CHANNELS):
        raise ValueError("invalid recovery manifest")
    paths=[]
    for channel in CHANNELS:
        entry=manifest["files"][channel]
        digest=entry.get("sha256")
        if not isinstance(digest,str) or not re.fullmatch(r"[a-f0-9]{64}",digest):
            raise ValueError("invalid recovery digest")
        expected=f"data/{channel}.{digest[:16]}.json"
        if entry.get("path")!=expected:
            raise ValueError("unexpected recovery blob path")
        path=public/expected
        if not path.is_file() or path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest()!=digest:
            raise ValueError("missing or invalid recovery blob")
        paths.append(path.relative_to(root).as_posix())
    return paths


def main():
    subprocess.run(["git","add","--",*recovery_paths(ROOT)],cwd=ROOT,check=True)


if __name__=="__main__":
    main()
