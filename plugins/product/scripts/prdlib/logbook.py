"""The Event log of a bundle.

`log.md` holds the older entries. No frontmatter. The file starts with
`# Log`. Entries sit under a `## YYYY-MM-DD` heading in UTC, newest heading
first. No code appends to it (STORY-109): each new write is 1 entry file in
`log/<YYYY-MM-DD>/<HHMMSS>-<4 hex>.md`, with no frontmatter and its lines
newest first. Read the log with `read_entries` (`prd.py log`).
"""
import secrets
from datetime import datetime
from pathlib import Path

from .textsafe import escape_controls

HEADER = "# Log"


def timestamp(when: datetime) -> str:
    return when.strftime("%Y-%m-%dT%H:%M:%SZ")


def init_log(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(HEADER + "\n", encoding="utf-8", newline="\n")


def state_line(page_id: str, link: str, old: str, new: str,
               actor: str, when: datetime,
               approved_by: str | None = None) -> str:
    """The Event line of the spec. The link text is the ID only.

    An approval goes before `, at`, because ghpull adds its note after the
    timestamp."""
    approval = f", approved by {approved_by}" if approved_by else ""
    return (f"* **State**: [{page_id}]({link}) "
            f"{old} -> {new}, by {actor}{approval}, at {timestamp(when)}")


def entry_line(kind: str, page_id: str, link: str, text: str,
               actor: str, when: datetime) -> str:
    """A Migrate, Sync, Claim, Run, Forget, Set, Link or Unlink entry, with the same
    shape as the State line."""
    return (f"* **{kind}**: [{page_id}]({link}) "
            f"{text}, by {actor}, at {timestamp(when)}")


def append_entry(path: Path, line: str, when: datetime):
    return append_entries(path, [line], when)


ENTRY_DIR = "log"


def append_entries(path: Path, new_lines: list, when: datetime):
    """Write 1 entry file that holds the lines of the call, newest first, and
    return its path (STORY-109, ADR-0041). `path` is the `log.md` of the
    bundle: the file goes in `log/<YYYY-MM-DD>/<HHMMSS>-<4 hex>.md` next to
    it. `log.md` is frozen and gets no line, so 2 branches that each write an
    entry make 2 file names, and git merges them with no conflict."""
    if not new_lines:
        return None
    # The one writer of the log, so the one place that keeps a line of it one
    # line (issue 1915): a value of a file name, a snapshot or a caller that
    # holds a line break would otherwise start a line of its own. The callers
    # that read a value from a person refuse it first, with a clean message.
    new_lines = [escape_controls(line) for line in new_lines]
    day = path.parent / ENTRY_DIR / when.strftime("%Y-%m-%d")
    day.mkdir(parents=True, exist_ok=True)
    text = "\n".join(reversed(new_lines)) + "\n"
    while True:
        entry = day / f"{when.strftime('%H%M%S')}-{secrets.token_hex(2)}.md"
        try:
            with entry.open("x", encoding="utf-8", newline="\n") as handle:
                handle.write(text)
            return entry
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
    for entry in entry_files(bundle):
        for line in entry.read_text(encoding="utf-8").splitlines():
            if line.strip():
                found.append((entry.parent.name, line))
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
    out: list[str] = []
    day: str | None = None
    for date, line in entries:
        if date != day:
            if out:
                out.append("")
            out.append(f"## {date}")
            day = date
        out.append(line)
    return "\n".join(out) + ("\n" if out else "")
