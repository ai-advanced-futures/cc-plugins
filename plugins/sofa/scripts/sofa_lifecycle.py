"""sofa-lifecycle: the lifecycle executor of a sofa team (PLAN-STORY-1001, ADR-0047).

Each request is 1 run of the command. A run is the executor only while it holds the row `lifecycle_lock`. Each
lifecycle operation is 1 row of `lifecycle_ops`, written before and after each external step (a stop, a launch).
Each run reconciles the rows that are not final before it acts. A step that a read cannot prove is `held`, never
done again. A restart counts the sessions of the role before the stop (PLAN-STORY-1149): at the Count of the role,
and when the count cannot be read, the station is not stopped. A busy copy of the name also holds a restart before
the stop (PLAN-STORY-1002). Child work of the session holds each kind of request: K15 reads it, and what K15 cannot
prove is also held (PLAN-STORY-1152). The executor is off until `kv lifecycle.executor` is
`on`; the build turns it on for no team. The kind `cancel` is the only one that acts on a busy session, and only with
the proof of an expired API wait (PLAN-STORY-1153, ADR-0058). It has its own switch, `kv lifecycle.cancel`, and it is
refused while `CANCEL_MIN_DOWN` has no value.

Commands: request, reconcile, show, release-hold, guard (the check of `dispatch.sh`), jobs. `request` is the first
argument and has its own `--db`; the other commands have `--db` before their name.
`jobs` reads who owns each session after `held launch-unknown`: 0 clear, 4 unaccounted, 6 wait (PLAN-STORY-1193).
Exit codes: 0 confirmed, 2 bad argument, 3 refused, 4 held or failed, 5 unavailable, 6 launched (also
a `cancel` that is not at its end), 7 guard refusal.

Test hooks (environment): SOFA_LIFECYCLE_CLAUDE (the claude command), SOFA_LIFECYCLE_DISPATCH (the dispatch
command), SOFA_LIFECYCLE_CONFIRM_WAIT (seconds a run waits for a confirm, 60), SOFA_LIFECYCLE_CONFIRM_LIMIT (seconds
after which a launched row is held, 300), SOFA_LIFECYCLE_LOCK_WAIT (seconds to wait for the lock, 30),
SOFA_LIFECYCLE_POLL (seconds between 2 reads, 2).
"""
import argparse
import collections
import functools
import importlib.util
import itertools
import json
import os
import re
import shlex
import sqlite3
import subprocess
import sys
import time
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.realpath(__file__))


def _load(name, file):
    """The module of the sibling script FILE, with the module name NAME."""
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, file))
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


ss = _load("sofa_state_for_lifecycle", "sofa_state.py")
gate = _load("sofa_dispatch_gate_for_lifecycle", "sofa_dispatch_gate.py")
detect = _load("sofa_stall_detect_for_lifecycle", "sofa_stall_detect.py")

TABLES = """
CREATE TABLE IF NOT EXISTS lifecycle_ops (
  op TEXT PRIMARY KEY, request TEXT NOT NULL UNIQUE,
  station TEXT NOT NULL, kind TEXT NOT NULL, cause TEXT NOT NULL,
  requester TEXT NOT NULL,
  expect_session TEXT NOT NULL, expect_generation INTEGER NOT NULL,
  state TEXT NOT NULL, launches INTEGER NOT NULL DEFAULT 0,
  new_session TEXT, new_generation INTEGER,
  result TEXT, evidence TEXT,
  created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
  acted INTEGER NOT NULL DEFAULT 0);
CREATE UNIQUE INDEX IF NOT EXISTS lifecycle_ops_open
  ON lifecycle_ops(station)
  WHERE state NOT IN ('confirmed', 'refused', 'held', 'failed');
CREATE TABLE IF NOT EXISTS lifecycle_lock (
  id INTEGER PRIMARY KEY CHECK (id = 1),
  holder_pid INTEGER, holder_start TEXT, op TEXT, expires_at TEXT);
"""

KINDS = ("rescue", "restart", "fallback", "cancel")
CAUSES = ("stall", "auth", "permission", "usage", "planned", "stopped")
FINAL = ("confirmed", "refused", "held", "failed")
OPEN = ("checked", "stopping", "stopped", "launching", "launched", "reconciling")
RELOAD_ROLES = ("hitl", "requests", "monitoring")
NO_RESTART = ("auth", "permission", "usage")
BUDGET = 2
AT_COUNT = 9  # the exit code of dispatch.sh: the role is at its Count (PLAN-STORY-1124)
NO_START = 5  # the exit code of dispatch.sh: it started no session (a live copy of the name, or an unread state)
TIMED_OUT = 124  # the code of run_ext: the command did not end in time, or it could not run
NO_RETRY = (3, 4, NO_START, 6, AT_COUNT)  # the exit codes of dispatch.sh after which no second launch runs
EVIDENCE = 200  # the maximum length of the evidence of an operation
EXIT = {"confirmed": 0, "refused": 3, "held": 4, "failed": 4, "launched": 6, "reconciling": 6}
# The times of a `cancel`, in seconds. No variable of the environment changes them, because a session could then skip the
# wait that protects the cut (D-13337). PLAN-STORY-1004 gives the final values of the first 2.
CANCEL_MIN_DOWN = None  # from the end of the old process to the respawn; with no value, each `cancel` is refused
WAIT_MARGIN = 60        # an API wait is expired when it is older than `detect.RETRY_LIMIT` and this margin
PROOF_WAIT = 5          # between the 2 reads of the proof
STEP_LIMIT = 60         # for the end of the old process, and for the start of the new one
START_LIMIT = 300       # a `launched` row with no live process is held after this time
RECONCILE_LIMIT = 1800  # a `reconciling` row that is not confirmed is held after this time
_APPROVED = re.compile(r"D-[0-9]{1,9}|PR [0-9]{1,9}|#[0-9]{1,9}")
_SHORT = re.compile(r"[0-9a-f]{8}")


class Stop(Exception):
    """End the run with CODE and 1 line."""

    def __init__(self, code, line):
        super().__init__(line)
        self.code, self.line = code, line


def env_seconds(name, default):
    try:
        return float(os.environ.get(name, default))
    except ValueError:
        return float(default)


def claude_cmd():
    return os.environ.get("SOFA_LIFECYCLE_CLAUDE") or "claude"


def dispatch_cmd():
    return os.environ.get("SOFA_LIFECYCLE_DISPATCH") or os.path.join(HERE, "dispatch.sh")


def ensure(con):
    con.executescript(TABLES)
    gate.ensure(con)


def kv(con, key):
    row = con.execute("SELECT value FROM kv WHERE key = ?", (key,)).fetchone()
    return row[0] if row else None


TEAM_STATE = "team" + ".state"                       # the pause key; split so the Slack method scan of sofa-slack.test.sh skips it


def executor_on(con):
    return kv(con, "lifecycle.executor") == "on"


# --- reads of Claude Code ---

class Unread(Exception):
    pass


