# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
"""Session recovery helper for mission-control hook handlers.

Extracted from the Python heredoc in session-start.sh (lines 64-158) to enable
unit testing.

The heredoc implements 3-source recovery:
  1. Primary: execution-state.yaml  (structured, authoritative)
  2. Backup:  CHECKPOINT.yaml       (compact backup)
  3. None:    source='none', status='clean'

It also checks heartbeat staleness: if the .heartbeat timestamp is older than
STALE_THRESHOLD_MINUTES (30), the status is upgraded to 'interrupted'.

The original heredoc printed pipe-delimited output:
  source|status|goal|mission_status|progress|plan_id|dpos_completed|dpos_total|warnings

This module exposes the same logic as a testable Python function that returns a dict,
and a __main__ block that reproduces the original pipe-delimited output for shell use.
"""
import os
from datetime import datetime, timedelta, timezone

import yaml

STALE_THRESHOLD_MINUTES = 30


def detect_recovery_source(
    primary_path: str,
    backup_path: str,
    heartbeat_path: str,
) -> dict:
    """Determine the recovery source and state from 3-source recovery logic.

    Replicates the Python heredoc in session-start.sh.

    Args:
        primary_path:  Path to execution-state.yaml.
        backup_path:   Path to CHECKPOINT.yaml.
        heartbeat_path: Path to the .heartbeat file.

    Returns:
        A dict with keys:
            source          - "primary" | "backup" | "none"
            status          - "normal" | "degraded" | "interrupted" | "clean"
            goal            - mission goal string (may be empty)
            mission_status  - status field from state file (may be empty)
            progress        - human-readable progress string, e.g. "3/5 (60%)"
            plan_id         - plan_id string (may be empty)
            dpos_completed  - str int
            dpos_total      - str int
            warnings        - list of warning strings
    """
    # --- Check heartbeat staleness ---
    heartbeat_stale = False
    try:
        if os.path.isfile(heartbeat_path):
            with open(heartbeat_path) as f:
                hb_data = yaml.safe_load(f)
            if hb_data and "timestamp" in hb_data:
                ts = hb_data["timestamp"]
                if isinstance(ts, datetime):
                    hb_time = ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)
                else:
                    hb_time = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
                age = datetime.now(timezone.utc) - hb_time
                heartbeat_stale = age > timedelta(minutes=STALE_THRESHOLD_MINUTES)
    except Exception:
        pass

    # --- Defaults ---
    source = "none"
    status = "clean"
    warnings = []
    goal = ""
    mission_status = ""
    progress = ""
    plan_id = ""
    dpos_completed = "0"
    dpos_total = "0"

    # --- Try primary: execution-state.yaml ---
    try:
        if os.path.isfile(primary_path):
            with open(primary_path) as f:
                data = yaml.safe_load(f)
            if data and "plan_id" in data:
                source = "primary"
                status = "normal"
                plan_id = str(data.get("plan_id", ""))
                mission_status = str(data.get("status", "unknown"))
                goal = str(data.get("mission", {}).get("goal", ""))
                prog = data.get("progress", {})
                dc = prog.get("dpos_completed", 0)
                dt = prog.get("dpos_total", 0)
                dpos_completed = str(dc)
                dpos_total = str(dt)
                if dt > 0:
                    pct = int((dc / dt) * 100)
                    progress = f"{dc}/{dt} ({pct}%)"

                if heartbeat_stale:
                    status = "interrupted"
                    warnings.append("Heartbeat is stale - mission may have been interrupted")
    except Exception:
        warnings.append("Primary state file is corrupt")

    # --- Try backup: CHECKPOINT.yaml ---
    if source == "none":
        try:
            if os.path.isfile(backup_path):
                with open(backup_path) as f:
                    data = yaml.safe_load(f)
                if data and "plan_id" in data:
                    source = "backup"
                    status = "degraded"
                    plan_id = str(data.get("plan_id", ""))
                    mission_status = str(data.get("status", "unknown"))
                    goal = str(data.get("mission_goal", ""))
                    dc = data.get("dpos_completed", 0)
                    dt = data.get("dpos_total", 0)
                    dpos_completed = str(dc)
                    dpos_total = str(dt)
                    if dt > 0:
                        pct = int((dc / dt) * 100)
                        progress = f"{dc}/{dt} ({pct}%)"
                    warnings.append("Recovered from backup checkpoint - primary state unavailable")
        except Exception:
            warnings.append("Backup state file is also corrupt")

    return {
        "source": source,
        "status": status,
        "goal": goal,
        "mission_status": mission_status,
        "progress": progress,
        "plan_id": plan_id,
        "dpos_completed": dpos_completed,
        "dpos_total": dpos_total,
        "warnings": warnings,
    }


if __name__ == "__main__":
    import sys

    if len(sys.argv) >= 4:
        result = detect_recovery_source(
            primary_path=sys.argv[1],
            backup_path=sys.argv[2],
            heartbeat_path=sys.argv[3],
        )
        warn_str = "||".join(result["warnings"]) if result["warnings"] else ""
        print(
            f"{result['source']}|{result['status']}|{result['goal']}"
            f"|{result['mission_status']}|{result['progress']}"
            f"|{result['plan_id']}|{result['dpos_completed']}"
            f"|{result['dpos_total']}|{warn_str}"
        )
        sys.exit(0)
    else:
        print(
            f"Usage: {sys.argv[0]} <primary_path> <backup_path> <heartbeat_path>",
            file=sys.stderr,
        )
        sys.exit(1)
