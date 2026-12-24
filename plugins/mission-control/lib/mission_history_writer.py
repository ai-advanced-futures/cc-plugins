# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Mission history writer for cross-session grounding (ADR-032).

Maintains .claude/mission-history.md — a rolling log of the last HISTORY_LIMIT
mission summaries. Entries beyond the limit are archived to
.mission-control/history-archive.md.

Shell usage:
    python3 mission_history_writer.py <repo_root> write-placeholder <mission_id> <goal> <why> <date>
    python3 mission_history_writer.py <repo_root> update-status <mission_id> <status> <date>
"""
import re
import sys
from pathlib import Path

if __name__ == "__main__":
    sys.dont_write_bytecode = True  # the imports write no cache file into the plugin folder

from utils import truncate_at_word_boundary

HISTORY_LIMIT = 10
SUMMARY_MAX_CHARS = 100

STATUS_ACTIVE = "active"
STATUS_COMPLETED = "completed"
STATUS_ABORTED = "aborted"

MANAGED_SENTINEL = "<!-- managed by mission-control — do not edit manually -->"
_HEADER = f"# Mission History\n{MANAGED_SENTINEL}\n\n"
_ENTRY_RE = re.compile(
    r"## (mission-\d+) \| (\d{4}-\d{2}-\d{2}) \| (\w+)\n"
    r"Goal: (.*)\n"
    r"WHY: (.*)\n",
    re.MULTILINE,
)


def _history_path(repo_root: Path) -> Path:
    return repo_root / ".claude" / "mission-history.md"


def _archive_path(repo_root: Path) -> Path:
    return repo_root / ".mission-control" / "history-archive.md"


def _format_entry(entry: dict) -> str:
    return (
        f"## {entry['mission_id']} | {entry['date']} | {entry['status']}\n"
        f"Goal: {truncate_at_word_boundary(entry['goal'], SUMMARY_MAX_CHARS)}\n"
        f"WHY: {truncate_at_word_boundary(entry['why'], SUMMARY_MAX_CHARS)}\n"
    )


def _render_entries(entries: list[dict]) -> str:
    return "".join(_format_entry(e) + "\n" for e in entries)


def _parse_entries(content: str) -> list[dict]:
    return [
        {
            "mission_id": m.group(1),
            "date": m.group(2),
            "status": m.group(3),
            "goal": m.group(4),
            "why": m.group(5),
        }
        for m in _ENTRY_RE.finditer(content)
    ]


def _write_file(path: Path, entries: list[dict]) -> None:
    path.write_text(_HEADER + _render_entries(entries))


def _archive_overflow(repo_root: Path, entries: list[dict] | None = None) -> None:
    """Move entries beyond HISTORY_LIMIT to the archive file.

    Accepts pre-parsed entries to avoid re-reading the history file when
    called from write_placeholder (which already has the parsed list).
    """
    path = _history_path(repo_root)
    if entries is None:
        if not path.exists():
            return
        content = path.read_text()
        if MANAGED_SENTINEL not in content:
            return
        entries = _parse_entries(content)
    if len(entries) <= HISTORY_LIMIT:
        return
    overflow = entries[HISTORY_LIMIT:]
    keep = entries[:HISTORY_LIMIT]
    archive = _archive_path(repo_root)
    archive.parent.mkdir(parents=True, exist_ok=True)
    try:
        existing_archive = archive.read_text()
    except FileNotFoundError:
        existing_archive = ""
    archive.write_text(existing_archive + _render_entries(overflow))
    _write_file(path, keep)


def write_placeholder(repo_root: Path, mission_id: str, goal: str, why: str, date: str) -> None:
    """Write an active placeholder entry at mission start. Idempotent."""
    try:
        path = _history_path(repo_root)
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            content = path.read_text()
            if MANAGED_SENTINEL not in content:
                return
            entries = _parse_entries(content)
            if any(e["mission_id"] == mission_id for e in entries):
                return
        else:
            entries = []
        entries.insert(0, {"mission_id": mission_id, "date": date, "status": STATUS_ACTIVE, "goal": goal, "why": why})
        _write_file(path, entries)
        if len(entries) > HISTORY_LIMIT:
            _archive_overflow(repo_root, entries)
    except Exception as exc:
        print(f"mission_history_writer: write_placeholder failed: {exc}", file=sys.stderr)


def update_status(repo_root: Path, mission_id: str, new_status: str, date: str) -> None:
    """Update the status field for mission_id. Idempotent. Non-fatal."""
    try:
        path = _history_path(repo_root)
        if not path.exists():
            return
        content = path.read_text()
        if MANAGED_SENTINEL not in content:
            return
        entries = _parse_entries(content)
        for entry in entries:
            if entry["mission_id"] == mission_id and entry["status"] != new_status:
                entry["status"] = new_status
                entry["date"] = date
                _write_file(path, entries)
                break
    except Exception as exc:
        print(f"mission_history_writer: update_status failed: {exc}", file=sys.stderr)


def read_history(repo_root: Path) -> list[dict]:
    """Return current history entries, newest first. Empty list if file absent."""
    path = _history_path(repo_root)
    if not path.exists():
        return []
    try:
        return _parse_entries(path.read_text())
    except Exception:
        return []


if __name__ == "__main__":
    import caller_folder
    caller_folder.enter()
    if len(sys.argv) < 3:
        print(f"Usage: {sys.argv[0]} <repo_root> write-placeholder|update-status ...", file=sys.stderr)
        sys.exit(1)
    repo = Path(sys.argv[1])
    cmd = sys.argv[2]
    if cmd == "write-placeholder" and len(sys.argv) == 7:
        write_placeholder(repo, sys.argv[3], sys.argv[4], sys.argv[5], sys.argv[6])
    elif cmd == "update-status" and len(sys.argv) == 6:
        update_status(repo, sys.argv[3], sys.argv[4], sys.argv[5])
    else:
        print(f"Unknown command or wrong arg count: {sys.argv[2:]}", file=sys.stderr)
        sys.exit(1)
