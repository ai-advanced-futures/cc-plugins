#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Command line for the library calls that the tech-contracts agents make.

Run:

    uv run --quiet --directory "<plugin root>" "<plugin root>/scripts/tc_cli.py" <subcommand> [options]

Subcommands:
    new-id [--short]                           a new UUID (8 characters with --short)
    now                                        the time now, UTC, ISO 8601
    validate --contract-file F --type T        clause check of a contract (JSON)
    clause-library --type T                    the clause library of a contract type (JSON)
    jurisdictions --jurisdiction J ... [--type T] [--health-data]
                                               the regulations that apply (JSON)
    compliance --contract-file F --regulation R ...
                                               compliance check of a contract (JSON)
    playbook --type T [--base-dir D]           the playbook of the project (text)
    redline --original F --revised F [--reasons F]
                                               annotated diff of 2 texts (JSON)
    parse-address --raw R [--heading H]        a clause address, normalized (JSON)

A contract is passed as a file, not as an argument. Relative paths are read from the working folder.
Exit codes: 0 ok, 1 data error or an unknown caller folder (the cause is on stderr), 2 usage error.
"""
from __future__ import annotations

import argparse
import dataclasses
import json
import sys
import uuid
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path

# The library modules import `scripts.<module>`, so the plugin folder goes on the path.
PLUGIN_ROOT = Path(__file__).resolve().parent.parent
if str(PLUGIN_ROOT) not in sys.path:
    sys.path.insert(0, str(PLUGIN_ROOT))

if __name__ == "__main__":
    sys.dont_write_bytecode = True  # the imports write no cache file into the plugin folder

from scripts.clause_address_parser import ClauseAddressParser  # noqa: E402
from scripts.clause_validator import load_clause_library, validate_contract  # noqa: E402
from scripts.compliance_checker import check_compliance  # noqa: E402
from scripts.jurisdiction_mapper import map_jurisdictions  # noqa: E402
from scripts.playbook_loader import format_playbook_summary, load_playbook  # noqa: E402
from scripts.redline_generator import generate_redline  # noqa: E402


def _plain(value):
    """A value that json.dumps can write: dataclasses become dicts, enums their values."""
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return {f.name: _plain(getattr(value, f.name)) for f in dataclasses.fields(value)}
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, dict):
        return {str(k): _plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(v) for v in value]
    if isinstance(value, Path):
        return str(value)
    return value


def _json(value) -> str:
    return json.dumps(_plain(value), indent=2)


def _read(path: str) -> str:
    return Path(path).read_text(encoding="utf-8")


def cmd_new_id(args) -> str:
    value = str(uuid.uuid4())
    return value.replace("-", "")[:8] if args.short else value


def cmd_now(args) -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def cmd_validate(args) -> str:
    return _json(validate_contract(_read(args.contract_file), args.type))


def cmd_clause_library(args) -> str:
    return _json(load_clause_library(args.type))


def cmd_jurisdictions(args) -> str:
    return _json(map_jurisdictions(args.jurisdiction, contract_type=args.type, has_health_data=args.health_data))


def cmd_compliance(args) -> str:
    return _json(check_compliance(_read(args.contract_file), args.regulation))


def cmd_playbook(args) -> str:
    result = load_playbook(args.type, base_dir=Path(args.base_dir))
    return "\n".join([
        format_playbook_summary(result),
        f"PLAYBOOK_LOADED: {result.loaded}",
        f"PLAYBOOK_ORG: {result.org_playbook_path}",
        f"PLAYBOOK_TYPE: {result.type_playbook_path}",
    ])


def cmd_redline(args) -> str:
    try:
        reasons = json.loads(_read(args.reasons)) if args.reasons else None
    except json.JSONDecodeError as exc:
        raise ValueError(f"{args.reasons}: not valid JSON ({exc})") from exc
    if reasons is not None and not (isinstance(reasons, dict)
                                    and all(isinstance(v, str) for v in reasons.values())):
        raise ValueError(f"{args.reasons}: the reasons file must be a JSON object of text to text")
    return _json(generate_redline(_read(args.original), _read(args.revised), reasons))


def cmd_parse_address(args) -> str:
    return _json(ClauseAddressParser().parse(args.raw, args.heading))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="tc_cli.py", description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True, metavar="<subcommand>")

    def add(name, func, help_text):
        p = sub.add_parser(name, help=help_text)
        p.set_defaults(func=func)
        return p

    add("new-id", cmd_new_id, "a new UUID").add_argument("--short", action="store_true")
    add("now", cmd_now, "the time now, UTC")
    p = add("validate", cmd_validate, "clause check of a contract")
    p.add_argument("--contract-file", required=True)
    p.add_argument("--type", required=True)
    add("clause-library", cmd_clause_library, "the clause library of a type").add_argument("--type", required=True)
    p = add("jurisdictions", cmd_jurisdictions, "the regulations that apply")
    p.add_argument("--jurisdiction", action="append", default=[])
    p.add_argument("--type", default=None)
    p.add_argument("--health-data", action="store_true")
    p = add("compliance", cmd_compliance, "compliance check of a contract")
    p.add_argument("--contract-file", required=True)
    p.add_argument("--regulation", action="append", required=True)
    p = add("playbook", cmd_playbook, "the playbook of the project")
    p.add_argument("--type", required=True)
    p.add_argument("--base-dir", default=".tech-contracts")
    p = add("redline", cmd_redline, "annotated diff of 2 texts")
    p.add_argument("--original", required=True)
    p.add_argument("--revised", required=True)
    p.add_argument("--reasons", default=None, help="a JSON file: text snippet -> reason")
    p = add("parse-address", cmd_parse_address, "a clause address, normalized")
    p.add_argument("--raw", required=True)
    p.add_argument("--heading", default="")
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        out = args.func(args)
    except (OSError, ValueError, KeyError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(out)
    return 0


if __name__ == "__main__":
    import caller_folder
    caller_folder.enter()
    sys.exit(main())
