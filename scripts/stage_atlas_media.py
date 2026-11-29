"""Inventory and stage reusable Atlas imagery without changing the public catalog.

Network access is opt-in. Only Commons files with independently checked rights
are downloaded. Editorial links and third-party press photos are not permission.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re
import time
from urllib.parse import quote, unquote, urlencode, urlsplit
from urllib.request import build_opener, HTTPRedirectHandler, ProxyHandler, Request

from scripts.refresh_composer_portraits import COMMONS, commons_portrait, atomic_json

ROOT = Path(__file__).resolve().parents[1]
MAX_BYTES = 8_000_000
HOSTS = {"upload.wikimedia.org", "thumb.wikimedia.org"}
MEDIA_FIELDS = {"image_url", "photo_url", "photo_file", "commons_file"}
MEDIA_PATHS = (
    "data/venue-directory.json", "data/composer-portraits.json",
    "data/composer-editorial-images.json", "public/catalog/work-posters.json",
    "public/catalog/programs.json", "public/catalog/v2/festival-directory.json",
    "public/catalog/venue-directory.json",
)
FILE_EXT = re.compile(r"\.(?:jpe?g|png|webp|tiff?|svg|gif)$", re.I)


def commons_name(value):
    if not isinstance(value, str) or not value:
        return None
    if "://" not in value:
        name = value
    else:
        parsed = urlsplit(value)
        if parsed.scheme != "https" or parsed.netloc != "commons.wikimedia.org":
            return None
        prefixes = ("/wiki/File:", "/wiki/Special:Redirect/file/", "/wiki/Special:FilePath/")
        prefix = next((p for p in prefixes if parsed.path.startswith(p)), None)
        if not prefix:
            return None
        name = unquote(parsed.path[len(prefix):])
    name = name.replace("_", " ").strip()
    if not FILE_EXT.search(name) or any(c in name for c in "/\\|\r\n\0") or len(name) > 512:
        return None
    return name


def inventory(root):
    files = defaultdict(set)
    external = defaultdict(set)
    local = defaultdict(set)

    def add(value, origin, *, filename=False):
        if not isinstance(value, str) or not value:
            return
        name = commons_name(value) if filename or "://" in value else None
        if name:
            files[name].add(origin)
        elif value.startswith("https://opera.plus/") or value.startswith("/atlas/"):
            local[value].add(origin)
        elif value.startswith(("https://", "http://", "//")):
            external[value].add(origin)

    def visit(obj, origin):
        if isinstance(obj, list):
            for i, item in enumerate(obj):
                visit(item, f"{origin}[{i}]")
        elif isinstance(obj, dict):
            identity = str(obj.get("id") or obj.get("work_id") or "")
            origin += (":" + identity) if identity else ""
            source = obj.get("photo_source_url") or obj.get("source_url")
            name = commons_name(source) if isinstance(source, str) and "://" in source else None
            if name and any(k in obj for k in MEDIA_FIELDS | {"url"}):
                files[name].add(origin)
            for key, value in obj.items():
                if key in MEDIA_FIELDS or (key == "url" and "license" in obj):
                    # A reviewed Commons file already identifies this thumbnail.
                    if not (name and isinstance(value, str) and
                            urlsplit(value).hostname in HOSTS):
                        add(value, origin + "." + key, filename=key in {"photo_file", "commons_file"})
                if isinstance(value, (dict, list)):
                    visit(value, origin + "." + key)

    for relative in MEDIA_PATHS:
        path = root / relative
        if path.is_file():
            visit(json.loads(path.read_text(encoding="utf-8")), relative)

    # Legacy client filenames and the inline hero are not necessarily in feeds.
    client = root / "site/image-client.js"
    if client.is_file():
        body = client.read_text(encoding="utf-8")
        for block in re.finditer(r"const (FILES|WORKS)=\{(.*?)\n  \};", body, re.S):
            for value in re.findall(r':\s*("(?:\\.|[^"\\])*")', block[2]):
                add(json.loads(value), "site/image-client.js:" + block[1], filename=True)
    for path in sorted((root / "site").glob("*.html")):
        body = path.read_text(encoding="utf-8")
        for value in re.findall(r'<img\b[^>]*?\bsrc=["\x27]([^"\x27]+)', body, re.I):
            add(value, path.relative_to(root).as_posix())
    return {key: {k: sorted(v) for k, v in sorted(values.items())}
            for key, values in (("commons", files), ("external_review", external), ("local", local))}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def read_remote(url, allowed, max_bytes, content_types):
    parsed = urlsplit(url)
    if (parsed.scheme != "https" or parsed.netloc not in allowed
            or parsed.fragment or not parsed.path.startswith("/")):
        raise ValueError("unapproved endpoint")
    # Exact host allowlist, HTTPS, no proxy from environment, no redirects.
    opener = build_opener(ProxyHandler({}), NoRedirect())
    request = Request(url, headers={"User-Agent": "OperaAtlasMedia/1.0 (https://github.com/jeckodevelopment/opera-atlas)"})
    with opener.open(request, timeout=20) as response:
        mime = response.headers.get_content_type()
        if response.status != 200 or mime not in content_types:
            raise ValueError("unexpected response")
        payload = response.read(max_bytes + 1)
    if not payload or len(payload) > max_bytes:
        raise ValueError("invalid payload size")
    return payload, mime


def commons_api(endpoint, **params):
    if endpoint != COMMONS:
        raise ValueError("unapproved API")
    payload, _ = read_remote(endpoint + "?" + urlencode(dict(params, format="json", maxlag=5)),
                             {"commons.wikimedia.org"}, 4_000_000, {"application/json"})
    result = json.loads(payload)
    if not isinstance(result, dict) or "error" in result:
        raise ValueError("Commons API failed")
    return result


def raster_extension(payload, mime):
    if mime == "image/jpeg" and payload.startswith(b"\xff\xd8\xff") and payload.endswith(b"\xff\xd9"):
        return "jpg"
    if mime == "image/png" and payload.startswith(b"\x89PNG\r\n\x1a\n") and payload.endswith(b"IEND\xaeB\x60\x82"):
        return "png"
    if (mime == "image/webp" and len(payload) >= 12 and payload[:4] == b"RIFF"
            and payload[8:12] == b"WEBP" and int.from_bytes(payload[4:8], "little") + 8 == len(payload)):
        return "webp"
    raise ValueError("not an approved raster signature")


def stage(root, output, limit, *, review=commons_portrait, download=read_remote,
          freshness_seconds=0, max_seconds=None):
    """Stage bounded batches; reuse validated bytes after rights are checked again."""
    output.mkdir(parents=True, exist_ok=True)
    manifest_path = output / "manifest.json"
    previous = json.loads(manifest_path.read_text()) if manifest_path.is_file() else {}
    entries = {}
    candidates = inventory(root)
    prior = previous.get("entries", {})
    # A persisted round-robin counter prevents the first batch from starving
    # the remaining candidates, including failed and previously cached files.
    names = sorted(candidates["commons"], key=lambda n: (prior.get(n, {}).get("last_attempt", 0), n))
    sequence = max((v.get("last_attempt", 0) for v in prior.values()), default=0)
    for name in names:
        old = prior.get(name, {})
        entries[name] = {**old, "status": "not_attempted", "origins": candidates["commons"][name]}
        if old.get("status") in {"staged", "cached_pending_revalidation"}:
            entries[name]["status"] = "cached_pending_revalidation"
    attempted = 0
    started = time.monotonic()
    now = int(time.time())
    for name in names:
        old = prior.get(name, {})
        digest = old.get("sha256", "")
        ext = old.get("extension", "")
        cached = output / f"{digest}.{ext}"
        if (freshness_seconds and old.get("status") == "staged"
                and 0 <= now - old.get("checked_at", 0) < freshness_seconds
                and re.fullmatch(r"[0-9a-f]{64}", digest) and ext in {"jpg", "png", "webp"}
                and cached.is_file() and not cached.is_symlink() and cached.stat().st_size <= MAX_BYTES
                and hashlib.sha256(cached.read_bytes()).hexdigest() == digest):
            entries[name]["status"] = "staged"
    for name in names:
        if freshness_seconds and entries[name]["status"] == "staged":
            continue
        if attempted >= limit or (max_seconds is not None and time.monotonic() - started >= max_seconds):
            break
        attempted += 1
        entry = entries[name]
        entry["last_attempt"] = sequence + attempted
        entry["status"] = "rights_review"
        try:
            rights, reason = review({"name": name}, "Q1", name, commons_api)
            if not rights:
                entry["reason"] = reason or "unverified"
                continue
            url = rights["url"]
            old = previous.get("entries", {}).get(name, {})
            ext = old.get("extension", "")
            digest = old.get("sha256", "")
            asset = output / f"{digest}.{ext}"
            if (old.get("original_url") == url and re.fullmatch(r"[0-9a-f]{64}", digest)
                    and ext in {"jpg", "png", "webp"} and asset.is_file() and not asset.is_symlink()
                    and asset.stat().st_size <= MAX_BYTES and hashlib.sha256(asset.read_bytes()).hexdigest() == digest):
                payload = asset.read_bytes()
                mime = {"jpg": "image/jpeg", "png": "image/png", "webp": "image/webp"}[ext]
            else:
                payload, mime = download(url, HOSTS, MAX_BYTES, {"image/jpeg", "image/png", "image/webp"})
            ext = raster_extension(payload, mime)
            digest = hashlib.sha256(payload).hexdigest()
            asset = output / f"{digest}.{ext}"
            if asset.is_symlink():
                raise ValueError("unsafe cache path")
            if not asset.is_file() or asset.read_bytes() != payload:
                asset.write_bytes(payload)
            entry.clear()
            entry.update(status="staged", checked_at=now, last_attempt=sequence + attempted, origins=candidates["commons"][name],
                         source_url=rights["source_url"], original_url=url,
                         author=rights["author"], license=rights["license"],
                         license_url=rights["license_url"], credit=rights["credit"],
                         rights_evidence=rights.get("rights_evidence"),
                         rights_categories=rights.get("rights_categories", []),
                         sha256=digest, extension=ext, bytes=len(payload),
                         filename=asset.name, modifications="Commons rendition, bytes unchanged")
        except (OSError, ValueError, RuntimeError, KeyError, TypeError) as exc:
            entry["status"] = "unavailable"
            entry["reason"] = type(exc).__name__
    result = {"schema_version": 1, "attempted": attempted, "entries": entries,
              "external_review": candidates["external_review"], "local": candidates["local"]}
    atomic_json(manifest_path, result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--stage", type=Path, help="Explicit staging directory; not deployed")
    parser.add_argument("--limit", type=int, default=20)
    args = parser.parse_args()
    if not 1 <= args.limit <= 100:
        parser.error("limit must be between 1 and 100")
    result = stage(args.root, args.stage, args.limit) if args.stage else inventory(args.root)
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
