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
from email.utils import parsedate_to_datetime
from urllib.parse import quote, unquote, urlencode, urlsplit
from urllib.request import build_opener, HTTPRedirectHandler, ProxyHandler, Request
from urllib.error import HTTPError, URLError

from scripts.refresh_composer_portraits import COMMONS, commons_portrait, atomic_json
from scripts.atlas_media_policy import POLICY_VERSION, preserve_integrity

ROOT = Path(__file__).resolve().parents[1]
MAX_BYTES = 8_000_000
API_BATCH = 10
MIN_COOLDOWN = 900
API_INTERVAL = 1.0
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
    reviewed_path=root / "data/reviewed-venue-media.json"
    reviewed=(json.loads(reviewed_path.read_text())["venues"] if reviewed_path.is_file() else {})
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
            pin=reviewed.get(identity,{})
            for key, value in obj.items():
                if (key=="photo_file" and not name and pin.get("photo_file")==value
                        and pin.get("source_url")==source):
                    # Locally reviewed non-Commons photos are staged separately.
                    continue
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
    candidates = root / "data/media-replacement-candidates.json"
    if candidates.is_file():
        registry = json.loads(candidates.read_text())
        for collection in ("commons", "external"):
            for old, records in registry.get(collection, {}).items():
                for candidate in records:
                    add(candidate["file"], "review_candidate:" + old, filename=True)
    return {key: {k: sorted(v) for k, v in sorted(values.items())}
            for key, values in (("commons", files), ("external_review", external), ("local", local))}


class SafeRedirect(HTTPRedirectHandler):
    max_redirections = 3
    max_repeats = 2

    def __init__(self, allowed):
        self.allowed = allowed

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        validate_endpoint(newurl, self.allowed)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def validate_endpoint(url, allowed):
    parsed = urlsplit(url)
    if (parsed.scheme != "https" or parsed.netloc not in allowed
            or parsed.fragment or not parsed.path.startswith("/")):
        raise ValueError("unapproved endpoint")


def read_remote(url, allowed, max_bytes, content_types):
    validate_endpoint(url, allowed)
    # HTTPS only, exact host allowlist for every redirect, no environment proxy.
    opener = build_opener(ProxyHandler({}), SafeRedirect(allowed))
    request = Request(url, headers={"User-Agent": "OperaAtlasMedia/1.0 (https://github.com/jeckodevelopment/opera-atlas)"})
    for attempt in range(2):
        try:
            with opener.open(request, timeout=20) as response:
                validate_endpoint(response.geturl(), allowed)
                mime = response.headers.get_content_type()
                if response.status != 200 or mime not in content_types:
                    raise ValueError("unexpected response MIME: " + mime)
                payload = response.read(max_bytes + 1)
            if not payload or len(payload) > max_bytes:
                raise ValueError("invalid payload size")
            return payload, mime
        except HTTPError as exc:
            # Retry only transient conditions; never retry permission or 404 errors.
            retry_after = exc.headers.get("Retry-After", "2") if exc.headers else "2"
            try:
                delay = max(2, int(retry_after))
            except ValueError:
                delay = 60
            if attempt or exc.code not in {500, 502, 503, 504} or delay > 10:
                raise
            time.sleep(delay)
        except URLError:
            if attempt:
                raise
            time.sleep(2)


def error_details(exc, phase):
    record = {"phase": phase, "reason": type(exc).__name__}
    if isinstance(exc, HTTPError):
        record["http_status"] = exc.code
        record["host"] = urlsplit(exc.url).hostname
    elif isinstance(exc, ValueError):
        record["detail"] = str(exc)[:160]
    return record


def image_metadata(result):
    pages = result.get("query", {}).get("pages", {})
    if not isinstance(pages, dict) or len(pages) != 1:
        return {}
    infos = next(iter(pages.values())).get("imageinfo", [])
    return infos[0] if len(infos) == 1 and isinstance(infos[0], dict) else {}


def source_version(info):
    return info.get("sha1") or info.get("timestamp") or ""


def candidate_urls(rights, info):
    # Only URLs returned for the same rights-verified Commons file.
    urls = [rights["url"]]
    original = info.get("url")
    size = info.get("size")
    if (isinstance(original, str) and original not in urls
            and info.get("mime") in {"image/jpeg", "image/png", "image/webp"}
            and isinstance(size, int) and 0 < size <= MAX_BYTES):
        urls.append(original)
    return urls


def commons_api(endpoint, **params):
    if endpoint != COMMONS:
        raise ValueError("unapproved API")
    payload, _ = read_remote(endpoint + "?" + urlencode(dict(params, format="json", maxlag=5)),
                             {"commons.wikimedia.org"}, 4_000_000, {"application/json"})
    result = json.loads(payload)
    if isinstance(result, dict) and result.get("error", {}).get("code") in {"maxlag", "ratelimited", "readonly"}:
        raise UpstreamPause("Commons API temporarily limited")
    if not isinstance(result, dict) or "error" in result:
        raise ValueError("Commons API failed")
    return result


