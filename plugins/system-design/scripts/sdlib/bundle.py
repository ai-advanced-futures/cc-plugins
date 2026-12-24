"""The bundle: its folder from the registry, and its pages."""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

from bundle_files import check_bundle, write_text
from sdlib import DataError, UsageError
from sdlib.page import Page, parse

GRAPH = "system-design"
DEFAULT_DIR = "docs/system-design"
REGISTRY = Path(".claude") / "knowledge.json"
ID_RE = re.compile(r"^([A-Z]+)-(\d{2,})$")
AREA_TITLES = {"quality": "Quality scenarios", "context": "Context", "strategy": "Solution strategy",
               "building-blocks": "Building blocks", "data": "Data and ownership", "contracts": "Contracts",
               "conventions": "Crosscutting conventions", "deployment": "Deployment"}


@dataclass
class Bundle:
    root: Path
    dir: Path
    pages: dict = field(default_factory=dict)
    unreadable: list = field(default_factory=list)


def shown(root, path) -> str:
    try:
        return Path(path).relative_to(root).as_posix()
    except ValueError:
        return str(path)


def read_registry(root) -> dict:
    file = Path(root) / REGISTRY
    if not file.is_file():
        return {}
    try:
        return json.loads(file.read_text("utf-8")).get("graphs") or {}
    except (OSError, json.JSONDecodeError) as error:
        raise UsageError(f"cannot read {REGISTRY}: {error}") from error


def registry_add(root, name, path) -> bool:
    file = Path(root) / REGISTRY
    data = json.loads(file.read_text("utf-8")) if file.is_file() else {"graphs": {}}
    data.setdefault("graphs", {})
    if data["graphs"].get(name) == {"path": path}:
        return False
    data["graphs"][name] = {"path": path}
    write_text(root, file, json.dumps(data, indent=2) + "\n")
    return True


def check_dir(directory) -> str:
    value = str(directory).strip()
    if not value or value.startswith("/") or ".." in Path(value).parts:
        raise UsageError(f"the folder must be relative to the project root and stay inside it: {directory!r}")
    while value.startswith("./"):
        value = value[2:].lstrip("/")
    return value.rstrip("/")


def folder_of(root, directory=None, default=None) -> str | None:
    """The bundle folder as text, for a command and for its first check: `directory` (the value of `--dir`), or the
    folder of the registry entry, or `default` when there is no entry. An entry with an empty text is an entry: it
    names the project root."""
    if directory:
        return check_dir(directory)
    path = (read_registry(root).get(GRAPH) or {}).get("path")
    return default if path is None else path


def bundle_dir(root) -> Path:
    path = folder_of(root)
    if path is None:
        raise UsageError(f"the system-design graph is not in {REGISTRY}. Run /system-design:setup first.")
    directory = Path(root) / path
    if not directory.is_dir():
        raise UsageError(f"the folder {path} does not exist. Run /system-design:setup first.")
    return directory


def _reason(error) -> str:
    return getattr(error, "strerror", None) or error.__class__.__name__


def _walk(directory, unreadable):
    def onerror(error):
        if unreadable is not None:
            unreadable.append((Path(error.filename), f"cannot read the folder: {_reason(error)}"))
    for folder, folders, files in os.walk(directory, onerror=onerror):
        folders.sort()
        for name in files:
            if name.endswith(".md"):
                yield Path(folder) / name


def refuse_links(root, directory=None, settings=False) -> None:
    """Refuse a link in the bundle folder, before the first write of a command (INTERFACE-09).

    `directory` is the value of `--dir`; without it, the folder is the one of the registry entry. `settings`: the
    command writes the registry too, and it uses the default folder when the registry has no entry.
    A `--dir` that is not a path below the project stops with the error of `check_dir`. A registry entry has no such
    error of its own, so the check refuses it."""
    paths = [Path(root) / REGISTRY] if settings else []
    folder = folder_of(root, directory, DEFAULT_DIR if settings else None)
    if folder is not None:
        paths.append(Path(root) / folder)
    check_bundle(root, *paths)


def page_files(directory, unreadable=None) -> list[Path]:
    directory = Path(directory)
    out = []
    for path in _walk(directory, unreadable):
        rel = path.relative_to(directory)
        if path.name == "index.md" or any(part.startswith(".") for part in rel.parts):
            continue
        if len(rel.parts) == 1 and path.name in ("log.md", "manifest.md"):
            continue
        if rel.parts[0] == "log" and len(rel.parts) > 1:  # the log entry files (PLAN-STORY-926)
            continue
        out.append(path)
    return sorted(out)


def read(root, directory=None) -> Bundle:
    directory = Path(directory) if directory else bundle_dir(root)
    unreadable: list = []
    pages: dict = {}
    for path in page_files(directory, unreadable):
        try:
            pages[path] = parse(path)
        except (OSError, UnicodeDecodeError) as error:
            why = f"cannot read the file: {_reason(error)}"
            pages[path] = Page(path, None, "", "", why)
            unreadable.append((path, why))
    folders = [item for item in unreadable if item[0] not in pages]
    files = [item for item in unreadable if item[0] in pages]
    return Bundle(Path(root), directory, pages, sorted(folders) + sorted(files))


def read_whole(root, directory=None, pages=True) -> Bundle:
    """The bundle, or exit 1 at the first page or folder that the command cannot read (STORY-232)."""
    bundle = read(root, directory)
    faults = list(bundle.unreadable)
    if pages:
        for path, page in sorted(bundle.pages.items()):
            why = page.error or ("" if page.type else "the page has no type")
            if why and (path, why) not in faults:
                faults.append((path, why))
    if faults:
        path, why = faults[0]
        why = " ".join(why.split())
        raise DataError(f"{shown(root, path)}: {why}. The command stops at a page or a folder of the graph that it "
                        f"cannot read ({len(faults)} in all): run system_design.py check, then fix each file or "
                        "folder that it names")
    return bundle


def ref(directory, path) -> str:
    return "/" + Path(path).relative_to(Path(directory)).as_posix()
