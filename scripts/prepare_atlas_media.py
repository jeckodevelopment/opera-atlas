"""Prepare a reviewable, content-addressed media bundle; never deploy it."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import io
import json
from pathlib import Path
import re
import shutil
import tempfile
import warnings

from scripts.stage_atlas_media import ROOT, MAX_BYTES, stage
from scripts.refresh_composer_portraits import atomic_json
from scripts.atlas_media_policy import ALLOWED_LICENSES, preserve_integrity, scope
from scripts.institutional_atlas_media import acquire, public_provenance
from scripts.document_atlas_media import acquire_documents, document_provenance, EVIDENCE, document_notice

MAX_PIXELS = 24_000_000
MAX_EDGE = 1200
POLICY = "webp-v1"
HASH = re.compile(r"[0-9a-f]{64}")
FORMATS = {"jpg": "JPEG", "png": "PNG", "webp": "WEBP"}


def sha(payload):
    return hashlib.sha256(payload).hexdigest()


def validate_raster(payload, extension):
    from PIL import Image
    if extension not in FORMATS or not 0 < len(payload) <= MAX_BYTES:
        raise ValueError("invalid raster")
    try:
        _decode_raster(payload, extension)
    except Image.DecompressionBombError as exc:
        raise ValueError("raster exceeds decode limits") from exc


def _decode_raster(payload, extension):
    from PIL import Image
    with warnings.catch_warnings():
        warnings.simplefilter("error", Image.DecompressionBombWarning)
        with Image.open(io.BytesIO(payload)) as probe:
            if probe.format != FORMATS[extension] or not 0 < probe.width * probe.height <= MAX_PIXELS:
                raise ValueError("invalid raster format or dimensions")
            if getattr(probe, "n_frames", 1) != 1:
                raise ValueError("animated image not supported")
            probe.verify()
        with Image.open(io.BytesIO(payload)) as decoded:
            decoded.load()


def optimize(payload, extension):
    from PIL import Image, ImageOps
    validate_raster(payload, extension)
    with Image.open(io.BytesIO(payload)) as source:
        source.load()
        picture = ImageOps.exif_transpose(source)
        picture.thumbnail((MAX_EDGE, MAX_EDGE), Image.Resampling.LANCZOS)
        picture = picture.convert("RGBA" if "A" in picture.getbands() or "transparency" in picture.info else "RGB")
        output = io.BytesIO()
        picture.save(output, format="WEBP", quality=84, method=4)
        data = output.getvalue()
        if not 0 < len(data) <= MAX_BYTES:
            raise ValueError("invalid optimized size")
        return data, picture.width, picture.height


def bundle(cache, output, report):
    """Produce only verified licensed images, with provenance and change notices."""
    output.mkdir(parents=True, exist_ok=True)
    assets = output / "assets/images/media"
    assets.mkdir(parents=True, exist_ok=True)
    optimized = cache / POLICY
    optimized.mkdir(exist_ok=True)
    entries = {}
    rejected = {}
    for name, record in sorted(report["entries"].items()):
        if record.get("status") != "staged":
            continue
        try:
            digest, ext = record["sha256"], record["extension"]
            if not HASH.fullmatch(digest) or ext not in FORMATS:
                raise ValueError("invalid cache key")
            if record["license"] not in ALLOWED_LICENSES or not all(record.get(k) for k in ("source_url", "original_url", "author", "license_url", "credit")):
                raise ValueError("missing reuse rights")
            document = record.get("rights_evidence") == EVIDENCE
            if document and not document_provenance(name, record):
                raise ValueError("invalid document provenance")
            institutional = record.get("provenance_kind") == "institutional_public"
            if institutional and not public_provenance(record):
                raise ValueError("invalid institutional provenance")
            original = cache / f"{digest}.{ext}"
            if original.is_symlink() or original.stat().st_size > MAX_BYTES:
                raise ValueError("invalid cache file")
            payload = original.read_bytes()
            if sha(payload) != digest:
                raise ValueError("cache checksum mismatch")
            if preserve_integrity(record["license"]):
                from PIL import Image
                validate_raster(payload, ext)
                if record.get("rendition") != "original" or not record.get("original_url"):
                    raise ValueError("missing original provenance")
                with Image.open(io.BytesIO(payload)) as source:
                    width, height = source.size
                data, derivative, extension = payload, digest, ext
                previous = original
                modifications = "Original bytes preserved; no modification."
            else:
                index = optimized / f"{digest}.json"
                saved = json.loads(index.read_text()) if index.is_file() else {}
                derivative = saved.get("sha256", "")
                previous = optimized / f"{derivative}.webp"
                if (HASH.fullmatch(derivative) and previous.is_file() and not previous.is_symlink()
                        and previous.stat().st_size <= MAX_BYTES and sha(previous.read_bytes()) == derivative
                        and all(isinstance(saved.get(k), int) and 0 < saved[k] <= MAX_EDGE for k in ("width", "height"))):
                    data = previous.read_bytes()
                    width, height = saved["width"], saved["height"]
                else:
                    data, width, height = optimize(payload, ext)
                    derivative = sha(data)
                    previous = optimized / f"{derivative}.webp"
                    previous.write_bytes(data)
                    atomic_json(index, {"sha256": derivative, "width": width, "height": height})
                extension = "webp"
                modifications = "Commons rendition; EXIF orientation applied; resized if needed and encoded as WebP; metadata removed."
            if document:
                modifications = document_notice(record["document_page"])
            if institutional:
                modifications = modifications.replace("Commons rendition", "Institutional photograph")
            target = assets / f"{derivative}.{extension}"
            if not target.exists():
                shutil.copyfile(previous, target)
            entries[name] = {k: record[k] for k in ("source_url", "original_url", "author", "license", "license_url", "credit")}
            if document:
                entries[name].update({k:record[k] for k in ("rights_evidence","document_sha1","document_page","document_page_count","document_revision")})
            if record.get("rights_evidence") == "editorial_historical_pd":
                entries[name].update({k:record[k] for k in ("rights_evidence","rights_basis","source_sha1")})
            if institutional:
                entries[name].update({k:record[k] for k in ("provenance_kind","rights_source_url","rights_evidence")})
            entries[name].update(path=f"/atlas/assets/images/media/{derivative}.{extension}", sha256=derivative,
                                 original_sha256=digest, width=width, height=height, extension=extension,
                                 usage_scope=scope(record["license"]), bytes=len(data), modifications=modifications)
        except (OSError, ValueError, RuntimeError, KeyError, TypeError, Warning) as exc:
            rejected[name] = type(exc).__name__
    manifest = {"schema_version": 1, "policy": POLICY, "entries": entries}
    atomic_json(output / "media-manifest.json", manifest)
    counts = dict(Counter(v["status"] for v in report["entries"].values()))
    failures = Counter()
    for record in report["entries"].values():
        if record.get("status") != "unavailable":
            continue
        for item in record.get("attempts") or [record]:
            key = item.get("phase", "unknown") + ":" + str(item.get("http_status", item.get("reason", "unknown")))
            failures[key] += 1
    summary = {"failure_breakdown": dict(failures),
               "batch_requests": report.get("batch_requests", 0),
               "pause_reason": report.get("pause_reason", ""),
               "cooldown_until": report.get("cooldown_until", 0),
               "original_fallbacks": sum(v.get("status") == "staged" and v.get("rendition") == "original" for v in report["entries"].values()),
               "commons_candidates": sum(not k.startswith("external:") and not k.endswith(".pdf") for k in report["entries"]),
               "institutional_status": {r["id"]:r["status"] for r in report.get("institutional_review",{}).values()}, "attempted": report["attempted"],
               "status": counts, "ready": len(entries), "unique_assets": len({v["sha256"] for v in entries.values()}),
               "unique_bytes": sum(p.stat().st_size for p in assets.iterdir() if p.is_file()),
               "external_review": len(report["external_review"]), "decode_rejected": rejected}
    atomic_json(output / "acquisition-report.json", summary)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--limit", type=int, default=100)
    parser.add_argument("--max-seconds", type=int, default=900)
    args = parser.parse_args()
    if not 1 <= args.limit <= 1000 or not 1 <= args.max_seconds <= 1800:
        parser.error("invalid acquisition bounds")
    if args.output.exists():
        parser.error("output must be a fresh directory")
    report = stage(args.root, args.cache, args.limit, freshness_seconds=7*86400, max_seconds=args.max_seconds, validator=validate_raster)
    acquire(args.root, args.cache, report, validate_raster)
    acquire_documents(args.cache, report, validate_raster)
    summary = bundle(args.cache, args.output, report)
    atomic_json(args.output / "rights-review.json", report)
    print(json.dumps(summary, ensure_ascii=False, sort_keys=True))
    if not summary["ready"]:
        raise SystemExit("No verified media ready; inspect rights-review and acquisition report")


if __name__ == "__main__":
    main()
