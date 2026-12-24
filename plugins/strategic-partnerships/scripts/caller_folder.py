"""caller_folder.py: go back to the folder where the command was given (PLAN-STORY-1384).

A skill starts a script with `uv run --quiet --directory <P> <P>/scripts/<script>`, where <P> is the plugin folder, so
the script starts in the plugin folder. A script calls `enter()` first in its start code. A relative path of the command
then means the folder of the caller. Standard library only, Python 3.9 or newer.

The same file is next to each script that calls it: `git ls-files 'plugins/*/caller_folder.py'` lists the copies.
Change them together. tests/test_uv_run_form.py compares them.
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

# The path forms of a Windows shell. The rules are the same as in native() of plugin_finder.py.
IS_WINDOWS = os.name == "nt"
FORMS = (re.compile(r"[/\\](?:cygdrive[/\\])?([A-Za-z])(?:[/\\](.*))?", re.S),
         re.compile(r"([A-Za-z]):[/\\](.*)", re.S))


def _drive(letter: str) -> str:
    """The folder of a drive letter. A test replaces it to map a drive to a temporary folder."""
    return f"{letter.upper()}:/"


def _native(raw: str) -> str:
    """The path of the platform for a folder in one of the forms above. Each other text stays as it is."""
    if IS_WINDOWS:
        for form in FORMS:
            match = form.fullmatch(raw)
            if match:
                return _drive(match.group(1)) + (match.group(2) or "").replace("\\", "/").strip("/")
    return raw


def enter(error_code: int = 1) -> None:
    """Go from the plugin folder to the folder in PWD. In each other folder, do nothing.

    Exit with `error_code` when PWD gives no folder that the script can enter. A script whose exit 1 is an answer gives
    another code."""
    if os.environ.get("MC_SESSION_DIR"):
        return  # the runner of a hook sets it, and the hook stays in the plugin folder
    plugin = next((folder for folder in Path(__file__).resolve().parents
                   if (folder / ".claude-plugin" / "plugin.json").is_file()), None)
    if plugin is None or not os.path.samefile(os.curdir, plugin):
        return
    caller = _native(os.environ.get("PWD") or "")
    if not (os.path.isabs(caller) and os.path.isdir(caller)):
        print("ERROR: the caller folder is not known. Run the command from a shell that sets PWD.", file=sys.stderr)
        sys.exit(error_code)
    try:
        os.chdir(caller)
    except OSError as error:
        print(f"ERROR: the script cannot go to the caller folder: {error}", file=sys.stderr)
        sys.exit(error_code)
