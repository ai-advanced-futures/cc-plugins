#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""CLI wrapper for lib.mission_status.write_status.

Invoked by agents (orchestrator) that need to update mission-status.json
from a shell context.

Usage:
  uv run --quiet --directory "<plugin root>" "<plugin root>/scripts/mission-status-write.py" \\
      --mission-dir .mission-012 \\
      --writer-role orchestrator \\
      --field mission_id=012 \\
      --field mission_name="Innovation Platform"
"""
import argparse
import sys
from pathlib import Path

_PLUGIN_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_PLUGIN_ROOT / "lib"))
if __name__ == "__main__":
    sys.dont_write_bytecode = True  # the imports write no cache file into the plugin folder

from mission_status import write_status  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mission-dir", required=True, type=Path)
    ap.add_argument("--writer-role", required=True, choices=["runner", "orchestrator"])
    ap.add_argument("--field", action="append", default=[],
                    help="key=value pair (repeatable)")
    args = ap.parse_args()

    fields = {}
    for entry in args.field:
        if "=" not in entry:
            print(f"bad --field: {entry!r}", file=sys.stderr)
            return 2
        k, v = entry.split("=", 1)
        try:
            v = int(v)
        except ValueError:
            try:
                v = float(v)
            except ValueError:
                pass
        fields[k] = v

    try:
        write_status(args.mission_dir, writer_role=args.writer_role, fields=fields)
    except Exception as e:
        print(f"mission-status-write failed: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    import caller_folder
    caller_folder.enter()
    sys.exit(main())