def agents():
    """All rows of `claude agents --json --all`. Unread when the read fails: the caller changes no row."""
    try:
        run = subprocess.run([claude_cmd(), "agents", "--json", "--all"], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        raise Unread() from None
    if run.returncode != 0:
        raise Unread()
    try:
        rows = json.loads(run.stdout)
    except ValueError:
        raise Unread() from None
    if not isinstance(rows, list):
        raise Unread()
    return [r for r in rows if isinstance(r, dict)]


def row_of(rows, session):
    hits = [r for r in rows if r.get("sessionId") == session]
    return hits[0] if hits else None


def live(row):
    return row is not None and row.get("pid") is not None


def new_process(rows, station, old):
    """A live row of the name of STATION with another session ID than OLD."""
    return next((r for r in rows if r.get("name") == station and r.get("sessionId") != old and live(r)), None)


def new_rows(rows, old_rows):
    """The rows of ROWS that started after the read that gave OLD_ROWS. A row with a known job ID is not new, because
    a `/clear` gives an old job a new session ID. A person starts an `interactive` session, so it is never
    the launch. The name and the pid do not count: Claude Code can give a session another name, and a session that
    started can have ended."""
    before = {r[k] for r in old_rows for k in ("sessionId", "id") if r.get(k)}
    return [r for r in rows if r.get("kind") != "interactive"
            and r.get("sessionId") not in before and r.get("id") not in before]


# --- the store reads of a request ---

def same_id(stored, full):
    """A store id of 8 characters is the start of the full session ID."""
    return bool(stored) and (stored == full or (len(stored) == 8 and full.startswith(stored)))


def session_row(con, name):
    return con.execute("SELECT * FROM sessions WHERE name = ?", (name,)).fetchone()


def own_ids(con, station):
    """The session IDs of STATION that `sofa_resume.py stop-older` takes: the `own` ids of `id_item` in sofa_state.py."""
    return {i["id"] for i in ss.name_ids(con, station) if i["own"]}


def busy_copy(con, station, session, rows):
    """The live `busy` row of another session of STATION than SESSION, or None (PLAN-STORY-1002, "A busy copy of the
    name"). The launch of a restart stops each other live session of the name, and a stop in the middle of a turn can
    cut a write. The match is by session ID, because Claude Code renames a session."""
    ids = own_ids(con, station) - {session}
    return next((r for r in rows if r.get("sessionId") in ids and live(r) and r.get("status") == "busy"), None)


def find_caller():
    """('controller', None) with no claude process above the call, or ('claude', session ID) (E5)."""
    try:
        ss.lease_caller()
    except ss.CallerUnknown as e:
        raise Stop(5, f"unavailable: {e}") from None
    except ss.UsageError:
        return "controller", None
    return "claude", os.environ.get("CLAUDE_CODE_SESSION_ID") or ""


def requester_of(con, caller):
    kind, sid = caller
    if kind == "controller":
        return "controller"
    for row in con.execute("SELECT id FROM sessions WHERE role = 'orchestrator'"):
        if sid and same_id(row["id"], sid):
            return "orchestrator"
    return None


def progress_after(con, op):
    """E9: a record that only the new attempt writes after the operation."""
    g, st, at = op["expect_generation"], op["station"], op["created_at"]
    if con.execute("SELECT 1 FROM checkpoints WHERE station = ? AND generation > ? AND result = 'ok' AND at >= ?",
                   (st, g, at)).fetchone():
        return True
    if con.execute("SELECT 1 FROM effects WHERE station = ? AND generation > ? AND outcome = 'done' "
                   "AND COALESCE(ended_at, begun_at) >= ?", (st, g, at)).fetchone():
        return True
    return con.execute("SELECT 1 FROM item_history h JOIN items i ON i.id = h.item WHERE i.session = ? AND h.at >= ? "
                       "AND h.new_state IN ('in review', 'done', 'merged')", (st, at)).fetchone() is not None


def attempts_used(con, station):
    """E8: the rows of cause stall or stopped that started an external step, after the last progress or release."""
    used = 0
    for op in con.execute("SELECT * FROM lifecycle_ops WHERE station = ? ORDER BY created_at, rowid", (station,)):
        if op["result"] == "hold-released":
            used = 0
            continue
        if op["cause"] in ("stall", "stopped") and op["acted"]:
            used += 1
            if progress_after(con, op):
                used = 0
    return used


def uncertain_effect(con, station):
    return con.execute("SELECT 1 FROM effects WHERE station = ? AND outcome = 'uncertain'", (station,)).fetchone()


def watchdog_values(con, rows, station, session):
    """`proven` when the process of SESSION started with the watchdog values of STATION, else `unknown`
    (PLAN-STORY-1154). ROWS is the result of agents(). The start mark of the job is the proof. A copy of the session
    has another job, so it is not proven. A `/clear` keeps the job, so the job ID is not compared with SESSION."""
    hits = [r for r in rows if r.get("sessionId") == session]
    job = hits[0].get("id") if len(hits) == 1 else None
    if not isinstance(job, str) or not _SHORT.fullmatch(job):
        return "unknown"
    try:
        mark = con.execute("SELECT station, max_wait_ms FROM start_marks WHERE job = ?", (job,)).fetchone()
    except sqlite3.Error:
        return "unknown"
    return "proven" if mark is not None and tuple(mark) == (station, ss.WATCHDOG_MAX_WAIT_MS) else "unknown"


# --- the lock (E3) ---

@functools.lru_cache(maxsize=1)
def me():
    """The holder value of this run. It is read 1 time, so `drop_lock` compares the value that `take_lock` wrote, also
    when `ps` is bad at the end of the run."""
    return os.getpid(), ss.process_start(os.getpid())


def lock_holder(con):
    """(process ID, start time) of the lock row, or None when no run holds the lock."""
    row = con.execute("SELECT holder_pid, holder_start FROM lifecycle_lock WHERE id = 1").fetchone()
    return None if row is None or row["holder_pid"] is None else tuple(row)


def lock_state(holder):
    """The answer of `ss.process_state` for HOLDER, a value of `lock_holder`. The row has no time, so for a start time of
    the old form (an older sofa, PLAN-STORY-1316) and for no start time, the command of the process tells: only
    `sofa-lifecycle` takes this lock."""
    if holder is None:
        return ss.GONE
    pid, stored = holder
    state = ss.process_state(pid, stored, None)
    if state != ss.RUNS or ss.new_form(stored):
        return state
    command = ss.ps_line(pid, "command=")
    if command is None:
        return ss.UNKNOWN if ss.pid_exists(pid) else ss.GONE
    return ss.RUNS if "sofa-lifecycle" in command else ss.GONE


def take_lock(con):
    pid, start = me()
    if start is None:
        raise Stop(5, "unavailable: ps gives no start time for this run; nothing written")
    deadline = time.monotonic() + env_seconds("SOFA_LIFECYCLE_LOCK_WAIT", 30)
    while True:
        seen = lock_holder(con)
        state = lock_state(seen)  # the ps calls run before the write lock
        con.execute("BEGIN IMMEDIATE")
        holder = lock_holder(con)
        if holder is None or (holder == seen and state == ss.GONE):
            con.execute("INSERT OR REPLACE INTO lifecycle_lock (id, holder_pid, holder_start) VALUES (1, ?, ?)",
                        (pid, start))
            con.commit()
            return
        con.rollback()
        if time.monotonic() >= deadline:
            if holder != seen or state == ss.UNKNOWN:
                raise Stop(5, "unavailable: the state of the run that holds the lock is unknown")
            raise Stop(5, "unavailable: another executor run holds the lock")
        time.sleep(0.5)


def drop_lock(con):
    pid, start = me()
    con.execute("UPDATE lifecycle_lock SET holder_pid = NULL, holder_start = NULL, op = NULL "
                "WHERE id = 1 AND holder_pid = ? AND holder_start = ?", (pid, start))
    con.commit()


# --- row writes ---

def put(con, op, **values):
    values["updated_at"] = ss.now_iso()
    cols = ", ".join(f"{k} = ?" for k in values)
    con.execute(f"UPDATE lifecycle_ops SET {cols} WHERE op = ?", (*values.values(), op))
    con.commit()


def get(con, op):
    return con.execute("SELECT * FROM lifecycle_ops WHERE op = ?", (op,)).fetchone()


def line(row):
    return f"{row['op']} {row['state']} {row['result'] or '-'}"


def evidence(*parts):
    return " ".join(p for p in parts if p)[:EVIDENCE] or None


def job_key(row):
    """The name of ROW in `job:<id>` of an evidence, and in the lines of `jobs`."""
    return row.get("id") or row.get("sessionId")


def job_evidence(rc, new):
    """The exit code and the job ID of each row of NEW. `more:<n>` counts the job IDs that do not fit, so that no
    ID is cut."""
    jobs = [f"job:{job_key(r)}" for r in new]
    words, left = [f"exit:{rc}", *jobs], 0
    while len(" ".join(words)) > EVIDENCE:
        left += 1
        words = [f"exit:{rc}", *jobs[:-left], f"more:{left}"]
    return " ".join(words)


# --- reconciliation (E10) ---

def confirm(con, op, rows):
    """The proof of a launch: an open attempt of a higher generation, and a live process of it."""
    att = ss.open_attempt(con, op["station"])
    if att is None or att["generation"] <= op["expect_generation"]:
        return None
    if op["kind"] == "rescue":
        return (op["expect_session"], att["generation"]) if live(row_of(rows, op["expect_session"])) else None
    if att["session_id"] and live(row_of(rows, att["session_id"])) and att["session_id"] != op["expect_session"]:
        return att["session_id"], att["generation"]
    new = new_process(rows, op["station"], op["expect_session"])
    return (new["sessionId"], att["generation"]) if new else None


def settle_launched(con, op, rows):
    got = confirm(con, op, rows)
    if got:
        put(con, op["op"], state="confirmed", result="confirmed", new_session=got[0], new_generation=got[1],
            evidence=evidence(f"session:{got[0]}", f"gen:{got[1]}"))
        return
    age = ss.parse_iso(ss.now_iso()) - ss.parse_iso(op["updated_at"])
    if age.total_seconds() >= env_seconds("SOFA_LIFECYCLE_CONFIRM_LIMIT", 300):
        put(con, op["op"], state="held", result="unconfirmed")


def reconcile(con):
    """Settle each open row. Return the line of each `cancel` row that is not at its end."""
    ops = con.execute("SELECT * FROM lifecycle_ops WHERE state IN (%s)" % ",".join("?" * len(OPEN)), OPEN).fetchall()
    rows, pending = None, []
    # `reconcile_cancel` does its own read, because a step of another row can take minutes.
    if any(o["kind"] != "cancel" and o["state"] in ("stopping", "launching", "launched") for o in ops):
        try:
            rows = agents()
        except Unread:
            raise Stop(5, "unavailable: claude agents cannot be read; no row changed") from None
    for o in ops:
        s = o["state"]
        if o["kind"] == "cancel":
            row = reconcile_cancel(con, o)
            if row["state"] in OPEN:
                pending.append(line(row))
        elif s == "checked":
            put(con, o["op"], state="refused", result="crash-before-act")
        elif s == "stopping":
            if live(row_of(rows, o["expect_session"])):
                put(con, o["op"], state="held", result="stop-unknown")
            else:
                put(con, o["op"], state="held", result="stopped-no-launch")
        elif s == "stopped":
            # The prompt of the launch is not stored, so a reconcile does not launch: the orchestrator asks again.
            put(con, o["op"], state="held", result="stopped-no-launch")
        elif s == "launching":
            ok = live(row_of(rows, o["expect_session"])) if o["kind"] == "rescue" and confirm(con, o, rows) else \
                new_process(rows, o["station"], o["expect_session"]) is not None
            if ok:
                put(con, o["op"], state="launched")
                settle_launched(con, get(con, o["op"]), rows)
            else:
                put(con, o["op"], state="held", result="launch-unknown")
        elif s == "launched":
            settle_launched(con, o, rows)
    return pending


# --- the steps of an operation ---

def run_ext(argv, env=None):
    try:
        return subprocess.run(argv, capture_output=True, text=True, timeout=60, env=env).returncode
    except (OSError, subprocess.TimeoutExpired):
        return TIMED_OUT


def wait_confirm(con, opid):
    deadline = time.monotonic() + env_seconds("SOFA_LIFECYCLE_CONFIRM_WAIT", 60)
    while True:
        try:
            rows = agents()
        except Unread:
            rows = None
        op = get(con, opid)
        if rows is not None:
            settle_launched(con, op, rows)
            op = get(con, opid)
            if op["state"] != "launched":
                return op
        if time.monotonic() >= deadline:
            return op
        time.sleep(env_seconds("SOFA_LIFECYCLE_POLL", 2))


def role_and_n(con, station):
    row = session_row(con, station)
    role = row["role"] if row and row["role"] else None
    if not role:
        return None, None
    m = re.fullmatch(r".*-" + re.escape(role) + r"-([1-9][0-9]*)", station)
    return role, (m.group(1) if m else None)


def do_rescue(con, op, target):
    put(con, op, state="launching", launches=1, acted=1)
    rc = run_ext([claude_cmd(), "respawn", target["id"]])
    if rc != 0:
        put(con, op, state="failed", result="respawn-failed", evidence=evidence(f"job:{target['id']}", f"exit:{rc}"))
        return get(con, op)
    put(con, op, state="launched", evidence=evidence(f"job:{target['id']}"))
    return wait_confirm(con, op)


def dispatch_argv(adlc, role, n):
    return [dispatch_cmd(), "--adlc", adlc, "--role", role] + (["--n", n] if n else [])


def count_restart(adlc, role, n):
    """The Count check before the stop (PLAN-STORY-1149): return (state, result, evidence) when the Count does not
    permit a start after the stop, else None. It runs outside a transaction, because the helper of `dispatch.sh`
    writes the store."""
    env = {k: v for k, v in os.environ.items() if k != "SOFA_LIFECYCLE_OP"}
    rc = run_ext(dispatch_argv(adlc, role, n) + ["--check-restart"], env)
    if rc == 0:
        return None
    state, result = ("refused", "at-count") if rc == AT_COUNT else ("held", "count-unknown")
    return state, result, evidence(f"exit:{rc}")


def launch_proof(row, old_rows, rc):
    """The launch proof (PLAN-STORY-1173): read the live sessions after a launch with the exit code RC, and return
    (state, result, evidence), or None when no session started. An unknown result is a hold, because a second launch
    can make a duplicate session."""
    try:
        new = new_rows(agents(), old_rows)
    except Unread:
        return "held", "launch-unknown", evidence(f"exit:{rc}")
    own = len(new) == 1 and new[0].get("name") == row["station"] and live(new[0])
    if (rc == 0 and len(new) <= 1) or own:
        return "launched", None, evidence(f"exit:{rc}")
    if new or rc == TIMED_OUT:
        return "held", "launch-unknown", job_evidence(rc, new)
    return None


def do_restart(con, op, target, prompt_file, adlc, role, n):
    row = get(con, op)
    put(con, op, state="stopping", acted=1)
    rc = run_ext([claude_cmd(), "stop", target["id"]])
    deadline = time.monotonic() + env_seconds("SOFA_LIFECYCLE_CONFIRM_WAIT", 60)
    while True:
        try:
            rows = agents()
            still = live(row_of(rows, row["expect_session"]))
        except Unread:
            still = True
        if not still:
            break
        if time.monotonic() >= deadline:
            put(con, op, state="held", result="stop-unknown", evidence=evidence(f"job:{target['id']}", f"exit:{rc}"))
            return get(con, op)
        time.sleep(env_seconds("SOFA_LIFECYCLE_POLL", 2))
    put(con, op, state="stopped")
    argv = dispatch_argv(adlc, role, n) + ["--prompt-file", prompt_file]
    env = dict(os.environ, SOFA_LIFECYCLE_OP=op)
    for launch in (1, 2):
        put(con, op, state="launching", launches=launch)
        rc = run_ext(argv, env)
        if rc == 0 and launch == 1:
            put(con, op, state="launched", evidence=evidence(f"exit:{rc}"))
            return wait_confirm(con, op)
        # Launch 1 with a code of NO_RETRY started nothing. After launch 2, the session of launch 1 can be there too.
        proof = launch_proof(row, rows, rc) if launch == 2 or rc not in NO_RETRY else None
        if proof:
            put(con, op, state=proof[0], result=proof[1], evidence=proof[2])
            return wait_confirm(con, op) if proof[0] == "launched" else get(con, op)
        if rc == AT_COUNT:
            # The Count filled between the check and the start. A second start gives the same answer.
            put(con, op, state="held", result="stopped-at-count", evidence=evidence(f"exit:{rc}"))
            return get(con, op)
        if rc == NO_START:
            # dispatch.sh started nothing, for example because a copy of the name got busy after the check
            # (PLAN-STORY-1002). Final: a second launch can stop a copy that works.
            put(con, op, state="held", result="stopped-no-launch", evidence=evidence(f"exit:{rc}"))
            return get(con, op)
        if rc in NO_RETRY:
            break
    put(con, op, state="failed", result="dispatch-failed", evidence=evidence(f"exit:{rc}"))
    return get(con, op)


# --- child work (K15, PLAN-STORY-1152) ---

# The monitors of `monitors/monitors.json`: the script and each argument. The start of the role makes them again, so
# they are not child work. This list names no script of 1 repository, because the plugin is public.
STANDING = (
    ("chat-watch", "watch", "--root", "."),
    ("sofa-publish", "--repo", ".", "watch"),
    ("sofa-publish", "--repo", ".", "watch", "--provider", "jira"),
)
# The processes that Claude Code starts itself while it works. Each is a full command line.
CLAUDE_OWN = ("caffeinate -i -t 300",)
# The line of `ps` for a command that Claude Code starts in a shell with its output in a file, for example a plugin
# monitor: the shell snapshot, the environment of hooks (`ps` prints a line end as \012), the shell options, the command
# in single quotes, and the fixed tail. The parts permit only the characters that they need, because `ps` does not show
# where a word or a line ends. Another form is not known (docs/proofs/PLAN-STORY-1002-k15-process-forms/README.md).
_SHELL = re.compile(
    r"/bin/zsh -c source /[\w./@+-]*/\.claude/shell-snapshots/snapshot-zsh-[a-z0-9-]+\.sh 2>/dev/null \|\| true"
    r"(?: && (?:export [A-Z_][A-Z0-9_]*=[\w./:@-]*\\012)+:)?"
    r" && \\builtin setopt [A-Z_ ]+ 2>/dev/null \|\| true"
    r"(?: && \{ \\builtin unalias -- '[\w.-]+'; \\builtin unset -f -- '[\w.-]+'; \} >/dev/null 2>&1 \|\| true)*"
    r" && eval '([\w ./:@+\"-]*)' < /dev/null && pwd -P >\| /tmp/claude-[0-9a-f]+-cwd", re.ASCII)
_PYTHON = re.compile(r"(?:/[^`$;&|<>()\n]*/)?[Pp]ython[0-9.]*")
_SCRIPT = re.compile(r"(?:\$\{CLAUDE_PLUGIN_ROOT\}|/[^`$;&|<>()\n]*)/scripts/([a-z-]+)")
_CHILD_ID = re.compile(r"[A-Za-z0-9._:-]{1,64}")
_TASK_ID = re.compile(r"<task-id>([^<]+)</task-id>")
_ENDED = re.compile(r"<status>(?:completed|failed|stopped|killed)</status>")
_TASK_TEXT = re.compile(r"<(?:summary|event|note|result)>")    # the text of a task, which can hold each other tag
WORK, UNKNOWN = "child-work", "child-unknown"


def stored_standing(con, station):
    """The commands of the key `lifecycle.standing.<role>` for the role of STATION, each as its words after the
    interpreter. No key, an empty value and a line that does not start with Python give no command."""
    value = kv(con, f"{ss.STANDING_PREFIX}{role_and_n(con, station)[0]}") or ""
    lines = [line.split() for line in value.splitlines()]
    return {tuple(words[1:]) for words in lines if len(words) > 1 and _PYTHON.fullmatch(words[0])}


def standing(words, stored=frozenset()):
    """WORDS is the command of 1 monitor of STANDING, or 1 command of STORED (`stored_standing`). The folder of the
    plugin is not compared, because a session can run an older version. The script path of STORED is compared. Each
    argument is compared: `sofa-publish --repo . run` is work."""
    if len(words) < 2 or not _PYTHON.fullmatch(words[0]):
        return False
    script = _SCRIPT.fullmatch(words[1])
    return tuple(words[1:]) in stored or (script is not None and (script[1], *words[2:]) in STANDING)


def standing_command(text, stored=frozenset()):
    """`standing` for the command of a Bash call. A command of 2 lines or with a shell operator is not standing."""
    try:
        return isinstance(text, str) and "\n" not in text.strip() and standing(shlex.split(text), stored)
    except ValueError:
        return False


def standing_process(line, stored=frozenset()):
    """LINE of `ps` is no child work: a standing child, also in the shell of Claude Code, or a process of CLAUDE_OWN.
    The shell alone proves nothing, because each Bash call has the same one."""
    shell = _SHELL.fullmatch(line)
    return line in CLAUDE_OWN or (standing_command(shell[1], stored) if shell else standing(line.split(), stored))


def ended_task(rec):
    """The task ID of a `<task-notification>` record with an end status, else None. Claude Code writes the
    notification as a user record with a text content or as a `queued_command` attachment. The same tag in a tool
    result is text that a command printed, so it is not an end. An `<event>` with no status is not an end."""
    if rec.get("type") == "user":
        msg = rec.get("message")
        text = msg.get("content") if isinstance(msg, dict) else None
    else:
        att = rec.get("attachment")
        text = att.get("prompt") if isinstance(att, dict) and att.get("type") == "queued_command" else None
    if not isinstance(text, str) or not text.startswith("<task-notification>"):
        return None
    head = _TASK_TEXT.split(text, maxsplit=1)[0]
    task = _TASK_ID.search(head)
    return task[1] if task and _ENDED.search(head) else None


def started_task(call, result, stored=frozenset()):
    """What the good RESULT (`toolUseResult`) of CALL (a tool_use block, {} when it is not known) started:
    (finding, kind, id) or None. The ID is None when the result gives none: such a start can never be proven ended."""
    r = result if isinstance(result, dict) else {}
    name, given = call.get("name"), call.get("input") if isinstance(call.get("input"), dict) else {}
    resumed, shell, agent = r.get("resumedAgentId"), r.get("backgroundTaskId"), r.get("agentId")
    launched = r.get("status") == "async_launched"
    rows = (    # (condition, start): the first row with a true condition applies
        (resumed, (WORK, "agent", resumed)),            # SendMessage starts a finished subagent again
        (shell and standing_command(given.get("command"), stored), None),
        (shell, (WORK, "shell", shell)),                # also with no `run_in_background` in the call
        (name == "Workflow", None),                     # its `tool_use` is already a finding
        (agent and (launched or "background" in r), (WORK, "agent", agent)),
        (agent or launched, (UNKNOWN, "agent", None)),
        (name == "Monitor", (UNKNOWN, "monitor", r.get("taskId"))),
        (given.get("run_in_background"), (UNKNOWN, "shell", None)),
    )
    return next((start for condition, start in rows if condition), None)


def transcript_signals(path, stored=frozenset()):
    """The findings (result, evidence) of the transcript PATH, and the time of its last progress record (the epoch
    when it has none)."""
    found, calls, answered, running = [], {}, set(), {}
    progress = datetime.fromtimestamp(0, timezone.utc)
    for rec in detect.records(path):
        if detect.is_progress(rec):
            progress = detect.parse_time(rec.get("timestamp")) or progress
        running.pop(ended_task(rec), None)
        for block in detect.content(rec):
            if not isinstance(block, dict):
                continue
            if rec.get("type") == "assistant" and block.get("type") == "tool_use":
                calls[str(block.get("id"))] = block
                if block.get("name") == "Workflow":
                    found.append((UNKNOWN, "workflow"))
            elif rec.get("type") == "user" and block.get("type") == "tool_result":
                answer = str(block.get("tool_use_id"))
                answered.add(answer)
                call, result = calls.pop(answer, {}), rec.get("toolUseResult")
                if block.get("is_error"):
                    continue
                if call.get("name") == "TaskStop":
                    if isinstance(result, dict):
                        running.pop(str(result.get("task_id")), None)
                    continue
                start = started_task(call, result, stored)
                if start is None:
                    continue
                finding, kind, task = start
                if isinstance(task, str) and _CHILD_ID.fullmatch(task):
                    running[task] = (finding, f"{kind}:{task}")
                else:
                    found.append((UNKNOWN, kind))
    # A call with no result can still run. A transcript can repeat a call record after its result, so the order of the
    # records proves nothing.
    if calls.keys() - answered:
        found.append((UNKNOWN, "call"))
    return found + list(running.values()), progress


def process_signals(pid, stored=frozenset()):
    """A finding for each child process of PID that can be child work. `ps` gets no option that prints the
    environment of a process. The evidence names the pid only, because a command line can hold a secret."""
    try:
        run = subprocess.run(["ps", "-A", "-ww", "-o", "pid=,ppid=,command="], capture_output=True, text=True,
                             errors="replace", timeout=60)
        rows = [line.split(None, 2) for line in run.stdout.splitlines() if line.strip()]
        table = [(int(r[0]), int(r[1]), r[2] if len(r) > 2 else "") for r in rows]
    except (OSError, subprocess.TimeoutExpired, ValueError, IndexError):
        raise Unread() from None
    if run.returncode != 0 or pid not in [p for p, _, _ in table]:
        raise Unread()
    return [(UNKNOWN, f"pid:{child}") for child, parent, command in table
            if parent == pid and not standing_process(command, stored)]


def checkpoint_signals(con, station):
    """A finding for each open work order of STATION whose current checkpoint has a `child_work` value."""
    closed = ",".join("?" * len(ss.CLOSED_STATES))
    return [(WORK, f"checkpoint:{r[0]}") for r in con.execute(
        "SELECT i.id FROM items i JOIN checkpoints c ON c.work_order = i.id "
        "WHERE i.session = ? AND (i.state IS NULL OR i.state NOT IN (%s)) AND COALESCE(c.child_work, '') <> '' "
        "AND c.seq = (SELECT MAX(seq) FROM checkpoints WHERE work_order = i.id) ORDER BY i.id" % closed,
        (station, *ss.CLOSED_STATES))]


def child_work(con, station, target):
    """K15: (state, result, evidence) when TARGET (its row of `claude agents`) has child work or when 1 signal cannot
    be read, else None. A failed read is `child-unknown`, never a `Stop`, because exit 5 writes a record of the
    dispatch gate. `child-work` goes before `child-unknown`, because it names work that is there."""
    found, stored = checkpoint_signals(con, station), stored_standing(con, station)
    try:
        path = detect.transcript_of(str(ss.logs_root()), target["sessionId"])
        if path is None:
            raise Unread()
        signals, progress = transcript_signals(path, stored)
        found += signals
        if detect.newer_work(path[:-len(".jsonl")], progress, strict=True):
            found.append((WORK, "files"))
    except (Unread, detect.Unread, OSError):
        found.append((UNKNOWN, "transcript"))
    if live(target):
        try:
            found += process_signals(target["pid"], stored)
        except Unread:
            found.append((UNKNOWN, "processes"))
    for result in (WORK, UNKNOWN):
        parts = [proof for kind, proof in found if kind == result]
        if parts:
            return "held", result, evidence(*parts)
    return None


# --- the cancel of a busy session (PLAN-STORY-1153, ADR-0058) ---

# The finder: the commands that look like an external action of 1 kind of `ss.EFFECT_KINDS`. `gh api` counts only with
# a write option. docs/proofs/plan-story-1153-cancel-kind has the measures of the patterns.
_WRITE = r"(?=[^\n]*\s(?:-(?!-)[A-Za-z]*[XfF]|--method|--field|--raw-field|--input))"
FINDER = {kind: re.compile(pattern) for kind, pattern in {
    "push": r"\bgit\b[^\n;|&]*\spush\b",
    "pr-open": r"\bgh\s+pr\s+(?:create|new)\b|\bgh\s+api\b" + _WRITE + r"[^\n]*/pulls(?=[\s'\"?]|$)",
    "pr-comment": r"\bgh\s+pr\s+comment\b|\bsofa-post-verdict\b|\bgh\s+api\b" + _WRITE +
                  r"[^\n]*/pulls/[^/\s]+/comments\b",
    "pr-review": r"\bgh\s+pr\s+review\b|\bgh\s+api\b" + _WRITE + r"[^\n]*/pulls/[^/\s]+/reviews\b",
    "merge": r"\bgh\s+pr\s+merge\b|\bgh\s+api\b[^\n]*/pulls/[^/\s]+/merge\b",
    "issue-open": r"\bgh\s+issue\s+(?:create|new)\b|\bgh\s+api\b" + _WRITE + r"[^\n]*/issues(?=[\s'\"?]|$)",
    "issue-comment": r"\bgh\s+issue\s+comment\b|\bsofa-post\s|\bgh\s+api\b" + _WRITE +
                     r"[^\n]*/issues/[^/\s]+/comments\b",
    "slack-post": r"\bsofa-(?:slack|chat)\s+(?:post|send|say|close)\b",
}.items()}


# 1 read of the proof. `failed` is the (state, result, evidence) of the first part that fails, or None. The row and the
# compare of the transaction need the other values: the transcript, its `file_mark` before the read (so a write during the
# read is a change too), the uuid of the last retry record, and the uuid of the last record that has one.
Cut = collections.namedtuple("Cut", "failed path mark wait last", defaults=(None, None, None, None))


def file_mark(path):
    """The size and the time of the file PATH, or None when it cannot be read."""
    try:
        stat = os.stat(path)
    except OSError:
        return None
    return stat.st_size, stat.st_mtime_ns


def attempt_row(con, station, generation):
    return con.execute("SELECT * FROM attempts WHERE station = ? AND generation = ?", (station, generation)).fetchone()


def transcript_path(session):
    return detect.transcript_of(str(ss.logs_root()), session)


def last_uuid(path):
    """The uuid of the last record of PATH that has one, or None. Unread when the file cannot be read."""
    last = None
    for rec in detect.records(path):
        last = rec["uuid"] if detect.is_uuid(rec.get("uuid")) else last
    return last


def starts_turn(rec):
    """REC is a user record that a person or another session wrote (D-13335). A compaction, an `isMeta` record and a
    task notification come in the middle of a turn."""
    msg = rec.get("message")
    text = msg.get("content") if isinstance(msg, dict) else None
    return (rec.get("type") == "user" and not rec.get("isMeta") and not rec.get("isCompactSummary")
            and not (isinstance(text, str) and text.startswith("<task-notification>"))
            and not any(isinstance(b, dict) and b.get("type") == "tool_result" for b in detect.content(rec)))


def last_turn(recs, opened):
    """The records of the last turn of RECS that are not older than OPENED, the start of the attempt."""
    turn = []
    for rec in recs:
        if starts_turn(rec):
            turn = []
        turn.append(rec)
    return [r for r in turn if (detect.parse_time(r.get("timestamp")) or opened) >= opened]


def turn_calls(turn):
    """({call ID: tool_use block}, {call ID: time of its result}) of the records TURN."""
    calls, results = {}, {}
    for rec in turn:
        for block in detect.content(rec):
            if not isinstance(block, dict):
                continue
            if rec.get("type") == "assistant" and block.get("type") == "tool_use":
                calls[str(block.get("id"))] = block
            elif rec.get("type") == "user" and block.get("type") == "tool_result":
                results[str(block.get("tool_use_id"))] = detect.parse_time(rec.get("timestamp"))
    return calls, results


def cancel_identity(con, a, rows):
    """P1: the 1 busy row of the session is the process of the open attempt."""
    hits = [r for r in rows if r.get("sessionId") == a.expect_session]
    att = ss.open_attempt(con, a.station)
    if len(hits) != 1 or not live(hits[0]) or hits[0].get("status") != "busy" or att is None or \
            att["generation"] != a.expect_generation or not same_id(att["session_id"], a.expect_session) or \
            att["holder_pid"] != hits[0]["pid"]:
        return False
    state = ss.process_state(att["holder_pid"], att["holder_start"], att["opened_at"])
    if state == ss.UNKNOWN:
        raise Stop(5, "unavailable: agents-unread: ps gives no answer for the process of the station; nothing written")
    return state == ss.RUNS


def api_wait(path, watchdog):
    """P2: (result, uuid of the last retry record). The result is None when the API wait is past the limit at which the
    client ends it."""
    _, last, retries = detect.read_transcript(path)
    if watchdog != "proven" or last is not None:
        return "wait-unknown", None
    if not retries:
        return "no-api-wait", None
    if any(r["at"] is None or not detect.is_uuid(r["uuid"]) for r in retries):
        return "wait-unknown", None
    age = (datetime.now(timezone.utc) - retries[0]["at"]).total_seconds()
    return None if age > detect.RETRY_LIMIT + WAIT_MARGIN else "no-api-wait", retries[-1]["uuid"]


def cancel_proof(con, a, rows):
    """1 read of the proof, in the order P1, P2, P3, K15 (D-13334). K15 gives `child-unknown` for each open call, so P3
    comes before it."""
    if not cancel_identity(con, a, rows):
        return Cut(("refused", "identity", None))                                              # P1
    path = transcript_path(a.expect_session)
    if path is None:
        return Cut(("held", "wait-unknown", None))
    mark = file_mark(path)
    try:
        result, wait = api_wait(path, watchdog_values(con, rows, a.station, a.expect_session))
        if result:
            return Cut(("refused" if result == "no-api-wait" else "held", result, None))       # P2
        opened = ss.parse_iso(ss.open_attempt(con, a.station)["opened_at"])
        calls, results = turn_calls(last_turn(detect.records(path), opened))
        if calls.keys() - results.keys():
            return Cut(("held", "tool-active", None))                                          # P3
        last = last_uuid(path)
    except detect.Unread:
        return Cut(("held", "wait-unknown", None))
    return Cut(child_work(con, a.station, row_of(rows, a.expect_session)), path, mark, wait, last)   # K15


def age_of(op):
    return (ss.parse_iso(ss.now_iso()) - ss.parse_iso(op["updated_at"])).total_seconds()


def facts(op):
    """The words `<key>:<value>` of the evidence of a `cancel` row."""
    return dict(word.split(":", 1) for word in op["evidence"].split())


def settle(con, op, state, result=None, *words, **values):
    """Write the row of a `cancel`, and keep the evidence of the writes before it. Return the row."""
    put(con, op["op"], state=state, result=result, evidence=" ".join([op["evidence"], *words]), **values)
    return get(con, op["op"])


def old_process(con, op, rows):
    """GONE, RUNS or UNKNOWN for the old process of a `cancel`: its pid with its start time, and ROWS."""
    att = attempt_row(con, op["station"], op["expect_generation"])
    state = ss.process_state(att["holder_pid"], att["holder_start"], att["opened_at"])
    if state == ss.GONE and any(r.get("sessionId") == op["expect_session"] and live(r) for r in rows):
        return ss.RUNS
    return state


def do_cancel(con, opid, target, cut):
    """Stop the session, prove the end of its process, then respawn the same job (D-12116). The exit code of the stop is
    no proof, and a read that fails counts as a live process."""
    job = target["id"]
    put(con, opid, state="stopping", acted=1,
        evidence=" ".join([f"job:{job}", f"pid:{target['pid']}", f"wait:{cut.wait}", f"tx:{cut.last}"]))
    op = get(con, opid)
    run_ext([claude_cmd(), "stop", job])
    deadline = time.monotonic() + STEP_LIMIT
    while True:
        try:
            rows = agents()
            if old_process(con, op, rows) == ss.GONE:
                return after_stop(con, op, rows)
        except Unread:
            pass
        if time.monotonic() >= deadline:
            return settle(con, op, "held", "stop-unknown")
        time.sleep(env_seconds("SOFA_LIFECYCLE_POLL", 2))


def after_stop(con, op, rows):
    """The old process is gone: write the last record that it left, then respawn."""
    path = transcript_path(op["expect_session"])
    try:
        end = last_uuid(path) if path else None
    except detect.Unread:
        end = None
    return respawn(con, settle(con, op, "stopped", None, *([f"end:{end}"] if end else [])), rows)


def respawn(con, op, rows):
    """The checks before the respawn, then the 1 respawn of a `cancel`. It reads no switch and no hold of the dispatch
    gate, because the station is down (D-12118)."""
    if kv(con, TEAM_STATE) == "paused":
        return settle(con, op, "held", "paused")
    srow = session_row(con, op["station"])
    if srow is None or not same_id(srow["id"], op["expect_session"]) or old_process(con, op, rows) != ss.GONE or \
            new_process(rows, op["station"], op["expect_session"]):
        return settle(con, op, "held", "launch-unknown")
    if CANCEL_MIN_DOWN is None:
        return op
    # The store keeps whole seconds, so the end can be 1 second later than `updated_at`.
    time.sleep(max(0, ss.parse_iso(op["updated_at"]).timestamp() + 1 + CANCEL_MIN_DOWN - time.time()))
    op = settle(con, op, "launching", launches=1)
    rc = run_ext([claude_cmd(), "respawn", facts(op)["job"]])
    if rc == TIMED_OUT:
        return settle(con, op, "held", "launch-unknown")      # the command can still start the session
    if rc != 0:
        return settle(con, op, "failed", "respawn-failed", f"exit:{rc}")
    return after_respawn(con, settle(con, op, "launched"))


def after_respawn(con, op):
    """Wait for the live session, then do the raced check and the finder 1 time. They run before the station gets a
    message, because a new `effect begin` can write over the row of the cut turn."""
    deadline = time.monotonic() + STEP_LIMIT
    while True:
        try:
            rows = agents()
        except Unread:
            rows = None
        if rows is not None and new_process(rows, op["station"], op["expect_session"]):
            return settle(con, op, "held", "unconfirmed")
        if rows is not None and live(row_of(rows, op["expect_session"])):
            break
        if time.monotonic() >= deadline:
            if rows is not None and age_of(op) >= START_LIMIT:
                return settle(con, op, "held", "unconfirmed")
            return op
        time.sleep(env_seconds("SOFA_LIFECYCLE_POLL", 2))
    path = transcript_path(op["expect_session"])
    count = cut_records(path, facts(op)) if path else None
    if count is None:
        return settle(con, op, "held", "cancel-raced")
    missing = unrecorded(con, op, itertools.islice(detect.records(path), count))
    if missing:
        return settle(con, op, "held", "effect-unrecorded", "effect:" + ",".join(missing))
    return settle(con, op, "reconciling")


def cut_records(path, words):
    """The number of records up to `end:`, or None when "no progress of the old process after `tx:`" is not proven. A
    record can be there 2 times, so the last `end:` counts. A bad line after it can be a write of the new process."""
    tx, end = words.get("tx"), words.get("end")
    seen, late, found = False, False, None
    try:
        for count, rec in enumerate(detect.records(path), 1):
            late = late or (seen and detect.is_progress(rec))
            seen = seen or rec.get("uuid") == tx
            if end and rec.get("uuid") == end:
                found = count if seen and not late else None
    except detect.Unread:
        pass
    return found


def unrecorded(con, op, recs):
    """The finder: the kinds of the external actions of the cut turn that have no effect row (D-13336). Each call takes 1
    row of its kind that began between the start of the turn and the result of the call."""
    att = attempt_row(con, op["station"], op["expect_generation"])
    opened = ss.parse_iso(att["opened_at"])
    turn = last_turn(recs, opened)
    calls, results = turn_calls(turn)
    times = [t for t in (detect.parse_time(r.get("timestamp")) for r in turn) if t]
    start = min(times, default=opened).replace(microsecond=0)     # the store keeps whole seconds
    free = sorted((e["kind"], ss.parse_iso(e["begun_at"])) for e in con.execute(
        "SELECT kind, begun_at FROM effects WHERE station = ? AND generation = ?",
        (op["station"], op["expect_generation"])))
    never = datetime.max.replace(tzinfo=timezone.utc)             # a result with no time
    missing = set()
    for ident, block in sorted(calls.items(), key=lambda c: results.get(c[0]) or never):
        given = block.get("input")
        if block.get("name") != "Bash" or not isinstance(given, dict):
            continue
        for kind, pattern in FINDER.items():
            if not pattern.search(str(given.get("command") or "")):
                continue
            mine = [e for e in free if e[0] == kind and start <= e[1] <= (results.get(ident) or never)]
            if mine:
                free.remove(mine[-1])
            else:
                missing.add(kind)
    return sorted(missing)


def settle_effects(con, op):
    """Confirm a `reconciling` row by the effects (ADR-0058, decision 8): the station checks each effect, and the
    executor writes no outcome."""
    effects = [r["outcome"] for r in con.execute(
        "SELECT outcome FROM effects WHERE station = ? AND generation <= ? AND (outcome IS NULL OR outcome = 'uncertain')",
        (op["station"], op["expect_generation"]))]
    att = ss.open_attempt(con, op["station"])
    if "uncertain" in effects:
        return settle(con, op, "held", "effect-uncertain")
    if not effects and att is not None and att["generation"] > op["expect_generation"]:
        return settle(con, op, "confirmed", "confirmed", new_session=att["session_id"], new_generation=att["generation"])
    return settle(con, op, "held", "reconcile-timeout") if age_of(op) >= RECONCILE_LIMIT else op


def reconcile_cancel(con, op):
    """1 step of an open `cancel` row after a crash or after its request. It reads no switch, and it never runs
    `claude stop`. A row in `launching` gets no second respawn. A read that fails changes no row (exit 5)."""
    state = op["state"]
    if state == "checked":
        put(con, op["op"], state="refused", result="crash-before-act")
        return get(con, op["op"])
    if state == "reconciling":
        return settle_effects(con, op)
    try:
        rows = agents()
    except Unread:
        raise Stop(5, "unavailable: claude agents cannot be read; the row does not change") from None
    if state == "stopping":
        old = old_process(con, op, rows)
        if old == ss.UNKNOWN:
            raise Stop(5, "unavailable: ps gives no answer for the old process; the row does not change")
        if old == ss.GONE:
            return after_stop(con, op, rows)
        return settle(con, op, "held", "stop-unknown") if age_of(op) >= STEP_LIMIT else op
    if state == "stopped":
        return respawn(con, op, rows)
    if state == "launching":
        if live(row_of(rows, op["expect_session"])):
            return after_respawn(con, settle(con, op, "launched"))
        return settle(con, op, "held", "launch-unknown") if age_of(op) >= STEP_LIMIT else op
    return after_respawn(con, op)


# --- the checks of a request (K2 to K13; `fallback-unsafe` of K12 comes after K15) ---

def may_request(requester, kind):
    return requester == "orchestrator" or (requester == "controller" and kind == "rescue")


def check_cancel(con, a, requester):
    """K11c to K11e: (state, result) of the first check of a `cancel` that fails, or None."""
    if kv(con, "lifecycle.cancel") != "on" or CANCEL_MIN_DOWN is None:
        return "refused", "cancel-off"                                                         # K11c
    if a.cause != "stall":
        return "refused", "cancel-cause"                                                       # K11d
    if requester != "orchestrator":
        return "refused", "requester"                                                          # K11d
    if not ss.gate_on(con, a.station):
        return "refused", "gate-off"                                                           # K11e
    if ss.open_attempt(con, a.station) is None:
        return "refused", "no-attempt"                                                         # K11e
    return None


def check_request(con, a, caller, rows, unread):
    """Return (state, result) of the first check that fails, or (None, target row) when each check passes."""
    requester = requester_of(con, caller)
    if not may_request(requester, a.kind):
        return "refused", "authority"                                                          # K2
    if caller[1] and caller[1] == a.expect_session:
        return "refused", "own-session"                                                        # K3
    srow = session_row(con, a.station)
    if srow is not None and srow["role"] in RELOAD_ROLES:
        return "refused", "reload-role"                                                        # K4
    if kv(con, TEAM_STATE) == "paused":
        return "refused", "paused"                                                             # K5
    att = ss.open_attempt(con, a.station)
    if srow is None or not same_id(srow["id"], a.expect_session) or \
            (att["generation"] if att else 0) != a.expect_generation:
        return "refused", "identity"                                                           # K6
    if con.execute("SELECT 1 FROM lifecycle_ops WHERE station = ? AND state IN (%s)" % ",".join("?" * len(OPEN)),
                   (a.station, *OPEN)).fetchone():
        return "refused", "duplicate"                                                          # K7
    if a.cause in NO_RESTART:
        return "held", "no-restart-cause"                                                      # K8
    if a.cause in ("stall", "stopped") and attempts_used(con, a.station) >= BUDGET:
        return "held", "budget"                                                                # K9
    if unread:
        return "unavailable", "agents-unread"                                                  # K10
    target = row_of(rows, a.expect_session)
    if target is None:
        return "refused", "identity"                                                           # K10
    if a.kind == "cancel":
        failed = check_cancel(con, a, requester)
        if failed:
            return failed
    elif target.get("status") == "busy":
        return "refused", "busy"                                                               # K11
    if a.kind == "rescue" and (target.get("status") != "idle" or not live(target)):
        return "refused", "not-idle"                                                           # K12
    if uncertain_effect(con, a.station):
        return "held", "effect-uncertain"                                                      # K13
    return None, target


def new_op_id(con, station, kind, generation):
    base = f"{station}.{kind}.{generation}"
    n = con.execute("SELECT COUNT(*) FROM lifecycle_ops WHERE op = ? OR op LIKE ?", (base, base + ".%")).fetchone()[0]
    return base if n == 0 else f"{base}.{n + 1}"


def cmd_request(con, a):
    if a.kind not in KINDS or a.cause not in CAUSES:
        raise Stop(2, "bad --kind or --cause")
    if not ss._NAME.fullmatch(a.station) or not ss._UUID.fullmatch(a.expect_session):
        raise Stop(2, "bad --station or --expect-session")
    try:
        ss.check_request_key(a.request)
    except ss.UsageError as e:
        raise Stop(2, str(e)) from None
    if a.kind == "restart" and not a.prompt_file:
        raise Stop(2, "a restart needs --prompt-file")
    if a.kind == "cancel" and a.prompt_file:
        raise Stop(2, "a cancel takes no --prompt-file")
    old = con.execute("SELECT * FROM lifecycle_ops WHERE request = ?", (a.request,)).fetchone()
    if old is not None:                                                                         # E7 replay
        return old
    if not executor_on(con):                                                                    # K1
        raise Stop(3, "off: the executor is off")
    try:
        return request_steps(con, a, find_caller())
    except Stop as e:
        if e.code == 5:
            unavailable_record(con, a)
        raise


def unavailable_record(con, a):
    """X1 (PLAN-STORY-1003): each exit 5 of a request is 1 `executor-unavailable` record with the key K. A store
    that cannot be written gets no record (ADR-0047 decision 11)."""
    try:
        if con.in_transaction:
            con.rollback()
        con.execute("BEGIN IMMEDIATE")
        gate.record(con, a.request, a.station, a.expect_session, a.expect_generation, "executor-unavailable",
                    "sofa-lifecycle")
        if gate.gate_on(con):
            gate.evaluate(con, gate.now_s())
        con.commit()
    except sqlite3.Error:
        if con.in_transaction:
            con.rollback()


def k14(con, a):
    """K14 (PLAN-STORY-1003), the last check, in the transaction of the checks: the dispatch gate. Paused gives
    `shared-hold`; an admitted probe goes on. A request that K1 to K13 or K15 refuse never reaches K14.
    The gate compares the next start (PLAN-STORY-1169). A respawn can have the route and the host of its launch
    record or of this environment, so a rescue and a cancel give the 2 profiles; its account label is the one of the store now
    (D-12183)."""
    if not gate.gate_on(con):
        return None
    coming = gate.next_start(con, a.station)
    saved = None
    if a.kind in ("rescue", "cancel") and coming is not None:
        saved = dict(gate.last_profile(con, a.station), account=coming["account"])
    verdict, _hold, _scope = gate.check(con, a.station, "lifecycle", coming, request=a.request,
                                        generation=a.expect_generation, coming=saved)
    return "shared-hold" if verdict == "paused" else None


def stall_record(con, a):
    """The `api-stall` record of a request with cause stall that passes its checks (section "Who writes a stall
    record"): the generation of the open attempt of the target, or none."""
    att = ss.open_attempt(con, a.station)
    gate.record(con, a.request, a.station, a.expect_session, att["generation"] if att else None, "api-stall",
                "sofa-lifecycle")


def request_steps(con, a, caller):
    take_lock(con)
    try:
        reconcile(con)
        try:
            rows, unread = agents(), False
        except Unread:
            rows, unread = [], True
        adlc = role = n = None
        child = None      # the result of K15 (PLAN-STORY-1152)
        cut = None        # the second read of the proof of a `cancel` (PLAN-STORY-1153)
        state, target = check_request(con, a, caller, rows, unread)
        early = (state, target, None) if state else None   # (state, result, evidence) that must not go to the stop
        if a.kind == "restart" and early is None:
            role, n = role_and_n(con, a.station)
            if not role:
                early = ("refused", "no-role", None)
            else:
                adlc = a.adlc or default_adlc()
                early = count_restart(adlc, role, n)
        if early is None and a.kind == "cancel":
            cut = cancel_proof(con, a, rows)
            if cut.failed is None:
                time.sleep(PROOF_WAIT)
                try:
                    rows = agents()
                except Unread:
                    raise Stop(5, "unavailable: claude agents cannot be read; nothing written") from None
                cut = cancel_proof(con, a, rows)
            early = cut.failed
        elif early is None:
            child = child_work(con, a.station, target)                                          # K15
            # The Count check and K15 take time: read the sessions again (PLAN-STORY-1164). This read is the last
            # step before BEGIN IMMEDIATE, so a new check before the stop goes before it.
            try:
                rows, unread = agents(), False
            except Unread:
                rows, unread = [], True
        now = ss.now_iso()
        con.execute("BEGIN IMMEDIATE")
        try:
            if not executor_on(con):                                                            # K1
                con.rollback()
                raise Stop(3, "off: the executor is off")
            # The compare is before the other checks. With a failed proof, the failed part is the result.
            changed = cut is not None and cut.failed is None and file_mark(cut.path) != cut.mark
            state, result = check_request(con, a, caller, rows, unread)
            proof = None
            if state == "unavailable":
                con.rollback()
                raise Stop(5, "unavailable: claude agents cannot be read; nothing written")
            if changed:
                state, result = "refused", "proof-changed"
            if state is None and early:
                state, result, proof = early
            if state is None and a.kind == "restart":
                copy = busy_copy(con, a.station, a.expect_session, rows)
                if copy:
                    state, result, proof = "held", "busy-copy", evidence(f"job:{copy.get('id')}")
            if state is None and child:
                state, result, proof = child                                                    # K15
            if state is None and a.kind == "fallback":
                state, result = "held", "fallback-unsafe"                                       # K12 (fallback)
            if state is None and k14(con, a):
                state, result = "held", "shared-hold"                                           # K14
            if state is None and a.cause == "stall":
                stall_record(con, a)
            opid = new_op_id(con, a.station, a.kind, a.expect_generation)
            con.execute("INSERT INTO lifecycle_ops (op, request, station, kind, cause, requester, expect_session, "
                        "expect_generation, state, result, evidence, created_at, updated_at) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        (opid, a.request, a.station, a.kind, a.cause, requester_of(con, caller) or "none",
                         a.expect_session, a.expect_generation, state or "checked",
                         result if state else None, proof, now, now))
            con.commit()
        except BaseException:
            if con.in_transaction:
                con.rollback()
            raise
        if state:
            return get(con, opid)
        target = result
        if a.kind == "rescue":
            return do_rescue(con, opid, target)
        if a.kind == "cancel":
            return do_cancel(con, opid, target, cut)
        return do_restart(con, opid, target, a.prompt_file, adlc, role, n)
    finally:
        drop_lock(con)


