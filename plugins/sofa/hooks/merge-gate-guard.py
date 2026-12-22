#!/usr/bin/env python3
"""merge-gate-guard: the PreToolUse hook of the check helpers of the merger (PLAN-STORY-897, spec PLAN-STORY-894 §2).

It acts on each call with an `agent_id` field (a subagent) whose Claude Code process has a row in
`merge_lease_holders` of the sofa store and still runs (same process ID and start time). It reads that table, not the
`merge_lease` row, so it still guards a helper after an expiry, a `lease release` or a take by another process.

For such a call, it allows only a Bash call whose first word is a file in `<main folder>/scripts/merge-gates/`
or the script `merge-gate-ci-wait` of sofa, whose other words are a PR number, a 40-character commit, a 64-character
hash, a gate name or a path under `<main folder>/.claude/worktrees/`, and that has no shell metacharacter. It refuses
each other call with exit 2. A call with no `agent_id` (the coordinator itself) is allowed.

It never makes the store: with no `.sofa/state.db` in the main folder, it allows the call. When the store is there but
cannot be opened read-write or read, it refuses a subagent call (fail closed), because it cannot know if the process holds a merge lease.

When `ps` gives no answer for the `claude` process above this hook or for a process of the walk to it, the store tells
(PLAN-STORY-1318). The call is guarded when a row of `merge_lease_holders` has the process ID that the hook found, or
when a row has the station of the session of the call (`sessions.id`) and its process ID exists. Each other call goes on
with exit 0 and a message for the user and the subagent, so a session with no merge lease never stops for a bad `ps`.
Limits: after a `/clear`, `sessions.id` is old until the next `session upsert`. When `git` fails, the call goes on with no
message; the `lease check` just before the merge command still protects the merge.

Note (review of PR 3814): `sofa-state gate end` does not check the merge lease. It refuses only a row of another
holder, so it accepts a result after an expiry, a `lease release` or a take by another process. The guards are this
hook and the `sofa-state lease check` just before the merge command (spec section 3, step 6).
"""
import json
import os
import re
import sqlite3
import subprocess
import sys
import time
from datetime import datetime, timedelta

LEASE_PROCESS = "claude"
UNKNOWN = ("merge-gate-guard: ps gives no answer, so this hook does not know if this session holds the merge lease. The call "
           "goes on with no guard. A check helper of the merger must stop and report its gate as uncertain.")
META = set("|&;<>$`(){}'\"\\\n\r")
WORD = re.compile(r"[0-9]{1,7}|[0-9a-f]{40}|[0-9a-f]{64}|[a-z0-9][a-z0-9-]{0,63}")
# The name of an installed plugin version folder (PLAN-STORY-1018). Use fullmatch only:
# re.match accepts "22.6.156-evil".
VERSION = re.compile(r"[0-9]{1,4}\.[0-9]{1,4}\.[0-9]{1,4}")


def refuse(why):
    print(f"merge-gate-guard: {why}. A check helper may run only 1 gate script of the allowlist.", file=sys.stderr)
    sys.exit(2)


# A copy of the `ps` limit, `pid_exists`, `process_start` and `same_start` of `../scripts/sofa_state.py`, which gives the
# reasons (PLAN-STORY-1316, PLAN-STORY-1318). This hook imports no other file of the plugin. A test runs the 2 copies with
# the same inputs. The hook must end before its limit of 30 seconds, because a hook that reaches its limit does not block the
# call: 10 seconds for `ps`, 10 for `git`, and 5 for 1 SQL statement.
PS_LIMIT = 10
PS_PERIOD = 60
_PS_USE = {"since": float("-inf"), "used": 0.0}


def ps_limit():
    """The seconds that `ps` can use in 1 period. SOFA_PS_LIMIT can only make the limit lower."""
    try:
        limit = float(os.environ.get("SOFA_PS_LIMIT", ""))
    except ValueError:
        return PS_LIMIT
    return limit if 0 <= limit <= PS_LIMIT else PS_LIMIT


