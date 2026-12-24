# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
# lib/get_dpo_gates.py
"""DPO slice reader — returns executor + pre/post gates for a single DPO.

Outputs ~400 tokens of JSON. Used by orchestrator before each DPO execution
to preserve the thin coordinator context budget.

Exit codes:
  0 — success (stdout is JSON)
  1 — unknown DPO id
  2 — plan file not found or unreadable, or an unknown caller folder
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import yaml


def get_dpo_slice(plan_path: Path, dpo_id: str) -> dict:
    """Read plan.yaml and return gate slice for the given DPO id."""
    if not plan_path.exists():
        raise FileNotFoundError(f"Plan file not found: {plan_path}")

    plan = yaml.safe_load(plan_path.read_text()) or {}

    if dpo_id not in plan:
        raise KeyError(f"DPO '{dpo_id}' not found in plan")

    dpo = plan[dpo_id]

    # Legacy plan — no gates_enriched field
    if "gates_enriched" not in dpo:
        return {
            "legacy": True,
            "name": dpo.get("name", ""),
            "executor": dpo.get("executor", {}),
            "pre_gates": [],
            "post_gates": [],
        }

    # Unenriched DPO (gates_enriched: false) — return empty gates
    if not dpo.get("gates_enriched"):
        return {
            "name": dpo.get("name", ""),
            "dpo_type": dpo.get("dpo_type", ""),
            "executor": dpo.get("executor", {}),
            "pre_gates": [],
            "post_gates": [],
            "mission_rigor": dpo.get("mission_rigor", "standard"),
        }

    result = {
        "name": dpo.get("name", ""),
        "dpo_type": dpo.get("dpo_type", ""),
        "executor": dpo.get("executor", {}),
        "pre_gates": dpo.get("pre_gates", []),
        "post_gates": dpo.get("post_gates", []),
        "mission_rigor": dpo.get("mission_rigor", "standard"),
    }

    # Pass through classification_rationale truncated to preserve ~400-token budget
    if "classification_rationale" in dpo:
        rationale = str(dpo["classification_rationale"])
        result["classification_rationale"] = rationale[:200] + "…" if len(rationale) > 200 else rationale

    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Read DPO gate slice from enriched plan")
    parser.add_argument("--plan", required=True, help="Path to enriched plan.yaml")
    parser.add_argument("--dpo-id", required=True, help="DPO identifier")
    args = parser.parse_args()

    try:
        result = get_dpo_slice(Path(args.plan), args.dpo_id)
        print(json.dumps(result, indent=2))
    except FileNotFoundError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(2)
    except KeyError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    sys.dont_write_bytecode = True  # the import writes no cache file into the plugin folder
    import caller_folder
    caller_folder.enter(2)
    main()
