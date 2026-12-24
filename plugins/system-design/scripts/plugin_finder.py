#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""plugin_finder.py: find the root of a plugin that this plugin calls (PLAN-STORY-937).

  plugin_finder.py <name> <probe path> [--project <folder>]... [--no-cache]

Exit 0: stdout has the root of the first candidate that holds <probe path> and whose .claude-plugin/plugin.json
names <name>, with / separators.
Exit 1: no candidate passes. stdout has 1 line with each place that the script read, and why it gave no plugin.
Exit 2: the use is not valid.
Exit 3: no candidate passes, and the script could not read 1 or more of the places (for example, it has no
permission), so the plugin can be installed. Exit 3 also when the script cannot go to the folder of the caller
(caller_folder.py). With exit 2 and exit 3, stderr has the cause and stdout is empty.

The order of the candidates:
  1. The sibling folder of this plugin, then the <name>-runtime skill of a skills install.
  2. With no --project, the home install <config folder>/plugins/<name>.
  3. With --project, the installs of installed_plugins.json: for each project in turn, scope local, then scope
     project. Then the home install, then the installs of scope user. An installPath must be in the plugin cache.
  4. The marketplace folder of this plugin in the plugin cache, then all of the cache, the highest version first.
     With --no-cache, the script does not try these folders.
The config folder is $CLAUDE_CONFIG_DIR when it is set and not empty, else ~/.claude (STORY-281).
The script never tries a folder of the project, because a project can hold files that the person did not write
(STORY-202).

It starts no other program, so it runs with no bash and no python3 on PATH. On Windows, a folder can have the form
/c/x, /cygdrive/c/x, C:/x or C:\\x. Standard library only, Python 3.9 or newer.

The same file ships in each plugin that has it: `ls plugins/*/scripts/plugin_finder.py` lists the copies. Change them
together. A knowledge test keeps them identical.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import stat
import sys
from pathlib import Path

OWN_ROOT = Path(__file__).resolve().parents[1]  # the plugin that holds this copy
MAX_DEPTH = 6  # the levels of the cache walk
NAME = re.compile(r"[a-z0-9][a-z0-9-]*")
PART = re.compile(r"[A-Za-z0-9._-]+")
ABSENT = (FileNotFoundError, NotADirectoryError)  # each other OSError says that a place could not be read
_RUN = re.compile(r"(\d+)|(\D+)")
# The path forms of a Windows shell (STORY-179).
IS_WINDOWS = os.name == "nt"
FORMS = (re.compile(r"[/\\](?:cygdrive[/\\])?([A-Za-z])(?:[/\\](.*))?", re.S),
         re.compile(r"([A-Za-z]):[/\\](.*)", re.S))


def drive(letter: str) -> str:
    """The folder of a drive letter. A test replaces it to map a drive to a temporary folder."""
    return f"{letter.upper()}:/"


def native(raw: str) -> Path:
    """The path of the platform for a root in one of the forms above.
    Off Windows, and for each other form, the text stays as it is."""
    if IS_WINDOWS:
        for form in FORMS:
            match = form.fullmatch(raw)
            if match:
                rest = (match.group(2) or "").replace("\\", "/").strip("/")
                return Path(drive(match.group(1)) + rest)
    return Path(raw)


def form_fault(name, probe_path) -> str:
    """Why the form of the name or of the probe path is not valid, or "" when both are valid."""
    if not isinstance(name, str) or not NAME.fullmatch(name):
        return f"the plugin name is not valid: {name}"
    if any(part in (".", "..") or not PART.fullmatch(part) for part in str(probe_path).split("/")):
        return f"the probe path is not valid: {probe_path}"
    return ""


def config_dir() -> Path | None:
    """The Claude config folder: $CLAUDE_CONFIG_DIR when it is set and not empty, else ~/.claude (STORY-281).

    A relative value gives None, because it would name a folder of the current project (STORY-202).
    """
    raw = os.environ.get("CLAUDE_CONFIG_DIR")
    config = native(raw) if raw else Path.home() / ".claude"
    return config if config.is_absolute() else None


def version_key(name: str):
    """A key like GNU sort -V: digit runs compare as numbers, other runs as text (D-10726)."""
    return [(0, int(d), "") if d else (1, 0, s) for d, s in _RUN.findall(name)]


