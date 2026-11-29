"""Promote a trusted acquisition artifact to a durable, data-only Git branch."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import time
from urllib.parse import urlsplit

from scripts.prepare_atlas_media import ALLOWED_LICENSES, MAX_BYTES, MAX_EDGE, validate_raster
from scripts.refresh_composer_portraits import atomic_json
from scripts.atlas_media_policy import CANONICAL, preserve_integrity, scope
from scripts.institutional_atlas_media import public_provenance
from scripts.document_atlas_media import document_provenance, EVIDENCE, document_notice

PREFIX = "/atlas/assets/images/media/"
HASH = re.compile(r"[0-9a-f]{64}")
GRACE = 30 * 86400


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def manifest(path):
    if not path.exists():
        return {}
    body = read(path)
    if body.get("schema_version") != 1 or not isinstance(body.get("entries"), dict):
        raise ValueError("Invalid media manifest")
    return body["entries"]


def secure_url(value, hosts):
    url = urlsplit(value)
    return url.scheme == "https" and url.netloc in hosts and not url.fragment


def asset_name(record):
    digest = record["sha256"]
    ext = record.get("extension", "webp")
    if not HASH.fullmatch(digest) or ext not in {"webp", "jpg", "png"} or record["path"] != PREFIX + digest + "." + ext:
        raise ValueError("Invalid media path")
    return digest + "." + ext


def validate(record, folder, *, decode=True):
    digest = record["sha256"]
    filename = asset_name(record)
    extension = record.get("extension", "webp")
    if record["license"] not in ALLOWED_LICENSES or not all(record.get(k) for k in ("author", "credit", "modifications", "license_url")):
        raise ValueError("Missing rights information")
    if record.get("provenance_kind") == "institutional_public":
        if not public_provenance(record):
            raise ValueError("Invalid institutional provenance")
    elif not secure_url(record["source_url"], {"commons.wikimedia.org"}) or not secure_url(record["original_url"], {"upload.wikimedia.org", "thumb.wikimedia.org"}):
        raise ValueError("Invalid media provenance")
    if record.get("rights_evidence") == EVIDENCE:
        from urllib.parse import unquote
        name = unquote(urlsplit(record["source_url"]).path.removeprefix("/wiki/File:")).replace("_"," ")
        if not document_provenance(name, record) or record.get("modifications") != document_notice(record.get("document_page")):
            raise ValueError("Invalid document provenance")
    if record["license"] in CANONICAL and record["license_url"] != CANONICAL[record["license"]]:
        raise ValueError("Invalid license link")
    if record["license"] == "Public Domain" and not (record["license_url"] == "https://creativecommons.org/publicdomain/mark/1.0/" or record["license_url"] == record["source_url"]):
        raise ValueError("Invalid public domain evidence")
    integrity = preserve_integrity(record["license"])
    if record.get("usage_scope", scope(record["license"])) != scope(record["license"]):
        raise ValueError("Invalid usage scope")
    if integrity and (digest != record.get("original_sha256") or record["modifications"] != "Original bytes preserved; no modification."):
        raise ValueError("Integrity-restricted asset changed")
    if not all(isinstance(record.get(k), int) and 0 < record[k] for k in ("width", "height")):
        raise ValueError("Invalid media dimensions")
    if record["width"] * record["height"] > 24_000_000 or (not integrity and max(record["width"], record["height"]) > MAX_EDGE):
        raise ValueError("Invalid media dimensions")
    path = folder / "assets/images/media" / filename
    if path.is_symlink() or not path.is_file() or not 0 < path.stat().st_size <= MAX_BYTES:
        raise ValueError("Missing or unsafe media file")
    payload = path.read_bytes()
    if len(payload) != record["bytes"] or hashlib.sha256(payload).hexdigest() != digest:
        raise ValueError("Media digest mismatch")
    if decode:
        validate_raster(payload, extension)
    return path


def promote(bundle, archive, *, now=None):
    now = int(time.time()) if now is None else now
    current = manifest(bundle / "media-manifest.json")
    prior = manifest(archive / "media-manifest.json")
    reviews = read(bundle / "rights-review.json")["entries"]
    if not current or not isinstance(reviews, dict) or not set(current) <= set(reviews):
        raise ValueError("Incomplete or empty acquisition")
    if prior and len(reviews) < len(prior) * .7:
        raise ValueError("Suspicious inventory shrinkage; preserve archive")
    selected = {}
    sources = {}
    for name, record in sorted(current.items()):
        review = reviews[name]
        checked = review.get("checked_at")
        if (review.get("status") != "staged" or not isinstance(checked, int)
                or not 0 <= now - checked <= GRACE
                or record.get("original_sha256") != review.get("sha256")
                or any(record.get(k) != review.get(k) for k in ("source_url", "original_url", "author", "license", "license_url", "credit"))
                or (record.get("provenance_kind") == "institutional_public" and any(record.get(k) != review.get(k) for k in ("rights_source_url", "rights_evidence", "provenance_kind")))
                or (record.get("rights_evidence") == EVIDENCE and any(record.get(k) != review.get(k) for k in ("rights_evidence","document_sha1","document_page","document_page_count","document_revision")))):
            raise ValueError("Inconsistent acquisition record: " + name)
        sources[name] = validate(record, bundle)
        selected[name] = {**record, "verified_at": checked}
    retained = []
    withdrawn = []
    for name, record in sorted(prior.items()):
        if name in selected:
            continue
        review = reviews.get(name, {})
        age = now - record.get("verified_at", 0)
        # Explicit rights rejection always wins over cached approval.
        # Unknown/failed acquisition is not proof that a previously licensed
        # image lost its rights, but retention is bounded.
        if review.get("status") == "rights_review" or not 0 <= age <= GRACE:
            withdrawn.append(name)
            continue
        sources[name] = validate(record, archive)
        selected[name] = record
        retained.append(name)
    assets = archive / "assets/images/media"
    assets.mkdir(parents=True, exist_ok=True)
    for name, record in selected.items():
        target = assets / asset_name(record)
        source = sources[name]
        if source != target:
            if target.exists():
                validate(record, archive, decode=False)
            else:
                shutil.copyfile(source, target)
    wanted = {asset_name(v) for v in selected.values()}
    # Delete only digests present in the previous authoritative manifest.
    obsolete = {asset_name(v) for v in prior.values()} - wanted
    for filename in obsolete:
        if not re.fullmatch(r"[0-9a-f]{64}\.(webp|jpg|png)", filename):
            raise ValueError("Invalid prior media path")
        (assets / filename).unlink(missing_ok=True)
    atomic_json(archive / "media-manifest.json", {"schema_version": 1, "policy": "webp-v1", "entries": selected})
    result = {"ready": len(selected), "unique_assets": len(wanted), "retained": retained, "withdrawn": withdrawn,
              "removed_assets": len(obsolete)}
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--archive", type=Path, required=True)
    args = parser.parse_args()
    promote(args.bundle, args.archive)


if __name__ == "__main__":
    main()
