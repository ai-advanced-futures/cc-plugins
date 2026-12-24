#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Make a new run folder in .prose-authenticity/ of the working folder, and print its path (STORY-346).

    uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/lib/run_dir.py make
    uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/lib/run_dir.py output <run folder> <candidate> <basename>

check and humanize run it in place of `date -u` and 2 `mkdir` calls, so 1 named rule grants the
step. `output` copies a candidate of humanize to <run folder>/output/<basename>, in place of `mkdir`
and `cp`, and the command does not read the candidate. Only the standard library.
"""
import os
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = ".prose-authenticity"


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _fail(line: str) -> None:
    print(f"run_dir: {line}", file=sys.stderr)
    sys.exit(1)


def make() -> str:
    """Make root/run-<time>[-n] and return its relative path. Exit 1 on a link or a full set."""
    root = Path.cwd() / ROOT
    if root.is_symlink() or (root.exists() and not root.is_dir()):
        _fail(f"{ROOT} is a link or not a folder")
    if not root.exists():
        os.mkdir(root)
    base = f"run-{_now()}"
    for n in range(1, 100):
        name = base if n == 1 else f"{base}-{n}"
        try:
            os.mkdir(root / name)
        except FileExistsError:
            continue
        return f"{ROOT}/{name}"
    _fail(f"{ROOT}/{base} and its 98 other names exist")
    raise AssertionError("unreachable")


def output(run: str, candidate: str, basename: str) -> str:
    """Copy candidate to run/output/basename and return that path. Exit 1 when a path leaves the run folder."""
    root = (Path.cwd() / ROOT).resolve()
    folder = (Path.cwd() / run).resolve()
    source = (Path.cwd() / candidate).resolve()
    if folder.parent != root or not folder.name.startswith("run-") or not folder.is_dir():
        _fail(f"{run} is not a run folder in {ROOT}")
    if source.parent != folder or not source.is_file():
        _fail(f"{candidate} is not a file in {run}")
    if basename != Path(basename).name or basename in ("", ".", ".."):
        _fail(f"{basename} is not a bare file name")
    (folder / "output").mkdir(exist_ok=True)
    dest = folder / "output" / basename
    shutil.copyfile(source, dest)
    return f"{run.rstrip('/')}/output/{basename}"


if __name__ == "__main__":
    sys.dont_write_bytecode = True  # the import writes no cache file into the plugin folder
    import caller_folder
    caller_folder.enter()
    args = sys.argv[1:]
    if args == ["make"]:
        print(make())
    elif len(args) == 4 and args[0] == "output":
        print(output(*args[1:]))
    else:
        _fail("usage: run_dir.py make | run_dir.py output <run folder> <candidate> <basename>")
