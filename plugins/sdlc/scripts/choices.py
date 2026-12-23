#!/usr/bin/env python3
"""Keep the choices of the person in `.claude/sdlc.json`, at the root of the repository.

  choices.py steps [--area AREA]                 the steps to do now, 1 line each: <step> <choice or none>
  choices.py set STEP[,STEP...] CHOICE [--note TEXT]  save the choice of 1 step, or 1 choice for more steps
  choices.py set-area AREA CHOICE [--note TEXT]  save the choice of each step of an area that has no final choice
  choices.py get STEP                            the choice of 1 step, or `none`
  choices.py list                                the file as JSON
  choices.py summary                             the end summary, in 5 parts

`steps` gives the open steps: no choice, `started`, `waiting` or `by-hand`. A step where a run stopped comes first.
With --area and no open step where a run stopped, it gives each step of the area, so a person can change a choice.
Exit code 1: the file cannot be read, and nothing changes. Exit code 2: an unknown step, area or choice.
This script is the only writer of the file. The file holds choices, and never the status of a file on the disk:
`detect.py` reads that at each run.
"""
import argparse
import contextlib
import datetime
import json
import os
import re
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path

try:
    import fcntl
except ImportError:  # Windows
    fcntl = None  # type: ignore[assignment]

PLUGIN = Path(__file__).resolve().parent.parent
STEPS = (
    "base.claude-md", "base.settings", "base.fewer-prompts",
    "run.run", "run.verify", "run.browser",
    "review.local", "review.hosted-fit", "review.review-md", "review.protection", "review.admin",
    "shipping.ship", "shipping.steward", "shipping.hosted-steward",
    "gate.policy", "gate.required-check", "gate.tune",
)
AREAS = ("base", "run", "review", "shipping", "gate")
STOPPED = ("started", "waiting")
OPEN = STOPPED + ("by-hand",)
FINAL = ("set-up", "kept", "skipped", "by-hand-done", "typed", "not-available")
CHOICES = OPEN + FINAL
# After this number of days, the summary warns that the fixed text of the plugin can be out of date.
DOCS_MAX_AGE_DAYS = 60
SUMMARY = (
    ("Set up", ("set-up", "kept", "by-hand-done")),
    ("Skipped", ("skipped", "not-available")),
    ("For a person", ("by-hand", "waiting", "typed", "started")),
)


class ChoicesError(Exception):
    pass


# Persian words and joined emojis need these 2 format characters.
JOINERS = "\u200c\u200d"


def clean(text):
    """The text with a `?` for each control character and each half of a surrogate pair.

    A file of the repository can hold them, and they can change the terminal or make a false line."""
    return "".join("?" if unicodedata.category(char) in ("Cc", "Cf", "Cs", "Zl", "Zp") and char not in JOINERS else char for char in text)


def git(root, *args):
    """Return (stdout, problem). The stdout is None when git gives an error."""
    try:
        done = subprocess.run(("git",) + args, cwd=root, capture_output=True, text=True, errors="replace", timeout=20,
                              env=dict(os.environ, LC_ALL="C"), check=False)
    except (OSError, subprocess.TimeoutExpired) as error:
        return None, f"git does not run ({type(error).__name__})"
    return (done.stdout, "") if done.returncode == 0 else (None, (done.stderr.splitlines() or ["git failed"])[0])


def root_of(start):
    top, problem = git(start, "rev-parse", "--show-toplevel")
    if top and top.strip():
        return Path(top.strip())
    if "not a git repository" not in problem:
        # A guess of the root can make a second choices file in a subfolder.
        raise ChoicesError(f"cannot find the root of the repository: {problem}")
    return Path(start).resolve()


@contextlib.contextmanager
def locked(folder):
    """Keep other calls out between the read and the write, or the later write loses the earlier choice."""
    folder.mkdir(parents=True, exist_ok=True)
    if fcntl is None:
        yield
        return
    handle = os.open(folder, os.O_RDONLY)
    try:
        fcntl.flock(handle, fcntl.LOCK_EX)
        yield
    finally:
        os.close(handle)


