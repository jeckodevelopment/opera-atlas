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


def artwork_pending_ids(root: Path, poster_feed: dict) -> set[str]:
    """Only explicitly sourced works awaiting editorial material may lack artwork."""
    registry_path = root / "data/identity-registry.json"
    profiles_path = root / "data/pending-work-profiles.json"
    if not registry_path.exists() or not profiles_path.exists():
        return set()
    registry = json.loads(registry_path.read_text(encoding="utf-8"))
    profiles_doc = json.loads(profiles_path.read_text(encoding="utf-8"))
    if profiles_doc.get("schema_version") != 1:
        raise ValueError("invalid pending work profiles")
    from scripts.publish_catalog_v2 import normalized
    identities = {
        normalized(p["title"]) + "|" + normalized(p["composer"])
        for p in profiles_doc["works"] if p.get("source_url", "").startswith("https://")
    }
    missing = set(poster_feed.get("missing_work_ids", []))
    posters = set(poster_feed["works"])
    return {
        record["id"] for key, record in registry.get("reserved_works", {}).items()
        if key in identities and record.get("status") == "source_verified_pending_synopsis"
        and record["id"] in missing and record["id"] not in posters
    }


def reviewed_unillustrated_ids(root: Path, poster_feed: dict) -> set[str]:
    """Permit explicitly reviewed identities to publish without invented artwork."""
    review_path = root / "data/work-artwork-review.json"
    registry_path = root / "data/identity-registry.json"
    if not review_path.exists() or not registry_path.exists():
        return set()
    review = json.loads(review_path.read_text(encoding="utf-8"))
    if review.get("schema_version") != 1:
        raise ValueError("invalid artwork review")
    registry = json.loads(registry_path.read_text(encoding="utf-8"))
    identities = {
        row["id"]: (row["title"], row["composer"])
        for collection in ("works", "reserved_works")
        for row in registry.get(collection, {}).values()
    }
    missing = set(poster_feed.get("missing_work_ids", [])) - set(poster_feed["works"])
    return {
        row["work_id"] for row in review.get("works", [])
        if row.get("publication_without_artwork") is True
        and row.get("status") == "no_commons_match"
        and row.get("source_url", "").startswith("https://")
        and row.get("work_id") in missing
        and identities.get(row["work_id"]) == (row.get("title"), row.get("composer"))
    }