def _mode(path: Path) -> int:
    """The st_mode of the path, or 0 when nothing is there. Path.exists and Path.is_file do not do this: for a path
    with no permission, they give an error in Python 3.13 and False in Python 3.14."""
    try:
        return path.stat().st_mode
    except ABSENT:
        return 0


def _name_of(folder: Path):
    try:
        return json.loads((folder / ".claude-plugin" / "plugin.json").read_text("utf-8"))["name"]
    except (*ABSENT, ValueError, KeyError, TypeError):
        return None


def _versions(folder: Path) -> list[Path]:
    try:
        return sorted(folder.iterdir(), key=lambda p: version_key(p.name), reverse=True)
    except ABSENT:
        return []


def _native(raw):
    return native(raw) if isinstance(raw, str) and raw else None


def _records(plugins_dir: Path, name, projects, cache_root: Path, own_market: str, causes: list):
    """The recorded installs of installed_plugins.json (STORY-800).
    The value "-" stands for the home install. installPath and projectPath go through native (D-10727)."""
    records = plugins_dir / "installed_plugins.json"
    try:
        plugins = json.loads(records.read_text("utf-8"))["plugins"]
    except (*ABSENT, ValueError, KeyError, TypeError):
        causes.append(f"no readable {records}")
        return ["-"]
    if not isinstance(plugins, dict):
        causes.append(f"no plugins object in {records}")
        return ["-"]
    keys = sorted(k for k in plugins if isinstance(k, str) and k.startswith(name + "@"))
    keys.sort(key=lambda k: k != name + "@" + own_market)

    def entries(key):
        value = plugins.get(key)
        return [e for e in value if isinstance(e, dict)] if isinstance(value, list) else []

    def place(e):
        path = _native(e.get("installPath"))
        if path is None or not path.is_absolute():
            causes.append(f"the installPath {e.get('installPath')!r} in {records} is not absolute")
            return None
        real = path.resolve()
        if real == cache_root or not real.is_relative_to(cache_root):
            causes.append(f"the installPath {path} in {records} is not in {cache_root}")
            return None
        return real

    order = []
    for here in projects:
        here = Path(here).resolve()
        for scope in ("local", "project"):
            for key in keys:
                for e in entries(key):
                    where = _native(e.get("projectPath"))
                    if e.get("scope") == scope and where is not None and where.resolve() == here:
                        order.append(place(e))
    order.append("-")
    for key in keys:
        for e in entries(key):
            if e.get("scope") == "user":
                order.append(place(e))
    if not keys:
        causes.append(f"no record of {name} in {records}")
    return [p for p in order if p]


def _cache_walk(base: Path, name, onerror) -> list[Path]:
    """The folders named <name> under base, at most MAX_DEPTH levels, in name order, with no link followed.
    `onerror` gets the error of each folder that os.walk cannot list."""
    found = []
    for top, dirs, _ in os.walk(base, onerror=onerror, followlinks=False):
        dirs.sort()
        depth = len(Path(top).relative_to(base).parts)
        found += [Path(top) / d for d in dirs if d == name and depth < MAX_DEPTH]
        if depth >= MAX_DEPTH - 1:
            dirs[:] = []
    return found


def siblings(name) -> tuple[Path, ...]:
    """The places next to this plugin: its sibling folder, and the <name>-runtime skill of a skills install."""
    own = OWN_ROOT.resolve()
    return own.parent / name, own.parent / f"{name}-runtime", own.parent.parent / name / f"{name}-runtime"


