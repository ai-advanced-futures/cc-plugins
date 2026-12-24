#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""The plugin folders that count as installed for the current project.

The discoverer writes this list to `--plugin-paths`, and `capability_resolver`
uses it to decide which stages run their native agent (ADR-067 decision 8).

An entry of `<claude-home>/plugins/installed_plugins.json` counts when:

- its scope is `user`, or its scope is `project` or `local` and its
  `projectPath` is the current project; and
- no settings file sets it to `false` in `enabledPlugins`. The files are read
  from the most local to the least: `<project>/.claude/settings.local.json`,
  `<project>/.claude/settings.json`, `<claude-home>/settings.json`. The first
  file that names the plugin decides. A plugin that no file names counts.

Usage:
    installed_plugins.py [--claude-home DIR] [--project DIR]

Prints a JSON array of absolute install paths.
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Optional

PROJECT_SCOPES = {"project", "local"}


def _read_json(path: Path) -> Optional[dict]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _enabled_flags(claude_home: Path, project: Path) -> list[dict]:
    """`enabledPlugins` of each settings file, the most local first."""
    files = [
        project / ".claude" / "settings.local.json",
        project / ".claude" / "settings.json",
        claude_home / "settings.json",
    ]
    flags = []
    for f in files:
        data = _read_json(f) or {}
        enabled = data.get("enabledPlugins")
        flags.append(enabled if isinstance(enabled, dict) else {})
    return flags


def _disabled(key: str, flags: list[dict]) -> bool:
    for enabled in flags:
        if key in enabled:
            return enabled[key] is False
    return False


def _same_dir(a: str, b: Path) -> bool:
    try:
        return Path(a).resolve() == b.resolve()
    except (OSError, RuntimeError):
        return False


def installed_plugin_paths(claude_home: Path, project: Path) -> list[str]:
    """The install paths that count as installed for `project`, in registry order."""
    claude_home, project = Path(claude_home), Path(project)
    registry = _read_json(claude_home / "plugins" / "installed_plugins.json") or {}
    plugins = registry.get("plugins")
    if not isinstance(plugins, dict):
        return []
    flags = _enabled_flags(claude_home, project)
    paths: list[str] = []
    for key, entries in plugins.items():
        if _disabled(key, flags) or not isinstance(entries, list):
            continue
        for e in entries:
            if not isinstance(e, dict) or not isinstance(e.get("installPath"), str):
                continue
            scope = e.get("scope")
            if scope == "user":
                pass
            elif scope in PROJECT_SCOPES and isinstance(e.get("projectPath"), str):
                if not _same_dir(e["projectPath"], project):
                    continue
            else:
                continue
            if e["installPath"] not in paths:
                paths.append(e["installPath"])
    return paths


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--claude-home", default=str(Path.home() / ".claude"))
    ap.add_argument("--project", default=str(Path.cwd()))
    args = ap.parse_args(argv)
    print(json.dumps(installed_plugin_paths(Path(args.claude_home), Path(args.project))))
    return 0


if __name__ == "__main__":
    sys.dont_write_bytecode = True  # the import writes no cache file into the plugin folder
    import caller_folder
    caller_folder.enter()
    sys.exit(main())
