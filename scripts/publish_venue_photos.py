"""Publish only the reviewed venue WebP files and their image client."""
from pathlib import Path
import posixpath
from scripts.deploy_atlas import VENUE_ASSETS
from scripts.deploy_atlas_sftp import configuration, make_client, target_path
from scripts.incremental_atlas_sftp import atomic_put, remote_path, verify_changed


def main():
    root = Path(__file__).resolve().parents[1] / "site"
    assets = sorted(VENUE_ASSETS)
    for name in assets:
        data = (root / name).read_bytes()
        if data[:4] != b"RIFF" or data[8:12] != b"WEBP":
            raise ValueError("Invalid venue WebP: " + name)
    cfg = configuration()
    client = make_client(cfg)
    try:
        with client.open_sftp() as sftp:
            destination = target_path(sftp, cfg["target"])
            for name in assets:
                atomic_put(sftp, root / name, remote_path(sftp, destination, name, create=True))
            verify_changed(root, assets)
            name = "image-client.js"
            atomic_put(sftp, root / name, remote_path(sftp, destination, name, create=True))
            verify_changed(root, [name])
    finally:
        client.close()
    print("Published and verified five venue WebP files and image client")


if __name__ == "__main__":
    main()
