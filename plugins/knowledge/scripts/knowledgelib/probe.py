"""Find another plugin with the search of scripts/plugin_finder.py (standard section 9), with no subprocess
(STORY-180), so a run with no bash and no python3 on PATH finds it.

The search never takes a plugin from the project folder (STORY-202). The checks below apply at each place
that uses a `plugin` or `save_code` value of a manifest: the value is a plugin name or a relative path, the pair
is one of a known brain, the root is an install place, and the save code is inside the root.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

import plugin_finder
from knowledgelib import DataError

_MISS = [""]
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
    if fault := plugin_finder.form_fault(name, probe_path):
        raise DataError(fault)
    if BRAINS.get(name) != probe_path:
        raise DataError(f"{name} with {probe_path} is not the pair of a known brain")


def install_place(root, name) -> bool:
    root = Path(root).resolve()
    fixed = [*plugin_finder.siblings(name)]
    config = plugin_finder.config_dir()
    if config is not None:
        fixed.append(config / "plugins" / name)
    if any(root == place.resolve() for place in fixed):
        return True
    return config is not None and root.is_relative_to((config / "plugins" / "cache").resolve())


def last_miss() -> str:
    """The cause text of the last `find` that gave None, or "" after a hit (D-10722)."""
    return _MISS[0]


def find(name: str, probe_path: str, projects=(), cache: bool = True) -> Path | None:
    """The root of the plugin, or None. `projects` give the installs of this project first (STORY-800).
    With cache=False the finder does not try the cache folders, so only a recorded install counts.
    After None, last_miss() gives the places that the finder read and why each gave no plugin."""
    check(name, probe_path)
    root, _MISS[0], _ = plugin_finder.search(name, probe_path, [Path(p) for p in projects], cache)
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
