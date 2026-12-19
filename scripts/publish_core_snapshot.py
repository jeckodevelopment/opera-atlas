"""Publish consecutive canonical generators from one validated in-memory snapshot.

Only offline generation is grouped. The caller retains independent --check
commands and tests. No data is cached across phases, jobs, or process runs.
"""
import argparse
import json

from scripts import build_verified_catalog as legacy
from scripts import publish_catalog_v2 as v2
from scripts import publish_work_editorial as editorial


def publish_core(*, include_editorial: bool) -> None:
    facts = json.loads(legacy.MANIFEST.read_text(encoding="utf-8"))
    registry = json.loads(v2.REGISTRY.read_text(encoding="utf-8"))
    from scripts.reviewed_double_bills import migrate
    facts, registry, retired = migrate(facts, registry)
    catalog = legacy.build(facts)
    graph = v2._assemble_from_legacy(facts, registry, catalog)
    if retired:
        from scripts.daily_ingest import _write_atomic
        _write_atomic(legacy.MANIFEST, facts)
        _write_atomic(v2.REGISTRY, registry)
        print(f"Retired {retired} duplicate component records", flush=True)
    legacy.write_catalog(catalog)
    print(f"Wrote {len(catalog['performances'])} reviewed recite", flush=True)

    blobs, manifest = v2._release_parts_from_graph(facts, graph)
    v2.sync_review_date(facts, manifest)
    v2._publish_release(registry, blobs, manifest)
    print(json.dumps({"catalog_schema": 2, "reviewed_on": manifest["reviewed_on"],
                      "counts": {k: v["count"] for k, v in manifest["files"].items()}}),
          flush=True)

    if include_editorial:
        synopses = json.loads(editorial.EDITORIAL.read_text(encoding="utf-8"))
        history = json.loads(editorial.HISTORY.read_text(encoding="utf-8"))
        result = editorial._build_editorial_from_graph(
            graph, registry, synopses, history=history)
        editorial._publish_result(result)
        print(json.dumps({"published_work_cards": len(result["works"])}), flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--with-editorial", action="store_true")
    args = parser.parse_args()
    publish_core(include_editorial=args.with_editorial)


if __name__ == "__main__":
    main()
