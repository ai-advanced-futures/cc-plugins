# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
"""Checkpoint writer for mission-control hook handlers.

Extracted from the Python heredoc in write-checkpoint.sh to enable unit testing.

The original heredoc (lines 47-71 of write-checkpoint.sh) reads execution-state.yaml
and writes a compact CHECKPOINT.yaml containing only the key fields needed for
session recovery, plus a UTC timestamp.
"""
from pathlib import Path

import yaml
from time_utils import utc_now_iso_z


def write_checkpoint(file_path: str, state_dir: str) -> bool:
    """Write CHECKPOINT.yaml from execution-state.yaml.

    Replicates the Python heredoc logic in write-checkpoint.sh.

    Args:
        file_path: Path to the execution-state.yaml file (used as the state source).
        state_dir: Directory where CHECKPOINT.yaml will be written.

    Returns:
        True on success, False on any failure (never raises).
    """
    try:
        state_path = Path(file_path)
        if not state_path.exists():
            return False

        with open(state_path) as f:
            state = yaml.safe_load(f)

        if not state:
            return False

        checkpoint = {
            "plan_id": state.get("plan_id", ""),
            "mission_id": state.get("mission", {}).get("id", state.get("plan_id", "")),
            "status": state.get("status", ""),
            "current_dpo": state.get("current_dpo", 0),
            "current_step": state.get("current_step", ""),
            "dpos_completed": state.get("progress", {}).get("dpos_completed", 0),
            "dpos_total": state.get("progress", {}).get("dpos_total", 0),
            "last_updated": utc_now_iso_z(),
            "mission_goal": state.get("mission", {}).get("goal", ""),
        }

        checkpoint_path = Path(state_dir) / "CHECKPOINT.yaml"
        with open(checkpoint_path, "w") as f:
            yaml.dump(checkpoint, f, default_flow_style=False)

        return True

    except Exception:
        return False


if __name__ == "__main__":
    import sys

    if len(sys.argv) >= 3:
        success = write_checkpoint(sys.argv[1], sys.argv[2])
        sys.exit(0 if success else 1)
    else:
        print(
            f"Usage: {sys.argv[0]} <execution-state.yaml> <state-dir>",
            file=sys.stderr,
        )
        sys.exit(1)
