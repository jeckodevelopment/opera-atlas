"""Deploy standalone Opera+ Observatory beside /atlas, never modifying Atlas files."""
from __future__ import annotations
import hashlib
import os
import posixpath
import stat
from pathlib import Path
from scripts.deploy_atlas_sftp import configuration, make_client, target_path

FILES = ("styles.css", "app.js", "opera-plus-logo.svg", "mockup-theatre-banner.svg", "pdf-assets-manrope-v2.js", "OFL-Manrope.txt", "report-pdf-manrope-v4.js", "index.html")
SOURCE = Path(__file__).resolve().parents[1] / "observatory"

def publish():
    cfg = configuration()
    client = make_client(cfg)
    try:
        with client.open_sftp() as sftp:
            atlas = target_path(sftp, cfg["target"])
            destination = posixpath.join(posixpath.dirname(atlas), "osservatorio")
            parent = posixpath.dirname(destination)
            info = sftp.stat(parent)
            if not stat.S_ISDIR(info.st_mode):
                raise ValueError("Observatory parent directory not accessible")
            try:
                item = sftp.lstat(destination)
            except OSError:
                sftp.mkdir(destination)
            else:
                if not stat.S_ISDIR(item.st_mode):
                    raise ValueError("Observatory destination is not a directory")
            for name in FILES:
                src = SOURCE / name
                if not src.is_file():
                    raise FileNotFoundError(src)
                remote = posixpath.join(destination, name)
                sftp.put(str(src), remote, confirm=True)
                # Confirm the bytes served from the publication directory.
                with sftp.open(remote, "rb") as stream:
                    actual = hashlib.sha256(stream.read()).digest()
                if actual != hashlib.sha256(src.read_bytes()).digest():
                    raise IOError(f"Published file checksum mismatch: {name}")
                print(f"Verified SFTP: {name}")
            print("Published independent Observatory to https://opera.plus/osservatorio/")
    finally:
        client.close()

if __name__ == "__main__":
    publish()
