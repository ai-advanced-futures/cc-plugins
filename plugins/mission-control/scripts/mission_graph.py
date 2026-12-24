#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml", "jsonschema"]
# ///
"""mission_graph.py: the save code and the brain check of the mission graph.

Every write of the mission graph goes through this script (brain standard, section 8; ADR-069). Exit 0
on success, 1 on a data error, a failed check, or a stale file, 2 on wrong input or an unknown caller folder.

usage: uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/scripts/mission_graph.py" --root <project root> <operation> [options]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

# PEP 723 gives `uv run` the packages. With a python3 that lacks one, the script names the package and the fix
# in one line and exits 2, never with a traceback. The modules of missionlib import yaml when they load, and
# jsonschema when a page is validated, so main() catches the second case too.
PACKAGES = {"yaml": "pyyaml", "jsonschema": "jsonschema"}
PLUGIN_NAME = "mission-control"
ROUTER_TEMPLATE = Path(__file__).resolve().parent.parent / "templates" / "claude-md-block.md"


def missing(error: ImportError) -> int:
    name = (error.name or "").split(".")[0]
    package = PACKAGES.get(name, name or "a")
    print(f"ERROR: the {package} package is missing. Run this script with `uv run`: "
          f'uv run --quiet --directory "${{CLAUDE_PLUGIN_ROOT}}" "${{CLAUDE_PLUGIN_ROOT}}/scripts/mission_graph.py" ...', file=sys.stderr)
    return 2


try:
    from bundle_files import LinkRefused  # noqa: E402
    from missionlib import DataError, UsageError, check, read, regen, writer  # noqa: E402
    from missionlib.bundle import DEFAULT_DIR, bundle_dir, lock, refuse_links, shown  # noqa: E402
    from missionlib.issues import report  # noqa: E402
except ImportError as _error:
    sys.exit(missing(_error))


def cmd_regen(args) -> int:
    if args.check:
        stale = regen.differences(args.root)
        for path in stale:
            print(f"STALE: {shown(args.root, path)}")
        return 1 if stale else 0
    for path in regen.write(args.root):
        print(f"wrote {shown(args.root, path)}")
    return 0


def add_regen(parser) -> None:
    parser.add_argument("--check", action="store_true", help="write nothing; exit 1 when a file is stale")


def cmd_check(args) -> int:
    return report(check.run(args.root), strict=args.strict)


def add_check(parser) -> None:
    parser.add_argument("--strict", action="store_true", help="exit 1 on a warning")


def cmd_init(args) -> int:
    print(f"made {shown(args.root, writer.init(args.root, args.dir, args.by))}")
    return 0


def add_init(parser) -> None:
    parser.add_argument("--dir", default=DEFAULT_DIR)
    parser.add_argument("--by", help="the actor")


def cmd_upgrade(args) -> int:
    changes = writer.upgrade(args.root, args.dir)
    print("\n".join(changes) if changes else "the bundle is on the standard: nothing to change")
    return 0


def add_upgrade(parser) -> None:
    parser.add_argument("--dir", help="the bundle folder (default: the registry entry)")


def cmd_router(args) -> int:
    """Write the router block of the mission graph into the CLAUDE.md of the project, with the byte copy
    of claude_md_router.py. The folder comes from the registry entry, which bundle_dir checks."""
    import claude_md_router

    folder = shown(args.root, bundle_dir(args.root))
    body = ROUTER_TEMPLATE.read_text(encoding="utf-8").replace("{{DIR}}", folder)
    try:
        path = claude_md_router.check_target(args.root, "CLAUDE.md")
    except claude_md_router.LinkRefused as error:
        raise DataError(str(error)) from error
    before = claude_md_router.read_text(path)
    try:
        after = claude_md_router.merge(before, PLUGIN_NAME, claude_md_router.render(PLUGIN_NAME, body))
    except ValueError as error:
        raise DataError(f"CLAUDE.md: {error}") from error
    if after == before:
        print("CLAUDE.md router: unchanged CLAUDE.md")
        return 0
    claude_md_router.write_text(path, after)
    print("CLAUDE.md router: written CLAUDE.md")
    return 0


def add_router(parser) -> None:
    """`router` takes no option: the folder is the one of the registry entry."""


def cmd_log(args) -> int:
    writer.log(args.root, args.operation, args.text, args.by)
    return 0


def add_log(parser) -> None:
    parser.add_argument("operation", help="Setup, Learn, Ingest, Forget, Upgrade, or Report")
    parser.add_argument("text")
    parser.add_argument("--by", help="the actor")


def cmd_new(args) -> int:
    print(shown(args.root, writer.new(args.root, args.type, args.title, args.description, args.set, args.by)))
    return 0


def add_new(parser) -> None:
    parser.add_argument("type")
    parser.add_argument("--title", required=True)
    parser.add_argument("--description", required=True)
    parser.add_argument("--set", action="append", default=[], metavar="KEY=YAML")
    parser.add_argument("--by", help="the actor")


def cmd_set(args) -> int:
    print(shown(args.root, writer.set_fields(args.root, args.key, args.pairs, args.by)))
    return 0


def add_set(parser) -> None:
    parser.add_argument("key", help="an ID, an alias, a bundle path, a run_id, or a mission_id")
    parser.add_argument("pairs", nargs="+", metavar="KEY=YAML")
    parser.add_argument("--by", help="the actor")


def cmd_link(args) -> int:
    print(shown(args.root, writer.link(args.root, args.key, args.field, args.target, args.by)))
    return 0


def cmd_unlink(args) -> int:
    print(shown(args.root, writer.unlink(args.root, args.key, args.field, args.target, args.by)))
    return 0


def add_link(parser) -> None:
    parser.add_argument("key")
    parser.add_argument("field")
    parser.add_argument("target")
    parser.add_argument("--by", help="the actor")


def cmd_remove(args) -> int:
    print(f"removed {shown(args.root, writer.remove(args.root, args.key, args.by))}")
    return 0


def cmd_verify_run(args) -> int:
    for path in writer.verify_run(args.root, args.key, args.by):
        print(shown(args.root, path))
    return 0


def add_verify_run(parser) -> None:
    parser.add_argument("key", help="a Run page: an ID, an alias, a bundle path, or its run_id")
    parser.add_argument("--by", required=True, help="human:<login>, because only a person accepts a run")


def cmd_resolve(args) -> int:
    print(shown(args.root, writer.resolve_key(args.root, args.key)))
    return 0


def add_key(parser) -> None:
    parser.add_argument("key")
    parser.add_argument("--by", help="the actor")


def cmd_pages(args) -> int:
    print(json.dumps(read.pages(args.root, args.type, args.run), indent=2, ensure_ascii=False))
    return 0


def add_pages(parser) -> None:
    parser.add_argument("type")
    parser.add_argument("--run", metavar="KEY", help="only the pages of this run")


def cmd_results(args) -> int:
    print(json.dumps(read.results(args.root, args.run, args.latest), indent=2, ensure_ascii=False))
    return 0


def add_results(parser) -> None:
    parser.add_argument("--run", metavar="KEY", help="a RUN ID or a run_id")
    parser.add_argument("--latest", action="store_true", help="the run that finished last")


def cmd_view(args) -> int:
    print(json.dumps(read.view(args.root, args.run), indent=2, ensure_ascii=False))
    return 0


def add_view(parser) -> None:
    parser.add_argument("run", help="a RUN ID, a run_id, or latest")


# (name, add arguments, run, help, writes): a command that writes holds the write lock of the graph.
COMMANDS = [
    ("init", add_init, cmd_init, "make the bundle, the manifest, the log, and the registry entry", True),
    ("upgrade", add_upgrade, cmd_upgrade, "bring an existing bundle to the standard", True),
    ("new", add_new, cmd_new, "make a page with the next ID", True),
    ("set", add_set, cmd_set, "change fields of a page", True),
    ("link", add_link, cmd_link, "add a typed link", True),
    ("unlink", add_link, cmd_unlink, "remove a typed link", True),
    ("remove", add_key, cmd_remove, "delete a page and retire its ID", True),
    ("resolve", add_key, cmd_resolve, "print the path of a page", False),
    ("verify-run", add_verify_run, cmd_verify_run,
     "a person accepts a run: it and its pages get status stable and one more verified entry", True),
    ("regen", add_regen, cmd_regen, "write the indexes, the LINKS blocks, and links.tsv", True),
    ("check", add_check, cmd_check, "run the brain check of the mission graph", False),
    ("log", add_log, cmd_log, "write one log.md entry", True),
    ("router", add_router, cmd_router, "write the router block of the mission graph into CLAUDE.md", False),
    ("pages", add_pages, cmd_pages, "print the pages of one type as JSON", False),
    ("results", add_results, cmd_results, "print the Outcome pages of a run as JSON", False),
    ("view", add_view, cmd_view, "print a run, its mission, and the pages of the run as JSON", False),
]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="mission_graph.py", description=__doc__.split("\n\n")[0])
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="the project root")
    sub = parser.add_subparsers(dest="subcommand", required=True)
    for name, add, run, help_text, writes in COMMANDS:
        command = sub.add_parser(name, help=help_text)
        add(command)
        if name in ("pages", "results", "view"):
            # Also after the command, so that a skill can grant 1 rule for each read command (PLAN-STORY-1368).
            # SUPPRESS keeps the value that `--root` before the command gave.
            command.add_argument("--root", type=Path, default=argparse.SUPPRESS, help="the project root")
        command.set_defaults(run_command=run, writes=writes)
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    args.root = args.root.resolve()
    try:
        # A write holds the exclusive lock, and each other command holds the shared lock. `regen --check`
        # writes nothing, so it holds the shared lock: the general check of the knowledge plugin runs it
        # while run_checks of a save holds the shared lock, and the exclusive lock would wait forever.
        reads = not args.writes or getattr(args, "check", False) is True
        if not reads:
            refuse_links(args.root, getattr(args, "dir", None), settings=args.subcommand in ("init", "upgrade"))
        with lock(args.root, shared=reads):
            return args.run_command(args)
    except UsageError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2
    except (DataError, LinkRefused) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    except ImportError as error:
        return missing(error)


if __name__ == "__main__":
    import caller_folder
    caller_folder.enter(2)
    sys.exit(main())
