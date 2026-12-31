"""Stage explicitly selected artwork for the noncommercial Atlas site only.

No third-party bytes are committed to the public media archive. Never grant
a new license by staging an image. Keep the entire image and its attribution.
"""
import hashlib
import io
import json
import re
import subprocess
from pathlib import Path
from urllib.parse import urlsplit
from concurrent.futures import ThreadPoolExecutor

from scripts.stage_atlas_media import MAX_BYTES, read_remote, raster_extension
from scripts.refresh_composer_portraits import atomic_json

ROOT = Path(__file__).resolve().parents[1]
MEDIA = re.compile(r"/atlas/assets/images/media/[0-9a-f]{64}\.webp")
TYPES = {"image/jpeg", "image/png", "image/webp"}


def approved_pins(root=ROOT):
    pins = json.loads((root / "data/site-work-artwork.json").read_text())
    if pins.get("schema_version") != 1:
        raise ValueError("Invalid site artwork pins")
    return pins["works"]


def exact(poster, pin, wid):
    return (poster.get("work_id") == pin.get("work_id") == wid
            and all(poster.get(k) == pin.get(k) and pin.get(k)
                    for k in ("image_url", "source_url", "kind", "credit", "alt"))
            and poster.get("license") == pin.get("license"))


def webp(payload, mime):
    from PIL import Image, ImageOps
    raster_extension(payload, mime)
    with Image.open(io.BytesIO(payload)) as image:
        if image.width * image.height > 40_000_000 or getattr(image, "n_frames", 1) != 1:
            raise ValueError("Unsupported artwork dimensions or animation")
        image.verify()
    with Image.open(io.BytesIO(payload)) as image:
        image = ImageOps.exif_transpose(image)
        image.thumbnail((1600, 1600), Image.Resampling.LANCZOS)
        image = image.convert("RGBA" if "A" in image.getbands() or "transparency" in image.info else "RGB")
        result = io.BytesIO()
        image.save(result, "WEBP", quality=88, method=6)
        data = result.getvalue()
    validate_webp(data)
    return data


def validate_webp(data):
    from PIL import Image
    if not 0 < len(data) <= MAX_BYTES:
        raise ValueError("Invalid WebP size")
    with Image.open(io.BytesIO(data)) as image:
        if image.format != "WEBP" or image.width * image.height > 40_000_000:
            raise ValueError("Invalid WebP artwork")
        image.verify()


def document_image(pin, download):
    import tempfile
    document = pin["site_document"]
    if pin["work_id"] != "oa-w-000154" or document["page"] != 73 or document["pages"] != 88:
        raise ValueError("Unreviewed document page")
    payload, mime = download(document["url"], {"upload.wikimedia.org"}, 20_000_000, {"application/pdf"})
    if mime != "application/pdf" or not payload.startswith(b"%PDF-"):
        raise ValueError("Invalid reviewed PDF")
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp) / "source.pdf"
        source.write_bytes(payload)
        info = subprocess.run(["pdfinfo", str(source)], check=True, capture_output=True, text=True, timeout=30)
        if not re.search(r"^Pages:\s+88\s*$", info.stdout, re.M):
            raise ValueError("Unexpected document page count")
        output = Path(tmp) / "cover"
        subprocess.run(["pdftoppm", "-f", "73", "-l", "73", "-scale-to", "1600",
                        "-singlefile", "-png", str(source), str(output)],
                       check=True, capture_output=True, timeout=60)
        return webp(output.with_suffix(".png").read_bytes(), "image/png")


def source_metadata(pin):
    if pin.get("site_document"):
        doc = pin["site_document"]
        return doc["url"], doc["source_url"], doc["credit"], doc["alt"], doc["license"], doc["license_url"]
    source = pin.get("original_source_url") or pin.get("ticketing_page_url") or pin.get("provenance_url") or pin["source_url"]
    return pin["image_url"], source, pin["credit"], pin["alt"], pin.get("license") or "Diritti dei rispettivi titolari; uso editoriale sul sito Atlas", pin.get("license_url") or source


def acquire(pin, download):
    if pin.get("local_asset"):
        path = Path(pin["local_asset"])
        if (path.parent != Path("data/editorial-media/reviewed") or path.is_symlink()
                or not re.fullmatch(r"[a-z0-9-]+\.jpg", path.name)):
            raise ValueError("Invalid reviewed local artwork path")
        payload = (ROOT / path).read_bytes()
        if hashlib.sha256(payload).hexdigest() != pin["local_sha256"]:
            raise ValueError("Reviewed local artwork checksum mismatch")
        return webp(payload, "image/jpeg")
    if pin.get("site_document"):
        return document_image(pin, download)
    url = pin["image_url"]
    parsed = urlsplit(url)
    hosts = {parsed.netloc}
    if parsed.hostname == "commons.wikimedia.org":
        hosts.update({"upload.wikimedia.org", "thumb.wikimedia.org"})
    payload, mime = download(url, hosts, MAX_BYTES, TYPES)
    # This exact municipal image appends two CRLF pairs after JPEG EOI.
    # Preserve strict raster validation for every other source.
    if (url == "https://www.comune.luni.sp.it/it-it/immagine/img-129050-O-28-1312-0-0-31cc029ce22514f53270467144444f02"
            and mime == "image/jpeg" and payload.endswith(bytes.fromhex("ffd90d0a0d0a"))):
        payload = payload[:-4]
    return webp(payload, mime)


