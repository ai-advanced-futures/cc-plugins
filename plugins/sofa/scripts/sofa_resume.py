#!/usr/bin/env python3
# NOTES (moved from reference.md; a new note goes as a comment at its test case or function, not here)
# `sofa_resume.py check --session <full id>|stop --id <short id>` (PLAN-STORY-721, spec `docs/superpowers/specs/2026-12-01-PLAN-STORY-721-sofa-the-resume-command-refuses-a-session-whose-process-still-runs-design.md`): `dispatch.sh --resume` runs `sofa-github settings` (for its exit code only), then `check`, then the Plan check, also on `--dry-run` (STORY-386 changed this order).
# `check` needs the full lower-case id (exit 2), reads the row of `claude agents --json --all` 2 times `DISPATCH_RESUME_SETTLE` seconds apart, exits 3 on a row with a `pid`, and exits 4 when the state cannot be read (no answer in `DISPATCH_RESUME_LIMIT` seconds, an exit code that is not 0, no JSON, no list, no row, 2 rows).
# With `--need-app` (the store has App values: `sofa-github settings` exited 0), `check` also reads the job file `<jobs dir>/<job id>/state.json` (`DISPATCH_JOBS_DIR`, else `$CLAUDE_CONFIG_DIR/jobs`, else `~/.claude/jobs`) and exits 6 when the `--settings` of its `respawnFlags` has no `env.SOFA_GITHUB_APP` `"1"`, or when the file or the value cannot be read (STORY-386).
# On exit 0, `check` prints 1 line to stdout: the job id of the row (its field `id`).
# After the resume, `dispatch.sh` reads a printed id as the woken session when its first 8 characters are that job id or the first 8 characters of the session id; each other printed id is a copy (PLAN-STORY-876).
# `stop` runs `claude stop <short id>` for a copy that Claude Code started.
# Each child runs in its own process group.
#
# `sofa_resume.py duplicates [--limit SECONDS]` (PLAN-STORY-964, spec `docs/superpowers/specs/2026-12-09-PLAN-STORY-964-a-check-finds-2-live-sessions-with-1-store-name-design.md`): a read-only check that the orchestrator runs at its start, at each fill of the queue and after each start with `dispatch.sh` (`references/roles/orchestrator.md`, "Duplicate sessions").
# It reads `claude agents --json --all`, `sofa-state session list --json` and `sofa-state session ids --all --json` (1 call for all store names, PLAN-STORY-1021).
# A row with a `pid` holds a store name when its `sessionId` starts with the id of the store row of the name (always, also when 2 names share the id), or, only when no other store name holds the `sessionId`, when it is an id of the name whose `holders` are empty or only the name (as `stop-older`), or when its list name is the store name (D-11453, D-11455, spec PR 4328).
# A store name with 2 or more live jobs (different job ids, also with 1 `sessionId`) gives 1 stdout line: `duplicate <store name>: <job id> (<sessionId>, pid <pid>, list name <name>, store row yes|shared|no); ...`.
# A live row whose job id is not 8 hexadecimal characters (an interactive session) is never in a `duplicate` line: it gives 1 line `not a job <store name>: <sessionId> (pid <pid>, list name <name>)` after the `duplicate` lines (D-11454).
# `store row yes` marks each row whose `sessionId` starts with the id of the store row.
# Exit 0: no duplicate.
# Exit 1: 1 or more duplicates or `not a job` lines.
# Exit 5: the sessions or the store cannot be read, with the cause on stderr; never "no duplicate".
# Exit 2: a bad argument.
# It runs no `claude stop` and writes nothing.
#
# `sofa_resume.py stop-older --name <name>` and `sofa-state session ids --name <name> [--json]` (PLAN-STORY-768, spec `docs/superpowers/specs/2026-12-04-PLAN-STORY-768-sofa-a-fresh-start-stops-each-older-live-session-of-the-store-name-by-its-id-design.md`): `dispatch.sh` with no `--resume` runs `stop-older` after the dry-run exit and before the start.
# `session ids` reads the full ids of the name in `usage_logs` (oldest first; `--json` adds `at`, `holders`, the other `sessions` rows that name the id, and `own`, true when `holders` is empty or holds only the name), opens the store read-only, and prints nothing for a missing store.
# `session ids --all [--json]` (PLAN-STORY-1021) reads the ids of each name of `usage_logs` in 1 call: with `--json`, 1 JSON object with a key for each name (Python `sorted` order) and the items of the per-name form; with no `--json`, `<name> <id>` lines. A missing store gives `{}`.
# `stop-older` keeps each id that no other name holds and that is not `CLAUDE_CODE_SESSION_ID`, reads `claude agents --json --all`, runs `claude stop <job id>` for each row with a `pid`, and reads again until no such row has a `pid`.
# A failure at any step exits 5, and `dispatch.sh` then starts no session and exits 5.
# END NOTES
"""The checks of `dispatch.sh --resume` (PLAN-STORY-721).

    sofa_resume.py check --session <full session id> --name <store name> [--settle SECONDS] [--limit SECONDS] [--need-app]
    sofa_resume.py stop --id <short id> [--limit SECONDS]
    sofa_resume.py stop-older --name <store name> [--settle SECONDS] [--limit SECONDS]
    sofa_resume.py free-name --base <prefix>-<role> [--count K] [--limit SECONDS]

A `claude --bg --resume <id>` of a session whose process still runs starts a copy
with a new id, with no --settings and in auto mode. So `check` passes only a session
that `claude agents --json --all` shows with no pid in 2 reads, SETTLE seconds apart.
`stop` stops a copy that Claude Code started all the same.

With --need-app (STORY-386: the state store has the GitHub App values), `check` also
reads the saved options of the stopped session: the job file
<jobs dir>/<job id>/state.json, where <job id> is the `id` of the row and <jobs dir> is
$DISPATCH_JOBS_DIR, else $CLAUDE_CONFIG_DIR/jobs, else ~/.claude/jobs. The file must
be a JSON object whose sessionId or resumeSessionId is the session. The saved settings
are the JSON object after the first `--settings` of its respawnFlags list. A resume
keeps them, so the session has the App env only when their env.SOFA_GITHUB_APP is "1".
A file or a value that cannot be read is not a yes. No line prints a value of the file.

Exit codes of `check`: 0 the session is stopped; 3 the session runs (a pid in a
read); 4 the state cannot be read, or no row has the id; 6 with --need-app, the saved
settings have no App env or cannot be read; 2 a bad argument.
Exit codes of `stop`: the exit code of `claude stop`, 4 when it did not end.

`stop-older` (PLAN-STORY-768) runs at each fresh start of `dispatch.sh`. It reads the
full ids of the name with `sofa-state session ids`, keeps each id that no other name
holds and that is not CLAUDE_CODE_SESSION_ID, and stops each row of
`claude agents --json --all` with such a sessionId and a pid, by the job id of the row.
It matches the rows by sessionId, never by name, because Claude Code renames a session.
Then it reads the list again until no target has a pid. With `kv lifecycle.executor` on, 1
busy target stops the run: no target is stopped (PLAN-STORY-1002).
Exit codes of `stop-older`: 0 no other live session of the name; 5 a session still
runs, a target is busy and the executor is on, a stop failed, or the state cannot be read; 2 a bad argument.
`duplicates` (PLAN-STORY-964) lists each store name that 2 or more live sessions hold.
A live row of `claude agents --json --all` (a row with a pid) holds a store name when its
sessionId starts with the id of the store row of the name (always), or, when no other store
name holds the sessionId, when it is an id of the name in `sofa-state session ids` whose
holders are empty or only the name, or when its list name is the store name (D-11453,
D-11455). It counts jobs (the `id` of a row), so 2 jobs with 1 sessionId are 2 sessions.
It prints 1 line for each name with 2 or more jobs:
    duplicate <store name>: <job id> (<sessionId>, pid <pid>, list name <name>, store row yes|shared|no); ...
`store row shared` marks a store row match whose id or sessionId another store name also holds.
A live row whose job id is not 8 hexadecimal characters is never in such a line (D-11454):
    not a job <store name>: <sessionId> (pid <pid>, list name <name>)
It runs no `claude stop` and writes nothing.
Exit codes of `duplicates`: 0 no duplicate; 1 a duplicate or a `not a job` line; 5 the sessions or the store cannot
be read (never "no duplicate"); 2 a bad argument.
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
EXECUTOR_KEY = "lifecycle.executor"  # the switch of the lifecycle executor (PLAN-STORY-1001)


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


def jobs_dir():
    """The folder of the job files of Claude Code (STORY-386, decision 2)."""
    if os.environ.get("DISPATCH_JOBS_DIR"):
        return os.environ["DISPATCH_JOBS_DIR"]
    if os.environ.get("CLAUDE_CONFIG_DIR"):
        return os.path.join(os.environ["CLAUDE_CONFIG_DIR"], "jobs")
    return os.path.join(os.path.expanduser("~"), ".claude", "jobs")


def app_env(row, session):
    """None when the saved settings of the session have the App env, else the reason words."""
    unread = "has saved settings that cannot be read ({})".format
    path = os.path.join(jobs_dir(), row["id"], "state.json")
    if not os.path.isfile(path):
        return unread("no job file")
    try:
        with open(path, encoding="utf-8") as handle:
            text = handle.read()
    except (OSError, UnicodeDecodeError):
        return unread("the job file cannot be opened")
    try:
        job = json.loads(text)
    except ValueError:
        return unread("the job file is not JSON")
    if not isinstance(job, dict):
        return unread("the job file is not a JSON object")
    if session not in (job.get("sessionId"), job.get("resumeSessionId")):
        return unread("the job file is not the file of this session")
    flags = job.get("respawnFlags")
    if not isinstance(flags, list):
        return unread("no respawnFlags list")
    if "--settings" not in flags:
        return unread("no --settings in respawnFlags")
    at = flags.index("--settings") + 1
    if at >= len(flags) or not isinstance(flags[at], str):
        return unread("no value after --settings")
    try:
        settings = json.loads(flags[at])
    except ValueError:
        return unread("the --settings value is not JSON")
    if not isinstance(settings, dict):
        return unread("the --settings value is not a JSON object")
    env = settings.get("env")
    if isinstance(env, dict) and env.get("SOFA_GITHUB_APP") == "1":
        return None
    return "has no App env in its saved settings"


def refuse_app(row, name, reason):
    print(f"dispatch.sh: session {row['id']} ({name}) {reason}. No resume: the state store has the "
          f"GitHub App values, and a resumed session keeps the settings of its first start, so its "
          f"git and gh would act as the person. Give the session a fresh start: dispatch.sh with no "
          f"--resume (or sofa:start for the team).", file=sys.stderr)
    return 6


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
    if args.need_app:
        reason = app_env(row, args.session)
        if reason:
            return refuse_app(row, args.name, reason)
    print(row["id"])  # PLAN-STORY-876: the job id of the session, for the copy compare of dispatch.sh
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


def read_rows(limit):
    """All rows of `claude agents --json --all`."""
    try:
        done = run(["claude", "agents", "--json", "--all"], limit)
    except OSError as error:
        raise Unread(f"claude agents did not start ({type(error).__name__})") from None
    if done is None:
        raise Unread(f"claude agents did not end in {limit:g} seconds")
    code, out, _ = done
    if code != 0:
        raise Unread(f"claude agents exited {code}")
    try:
        rows = json.loads(out)
    except ValueError:
        raise Unread("claude agents gave no JSON") from None
    if not isinstance(rows, list):
        raise Unread("claude agents gave no list")
    return [row for row in rows if isinstance(row, dict)]


def state_call(words, limit):
    """(exit code, stdout, stderr) of `sofa-state WORDS`. Unread when it does not start or does not end."""
    state = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sofa-state")
    try:
        done = run([sys.executable, state, *words], limit)
    except OSError as error:
        raise Unread(f"sofa-state did not start ({type(error).__name__})") from None
    if done is None:
        raise Unread(f"sofa-state did not end in {limit:g} seconds")
    return done


def is_ids(items):
    """ITEMS is a list of `id_item` of sofa_state.py. An item with no `own` is not one, so that no reader takes
    a missing `own` as an answer."""
    return isinstance(items, list) and all(isinstance(i, dict) and isinstance(i.get("id"), str)
                                           and isinstance(i.get("own"), bool) for i in items)


def session_ids(name, limit):
    """The ids of the name that `sofa-state session ids --json` prints, with `holders` and `own`."""
    code, out, err = state_call(["session", "ids", "--name", name, "--json"], limit)
    if code != 0:
        raise Unread(f"sofa-state exited {code}: {' '.join(err.split())}")
    try:
        items = json.loads(out)
    except ValueError:
        raise Unread("sofa-state gave no JSON") from None
    if not is_ids(items):
        raise Unread("sofa-state gave no list of ids")
    return items


def all_session_ids(limit):
    """The ids of each name of usage_logs in 1 call: `sofa-state session ids --all --json` (PLAN-STORY-1021)."""
    code, out, err = state_call(["session", "ids", "--all", "--json"], limit)
    if code != 0:
        raise Unread(f"sofa-state exited {code}: {' '.join(err.split())}")
    try:
        every = json.loads(out)
    except ValueError:
        raise Unread("sofa-state gave no JSON") from None
    if not isinstance(every, dict) or not all(is_ids(v) for v in every.values()):
        raise Unread("sofa-state gave no map of ids")
    return every


def executor_on(limit):
    """True when `kv lifecycle.executor` is `on`. Unread when the store cannot be read: a key that is not there is
    `off`, but a failed read is not."""
    code, out, err = state_call(["kv", "get", EXECUTOR_KEY], limit)
    if code == 0:
        return out.strip() == "on"
    if f"no key {EXECUTOR_KEY}" in err:
        return False
    raise Unread(f"sofa-state exited {code}: {' '.join(err.split())}")


def stop_older(args):
    """Stop each other live session of the name. With the lifecycle executor on, a `busy` copy is not stopped, and
    then no copy is stopped (PLAN-STORY-1002, "A busy copy of the name"): exit 5, so `dispatch.sh` starts nothing.
    The switch is read only when a copy is busy, so each other start reads the store as before."""
    try:
        items = session_ids(args.name, args.limit)
    except Unread as why:
        print(f"cannot read the session ids of {args.name}: {why}", file=sys.stderr)
        return 5
    me = os.environ.get("CLAUDE_CODE_SESSION_ID", "")
    kept = [i["id"] for i in items if i["id"] != me and i["own"]]
    if not kept:
        return 0
    try:
        rows = read_rows(args.limit)
    except Unread as why:
        print(f"cannot read the sessions: {why}", file=sys.stderr)
        return 5
    targets = []
    for sid in kept:
        targets += [row for row in rows if row.get("sessionId") == sid and runs(row)]
    if not targets:
        return 0
    busy = [row for row in targets if row.get("status") == "busy"]
    if busy:
        try:
            on = executor_on(args.limit)
        except Unread as why:
            print(f"cannot read {EXECUTOR_KEY}: {why}", file=sys.stderr)
            return 5
        if on:
            print("a copy is busy, and the lifecycle executor stops no busy copy: " + "; ".join(
                f"{row.get('id')} ({row.get('sessionId')})" for row in busy), file=sys.stderr)
            return 5
    failed = []
    for row in targets:
        job = str(row.get("id") or "")
        if not SHORT_ID.fullmatch(job):
            failed.append(f"{job or 'no job id'} ({row.get('sessionId')}): the row has no job id of 8 characters")
            continue
        try:
            done = run(["claude", "stop", job], args.limit)
        except OSError as error:
            failed.append(f"{job}: claude stop did not start ({type(error).__name__})")
            continue
        if done is None:
            failed.append(f"{job}: claude stop did not end in {args.limit:g} seconds")
            continue
        code, out, err = done
        if code != 0:
            failed.append(f"{job}: {' '.join((out + ' ' + err).split()) or f'claude stop exited {code}'}")
    if failed:
        print("claude stop failed: " + "; ".join(failed), file=sys.stderr)
        return 5
    wanted = {row["sessionId"] for row in targets}
    end = time.monotonic() + args.limit
    while True:
        time.sleep(max(args.settle, 0.5))
        try:
            rows = read_rows(args.limit)
        except Unread as why:
            print(f"cannot read the sessions after the stop: {why}", file=sys.stderr)
            return 5
        left = [row for row in rows if row.get("sessionId") in wanted and runs(row)]
        if not left:
            break
        if time.monotonic() >= end:
            print("still runs after the stop: " + "; ".join(
                f"{row.get('id')} ({row.get('sessionId')})" for row in left), file=sys.stderr)
            return 5
    for row in targets:
        print(f"stopped {row['id']} ({row['sessionId']}, name {row.get('name') or 'no name'})", file=sys.stderr)
    return 0


def store_text(words, limit):
    """The text that `sofa-state <words>` prints."""
    state = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sofa-state")
    try:
        done = run([sys.executable, state, *words], limit)
    except OSError as error:
        raise Unread(f"sofa-state did not start ({type(error).__name__})") from None
    if done is None:
        raise Unread(f"sofa-state did not end in {limit:g} seconds")
    code, out, err = done
    if code != 0:
        raise Unread(f"sofa-state exited {code}: {' '.join(err.split())}")
    return out


def store_json(words, limit):
    """The JSON list that `sofa-state <words> --json` prints."""
    try:
        rows = json.loads(store_text([*words, "--json"], limit))
    except ValueError:
        raise Unread("sofa-state gave no JSON") from None
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise Unread("sofa-state gave no list of rows")
    return rows


AT_COUNT = 9  # the exit code "the role is at its Count" (PLAN-STORY-1124, D-12014); 8 is the dispatch gate
LIVENESS = ("live", "stopped", "unknown")


def counted_sessions(role, sessions, items):
    """The counted sessions of a role, as a sorted list of store names (PLAN-STORY-1124, section 4).

    `sessions` are the rows of `sofa-state session list --json`, and `items` the rows of
    `sofa-state item list --open --json`. A row of the role is counted when its `liveness` is live, or when
    an open item has its name in the `session` field. A row with the liveness unknown is counted only when it
    holds an open item. The role comes from the store row, not from the name.

    It raises Unread when the store gives no live word: a row with a session id and the liveness unknown (the
    session list of Claude Code did not read), or a row with no `liveness` key or another word (an older
    sofa-state). A row with no session id is unknown also in a good read, so it does not raise. A failed read
    must not let a start pass."""
    for row in sessions:
        word = row.get("liveness")
        if word not in LIVENESS:
            raise Unread("sofa-state session list gave a row with no liveness")
        if word == LIVENESS[2] and row.get("id"):
            raise Unread("the session list of Claude Code did not read")
    held = {str(item.get("session") or "") for item in items}
    return sorted(str(row.get("name") or "") for row in sessions
                  if row.get("role") == role and row.get("name")
                  and (row.get("liveness") == LIVENESS[0] or row["name"] in held))


def count_items(role, items, limit):
    """The rows of ITEMS (the open items) that count for the Count of ROLE. The work order of a waiting station (PLAN-STORY-1300) is not one
    of them: the orchestrator stopped that station until the merge of its PR, so a new story can use its place, also when its
    claim is lost."""
    if role != "story-station":
        return items
    waits = set()
    for line in store_text(["kv", "list", "--prefix", "station.wait."], limit).splitlines():
        key, _, text = line.partition("\t")
        try:
            value = json.loads(text)
        except ValueError:  # an empty value: the registration ended
            continue
        if isinstance(value, dict):
            waits.add((key[len("station.wait."):] + "-station", value.get("station")))
    return [item for item in items if (item.get("id"), item.get("session")) not in waits]


def at_count(role, cap, counted, tail):
    """The stderr line of exit 9."""
    return (f"the role {role} is at its Count: {len(counted)} of {cap} sessions "
            f"({', '.join(counted)}); {tail}")


def start_check(args):
    """Exit 0 when a start of --name keeps the role at its Count or under it, else exit 9 (PLAN-STORY-1124,
    section 3). A counted name starts (a fresh restart adds no session). A name that is not counted starts only
    when the role has fewer counted sessions than its Count. It reads the name, not the number in the name.
    Exit 5 when a read fails. It starts and stops no session.

    With --after-stop (PLAN-STORY-1149) it counts as if --name is stopped already: a live row of --name is read
    as stopped, so it is counted only when it holds an open item. An unknown row does not change, so a failed
    read of the session list still exits 5."""
    try:
        sessions = store_json(["session", "list"], args.limit)
        if args.after_stop:
            sessions = [dict(row, liveness=LIVENESS[1])
                        if row.get("name") == args.name and row.get("liveness") == LIVENESS[0] else row
                        for row in sessions]
        items = store_json(["item", "list", "--open"], args.limit)
        counted = counted_sessions(args.role, sessions, count_items(args.role, items, args.limit))
    except Unread as why:
        print(f"cannot count the sessions of {args.role}: {why}", file=sys.stderr)
        return 5
    if args.name in counted or len(counted) < args.cap:
        return 0
    print(at_count(args.role, args.cap, counted, f"{args.name} is not a counted session"), file=sys.stderr)
    return AT_COUNT


def free_name(args):
    """Print the lowest free session name of the role: BASE, then BASE-2, BASE-3, and so on.

    With --role and --cap (the Count of the role, PLAN-STORY-1124, section 2), it prints no name and exits 9
    when the counted sessions of the role plus K are more than the Count.

    With --count K it prints the K lowest free names, 1 on each line, from 1 read. The command keeps no
    name, so 2 runs before a start print the same name: a caller that starts K sessions asks for K names.

    A name is in use when a session of `claude agents --json --all` with a pid has it as its list name,
    when the id of its store row is the id of such a session (a store id of 8 characters matches the start
    of the sessionId), or when the store has an open item of the name. A store row of a stopped session
    with no open item does not keep its name, so a number is used again and the numbers do not only grow.
    """
    try:
        rows = read_rows(args.limit)
        sessions = store_json(["session", "list"], args.limit)
        items = store_json(["item", "list", "--open"], args.limit)
        counted = (counted_sessions(args.role, sessions, count_items(args.role, items, args.limit))
                   if args.cap is not None else None)
    except Unread as why:
        print(f"cannot find the free name of {args.base}: {why}", file=sys.stderr)
        return 5
    if counted is not None and len(counted) + args.count > args.cap:
        print(at_count(args.role, args.cap, counted, "start no new name"), file=sys.stderr)
        return AT_COUNT
    live = [row for row in rows if runs(row)]
    used = {str(row.get("name") or "") for row in live}
    live_ids = [str(row.get("sessionId") or "") for row in live]
    for row in sessions:
        sid = str(row.get("id") or "")
        if len(sid) >= 8 and any(full.startswith(sid) for full in live_ids):
            used.add(str(row.get("name") or ""))
    used |= {str(item.get("session") or "") for item in items}
    name, number = args.base, 1
    for _ in range(args.count):
        while name in used:
            number += 1
            name = f"{args.base}-{number}"
        print(name)
        used.add(name)
    return 0


def duplicates(args):
    """Print each store name that 2 or more live jobs hold (PLAN-STORY-964). Read-only."""
    try:
        rows = read_rows(args.limit)
    except Unread as why:
        print(f"cannot read the sessions: {why}", file=sys.stderr)
        return 5
    live = [row for row in rows if runs(row)]
    try:
        # --read-only: this check writes no store row (PLAN-STORY-964), and `session list` alone writes the
        # state of each row (PLAN-STORY-1124).
        names = store_json(["session", "list", "--read-only"], args.limit)
        every = all_session_ids(args.limit)
        ids = {str(n.get("name") or ""): every.get(str(n.get("name") or ""), [])
               for n in names if n.get("name")}
    except Unread as why:
        print(f"cannot read the store: {why}", file=sys.stderr)
        return 5
    store_id = {str(n.get("name") or ""): str(n.get("id") or "") for n in names if n.get("name")}

    def is_row_of(name, sid):
        own = store_id.get(name, "")
        return len(own) >= 8 and sid.startswith(own)

    def held_by_other(name, sid):
        """Another store name holds the sessionId: its store row id, or a holder of the id (D-11453)."""
        if any(other != name and is_row_of(other, sid) for other in store_id):
            return True
        return any(i["id"] == sid and any(h != name for h in (i.get("holders") or []))
                   for items in ids.values() for i in items)

    def row_mark(name, sid):
        """yes only when no other name holds the row id or the sessionId (security finding, PR 4322)."""
        if not is_row_of(name, sid):
            return "no"
        return "shared" if held_by_other(name, sid) else "yes"

    found = 0
    not_jobs = []
    for name in sorted(ids):
        known = {i["id"] for i in ids[name] if i["own"]}
        held = []
        for row in live:
            sid = str(row.get("sessionId") or "")
            if is_row_of(name, sid):
                held.append(row)
            elif not held_by_other(name, sid) and (sid in known or row.get("name") == name):
                held.append(row)
        jobs = {}
        for row in held:
            job = str(row.get("id") or "")
            if SHORT_ID.fullmatch(job):
                jobs.setdefault(job, row)
            else:
                not_jobs.append((name, row))
        if len(jobs) < 2:
            continue
        found += 1
        parts = []
        for job, row in jobs.items():
            sid = str(row.get("sessionId") or "")
            parts.append(f"{job} ({sid}, pid {row.get('pid')}, list name {row.get('name') or 'no name'}, "
                         f"store row {row_mark(name, sid)})")
        print(f"duplicate {name}: " + "; ".join(parts))
    for name, row in not_jobs:
        found += 1
        print(f"not a job {name}: {row.get('sessionId')} (pid {row.get('pid')}, list name {row.get('name') or 'no name'})")
    return 1 if found else 0


def main(argv=None):
    parser = argparse.ArgumentParser(prog="sofa_resume.py")
    sub = parser.add_subparsers(dest="command", required=True)
    one = sub.add_parser("check")
    one.add_argument("--session", required=True)
    one.add_argument("--name", required=True)
    one.add_argument("--settle", type=seconds, default=2.0)
    one.add_argument("--limit", type=seconds, default=30.0)
    one.add_argument("--need-app", action="store_true")
    two = sub.add_parser("stop")
    two.add_argument("--id", required=True)
    two.add_argument("--limit", type=seconds, default=30.0)
    three = sub.add_parser("stop-older")
    three.add_argument("--name", required=True)
    three.add_argument("--settle", type=seconds, default=2.0)
    three.add_argument("--limit", type=seconds, default=30.0)
    four = sub.add_parser("free-name")
    four.add_argument("--base", required=True)
    four.add_argument("--count", type=int, choices=range(1, 100), default=1, metavar="K")
    four.add_argument("--limit", type=seconds, default=30.0)
    four.add_argument("--role")
    four.add_argument("--cap", type=int, choices=range(1, 100), metavar="COUNT")
    five = sub.add_parser("duplicates")
    five.add_argument("--limit", type=seconds, default=30.0)
    six = sub.add_parser("start-check")
    six.add_argument("--name", required=True)
    six.add_argument("--role", required=True)
    six.add_argument("--cap", type=int, choices=range(1, 100), required=True, metavar="COUNT")
    six.add_argument("--limit", type=seconds, default=30.0)
    six.add_argument("--after-stop", action="store_true")
    args = parser.parse_args(argv)
    if args.command == "free-name" and (args.role is None) != (args.cap is None):
        parser.error("free-name: give --role and --cap together")
    return {"check": check, "stop": stop, "stop-older": stop_older, "free-name": free_name,
            "duplicates": duplicates, "start-check": start_check}[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