def ps_line(pid, fields, env=None):
    begin = time.monotonic()
    if begin - _PS_USE["since"] >= PS_PERIOD:
        _PS_USE.update(since=begin, used=0.0)
    left = ps_limit() - _PS_USE["used"]
    if left <= 0:
        return None
    try:
        run = subprocess.run(["ps", "-ww", "-o", fields, "-p", str(pid)], capture_output=True, text=True, timeout=left,
                             start_new_session=True, env=env)
    except (OSError, subprocess.TimeoutExpired):
        return None
    finally:
        _PS_USE["used"] += time.monotonic() - begin
    out = run.stdout.strip()
    return out if run.returncode == 0 and out else None


MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
LSTART = re.compile(rf"[A-Z][a-z]{{2}} +({'|'.join(MONTHS)}) +([0-9]{{1,2}}) ([0-9]{{2}}:[0-9]{{2}}:[0-9]{{2}}) ([0-9]{{4}})")
START = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z")
ISO = "%Y-%m-%dT%H:%M:%SZ"


def pid_exists(pid):
    """True when a process has the process ID PID now. Signal 0 sends nothing, and it needs no `ps`. A PID of 0 or less
    names a process group, so it is no process."""
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except (ProcessLookupError, OverflowError):
        return False
    except PermissionError:  # a process of another user
        pass
    return True


def process_start(pid):
    """The start time of a process as `2026-12-21T17:16:37Z`, or None."""
    if not pid_exists(pid):
        return None
    found = LSTART.fullmatch(ps_line(pid, "lstart=", dict(os.environ, LC_ALL="C", TZ="UTC0")) or "")
    if found is None:
        return None
    month, day, clock, year = found.groups()
    return f"{year}-{MONTHS.index(month) + 1:02}-{int(day):02}T{clock}Z"


def same_start(stored, start, written_at):
    """True when STORED is of the process that has its process ID now and the start time START. WRITTEN_AT is the time
    of the row, or None. A STORED of an older sofa has another form, and no code reads it. A START of None is a gone
    process or a bad `ps`."""
    if start is None:
        return False
    if START.fullmatch(str(stored)):
        return stored == start
    return written_at is None or start <= (datetime.strptime(written_at, ISO) + timedelta(seconds=2)).strftime(ISO)


def claude_above():
    """(process ID, start time) of the first `claude` process above this hook, as `lease_caller()` of sofa-state. None
    with no `claude` above it. With no `ps` answer: (process ID, None) for the start time, and (None, None) in the walk."""
    pid = os.getppid()
    for _ in range(64):
        if pid <= 1:
            return None
        ppid, _, command = (ps_line(pid, "ppid=,command=") or "").partition(" ")
        words = command.split()
        if words and os.path.basename(words[0]) == LEASE_PROCESS:
            start = process_start(pid)
            return (pid, start) if start or pid_exists(pid) else None
        try:
            pid = int(ppid)
        except ValueError:  # `ps` is bad for this process, or the process ended
            return (None, None) if pid_exists(pid) else None
    return None


def main_folder(cwd):
    try:
        run = subprocess.run(["git", "-C", cwd, "rev-parse", "--path-format=absolute", "--git-common-dir"],
                             capture_output=True, text=True, timeout=10, start_new_session=True)
    except (OSError, subprocess.TimeoutExpired):
        return None
    common = run.stdout.strip()
    return os.path.dirname(os.path.realpath(common)) if run.returncode == 0 and common else None


def guarded(db, caller, session):
    """True when the caller process has a row in merge_lease_holders. With no start time of the caller, a row with its
    process ID or of the station of SESSION counts. Refuses (exit 2) when the store cannot be read."""
    try:
        # mode=rw, not mode=ro: a read-only open of a WAL store with no -wal and -shm files fails with "unable to
        # open database file" on some SQLite builds (macOS /usr/bin/python3), and the hook then refused each subagent
        # call with no lease held. mode=rw never makes a missing file; a store that cannot be opened is refused below.
        con = sqlite3.connect(f"file:{db}?mode=rw", uri=True, timeout=5)
        try:
            if caller[1] is None:  # 1 statement, because SQLite can wait 5 seconds for each one
                rows = con.execute("SELECT holder_pid FROM merge_lease_holders WHERE holder_pid = ? OR station IN "
                                   "(SELECT name FROM sessions WHERE id = ?)", (caller[0], session)).fetchall()
            else:
                rows = con.execute("SELECT holder_start, taken_at FROM merge_lease_holders WHERE holder_pid = ?",
                                   (caller[0],)).fetchall()
        finally:
            con.close()
    except sqlite3.OperationalError as e:
        if "no such table" in str(e):
            return False  # an older store: no process ever took a merge lease
        refuse(f"the sofa store cannot be read ({e})")
    except sqlite3.Error as e:
        refuse(f"the sofa store cannot be read ({e})")
    if caller[1] is None:
        return any(pid_exists(pid) for pid, in rows)
    return any(same_start(stored, caller[1], taken_at) for stored, taken_at in rows)


