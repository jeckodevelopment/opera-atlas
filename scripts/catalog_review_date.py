"""Keep the review date aligned with changes to the published canonical feeds."""
import json
import re
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo


def sync_review_date(facts: dict, manifest: dict, *, source: Path,
                     previous: Path, today: str | None = None) -> None:
    """Update the source and new manifest only when canonical feed contents change.

    A missing previous release keeps the explicitly supplied review date.
    Check-only commands never call this function.
    """
    if not previous.is_file():
        return
    old = json.loads(previous.read_text(encoding="utf-8"))
    if old["files"] == manifest["files"]:
        return
    if today is None:
        today = datetime.now(ZoneInfo("Europe/Rome")).date().isoformat()
    reviewed = max(facts["reviewed_on"], old["reviewed_on"], today)
    if reviewed != facts["reviewed_on"]:
        content = source.read_text(encoding="utf-8")
        # Replace only the top-level field, preserving the large source file.
        pattern = r'(?m)^(  "reviewed_on"\s*:\s*")([^"]+)(")'
        match = re.search(pattern, content)
        if not match or match.group(2) != facts["reviewed_on"]:
            raise ValueError("reviewed_on in source differs from loaded facts")
        content = content[:match.start(2)] + reviewed + content[match.end(2):]
        source.write_text(content, encoding="utf-8")
        facts["reviewed_on"] = reviewed
    manifest["reviewed_on"] = reviewed
