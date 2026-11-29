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
    stage_historical(destination, registry)
    stage_institutional(destination, registry)
    (destination / "composer-local-media.json").write_text(json.dumps(registry, ensure_ascii=False), encoding="utf-8")


# Reviewed originals are delivered only to the site, never to the Git archive.
# EU anonymous-work public domain and LOC collection rights are distinct
# from the public archive's worldwide redistribution policy.
HISTORICAL = {
    "oa-c-000061": ("Ralph Benatzky (1884-1957).jpg", "https://upload.wikimedia.org/wikipedia/commons/f/fa/Ralph_Benatzky_%281884-1957%29.jpg", "Autore anonimo", "https://commons.wikimedia.org/wiki/File:Ralph_Benatzky_(1884-1957).jpg", "Public Domain (UE)", "Ralph Benatzky"),
    "oa-c-000067": ("Portrait of Samuel Barber LCCN2004662567.jpg", "https://upload.wikimedia.org/wikipedia/commons/6/61/Portrait_of_Samuel_Barber_LCCN2004662567.jpg", "Carl Van Vechten", "https://wwws.loc.gov/rr/print/res/079_vanv.html", "Public Domain (Library of Congress)", "Samuel Barber"),
}

def stage_historical(destination, registry, *, download=None):
    from scripts.stage_atlas_media import read_remote, raster_extension, MAX_BYTES
    from PIL import Image
    from io import BytesIO
    from urllib.parse import quote
    download = download or read_remote
    for cid, (filename, url, author, rights, license_name, name) in HISTORICAL.items():
        if cid in registry["portraits"]:
            continue
        try:
            payload, mime = download(url, {"upload.wikimedia.org"}, MAX_BYTES, {"image/jpeg"})
            ext = raster_extension(payload, mime)
            with Image.open(BytesIO(payload)) as image:
                width, height = image.size
                if width * height > 40_000_000:
                    raise ValueError("Oversized historical portrait")
                image.verify()
            digest = hashlib.sha256(payload).hexdigest()
            relative = f"assets/images/media/{digest}.{ext}"
            target = destination / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(payload)
            source = "https://commons.wikimedia.org/wiki/File:" + quote(filename.replace(" ", "_"))
            registry["portraits"][cid] = {
                "url": "/atlas/" + relative, "path": "/atlas/" + relative,
                "sha256": digest, "bytes": len(payload), "extension": ext,
                "width": width, "height": height, "author": author,
                "credit": author + " — " + ("Library of Congress / Wikimedia Commons" if cid.endswith("067") else "Wikimedia Commons"),
                "source_url": source, "original_url": url, "license": license_name,
                "license_url": rights, "media_kind": "portrait", "alt": "Ritratto di " + name,
                "modifications": "", "usage_scope": "site_only"
            }
        except (OSError, ValueError, RuntimeError) as exc:
            print(f"Historical portrait unavailable: {cid}: {type(exc).__name__}")


def stage_institutional(destination, registry, *, download=None):
    """Publish only the reviewed Quirinale original, never archive its bytes."""
    from scripts.institutional_atlas_media import QUIRINALE
    for pin in (QUIRINALE, SCIORTINO, ALOISI):
        stage_editorial_original(destination, registry, pin, download=download)


def stage_editorial_original(destination, registry, pin, *, download=None):
    from scripts.institutional_atlas_media import matches_pin
    from scripts.stage_atlas_media import read_remote, raster_extension, MAX_BYTES
    from PIL import Image
    from io import BytesIO
    from urllib.parse import urlsplit
    cid = pin["id"]
    record = json.loads((ROOT / pin["registry"]).read_text())[pin["collection"]].get(cid, {})
    if cid in registry["portraits"] or not matches_pin(record, pin) or record.get("preserve_integrity") is not True or not record.get("author") or not record.get("credit"):
        return
    try:
        payload, mime = (download or read_remote)(pin["url"], {urlsplit(pin["url"]).netloc}, MAX_BYTES, {"image/jpeg", "image/png", "image/webp"})
        ext = raster_extension(payload, mime)
        with Image.open(BytesIO(payload)) as image:
            width, height = image.size
            if width * height > 40_000_000:
                raise ValueError("Oversized institutional portrait")
            image.verify()
        digest = hashlib.sha256(payload).hexdigest()
        relative = f"assets/images/media/{digest}.{ext}"
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payload)
        registry["portraits"][cid] = {
            **record, "original_url": pin["url"], "url": "/atlas/" + relative,
            "path": "/atlas/" + relative, "sha256": digest, "bytes": len(payload),
            "extension": ext, "width": width, "height": height,
            "usage_scope": "site_only", "modifications": "",
        }
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"Institutional portrait unavailable: {cid}: {type(exc).__name__}")


# The artist's official media page expressly offers these photographs for press
# and media use; only the exact credited individual portrait is selected.
SCIORTINO = {
    "id": "oa-c-000058",
    "registry": "data/composer-editorial-images.json",
    "collection": "images",
    "url": "https://www.oraziosciortino.com/wp-content/uploads/2025/07/fotogallery-Orazio-Sciortino-3-scaled.jpg",
    "source_url": "https://www.oraziosciortino.com/media/",
    "license": "Press and media use",
    "license_url": "https://www.oraziosciortino.com/media/",
    "usage": "press_and_media_editorial",
    "mode": "site_only_original",
}


# GAI legal notice permits reproduction with original source and unchanged content.
ALOISI = {
    "id": "oa-c-000032",
    "registry": "data/composer-editorial-images.json",
    "collection": "images",
    "url": "https://www.giovaniartisti.it/sites/default/files/styles/artisti_full/public/artisti/aloisi-gaia/gaia-aloisi0.png?h=5871340f&itok=uJcpNeYj",
    "source_url": "https://www.giovaniartisti.it/artista/aloisi-gaia",
    "license": "GAI reproduction terms",
    "license_url": "https://www.giovaniartisti.it/note-legali",
    "usage": "gai_noncommercial_editorial",
    "mode": "site_only_original"
}
