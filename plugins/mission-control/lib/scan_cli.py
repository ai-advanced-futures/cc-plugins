# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
# plugins/mission-control/lib/scan_cli.py
"""Registry-aware recall CLI — emits a compact candidate shortlist as JSON.

Run by the discovery-scanner agent in an isolated context. Reads the installed-
plugins registry, resolves installPaths, and finds goal-relevant agents. Recall
only: NO scoring (grep is binary); the agent reranks. Bare sibling import
(ADR-056) — lives in lib/ so subagent_scanner resolves when run as a script.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

if __name__ == "__main__":
    sys.dont_write_bytecode = True  # the imports write no cache file into the plugin folder

from subagent_scanner import (
    ADVERSARIAL_KEYWORDS,
    build_inventory_from_registry,
    find_relevant_subagents,
)


def _default_registry() -> Path:
    return Path("~/.claude/plugins/installed_plugins.json").expanduser()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Scan installed plugins for goal-relevant agents.")
    parser.add_argument("--goal", required=True)
    parser.add_argument("--registry", default=None)
    args = parser.parse_args(argv)

    registry = Path(args.registry).expanduser() if args.registry else _default_registry()
    if not registry.exists():
        print(f"scan_cli: registry not found: {registry}", file=sys.stderr)
        return 1

    try:
        inventory, registry_count = build_inventory_from_registry(registry)
    except (json.JSONDecodeError, ValueError) as e:
        print(f"scan_cli: malformed registry {registry}: {e}", file=sys.stderr)
        return 1
    except OSError as e:
        # TOCTOU race between the exists() check above and the read inside
        # build_inventory_from_registry, or an OS-level permission error.
        print(f"scan_cli: cannot read registry {registry}: {e}", file=sys.stderr)
        return 1
    result = find_relevant_subagents(args.goal, inventory=inventory, extra_keywords=sorted(ADVERSARIAL_KEYWORDS))

    candidates = [
        {"ref": e.qualified_name, "kind": "agent", "desc": e.description}
        for e in result.matches
    ]
    payload = {
        "candidates": candidates,
        "keywords_used": list(result.keywords_used),
        "registry_count": registry_count,
        "plugins_scanned": len({e.plugin for e in inventory}),
        "agents_scanned": len(inventory),
    }
    print(json.dumps(payload))
    return 0


if __name__ == "__main__":
    import caller_folder
    caller_folder.enter()
    sys.exit(main())
