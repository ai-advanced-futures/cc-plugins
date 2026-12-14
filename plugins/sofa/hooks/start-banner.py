#!/usr/bin/env python3
"""start-banner: the UserPromptExpansion hook of the skill sofa:start.

When a person types `/sofa:start`, it prints 1 JSON object with a `systemMessage`. Claude Code shows that
text to the person before the skill runs. In a terminal (`CLAUDE_CODE_ENTRYPOINT` is `cli`) the text is the
drawing of the name SOFA and the version of the plugin. In each other client it is 1 plain line, because
the drawing needs a font in which each character has the same width.

The version is the `version` of `../.claude-plugin/plugin.json`, read at each run, because the version PR
changes it. With no manifest or no version, the text says `unknown`.

It changes nothing and reads no input. On each error it prints nothing and exits 0, so it cannot stop a start.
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


def version():
    """The version of the plugin manifest, or `unknown`."""
    try:
        value = json.loads((PLUGIN_ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8")).get("version")
    except (OSError, ValueError, AttributeError):
        return "unknown"
    return value if isinstance(value, str) and value else "unknown"


def drawing(found):
    """The name and the version, for a font in which each character has the same width."""
    lines = LETTERS + ["S O F T W A R E   F A C T O R Y".center(WIDTH).rstrip(), f" v{found} ".center(WIDTH, "─")]
    return "\nStarting the software factory...\n\n" + "\n".join(INDENT + line for line in lines) + "\n"


def message(entrypoint):
    found = version()
    return drawing(found) if entrypoint == "cli" else f"SOFA v{found}: starting the software factory."


def main():
    try:
        sys.stdout.write(json.dumps({"systemMessage": message(os.environ.get("CLAUDE_CODE_ENTRYPOINT"))}))
    except Exception:  # noqa: BLE001 - the banner must not stop a start
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