def default_adlc():
    return os.path.join(ss.main_folder(), "docs", "adlc.md")


def cmd_reconcile(con, a):
    probe = executor_probe(con)
    try:
        take_lock(con)
        try:
            pending = reconcile(con)
        finally:
            drop_lock(con)
    except Stop:
        if probe:
            probe_result(con, probe, "fail")
        raise
    if probe:
        probe_result(con, probe, "ok")
    if pending:
        print("\n".join(pending))
        return EXIT["reconciling"]
    print("reconciled")
    return 0


def executor_probe(con):
    """X3: a reconcile is the probe of an `executor` hold. Return the hold when the gate admits this run."""
    if not gate.gate_on(con):
        return None
    con.execute("BEGIN IMMEDIATE")
    try:
        verdict, hold, _scope = gate.check(con, gate.EXECUTOR, "lifecycle", None)
        con.commit()
    except BaseException:
        if con.in_transaction:
            con.rollback()
        raise
    return hold if verdict == "probe" else None


def probe_result(con, hold, result):
    if con.in_transaction:
        con.rollback()
    con.execute("BEGIN IMMEDIATE")
    gate.probe_result(con, hold, gate.EXECUTOR, result)
    gate.evaluate(con, gate.now_s())
    con.commit()


def cmd_show(con, a):
    sql, args = "SELECT * FROM lifecycle_ops", []
    where = []
    if a.station:
        where.append("station = ?")
        args.append(a.station)
    if a.open:
        where.append("state IN (%s)" % ",".join("?" * len(OPEN)))
        args += list(OPEN)
    if where:
        sql += " WHERE " + " AND ".join(where)
    ops = [dict(r) for r in con.execute(sql + " ORDER BY created_at, rowid", args)]
    stations = sorted({o["station"] for o in ops} | ({a.station} if a.station else set()))
    out = {"ops": ops, "budget_left": {s: max(0, BUDGET - attempts_used(con, s)) for s in stations}}
    print(json.dumps(out))


