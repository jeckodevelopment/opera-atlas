"""Shared offline preparation and finalization of the Atlas catalog.

The profiles preserve their existing order and scope. Acquiring facts,
the full unittest suite and committing data remain with the caller. Each command must succeed before the next one runs.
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
PROMOTE = ("auto_catalogue", "publish_work_posters", "publish_programs")
# The source registry can be newer than the derived public feeds. Rebuild
# those feeds before the full suite, not against a stale checkpoint.
PREFLIGHT = CANONICAL + ("publish_work_editorial", "publish_programs", "publish_work_posters",
                         "season_lifecycle_health")
PROFILES = (
    "acquisition", "cached", "recovery", "preflight", "preflight-ci",
    "preflight-check-acquisition", "preflight-check-cached",
    "promote-cached", "early-cached", "early-verified", "recovery-prepare",
)


def commands_for(profile: str) -> tuple[tuple[str, ...], ...]:
    """Return the exact offline module/argument plan for one publication path."""
    if profile in ("preflight", "preflight-ci"):
        extras = ("work_identity_review", "publish_venue_directory") if profile == "preflight" else ("publish_venue_directory",)
        return tuple((f"scripts.{name}",) for name in PREFLIGHT + extras)
    if profile == "preflight-check-acquisition":
        # Approved source/genre changes may legitimately change candidate
        # classifications. Reconcile before checking the generated queues.
        return (
            ("scripts.build_verified_catalog", "--check"),
            ("scripts.publish_catalog_v2", "--check"),
            ("scripts.reconcile_published_candidates",),
            ("scripts.reconcile_work_intelligence_health",),
            ("scripts.reconcile_published_candidates", "--check"),
            ("scripts.publish_work_editorial", "--check"),
        )
    if profile == "preflight-check-cached":
        return tuple((f"scripts.{name}", "--check") for name in CORE_CHECKS)
    if profile == "promote-cached":
        generate, verify = PROMOTE + RECONCILE, ()
    elif profile == "early-cached":
        # Close candidate state before building the checkpoint's canonical feed.
        generate = (
            PROMOTE + RECONCILE + CANONICAL
            + ("publish_work_editorial", "editorial_review_queue",
               "publish_venue_directory", "venue_editorial_review_queue")
            + DERIVED[2:] + DIAGNOSTICS
        )
        verify = CORE_CHECKS + ("publish_programs", "editorial_review_queue")
    elif profile == "early-verified":
        # Preserve the second checkpoint's discovery and stricter audit scope.
        generate = (
            PROMOTE + RECONCILE[:2] + ("discovery_queue",)
            + CANONICAL + DERIVED + DIAGNOSTICS
        )
        verify = (
            ACQUISITION_CHECKS + CORE_CHECKS
            + ("publish_venue_directory", "venue_editorial_review_queue")
            + MEDIA_CHECKS
        )
    elif profile == "recovery-prepare":
        generate, verify = RECONCILE + PROMOTE, ()
    elif profile == "acquisition":
        generate = CANONICAL + RECONCILE + DERIVED + DIAGNOSTICS + ("season_lifecycle_health",)
        verify = ACQUISITION_CHECKS + CORE_CHECKS + ("publish_venue_directory",) + MEDIA_CHECKS
    elif profile == "recovery":
        generate = CANONICAL + RECONCILE + DERIVED + DIAGNOSTICS + RECOVERY_QUEUES + ("season_lifecycle_health",)
        verify = CORE_CHECKS + ("publish_venue_directory",) + MEDIA_CHECKS
    elif profile == "cached":
        generate = CANONICAL + DERIVED + ("season_lifecycle_health",)
        verify = CORE_CHECKS + MEDIA_CHECKS
    else:
        raise ValueError(f"Unknown finalization profile: {profile}")
    return tuple((f"scripts.{name}",) for name in generate) + tuple(
        (f"scripts.{name}", "--check") for name in verify
    )


def execution_commands(profile: str) -> tuple[tuple[str, ...], ...]:
    """Coalesce adjacent canonical generators, never checks or separated phases."""
    plan = commands_for(profile)
    result = []
    i = 0
    pair = (("scripts.build_verified_catalog",), ("scripts.publish_catalog_v2",))
    while i < len(plan):
        if plan[i:i+2] == pair:
            with_editorial = plan[i+2:i+3] == (("scripts.publish_work_editorial",),)
            result.append(("scripts.publish_core_snapshot", "--with-editorial")
                          if with_editorial else ("scripts.publish_core_snapshot",))
            i += 3 if with_editorial else 2
        else:
            result.append(plan[i])
            i += 1
    return tuple(result)


def finalize(profile: str) -> None:
    for command in execution_commands(profile):
        print(f"[catalog:{profile}] python -m {' '.join(command)}", flush=True)
        subprocess.run([sys.executable, "-m", *command], cwd=ROOT, check=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", required=True, choices=PROFILES)
    args = parser.parse_args()
    finalize(args.profile)


if __name__ == "__main__":
    main()
