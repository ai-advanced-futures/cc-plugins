# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
"""PreCompact hook lib for mission-control.

Saves critical mission state before Claude Code compacts the context window.
Follows the hook_checkpoint_writer.py pattern: two public functions + __main__ CLI.
"""
import re
import sys
from pathlib import Path

import yaml
from state_file_writer import locked_state_write
from time_utils import utc_now_iso_z

NON_TERMINAL_STATUSES = {
    "executing_dpo",
    "paused_checkpoint",
    "awaiting_checkpoint_review",
}


def _summarize_goal(goal: str, max_chars: int = 500) -> str:
    """Summarize a long goal string to fit within max_chars using sentence extraction.

    Returns the goal unchanged if it fits. For longer goals, extracts complete
    sentences up to the budget, then appends '...'. Falls back to word-boundary
    cut only when a single sentence exceeds the budget.
    """
    if len(goal) <= max_chars:
        return goal

    budget = max_chars - 3  # reserve for "..."

    # Accumulate complete sentences (split keeps delimiters with their sentence)
    accumulated: list[str] = []
    total_len = 0
    for part in re.split(r"(?<=[.!?])\s+", goal.strip()):
        part = part.strip()
        if not part:
            continue
        needed = len(part) + (1 if accumulated else 0)  # +1 for joining space
        if total_len + needed > budget:
            break
        accumulated.append(part)
        total_len += needed

    if accumulated:
        return " ".join(accumulated) + "..."

    # Fallback: a single sentence exceeds the budget — break at the last word boundary
    truncated = goal[:budget]
    last_space = truncated.rfind(" ")
    cut = truncated[:last_space] if last_space > 0 else truncated
    return cut + "..."


def _build_synthesis_resume_hint(mission_dir: Path) -> str | None:
    """Build the ⚠ SYNTHESIS IN PROGRESS block for the PreCompact additionalContext.

    Per ADR-054: surfaces resume instructions when an in-progress synthesizer run
    is detected (sidecar present + final mission-summary.md absent). Returns None
    when no synthesis is in progress.

    Args:
        mission_dir: The mission directory Path object (NOT .name). The helper
            derives mission_id internally via Path(mission_dir).name.
    """
    try:
        # Bare import — hook context (pre-compact.sh) puts lib/ on sys.path,
        # not its parent. `from lib.X import` would raise ModuleNotFoundError
        # in production runtime, silently swallowed by the broad except below.
        from synthesizer_checkpoint import (
            is_synthesis_in_progress,
            read_checkpoint,
        )

        if not is_synthesis_in_progress(mission_dir):
            return None

        state = read_checkpoint(mission_dir)
        if state is None:
            return None

        mission_id = Path(mission_dir).name
        lines = [
            "⚠ SYNTHESIS IN PROGRESS — RESUME BY RE-DISPATCHING synthesizer-agent",
            f"  Mission:            {mission_id}",
            f"  Last completed DPO: {state.last_completed_dpo_index}",
            f"  Partial:            {mission_dir}/mission-summary-partial.md",
            "  The synthesizer reads mission-summary-checkpoint.json and skips",
            "  already-processed DPOs.",
        ]
        return "\n".join(lines)
    except Exception as e:
        # Surface to stderr (hooks swallow tracebacks otherwise)
        sys.stderr.write(
            f"[hook_pre_compact] _build_synthesis_resume_hint failed: "
            f"{type(e).__name__}: {e} (mission_dir={mission_dir})\n"
        )
        return None


def _plan_path(mission_dir: Path, plan_id: str) -> str:
    """The plan of the mission: .mission-control/plans/<plan_id>-plan.yaml, else the newest plan."""
    plans = mission_dir.absolute().parent / ".mission-control" / "plans"
    if plan_id:
        return str(plans / f"{plan_id}-plan.yaml")
    found = sorted(plans.glob("*-plan.yaml"), key=lambda p: p.stat().st_mtime, reverse=True)
    return str(found[0]) if found else "<plan>"


def next_wave_line(mission_dir: Path, plan_id: str) -> str:
    """The command that says what runs, what is owed and what to revalidate (ADR-072)."""
    return ('After the compaction, run: uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/lib/next_wave.py" next '
            f"--plan {_plan_path(mission_dir, plan_id)} --mission-dir {mission_dir.absolute()}")