def allowed_bash(cmd, main, ci_wait, plugin_gates=()):
    if not cmd or any(c in META for c in cmd):
        return False
    words = cmd.split()
    first = words[0]
    trees = os.path.join(main, ".claude", "worktrees") + "/"
    # A gate is a file directly in the gate folder of the repository or of the plugin (PLAN-STORY-646), never below it.
    gate_dirs = [os.path.join(main, "scripts", "merge-gates") + "/", *(d.rstrip("/") + "/" for d in plugin_gates)]
    is_gate = os.path.isfile(first) and any(first.startswith(d) and "/" not in first[len(d):] for d in gate_dirs)
    if not (is_gate or first in ci_wait) or ".." in cmd:
        return False
    for w in words[1:]:
        if WORD.fullmatch(w):
            continue
        if w.startswith(trees) and re.fullmatch(r"[A-Za-z0-9._/-]+", w[len(trees):] or "-"):
            continue
        return False
    return True


def sibling_versions(root):
    """The version folders next to the plugin root, at or above its version (PLAN-STORY-1018).

    After a plugin update in a running session, the Skill tool loads a newer version
    than the hook root. Each name passes VERSION.fullmatch before it becomes a tuple,
    so a bad name never raises (a hook exit 1 is not a refusal). No realpath: the
    command text names the root as the skill expanded it.
    """
    base = os.path.normpath(root)
    parent = os.path.dirname(base)
    name = os.path.basename(base)
    if not VERSION.fullmatch(name):
        return []
    floor = tuple(int(part) for part in name.split("."))
    try:
        names = os.listdir(parent)
    except OSError:
        return []
    found = []
    for entry in names:
        if entry == name or not VERSION.fullmatch(entry):
            continue
        if tuple(int(part) for part in entry.split(".")) < floor:
            continue
        path = os.path.join(parent, entry)
        if os.path.isdir(path) and not os.path.islink(path):
            found.append(path)
    return found


def main():
    try:
        data = json.load(sys.stdin)
    except ValueError:
        sys.exit(0)
    if not isinstance(data, dict) or not data.get("agent_id"):
        sys.exit(0)
    main = main_folder(data.get("cwd") or os.getcwd())
    if not main:
        sys.exit(0)
    db = os.path.join(main, ".sofa", "state.db")
    if not os.path.isfile(db):
        sys.exit(0)
    caller = claude_above()
    if caller is None:
        sys.exit(0)
    if not guarded(db, caller, data.get("session_id")):
        if caller[1] is None:
            print(json.dumps({"systemMessage": UNKNOWN, "hookSpecificOutput": {"hookEventName": "PreToolUse",
                                                                               "additionalContext": UNKNOWN}}))
        sys.exit(0)
    tool = data.get("tool_name", "")
    if tool != "Bash":
        refuse(f"the tool {tool or '(none)'} is not open to a check helper")
    cmd = (data.get("tool_input") or {}).get("command", "")
    ci_wait = {os.path.join(main, "plugins", "sofa", "scripts", "merge-gate-ci-wait")}
    root = os.environ.get("CLAUDE_PLUGIN_ROOT")
    plugin_gates = [os.path.join(main, "plugins", "sofa", "scripts", "merge-gates")]
    if root:
        ci_wait.add(os.path.join(root, "scripts", "merge-gate-ci-wait"))
        plugin_gates.append(os.path.join(root, "scripts", "merge-gates"))
        for sibling in sibling_versions(root):
            ci_wait.add(os.path.join(sibling, "scripts", "merge-gate-ci-wait"))
            plugin_gates.append(os.path.join(sibling, "scripts", "merge-gates"))
    if not allowed_bash(cmd if isinstance(cmd, str) else "", main, ci_wait, plugin_gates):
        refuse("this command is not 1 gate script with plain arguments")
    sys.exit(0)


if __name__ == "__main__":
    main()
