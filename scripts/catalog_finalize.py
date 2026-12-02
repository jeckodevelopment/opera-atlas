"""Shared offline finalization of an already promoted Atlas catalog.

The three profiles preserve their existing order and scope. Acquiring facts,
promoting works, the full unittest suite and committing data remain with
the caller. Each command must succeed before the next one runs.
"""
import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

CANONICAL = ("build_verified_catalog", "publish_catalog_v2")
RECONCILE = (
    "reconcile_published_candidates",
    "reconcile_work_intelligence_health",
    "work_identity_review",
)
DERIVED = (
    "publish_work_editorial",
    "publish_venue_directory",
    "sync_source_registry",
    "source_coverage",
    "recite_coverage",
    "source_automation",
)
DIAGNOSTICS = ("catalogation_diagnostics", "candidate_publication_evidence")
RECOVERY_QUEUES = (
    "discovery_queue", "editorial_review_queue", "venue_editorial_review_queue",
)
ACQUISITION_CHECKS = DERIVED[2:] + DIAGNOSTICS
CORE_CHECKS = CANONICAL + ("publish_work_editorial",)
MEDIA_CHECKS = ("publish_work_posters", "publish_programs")


def commands_for(profile: str) -> tuple[tuple[str, ...], ...]:
    """Return the exact offline module/argument plan for one publication path."""
    if profile == "acquisition":
        generate = CANONICAL + RECONCILE + DERIVED + DIAGNOSTICS
        verify = ACQUISITION_CHECKS + CORE_CHECKS + ("publish_venue_directory",) + MEDIA_CHECKS
    elif profile == "recovery":
        generate = CANONICAL + RECONCILE + DERIVED + DIAGNOSTICS + RECOVERY_QUEUES
        verify = CORE_CHECKS + ("publish_venue_directory",) + MEDIA_CHECKS
    elif profile == "cached":
        generate = CANONICAL + DERIVED
        verify = CORE_CHECKS + MEDIA_CHECKS
    else:
        raise ValueError(f"Unknown finalization profile: {profile}")
    return tuple((f"scripts.{name}",) for name in generate) + tuple(
        (f"scripts.{name}", "--check") for name in verify
    )


def finalize(profile: str) -> None:
    for command in commands_for(profile):
        print(f"[catalog:{profile}] python -m {' '.join(command)}", flush=True)
        subprocess.run([sys.executable, "-m", *command], cwd=ROOT, check=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", required=True, choices=("acquisition", "cached", "recovery"))
    args = parser.parse_args()
    finalize(args.profile)


if __name__ == "__main__":
    main()
