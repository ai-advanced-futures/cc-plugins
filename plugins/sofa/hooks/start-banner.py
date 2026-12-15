#!/usr/bin/env python3
"""start-banner: the UserPromptExpansion hook of the skills sofa:start and sofa:setup.

When a person types `/sofa:start` or `/sofa:setup`, it prints 1 JSON object with a `systemMessage`. Claude
Code shows that text to the person before the skill runs. In a terminal (`CLAUDE_CODE_ENTRYPOINT` is `cli`)
the text is the drawing of the name SOFA and the version of the plugin. In each other client it is 1 plain
line, because the drawing needs a font in which each character has the same width.

It reads `command_name` of the hook input on stdin to choose the first words: `Setting up` for
`sofa:setup`, and `Starting` for each other value, also for bad input.

The version is the `version` of `../.claude-plugin/plugin.json`, read at each run, because the version PR
changes it. With no manifest or no version, the text says `unknown`.

It changes nothing. On each error it prints nothing and exits 0, so it cannot stop a start or a setup.
"""
import json
import os
import sys
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
LETTERS = [
    "███████╗ ██████╗ ███████╗ █████╗",
    "██╔════╝██╔═══██╗██╔════╝██╔══██╗",
    "███████╗██║   ██║█████╗  ███████║",
    "╚════██║██║   ██║██╔══╝  ██╔══██║",
    "███████║╚██████╔╝██║     ██║  ██║",
    "╚══════╝ ╚═════╝ ╚═╝     ╚═╝  ╚═╝",
]
WIDTH = max(len(line) for line in LETTERS)
INDENT = "  "
ACTIONS = {"sofa:setup": ("Setting up", "setting up")}
DEFAULT_ACTION = ("Starting", "starting")


def action(raw):
    """The 2 forms of the first words for the command of the hook input."""
    try:
        name = json.loads(raw).get("command_name")
    except (ValueError, AttributeError):
        return DEFAULT_ACTION
    return ACTIONS.get(name, DEFAULT_ACTION) if isinstance(name, str) else DEFAULT_ACTION


def version():
    """The version of the plugin manifest, or `unknown`."""
    try:
        value = json.loads((PLUGIN_ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8")).get("version")
    except (OSError, ValueError, AttributeError):
        return "unknown"
    return value if isinstance(value, str) and value else "unknown"


def drawing(found, verb):
    """The name and the version, for a font in which each character has the same width."""
    lines = LETTERS + ["S O F T W A R E   F A C T O R Y".center(WIDTH).rstrip(), f" v{found} ".center(WIDTH, "─")]
    return f"\n{verb} the software factory...\n\n" + "\n".join(INDENT + line for line in lines) + "\n"


def message(entrypoint, raw):
    found = version()
    title, plain = action(raw)
    return drawing(found, title) if entrypoint == "cli" else f"SOFA v{found}: {plain} the software factory."


def main():
    try:
        sys.stdout.write(json.dumps({"systemMessage": message(os.environ.get("CLAUDE_CODE_ENTRYPOINT"), sys.stdin.read())}))
    except Exception:  # noqa: BLE001 - the banner must not stop a start
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