class UpstreamPause(RuntimeError):
    """A provider throttle, including an API-level maxlag response."""


def retry_delay(error, now):
    raw = error.headers.get("Retry-After", "") if isinstance(error, HTTPError) and error.headers else ""
    try:
        seconds = int(raw)
    except ValueError:
        try:
            seconds = int(parsedate_to_datetime(raw).timestamp() - now)
        except (ValueError, TypeError, OverflowError):
            seconds = MIN_COOLDOWN
    return max(MIN_COOLDOWN, seconds)


def throttled(error):
    return isinstance(error, UpstreamPause) or isinstance(error, HTTPError) and error.code == 429


def split_batch(response, titles):
    """Resolve exact title mappings, never use another file's rights metadata."""
    query = response.get("query", {})
    pages = query.get("pages", {})
    if not isinstance(pages, dict) or response.get("continue"):
        raise ValueError("incomplete batch metadata")
    aliases = {}
    for key in ("normalized", "redirects"):
        for item in query.get(key, []):
            aliases[item["from"]] = item["to"]
    by_title = {p.get("title"): (key, p) for key, p in pages.items()}
    result = {}
    for title in titles:
        resolved = title
        seen = set()
        while resolved in aliases:
            if resolved in seen:
                raise ValueError("circular Commons redirect")
            seen.add(resolved)
            resolved = aliases[resolved]
        if resolved not in by_title:
            raise ValueError("missing requested Commons title")
        key, page = by_title[resolved]
        result[title] = {"query": {"pages": {key: page}}}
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
          freshness_seconds=0, max_seconds=None, validator=None):
    """Stage bounded batches; reuse validated bytes after rights are checked again."""
    output.mkdir(parents=True, exist_ok=True)
    manifest_path = output / "manifest.json"
    previous = json.loads(manifest_path.read_text()) if manifest_path.is_file() else {}
    entries = {}
    candidates = inventory(root)
    prior = previous.get("entries", {})
    # A persisted round-robin counter prevents the first batch from starving
    # the remaining candidates, including failed and previously cached files.
    names = sorted(candidates["commons"], key=lambda n: (bool(prior.get(n, {}).get("checked_at") and prior.get(n, {}).get("sha256")), prior.get(n, {}).get("last_attempt", 0), n))
    sequence = max((v.get("last_attempt", 0) for v in prior.values()), default=0)
    for name in names:
        old = prior.get(name, {})
        entries[name] = {**old, "status": "not_attempted", "origins": candidates["commons"][name]}
        if old.get("status") in {"staged", "cached_pending_revalidation"} or (old.get("status") == "unavailable" and old.get("checked_at") and old.get("sha256")):
            entries[name]["status"] = "cached_pending_revalidation"
        elif old.get("status") == "rights_review":
            entries[name]["status"] = "rights_review"
    attempted = 0
    started = time.monotonic()
    now = int(time.time())
    for name in names:
        old = prior.get(name, {})
        digest = old.get("sha256", "")
        ext = old.get("extension", "")
        cached = output / f"{digest}.{ext}"
        if (freshness_seconds and old.get("status") == "staged"
                and (old.get("policy_version") == POLICY_VERSION or validator is None)
                and (old.get("source_version") or validator is None)
                and 0 <= now - old.get("checked_at", 0) < freshness_seconds
                and re.fullmatch(r"[0-9a-f]{64}", digest) and ext in {"jpg", "png", "webp"}
                and cached.is_file() and not cached.is_symlink() and cached.stat().st_size <= MAX_BYTES
                and hashlib.sha256(cached.read_bytes()).hexdigest() == digest):
            try:
                if validator:
                    validator(cached.read_bytes(), ext)
                entries[name]["status"] = "staged"
            except (OSError, ValueError, RuntimeError, Warning):
                entries[name]["status"] = "cached_pending_revalidation"
    pending = [n for n in names if not (freshness_seconds and entries[n]["status"] == "staged")]
    # Prioritize the two outstanding reviewed historical composer portraits.
    priority = {"Ralph Benatzky (1884-1957).jpg", "Portrait of Samuel Barber LCCN2004662567.jpg", "Мастера Музыки 2013.jpg"}
    pending.sort(key=lambda n: n not in priority)
    batch_cache = {}
    batch_requests = 0
    cooldown_until = previous.get("cooldown_until", 0)
    pause_reason = "persisted_cooldown" if cooldown_until > now else ""
    for index, name in enumerate(pending):
        if pause_reason:
            break
        if attempted >= limit or (max_seconds is not None and time.monotonic() - started >= max_seconds):
            break
        attempted += 1
        entry = entries[name]
        entry["last_attempt"] = sequence + attempted
        entry["status"] = "rights_review"
        for key in ("reason", "phase", "attempts", "http_status", "host", "detail"):
            entry.pop(key, None)
        phase = "rights_api"
        attempts = []
        info = {}
        rights_audit = {}

        def metadata_call(endpoint, **params):
            # Request a widely supported rendition and track upstream file revision.
            params["iiurlwidth"] = 960
            params["iiprop"] = "url|mime|extmetadata|size|sha1|timestamp"
            nonlocal batch_requests
            if review is commons_portrait:
                title = params["titles"]
                if title not in batch_cache:
                    titles = ["File:" + item for item in pending[index:index + min(API_BATCH, limit-attempted+1)]]
                    params["titles"] = "|".join(titles)
                    if batch_requests:
                        time.sleep(API_INTERVAL)
                    batch_requests += 1
                    batch_cache.update(split_batch(commons_api(endpoint, **params), titles))
                result = batch_cache.pop(title)
            else:
                result = commons_api(endpoint, **params)
            info.update(image_metadata(result))
            return result

        try:
            if review is commons_portrait:
                rights, reason = review({"name": name}, "Q1", name, metadata_call, audit=rights_audit, atlas=True)
            else:
                rights, reason = review({"name": name}, "Q1", name, metadata_call)
            if rights_audit:
                entry["rights_audit"] = rights_audit
            if not rights:
                entry["reason"] = reason or "unverified"
                continue
            version = source_version(info)
            urls = candidate_urls(rights, info)
            old = prior.get(name, {})
            ext = old.get("extension", "")
            digest = old.get("sha256", "")
            asset = output / f"{digest}.{ext}"
            payload = None
            url = rights["url"]
            phase = "image_download"
            # At rights revalidation, trust cached bytes only with unchanged upstream
            # version, not merely identical URL. A legacy cache is rechecked once.
            if (old.get("original_url") in urls
                    and ((version and old.get("source_version") == version) or (not info and validator is None))
                    and re.fullmatch(r"[0-9a-f]{64}", digest)
                    and ext in {"jpg", "png", "webp"} and asset.is_file() and not asset.is_symlink()
                    and asset.stat().st_size <= MAX_BYTES and hashlib.sha256(asset.read_bytes()).hexdigest() == digest):
                try:
                    data = asset.read_bytes()
                    if validator:
                        validator(data, ext)
                    payload = data
                    url = old["original_url"]
                except (OSError, ValueError, RuntimeError, Warning):
                    payload = None
            if payload is None:
                for candidate in urls:
                    try:
                        data, mime = download(candidate, HOSTS, MAX_BYTES, {"image/jpeg", "image/png", "image/webp"})
                        ext = raster_extension(data, mime)
                        if validator:
                            validator(data, ext)
                        payload = data
                        url = candidate
                        break
                    except (OSError, ValueError, RuntimeError, Warning) as exc:
                        attempts.append(error_details(exc, "image_download_or_decode"))
                        if throttled(exc):
                            cooldown_until = int(time.time()) + retry_delay(exc, int(time.time()))
                            pause_reason = "image_download_throttle"
                            break
                if payload is None:
                    # Do not bypass the rights check to synthesize thumbnail URLs.
                    entry.update(status="unavailable", reason="all_renditions_failed",
                                 phase=phase, attempts=attempts)
                    continue
            if rights.get("source_sha1") and hashlib.sha1(payload).hexdigest() != rights["source_sha1"]:
                raise ValueError("historical original checksum mismatch")
            digest = hashlib.sha256(payload).hexdigest()
            asset = output / f"{digest}.{ext}"
            if asset.is_symlink():
                raise ValueError("unsafe cache path")
            if not asset.is_file() or asset.read_bytes() != payload:
                asset.write_bytes(payload)
            entry.clear()
            entry.update(status="staged", checked_at=now, last_attempt=sequence + attempted, origins=candidates["commons"][name],
                         source_url=rights["source_url"], original_url=url, source_version=version,
                         rendition="original" if preserve_integrity(rights["license"]) or url == info.get("url") or url != rights["url"] else "thumbnail", attempts=attempts,
                         rights_audit=rights_audit, policy_version=POLICY_VERSION,
                         author=rights["author"], license=rights["license"],
                         license_url=rights["license_url"], credit=rights["credit"],
                         rights_evidence=rights.get("rights_evidence"),
                         rights_basis=rights.get("rights_basis"), source_sha1=rights.get("source_sha1"),
                         rights_categories=rights.get("rights_categories", []),
                         sha256=digest, extension=ext, bytes=len(payload),
                         filename=asset.name, modifications="Commons rendition, bytes unchanged")
        except (OSError, ValueError, RuntimeError, KeyError, TypeError) as exc:
            entry["status"] = "unavailable"
            entry.update(error_details(exc, phase))
            if attempts:
                entry["attempts"] = attempts
            if throttled(exc):
                cooldown_until = int(time.time()) + retry_delay(exc, int(time.time()))
                pause_reason = "rights_api_throttle"
                break
    result = {"schema_version": 1, "attempted": attempted, "entries": entries,
              "batch_requests": batch_requests, "pause_reason": pause_reason,
              "cooldown_until": cooldown_until if pause_reason else 0,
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
