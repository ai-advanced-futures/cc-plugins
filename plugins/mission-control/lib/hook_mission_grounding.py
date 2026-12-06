# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
# plugins/mission-control/lib/hook_mission_grounding.py
"""Mission grounding helper for hook handlers.

Follows the hook_session_recovery.py pattern:
- testable Python function returning a dict
- __main__ block for shell consumption (pipe-delimited output)

__main__ argv contract:
  argv[1] = state_path  (path to execution-state.yaml)
  argv[2] = heartbeat_path  (path to .heartbeat file)
  argv[3] = intent  (grounding | check-in | alert | recover)

Output format (pipe-delimited, 5 fields):
  drift_confidence|dpo_id|mission_goal|grounding_text|warnings(||delimited)
"""
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

import yaml

STALE_THRESHOLD_MINUTES = 30
GOAL_EXCERPT_LEN = 60


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _parse_timestamp(ts) -> datetime | None:
    if ts is None:
        return None
    if isinstance(ts, datetime):
        return ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)
    try:
        return datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    except (ValueError, TypeError):
        return None


def compute_grounding_block(
    state_path: str,
    heartbeat_path: str,
    intent: str,
) -> dict:
    """Compute drift confidence and grounding text from mission state.

    Returns a dict with keys:
        drift_confidence  — HIGH | MEDIUM | LOW | NONE | UNKNOWN
        dpo_id            — current DPO number as string (may be empty)
        mission_goal      — goal excerpt (may be empty)
        grounding_text    — formatted block for additionalContext injection
        warnings          — list of warning strings
    """
    warnings = []
    state_dir = Path(state_path).parent

    state = None
    try:
        if os.path.isfile(state_path):
            with open(state_path) as f:
                state = yaml.safe_load(f)
    except Exception:
        warnings.append("State file unreadable")

    if not state or not isinstance(state, dict):
        return {
            "drift_confidence": "UNKNOWN",
            "dpo_id": "",
            "mission_goal": "",
            "grounding_text": (
                "MISSION-CONTROL: State unreadable — run /mission-control:recover"
            ),
            "warnings": warnings,
        }

    dpo_id = str(state.get("current_dpo", ""))
    goal = str((state.get("mission") or {}).get("goal", ""))
    goal_excerpt = (goal[:GOAL_EXCERPT_LEN] + "…") if len(goal) > GOAL_EXCERPT_LEN else goal
    prog = state.get("progress", {})
    dpos_completed = prog.get("dpos_completed", 0)
    dpos_total = prog.get("dpos_total", 0)
    pct = f" ({int(dpos_completed / dpos_total * 100)}%)" if dpos_total > 0 else ""
    progress_str = f"{dpos_completed}/{dpos_total}{pct}"

    confidence = "NONE"

    started_path = state_dir / ".session-started"
    grounded_path = state_dir / ".session-grounded"
    if started_path.exists() and grounded_path.exists():
        try:
            started_data = yaml.safe_load(started_path.read_text()) or {}
            grounded_data = yaml.safe_load(grounded_path.read_text()) or {}
            started_ts = _parse_timestamp(started_data.get("timestamp"))
            grounded_ts = _parse_timestamp(grounded_data.get("timestamp"))
            if started_ts and grounded_ts and started_ts > grounded_ts:
                confidence = "HIGH"
                warnings.append(
                    "Session anchor mismatch: .session-started is newer than .session-grounded"
                )
        except Exception:
            pass
    elif started_path.exists() and not grounded_path.exists():
        confidence = "LOW"
        warnings.append(".session-grounded not found — orchestrator may not have started DPO")

    if confidence == "NONE" and state.get("status") == "executing_dpo":
        try:
            if os.path.isfile(heartbeat_path):
                with open(heartbeat_path) as f:
                    hb_data = yaml.safe_load(f)
                if hb_data and "timestamp" in hb_data:
                    hb_ts = _parse_timestamp(hb_data["timestamp"])
                    now = _now()
                    if hb_ts and (now - hb_ts) > timedelta(minutes=STALE_THRESHOLD_MINUTES):
                        confidence = "MEDIUM"
                        warnings.append(
                            f"Heartbeat is stale ({int((now - hb_ts).total_seconds() / 60)}min) "
                            "— mission may have been interrupted"
                        )
            elif confidence == "NONE":
                confidence = "LOW"
                warnings.append("No heartbeat file found — heartbeat hook may not be running")
        except Exception:
            pass

    ts = _now().strftime("%H:%M:%S UTC")
    grounding_text = _build_grounding_text(intent, dpo_id, progress_str, goal_excerpt, ts, confidence)

    return {
        "drift_confidence": confidence,
        "dpo_id": dpo_id,
        "mission_goal": goal_excerpt,
        "grounding_text": grounding_text,
        "warnings": warnings,
    }


def _build_grounding_text(
    intent: str,
    dpo_id: str,
    progress_str: str,
    goal_excerpt: str,
    ts: str,
    confidence: str,
) -> str:
    if intent == "check-in":
        return (
            f"[MC CHECK-IN {ts}] DPO-{dpo_id} | {progress_str} | {goal_excerpt}\n"
            f"Continue with mission-control:execute"
        )
    if intent in ("grounding", "alert") and confidence in ("HIGH", "MEDIUM"):
        return (
            f"MISSION-CONTROL ACTIVE [{ts}] | DPO-{dpo_id}/{progress_str} | {goal_excerpt}\n"
            f"Drift detected ({confidence}). Invoke Skill(\"mission-control:execute\") to re-engage.\n"
            f"If unsure of current state: Skill(\"mission-control:recover\")"
        )
    if intent == "recover":
        return (
            f"MISSION SITREP [{ts}]\n"
            f"DPO: {dpo_id} | Progress: {progress_str}\n"
            f"Goal: {goal_excerpt}\n"
            f"Drift: {confidence}"
        )
    # Default: compact grounding block (intent=grounding, NONE/LOW confidence)
    return (
        f"MISSION-CONTROL ACTIVE [{ts}] | DPO-{dpo_id} | {progress_str} | {goal_excerpt}\n"
        f"Use /mission-control:execute to continue. "
        f"Use /mission-control:recover if unsure."
    )


if __name__ == "__main__":
    import sys

    if len(sys.argv) >= 4:
        result = compute_grounding_block(
            state_path=sys.argv[1],
            heartbeat_path=sys.argv[2],
            intent=sys.argv[3],
        )
        # Optional argv[4]: print a single field by name instead of the full
        # pipe-delimited envelope.  Avoids grounding_text truncation when the
        # text itself contains '|' separators (see T1-1 fix).
        if len(sys.argv) >= 5:
            field = sys.argv[4]
            if field in result:
                print(result[field])
                sys.exit(0)
        warn_str = "||".join(result["warnings"]) if result["warnings"] else ""
        print(
            f"{result['drift_confidence']}|{result['dpo_id']}"
            f"|{result['mission_goal']}|{result['grounding_text']}|{warn_str}"
        )
        sys.exit(0)
    else:
        print(
            f"Usage: {sys.argv[0]} <state_path> <heartbeat_path> <intent> [field]",
            file=sys.stderr,
        )
        sys.exit(1)