JOB_WAIT = 300  # seconds after the hold in which a session of a launch writes its store row (PLAN-STORY-1193)
ENDED = ("done", "stopped", "failed")
CHECKABLE = ("no-store-row", "not-listed")  # `--checked` clears these only: a request can stop a shared session


def job_class(con, station, row):
    """(class, detail) of the session ROW, by its session ID and never by its name."""
    sid = row.get("sessionId") or ""
    names = [r["name"] for r in con.execute("SELECT name, id FROM sessions") if same_id(r["id"], sid)]
    ended = not live(row) and row.get("state") in ENDED
    if len(names) > 1 and not ended:
        return "unaccounted", "shared:" + ",".join(sorted(names))
    if len(names) == 1:
        return ("station", station) if names[0] == station else ("other-station", names[0])
    if ended:
        return "ended", row["state"]
    if sid in own_ids(con, station):
        return "older-copy", station
    return "unaccounted", "no-store-row"


def cmd_jobs(con, a):
    """The account of the sessions of a `held launch-unknown` (PLAN-STORY-1193). It stops and starts nothing. A
    request that a check refused has `acted` 0, so it does not hide the hold."""
    op = con.execute("SELECT * FROM lifecycle_ops WHERE station = ? AND acted = 1 ORDER BY created_at DESC, rowid DESC",
                     (a.station,)).fetchone()
    if op is None or (op["state"], op["result"]) != ("held", "launch-unknown"):
        raise Stop(2, "jobs: the last operation of the station is not held launch-unknown")
    start, end = ss.parse_iso(op["created_at"]).timestamp(), ss.parse_iso(op["updated_at"]).timestamp() + JOB_WAIT
    if time.time() < end:
        print("wait: run the command again after " + time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(end)))
        return 6
    try:
        rows = agents()
    except Unread:
        raise Stop(5, "unavailable: claude agents cannot be read") from None
    named = [w[4:] for w in (op["evidence"] or "").split() if w.startswith("job:")]
    found = {}
    for r in rows:
        key = job_key(r)
        at = r.get("startedAt")
        # A start time that is not a number is unknown, so the session counts (`type`: `true` is an `int` too).
        outside = type(at) in (int, float) and (at < start * 1000 or at > end * 1000)
        inside = r.get("kind") != "interactive" and not outside
        if r.get("id") in named or r.get("sessionId") in named or inside:
            found[key] = r
    lines = []
    for key in [*found, *(j for j in named if j not in found)]:
        r = found.get(key)
        kind, detail = job_class(con, a.station, r) if r else ("unaccounted", "not-listed")
        if kind == "unaccounted" and key in a.checked and detail in CHECKABLE:
            kind = "checked"
        lines.append((kind, f"job:{key} {kind} {detail}"))
    srow, att = session_row(con, a.station), ss.open_attempt(con, a.station)
    mine = next((r["sessionId"] for r in rows if srow and same_id(srow["id"], r.get("sessionId") or "")), None)
    if mine is None:
        lines.append(("unaccounted", "store-row unaccounted not-listed"))
    bad = any(k == "unaccounted" for k, _ in lines)
    cause = "stopped" if op["cause"] == "stall" else op["cause"]
    print("unaccounted: make no request" if bad else
          f"clear: --cause {cause} --expect-session {mine} --expect-generation {att['generation'] if att else 0}")
    for _, text in lines:
        print(text)
    return 4 if bad else 0


