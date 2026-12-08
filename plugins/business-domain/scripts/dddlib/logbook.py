"""The log of the bundle.

Each new write is 1 entry file, `log/<YYYY-MM-DD>/<HHMMSS>-<4 hex>.md` next
to `log.md`, with no frontmatter (PLAN-STORY-924, ADR-0041). So 2 open
branches that each write an entry make 2 file names, and git merges them
with no conflict.

`log.md` holds the older entries. No frontmatter. The file starts with
`# Log`. Entries sit under a `## YYYY-MM-DD` heading in UTC, the newest
heading first. No code appends to it. Read the log with `read_entries`
(`ddd.py log`).
"""
import secrets
from datetime import datetime, timezone
from pathlib import Path

HEADER = "# Log"
OPERATIONS = ("Setup", "Apply", "Merge", "Learn", "Forget", "Upgrade", "Report")
ENTRY_DIR = "log"


def now() -> datetime:
    return datetime.now(timezone.utc)


def timestamp(when: datetime) -> str:
    return when.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def entry(operation: str, text: str, actor: str, when: datetime) -> str:
    return f"* **{operation}**: {' '.join(text.split())}, by {actor}, at {timestamp(when)}"


def append(path: Path, line: str, when: datetime) -> Path:
    """Write `line` as 1 entry file and return its path. `path` is the
    `log.md` of the bundle; it is not read or changed."""
    utc = when.astimezone(timezone.utc)
    day = path.parent / ENTRY_DIR / utc.strftime("%Y-%m-%d")
    day.mkdir(parents=True, exist_ok=True)
    while True:
        target = day / f"{utc.strftime('%H%M%S')}-{secrets.token_hex(2)}.md"
        try:
            with target.open("x", encoding="utf-8", newline="\n") as handle:
                handle.write(line + "\n")
            return target
        except FileExistsError:
            continue


def entry_files(bundle: Path) -> list:
    """The entry files of a bundle, newest first: by date folder, then by
    the time in the file name."""
    base = bundle / ENTRY_DIR
    if not base.is_dir():
        return []
    return sorted((p for p in base.glob("*/*.md") if p.is_file()),
                  key=lambda p: (p.parent.name, p.name), reverse=True)


def read_entries(bundle: Path) -> list:
    """Each entry of the bundle as (date, line), newest first: the lines of
    the entry files, then the lines of `log.md`."""
    found = []
    for path in entry_files(bundle):
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                found.append((path.parent.name, line))
    log = bundle / "log.md"
    if log.is_file():
        day = ""
        for line in log.read_text(encoding="utf-8").splitlines():
            if line.startswith("## "):
                day = line[3:].strip()
            elif line.startswith("* "):
                found.append((day, line))
    return found


def render(entries: list) -> str:
    """The entries under `## YYYY-MM-DD` headings, as in `log.md`."""
    out: list = []
    day = None
    for date, line in entries:
        if date != day:
            if out:
                out.append("")
            out.append(f"## {date}")
            day = date
        out.append(line)
    return "\n".join(out) + ("\n" if out else "")