def choices_file(root):
    path = root / ".claude/sdlc.json"
    try:
        inside = root.resolve() in path.resolve().parents
    except (OSError, RuntimeError) as error:
        raise ChoicesError(f"cannot follow the link .claude/sdlc.json ({type(error).__name__}). Correct it by hand.") from error
    if not inside:
        # A repository can hold a link that sends the write to another folder of the person.
        raise ChoicesError(".claude or .claude/sdlc.json is a link to a place outside the repository. Replace the link with a folder or a file.")
    return path


def docs_read():
    text = (PLUGIN / "skills/configure-claude/references/docs.md").read_text(encoding="utf-8")
    return re.search(r"^Read on: (\d{4}-\d{2}-\d{2})$", text, re.MULTILINE).group(1)


def docs_lines(today):
    read = docs_read()
    age = (today - datetime.date.fromisoformat(read)).days
    lines = [f"- The steps, limits and versions in this plugin come from the Claude Code docs of {read}."]
    if age > DOCS_MAX_AGE_DAYS:
        lines.append(f"- WARNING: that was {age} days ago. Update the plugin, and compare each step with its docs page before you do it.")
    return lines


def plugin_version():
    return json.loads((PLUGIN / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))["version"]


def load(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {"version": 1, "steps": {}}
    except (OSError, ValueError, RecursionError) as error:
        raise ChoicesError(f"cannot read {path.name} ({type(error).__name__}). Correct it or delete it.") from None
    steps = data.get("steps") if isinstance(data, dict) else None
    if not isinstance(steps, dict) or not all(isinstance(entry, dict) for entry in steps.values()):
        raise ChoicesError(f"{path.name} does not have the form of a choices file. Correct it or delete it.")
    unknown = [entry.get("choice") for entry in steps.values() if entry.get("choice") not in CHOICES]
    if unknown:
        raise ChoicesError(f"{path.name} has a choice that this plugin does not know: {clean(str(unknown[0]))}. Correct it or update the plugin.")
    if data.get("version") != 1:
        raise ChoicesError(f"{path.name} has the version {data.get('version')!r}, and this plugin reads version 1. Update the plugin.")
    return data


def save(path, data):
    """Write the full file or nothing."""
    path = path.resolve()  # keep a symbolic link, and write its target
    data["plugin_version"], data["docs_read"] = plugin_version(), docs_read()
    data["steps"] = {step: data["steps"][step] for step in sorted(data["steps"], key=order)}
    handle, temporary = tempfile.mkstemp(dir=path.parent, prefix=".sdlc-")
    try:
        with os.fdopen(handle, "w", encoding="utf-8", errors="replace") as stream:
            stream.write(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
        os.chmod(temporary, 0o644)
        os.replace(temporary, path)
    except BaseException:
        os.unlink(temporary)
        raise


def order(step):
    return (STEPS.index(step), "") if step in STEPS else (len(STEPS), step)


def choice_of(data, step):
    return data["steps"].get(step, {}).get("choice", "none")


def put(data, step, choice, note):
    entry = {"choice": choice, "date": datetime.date.today().isoformat()}
    if note:
        entry["note"] = clean(" ".join(note.split()))
    data["steps"][step] = entry


def steps_now(data, area):
    steps = [step for step in STEPS if area in (None, step.split(".")[0])]
    stopped = [step for step in steps if choice_of(data, step) in STOPPED]
    if area and not stopped:
        return steps
    return stopped + [step for step in steps if step not in stopped and choice_of(data, step) not in FINAL]


def changed_files(root):
    """The paths that `git status` names, or None with no git repository."""
    out, _ = git(root, "status", "--porcelain", "-z", "--untracked-files=all")
    if out is None:
        return None
    paths, parts = [], iter(out.split("\0"))
    for part in parts:
        if part:
            paths.append(part[3:])  # after the 2 status letters and a space
            if part[0] in "RC" or part[1] in "RC":
                next(parts, None)  # the old path of a rename
    return paths


def summary(root, data):
    lines = []
    for title, choices in SUMMARY:
        lines.append(f"## {title}")
        rows = [step for step in STEPS if choice_of(data, step) in choices]
        for step in rows:
            entry = data["steps"][step]
            lines.append(f"- `{step}`: {entry['choice']}" + (f" - {clean(str(entry['note']))}" if entry.get("note") else ""))
        lines += [] if rows else ["- none"]
        lines.append("")
    lines.append("## Changed files, not committed")
    files = changed_files(root)
    if files is None:
        lines.append("- unknown: git status gave no answer")
    else:
        lines += [f"- `{clean(path)}`" for path in files] or ["- none"]
        if git(root, "check-ignore", "-q", ".claude/sdlc.json")[0] is not None:
            lines.append("- WARNING: git ignores `.claude/sdlc.json`, so your team does not get your choices.")
    left = [step for step in STEPS if choice_of(data, step) == "none"]
    lines += ["", "## Docs", *docs_lines(datetime.date.today())]
    if left:
        lines.append("- No choice yet: " + ", ".join(f"`{step}`" for step in left))
    return "\n".join(lines)


def step_list(text):
    steps = text.split(",")
    unknown = [step for step in steps if step not in STEPS]
    if unknown:
        raise argparse.ArgumentTypeError(f"unknown step: {', '.join(unknown)}. The steps are: {', '.join(STEPS)}")
    return steps


def change(path, args):
    """Save 1 choice for each named step, and return the lines to print."""
    data = load(path)
    if args.command == "set":
        for step in args.steps:
            put(data, step, args.choice, args.note)
        save(path, data)
        word = "SAVED" if args.choice in STOPPED else "CHANGED"
        note = data["steps"][args.steps[0]].get("note")
        return [f"{word} {step}: {args.choice}" + (f" - {note}" if note else "") for step in args.steps]
    # A skip of an area keeps a task that waits for a person, so the summary still names it.
    keep = FINAL + (("by-hand",) if args.choice == "skipped" else ())
    steps = [step for step in STEPS if step.split(".")[0] == args.area and choice_of(data, step) not in keep]
    for step in steps:
        put(data, step, args.choice, args.note)
    if steps:
        save(path, data)
    return [f"CHANGED {args.area}: {args.choice} for {len(steps)} step(s)"]


def main(argv=None):
    parser = argparse.ArgumentParser(description="Keep the choices of the SDLC setup in .claude/sdlc.json.")
    parser.add_argument("--root", default=".")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("steps").add_argument("--area", choices=AREAS)
    for name in ("set", "set-area"):
        command = commands.add_parser(name)
        if name == "set":
            command.add_argument("steps", type=step_list, metavar="STEP[,STEP...]")
        else:
            command.add_argument("area", choices=AREAS)
        command.add_argument("choice", choices=CHOICES)
        command.add_argument("--note", default="")
    commands.add_parser("get").add_argument("step", choices=STEPS)
    commands.add_parser("list")
    commands.add_parser("summary")
    args = parser.parse_args(argv)
    try:
        root = root_of(args.root)
        path = choices_file(root)
        if args.command in ("set", "set-area"):
            load(path)  # an error stops before the lock makes the folder
            with locked(path.parent):
                print("\n".join(change(path, args)))
            return 0
        data = load(path)
        if args.command == "steps":
            for step in steps_now(data, args.area):
                print(step, choice_of(data, step))
        elif args.command == "get":
            print(choice_of(data, args.step))
        elif args.command == "list":
            print(json.dumps(data, indent=2))
        else:
            print(summary(root, data))
    except ChoicesError as error:
        print(f"choices.py: {clean(str(error))}", file=sys.stderr)
        return 1
    except OSError as error:
        print(f"choices.py: cannot write .claude/sdlc.json ({type(error).__name__})", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
