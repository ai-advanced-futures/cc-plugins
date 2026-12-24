# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Per-mission CLAUDE.md writer (ADR-033).

Writes .mission-NNN/CLAUDE.md with an immutable header (goal, WHY, criterion,
created date) and pointer links to mutable state files. Only the Status line
is ever updated after initial creation.

Shell usage:
    python3 mission_claude_md_writer.py <mission_dir> write <mission_id> <goal> <why> <criterion> <date>
    python3 mission_claude_md_writer.py <mission_dir> update-status <new_status>
"""
import re
import sys
from pathlib import Path

if __name__ == "__main__":
    sys.dont_write_bytecode = True  # the imports write no cache file into the plugin folder

from mission_directory import MissionDirectory
from utils import derive_short_title

MANAGED_SENTINEL = "<!-- managed by mission-control — status field updated at completion -->"
_STATUS_RE = re.compile(r"^Status: \w+$", re.MULTILINE)


def _build_content(mission_dir: Path, mission_id: str, goal: str, why: str, criterion: str, date: str) -> str:
    short_title = derive_short_title(goal)
    dir_name = mission_dir.name
    mission_num = mission_id.split("-")[-1]
    return (
        f"# Mission {mission_num} — {short_title}\n"
        f"{MANAGED_SENTINEL}\n"
        "\n"
        "Status: active\n"
        "\n"
        "## Mission Definition (immutable)\n"
        f"Goal: {goal}\n"
        f"WHY: {why}\n"
        f"Completion criterion: {criterion}\n"
        f"Created: {date}\n"
        "\n"
        "## Source of truth (read these files — do not copy their content here)\n"
        f"- Execution state:   {dir_name}/execution-state.yaml\n"
        f"- DPO progress:      {dir_name}/dpo-*/completion_flags/\n"
        f"- Full synthesis:    {dir_name}/mission-summary.md  [written at completion]\n"
        f"- Pre-flight detail: {dir_name}/pre-flight.yaml\n"
    )


def write_mission_claude_md(
    mission_dir: Path,
    mission_id: str,
    goal: str,
    why: str,
    criterion: str,
    date: str,
) -> None:
    """Write CLAUDE.md at mission creation. Overwrites if already exists. Also write the id file of
    the folder once (ADR-069, decision 4): a second write keeps the first id."""
    try:
        (mission_dir / "CLAUDE.md").write_text(
            _build_content(mission_dir, mission_id, goal, why, criterion, date)
        )
        MissionDirectory.write_id(mission_dir)
    except Exception as exc:
        print(f"mission_claude_md_writer: write failed: {exc}", file=sys.stderr)


def update_status(mission_dir: Path, new_status: str) -> None:
    """Replace the Status line only. Skips if sentinel absent. Non-fatal."""
    try:
        claude_md = mission_dir / "CLAUDE.md"
        content = claude_md.read_text()
        if MANAGED_SENTINEL not in content:
            return
        updated = _STATUS_RE.sub(f"Status: {new_status}", content, count=1)
        if updated != content:
            claude_md.write_text(updated)
    except FileNotFoundError:
        pass
    except Exception as exc:
        print(f"mission_claude_md_writer: update_status failed: {exc}", file=sys.stderr)


if __name__ == "__main__":
    import caller_folder
    caller_folder.enter()
    if len(sys.argv) < 3:
        print(f"Usage: {sys.argv[0]} <mission_dir> write|update-status ...", file=sys.stderr)
        sys.exit(1)
    mission = Path(sys.argv[1])
    cmd = sys.argv[2]
    if cmd == "write" and len(sys.argv) == 8:
        write_mission_claude_md(mission, sys.argv[3], sys.argv[4], sys.argv[5], sys.argv[6], sys.argv[7])
    elif cmd == "update-status" and len(sys.argv) == 4:
        update_status(mission, sys.argv[3])
    else:
        print(f"Unknown command or wrong arg count: {sys.argv[2:]}", file=sys.stderr)
        sys.exit(1)
