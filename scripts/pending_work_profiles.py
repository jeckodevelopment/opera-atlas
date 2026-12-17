"""Source-verified new works awaiting a published synopsis and premiere."""
import json
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

PATH = Path(__file__).resolve().parents[1] / "data/pending-work-profiles.json"


def profiles():
    from scripts.publish_catalog_v2 import normalized
    doc = json.loads(PATH.read_text(encoding="utf-8"))
    if doc.get("schema_version") != 1 or not isinstance(doc.get("works"), list):
        raise ValueError("invalid pending work profiles")
    result = {}
    for p in doc["works"]:
        fields = ("title", "composer", "librettist", "planned_premiere_venue", "planned_premiere_city")
        if any(not isinstance(p.get(k), str) or not p[k].strip() for k in fields):
            raise ValueError("incomplete pending work profile")
        url = urlsplit(p.get("source_url", ""))
        date.fromisoformat(p["planned_premiere_date"])
        if url.scheme != "https" or not url.hostname:
            raise ValueError("missing pending work authority")
        key = normalized(p["title"]) + "|" + normalized(p["composer"])
        if key in result:
            raise ValueError("duplicate pending work")
        result[key] = p
    return result
