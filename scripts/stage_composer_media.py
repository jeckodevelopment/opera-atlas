"""Stage only reviewed content-addressed composer images from the local archive."""
import hashlib
import json
import os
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
        # New reviewed assets may live in the validated Atlas media archive.
        if not source.exists() and os.environ.get("ATLAS_MEDIA_ARCHIVE"):
            source = Path(os.environ["ATLAS_MEDIA_ARCHIVE"]) / relative
        if not source.is_file() or source.is_symlink() or any(p.is_symlink() for p in source.parents):
            raise ValueError("Missing or unsafe reviewed composer image")
        if hashlib.sha256(source.read_bytes()).hexdigest() != Path(relative).stem:
            raise ValueError("Composer media checksum mismatch")
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
    stage_local_pergolesi(destination, registry)
    stage_historical(destination, registry)
    stage_institutional(destination, registry)
    stage_piscitello_cover(destination, registry)
    stage_damico_portrait(destination, registry)
    for cid, record in REVIEWED_PROFILE_MEDIA.items():
        stage_reviewed_profile_media(destination, registry, cid, record)
    (destination / "composer-local-media.json").write_text(json.dumps(registry, ensure_ascii=False), encoding="utf-8")



DAMICO_PORTRAIT = "http://www.matteodamico.it/Img/matteo04.jpg"
DAMICO_PORTRAIT_SHA256 = "e13fb02a01ae1352c7f56ee916d9d3e1a89a58aa6086bcbd6881a1f180a1f83a"
DAMICO_PORTRAIT_PROVENANCE = (
    "https://github.com/jeckodevelopment/opera-atlas/blob/main/docs/MATTEO_DAMICO_PORTRAIT.md"
)


def download_damico_portrait():
    """Fetch only the pinned public file; never follow redirects from the HTTP host."""
    from urllib.request import HTTPRedirectHandler, Request, build_opener

    class NoRedirect(HTTPRedirectHandler):
        def redirect_request(self, *args, **kwargs):
            return None

    request = Request(DAMICO_PORTRAIT, headers={"User-Agent": "OperaAtlas/1.0"})
    with build_opener(NoRedirect()).open(request, timeout=15) as response:
        if response.headers.get_content_type() != "image/jpeg":
            raise ValueError("Unexpected Matteo D’Amico portrait MIME")
        return response.read(500_001)


def stage_damico_portrait(destination, registry, *, download=None):
    """Stage an exact, editor-selected photo on Atlas only."""
    from scripts.prepare_atlas_media import optimize

    cid = "oa-c-000081"
    if cid in registry["portraits"]:
        return
    original = (download or download_damico_portrait)()
    if len(original) > 500_000 or hashlib.sha256(original).hexdigest() != DAMICO_PORTRAIT_SHA256:
        raise ValueError("Matteo D’Amico portrait checksum mismatch")
    payload, width, height = optimize(original, "jpg")
    checksum = hashlib.sha256(payload).hexdigest()
    relative = f"assets/images/media/{checksum}.webp"
    target = destination / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(payload)
    path = "/atlas/" + relative
    registry["portraits"][cid] = {
        "url": path, "path": path, "sha256": checksum, "bytes": len(payload),
        "width": width, "height": height, "extension": "webp", "media_kind": "portrait",
        "usage_scope": "site_only", "original_url": DAMICO_PORTRAIT,
        "original_sha256": DAMICO_PORTRAIT_SHA256, "source_url": DAMICO_PORTRAIT_PROVENANCE,
        "author": "Fotografo non indicato dalla fonte",
        "credit": "Sito ufficiale di Matteo D’Amico — fotografo non indicato.",
        "license": "Uso editoriale su Opera+ Atlas; nessuna licenza aperta dichiarata",
        "license_url": DAMICO_PORTRAIT_PROVENANCE, "alt": "Ritratto di Matteo D’Amico",
        "modifications": "Ridimensionamento senza ritaglio e conversione WebP.",
    }



