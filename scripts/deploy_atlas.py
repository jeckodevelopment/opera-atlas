"""Independent Opera Atlas plain FTP release with HTTPS verification and rollback.

Only the application-owned /atlas directory can be changed; the main site is untouched.
No dependency on jeckodevsite. Plain FTP sends credentials and files unencrypted.
"""
from __future__ import annotations
import hashlib
import io
from ftplib import FTP, error_perm
import json
import os
import posixpath
import re
import tempfile
import time
import uuid
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "site"
PUBLIC_URL = "https://opera.plus/atlas/"
FILES = frozenset((
    ".htaccess", "index.html", "detail.html", "directory.html", "in-scena.html",
    "privacy.html", "credits.html", "app.js", "detail.js",
    "directory.js", "in-scena.js", "in-scena.css", "festival-client.js", "image-client.js",
    "catalog-client.js", "composer-client.js", "composer-profiles.json", "composer-local-media.json", "media-local-resolutions.json", "entities-local.json", "styles.css",
    "p052-roman-20200910.otf", "p052-license.txt",
    "atlas-logo.svg", "operaplus-official-wordmark.png", "atlas-editorial-wordmark.svg",
    "atlas-hero-mockup.webp", "banner-opera.webp", "banner-magazine.webp",
    "opera-stage.svg", "cover-jenufa.svg", "cover-nixon-in-china.svg", "performances.json", "work-synopses.json",
    "work-history.json", "theatre-profiles.json", "og-atlas.png", "sitemap.xml", "seo-routes.json"
))
# Keep this allowlist explicit; no dotfiles except routing .htaccess,
# no credentials, test fixtures, scripts or automatic catalog data.
CANONICAL = ("opere/la-traviata/", "torino/teatro-regio/",
             "torino/teatro-regio/la-traviata/",
             "produzioni/oa-g-lombardia-italiana-2026/", "trento/sanbapolis/")


VENUE_ASSETS = frozenset("assets/images/venues/oa-vd-000"+n+".webp" for n in ("071","084","085","086","087","088","089","090","091","092","093","094","095","096","097","098","099","100","101","102","103","104"))
SANBAPOLIS_ASSET = "assets/images/venues/sanbapolis-platea.jpg"
SANBAPOLIS_ORIGINAL = "https://s3-eu-west-1.amazonaws.com/static.opencity.opencontent.it/var/trento/storage/images/media/images/teatro-sanbapolis/37879-2-ita-IT/Teatro-Sanbapolis_reference.jpg"
SANBAPOLIS_PROXY = "https://flyimg.opencityitalia.it/upload/rf_1,o_auto,w_2500,h_2500/https:%2F%2Fs3-eu-west-1.amazonaws.com%2Fstatic.opencity.opencontent.it%2Fvar%2Ftrento%2Fstorage%2Fimages%2Fmedia%2Fimages%2Fteatro-sanbapolis%2F37879-2-ita-IT%2FTeatro-Sanbapolis_reference.jpg"


def stage_sanbapolis_photo(folder: Path, *, opener=None) -> None:
    """Preserve a genuine CC BY JPEG locally; fail before upload if unavailable."""
    opener = opener or urlopen
    for url in (PUBLIC_URL + SANBAPOLIS_ASSET, PUBLIC_URL + "sanbapolis-platea.jpg", SANBAPOLIS_ORIGINAL, SANBAPOLIS_PROXY):
        try:
            request = Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept": "image/jpeg", "Cache-Control": "no-cache"})
            with opener(request, timeout=30) as response:
                data = response.read(3_000_001)
                if (response.status != 200 or response.headers.get_content_type() != "image/jpeg"
                    or not 1024 < len(data) <= 3_000_000
                    or not data.startswith(b"\xff\xd8\xff") or not data.endswith(b"\xff\xd9")):
                    continue
            asset = folder / SANBAPOLIS_ASSET
            asset.parent.mkdir(parents=True, exist_ok=True)
            asset.write_bytes(data)
            print("Staged credited Sanbàpolis JPEG:", len(data), "bytes")
            return
        except (OSError, ValueError):
            continue
    raise RuntimeError("Cannot acquire genuine Sanbàpolis JPEG; release stopped before upload")


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


ORFEO_ASSET = "assets/images/media/d95a6270cfb61bd714233e9b8d35da555a6493068d2935ee5de52087b814f0ec.webp"


def stage_reviewed_venue_photos(destination: Path) -> None:
    manifest = json.loads((ROOT / "data/reviewed-venue-media.json").read_text())
    if manifest.get("schema_version") != 1:
        raise ValueError("Invalid reviewed venue media")
    for record in manifest["venues"].values():
        path = Path(record["file"])
        if path.parent != Path("data/editorial-media/reviewed") or path.is_symlink():
            raise ValueError("Invalid reviewed venue photo path")
        data = (ROOT / path).read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        if digest != record["sha256"] or not data.startswith(b"\xff\xd8\xff"):
            raise ValueError("Invalid reviewed venue photo")
        target = destination / ("assets/images/media/" + digest + ".jpg")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)


