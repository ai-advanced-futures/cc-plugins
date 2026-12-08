"""The log of a bundle (standard section 2, ADR-0041, PLAN-STORY-925).

Each new write is 1 entry file, `log/<YYYY-MM-DD>/<HHMMSS>-<4 hex>.md` next
to `log.md`, with 1 entry line and no frontmatter. So 2 open branches that
each write an entry make 2 file names, and git merges them with no conflict.

`log.md` holds the older entries, under `## YYYY-MM-DD` headings, the newest
first. No code appends to it. Read the log with `read_entries`
(`knowledge_graph.py log`).
"""
from __future__ import annotations

import secrets
from pathlib import Path

from knowledgelib import changes, okf

HEADER = "# Log"
ENTRY_DIR = "log"


def entry(operation, text, actor, when) -> str:
    return f"* **{operation}**: {' '.join(str(text).split())}, by {actor}, at {when}"


def append(path, line, when) -> Path:
    """Write `line` as 1 entry file and return its path. `path` is the `log.md`
    of the bundle; it is not read or changed. `when` is YYYY-MM-DDTHH:MM:SSZ."""
    path = Path(path)
    day = path.parent / ENTRY_DIR / when[:10]
    day.mkdir(parents=True, exist_ok=True)
    clock = when[11:19].replace(":", "")
    while True:
        target = day / f"{clock}-{secrets.token_hex(2)}.md"
        if okf.create_text(target, line + "\n"):
            changes.note(target)
            return target


def entry_files(bundle) -> list:
    """The entry files of a bundle, newest first: by date folder, then by the
    time in the file name."""
    base = Path(bundle) / ENTRY_DIR
    if not base.is_dir():
        return []
    return sorted((p for p in base.glob("*/*.md") if p.is_file()),
                  key=lambda p: (p.parent.name, p.name), reverse=True)


def read_entries(bundle) -> list:
    """Each entry of the bundle as (date, line), newest first: the lines of the
    entry files, then the lines of `log.md`."""
    found = []
    for path in entry_files(bundle):
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                found.append((path.parent.name, line))
    log = Path(bundle) / "log.md"
    if log.is_file():
        day = ""
        for line in log.read_text(encoding="utf-8").splitlines():
            if line.startswith("## "):
                day = line[3:].strip()
            elif line.startswith("* "):
                found.append((day, line))
    return found


def render(entries) -> str:
    """The entries under `## YYYY-MM-DD` headings, as in `log.md`."""
    out: list[str] = []
    day = None
    for date, line in entries:
        if date != day:
            if out:
                out.append("")
            out.append(f"## {date}")
            day = date
        out.append(line)
    return "\n".join(out) + ("\n" if out else "")
