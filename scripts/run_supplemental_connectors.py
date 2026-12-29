"""Execute registered supplemental capabilities in deterministic phases.

This is a transitional wrapper around existing collectors. It neither
allocates canonical IDs nor introduces new HTTP behavior.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import sys
import time

from opera_atlas.supplemental.contract import PHASES
from opera_atlas.supplemental.registry import ADAPTERS
from scripts.daily_ingest import _write_atomic

ROOT = Path(__file__).resolve().parents[1]


def validate(adapters):
    order = {}
    seen_adapters = set()
    for adapter in adapters:
        if adapter.key in seen_adapters:
            raise ValueError("duplicate supplemental adapter")
        seen_adapters.add(adapter.key)
        for capability in adapter.capabilities:
            if capability.key in order or capability.phase not in PHASES:
                raise ValueError("invalid or duplicate capability")
            phase = PHASES.index(capability.phase)
            if any(key not in order or order[key] > phase for key in capability.requires):
                raise ValueError("unknown or forward supplemental dependency")
            order[capability.key] = phase
        for phase, paths in adapter.outputs:
            if phase not in PHASES or any(
                not path.startswith(("data/", "public/catalog/")) or ".." in Path(path).parts
                or Path(path).suffix != ".json" for path in paths):
                raise ValueError("invalid supplemental checkpoint output")


def execute(phase, state, *, adapters=ADAPTERS, runner=subprocess.run, save=lambda _: None):
    validate(adapters)
    results = state["results"]
    for adapter in adapters:
        for unit in adapter.capabilities:
            if unit.phase != phase:
                continue
            start = time.monotonic()
            failed_dependencies = [key for key in unit.requires if results.get(key, {}).get("outcome") != "success"]
            outcome, reason = "success", None
            if failed_dependencies:
                outcome, reason = "skipped_dependency", ",".join(failed_dependencies)
            else:
                print(f"::group::{adapter.key} / {unit.key}", flush=True)
                try:
                    result = runner([sys.executable, "-m", unit.module, *unit.args],
                                    cwd=ROOT, timeout=unit.timeout, check=False)
                    if result.returncode:
                        outcome, reason = "failed", f"exit_{result.returncode}"
                except subprocess.TimeoutExpired:
                    outcome, reason = "timeout", "time_budget_exceeded"
                finally:
                    print("::endgroup::", flush=True)
            record = {"adapter": adapter.key, "phase": phase, "outcome": outcome,
                      "duration_ms": round((time.monotonic()-start)*1000)}
            if reason:
                record["reason"] = reason
            results[unit.key] = record
            save(state)
            print(json.dumps({"capability": unit.key, **record}), flush=True)
            if outcome in ("failed", "timeout"):
                if not unit.optional:
                    raise RuntimeError(f"Required supplemental capability failed: {unit.key}")
                print(f"::warning::Supplemental connector {adapter.key}: {unit.key} ({reason})", flush=True)
    return state


def output_paths(phase, adapters=ADAPTERS):
    validate(adapters)
    return sorted({path for adapter in adapters for checkpoint_phase, paths in adapter.outputs
                   if phase == checkpoint_phase for path in paths})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", choices=PHASES, required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--state", type=Path)
    mode.add_argument("--stage-outputs", action="store_true")
    args = parser.parse_args()
    if args.stage_outputs:
        paths = [p for p in output_paths(args.phase) if (ROOT/p).is_file()]
        if paths:
            subprocess.run(["git", "add", "--", *paths], cwd=ROOT, check=True)
        return
    state = json.loads(args.state.read_text()) if args.state.exists() else {"schema_version": 1, "results": {}}
    if state.get("schema_version") != 1 or not isinstance(state.get("results"), dict):
        raise ValueError("invalid supplemental run state")
    execute(args.phase, state, save=lambda value: _write_atomic(args.state, value))


if __name__ == "__main__":
    main()
