#!/usr/bin/env python3
"""The checks of `dispatch.sh --resume` (PLAN-STORY-721).

    sofa_resume.py check --session <full session id> --name <store name> [--settle SECONDS] [--limit SECONDS]
    sofa_resume.py stop --id <short id> [--limit SECONDS]

A `claude --bg --resume <id>` of a session whose process still runs starts a copy
with a new id, with no --settings and in auto mode. So `check` passes only a session
that `claude agents --json --all` shows with no pid in 2 reads, SETTLE seconds apart.
`stop` stops a copy that Claude Code started all the same.

Exit codes of `check`: 0 the session is stopped; 3 the session runs (a pid in a
read); 4 the state cannot be read, or no row has the id; 2 a bad argument.
Exit codes of `stop`: the exit code of `claude stop`, 4 when it did not end.
Each child runs in its own process group with a time limit.
"""
import argparse
import json
import math
import os
import re
import signal
import subprocess
import sys
import time

FULL_ID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
SHORT_ID = re.compile(r"[0-9a-f]{8}")
KILL_GRACE = 5


class Unread(Exception):
    """The state of the session cannot be read."""


def seconds(text):
    """A number of seconds from 0 to 600."""
    try:
        value = float(text)
    except ValueError:
        raise argparse.ArgumentTypeError("not a number of seconds") from None
    if not math.isfinite(value) or value < 0 or value > 600:
        raise argparse.ArgumentTypeError("not a number of seconds from 0 to 600")
    return value


def run(argv, limit):
    """Run 1 command in its own process group. Returns (exit code, stdout, stderr) or None at the limit."""
    proc = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True, start_new_session=True)
    try:
        out, err = proc.communicate(timeout=limit)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
        try:
            proc.communicate(timeout=KILL_GRACE)
        except subprocess.TimeoutExpired:
            pass
        return None
    return proc.returncode, out, err


def read_row(session, limit):
    """The 1 row of `claude agents --json --all` whose sessionId is SESSION."""
    try:
        done = run(["claude", "agents", "--json", "--all"], limit)
    except OSError as error:
        raise Unread(f"claude agents did not start ({type(error).__name__})") from None
    if done is None:
        raise Unread(f"claude agents did not end in {limit:g} seconds")
    code, out, _ = done  # only stdout holds the JSON; a warning on stderr does not change it
    if code != 0:
        raise Unread(f"claude agents exited {code}")
    try:
        rows = json.loads(out)
    except ValueError:
        raise Unread("claude agents gave no JSON") from None
    if not isinstance(rows, list):
        raise Unread("claude agents gave no list")
    hits = [row for row in rows if isinstance(row, dict) and row.get("sessionId") == session]
    if not hits:
        raise Unread("no session has this id")
    if len(hits) > 1:
        raise Unread("2 or more sessions have this id")
    if not SHORT_ID.fullmatch(str(hits[0].get("id") or "")):
        raise Unread("the row of this session has no id of 8 characters")
    return hits[0]


def runs(row):
    """A row with a pid is a session whose process runs."""
    return row.get("pid") is not None


def refuse(row, name):
    short = row["id"]
    print(f"dispatch.sh: session {short} ({name}) still runs "
          f"(pid {row.get('pid')}, {row.get('status') or 'no status'}). No resume: a resume of a running "
          f"session starts a copy with no --settings. Send the work with SendMessage, or stop the "
          f"session with `claude stop {short}` and run the resume again.", file=sys.stderr)
    return 3


def check(args):
    if not FULL_ID.fullmatch(args.session):
        print("dispatch.sh: --resume needs the full session id (the sessionId of claude agents --json, "
              "36 characters, lower case); a short id starts a copy", file=sys.stderr)
        return 2
    try:
        row = read_row(args.session, args.limit)
        if runs(row):
            return refuse(row, args.name)
        time.sleep(args.settle)
        row = read_row(args.session, args.limit)
        if runs(row):
            return refuse(row, args.name)
    except Unread as why:
        print(f"dispatch.sh: cannot read the state of session {args.session}: {why}. No resume: "
              f"a state that cannot be read is not a stopped session.", file=sys.stderr)
        return 4
    return 0


def stop(args):
    if not SHORT_ID.fullmatch(args.id):
        print("sofa_resume.py: stop needs the short id of 8 characters", file=sys.stderr)
        return 2
    try:
        done = run(["claude", "stop", args.id], args.limit)
    except OSError as error:
        print(f"claude stop did not start ({type(error).__name__})")
        return 4
    if done is None:
        print(f"claude stop did not end in {args.limit:g} seconds")
        return 4
    code, out, err = done
    print(" ".join((out + " " + err).split()) or f"claude stop exited {code}")
    return code


def main(argv=None):
    parser = argparse.ArgumentParser(prog="sofa_resume.py")
    sub = parser.add_subparsers(dest="command", required=True)
    one = sub.add_parser("check")
    one.add_argument("--session", required=True)
    one.add_argument("--name", required=True)
    one.add_argument("--settle", type=seconds, default=2.0)
    one.add_argument("--limit", type=seconds, default=30.0)
    two = sub.add_parser("stop")
    two.add_argument("--id", required=True)
    two.add_argument("--limit", type=seconds, default=30.0)
    args = parser.parse_args(argv)
    return check(args) if args.command == "check" else stop(args)


if __name__ == "__main__":
    sys.exit(main())
