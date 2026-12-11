# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml", "ruamel.yaml"]
# ///
# lib/lifecycle_checkpoint_guard.py
"""PreToolUse hook checkpoint enforcer.

Called by write-heartbeat.sh before every Task dispatch.
If any completed checkpoint stage has not been answered, blocks the dispatch.

This is the second enforcement layer for checkpoint gates (Layer 2).
Layer 1 is lifecycle_runner.py refusing to return dispatch_stage until
the checkpoint is answered.

Usage:
    python lifecycle_checkpoint_guard.py --mission-dir <path>
    python lifecycle_checkpoint_guard.py --hook   (the PreToolUse input on stdin)

With --hook the guard has a scope (ADR-072). It checks a start only while the session
dispatches an active mission (dispatch_events.session_mission), and only when the start
is of an agent of dispatch_events.MISSION_AGENTS or carries a dispatch line. A start of decision-agent passes:
it answers the checkpoint.

Outputs JSON to stdout:
    {"allow": true}
    {"allow": false, "message": "..."}

Always exits 0 — errors degrade to {"allow": true} to avoid false-positive blocks.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# I9: Import CHECKPOINT_STAGES from lifecycle_runner so both enforcement
# layers are guaranteed to use the same constant. A divergence would mean
# the hook guard enforces different stages than the Python control plane.
sys.path.insert(0, str(Path(__file__).parent))
from lifecycle_runner import CHECKPOINT_STAGES  # noqa: E402

DECISION_AGENT = "decision-agent"


def check(mission_dir: str) -> dict:
    """Check whether all completed checkpoint stages have been answered.

    Returns {"allow": True} if safe to dispatch, or
    {"allow": False, "message": "..."} if a checkpoint is outstanding.
    """
    mission_path = Path(mission_dir)

    # Find all dpo-*/dpo-lifecycle-state.json files, sorted by dpo index
    state_files = sorted(
        mission_path.glob("dpo-*/dpo-lifecycle-state.json"),
        key=lambda p: _dpo_index_from_path(p),
    )
    if not state_files:
        return {"allow": True}

    # Check ALL DPOs — block if any has an unanswered checkpoint.
    # Checking only state_files[-1] (highest index) would allow a lower-index
    # DPO's unanswered checkpoint to be silently bypassed when DPOs run in parallel.
    for state_path in state_files:
        # An ended DPO (its completion flag, as dpo_step writes it) waits for no answer.
        flag = state_path.parent / "completion_flags" / f"dpo{_dpo_index_from_path(state_path)}.done"
        if flag.is_file():
            continue
        try:
            state = json.loads(state_path.read_text())
        except Exception as e:
            print(
                f"[lifecycle_checkpoint_guard] WARNING: could not read {state_path}: {e}",
                file=sys.stderr,
            )
            continue  # Skip unreadable state files — don't false-positive block

        try:
            current_stage = state.get("current_stage")
            if not current_stage:
                continue  # No active stage for this DPO, nothing to gate

            completed = set(state.get("completed_stages", []))
            answered = {cp["checkpoint"] for cp in state.get("checkpoints_answered", [])}

            # Block if any completed checkpoint stage has not been answered
            for stage in CHECKPOINT_STAGES:
                if stage in completed and stage not in answered:
                    dpo_name = state_path.parent.name  # e.g. "dpo-001"
                    return {
                        "allow": False,
                        "message": (
                            f"[lifecycle-guard] Checkpoint required: '{stage}' in {dpo_name} "
                            f"stage completed but checkpoint not yet answered. "
                            f"Run dpo_step.py step for that DPO: it asks the question, or starts "
                            f"decision-agent, before any other start."
                        ),
                    }
        except Exception as e:
            print(
                f"[lifecycle_checkpoint_guard] WARNING: unexpected error processing {state_path}: {e}",
                file=sys.stderr,
            )
            continue  # Skip on error — don't false-positive block

    return {"allow": True}


def guarded_mission(payload: dict) -> Path | None:
    """The mission whose checkpoints hold this start, or None when the guard does not apply."""
    import dispatch_events  # noqa: PLC0415
    import dispatch_line  # noqa: PLC0415

    if not isinstance(payload, dict) or payload.get("tool_name") not in dispatch_events.START_TOOLS:
        return None
    tool_input = _g1 if isinstance(_g1 := payload.get("tool_input"), dict) else {}
    agent = _g2 if isinstance(_g2 := tool_input.get("subagent_type"), str) else ""
    if DECISION_AGENT in agent.lower():
        return None
    prompt = _g3 if isinstance(_g3 := tool_input.get("prompt"), str) else ""
    ns = dispatch_events.NAMESPACE
    mission_agent = agent.startswith(ns) and agent[len(ns):] in dispatch_events.MISSION_AGENTS
    if not mission_agent and dispatch_line.parse(prompt) is None:
        return None
    return dispatch_events.session_mission(payload.get("cwd") or ".", payload.get("session_id"))


def check_start(payload: dict) -> dict:
    """check() of the mission that guarded_mission names; allow when there is none."""
    mission = guarded_mission(payload)
    return check(str(mission)) if mission is not None else {"allow": True}


def _dpo_index_from_path(p: Path) -> int:
    """Extract numeric dpo index from path like .mission-001/dpo-3/..."""
    try:
        return int(p.parent.name.split("-")[-1])
    except (ValueError, IndexError):
        return 0


def main() -> None:
    parser = argparse.ArgumentParser(
        description="PreToolUse checkpoint gate — blocks Task if checkpoint unanswered"
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--mission-dir", help="Path to .mission-NNN/ directory")
    group.add_argument("--hook", action="store_true",
                       help="Read the PreToolUse input on stdin and check it in scope")
    args = parser.parse_args()

    if args.hook:
        try:
            payload = json.loads(sys.stdin.read() or "{}")
        except ValueError:
            payload = {}
        try:
            result = check_start(payload)
        except Exception as e:  # an error must not block a start
            print(f"[lifecycle_checkpoint_guard] WARNING: {e}", file=sys.stderr)
            result = {"allow": True}
    else:
        result = check(args.mission_dir)
    print(json.dumps(result))


if __name__ == "__main__":
    main()
