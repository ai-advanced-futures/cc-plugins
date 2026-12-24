# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Deterministic critical-DoD override for the validate stage.

Sole writer of validate/stage-signal.json. Invoked by eval-agent after it emits
dod_eval.json (LLM judgment) and eval-agent-signal.json (intermediate fields).
Computes critical_failures from severity-tagged DoD criteria and forces
overall_pass=False when any critical criterion fails, overriding LLM optimism.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def compute_critical_failures(dod_eval: dict, dod_definition: dict) -> list[str]:
    """Return IDs of failed criteria tagged severity=critical.

    `dod_eval` matches the eval-agent output shape: {"criteria_results":
    [{"criterion_id", "passed", "evidence"}, ...], ...}. `dod_definition`
    matches the dod-generator output shape: {"criteria": [{"id", "severity",
    ...}, ...]}.
    """
    severity_by_id = {
        c["id"]: c.get("severity", "normal")
        for c in dod_definition.get("criteria", [])
    }
    failures: list[str] = []
    for result in dod_eval.get("criteria_results", []):
        cid = result.get("criterion_id")
        if cid is None:
            continue
        if not result.get("passed", True) and severity_by_id.get(cid, "normal") == "critical":
            failures.append(cid)
    return failures


def merge(
    dod_eval_path: Path,
    dod_def_path: Path,
    eval_signal_path: Path,
    out_path: Path,
) -> None:
    """Merge LLM eval output with deterministic critical-DoD override."""
    dod_eval = json.loads(Path(dod_eval_path).read_text())
    dod_def = json.loads(Path(dod_def_path).read_text())
    eval_signal = json.loads(Path(eval_signal_path).read_text())

    critical_failures = compute_critical_failures(dod_eval, dod_def)
    llm_pass = bool(dod_eval.get("overall_pass", True))
    overall_pass = llm_pass and not critical_failures

    merged = dict(eval_signal)
    merged["overall_pass"] = overall_pass
    merged["critical_failures"] = critical_failures

    Path(out_path).write_text(json.dumps(merged, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dod-eval", required=True, type=Path)
    parser.add_argument("--dod-def", required=True, type=Path)
    parser.add_argument("--eval-signal", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    merge(args.dod_eval, args.dod_def, args.eval_signal, args.out)


if __name__ == "__main__":
    sys.dont_write_bytecode = True  # the import writes no cache file into the plugin folder
    import caller_folder
    caller_folder.enter()
    main()