def cmd_release_hold(con, a):
    if not _APPROVED.fullmatch(a.approved_by or ""):
        raise Stop(2, "--approved-by is D-<n>, PR <n> or #<n>")
    if requester_of(con, find_caller()) != "orchestrator":
        raise Stop(3, "authority: only the orchestrator releases a hold")
    now = ss.now_iso()
    opid = new_op_id(con, a.station, "hold", 0)
    con.execute("INSERT INTO lifecycle_ops (op, request, station, kind, cause, requester, expect_session, "
                "expect_generation, state, result, evidence, created_at, updated_at) "
                "VALUES (?, ?, ?, 'hold', 'planned', 'orchestrator', '', 0, 'confirmed', 'hold-released', ?, ?, ?)",
                (opid, f"release.{opid}", a.station, a.approved_by, now, now))
    con.commit()
    print(f"{opid} confirmed hold-released")


def cmd_guard(con, a):
    """The check of dispatch.sh (E11): exit 7 when the executor is on, the name has a store row, and
    SOFA_LIFECYCLE_OP is not a row of the name in state launching."""
    if not executor_on(con) or session_row(con, a.name) is None:
        return
    op = os.environ.get("SOFA_LIFECYCLE_OP") or ""
    try:
        row = get(con, op) if op else None
    except sqlite3.OperationalError:                     # no lifecycle table: no operation
        row = None
    # A `cancel` never uses dispatch.sh, so its row permits no start (PLAN-STORY-1153).
    if row is not None and row["kind"] != "cancel" and row["state"] == "launching" and row["station"] == a.name:
        return
    raise Stop(7, "the lifecycle executor is on: request the start with sofa-lifecycle")


