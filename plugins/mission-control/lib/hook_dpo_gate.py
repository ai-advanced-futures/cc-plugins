# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
# plugins/mission-control/lib/hook_dpo_gate.py
"""DPO transition gate validator and radio check message builder.

Called by write-checkpoint.sh (HE-1) after every execution-state.yaml write.

detect_dpo_transition(): reads previous CHECKPOINT.yaml, compares to new
execution-state.yaml, checks eval gate file if DPO advanced.

build_radio_check_message(): builds compact Tier 1 radio check for message field.

__main__ argv contract:
  argv[1] = state_path      (path to execution-state.yaml)
  argv[2] = checkpoint_path (path to CHECKPOINT.yaml)
  argv[3] = state_dir       (path to .mission-NNN/)

Output format (pipe-delimited, 4 fields):
  transitioned|gate_warning|prev_dpo|new_dpo
"""
import os
from pathlib import Path

import yaml
from dpo_path_resolver import DPONotFoundError, resolve_dpo_dir

GOAL_EXCERPT_LEN = 60


def _load_yaml(path: str) -> dict | None:
    """Load and return YAML dict from path, or None on any error."""
    try:
        if os.path.isfile(path):
            with open(path) as f:
                data = yaml.safe_load(f)
            if data and isinstance(data, dict):
                return data
    except Exception:
        pass
    return None


def detect_dpo_transition(
    state_path: str,
    checkpoint_path: str,
    state_dir: str,
) -> dict:
    """Detect if current_dpo advanced and validate the eval gate.

    Reads checkpoint_path for the PREVIOUS current_dpo BEFORE it is overwritten.
    Reads state_path for the NEW current_dpo (already written by Write tool).

    Returns dict with:
        transitioned  — bool
        prev_dpo      — int (previous DPO, or 0 if unknown)
        new_dpo       — int (new DPO)
        gate_warning  — str (non-empty if eval gate missing)
    """
    prev_dpo = None
    new_dpo = 0

    prev_data = _load_yaml(checkpoint_path)
    if prev_data is not None:
        prev_dpo = int(prev_data.get("current_dpo", 0))

    new_data = _load_yaml(state_path)
    if new_data is None:
        return {"transitioned": False, "prev_dpo": 0, "new_dpo": 0, "gate_warning": ""}
    new_dpo = int(new_data.get("current_dpo", 0))

    if prev_dpo is None or new_dpo <= prev_dpo:
        return {"transitioned": False, "prev_dpo": prev_dpo or 0, "new_dpo": new_dpo, "gate_warning": ""}

    gate_warning = ""
    mission_dir = Path(state_dir)
    try:
        # ADR-045 I-6: use resolver for canonical dpo-{N}-suffix/ layout.
        eval_path = resolve_dpo_dir(mission_dir, prev_dpo) / "stages" / "validate" / "dod_eval.json"
    except DPONotFoundError:
        # Fallback tier-1: DPO folder absent entirely (pre-ADR-023 mission).
        eval_path = mission_dir / f"dpo{prev_dpo}-sim/dod_eval.json"
    if not eval_path.exists():
        # Fallback tier-2: canonical folder present but stages/validate tree not built yet
        # (v3.13+ staging layout was introduced after the mission started).
        eval_path = mission_dir / f"dpo{prev_dpo}-sim/dod_eval.json"
    if not eval_path.exists():
        gate_warning = (
            f"WARNING: DPO-{prev_dpo} transitioned without eval gate "
            f"({eval_path}) — run /mission-control:recover"
        )

    return {
        "transitioned": True,
        "prev_dpo": prev_dpo,
        "new_dpo": new_dpo,
        "gate_warning": gate_warning,
    }


def build_radio_check_message(state: dict) -> str:
    """Build compact Tier 1 radio check text for the message field.

    Surfaces PARTIAL verdict and skipped stages from the last completed DPO
    when present, so the status bar reflects incomplete execution paths.
    """
    dpo_id = state.get("current_dpo", "?")
    goal = str((state.get("mission") or {}).get("goal", ""))
    goal_excerpt = (goal[:GOAL_EXCERPT_LEN] + "…") if len(goal) > GOAL_EXCERPT_LEN else goal
    prog = state.get("progress") or {}
    dc = prog.get("dpos_completed", 0)
    dt = prog.get("dpos_total", 0)
    pct = f" ({int(dc / dt * 100)}%)" if dt > 0 else ""

    parts = [f"[MC] DPO-{dpo_id} active", f"{dc}/{dt}{pct}", goal_excerpt, "use recover if unsure"]

    # Surface PARTIAL verdict and skipped stages from the last completed DPO
    dpos = state.get("dpos") or []
    last_dpo = dpos[-1] if dpos else {}
    if last_dpo.get("decision") == "PARTIAL":
        parts.append("⚠ PARTIAL verdict — remediation DPO appended")
    if last_dpo.get("skipped_stages"):
        skipped = [s["stage"] if isinstance(s, dict) else str(s) for s in last_dpo["skipped_stages"]]
        parts.append(f"Skipped: {', '.join(skipped)}")

    return " | ".join(parts)


if __name__ == "__main__":
    import sys

    if len(sys.argv) >= 2 and sys.argv[1] == "--radio-check":
        if len(sys.argv) < 3:
            print(f"Usage: {sys.argv[0]} --radio-check <state_path>", file=sys.stderr)
            sys.exit(1)
        try:
            with open(sys.argv[2]) as f:
                state = yaml.safe_load(f) or {}
            print(build_radio_check_message(state))
        except Exception:
            print("[MC] Mission state active")
        sys.exit(0)
    elif len(sys.argv) >= 4:
        result = detect_dpo_transition(
            state_path=sys.argv[1],
            checkpoint_path=sys.argv[2],
            state_dir=sys.argv[3],
        )
        print(f"{result['transitioned']}|{result['gate_warning']}|{result['prev_dpo']}|{result['new_dpo']}")
        sys.exit(0)
    else:
        print(f"Usage: {sys.argv[0]} <state_path> <checkpoint_path> <state_dir>", file=sys.stderr)
        print(f"       {sys.argv[0]} --radio-check <state_path>", file=sys.stderr)
        sys.exit(1)
