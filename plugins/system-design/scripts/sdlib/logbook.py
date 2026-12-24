"""The log: 1 file for each entry in log/<date>/, and the frozen older entries of log.md."""
from __future__ import annotations

import secrets
from datetime import datetime, timezone
from pathlib import Path

from bundle_files import create_text, make_folder
from sdlib.bundle import hidden

HEADER = "# Log"
OPERATIONS = ("Setup", "Learn", "Settle", "Forget", "Upgrade", "Migrate", "Report")


def stamp(when=None) -> str:
    when = when or datetime.now(timezone.utc).replace(microsecond=0)
    return when.strftime("%Y-%m-%dT%H:%M:%SZ")


LOG_DIR = "log"


def append(root, path, operation, text, actor) -> Path:
    """Write 1 entry file `log/<YYYY-MM-DD>/<HHMMSS>-<4 hex>.md` next to `path` (PLAN-STORY-926, ADR-0041).

    `path` is `<bundle>/log.md`. That file is frozen and gets no line, so 2 branches that each write
    an entry make 2 file names, and git merges them with no conflict."""
    when = stamp()
    line = f"* **{operation}**: {' '.join(str(text).split())}, by {actor}, at {when}\n"
    day = Path(path).parent / LOG_DIR / when[:10]
    make_folder(root, day)
    clock = when[11:19].replace(":", "")
    while True:
        entry = day / f"{clock}-{secrets.token_hex(2)}.md"
        try:
            create_text(root, entry, line)
            return entry
        except FileExistsError:
            continue


def _order(entry: Path) -> tuple[str, str, int, str]:
    """Day, then clock, then the file time: 2 entries of 1 second have random hex names."""
    return (entry.parent.name, entry.name.split("-")[0], entry.stat().st_mtime_ns, entry.name)


def entries(path) -> list[tuple[str, str]]:
    """Each entry as (date, line), newest first: the entry files, then the lines of `log.md` at `path`."""
    path = Path(path)
    found: list[tuple[str, str]] = []
    base = path.parent / LOG_DIR
    files = sorted((p for p in base.glob("*/*.md") if p.is_file() and not hidden(p.relative_to(base))),
                   key=_order, reverse=True) if base.is_dir() else []
    for entry in files:
        found.extend((entry.parent.name, line) for line in entry.read_text("utf-8").splitlines() if line.strip())
    if path.is_file():
        day = ""
        for line in path.read_text("utf-8").splitlines():
            if line.startswith("## "):
                day = line[3:].strip()
            elif line.startswith("* "):
                found.append((day, line))
    return found


def render(found) -> str:
    """The entries under `## YYYY-MM-DD` headings, with a blank line between the groups."""
    out: list[str] = []
    day: str | None = None
    for date, line in found:
        if date != day:
            out.extend(([""] if out else []) + [f"## {date}"])
            day = date
        out.append(line)
    return "\n".join(out) + ("\n" if out else "")
