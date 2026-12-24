#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml", "jsonschema"]
# ///
"""ddd.py — the one command of the business-domain plugin.

Each subcommand works on the bundle that `.claude/ddd.json` names, below the
root directory. The root is the current directory; --root changes it. The
script never finds the root from its own file location: it ships inside the
plugin and runs against a different repository.

Exit codes: 0 success, 1 an error in the bundle data, 2 wrong input
or an unknown caller folder.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

# PEP 723 gives `uv run` the packages. With plain python3 a missing package
# must name itself and exit 2, never raise a traceback.
try:
    import yaml  # noqa: F401
except ImportError:
    print("ERROR: the pyyaml package is missing. Run this script with "
          "`uv run`, or install it: pip install pyyaml", file=sys.stderr)
    sys.exit(2)

if __name__ == "__main__":
    sys.dont_write_bytecode = True  # the imports write no cache file into the plugin folder

from bundle_files import LinkRefused  # noqa: E402
from dddlib import DataError, UsageError  # noqa: E402
from dddlib import edit, ids, init_bundle, logbook, regen  # noqa: E402
from dddlib import new_page  # noqa: E402
from dddlib import check as check_mod  # noqa: E402
from dddlib import merge as merge_mod  # noqa: E402
from dddlib.bundle import read_whole  # noqa: E402
from dddlib.config import DEFAULT_DIR, bundle_dir, refuse_links  # noqa: E402
from dddlib.lock import write_lock  # noqa: E402
from dddlib.schema import plugin_actor  # noqa: E402


def _show(root: Path, paths) -> None:
    for path in paths:
        print(path.relative_to(root).as_posix())


def cmd_init(args) -> int:
    with write_lock(args.root):
        written = init_bundle.init(args.root, args.dir)
    _show(args.root, written)
    if not written:
        print("The bundle exists. init changed nothing.")
    return 0


def cmd_new(args) -> int:
    with write_lock(args.root):
        path = new_page.create(args.root, args.type, args.title,
                               args.description, args.status, args.set)
    _show(args.root, [path])
    return 0


def cmd_upgrade(args) -> int:
    from dddlib import standard
    with write_lock(args.root):
        changes = standard.upgrade(args.root)
    print("\n".join(changes) if changes else "the bundle is on the standard: nothing to change")
    return 0


def cmd_regen(args) -> int:
    if args.check:
        stale = regen.differences(read_whole(args.root))
        for path in stale:
            print(f"STALE: {path.relative_to(args.root).as_posix()}")
        return 1 if stale else 0
    with write_lock(args.root):
        _show(args.root, regen.write(args.root))
    return 0


def cmd_check(args) -> int:
    return check_mod.report(args.root, check_mod.run(args.root), args.strict)


def cmd_merge(args) -> int:
    with write_lock(args.root):
        written = merge_mod.merge(args.root, args.source, args.into, args.by)
    _show(args.root, written)
    return 0


def cmd_resolve(args) -> int:
    _show(args.root, [ids.resolve(read_whole(args.root), args.key)])
    return 0


def _day(value: str) -> str:
    from datetime import date
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError:
        raise argparse.ArgumentTypeError(f"not a date YYYY-MM-DD: {value!r}")


def _positive(value: str) -> int:
    if not value.isdigit() or int(value) < 1:
        raise argparse.ArgumentTypeError(f"not a whole number of 1 or more: {value!r}")
    return int(value)


def cmd_log(args) -> int:
    # PLAN-STORY-924: with no OPERATION, list the entries of `log/` and of
    # `log.md`, newest first. With OPERATION TEXT, write 1 entry file.
    if args.operation is None:
        entries = logbook.read_entries(bundle_dir(args.root))
        if args.since:
            entries = [e for e in entries if e[0] >= args.since]
        if args.limit is not None:
            entries = entries[:args.limit]
        sys.stdout.write(logbook.render(entries))
        return 0
    if args.text is None:
        raise UsageError("log OPERATION needs a TEXT; give no OPERATION to list the log")
    if args.since or args.limit is not None:
        raise UsageError("--since and --limit work only with no OPERATION")
    operation = args.operation.capitalize()
    if operation not in logbook.OPERATIONS:
        raise UsageError(f"the log operation is one of "
                         f"{', '.join(logbook.OPERATIONS)}, not {args.operation!r}")
    with write_lock(args.root):
        log = bundle_dir(args.root) / "log.md"
        when = logbook.now()
        written = logbook.append(args.root, log, logbook.entry(operation, args.text, args.by, when), when)
    _show(args.root, [written])
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="ddd.py", description=__doc__.split("\n\n")[0])
    parser.add_argument("--root", type=Path, default=Path.cwd(),
                        help="the repository root (default: the current directory)")
    # --root is also accepted after the subcommand. SUPPRESS keeps the value
    # given before the subcommand when none is given after it.
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--root", type=Path, default=argparse.SUPPRESS)
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("init", parents=[common], help="make the bundle")
    p.add_argument("--dir", default=None, help="the bundle directory (default: docs/domain)")
    p.set_defaults(func=cmd_init)

    p = sub.add_parser("upgrade", parents=[common], help="bring the bundle to the standard")
    p.set_defaults(func=cmd_upgrade)

    p = sub.add_parser("new", parents=[common], help="write a page with the next ID")
    p.add_argument("type")
    p.add_argument("--title", required=True)
    p.add_argument("--description", required=True)
    p.add_argument("--status", default="draft", choices=["draft", "stable"])
    p.add_argument("--set", action="append", default=[], metavar="KEY=VALUE",
                   help="a type field or an edge; the value is YAML")
    p.set_defaults(func=cmd_new)

    p = sub.add_parser("regen", parents=[common], help="write each generated part")
    p.add_argument("--check", action="store_true",
                   help="report each stale part and write nothing")
    p.set_defaults(func=cmd_regen)

    p = sub.add_parser("check", parents=[common], help="the domain linter")
    p.add_argument("--strict", action="store_true", help="make each warning an error")
    p.set_defaults(func=cmd_check)

    p = sub.add_parser("merge", parents=[common], help="merge FROM into INTO")
    p.add_argument("source", metavar="FROM")
    p.add_argument("into", metavar="INTO")
    p.add_argument("--by", default=None, help="the actor, as in human:<login>")
    p.set_defaults(func=cmd_merge)

    p = sub.add_parser("resolve", parents=[common], help="print the path of an ID or alias")
    p.add_argument("key", metavar="ID_OR_ALIAS")
    p.set_defaults(func=cmd_resolve)

    p = sub.add_parser("log", parents=[common],
                       help="list the log entries, newest first; with OPERATION TEXT, "
                            "write 1 entry file in log/")
    p.add_argument("operation", nargs="?", help="Setup, Apply, or Merge")
    p.add_argument("text", nargs="?")
    p.add_argument("--since", type=_day, metavar="YYYY-MM-DD")
    p.add_argument("--limit", type=_positive, metavar="N")
    p.add_argument("--by", default=None, help="the actor, as in human:<login>")
    p.set_defaults(func=cmd_log)

    p = sub.add_parser("set", parents=[common], help="change fields of a page")
    p.add_argument("key", metavar="ID_OR_ALIAS")
    p.add_argument("pairs", nargs="+", metavar="KEY=YAML")
    p.add_argument("--by", default=None)
    p.set_defaults(func=lambda a: (_show(a.root, [edit.set_fields(a.root, a.key, a.pairs, a.by)]), 0)[1])

    for name, remove in (("link", False), ("unlink", True)):
        p = sub.add_parser(name, parents=[common], help=f"{name} a typed edge")
        p.add_argument("key", metavar="ID_OR_ALIAS")
        p.add_argument("field")
        p.add_argument("target")
        p.add_argument("--by", default=None)
        p.set_defaults(func=lambda a, r=remove: (_show(a.root, [edit.link(a.root, a.key, a.field, a.target, a.by, r)]), 0)[1])

    p = sub.add_parser("body", parents=[common], help="write the text of a page above the LINKS block")
    p.add_argument("key", metavar="ID_OR_ALIAS")
    p.add_argument("--file", required=True, metavar="PATH", help="the text to write; - reads standard input")
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--append", action="store_true", help="add the text after the current text")
    mode.add_argument("--section", metavar="HEADING", default=None,
                      help="replace only the section of this heading line, for example '## Invariants'")
    p.add_argument("--by", default=None)
    p.set_defaults(func=cmd_body)

    p = sub.add_parser("remove", parents=[common], help="delete a page and retire its ID")
    p.add_argument("key", metavar="ID_OR_ALIAS")
    p.add_argument("--by", default=None)
    p.set_defaults(func=lambda a: (_show(a.root, [edit.remove(a.root, a.key, a.by)]), 0)[1])
    return parser


def cmd_body(args) -> int:
    try:
        text = sys.stdin.read() if args.file == "-" else Path(args.file).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise UsageError(f"cannot read {args.file}: {error}") from error
    _show(args.root, [edit.body(args.root, args.key, text, args.append, args.by, args.section)])
    return 0


# Each subcommand, and if it writes: a command that writes checks the bundle for a link first.
WRITES = {"init": True, "upgrade": True, "new": True, "merge": True, "set": True, "link": True, "unlink": True,
          "body": True, "remove": True, "regen": lambda args: not args.check,
          "log": lambda args: args.operation is not None, "check": False, "resolve": False}


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    args.root = args.root.resolve()
    if getattr(args, "by", "") is None:
        args.by = plugin_actor()
    try:
        writes = WRITES[args.command]
        if writes(args) if callable(writes) else writes:
            directory = (args.dir or DEFAULT_DIR) if args.command == "init" else None
            refuse_links(args.root, directory, settings=args.command in ("init", "upgrade"))
        return args.func(args)
    except UsageError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2
    except (DataError, LinkRefused) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    import caller_folder
    caller_folder.enter(2)
    sys.exit(main())