def _search(name, probe_path, projects, cache, causes, unread):
    def note(error: OSError):
        if not isinstance(error, ABSENT):
            unread.append(error)
            causes.append(f"cannot read {error.filename}: {error.strerror}")

    def attempt(look, *args, miss=None):
        """look(*args), or `miss` when it cannot read a place, so the search goes on with the next place."""
        try:
            return look(*args)
        except OSError as error:
            note(error)
            return miss

    def hit(candidate: Path):
        if not stat.S_ISREG(_mode(candidate / probe_path)):
            causes.append(f"no {probe_path} in {candidate}")
            return None
        if _name_of(candidate) != name:
            causes.append(f"{candidate}/.claude-plugin/plugin.json does not name {name}")
            return None
        return candidate.resolve()

    def quiet(candidate: Path):
        return attempt(lambda: hit(candidate) if _mode(candidate) else None)

    def newest(folder: Path):
        for version in attempt(_versions, folder, miss=[]):
            if root := attempt(lambda: hit(version) if stat.S_ISDIR(_mode(version)) else None):
                return root
        return None

    for candidate in siblings(name):
        if root := quiet(candidate):
            return root
    config = config_dir()
    if config is None:
        causes.append(f"the config folder {os.environ.get('CLAUDE_CONFIG_DIR')} is not absolute")
        return None
    plugins_dir = config / "plugins"
    home = plugins_dir / name
    if not projects and (root := quiet(home)):
        return root
    cache_dir = plugins_dir / "cache"
    cache_root = cache_dir.resolve() if stat.S_ISDIR(attempt(_mode, cache_dir, miss=0)) else None
    own_market = OWN_ROOT.resolve().parent.parent
    if projects:
        if cache_root is not None:
            for place in attempt(_records, plugins_dir, name, projects, cache_root, own_market.name, causes, miss=["-"]):
                if root := quiet(home if place == "-" else place):
                    return root
        if root := quiet(home):
            return root
    if not attempt(_mode, home, miss=1):
        causes.append(f"no folder {home}")
    if not cache:
        return None
    if cache_root is None:
        causes.append(f"no folder {cache_dir}")
        return None
    if own_market.parent == cache_root:
        if root := newest(own_market / name):
            return root
    folders = _cache_walk(cache_dir, name, note)
    if not folders:
        causes.append(f"no folder {name} in {cache_dir}")
    for folder in folders:
        if root := quiet(folder) or newest(folder):
            return root
    return None


def search(name, probe_path, projects=(), cache=True) -> tuple[Path | None, str, bool]:
    """The root of the plugin, or None. Then the line that names each place and its cause ("" after a hit).
    Then True when no candidate passes and a place could not be read, so the plugin can be installed."""
    causes: list[str] = []
    unread: list[OSError] = []
    root = _search(name, probe_path, projects, cache, causes, unread)
    if root is not None:
        return root, "", False
    return None, "; ".join(dict.fromkeys(causes)) or f"no candidate folder of {name}", bool(unread)


def _project(raw: str) -> Path:
    folder = native(raw)
    if not folder.is_absolute():
        raise argparse.ArgumentTypeError(f"the project folder is not absolute: {raw}")
    return folder


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="plugin_finder.py", add_help=False, allow_abbrev=False)
    parser.add_argument("name")
    parser.add_argument("probe_path")
    parser.add_argument("--project", action="append", default=[], type=_project, metavar="FOLDER")
    parser.add_argument("--no-cache", action="store_true")
    args = parser.parse_args(argv)
    if fault := form_fault(args.name, args.probe_path):
        parser.error(fault)
    try:
        root, miss, stopped = search(args.name, args.probe_path, args.project, not args.no_cache)
    except (OSError, RuntimeError) as error:  # Python exits 1 for an error that nothing catches, and 1 is a miss here
        print(f"plugin_finder.py: the search stopped: {error}", file=sys.stderr)
        return 3
    if stopped:
        print(f"plugin_finder.py: the search is not complete: {miss}", file=sys.stderr)
        return 3
    # print writes the code page and CRLF on Windows, and the caller reads UTF-8 lines.
    sys.stdout.reconfigure(encoding="utf-8", newline="\n")  # type: ignore[union-attr]
    print(miss if root is None else root.as_posix())
    return 1 if root is None else 0


if __name__ == "__main__":
    sys.dont_write_bytecode = True  # the import writes no cache file into the plugin folder
    sys.path.append(str(Path(__file__).resolve().parent))  # Python with -I does not look in this folder
    try:
        import caller_folder
    except Exception as error:  # Python exits 1 for an error that nothing catches, and 1 is a miss here
        print(f"plugin_finder.py: the search did not start: {error}", file=sys.stderr)
        sys.exit(3)
    caller_folder.enter(3)
    sys.exit(main())
