"""Safely publish a validated catalog commit despite concurrent main updates.

Never force-push or replay stale catalog changes over newer source/code.
A concurrent commit touching no inputs/outputs may be rebased after validation.
Canonical publication remains strict; source-health checkpoints can rebase
across disjoint canonical data commits without replaying stale source outputs.
A substantive concurrent update is deferred to its own/new scheduled refresh.
"""
from __future__ import annotations
import os
import subprocess
import sys
from pathlib import Path

SENSITIVE_PREFIXES=(
    "data/","public/catalog/","scripts/","opera_atlas/","tests/",
    ".github/","site/work-synopses.json","site/work-history.json",
    "site/performances.json",
)

# These are observations of the pipeline/public site, not inputs to source
# identity, canonical facts, or editorial publication. Exact paths only.
# Same-file concurrent updates are still deferred below.
OBSERVATIONAL_OUTPUTS = frozenset({
    "data/pipeline-publication-observations.json",
    "public/catalog/pipeline-operations-health.json",
    "public/catalog/live-publication-health.json",
    "public/catalog/composer-media-publication.json",
})

def source_affecting(paths:list[str])->bool:
    return any(path not in OBSERVATIONAL_OUTPUTS and path.startswith(SENSITIVE_PREFIXES)
               for path in paths)

# A source-health checkpoint contains ONLY the below diagnostic artifacts.
# Canonical productions and unrelated venue metadata can advance on main
# without invalidating the already-verified official HTTP observations.
# Changes to the scanner, source configuration, adapters, or diagnostic
# outputs are NOT safe to replay and require a fresh scan.
SOURCE_HEALTH_OUTPUTS=(
    "data/season-index-health.json",
    "data/season-index-candidates.json",
    "public/catalog/season-index-candidates.json",
    "public/catalog/source-automation.json",
    "public/catalog/season-lifecycle.json",
)
SOURCE_HEALTH_INPUT_PREFIXES=(
    "data/season-index-config.json",
    "data/season-lifecycle-policy.json",
    "data/evergreen-reusability-audit.json",
    "data/daily-source-config.json",
    "data/venue-directory.json",
    "scripts/",
    "opera_atlas/",
    ".github/workflows/refresh-source-health.yml",
)

# These inputs can change without invalidating the HTTP observations, but
# require rebuilding the diagnostic feed on current main before publication.
SOURCE_HEALTH_DIAGNOSTIC_DEPENDENCIES=(
    "data/catalog-source-health.json", "data/san-carlo-secondary-health.json",
    "data/san-carlo-canonical-review-health.json", "data/candidate-detail-evidence.json",
    "site/performances.json", "data/season-rollover-health.json",
    "data/season-successor-coverage.json",
)

# These orchestration/report/recovery wrappers never fetch or interpret
# season-index pages. Explicit exclusions only; unknown code is conservative.
# Public-route audit and transport/recovery helpers do not change discovery
# or detail parsing. Keep this explicit allowlist shared by both replay paths.
EVIDENCE_NON_INPUT_FILES = frozenset({
    "scripts/audit_public_atlas.py",
    "scripts/push_live_publication_audit.py",
    "scripts/pipeline_operations_health.py",
    "scripts/push_pipeline_operations_health.py",
    "scripts/safe_push_catalog.py",
    "scripts/recover_source_evidence.py",
})
SOURCE_HEALTH_NON_SCANNER_FILES = EVIDENCE_NON_INPUT_FILES | frozenset({
    "scripts/acquisition_job_summary.py",
    "scripts/run_supplemental_connectors.py",
    "scripts/reviewed_migrations.py",
    "scripts/replay_source_health.py",
    "scripts/replay_detail_checkpoint.py",
    "scripts/recover_source_evidence.py",
    "scripts/safe_push_catalog.py",
})
SOURCE_HEALTH_NON_SCANNER_PREFIXES = ("opera_atlas/supplemental/",)

def source_health_input(path: str) -> bool:
    return (path.startswith(SOURCE_HEALTH_INPUT_PREFIXES)
            and path not in SOURCE_HEALTH_NON_SCANNER_FILES
            and not path.startswith(SOURCE_HEALTH_NON_SCANNER_PREFIXES))

def source_health_conflicting(paths:list[str])->bool:
    return any(path in SOURCE_HEALTH_OUTPUTS or
               path in SOURCE_HEALTH_DIAGNOSTIC_DEPENDENCIES or
               source_health_input(path)
               for path in paths)

def git(repo:Path,*args:str,check:bool=True)->subprocess.CompletedProcess:
    call=subprocess.run(["git",*args],cwd=repo,encoding="utf-8",
                        text=True,capture_output=True,check=False)
    if check and call.returncode:
        raise RuntimeError(f"git {args[0]} failed: {call.stderr.strip()}")
    return call

