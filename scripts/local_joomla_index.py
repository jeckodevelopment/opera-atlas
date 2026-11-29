"""Build the Joomla-facing index from files staged in the same release."""
import json
import re
from urllib.parse import unquote, urlsplit
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LICENSES = {"Public Domain", "CC0-1.0", "CC-BY-4.0", "CC-BY-SA-4.0", "CC-BY-3.0", "CC-BY-SA-3.0"}


def local_image(image, registry, folder):
    if not isinstance(image, dict):
        return None
    # Retain the integration's existing portrait semantics and rights policy.
    record = registry["external"].get(image.get("url"))
    source = urlsplit(image.get("source_url") or "")
    if not record and source.hostname == "commons.wikimedia.org" and source.path.startswith("/wiki/File:"):
        name = unquote(source.path.removeprefix("/wiki/File:")).replace("_", " ")
        record = registry["commons"].get(name)
    if not record or record.get("license") not in LICENSES or record.get("usage_scope", "general") != "general":
        return None
    # A replacement is only acceptable when it is an identified portrait;
    # never substitute a production photograph for a composer.
    if record.get("kind") and record["kind"] not in {"portrait", "composer_portrait"}:
        return None
    path = record.get("path", "")
    if not re.fullmatch(r"/atlas/assets/images/media/[0-9a-f]{64}\.(webp|jpg|png)", path):
        return None
    if not (folder / path.removeprefix("/atlas/")).is_file():
        return None
    if not all(record.get(k) for k in ("author", "credit", "source_url", "license_url")):
        return None
    return {**image, **record, "url": "https://opera.plus" + path,
            "alt": record.get("alt") or image.get("alt")}


def build(folder, index=None):
    if index is None:
        index = json.loads((ROOT / "public/integrations/v1/entities.json").read_text())
    registry = json.loads((folder / "media-local-resolutions.json").read_text())
    entities = []
    for entity in index["entities"]:
        item = dict(entity)
        for field in ("image", "fallback_image"):
            item[field] = local_image(item.get(field), registry, folder)
        # These are external editorial references, not approved module images.
        item.pop("editorial_image", None)
        entities.append(item)
    (folder / "entities-local.json").write_text(json.dumps({**index, "entities": entities}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