# Only individually reviewed and checksum-pinned assets reach these profiles.
# They are staged on Atlas, not exported as generally reusable portraits.
REVIEWED_PROFILE_MEDIA = {
    # No reliable likeness of Cavalli is known; this is a document, not a portrait.
    "oa-c-000082": {
        "original_url": (
            "https://upload.wikimedia.org/wikipedia/commons/8/8a/"
            "Cavalli_-_Egisto_-_title_page_of_the_libretto%2C_Venice_1643.jpg"
        ),
        "original_sha256": "92deab6156399452c89dceb730a6474a2899f1ac711393267bbc9e9955a7f6de",
        "source_url": (
            "https://commons.wikimedia.org/wiki/"
            "File:Cavalli_-_Egisto_-_title_page_of_the_libretto,_Venice_1643.jpg"
        ),
        "license_url": "https://creativecommons.org/publicdomain/mark/1.0/",
        "license": "Pubblico dominio",
        "author": "Giovanni Faustini, librettista",
        "credit": "Library of Congress, Music Division, Albert Schatz Collection (musschatz.19860)",
        "alt": "Frontespizio del libretto dell’Egisto, opera di Francesco Cavalli, Venezia 1643",
        "media_kind": "archival_document",
    },
    "oa-c-000083": {
        "original_url": (
            "https://www.ufficiostampa.provincia.tn.it/var/002/storage/images/media/"
            "immagini-comunicati-stampa/luciano-chailly-archivio-provinciale-di-trento-image/"
            "3717313-1-ita-IT/Luciano-Chailly-Archivio-provinciale-di-Trento_imagefullwide.jpg"
        ),
        "original_sha256": "fe4c6918d652a39b26c02b9cac7e785c6dbf518cc17f98230f710c07d1c294f3",
        "source_url": (
            "https://www.ufficiostampa.provincia.tn.it/Comunicati/"
            "Il-respiro-della-musica-l-opera-di-Luciano-Chailly-attraverso-il-suo-archivio"
        ),
        "license_url": "https://www.provincia.tn.it/Informative/Note-legali-e-crediti",
        "license": "Uso editoriale su Opera+ Atlas; nessuna licenza dichiarata per la singola foto",
        "author": "Fotografo non indicato dalla fonte",
        "credit": "Foto Archivio provinciale di Trento, Ufficio Stampa della Provincia autonoma di Trento",
        "alt": "Luciano Chailly in una foto dell’Archivio provinciale di Trento",
        "media_kind": "portrait",
    },
}


def stage_reviewed_profile_media(destination, registry, cid, record, *, download=None):
    """Build local WebP from an exact reviewed public HTTPS source."""
    from urllib.parse import urlsplit
    from scripts.stage_atlas_media import MAX_BYTES, raster_extension, read_remote
    from scripts.prepare_atlas_media import optimize

    if cid in registry["portraits"]:
        return
    url = record["original_url"]
    target_url = urlsplit(url)
    if (target_url.scheme != "https" or not target_url.hostname
            or target_url.port or target_url.username or target_url.password):
        raise ValueError("Invalid reviewed profile media URL")
    data, mime = (download or read_remote)(url, {target_url.hostname}, MAX_BYTES,
                                          {"image/jpeg", "image/png", "image/webp"})
    if hashlib.sha256(data).hexdigest() != record["original_sha256"]:
        raise ValueError("Reviewed profile media checksum mismatch")
    payload, width, height = optimize(data, raster_extension(data, mime))
    checksum = hashlib.sha256(payload).hexdigest()
    relative = f"assets/images/media/{checksum}.webp"
    target = destination / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(payload)
    path = "/atlas/" + relative
    registry["portraits"][cid] = {
        **record, "url": path, "path": path, "sha256": checksum, "bytes": len(payload),
        "width": width, "height": height, "extension": "webp", "usage_scope": "site_only",
        "modifications": "Ridimensionamento senza ritaglio e conversione WebP.",
    }


# The exact editorial cover approved on 29 November 2026. It is not a portrait.
PISCITELLO_COVER = "data/editorial-media/piscitello-copertina-editoriale.webp"
PISCITELLO_SHA256 = "199e17275618845b07795ae7fbccb6585d14c714e8a0c5163bbf36304ae6e358"


