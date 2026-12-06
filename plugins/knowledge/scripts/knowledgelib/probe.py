"""Find another plugin in the order of probe-plugin.sh (standard section 9), in Python with no subprocess
(STORY-180), so a run with no bash and no python3 on PATH finds it.

The script never takes a plugin from the project folder (STORY-202). The checks below apply at each place
that uses a `plugin` or `save_code` value of a manifest: the value is a plugin name or a relative path, the pair
is one of a known brain, the root is an install place, and the save code is inside the root.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path

from knowledgelib import DataError, rootpath

_RUN = re.compile(r"(\d+)|(\D+)")
MAX_DEPTH = 6  # the -maxdepth of the cache walk of probe-plugin.sh
_MISS = [""]
NAME = re.compile(r"[a-z0-9][a-z0-9-]*")
PART = re.compile(r"[A-Za-z0-9._-]+")
OWN_ROOT = Path(__file__).resolve().parents[2]  # the knowledge plugin, as own_root of probe-plugin.sh
# The known pairs of plugin and save_code (issue #829). A PR that adds a brain plugin adds its pair here.
BRAINS = {
    "architecture": "scripts/adr.py",
    "business-case": "scripts/bc_graph.py",
    "business-domain": "scripts/ddd.py",
    "competitive-intelligence": "scripts/ci_graph.py",
    "jtbd-market-discovery": "scripts/jtbd_graph.py",
    "knowledge": "scripts/knowledge_graph.py",
    "mission-control": "scripts/mission_graph.py",
    "product": "scripts/prd.py",
    "system-design": "scripts/system_design.py",
    "ux-hci-design": "scripts/ux_graph.py",
    "value-ip": "scripts/vip_graph.py",
}


def check(name, probe_path) -> None:
    """Refuse a value that is not a plugin name, a path in the plugin, or the pair of a known brain."""
    if not isinstance(name, str) or not NAME.fullmatch(name):
        raise DataError(f"the plugin name is not valid: {name}")
    parts = str(probe_path).split("/")
    if any(part in (".", "..") or not PART.fullmatch(part) for part in parts):
        raise DataError(f"the probe path is not valid: {probe_path}")
    if BRAINS.get(name) != probe_path:
        raise DataError(f"{name} with {probe_path} is not the pair of a known brain")


def config_dir() -> Path | None:
    """The Claude config folder: $CLAUDE_CONFIG_DIR when it is set and not empty, else ~/.claude (STORY-281).

    A relative value gives None, because it would name a folder of the current project (STORY-202). The script
    probe-plugin.sh reads the same variable in the same way.
    """
    raw = os.environ.get("CLAUDE_CONFIG_DIR")
    config = rootpath.native(raw) if raw else Path.home() / ".claude"
    return config if config.is_absolute() else None


def install_place(root, name) -> bool:
    root = Path(root).resolve()
    fixed = [OWN_ROOT.parent / name, OWN_ROOT.parent / f"{name}-runtime",
             OWN_ROOT.parent.parent / name / f"{name}-runtime"]
    config = config_dir()
    if config is not None:
        fixed.append(config / "plugins" / name)
    if any(root == place.resolve() for place in fixed):
        return True
    return config is not None and root.is_relative_to((config / "plugins" / "cache").resolve())


def version_key(name: str):
    """A key like GNU sort -V: digit runs compare as numbers, other runs as text (D-10726)."""
    return [(0, int(d), "") if d else (1, 0, s) for d, s in _RUN.findall(name)]


def last_miss() -> str:
    """The cause text of the last `find` that gave None, or "" after a hit (D-10722)."""
    return _MISS[0]


def _name_of(folder: Path):
    try:
        return json.loads((folder / ".claude-plugin" / "plugin.json").read_text("utf-8"))["name"]
    except Exception:
        return None


def _versions(folder: Path) -> list[Path]:
    try:
        subs = [p for p in folder.iterdir() if p.is_dir()]
    except OSError:
        return []
    return sorted(subs, key=lambda p: version_key(p.name), reverse=True)


def _native(raw):
    return rootpath.native(raw) if isinstance(raw, str) and raw else None


def _records(plugins_dir: Path, name, projects, cache_root: Path, own_market: str, causes: list):
    """The recorded installs of installed_plugins.json, in the order of probe-plugin.sh (STORY-800).
    The value "-" stands for the home install. installPath and projectPath go through rootpath.native (D-10727)."""
    records = plugins_dir / "installed_plugins.json"
    try:
        plugins = json.loads(records.read_text("utf-8"))["plugins"]
    except Exception:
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


def _cache_walk(base: Path, name) -> list[Path]:
    """The folders named <name> under base, at most MAX_DEPTH levels, in name order, with no link followed."""
    found = []
    for top, dirs, _ in os.walk(base, followlinks=False):
        dirs.sort()
        depth = len(Path(top).relative_to(base).parts)
        found += [Path(top) / d for d in dirs if d == name and depth < MAX_DEPTH]
        if depth >= MAX_DEPTH - 1:
            dirs[:] = []
    return found


def _search(name, probe_path, projects, cache, causes):
    def hit(candidate: Path):
        if not (candidate / probe_path).is_file():
            causes.append(f"no {probe_path} in {candidate}")
            return None
        if _name_of(candidate) != name:
            causes.append(f"{candidate}/.claude-plugin/plugin.json does not name {name}")
            return None
        return candidate.resolve()

    def quiet(candidate: Path):
        return hit(candidate) if candidate.exists() else None

    own = OWN_ROOT.resolve()
    for candidate in (own.parent / name, own.parent / f"{name}-runtime", own.parent.parent / name / f"{name}-runtime"):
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
    cache_root = cache_dir.resolve() if cache_dir.is_dir() else None
    own_market = own.parent.parent
    if projects:
        if cache_root is not None:
            for place in _records(plugins_dir, name, projects, cache_root, own_market.name, causes):
                if root := quiet(home if place == "-" else place):
                    return root
        if root := quiet(home):
            return root
    if not home.exists():
        causes.append(f"no folder {home}")
    if not cache:
        return None
    if cache_root is None:
        causes.append(f"no folder {cache_dir}")
        return None
    if own_market.parent == cache_root:
        for version in _versions(own_market / name):
            if root := hit(version):
                return root
    folders = _cache_walk(cache_dir, name)
    if not folders:
        causes.append(f"no folder {name} in {cache_dir}")
    for folder in folders:
        if root := quiet(folder):
            return root
        for version in _versions(folder):
            if root := hit(version):
                return root
    return None


def find(name: str, probe_path: str, projects=(), cache: bool = True) -> Path | None:
    """The root of the plugin, or None. `projects` give the installs of this project first (STORY-800).
    With cache=False the finder does not try the cache folders, so only a recorded install counts.
    After None, last_miss() gives the places that the finder read and why each gave no plugin."""
    check(name, probe_path)
    causes: list[str] = []
    root = _search(name, probe_path, [Path(p) for p in projects], cache, causes)
    _MISS[0] = "" if root is not None else ("; ".join(dict.fromkeys(causes)) or f"no candidate folder of {name}")
    if root is not None and not install_place(root, name):
        raise DataError(f"the finder gave {root}, which is not an install place of {name}")
    return root


def projects_of(root) -> list[Path]:
    """The folders that Claude Code can record as the project of root, in order: root, then the main folder of its
    git repository when that is another folder (a linked worktree; plan_script of sofa uses the main folder)."""
    root = Path(root).resolve()
    try:
        result = subprocess.run(["git", "-C", str(root), "rev-parse", "--path-format=absolute", "--git-common-dir"],
                                capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return [root]
    common = Path(result.stdout.strip()) if result.returncode == 0 and result.stdout.strip() else None
    main = common.parent.resolve() if common is not None and common.name == ".git" else root
    return [root] if main == root else [root, main]


def inside(plugin_root, rel) -> Path:
    """The path <plugin_root>/<rel> after symbolic links, which must be in the plugin folder."""
    root = Path(plugin_root).resolve()
    path = (root / rel).resolve()
    if not path.is_relative_to(root):
        raise DataError(f"{rel} is not in the plugin folder {root}")
    return path


def locate(name, save_code, finder=find) -> tuple[Path, Path] | None:
    """The plugin root and the save code of a brain, or None when the plugin is not installed.

    Each caller uses this function, so no caller skips a check. `finder` is a test stand-in, which skips the
    check inside `find`, so this function runs the check too.
    """
    check(name, save_code)
    root = finder(name, save_code)
    return None if root is None else (Path(root), inside(root, save_code))