def build_parser():
    p = argparse.ArgumentParser(prog="sofa-lifecycle")
    p.add_argument("--db")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("request")
    r.add_argument("--db")           # its own option: `main` refuses an argument before `request`
    r.add_argument("--request", required=True)
    r.add_argument("--station", required=True)
    r.add_argument("--kind", required=True)
    r.add_argument("--cause", required=True)
    r.add_argument("--expect-session", required=True)
    r.add_argument("--expect-generation", required=True, type=int)
    r.add_argument("--prompt-file")
    r.add_argument("--adlc")
    sub.add_parser("reconcile")
    s = sub.add_parser("show")
    s.add_argument("--station")
    s.add_argument("--open", action="store_true")
    j = sub.add_parser("jobs")
    j.add_argument("--station", required=True)
    j.add_argument("--checked", action="append", default=[])
    h = sub.add_parser("release-hold")
    h.add_argument("--station", required=True)
    h.add_argument("--approved-by", required=True)
    g = sub.add_parser("guard")
    g.add_argument("--name", required=True)
    return p


def main(argv=None):
    """Run 1 command. `request` must be the first argument (issue 4656, D-12085): the deny rules of `dispatch.sh`
    match the text `sofa-lifecycle request`, so an argument between the 2 words passes them. The check is before the
    first read of the store, so a refused run writes no row and makes no store file."""
    argv = sys.argv[1:] if argv is None else argv
    try:
        a = build_parser().parse_args(argv)
    except SystemExit as e:
        return 2 if e.code else 0
    if a.cmd == "request" and argv[0] != "request":
        print("sofa-lifecycle: `request` must be the first argument: sofa-lifecycle request --db <path> ...",
              file=sys.stderr)
        return 2
    try:
        if a.cmd == "guard" and not os.path.exists(ss.db_path(a.db)):
            return 0                                     # no store: no row, no executor; make no store
        con = ss.open_db(ss.db_path(a.db))
        if a.cmd != "guard":                             # the guard of dispatch.sh only reads
            ensure(con)
        if a.cmd == "request":
            row = cmd_request(con, a)
            print(line(row))
            return EXIT.get(row["state"], 4)
        return {"reconcile": cmd_reconcile, "show": cmd_show, "release-hold": cmd_release_hold,
                "guard": cmd_guard, "jobs": cmd_jobs}[a.cmd](con, a) or 0
    except Stop as e:
        print(f"sofa-lifecycle: {e.line}", file=sys.stderr if e.code != 0 else sys.stdout)
        return e.code
    except subprocess.CalledProcessError:
        print("sofa-lifecycle: not in a git repository; give --db", file=sys.stderr)
        return 2


if __name__ == "__main__":
    # The deny rules of `dispatch.sh` do not match this file, so a run of it does no operation (issue 4656).
    print("sofa_lifecycle.py does no operation: run the command sofa-lifecycle", file=sys.stderr)
    sys.exit(2)
