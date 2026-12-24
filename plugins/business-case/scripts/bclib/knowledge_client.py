"""Read other graphs through the knowledge plugin: the finder, then a subprocess (A10)."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from bclib import DataError

FINDER = Path(__file__).resolve().parents[1] / "plugin_finder.py"


def project_options(root) -> list:
    """The --project options of the finder for root (PLAN-STORY-832): the git top level of root, then the main
    folder of its repository when that is another folder (a linked worktree), as projects_of of the knowledge
    plugin gives them. Outside a git repository: root only."""
    root = Path(root).resolve()
    folders = [root]
    try:
        done = subprocess.run(["git", "-C", str(root), "rev-parse", "--path-format=absolute", "--show-toplevel",
                               "--git-common-dir"], capture_output=True, text=True, timeout=10,
                               start_new_session=True)
    except (OSError, subprocess.SubprocessError):
        done = None
    lines = done.stdout.splitlines() if done is not None and done.returncode == 0 else []
    if len(lines) == 2:
        top, common = Path(lines[0]).resolve(), Path(lines[1])
        folders = [top]
        if common.name == ".git" and common.parent.resolve() != top:
            folders.append(common.parent.resolve())
    return [option for folder in folders for option in ("--project", str(folder))]


class Knowledge:
    def __init__(self, root, script):
        self.root = Path(root)
        self.script = Path(script)

    @classmethod
    def find(cls, root):
        """(the client, "", ""), or (None, what is wrong, the cause) when the finder gives no plugin."""
        result = subprocess.run([sys.executable, "-I", str(FINDER), "knowledge", "scripts/knowledge.py", *project_options(root)],
                                capture_output=True, encoding="utf-8", errors="replace")
        out = result.stdout.strip()
        if result.returncode == 0:
            return cls(root, Path(out) / "scripts" / "knowledge.py"), "", ""
        if result.returncode == 1:
            return None, "the knowledge plugin is not installed", out
        return (None, "the search for the knowledge plugin is not complete",
                f"exit {result.returncode}: {' '.join(result.stderr.split())}")

    def _run(self, *args):
        return subprocess.run([sys.executable, str(self.script), "--root", str(self.root), *args],
                              capture_output=True, text=True)

    def show(self, links) -> dict:
        links = sorted(set(links))
        if not links:
            return {}
        result = self._run("show", "--cache-only", *links)
        if result.returncode != 0:
            raise DataError(f"knowledge.py show failed: {result.stderr.strip()}")
        return {entry["link"]: entry for entry in json.loads(result.stdout)}

    def pages(self, graph, type_name=None):
        result = self._run("pages", graph, *(["--type", type_name] if type_name else []))
        if result.returncode == 2:
            return None
        if result.returncode != 0:
            raise DataError(f"knowledge.py pages failed: {result.stderr.strip()}")
        return json.loads(result.stdout)