def stage_piscitello_cover(destination, registry):
    from PIL import Image
    source = ROOT / PISCITELLO_COVER
    if not source.is_file() or source.is_symlink():
        raise ValueError("Approved Piscitello editorial cover is missing")
    payload = source.read_bytes()
    if hashlib.sha256(payload).hexdigest() != PISCITELLO_SHA256:
        raise ValueError("Piscitello cover checksum mismatch")
    with Image.open(source) as img:
        if img.format != "WEBP" or img.size != (960, 1200):
            raise ValueError("Unexpected Piscitello cover format")
        img.verify()
    cid = "oa-c-000053"
    if cid in registry["portraits"]:
        return
    relative = "assets/images/media/" + PISCITELLO_SHA256 + ".webp"
    target = destination / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(payload)
    path = "/atlas/" + relative
    registry["portraits"][cid] = {
        "url": path, "path": path, "sha256": PISCITELLO_SHA256,
        "bytes": len(payload), "width": 960, "height": 1200, "extension": "webp",
        "media_kind": "editorial_cover", "usage_scope": "site_only",
        "author": "Opera+ Atlas / ChatGPT",
        "credit": "Opera+ Atlas — illustrazione editoriale originale realizzata con ChatGPT",
        "source_url": "https://github.com/jeckodevelopment/opera-atlas/blob/main/data/editorial-media/piscitello-copertina-editoriale.webp",
        "license": "Copertina editoriale originale approvata per Opera+ Atlas",
        "license_url": "https://github.com/jeckodevelopment/opera-atlas/blob/main/data/editorial-media/README.md",
        "alt": "Copertina editoriale per Massimiliano Piscitello: bosco stilizzato e pentagramma. Ritratto non disponibile.",
    }


# Reviewed originals are delivered only to the site, never to the Git archive.
# EU anonymous-work public domain and LOC collection rights are distinct
# from the public archive's worldwide redistribution policy.
HISTORICAL = {
    "oa-c-000061": ("Ralph Benatzky (1884-1957).jpg", "https://upload.wikimedia.org/wikipedia/commons/f/fa/Ralph_Benatzky_%281884-1957%29.jpg", "Autore anonimo", "https://commons.wikimedia.org/wiki/File:Ralph_Benatzky_(1884-1957).jpg", "Public Domain (UE)", "Ralph Benatzky"),
    "oa-c-000067": ("Portrait of Samuel Barber LCCN2004662567.jpg", "https://upload.wikimedia.org/wikipedia/commons/6/61/Portrait_of_Samuel_Barber_LCCN2004662567.jpg", "Carl Van Vechten", "https://wwws.loc.gov/rr/print/res/079_vanv.html", "Public Domain (Library of Congress)", "Samuel Barber"),
}

def stage_local_pergolesi(destination, registry):
    cid = "oa-c-000084"
    record = json.loads((ROOT / "data/composer-portraits.json").read_text())["portraits"][cid]
    data = (ROOT / "data/editorial-media/reviewed/giovanni-battista-pergolesi.jpg").read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if digest != "c188749975a1bbfaa148e92bd00f0f7622503e161839ab3e863047c930be9acc" or not data.startswith(b"\xff\xd8\xff"):
        raise ValueError("Invalid reviewed Pergolesi portrait")
    relative = "assets/images/media/" + digest + ".jpg"
    target = destination / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    registry["portraits"][cid] = {**record, "path": "/atlas/" + relative,
        "url": "/atlas/" + relative, "sha256": digest, "bytes": len(data),
        "extension": "jpg", "width": 960, "height": 1233,
        "usage_scope": "site_only", "modifications": "Risoluzione ridotta dalla fonte."}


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
    for pin in (SOLLIMA_ALTERNATIVE, SCIORTINO, ALOISI, BALDUCCI, DAL_BIANCO_PRESS, *RESIDUAL_EDITORIAL):
        stage_editorial_original(destination, registry, pin, download=download)
    stage_dal_bianco(destination, registry, download=download)
    stage_guerrera(destination, registry, download=download)


