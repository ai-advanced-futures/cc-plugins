#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml", "jsonschema"]
# ///
"""system_design.py: the save code and the brain check of the system-design graph.

Every write of the graph goes through this script (standard section 8). Exit 0
on success, 1 on a data error, a failed check, or a stale file, 2 on wrong input or an unknown
caller folder.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

from bundle_files import LinkRefused  # noqa: E402
from sdlib import DataError, UsageError, check, logbook, migrate, regen, writer  # noqa: E402
from sdlib.bundle import DEFAULT_DIR, refuse_links, shown  # noqa: E402
from sdlib.issues import report  # noqa: E402


def cmd_regen(args) -> int:
    if args.check:
        stale = regen.differences(args.root, stop="pages")
        for path in stale:
            print(f"STALE: {shown(args.root, path)}")
        return 1 if stale else 0
    for path in regen.write(args.root):
        print(f"wrote {shown(args.root, path)}")
    return 0


def add_regen(parser) -> None:
    parser.add_argument("--check", action="store_true", help="write nothing; exit 1 when a file is stale")


def cmd_resolve_merge(args) -> int:
    from sdlib import mergefix
    results = mergefix.run(args.root)
    for result in results:
        state = "open: " + "; ".join(result.open_lines) if result.open_lines else "settled"
        print(f"{shown(args.root, result.path)}: {state}")
    if not results:
        print("no file of the bundle has a conflict to settle")
    if any(result.open_lines for result in results):
        print("a conflict stays open: settle the file by hand, run git add on it, then run this command again")
        return 1
    return 0 if args.no_check else report(check.run(args.root))


def add_resolve_merge(parser) -> None:
    parser.add_argument("--no-check", action="store_true", help="run regen and no brain check")


def cmd_check(args) -> int:
    return report(check.run(args.root), strict=args.strict)


def add_check(parser) -> None:
    parser.add_argument("--strict", action="store_true", help="exit 1 on a warning")


def cmd_init(args) -> int:
    print(f"made {shown(args.root, writer.init(args.root, args.dir, args.title, args.by))}")
    return 0


def cmd_log(args) -> int:
    if args.operation is None:
        found = logbook.entries(writer.bundle_dir(args.root) / "log.md")
        if args.since:
            found = [e for e in found if e[0] >= args.since]
        if args.limit is not None:
            found = found[:args.limit]
        sys.stdout.write(logbook.render(found))
        return 0
    if args.text is None:
        raise UsageError("log OPERATION needs a TEXT; give no OPERATION to list the log")
    if args.since or args.limit is not None:
        raise UsageError("--since and --limit work only with no OPERATION")
    writer.log(args.root, args.operation, args.text, args.by)
    return 0


def add_init(parser) -> None:
    parser.add_argument("--dir", default=DEFAULT_DIR)
    parser.add_argument("--title", default="System design")
    parser.add_argument("--by", help="the actor")


def _day(value):
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise argparse.ArgumentTypeError(f"not a date YYYY-MM-DD: {value!r}")
    return value


def _positive(value):
    if not value.isdigit() or int(value) < 1:
        raise argparse.ArgumentTypeError(f"not a whole number of 1 or more: {value!r}")
    return int(value)


def add_log(parser) -> None:
    parser.add_argument("operation", nargs="?",
                        help="Setup, Learn, Settle, Forget, Upgrade, Migrate, or Report; omit it to list the log")
    parser.add_argument("text", nargs="?")
    parser.add_argument("--since", type=_day, metavar="YYYY-MM-DD", help="list only the entries of this day or later")
    parser.add_argument("--limit", type=_positive, metavar="N", help="list only the N newest entries")
    parser.add_argument("--by", help="the actor")


def cmd_new(args) -> int:
    print(shown(args.root, writer.new(args.root, args.type, args.title, args.description, args.set, args.by)))
    return 0


def cmd_set(args) -> int:
    print(shown(args.root, writer.set_fields(args.root, args.key, args.pairs, args.by)))
    return 0


def cmd_link(args) -> int:
    print(shown(args.root, writer.link(args.root, args.key, args.field, args.target, args.with_, args.by)))
    return 0


def cmd_unlink(args) -> int:
    print(shown(args.root, writer.unlink(args.root, args.key, args.field, args.target, args.by)))
    return 0


def cmd_remove(args) -> int:
    print(f"removed {shown(args.root, writer.remove(args.root, args.key, args.by))}")
    return 0


def cmd_resolve(args) -> int:
    print(shown(args.root, writer.resolve_key(args.root, args.key)))
    return 0


def add_new(parser) -> None:
    parser.add_argument("type")
    parser.add_argument("--title", required=True)
    parser.add_argument("--description", required=True)
    parser.add_argument("--set", action="append", default=[], metavar="KEY=YAML")
    parser.add_argument("--by", help="the actor")


def add_set(parser) -> None:
    parser.add_argument("key", help="an ID, an alias, an area slug, system, or a bundle path")
    parser.add_argument("pairs", nargs="+", metavar="KEY=YAML")
    parser.add_argument("--by", help="the actor")


def add_link(parser) -> None:
    parser.add_argument("key")
    parser.add_argument("field")
    parser.add_argument("target")
    parser.add_argument("--with", dest="with_", action="append", default=[], metavar="KEY=YAML",
                        help="a field of a mapping link, for example style=sync for uses")
    parser.add_argument("--by", help="the actor")


def add_key(parser) -> None:
    parser.add_argument("key")
    parser.add_argument("--by", help="the actor")


def _read_text(path) -> str:
    try:
        return sys.stdin.read() if path == "-" else Path(path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise UsageError(f"cannot read {path}: {error}") from error


def cmd_body(args) -> int:
    if args.replace and args.old_file is None:
        raise UsageError("--replace needs --old-file")
    if args.old_file is not None and not args.replace:
        raise UsageError("--old-file is only for --replace")
    if args.old_file == "-" and args.file == "-":
        raise UsageError("only 1 of --old-file and --file can read standard input")
    old = _read_text(args.old_file) if args.replace else None
    words = _read_text(args.file)
    print(shown(args.root, writer.body(args.root, args.key, words, args.append, args.by, args.section, old)))
    return 0


def add_body(parser) -> None:
    parser.add_argument("key", help="an ID, an area slug, or system")
    parser.add_argument("--file", required=True, metavar="PATH", help="the text to write; - reads standard input")
    how = parser.add_mutually_exclusive_group()
    how.add_argument("--append", action="store_true", help="add the text after the current text")
    how.add_argument("--section", metavar="HEADING",
                     help="replace only the section of this heading line, for example '## Responsibilities'")
    how.add_argument("--replace", action="store_true",
                     help="replace the 1 place of the text of --old-file above the generated blocks")
    parser.add_argument("--old-file", metavar="PATH",
                        help="the exact text that --replace changes; - reads standard input")
    parser.add_argument("--by", help="the actor")


def cmd_upgrade(args) -> int:
    changes = migrate.upgrade(args.root, args.dir)
    print("\n".join(changes) if changes else "the bundle is on the standard: nothing to change")
    return 0


def cmd_migrate(args) -> int:
    for line in migrate.migrate(args.root, args.path, args.by):
        print(line)
    return 0


def add_upgrade(parser) -> None:
    parser.add_argument("--dir", help="the bundle folder (default: the registry entry)")


def add_migrate(parser) -> None:
    parser.add_argument("path", help="the old file, for example docs/product/system-design.md")
    parser.add_argument("--by", help="the actor")


# (name, add arguments, run, help, writes): a command that writes checks the bundle for a link first.
COMMANDS = [
    ("init", add_init, cmd_init, "make the bundle, the manifest, the log, and the registry entry", True),
    ("upgrade", add_upgrade, cmd_upgrade, "bring an existing bundle to the standard", True),
    ("migrate-file", add_migrate, cmd_migrate, "write one page for each item of the old system-design.md", True),
    ("new", add_new, cmd_new, "make a page with the next ID", True),
    ("set", add_set, cmd_set, "change fields of a page", True),
    ("body", add_body, cmd_body, "write the text of a page above its generated blocks", True),
    ("link", add_link, cmd_link, "add a typed link", True),
    ("unlink", add_link, cmd_unlink, "remove a typed link", True),
    ("remove", add_key, cmd_remove, "delete a page and retire its ID", True),
    ("resolve", add_key, cmd_resolve, "print the path of a page", False),
    ("resolve-merge", add_resolve_merge, cmd_resolve_merge,
     "after a git merge, before you edit a file: settle the conflicts that need no person, regen, check", True),
    ("regen", add_regen, cmd_regen, "write the indexes, the LINKS blocks, links.tsv, and the system.md blocks", True),
    ("check", add_check, cmd_check, "run the brain check of system-design", False),
    ("log", add_log, cmd_log, "list the log entries, newest first; with OPERATION TEXT, write 1 entry file in log/", True),
]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="system_design.py", description=__doc__.split("\n\n")[0])
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="the project root")
    sub = parser.add_subparsers(dest="command", required=True)
    for name, add, run, help_text, writes in COMMANDS:
        command = sub.add_parser(name, help=help_text)
        add(command)
        command.set_defaults(run=run, writes=writes)
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    args.root = args.root.resolve()
    try:
        reads = not args.writes or getattr(args, "check", False) or (args.command == "log" and args.operation is None)
        if not reads:
            refuse_links(args.root, getattr(args, "dir", None), settings=args.command in ("init", "upgrade"))
        return args.run(args)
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
