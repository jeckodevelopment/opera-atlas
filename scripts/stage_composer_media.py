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
    """Stage exact selected editorial originals; never archive their bytes."""
    for pin in (SOLLIMA_ALTERNATIVE, SCIORTINO, ALOISI, *RESIDUAL_EDITORIAL):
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
        print(f"Institutional portrait unavailable: {cid}: {type(exc).__name__}: {str(exc)[:160]}")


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


# Explicit editorial selection for the noncommercial Atlas site, not a grant
# of reuse rights. Preserve originals and source attribution; no public Git copies.
RESIDUAL_EDITORIAL = [
    {
        "id": "oa-c-000002",
        "registry": "data/composer-editorial-images.json",
        "collection": "images",
        "url": "https://levivier.ca/sites/default/files/styles/mt_member_photo/public/fiches-individuelles/Alessandro%20Solbiati.jpg.webp?itok=sA4aMc_A",
        "source_url": "https://levivier.ca/en/artists/alessandro-solbiati",
        "license": "External editorial photograph — reuse rights not established",
        "license_url": "https://levivier.ca/en/artists/alessandro-solbiati",
        "usage": "public_source_editorial_link",
        "mode": "site_only_original"
    },
    {
        "id": "oa-c-000012",
        "registry": "data/composer-editorial-images.json",
        "collection": "images",
        "url": "https://images.rockol.it/jmc7MmYUoenwfYwoWFXuaGaMyFE%3D/1200x675/smart/rockol-img/img/foto/upload/carlo-galante.jpg",
        "source_url": "https://www.rockol.it/news-736812/il-disco-del-giorno-carlo-galante-yeliel",
        "license": "External editorial photograph — reuse rights not established",
        "license_url": "https://www.rockol.it/news-736812/il-disco-del-giorno-carlo-galante-yeliel",
        "usage": "public_source_editorial_link",
        "mode": "site_only_original"
    },
    {
        "id": "oa-c-000016",
        "registry": "data/composer-editorial-images.json",
        "collection": "images",
        "url": "https://immagini.unionesarda.it/version/c%3AZDhmNzY0ODctMTg0MS00%3AMTkzOWEyZTAtY2I4OC00/image.webp?f=3%3A2&q=0.75&w=3840",
        "source_url": "https://www.unionesarda.it/cultura/creuza-de-ma-chiude-la-sua-19-edizione-a-cagliari-due-giorni-di-cinema-muto-e-musica-dal-vivo-f1duczxa",
        "license": "Press material (editorial source)",
        "license_url": "https://www.unionesarda.it/cultura/creuza-de-ma-chiude-la-sua-19-edizione-a-cagliari-due-giorni-di-cinema-muto-e-musica-dal-vivo-f1duczxa",
        "usage": "furlati_press_material_editorial",
        "mode": "site_only_original"
    },
    {
        "id": "oa-c-000018",
        "registry": "data/composer-editorial-images.json",
        "collection": "images",
        "url": "https://www.teatrolafenice.it/wp-content/uploads/2026/05/IMG_8887-scaled.jpg",
        "source_url": "https://www.teatrolafenice.it/event/premio-una-vita-nella-musica-2026/",
        "license": "Press material (editorial source)",
        "license_url": "https://www.teatrolafenice.it/en/press-lafenice/",
        "usage": "fenice_press_material_editorial",
        "mode": "site_only_original"
    },
    {
        "id": "oa-c-000019",
        "registry": "data/composer-editorial-images.json",
        "collection": "images",
        "url": "https://kirart.org/wp-content/uploads/2018/02/GALLERY1-683x1024.jpg",
        "source_url": "https://kirart.org/team/diana-buscemi/",
        "license": "External editorial photograph — reuse rights not established",
        "license_url": "https://kirart.org/team/diana-buscemi/",
        "usage": "public_source_editorial_link",
        "mode": "site_only_original"
    },
    {
        "id": "oa-c-000026",
        "registry": "data/composer-editorial-images.json",
        "collection": "images",
        "url": "https://www.impuls.cc/fileadmin/user_upload/Filidei__c__Ricordi__Harald_Hoffmann.jpg",
        "source_url": "https://www.impuls.cc/archive-since-2022/academy-2025/coaches/filidei",
        "license": "Editorial photograph — reuse rights not established",
        "license_url": "https://www.impuls.cc/archive-since-2022/academy-2025/coaches/filidei",
        "usage": "noncommercial_editorial_selection",
        "mode": "site_only_original"
    },
    {
        "id": "oa-c-000057",
        "registry": "data/composer-editorial-images.json",
        "collection": "images",
        "url": "https://finnegans.it/wp-content/uploads/2021/06/thumbnail-1.jpg",
        "source_url": "https://finnegans.it/veneto-contemporanea-unesposizione-di-suoni-e-linguaggi-testo-di-arianna-niero/",
        "license": "External editorial photograph — reuse rights not established",
        "license_url": "https://finnegans.it/veneto-contemporanea-unesposizione-di-suoni-e-linguaggi-testo-di-arianna-niero/",
        "usage": "public_source_editorial_link",
        "mode": "site_only_original"
    }
]

SOLLIMA_ALTERNATIVE = {
    "id": "oa-c-000038",
    "registry": "data/composer-editorial-images.json",
    "collection": "images",
    "url": "https://assets.culturabologna.it/0c669fc8-9bf5-43c3-880a-bd5eccab19bd-26mar21-sollima-giovanni-shobha-copyright.jpg/658e92357ddaf83a37526e47323880e7e339b4c0.jpg",
    "source_url": "https://www.archiginnasio.it/lang/en/objects/giovanni-sollima-26mar2021",
    "license": "Editorial photograph — reuse rights not established",
    "license_url": "https://www.archiginnasio.it/lang/en/objects/giovanni-sollima-26mar2021",
    "usage": "noncommercial_editorial_selection",
    "mode": "site_only_original"
}