def restore_published_editorial(destination, sftp, remote):
    """Retain an exact previously published original when its source is temporarily unavailable.

    Only the last committed release, current exact editorial pin and verified bytes
    are accepted. No archive export, no new permission and no changed source fallback.
    """
    from scripts.incremental_atlas_sftp import MANIFEST, load_manifest, remote_path, regular, digest, MAX_MANIFEST
    from scripts.institutional_atlas_media import matches_pin
    from scripts.stage_atlas_media import MAX_BYTES
    from scripts.refresh_composer_portraits import atomic_json
    import posixpath

    path = destination / "composer-local-media.json"
    registry = json.loads(path.read_text())
    published = load_manifest(sftp, remote, MANIFEST) or {}
    name = "composer-local-media.json"
    old_path = posixpath.join(remote, name)
    info = regular(sftp, old_path)
    if name not in published or info is None or info.st_size > MAX_MANIFEST:
        return
    with sftp.open(old_path, "rb") as handle:
        raw = handle.read(MAX_MANIFEST + 1)
    if len(raw) > MAX_MANIFEST or digest(raw) != published[name]:
        return
    previous = json.loads(raw)
    if previous.get("schema_version") != 1 or not isinstance(previous.get("portraits"), dict):
        return
    for pin in (SOLLIMA_ALTERNATIVE, SCIORTINO, ALOISI, BALDUCCI, DAL_BIANCO_PRESS, *RESIDUAL_EDITORIAL):
        cid = pin["id"]
        if cid in registry["portraits"]:
            continue
        record = json.loads((ROOT / pin["registry"]).read_text())[pin["collection"]].get(cid, {})
        old = previous["portraits"].get(cid, {})
        if not matches_pin(record, pin) or record.get("preserve_integrity") is not True or not record.get("author") or not record.get("credit"):
            continue
        if not isinstance(old, dict) or old.get("usage_scope") != "site_only" or old.get("modifications") != "":
            continue
        if old.get("original_url") != record.get("url") or any(old.get(k) != v for k, v in record.items() if k != "url"):
            continue
        relative = str(old.get("url", "")).removeprefix("/atlas/")
        if not re.fullmatch(r"assets/images/media/[0-9a-f]{64}\.(jpg|png|webp)", relative):
            continue
        checksum = Path(relative).stem
        if old.get("path") != "/atlas/" + relative or old.get("sha256") != checksum or published.get(relative) != checksum:
            continue
        source = remote_path(sftp, remote, relative)
        info = regular(sftp, source) if source else None
        if info is None or not 0 < info.st_size <= MAX_BYTES or old.get("bytes") != info.st_size:
            continue
        with sftp.open(source, "rb") as handle:
            payload = handle.read(MAX_BYTES + 1)
        if len(payload) != info.st_size or digest(payload) != checksum:
            continue
        mime = {".jpg":"image/jpeg", ".png":"image/png", ".webp":"image/webp"}[Path(relative).suffix]
        stage_selected_record(destination, registry, cid, record, download=lambda *_: (payload, mime))
        if cid in registry["portraits"]:
            print(f"Previously published composer photo retained: {cid}")
    atomic_json(path, registry)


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
    stage_selected_record(destination, registry, cid, record, download=download)


def stage_selected_record(destination, registry, cid, record, *, download=None):
    from scripts.stage_atlas_media import read_remote, raster_extension, MAX_BYTES
    from PIL import Image
    from io import BytesIO
    from urllib.parse import urlsplit
    url = record["url"]
    try:
        payload, mime = (download or read_remote)(url, {urlsplit(url).netloc}, MAX_BYTES, {"image/jpeg", "image/png", "image/webp"})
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
            **record, "original_url": url, "url": "/atlas/" + relative,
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
        "id": "oa-c-000072",
        "registry": "data/composer-editorial-images.json",
        "collection": "images",
        "url": "https://www.teatroallascala.org/static/upload/sil/silvia-colasanti.jpg",
        "source_url": "https://www.teatroallascala.org/it/media/la-scala-rivista-del-teatro/poesia-contro-il-potere-anna-a-intervista-silvia-colasanti.html",
        "license": "Scala non-commercial education and editorial research terms",
        "license_url": "https://www.teatroallascala.org/en/media/disclaimer.html",
        "usage": "scala_noncommercial_editorial",
        "mode": "site_only_original"
    },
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

