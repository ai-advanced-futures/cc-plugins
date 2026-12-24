# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Check that each remediation of a DPO's accumulated register was applied (ADR-027).

usage: uv run --quiet --directory "<plugin root>" "<plugin root>/lib/remediation_check.py" --mission-dir <mission folder> --dpo N

Reads the active rules with `remediation_register.read_register` (superseded rules are left out)
and checks them with `remediation_verifier.verify_remediations`. Prints its result as one JSON
object: {"all_verified", "failures", "detail"}. Exit 0; 1 with an `ERROR: ` line when the DPO
has no folder; 2 on a usage error.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

if __name__ == "__main__":
    sys.dont_write_bytecode = True  # the imports write no cache file into the plugin folder

from dpo_path_resolver import DPONotFoundError  # noqa: E402
from remediation_register import read_register  # noqa: E402
from remediation_verifier import verify_remediations  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="remediation_check", description=__doc__.splitlines()[0])
    parser.add_argument("--mission-dir", required=True, type=Path)
    parser.add_argument("--dpo", required=True, type=int)
    args = parser.parse_args(argv)
    try:
        rules = read_register(args.mission_dir, args.dpo)
    except DPONotFoundError as error:
        sys.stderr.write(f"ERROR: {' '.join(str(error).split())}\n")
        return 1
    print(json.dumps(verify_remediations(rules)))
    return 0


if __name__ == "__main__":
    import caller_folder
    caller_folder.enter()
    sys.exit(main())
