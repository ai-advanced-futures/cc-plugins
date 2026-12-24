# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
"""Comparison-integration plan pattern validator.

Scans a mission plan YAML for DPO steps that contain comparison signals
but lack downstream integration signals. Emits violations as JSON.
Exit code is 0 — advisory only, never blocks execution. It is 1 only for an unknown caller folder.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import yaml

_COMPARISON_SIGNALS = re.compile(
    r"compare|comparison|diff\s+against|vs\.?\s+|against\s+|"
    r"archive\.before\.reading|check\s+against",
    re.IGNORECASE,
)

_INTEGRATION_SIGNALS = re.compile(
    r"integrate|merge\s+carry\-forward|incorporate|apply\s+carry\-forward|"
    r"update\s+primary|close\s+the\s+loop|single\s+source\s+of\s+truth|fold\s+into",
    re.IGNORECASE,
)


def _step_text(step: dict) -> str:
    return f"{step.get('name', '')} {step.get('action', '')}"


def validate_plan(plan: dict) -> dict:
    """Scan plan for comparison-integration pattern violations.

    Returns dict with violations list and summary counts.
    """
    violations: list[dict] = []
    comparison_steps_found = 0
    integration_steps_found = 0

    dpos = plan.get("dpos", [])

    # Flatten all steps across all DPOs with their DPO index
    all_steps: list[tuple[int, dict]] = []
    for dpo_idx, dpo in enumerate(dpos):
        for step in dpo.get("steps", []):
            all_steps.append((dpo_idx, step))

    # Count integration steps
    for _, step in all_steps:
        if _INTEGRATION_SIGNALS.search(_step_text(step)):
            integration_steps_found += 1

    # Check each comparison step for a downstream integration step
    for flat_idx, (dpo_idx, step) in enumerate(all_steps):
        text = _step_text(step)
        if not _COMPARISON_SIGNALS.search(text):
            continue
        comparison_steps_found += 1

        downstream = all_steps[flat_idx + 1:]
        has_integration = any(
            _INTEGRATION_SIGNALS.search(_step_text(s)) for _, s in downstream
        )

        if not has_integration:
            violations.append({
                "dpo_index": dpo_idx,
                "step_id": step.get("id", ""),
                "step_name": step.get("name", ""),
                "finding": "comparison_without_integration",
                "message": (
                    f"Step {step.get('id', '?')} has comparison signals "
                    "but no downstream integration step"
                ),
            })

    return {
        "violations": violations,
        "comparison_steps_found": comparison_steps_found,
        "integration_steps_found": integration_steps_found,
        "clean": len(violations) == 0,
    }


def main() -> None:
    if len(sys.argv) < 2:
        print(json.dumps({"error": "Usage: plan_pattern_validator.py <plan_yaml_path>"}))
        sys.exit(0)

    plan_path = Path(sys.argv[1])
    if not plan_path.exists():
        print(json.dumps({"error": f"File not found: {plan_path}"}))
        sys.exit(0)

    try:
        plan = yaml.safe_load(plan_path.read_text())
    except Exception as e:
        print(json.dumps({"error": f"Failed to parse YAML: {e}"}))
        sys.exit(0)

    result = validate_plan(plan or {})
    print(json.dumps(result, indent=2))
    sys.exit(0)


if __name__ == "__main__":
    sys.dont_write_bytecode = True  # the import writes no cache file into the plugin folder
    import caller_folder
    caller_folder.enter()
    main()