# Exact official source authorizes non-commercial public-interest reproduction with source and integrity.
from scripts.institutional_atlas_media import QUIRINALE as SOLLIMA_ALTERNATIVE


# Seven Press labels the photograph with the composer's exact name.
# Resolve only a uniquely named image from this particular editorial article.
DAL_BIANCO_PRESS = {
    "id": "oa-c-000008",
    "registry": "data/composer-editorial-images.json",
    "collection": "images",
    "url": "https://www.mentelocale.it/repository/contenuti/horizontal/148896.jpg?v=1795793435",
    "source_url": "https://www.mentelocale.it/genova/148896-impressioni-sonore-dei-compositori-francesi-concerto-di-arturo-dal-bianco.htm",
    "license": "Editorial photograph — reuse rights not established",
    "license_url": "https://www.mentelocale.it/genova/148896-impressioni-sonore-dei-compositori-francesi-concerto-di-arturo-dal-bianco.htm",
    "usage": "noncommercial_editorial_selection",
    "mode": "site_only_original"
}

DAL_BIANCO_SOURCE = "https://www.sevenpress.com/genova-operaland-fest-al-museo-con-lorient-a-la-francaise-impressioni-sonore-dei-compositori-francesi/2026/11/27/554451/"


def dal_bianco_image(html):
    from html.parser import HTMLParser
    from urllib.parse import urljoin, urlsplit

    class NamedImage(HTMLParser):
        def __init__(self):
            super().__init__()
            self.matches = set()
            self.figure = None
            self.caption = None

        def handle_starttag(self, tag, attrs):
            a = dict(attrs)
            if tag == "figure":
                self.figure = set()
            elif tag == "figcaption" and self.figure is not None:
                self.caption = []
            elif tag == "img":
                raw = a.get("data-src") or a.get("src") or ""
                url = urljoin(DAL_BIANCO_SOURCE, raw)
                p = urlsplit(url)
                if p.scheme != "https" or p.netloc != "www.sevenpress.com" or not p.path.startswith("/wp-content/uploads/") or p.fragment:
                    return
                if self.figure is not None:
                    self.figure.add(url)
                if " ".join(a.get("alt", "").split()).casefold() == "arturo dal bianco":
                    self.matches.add(url)

        def handle_data(self, data):
            if self.caption is not None:
                self.caption.append(data)

        def handle_endtag(self, tag):
            if tag == "figcaption" and self.caption is not None:
                if " ".join("".join(self.caption).split()).casefold() == "arturo dal bianco" and len(self.figure or ()) == 1:
                    self.matches.update(self.figure)
                self.caption = None
            elif tag == "figure":
                self.figure = None
                self.caption = None

    parser = NamedImage()
    parser.feed(html)
    if len(parser.matches) != 1:
        raise ValueError("No unique captioned Arturo Dal Bianco image")
    return next(iter(parser.matches))


def stage_dal_bianco(destination, registry, *, download=None):
    from scripts.stage_atlas_media import read_remote
    cid = "oa-c-000008"
    if cid in registry["portraits"]:
        return
    try:
        payload, _ = (download or read_remote)(DAL_BIANCO_SOURCE, {"www.sevenpress.com"}, 4_000_000, {"text/html"})
        url = dal_bianco_image(payload.decode("utf-8", errors="replace"))
        record = {"name": "Arturo Dal Bianco", "url": url, "source_url": DAL_BIANCO_SOURCE,
                  "author": "Fotografo non indicato", "credit": "Seven Press / OperaLand — fotografo non indicato",
                  "license": "Editorial photograph — reuse rights not established", "license_url": DAL_BIANCO_SOURCE,
                  "media_kind": "portrait", "alt": "Ritratto di Arturo Dal Bianco", "preserve_integrity": True}
        stage_selected_record(destination, registry, cid, record, download=download)
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"Dal Bianco portrait unavailable: {type(exc).__name__}: {str(exc)[:160]}")



