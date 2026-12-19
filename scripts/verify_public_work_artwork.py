"""Verify actual public work artwork bytes, not just manifest references."""
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from scripts.stage_atlas_media import MAX_BYTES, read_remote
from scripts.stage_site_work_artwork import MEDIA, validate_webp, ROOT

HOST = "opera.plus"


def verify(root=ROOT, download=read_remote):
    feed = json.loads((root / "public/catalog/work-posters.json").read_text())
    from scripts.pending_work_profiles import artwork_pending_ids, reviewed_unillustrated_ids
    pending = artwork_pending_ids(root, feed)
    unillustrated = reviewed_unillustrated_ids(root, feed)
    expected = set(feed["works"]) | (set(feed.get("missing_work_ids", [])) - pending - unillustrated)
    payload, _ = download("https://opera.plus/atlas/media-local-resolutions.json", {HOST},
                          8_000_000, {"application/json"})
    registry = json.loads(payload)
    works = registry.get("works", {})
    def check(wid):
        try:
            row = works[wid]
            path = row["path"]
            if row["work_id"] != wid or not MEDIA.fullmatch(path):
                raise ValueError("Missing canonical local WebP")
            data, mime = download("https://opera.plus" + path, {HOST}, MAX_BYTES, {"image/webp"})
            if mime != "image/webp" or hashlib.sha256(data).hexdigest() != Path(path).stem:
                raise ValueError("Incorrect public WebP bytes")
            validate_webp(data)
            return wid, None
        except (OSError, KeyError, ValueError, RuntimeError, Warning) as exc:
            return wid, f"{type(exc).__name__}: {str(exc)[:160]}"
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = dict(pool.map(check, sorted(expected)))
    failed = {wid: error for wid, error in results.items() if error}
    print(json.dumps({"total": len(expected), "verified_public_webp": len(expected)-len(failed),
                      "failed": failed}, ensure_ascii=False), flush=True)
    if failed:
        raise RuntimeError("Public work artwork incomplete")
    return results


if __name__ == "__main__":
    verify()