def build(destination: Path) -> None:
    stage_reviewed_venue_photos(destination)
    destination.mkdir(parents=True, exist_ok=True)
    generated = {"og-atlas.png", "sitemap.xml", "seo-routes.json", "composer-local-media.json", "media-local-resolutions.json", "entities-local.json"}
    for filename in sorted(FILES - generated):
        src = SOURCE / filename
        if not src.is_file() or src.is_symlink():
            raise ValueError("Missing or unsafe Atlas source: " + filename)
        data = src.read_bytes()
        if len(data) > 3_000_000:
            raise ValueError("Oversized frontend file: " + filename)
        (destination / filename).parent.mkdir(parents=True, exist_ok=True)
        (destination / filename).write_bytes(data)
    (destination / "composer-local-media.json").write_text('{"schema_version":1,"portraits":{}}', encoding="utf-8")
    (destination / "media-local-resolutions.json").write_text('{"schema_version":1,"commons":{},"external":{}}', encoding="utf-8")
    from scripts.local_joomla_index import build as build_integration
    build_integration(destination)
    for name in sorted(VENUE_ASSETS):
        data = (SOURCE / name).read_bytes()
        if data[:4] != b"RIFF" or data[8:12] != b"WEBP":
            raise ValueError("Invalid reviewed venue WebP: " + name)
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    orfeo = (SOURCE / ORFEO_ASSET).read_bytes()
    if orfeo[:4] != b"RIFF" or orfeo[8:12] != b"WEBP" or sha(orfeo) != Path(ORFEO_ASSET).stem:
        raise ValueError("Invalid reviewed Teatro Orfeo WebP")
    photo_path = destination / ORFEO_ASSET
    photo_path.parent.mkdir(parents=True, exist_ok=True)
    photo_path.write_bytes(orfeo)
    from scripts.atlas_seo import build as build_seo
    build_seo(destination, ROOT / "public" / "catalog" / "v2")
    snapshot = json.loads((destination / "performances.json").read_text(encoding="utf-8"))
    if snapshot.get("schema_version") != 1 or not isinstance(snapshot.get("performances"), list):
        raise ValueError("Invalid static snapshot")
    for filename in ("index.html", "detail.html", "directory.html", "in-scena.html", "privacy.html", "credits.html"):
        html = (destination / filename).read_text(encoding="utf-8")
        if '<base href="/atlas/">' not in html:
            raise ValueError("Incorrect public base in " + filename)
        # Stable resource URLs are revalidated via the scoped Apache cache policy.
        # A shared asset change must not regenerate every entity HTML page.
    from scripts.prerender_atlas import generate as generate_entity_pages
    generate_entity_pages(destination, ROOT / "public" / "catalog" / "v2")
    if "RewriteBase /atlas/" not in (destination / ".htaccess").read_text(encoding="utf-8"):
        raise ValueError("Incorrect rewrite base")
    for filename in ("catalog-client.js", "detail.js"):
        if "/dev/opera-atlas" in (destination / filename).read_text(encoding="utf-8"):
            raise ValueError("Old route embedded in " + filename)


def settings(env: dict | None = None) -> dict:
    env = os.environ if env is None else env
    required = ("ATLAS_FTP_HOST", "ATLAS_FTP_USERNAME",
                "ATLAS_FTP_REMOTE_DIR", "ATLAS_FTP_PASSWORD")
    missing = [key for key in required if not env.get(key, "").strip()]
    if missing:
        raise ValueError("Missing FTP deployment configuration: " + ", ".join(missing))
    host = env["ATLAS_FTP_HOST"].strip()
    if "://" in host or "/" in host or "@" in host or not host:
        raise ValueError("ATLAS_FTP_HOST must be a bare host name")
    target = posixpath.normpath(env["ATLAS_FTP_REMOTE_DIR"].strip())
    if not target.startswith("/") or target == "/" or not target.endswith("/atlas"):
        raise ValueError("ATLAS_FTP_REMOTE_DIR must be an absolute folder ending in /atlas")
    # FTP servers often chroot users into their account's webroot; /atlas is valid.
    port = int(env.get("ATLAS_FTP_PORT") or "21")
    if not 1 <= port <= 65535:
        raise ValueError("Invalid ATLAS_FTP_PORT")
    return {"host": host, "username": env["ATLAS_FTP_USERNAME"].strip(),
            "password": env["ATLAS_FTP_PASSWORD"], "port": port, "target": target}


def connect(config):
    """Connect with plain FTP on port 21, as required by the hosting service.

    Warning: FTP sends the username, password, and transferred files unencrypted.
    """
    ftp = FTP(timeout=30, encoding="utf-8")
    try:
        ftp.connect(config["host"], config["port"], timeout=30)
        ftp.login(config["username"], config["password"])
        ftp.set_pasv(True)
        return ftp
    except BaseException:
        ftp.close()
        raise


def is_dir(ftp, directory: str) -> bool:
    previous = ftp.pwd()
    try:
        ftp.cwd(directory)
        return True
    except error_perm as error:
        if not str(error).startswith(("550", "553")):
            raise
        return False
    finally:
        ftp.cwd(previous)