# Exact dated article with a caption naming both performers. Never use unrelated
# featured images or search by name (the pianist has a similarly named colleague).
GUERRERA_SOURCE = "https://gottoweb.wordpress.com/2013/03/19/associazione-musicale-mandanici-1a-stagione-concertistica-citta-di-barcellona-p-g-in-scena-il-duo-beltrametti-poggi/"
GUERRERA_CAPTION = "giuseppe guerrera e lia santamaria nel precedente concerto della 1ª stagione concertistica, 23 febbraio 2013."
GUERRERA_HOSTS = {"gottoweb.files.wordpress.com", "gottoweb.wordpress.com"}

def guerrera_image(html):
    from html.parser import HTMLParser
    from urllib.parse import urljoin, urlsplit

    class CaptionedImage(HTMLParser):
        def __init__(self):
            super().__init__()
            self.blocks = []
            self.matches = set()

        def handle_starttag(self, tag, attrs):
            attrs = dict(attrs)
            classes = attrs.get("class", "").split()
            if tag == "figure" or (tag == "div" and "wp-caption" in classes):
                self.blocks.append({"tag": tag, "depth": 1, "images": set(), "caption": [], "reading": None})
                return
            if not self.blocks:
                return
            b = self.blocks[-1]
            if tag == b["tag"]:
                b["depth"] += 1
            if tag == "figcaption" or (tag == "p" and "wp-caption-text" in classes):
                b["reading"] = tag
            if tag == "img":
                url = urljoin(GUERRERA_SOURCE, attrs.get("data-src") or attrs.get("src") or "")
                p = urlsplit(url)
                if (p.scheme == "https" and p.netloc in GUERRERA_HOSTS
                        and re.fullmatch(r"/(?:wp-content/uploads/)?2013/(?:02|03)/[^/]+\.(?:jpe?g|png|webp)", p.path, re.I)
                        and not p.fragment):
                    b["images"].add(url)

        def handle_data(self, data):
            if self.blocks and self.blocks[-1]["reading"]:
                self.blocks[-1]["caption"].append(data)

        def handle_endtag(self, tag):
            if not self.blocks:
                return
            b = self.blocks[-1]
            if tag == b["reading"]:
                b["reading"] = None
            if tag == b["tag"]:
                b["depth"] -= 1
                if b["depth"] == 0:
                    self.blocks.pop()
                    caption = " ".join(" ".join(b["caption"]).split()).casefold()
                    if caption == GUERRERA_CAPTION and len(b["images"]) == 1:
                        self.matches.update(b["images"])

    parser = CaptionedImage()
    parser.feed(html)
    if len(parser.matches) != 1:
        raise ValueError("No unique exact Guerrera concert caption")
    return next(iter(parser.matches))

def stage_guerrera(destination, registry, *, download=None):
    from scripts.stage_atlas_media import read_remote
    cid = "oa-c-000040"
    if cid in registry["portraits"]:
        return
    try:
        payload, _ = (download or read_remote)(GUERRERA_SOURCE, {"gottoweb.wordpress.com"}, 4_000_000, {"text/html"})
        url = guerrera_image(payload.decode("utf-8", errors="replace"))
        record = {"name": "Giuseppe Guerrera", "url": url, "source_url": GUERRERA_SOURCE,
                  "author": "Fotografo non indicato", "credit": "GottoWeb / Associazione Musicale Mandanici — fotografo non indicato",
                  "license": "Editorial photograph — reuse rights not established", "license_url": GUERRERA_SOURCE,
                  "media_kind": "documentary_photo", "alt": "Giuseppe Guerrera e Lia Santamaria, concerto del 23 febbraio 2013",
                  "preserve_integrity": True}
        stage_selected_record(destination, registry, cid, record, download=download)
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"Guerrera photograph unavailable: {type(exc).__name__}: {str(exc)[:160]}")


BALDUCCI = {
    "id": "oa-c-000039",
    "registry": "data/composer-editorial-images.json",
    "collection": "images",
    "url": "https://www.artearti.net/wp-content/uploads/2018/04/Miniatura_23.jpg",
    "source_url": "https://www.archiviodellacomunicazione.it/sicap/OpereArte/600915/?WEB=museive",
    "license": "Historical artwork — reproduction rights not independently established",
    "license_url": "https://www.artearti.net/musei/ritratti-in-miniatura-e-altre-memorie-di-epoca-napoleonica",
    "usage": "noncommercial_editorial_selection",
    "mode": "site_only_original"
}