def restore(folder, sftp, remote, registry, pins, posters):
    """Recover exact earlier site-only copies, verified against release manifest."""
    import posixpath
    from scripts.incremental_atlas_sftp import MANIFEST, MAX_MANIFEST, load_manifest, regular, remote_path
    previous = load_manifest(sftp, remote, MANIFEST) or {}
    name = "media-local-resolutions.json"
    location = posixpath.join(remote, name)
    info = regular(sftp, location)
    if name not in previous or info is None or info.st_size > MAX_MANIFEST:
        return
    with sftp.open(location, "rb") as handle:
        raw = handle.read(MAX_MANIFEST + 1)
    if hashlib.sha256(raw).hexdigest() != previous[name]:
        return
    old = json.loads(raw).get("works", {})
    for wid, pin in pins.items():
        if wid in registry["works"] or not exact(posters.get(wid, {}), pin, wid):
            continue
        record = old.get(wid, {})
        path = record.get("path", "")
        original, source, credit, alt, license_name, license_url = source_metadata(pin)
        if (record.get("work_id") != wid or record.get("original_url") != original
                or record.get("source_url") != source
                or record.get("credit") != credit or record.get("usage_scope") != "site_only"
                or not MEDIA.fullmatch(path)):
            continue
        relative = path.removeprefix("/atlas/")
        checksum = Path(relative).stem
        if previous.get(relative) != checksum:
            continue
        source = remote_path(sftp, remote, relative)
        info = regular(sftp, source) if source else None
        if info is None or not 0 < info.st_size <= MAX_BYTES:
            continue
        with sftp.open(source, "rb") as handle:
            data = handle.read(MAX_BYTES + 1)
        if hashlib.sha256(data).hexdigest() != checksum:
            continue
        validate_webp(data)
        install(folder, registry, wid, pin, data)


def install(folder, registry, wid, pin, data):
    digest = hashlib.sha256(data).hexdigest()
    relative = f"assets/images/media/{digest}.webp"
    target = folder / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    original, source, credit, alt, license_name, license_url = source_metadata(pin)
    record = {
        "work_id": wid, "path": "/atlas/" + relative, "original_url": original,
        "source_url": source, "credit": credit, "alt": alt, "kind": pin["kind"],
        "license": license_name, "license_url": license_url, "usage_scope": "site_only",
        "modifications": "Conversione WebP e ridimensionamento proporzionale; nessun ritaglio.",
    }
    registry["works"][wid] = record
    # Exact staged work identity is available to the opera.plus editorial module.
    registry["external"][pin["image_url"]] = record


def stage(folder, sftp, remote, *, root=ROOT, download=read_remote):
    path = folder / "media-local-resolutions.json"
    registry = json.loads(path.read_text())
    feed = json.loads((root / "public/catalog/work-posters.json").read_text())
    posters = feed["works"]
    pins = approved_pins(root)
    restore(folder, sftp, remote, registry, pins, posters)
    def one(item):
        wid, pin = item
        if not exact(posters.get(wid, {}), pin, wid):
            # A newly reviewed archive original may supersede this pin.
            if wid in registry["works"]:
                return wid, None, None
            return wid, None, "canonical source changed"
        if wid in registry["works"] and MEDIA.fullmatch(registry["works"][wid].get("path", "")):
            return wid, None, None
        try:
            return wid, acquire(pin, download), None
        except (OSError, ValueError, RuntimeError, Warning, subprocess.SubprocessError) as exc:
            return wid, None, f"{type(exc).__name__}: {str(exc)[:160]}"
    errors = {}
    with ThreadPoolExecutor(max_workers=4) as pool:
        for wid, data, error in pool.map(one, pins.items()):
            if error:
                errors[wid] = error
            elif data is not None:
                install(folder, registry, wid, pins[wid], data)
                print("Local WebP artwork staged:", wid, flush=True)
    from scripts.pending_work_profiles import artwork_pending_ids, reviewed_unillustrated_ids
    pending = artwork_pending_ids(root, feed)
    unillustrated = reviewed_unillustrated_ids(root, feed)
    # A deliberately unillustrated work must never retain an old local binding.
    for wid in pending | unillustrated:
        registry["works"].pop(wid, None)
    expected = set(posters) | (set(feed.get("missing_work_ids", [])) - pending)
    ready = set()
    for wid, record in registry["works"].items():
        local = record.get("path", "")
        if MEDIA.fullmatch(local):
            data = (folder / local.removeprefix("/atlas/")).read_bytes()
            if hashlib.sha256(data).hexdigest() != Path(local).stem:
                raise ValueError("Artwork checksum mismatch: " + wid)
            validate_webp(data)
            ready.add(wid)
    missing = sorted(expected - ready - unillustrated)
    registry["work_coverage"] = {"pending_artwork_ids": sorted(pending), "reviewed_unillustrated_ids": sorted(unillustrated), "total": len(expected), "local_webp": len(expected & ready),
                                 "missing_work_ids": missing, "errors": errors}
    atomic_json(path, registry)
    print("Local work WebP coverage:", json.dumps(registry["work_coverage"], ensure_ascii=False), flush=True)
    if missing:
        raise RuntimeError("Incomplete local artwork; release stopped before upload: " + ", ".join(missing))
    return registry
