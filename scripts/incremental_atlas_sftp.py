"""Manifest-based incremental publication within the Atlas-owned subtree."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import errno
import hashlib
import json
import posixpath
import re
import stat
import time
import uuid
from pathlib import Path
from urllib.request import Request, urlopen

from scripts.deploy_atlas import FILES, REVIEWED_VENUE_ALIASES, VENUE_ASSETS, PUBLIC_URL
from scripts.prerender_atlas import validated_route

MANIFEST = ".atlas-release-manifest.json"
PENDING = ".atlas-release-pending.json"
MAX_MANIFEST = 8_000_000
MEDIA = re.compile(r"assets/images/media/[0-9a-f]{64}\.(jpg|png|webp)")
DIGEST = re.compile(r"[0-9a-f]{64}")


def owned(path):
    if not isinstance(path, str):
        return False
    if path in FILES or path in REVIEWED_VENUE_ALIASES or path in VENUE_ASSETS or MEDIA.fullmatch(path):
        return True
    if not path.endswith("/index.html") or path.startswith("/"):
        return False
    try:
        return validated_route("/" + path[:-len("index.html")]) + "index.html" == path
    except ValueError:
        return False


def digest(data):
    return hashlib.sha256(data).hexdigest()


def release(folder, generated):
    names = set(FILES) | set(REVIEWED_VENUE_ALIASES) | set(VENUE_ASSETS) | set(generated)
    media = folder / "assets/images/media"
    if media.is_symlink():
        raise ValueError("Unsafe media directory")
    if media.is_dir():
        names.update(p.relative_to(folder).as_posix() for p in media.iterdir())
    result = {}
    for name in sorted(names):
        if not owned(name):
            raise ValueError("Unowned release path: " + str(name))
        path = folder / name
        if not path.is_file() or path.is_symlink() or any(p.is_symlink() for p in path.parents if p != folder.parent):
            raise ValueError("Unsafe local release file: " + name)
        checksum = digest(path.read_bytes())
        if MEDIA.fullmatch(name) and Path(name).stem != checksum:
            raise ValueError("Content-addressed asset mismatch: " + name)
        result[name] = checksum
    return result


def lstat(sftp, path):
    try:
        return sftp.lstat(path)
    except OSError as exc:
        if isinstance(exc, FileNotFoundError) or exc.errno == errno.ENOENT:
            return None
        raise


def check_directory(sftp, path, create=False):
    info = lstat(sftp, path)
    if info is None and create:
        sftp.mkdir(path)
        info = lstat(sftp, path)
    if info is None or not stat.S_ISDIR(info.st_mode):
        raise ValueError("Unsafe or missing SFTP directory: " + path)


def remote_path(sftp, destination, name, create=False, checked=None):
    directory = destination
    for part in name.split("/")[:-1]:
        directory = posixpath.join(directory, part)
        if checked is None or directory not in checked:
            info = lstat(sftp, directory)
            if info is None and not create:
                return None
            check_directory(sftp, directory, create)
            if checked is not None:
                checked.add(directory)
    return posixpath.join(destination, name)


def regular(sftp, path):
    info = lstat(sftp, path)
    if info is not None and not stat.S_ISREG(info.st_mode):
        raise ValueError("Refusing non-regular remote file: " + path)
    return info


def read_json(sftp, path):
    if regular(sftp, path) is None:
        return None
    with sftp.open(path, "rb") as handle:
        raw = handle.read(MAX_MANIFEST + 1)
    if len(raw) > MAX_MANIFEST:
        raise ValueError("Oversized remote manifest")
    return json.loads(raw)


def load_manifest(sftp, destination, filename):
    raw = read_json(sftp, posixpath.join(destination, filename))
    if raw is None:
        return None
    if not isinstance(raw, dict) or raw.get("schema_version") != 1 or not isinstance(raw.get("files"), dict):
        raise ValueError("Invalid remote release manifest")
    files = raw["files"]
    if any(not owned(k) or not isinstance(v, str) or not DIGEST.fullmatch(v) for k, v in files.items()):
        raise ValueError("Invalid manifest ownership or checksum")
    return files


def remote_digest(sftp, path, limit=32_000_000):
    if path is None:
        return None
    info = regular(sftp, path)
    if info is None or info.st_size > limit:
        return None
    with sftp.open(path, "rb") as handle:
        payload = handle.read(limit + 1)
    return digest(payload) if len(payload) <= limit else None


def atomic_put(sftp, local, remote):
    # POSIX rename atomically replaces an existing regular file. Never emulate
    # it by deleting the live file first. A new file can use standard rename.
    existed = regular(sftp, remote) is not None
    temporary = posixpath.join(posixpath.dirname(remote), ".atlas-upload-" + uuid.uuid4().hex)
    try:
        sftp.put(str(local), temporary, confirm=True)
        if existed:
            sftp.posix_rename(temporary, remote)
        else:
            sftp.rename(temporary, remote)
    finally:
        if lstat(sftp, temporary) is not None:
            sftp.remove(temporary)


def write_manifest(sftp, folder, destination, filename, files):
    local = folder / filename
    data = (json.dumps({"schema_version": 1, "files": files}, sort_keys=True, separators=(",", ":")) + "\n").encode()
    if len(data) > MAX_MANIFEST:
        raise ValueError("Oversized release manifest")
    local.write_bytes(data)
    try:
        atomic_put(sftp, local, posixpath.join(destination, filename))
    finally:
        local.unlink(missing_ok=True)


def verify_changed(folder, names):
    def check(name):
        if name == ".htaccess":
            return
        expected = digest((folder / name).read_bytes())
        for attempt in range(3):
            try:
                url = PUBLIC_URL + name + "?release=" + uuid.uuid4().hex
                req = Request(url, headers={"Cache-Control": "no-cache", "User-Agent": "OperaAtlasPublisher/2.0"})
                with urlopen(req, timeout=20) as response:
                    if response.status != 200 or digest(response.read(32_000_001)) != expected:
                        raise RuntimeError("Public asset mismatch: " + name)
                return
            except (OSError, RuntimeError):
                if attempt == 2:
                    raise
                time.sleep(2 ** attempt)
    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(check, names))


def deploy(sftp, folder, destination, generated, *, verifier=verify_changed, force=False):
    started = time.monotonic()
    current = release(folder, generated)
    print(f"SFTP planning: {len(current)} managed files", flush=True)
    check_directory(sftp, destination)
    committed = load_manifest(sftp, destination, MANIFEST)
    pending = load_manifest(sftp, destination, PENDING)
    previous = committed or {}
    # Recovery does not trust a pending upload as proof of a successful release.
    # Keep previous and interrupted ownership for safe cleanup; use actual
    # remote digest for affected paths during recovery.
    owned_before = {**previous, **(pending or {})}
    checked = set()
    changed = []
    for name, checksum in current.items():
        if not force and pending is None and previous.get(name) == checksum:
            continue
        # With a verified committed baseline, a known changed file must be
        # uploaded. Do not download its old bytes just to confirm a difference.
        if not force and pending is None and name in previous:
            changed.append(name)
            continue
        path = remote_path(sftp, destination, name, checked=checked)
        if not force and remote_digest(sftp, path) == checksum:
            continue
        changed.append(name)
    obsolete = sorted(owned_before.keys() - current.keys())
    print(f"SFTP plan: {len(changed)} uploads, {len(current)-len(changed)} unchanged, {len(obsolete)} removals, recovery={pending is not None}, {time.monotonic()-started:.1f}s", flush=True)
    if committed == current and pending is None and not changed and not obsolete:
        print(f"SFTP delta: 0 uploads, {len(current)} unchanged, 0 removals")
        return {"uploaded": 0, "unchanged": len(current), "removed": 0}
    # Journal includes all known ownership, not only the new snapshot. An
    # interrupted deployment can resume even after some stale files disappear.
    write_manifest(sftp, folder, destination, PENDING, {**owned_before, **current})
    # Media first, root dependencies next, canonical HTML last. Keep old
    # content-addressed assets until the newly referenced files are verified.
    def priority(name):
        if name.startswith("assets/"):
            return (0, name)
        if name.endswith(".html"):
            return (3, name)
        if name in {"seo-routes.json", "sitemap.xml"}:
            return (2, name)
        return (1, name)
    upload_started = time.monotonic()
    for number, name in enumerate(sorted(changed, key=priority), 1):
        path = remote_path(sftp, destination, name, create=True, checked=checked)
        atomic_put(sftp, folder / name, path)
        if number % 25 == 0 or number == len(changed):
            print(f"SFTP upload: {number}/{len(changed)} ({time.monotonic()-upload_started:.1f}s)", flush=True)
    # On initial adoption and interrupted releases, verify all public files
    # actually touched/recovered, not a possibly stale journal.
    verify_names = list(current) if pending is not None else changed
    verify_started = time.monotonic()
    print(f"HTTPS verification: {len(verify_names)} files", flush=True)
    verifier(folder, verify_names)
    print(f"HTTPS verification completed in {time.monotonic()-verify_started:.1f}s", flush=True)
    removed = 0
    for name in obsolete:
        path = remote_path(sftp, destination, name, checked=checked)
        if path is None or regular(sftp, path) is None:
            continue
        # A file modified by something other than Atlas must not be deleted.
        if remote_digest(sftp, path) not in {previous.get(name), (pending or {}).get(name)}:
            raise RuntimeError("Obsolete owned path changed outside Atlas: " + name)
        sftp.remove(path)
        removed += 1
    write_manifest(sftp, folder, destination, MANIFEST, current)
    sftp.remove(posixpath.join(destination, PENDING))
    print(f"SFTP delta: {len(changed)} uploads, {len(current)-len(changed)} unchanged, {removed} removals; total {time.monotonic()-started:.1f}s")
    return {"uploaded": len(changed), "unchanged": len(current)-len(changed), "removed": removed}
