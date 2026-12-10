"""The bundle: its folder from the registry, and its pages."""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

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
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8", newline="\n")
    return True


def bundle_dir(root) -> Path:
    entry = read_registry(root).get(GRAPH)
    if not entry:
        raise UsageError(f"the system-design graph is not in {REGISTRY}. Run /system-design:setup first.")
    directory = Path(root) / entry["path"]
    if not directory.is_dir():
        raise UsageError(f"the folder {entry['path']} does not exist. Run /system-design:setup first.")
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
