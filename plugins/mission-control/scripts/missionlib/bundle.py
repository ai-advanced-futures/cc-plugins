"""The bundle of the mission graph: its folder from the registry, and its pages."""
from __future__ import annotations

import contextlib
import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

from bundle_files import check_bundle, write_text
from missionlib import UsageError
from missionlib.page import parse

GRAPH = "mission"
DEFAULT_DIR = "docs/missions"
REGISTRY = Path(".claude") / "knowledge.json"
ID_RE = re.compile(r"^([A-Z]+)-(\d{2,})$")
# The folder name goes into a shell command and into CLAUDE.md, so it holds no quote, space, `$` or new line.
DIR_RE = re.compile(r"[A-Za-z0-9._/-]{1,100}")


@dataclass
class Bundle:
    root: Path
    dir: Path
    pages: dict = field(default_factory=dict)


def shown(root, path) -> str:
    try:
        return Path(path).relative_to(root).as_posix()
    except ValueError:
        return str(path)


def registry_doc(root) -> dict:
    """The whole registry. A file that is not JSON, or has no `graphs` object, is a usage error: the
    person fixes the file. Each write reads it first, so a broken file stops the write before a folder."""
    file = Path(root) / REGISTRY
    if not file.is_file():
        return {"graphs": {}}
    try:
        data = json.loads(file.read_text("utf-8"))
    except (OSError, ValueError) as error:
        raise UsageError(f"cannot read {REGISTRY}: {error}. Fix the file, then run the command again.") from error
    if not isinstance(data, dict) or not isinstance(data.setdefault("graphs", {}), dict):
        raise UsageError(f"{REGISTRY} has no graphs object. Fix the file, then run the command again.")
    return data


def read_registry(root) -> dict:
    return registry_doc(root)["graphs"]


def registry_add(root, name, path) -> bool:
    file = Path(root) / REGISTRY
    data = registry_doc(root)
    if data["graphs"].get(name) == {"path": path}:
        return False
    data["graphs"][name] = {"path": path}
    write_text(root, file, json.dumps(data, indent=2) + "\n", newline=None)
    return True


@contextlib.contextmanager
def lock(root, shared=False):
    """Hold the lock of the graph. A write holds the exclusive lock, so two writes at the same time cannot
    take the same ID. A read holds the shared lock (`shared=True`), so it waits for a running write and
    never sees a page file whose generated parts are not written yet. Reads do not block each other.

    The lock is on the project folder itself, so it leaves no file behind. A folder that does not exist has
    nothing to lock: `init` makes it, and each other write stops at the missing registry entry (exit 2).
    An error of the lock itself is a usage error, so it ends as one `ERROR:` line with exit 2.
    """
    try:
        import fcntl
    except ImportError:  # no flock on this system: the write goes on without a lock
        yield
        return
    if not Path(root).is_dir():
        yield
        return
    try:
        handle = os.open(Path(root), os.O_RDONLY)
    except OSError as error:
        raise UsageError(f"cannot lock the project folder: {error.strerror or error}") from error
    try:
        try:
            fcntl.flock(handle, fcntl.LOCK_SH if shared else fcntl.LOCK_EX)
        except OSError as error:
            raise UsageError(f"cannot lock the project folder: {error.strerror or error}") from error
        yield
    finally:
        os.close(handle)


def has_entry(root) -> bool:
    return GRAPH in read_registry(root)


def inside(root, value) -> Path:
    """Return root/value, and refuse a path that leaves the project root (an absolute path, `..`, or a link)."""
    root = Path(root)
    given = Path(str(value))
    if given.is_absolute() or ".." in given.parts:
        raise UsageError(f"the path must be relative to the project root and stay inside it: {value!r}")
    target = root / given
    # The root is not one of its own parents, so this also refuses the root itself.
    if root.resolve() not in target.resolve().parents:
        raise UsageError(f"the path must stay inside the project root, and is not the root itself: {value!r}")
    return target


def bundle_dir(root) -> Path:
    entry = read_registry(root).get(GRAPH)
    if not entry:
        raise UsageError(f"the mission graph is not in {REGISTRY}. "
                         "Run /mission-control:setup first.")
    if not DIR_RE.fullmatch(str(entry["path"])):
        raise UsageError(f"the bundle folder in {REGISTRY} must match [A-Za-z0-9._/-]{{1,100}}: {entry['path']!r}")
    directory = inside(root, entry["path"])
    if not directory.is_dir():
        raise UsageError(f"the folder {entry['path']} does not exist. Run /mission-control:setup first.")
    return directory


def refuse_links(root, directory=None, settings=False) -> None:
    """Refuse a link in the bundle folder, before the first write of a command (INTERFACE-09).

    `directory` is the value of `--dir`; without it, the folder is the one of the registry entry. `settings`: the
    command writes the registry too.
    A folder that is not a path below the project gets no check here: the command gives its own error."""
    directory = directory or (read_registry(root).get(GRAPH) or {}).get("path")
    given = Path(str(directory or ""))
    paths = [Path(root) / REGISTRY] if settings else []
    if directory and not given.is_absolute() and ".." not in given.parts:
        paths.append(Path(root) / given)
    check_bundle(root, *paths)


def page_files(directory) -> list[Path]:
    directory = Path(directory)
    out = []
    for path in directory.rglob("*.md"):
        rel = path.relative_to(directory)
        if path.name == "index.md" or any(part.startswith(".") for part in rel.parts):
            continue
        if len(rel.parts) == 1 and path.name in ("log.md", "manifest.md"):
            continue
        out.append(path)
    return sorted(out)


def read(root, directory=None) -> Bundle:
    directory = Path(directory) if directory else bundle_dir(root)
    return Bundle(Path(root), directory, {path: parse(path) for path in page_files(directory)})


def ref(directory, path) -> str:
    return "/" + Path(path).relative_to(Path(directory)).as_posix()