def delete_owned_files(ftp, directory: str) -> None:
    """Remove only allowlisted top-level application files in a known snapshot."""
    if not is_dir(ftp, directory):
        return
    # Do not remove arbitrary user uploads or subdirectories inside /atlas.
    for name in sorted(FILES):
        try:
            ftp.delete(posixpath.join(directory, name))
        except error_perm as error:
            if not str(error).startswith(("550", "553")):
                raise
    # If unknown files remain, RMD fails rather than deleting them.
    ftp.rmd(directory)


def verify_live(folder: Path) -> None:
    # Validate actual public bytes instead of mistaking generic 404 HTML for success.
    for attempt in range(3):
        try:
            nonce=uuid.uuid4().hex
            for file in sorted((FILES | ({SANBAPOLIS_ASSET} if (folder / SANBAPOLIS_ASSET).is_file() else set())) - {".htaccess"}):
                req=Request(PUBLIC_URL+file+"?release="+nonce,
                            headers={"Cache-Control":"no-cache","User-Agent":"OperaAtlasPublisher/1.0"})
                with urlopen(req,timeout=20) as response:
                    if response.status!=200 or sha(response.read(3_000_001))!=sha((folder/file).read_bytes()):
                        raise RuntimeError("Atlas public asset mismatch: "+file)
            for route in CANONICAL:
                req=Request(PUBLIC_URL+route+"?release="+nonce,
                            headers={"Cache-Control":"no-cache","User-Agent":"OperaAtlasPublisher/1.0"})
                with urlopen(req,timeout=20) as response:
                    expected_page=folder/route/"index.html"
                    if not expected_page.is_file() or response.status!=200 or sha(response.read(3_000_001))!=sha(expected_page.read_bytes()):
                        raise RuntimeError("Atlas static SEO page failure: "+route)
            req=Request(PUBLIC_URL+"in-scena?release="+nonce,headers={"Cache-Control":"no-cache","User-Agent":"OperaAtlasPublisher/1.0"})
            with urlopen(req,timeout=20) as response:
                if response.status!=200 or sha(response.read(3_000_001))!=sha((folder/"in-scena.html").read_bytes()):
                    raise RuntimeError("Atlas In scena canonical slashless route failure")
            return
        except Exception:
            if attempt==2:raise
            time.sleep(3)


def publish(ftp, folder: Path, target: str, verifier=verify_live) -> None:
    parent = posixpath.dirname(target)
    if not is_dir(ftp, parent):
        raise ValueError("FTP parent directory unavailable: verify document root")
    token = uuid.uuid4().hex[:16]
    stage = posixpath.join(parent, ".atlas-stage-" + token)
    backup = posixpath.join(parent, ".atlas-backup-" + token)
    failed = posixpath.join(parent, ".atlas-failed-" + token)
    deployed = False
    backed_up = False
    ftp.mkd(stage)
    try:
        for name in sorted(FILES):
            with (folder / name).open("rb") as source:
                ftp.storbinary("STOR " + posixpath.join(stage, name), source)
        for name in sorted(FILES):
            chunks = []
            ftp.retrbinary("RETR " + posixpath.join(stage, name), chunks.append)
            if sha(b"".join(chunks)) != sha((folder / name).read_bytes()):
                raise RuntimeError("FTP uploaded file digest mismatch: " + name)
        if is_dir(ftp, target):
            # Never switch an existing directory that includes unknown files.
            # The first migration requires a clean /atlas directory.
            unexpected = []
            for entry in ftp.nlst(target):
                basename = posixpath.basename(entry.rstrip("/"))
                if basename and basename not in FILES:
                    unexpected.append(basename)
            if unexpected:
                raise ValueError("Atlas target contains unmanaged files; refusing deploy: " +
                                 ", ".join(sorted(unexpected)))
            ftp.rename(target, backup)
            backed_up = True
        try:
            ftp.rename(stage, target)
            deployed = True
            verifier(folder)
        except BaseException:
            if deployed:
                ftp.rename(target, failed)
            if backed_up:
                ftp.rename(backup, target)
                backed_up = False
            raise
        if backed_up:
            delete_owned_files(ftp, backup)
            backed_up = False
    finally:
        # Never mask a deployment error with an ancillary cleanup failure.
        # Never clean directories not owned by this invocation.
        if is_dir(ftp, stage):
            delete_owned_files(ftp, stage)
        if is_dir(ftp, failed):
            delete_owned_files(ftp, failed)


def main():
    config=settings()
    with tempfile.TemporaryDirectory(prefix="atlas-release-") as temp:
        folder=Path(temp)
        build(folder)  # fail before connecting for missing assets or invalid URLs
        ftp=connect(config)
        try:
            publish(ftp,folder,config["target"])
        finally:
            try:
                ftp.quit()
            except Exception:
                ftp.close()
    print("Published and verified "+PUBLIC_URL)


if __name__=="__main__":
    main()