def safe_push(repo:Path,*,verify=None,max_attempts:int=3,
              conflict_checker=source_affecting)->str:
    """Return 'published' or 'deferred'; raise on nonrecoverable errors.

    A deferred push is *not* a publication claim. The newer main push and
    scheduled daily job independently rebuild the canonical JSON.
    """
    if max_attempts<1:raise ValueError("invalid retry count")
    repo=Path(repo)
    for attempt in range(max_attempts):
        push=git(repo,"push","origin","HEAD:main",check=False)
        if push.returncode==0:return "published"
        git(repo,"fetch","origin","main")
        head=git(repo,"rev-parse","HEAD").stdout.strip()
        upstream=git(repo,"rev-parse","origin/main").stdout.strip()
        # A network error after a successful push must not create a second
        # data commit or be reported as a conflict.
        if git(repo,"merge-base","--is-ancestor",head,upstream,
               check=False).returncode==0:
            return "published"
        base=git(repo,"rev-parse","HEAD^").stdout.strip()
        if git(repo,"merge-base","--is-ancestor",base,upstream,
               check=False).returncode!=0:
            # A prior checkpoint or another writer can create multiple local
            # commits while main advances. This is a stale output, *not* an
            # irrecoverable git failure. Never replay the outdated catalog:
            # allow the workflow's retry dispatch to build on current main.
            print("::warning::Catalog push deferred: publication history "
                  "diverged after concurrent changes; refresh latest main.")
            return "deferred"
        changed=git(repo,"diff","--name-only",base,upstream).stdout.splitlines()
        local_paths=git(repo,"diff","--name-only",base,head).stdout.splitlines()
        if set(local_paths).intersection(changed):
            print("::warning::Catalog push deferred: concurrent writer modified "
                  "the same output; regenerate from latest main.")
            return "deferred"
        if conflict_checker(changed):
            print("::warning::Catalog push deferred: upstream source or canonical "
                  "data changed; a newer or scheduled refresh will rebuild.")
            return "deferred"
        # The acquisition deliberately stages only a subset of its outputs at
        # each checkpoint. A rebase here would fail on remaining tracked changes.
        # Keep all evidence intact for later checkpoints and recovery; never
        # stash, discard, or implicitly stage those unfinished outputs.
        if git(repo,"status","--porcelain","--untracked-files=no").stdout.strip():
            print("::warning::Catalog push deferred: checkpoint has pending "
                  "tracked changes; preserve them for evidence recovery.")
            return "deferred"
        # Safe: only docs or unrelated site assets changed upstream. Rebase
        # the generated commit and validate the resulting tree before retry.
        git(repo,"rebase","origin/main")
        if verify is not None:verify(repo)
    raise RuntimeError("catalog push failed after bounded retries")

def validate_after_rebase(repo:Path):
    tasks=[
        [sys.executable,"-m","unittest","discover","-s","tests","-v"],
        [sys.executable,"-m","scripts.build_verified_catalog","--check"],
        [sys.executable,"-m","scripts.publish_catalog_v2","--check"],
        [sys.executable,"-m","scripts.publish_work_editorial","--check"],
    ]
    for task in tasks:
        completed=subprocess.run(task,cwd=repo,check=False)
        if completed.returncode:
            raise RuntimeError("rebased catalog failed canonical validation")

def main(argv:list[str]|None=None):
    args = [] if argv is None else argv
    source_health = args == ["--source-health"]
    if args and not source_health:
        raise SystemExit("usage: python -m scripts.safe_push_catalog [--source-health]")
    # The long acquisition can have several later local checkpoint commits.
    # Once a substantive divergence was detected, let its single recovery
    # job reconcile those observations against latest main. Other workflows
    # (including the recovery job itself) retain independent bounded pushes.
    consolidate=(not source_health and
                 os.environ.get("ATLAS_DEFER_REMAINING_CHECKPOINTS")=="true")
    env_file=os.environ.get("GITHUB_ENV")
    if consolidate and os.environ.get("ATLAS_CHECKPOINT_PUSH_DEFERRED")=="true":
        result="deferred"
        print("::notice::Checkpoint retained locally for evidence recovery; "
              "skipping another push after earlier divergence.")
    else:
        result=safe_push(Path.cwd(),verify=validate_after_rebase,
                         conflict_checker=(source_health_conflicting
                                           if source_health else source_affecting))
        if consolidate and result=="deferred" and env_file:
            with open(env_file,"a",encoding="utf-8") as stream:
                stream.write("ATLAS_CHECKPOINT_PUSH_DEFERRED=true\n")
    print(f"Catalog push result: {result}")
    output=os.environ.get("GITHUB_OUTPUT")
    if output:
        with open(output,"a",encoding="utf-8") as stream:
            stream.write(f"deferred={str(result == 'deferred').lower()}\n")
if __name__=="__main__":
    main(sys.argv[1:])