def build_pre_compact_context(execution_state_path: str) -> str | None:
    """Build the additionalContext string for injection into the compacted context.

    Returns None when no active mission is found (missing file, empty YAML,
    terminal status). Returns a multi-line string for any non-terminal status.
    """
    try:
        path = Path(execution_state_path)
        if not path.exists():
            return None

        with open(path) as f:
            state = yaml.safe_load(f)

        if not state:
            return None

        status = state.get("status", "")
        if status not in NON_TERMINAL_STATUSES:
            return None

        mission = state.get("mission") or {}
        progress = state.get("progress") or {}

        goal = _summarize_goal(mission.get("goal", ""))
        plan_id = state.get("plan_id", "")
        current_dpo = state.get("current_dpo")
        current_step = state.get("current_step")
        dpos_completed = progress.get("dpos_completed")
        dpos_total = progress.get("dpos_total")

        lines = [
            "COMPACT SNAPSHOT — ACTIVE MISSION",
            "==================================",
        ]
        if goal:
            lines.append(f"Goal:     {goal}")
        if plan_id:
            lines.append(f"Plan:     {plan_id}")
        lines.append(f"Status:   {status}")
        if current_dpo is not None:
            lines.append(f"DPO:      {current_dpo}")
        if dpos_completed is not None and dpos_total is not None:
            lines.append(f"Progress: {dpos_completed}/{dpos_total} DPOs")
        if current_step:
            lines.append(f"Step:     {current_step}")

        # Pending checkpoint WARNING block
        pending = state.get("pending_checkpoints") or []
        if pending:
            lines.append("")
            lines.append("⚠ UNANSWERED CHECKPOINTS — DO NOT ADVANCE PAST THESE DPOs:")
            for cp in pending:
                question = cp.get("checkpoint_question", "")
                truncated = question[:120] + "..." if len(question) > 120 else question
                lines.append(
                    f"  DPO {cp.get('dpo_index', '?')} stage={cp.get('stage')}: {truncated}"
                )
            lines.append("")
            lines.append("These checkpoints require your PROCEED or REJECT before the")
            lines.append("mission can advance. Run: Skill('mission-control:execute')")
            lines.append("and re-surface the checkpoint when you resume.")

        # v3.25.2 ADR-054: synthesis-resume hint (after pending-checkpoints, before footer blank).
        # No leading blank — the lines.append("") below serves as the separator for BOTH blocks.
        mission_dir_path = Path(execution_state_path).parent
        synthesis_hint = _build_synthesis_resume_hint(mission_dir_path)
        if synthesis_hint:
            lines.append("")
            lines.append(synthesis_hint)

        lines.append("")
        mission_dir = mission_dir_path.name
        lines.append(next_wave_line(mission_dir_path, plan_id))
        lines.append("Context was compacted mid-mission. Resume:")
        lines.append('  Skill("mission-control:execute")')
        lines.append(f"Or inspect: Read {mission_dir}/execution-state.yaml")

        return "\n".join(lines)

    except Exception:
        return None


def write_pre_compact_snapshot(execution_state_path: str, state_dir: str) -> bool:
    """Write .pre-compact-snapshot.yaml to state_dir as a belt-and-suspenders record.

    The snapshot path is always state_dir/.pre-compact-snapshot.yaml — never
    derived from execution_state_path's parent. Returns True on success, False
    on any failure (never raises).

    Returns False immediately for terminal statuses — the snapshot is only meaningful
    when a mission can be resumed.

    Uses locked_state_write for safe multi-writer access (same as execution-state.yaml).
    """
    try:
        path = Path(execution_state_path)
        if not path.exists():
            return False

        with open(path) as f:
            state = yaml.safe_load(f)

        if not state:
            return False

        if state.get("status", "") not in NON_TERMINAL_STATUSES:
            return False

        mission = state.get("mission") or {}
        progress = state.get("progress") or {}

        snapshot = {
            "plan_id": state.get("plan_id", ""),
            "status": state.get("status", ""),
            "current_dpo": state.get("current_dpo", 0),
            "mission_goal": _summarize_goal(mission.get("goal", "")),
            "dpos_completed": progress.get("dpos_completed", 0),
            "dpos_total": progress.get("dpos_total", 0),
            "current_step": state.get("current_step", ""),
            "pending_checkpoints": state.get("pending_checkpoints") or [],
            "compacted_at": utc_now_iso_z(),
        }

        snapshot_path = Path(state_dir) / ".pre-compact-snapshot.yaml"
        with locked_state_write(snapshot_path) as snap_state:
            snap_state.clear()
            snap_state.update(snapshot)

        return True

    except Exception:
        return False


if __name__ == "__main__":
    import sys

    if len(sys.argv) >= 3:
        success = write_pre_compact_snapshot(sys.argv[1], sys.argv[2])
        sys.exit(0 if success else 1)
    else:
        print(
            f"Usage: {sys.argv[0]} <execution-state.yaml> <state-dir>",
            file=sys.stderr,
        )
        sys.exit(1)
