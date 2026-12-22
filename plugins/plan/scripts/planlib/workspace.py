"""Explicit local workspace binding and serialized Beads record changes."""
from __future__ import annotations

import copy
import fcntl
import hashlib
import json
import math
import os
import re
import shutil
import stat
import tempfile
import threading
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from itertools import combinations
from pathlib import Path
from statistics import median

from . import PlanError
from . import model
from .beads import (FSCK_SHARE, MOVE_JOURNAL_FILE, Beads, BeadsError, CheckTimeout, has_journal, has_marker, journal_paths,
                    write_marker)
from .proc import (DATA_REF, CommandTimeout, atomic_json, capture, dolt_url, folder_of, git_environment, private_folder,
                   scrub, scrub_url)

UNSHARE = ("this workspace is from Plan shared mode, which Plan 0.3.0 removed; "
           "run `plan.py unshare --workspace PROFILE` one time")
# Files that shared mode left in the Beads directory.
LEFTOVERS = ("plan-shared-attempt.json", "plan-shared-baseline.json")
_PROFILE = {"schema_version", "workspace_id", "control_id", "beads_dir", "source_root"}
_REMOTE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*")
# The commands that change content. An automatic backup push follows only these.
# Claim, heartbeat, release, and expire change only the claim, so no push follows them.
CONTENT_OPERATIONS = frozenset({"new", "set", "body", "link", "unlink", "accept-drift", "assign", "status", "recover",
                                "migrate", "github-configure", "github-apply", "jira-apply"})
# The commands whose store writes make 1 Dolt commit at the end of the lock, not 1 commit for each write (PLAN-STORY-674).
DEFERRED_COMMIT_OPERATIONS = frozenset({"github-apply", "jira-apply"})
PART_COMMIT_MESSAGE = "Plan github apply"
JIRA_COMMIT_MESSAGE = "Plan jira apply"  # the commit of each store hold of `jira apply` (PLAN-FEATURE-99)
# The staging folder and the staging socket of `server move` (PLAN-STORY-855). Each is a direct child of the Beads
# directory.
MOVE_FOLDER = "plan-move"
MOVE_SOCKET = "plan-move.sock"
# The journal of `restore` (PLAN-STORY-856), and the names that its rollback keeps.
NO_TRACKED_BEADS = ("the source root has no tracked Beads directory;"
                    " clone the source repository that tracks .beads")
RESTORE_JOURNAL = "plan-restore.json"
# plan-lock: the waits record (PLAN-STORY-867).
RESTORE_KEEP = frozenset({"plan.lock", "plan-lock", "plan-holder.json", RESTORE_JOURNAL})


def _copy_file(source: Path, target: Path) -> None:
    """Copy 1 file byte for byte, atomically."""
    data = source.read_bytes()
    descriptor, temporary = tempfile.mkstemp(prefix=".plan-copy-", dir=target.parent)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temporary, source.stat().st_mode & 0o777)
        os.replace(temporary, target)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise


def backup_timeout() -> float:
    """Give the time limit of one backup push in seconds: PLAN_BACKUP_TIMEOUT, default 45 (below the 240-second wait for the store lock)."""
    try:
        value = float(os.environ.get("PLAN_BACKUP_TIMEOUT", ""))
    except ValueError:
        return 45.0
    return value if 0 < value <= 3600 else 45.0


def backup_retry() -> float:
    """Give the pause of the automatic push after a failed push in seconds: PLAN_BACKUP_RETRY, default 60.

    A remote that does not answer holds the store lock for the full push limit. Without the pause, each
    write of each session waits for that limit, and the sessions behind it stop with `workspace is busy`.
    """
    try:
        value = float(os.environ.get("PLAN_BACKUP_RETRY", ""))
    except ValueError:
        return 60.0
    return value if 0 <= value <= 3600 else 60.0


MAX_TIMEOUT_DEFAULT = 180.0  # PLAN-STORY-1288, D-12964: the largest limit of an automatic push


def backup_max_timeout() -> float:
    """Give the largest limit of an automatic push in the server form: PLAN_BACKUP_MAX_TIMEOUT, from PLAN_BACKUP_TIMEOUT
    to 3600, default 180. Each other value gives max(180, PLAN_BACKUP_TIMEOUT) (PLAN-STORY-960, D-12964)."""
    base = backup_timeout()
    try:
        value = float(os.environ.get("PLAN_BACKUP_MAX_TIMEOUT", ""))
    except ValueError:
        return max(MAX_TIMEOUT_DEFAULT, base)
    return value if base <= value <= 3600 else max(MAX_TIMEOUT_DEFAULT, base)


MISSED_WARN = 3  # PLAN-STORY-960: with this many missed pushes in a row, a status read and a write give a warning


def missed_warning(missed, last_push_at) -> str | None:
    """The warning of PLAN-STORY-960 row 10 when `missed` is MISSED_WARN or more, else None. No path, no address."""
    if not isinstance(missed, int) or isinstance(missed, bool) or missed < MISSED_WARN:
        return None
    return (f"{missed} backup pushes in a row sent no data; the last good push: {last_push_at or 'none'}; "
            "run backup --timeout SECONDS (with SOFA_PLAN_TIMEOUT above it)")


CHECK_LINES = 10  # PLAN-STORY-1183: the number of push log lines that `integrity` reads
CHECK_WARN = 0.6  # a median push above this part of the largest automatic limit gives a warning


BASE_PUSHES = 5  # PLAN-STORY-1288, D-12963: the base of the push limit is 2 times the longest of the last good pushes
GROWTH_DAYS = 7  # the days of the push log that give the growth of the push time
GROWTH_PUSHES = 5  # a window of 24 hours with fewer good pushes gives no value
SMALLER_STORE = 0.75  # a store below this part of its largest size became smaller, so the lines before it do not count
DAYS_WARN = 7  # a warning comes when at most this number of days is left
DAY_SECONDS = 86400
# The step of a person when the check gets near the largest limit, or stops at it (D-12967). No path, no address.
LIMIT_STEP = ("; first set PLAN_BACKUP_MAX_TIMEOUT to a larger number of seconds in each session that writes, with "
              "SOFA_PLAN_TIMEOUT at least 120 seconds above it; when that is not sufficient, make the store smaller with "
              "the compact command, in a pause of all Plan commands")


def push_growth(rows: list[dict], now: float, maximum: float) -> tuple[float | None, float | None]:
    """The growth of the push time in seconds for each day, and the days that are left before a push takes FSCK_SHARE of
    `maximum` (PLAN-STORY-1288). `rows`: lines of the push log, of both forms and in each order, so this function filters
    and sorts them itself. None when the lines do not give the value."""
    good = sorted((row for row in rows if row["form"] == "server" and row["outcome"] == "pushed"
                   and 0 <= now - row["at"] < GROWTH_DAYS * DAY_SECONDS), key=lambda row: row["at"])
    start, largest = 0, 0
    for index, row in enumerate(good):
        size = row["store_bytes"]
        if size is None:
            continue
        if size < SMALLER_STORE * largest:
            start, largest = index, size
        largest = max(largest, size)
    windows: dict[int, list[float]] = {}  # the times of each window of 24 hours, by its age in days
    for row in good[start:]:
        windows.setdefault(int((now - row["at"]) // DAY_SECONDS), []).append(row["took"])
    # The 90th percentile of each window.
    levels = {age: sorted(took)[min(len(took) - 1, 9 * len(took) // 10)] for age, took in windows.items()
              if len(took) >= GROWTH_PUSHES}
    slopes = [(levels[new] - levels[old]) / (old - new) for new, old in combinations(sorted(levels), 2)]
    if not slopes:
        return None, None
    growth = median(slopes)
    if growth <= 0:
        return round(growth, 1), None
    left = (FSCK_SHARE * maximum - levels[min(levels)]) / growth
    return round(growth, 1), round(max(left, 0.0), 1)


def integrity_warning(integrity) -> str | None:
    """The warning when a push gets near the largest automatic limit, or the integrity check stopped 1 of the last pushes
    at that limit: each true cause, then the step (PLAN-STORY-1288). Else None. `integrity` is the key of
    `backup_status`."""
    if not integrity:
        return None
    middle, limit, slow = integrity["median_seconds"], integrity["limit_seconds"], integrity["slow_checks"]
    days = integrity["days_left"]
    causes = []
    if days is not None and days <= DAYS_WARN:
        level = f"{FSCK_SHARE * 100:g} % of its largest limit"
        if days == 0:
            causes.append(f"the backup push has reached {level}")
        else:
            causes.append(f"the backup push reaches {level} in about {days:g} days")
    if middle is not None and middle > CHECK_WARN * limit:
        causes.append(f"a usual push needs {middle:g} of at most {limit:g} seconds")
    if slow:
        causes.append(f"{slow} of the last {CHECK_LINES} pushes stopped in the integrity check at the largest limit")
    return "; ".join(causes) + LIMIT_STEP if causes else None


COMPACT_JOURNAL = "plan-compact.json"  # the journal of `compact` (PLAN-STORY-1191)
COMPACT_JOIN_SECONDS = 240.0  # the hold limit part of `compact` for the copy and the join (PLAN-STORY-1259)
COMPACT_OPEN = ("a compact run is not complete: the store is joined and the backup has the old data, so each normal "
                "push fails; it continues only with a new TASK of the orchestrator for the operator station")
LOCK_MARGIN = 20.0  # the lock budget of a content write is this much below the lock wait of another session
READ_RETRY_PAUSE = 0.2  # the pause between 2 tries of a read with no lock (PLAN-STORY-851)
READ_RETRY_DEFAULT = 5.0
# PLAN-STORY-982: + preview. PLAN-FEATURE-99: + the Jira commands that only read the store.
READ_COMMANDS = frozenset({"list", "show", "history", "ready", "check", "github-preview", "jira-preview", "jira-candidates",
                           "jira-find"})
MIN_PUSH_SECONDS = 10.0  # an automatic push with less time left in the lock budget is skipped
MAX_PAUSE = 3600.0  # the longest pause after failed pushes in a row
MAX_DOUBLINGS = 12  # the pause stops doubling here: 60 s * 2 ** 12 is above MAX_PAUSE, and `2 **` of a huge count would raise
MAX_FAILURES = 64  # the count of failed pushes in a row stops here, so a state file with a huge value stays safe (issue 3010)
SKIP_PREFIX = "push skipped: "  # the error of a skipped push starts with this; plan.py reads it to word its warning
# 5 polls of the lock wait of another session (0.05 seconds each): a session that waits for the store lock gets it before
# the push at the end of a `github apply` round (PLAN-STORY-752).
YIELD_SECONDS = 0.25
# The longest wait of the push at the end of a `github apply` round for the store lock. A short command holds the lock for
# 3 to 5 seconds, and a long wait makes the last call of the round too long (PLAN-STORY-752).
ROUND_WAIT_SECONDS = 10.0
# PLAN-STORY-853: in the server form, the push runs after the store lock, under its own file lock. The 3 lock files are
# in
# the Beads directory, where the `.gitignore` of `bd init` ignores `*.lock`.
PUSH_LOCK_FILE = "plan-push.lock"
STATE_LOCK_FILE = "plan-state.lock"
STATE_LOCK_SECONDS = 10.0  # the longest wait for the lock of the backup state file
PUSH_BUSY = "another backup push runs; it or a later push sends the data"
BACKUP_BUSY = "another backup push runs; nothing was pushed; try again"
RESTART_BUSY = "a backup push runs; the store server was not restarted; try again"
STOP_BUSY = "a backup push runs; the store server was not stopped; try again"
PART_SKIP = ("a github apply part that does not complete the publication makes no push; the part that completes it, "
             "or a later content write, sends the data")
PART_PUSH_AGE = 1800  # a part pushes when the last good push is older (PLAN-STORY-759, D-9662, D-11268)
PUSH_KINDS = ("write", "round", "part", "manual")
JIRA_PART_SKIP = ("a jira apply hold that does not complete the call makes no push; the hold that completes it, "
                  "or the next content write, pushes this data")


# PLAN-STORY-960 row 9: a good push resets the count of missed pushes, the growth of the limit, and the record of the try.
GOOD_PUSH = {"missed": 0, "limit_failures": None, "push_try": None}


class StoreBusy(PlanError):
    """The store lock stayed held by another process for the full wait.

    `tail` is the holder part of a busy refusal of `store_lock` (PLAN-STORY-1019), else None."""

    def __init__(self, message: str, tail: str | None = None):
        super().__init__(message)
        self.tail = tail


HIDDEN_KEYS = ("failed_at", "failures", "generation", "limit_failures", "push_try")


class PushBusy(PlanError):
    """The push lock stayed held by another process for the full wait (PLAN-STORY-853)."""


def _lock_file(path: Path) -> int:
    """Open 1 lock file of the Beads directory: no symbolic link, mode 0o600."""
    if not path.parent.is_dir():
        raise PlanError("selected Beads directory does not exist; initialize it explicitly first")
    if path.is_symlink():
        raise PlanError("workspace lock cannot be a symbolic link")
    return os.open(path, os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0), 0o600)


def _take(descriptor: int, timeout: float) -> bool:
    """Take the lock of the descriptor in `timeout` seconds, with a poll each 0.05 seconds. 0 makes 1 try."""
    started = time.monotonic()
    while True:
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return True
        except BlockingIOError:
            if time.monotonic() - started >= timeout:
                return False
            time.sleep(0.05)


class PushLock:
    """The held push lock. `release` frees it 1 time; a second call does nothing."""

    def __init__(self, descriptor: int):
        self.descriptor: int | None = descriptor

    @property
    def held(self) -> bool:
        return self.descriptor is not None

    def release(self) -> None:
        if self.descriptor is None:
            return
        descriptor, self.descriptor = self.descriptor, None
        # Unlock first: it frees the lock for each process that holds the descriptor (a bd child that still runs).
        try:
            fcntl.flock(descriptor, fcntl.LOCK_UN)
        finally:
            os.close(descriptor)

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        self.release()


def push_lock(beads_dir: Path, timeout: float) -> PushLock:
    """Take `<beads>/plan-push.lock` in `timeout` seconds (0: 1 try), or raise PushBusy. Only its holder pushes in the
    server form (PLAN-STORY-853). It has no holder record."""
    descriptor = _lock_file(beads_dir.resolve() / PUSH_LOCK_FILE)
    try:
        if not _take(descriptor, max(timeout, 0.0)):
            raise PushBusy("another backup push runs")
    except BaseException:
        os.close(descriptor)
        raise
    return PushLock(descriptor)


def read_compact_journal(beads_dir: Path) -> dict | None:
    """The journal of `compact`, or None when no run is open (the usual case: 1 stat)."""
    path = beads_dir / COMPACT_JOURNAL
    if path.is_symlink():
        raise PlanError("the journal " + COMPACT_JOURNAL + " is a symbolic link")
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise PlanError("the journal " + COMPACT_JOURNAL + " cannot be read") from None
    if not isinstance(data, dict):
        raise PlanError("the journal " + COMPACT_JOURNAL + " cannot be read")
    return data


GITHUB_LOCK_FILE = "plan-github.lock"  # 1 publisher at a time: `github apply` and `github configure` (PLAN-STORY-985)
GITHUB_BUSY = "another github apply or github configure runs on this workspace; try again after it ends."


@contextmanager
def github_lock(beads_dir: Path):
    """Take `<beads>/plan-github.lock` with 1 try for the full time of `github apply` or `github configure`, or raise
    StoreBusy with the text of BUSY_START (`sofa-publish` maps it to `busy`). The lock order: plan-github.lock, then
    plan-push.lock, then plan.lock; a holder of plan.lock never waits for this lock (PLAN-STORY-985, D-11164)."""
    descriptor = _lock_file(beads_dir.resolve() / GITHUB_LOCK_FILE)
    try:
        if not _take(descriptor, 0.0):
            raise StoreBusy(f"{BUSY_START} {GITHUB_BUSY}")
    except BaseException:
        os.close(descriptor)
        raise
    try:
        yield
    finally:
        fcntl.flock(descriptor, fcntl.LOCK_UN)
        os.close(descriptor)


JIRA_LOCK_FILE = "plan-jira.lock"  # 1 Jira publisher at a time: `jira apply` (PLAN-FEATURE-99, spec section 6)
JIRA_BUSY = "another jira apply runs on this workspace; try again after it ends."


@contextmanager
def jira_lock(beads_dir: Path):
    """Take `<beads>/plan-jira.lock` with 1 try for the full time of `jira apply`, or raise StoreBusy with the text of
    BUSY_START. The holder takes the store lock only for its short store holds."""
    descriptor = _lock_file(beads_dir.resolve() / JIRA_LOCK_FILE)
    try:
        if not _take(descriptor, 0.0):
            raise StoreBusy(f"{BUSY_START} {JIRA_BUSY}")
    except BaseException:
        os.close(descriptor)
        raise
    try:
        yield
    finally:
        fcntl.flock(descriptor, fcntl.LOCK_UN)
        os.close(descriptor)


def pause_after(failures: int) -> float:
    """The pause after `failures` failed pushes in a row: doubles from PLAN_BACKUP_RETRY, up to MAX_PAUSE (D-9251)."""
    if failures <= 0:
        return 0.0
    # The exponent is capped: `2 **` of 1024 or more makes a float that raises OverflowError (issue 3010).
    return min(backup_retry() * 2 ** min(failures - 1, MAX_DOUBLINGS), MAX_PAUSE)


def whole_seconds(value: float) -> str:
    """A time limit as whole seconds for the cause of a push, so the text has no 4 decimals."""
    return str(max(round(value), 1))


def lock_budget() -> float:
    """The longest time that a content write and its automatic push hold the store lock (PLAN-STORY-675, D-9251)."""
    return max(lock_timeout() - LOCK_MARGIN, 0.0)


def one_line(error: BaseException | str) -> str:
    text = " ".join(scrub(str(error)).split())
    # The cut never removes the step of Plan (PLAN-STORY-1288).
    step = LIMIT_STEP if text.endswith(LIMIT_STEP) else ""
    return text.removesuffix(step)[:300] + step


def lock_timeout() -> float:
    """Give the wait for the store lock in seconds: PLAN_LOCK_TIMEOUT, default 240 (PLAN-STORY-805, D-9924).

    One command holds the lock for some seconds on a large store, so the sessions of a team wait in a line.
    A wait of 20 seconds let only about 5 parallel commands pass on a store of 762 records.
    """
    try:
        value = float(os.environ.get("PLAN_LOCK_TIMEOUT", ""))
    except ValueError:
        return 240.0
    return value if 0 < value <= 3600 else 240.0


def read_retry() -> float:
    """Give the time in seconds that a read with no lock tries again: PLAN_READ_RETRY, 0 to 60, default 5.

    0 turns off the read with no lock (PLAN-STORY-851, D-10165)."""
    try:
        value = float(os.environ.get("PLAN_READ_RETRY", ""))
    except ValueError:
        return READ_RETRY_DEFAULT
    return value if 0 <= value <= 60 else READ_RETRY_DEFAULT


HOLDER_FILE = "holder.json"  # the holder record of the store lock, in WAITS_FOLDER (PLAN-STORY-854, PLAN-STORY-873)
OLD_HOLDER_FILE = "plan-holder.json"  # the place of the holder record in plan 0.16.2 to 0.17.16 (D-10258)
RETRY_SECONDS = 60  # the retry time of a busy refusal when the holder gives no better time (D-9980)
BUSY_START = "workspace is busy; no operation started. No roadmap item changed."
LATE_START = "workspace is busy after GitHub writes"
BUSY_HINT = "Run lsof on the file plan.lock in the Beads directory to find the process."
WAITS_FOLDER = "plan-lock"  # the record of the lock waits (PLAN-STORY-867, D-10137)
WAITS_FILE = "waits.jsonl"
WAITS_OLD = "waits.jsonl.1"
WAITS_LIMIT = 1024 * 1024
PUSHES_FILE = "pushes.jsonl"  # 1 line for each backup push try (PLAN-STORY-759, D-11271)
PUSHES_OLD = "pushes.jsonl.1"
_wall = time.time  # the clock of the waits record: a test that replaces `time` in a lock does not break it
_COMMAND_WORDS = re.compile(r"[a-z -]{1,32}\Z")
_LOCK_ID = re.compile(r"[0-9a-f]{16}\Z")


def _record_actor(actor: str | None) -> str | None:
    """The actor of the holder record: `human` for a human actor, a named agent, or None (D-9978, D-9979)."""
    if not isinstance(actor, str) or len(actor) > 48 or not model.ACTOR.fullmatch(actor):
        return None
    return "human" if actor.startswith("human:") else actor


def _finite(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _read_holder(path: Path) -> dict | None:
    """Read the holder record. Each problem gives None: a read never replaces the busy refusal (D-9978)."""
    try:
        descriptor = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        try:
            raw = os.read(descriptor, 4097)
        finally:
            os.close(descriptor)
        if len(raw) > 4096:
            return None
        data = json.loads(raw.decode("utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or set(data) != {"command", "actor", "pid", "lock_id", "started", "limit_at"}:
        return None
    command, actor = data["command"], data["actor"]
    good = ((command is None or (isinstance(command, str) and _COMMAND_WORDS.fullmatch(command)))
            and (actor is None or actor == "human" or (isinstance(actor, str) and _record_actor(actor) == actor))
            and type(data["pid"]) is int and data["pid"] > 1
            and isinstance(data["lock_id"], str) and _LOCK_ID.fullmatch(data["lock_id"])
            and _finite(data["started"]) and (data["limit_at"] is None or _finite(data["limit_at"])))
    return data if good else None


def _pid_runs(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    return True


def _clock(value: float) -> str:
    return datetime.fromtimestamp(value, timezone.utc).strftime("%H:%M:%SZ")


def busy_text(count: int, record: dict | None, alive: bool, wait: float, now: float) -> str:
    """The text of the busy refusal (D-9979): the first sentence, the holder, the retry time, and the lsof hint."""
    return f"{BUSY_START} {busy_tail(count, record, alive, wait, now)}"


def late_busy_text(sent: int, tail: str, item: str | None = None) -> str:
    """The busy text of a store hold of `github apply` after GitHub writes of the same call (PLAN-STORY-1019). The item
    form names its own retry, because `github apply --item` takes no fingerprint (PLAN-STORY-1023)."""
    step = f"Run github apply --item {item} again." if item else "Run github apply again with the same fingerprint."
    return f"{LATE_START} ({sent} sent). {step} {tail}"


def busy_tail(count: int, record: dict | None, alive: bool, wait: float, now: float) -> str:
    """The part of the busy refusal after its first sentence: the holder, the retry time, and the lsof hint."""
    retry = now + RETRY_SECONDS
    if record is None:
        holder = "Plan cannot name the holder."
    else:
        words = record["command"] or "a Plan command"
        actor = record["actor"]
        if record["command"] and actor:
            words += " of " + ("a human actor" if actor == "human" else actor)
        started, limit_at = record["started"], record["limit_at"]
        if count >= 2:
            holder = (f"{count} commands held the store in turn during the wait of {round(wait)} s; "
                      f"the last was {words}.")
        elif not alive:
            holder = (f"{words[0].upper()}{words[1:]} took the store at {_clock(started)} and stopped; "
                      "a bd or git process of it still holds the lock.")
        else:
            held = max(round(now - started), 0)
            if limit_at is None:
                state = "no limit"
            elif limit_at > now:
                state = f"limit {_clock(limit_at)}"
                retry = limit_at + 5
            else:
                state = f"past its limit {_clock(limit_at)}"
            holder = f"The store is held by {words} since {_clock(started)} ({held} s; {state})."
    left = max(round(retry - now), 0)
    return f"{holder} Try again after {_clock(retry)} (in {left} s). {BUSY_HINT}"


def _write_holder(path: Path, command: str | None, actor: str | None, limit: float | None) -> bool:
    """Write the holder record. A failed write never fails the command: it removes an old record (D-9978)."""
    started = time.time()
    value = {"command": command, "actor": _record_actor(actor), "pid": os.getpid(), "lock_id": os.urandom(8).hex(),
             "started": started, "limit_at": None if limit is None else started + limit}
    try:
        atomic_json(path, value)
        os.chmod(path, 0o600)
        return True
    except (OSError, PlanError, ValueError):
        try:
            path.unlink(missing_ok=True)
        except OSError:
            pass
        return False


def _wait_line(arrived: float, took: float | None, result: str, command: str | None, actor: str | None,
               seen: set, last: dict | None) -> bytes:
    """1 line of the waits record: no path, no lock id and no limit (D-10137)."""
    words = command if isinstance(command, str) and _COMMAND_WORDS.fullmatch(command) else None
    value = {"arrived": arrived, "took": took, "left": _wall(), "result": result, "command": words,
             "actor": _record_actor(actor), "pid": os.getpid(), "holders": len(seen),
             "last_holder": None if last is None else {"command": last["command"], "actor": last["actor"]}}
    return (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


def _waits_folder(beads_dir: Path) -> Path | None:
    """The folder of the waits record, or None when the path is a symbolic link or not a folder."""
    return folder_of(beads_dir, WAITS_FOLDER)


def _lock_folder(beads_dir: Path) -> Path | None:
    """Make the folder plan-lock and its .gitignore (D-10137, D-10257). None when a check or a write fails."""
    return private_folder(beads_dir, WAITS_FOLDER)


def _append_wait(beads_dir: Path, line: bytes, rotate: bool, name: str = WAITS_FILE, old: str = WAITS_OLD) -> bool:
    """Append 1 line. Only a holder of plan.lock rotates (D-10137). A failed write never fails the command."""
    nofollow = getattr(os, "O_NOFOLLOW", 0)
    try:
        folder = _lock_folder(beads_dir)
        if folder is None:
            return False
        path = folder / name
        if rotate:
            try:
                if os.stat(path, follow_symlinks=False).st_size >= WAITS_LIMIT:
                    os.replace(path, folder / old)
            except FileNotFoundError:
                pass
        descriptor = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT | nofollow, 0o600)
        try:
            os.write(descriptor, line)
        finally:
            os.close(descriptor)
        return True
    except (OSError, ValueError, TypeError):
        return False


def _good_wait(row) -> bool:
    if not isinstance(row, dict) or set(row) != {"arrived", "took", "left", "result", "command", "actor", "pid",
                                                 "holders", "last_holder"}:
        return False
    last = row["last_holder"]
    return (_finite(row["arrived"]) and _finite(row["left"]) and (row["took"] is None or _finite(row["took"]))
            and row["result"] in {"took", "busy"} and (row["took"] is None) == (row["result"] == "busy")
            and (row["command"] is None or isinstance(row["command"], str))
            and (row["actor"] is None or isinstance(row["actor"], str))
            and type(row["pid"]) is int and type(row["holders"]) is int
            and (last is None or (isinstance(last, dict) and set(last) == {"command", "actor"})))


def _good_push(row) -> bool:
    """A line of pushes.jsonl with the keys of D-11271."""
    return (isinstance(row, dict) and set(row) == {"at", "kind", "form", "took", "limit", "outcome", "store_bytes",
                                                    "pending_after"}
            and _finite(row["at"]) and _finite(row["took"]) and _finite(row["limit"]) and row["kind"] in PUSH_KINDS
            and row["form"] in {"server", "embedded"} and row["outcome"] in {"pushed", "time-limit", "failed",
                                                                              "check-limit"}
            and (row["store_bytes"] is None or (type(row["store_bytes"]) is int and row["store_bytes"] >= 0))
            and type(row["pending_after"]) is bool)


def _folder_bytes(folder: Path) -> int | None:
    """The sum of the lstat sizes of the files of `folder`. A walk error gives None."""
    def stop(error):
        raise error
    try:
        total = 0
        for top, _folders, files in os.walk(folder, onerror=stop):
            for name in files:
                total += os.lstat(os.path.join(top, name)).st_size
        return total
    except (OSError, ValueError, TypeError):
        return None


def _read_waits(beads_dir: Path) -> tuple[list[dict], int]:
    """The lines of waits.jsonl.1 and waits.jsonl, and the count of bad lines. Each read error gives no lines."""
    return _read_lines(beads_dir, (WAITS_OLD, WAITS_FILE), _good_wait)


def _read_lines(beads_dir: Path, names: tuple[str, ...], good) -> tuple[list[dict], int]:
    """The good lines of the files `names` of plan-lock, and the count of bad lines. Each read error gives no lines."""
    folder = _waits_folder(beads_dir)
    rows, bad = [], 0
    if folder is None:
        return rows, bad
    for name in names:
        try:
            descriptor = os.open(folder / name, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        except OSError:
            continue
        try:
            raw = os.read(descriptor, 2 * WAITS_LIMIT)
        except OSError:
            raw = b""
        finally:
            os.close(descriptor)
        for text in raw.splitlines():
            try:
                row = json.loads(text)
            except ValueError:
                row = None
            if good(row):
                rows.append(row)
            elif text.strip():
                bad += 1
    return rows, bad


@contextmanager
def store_lock(beads_dir: Path, timeout: float | None = None, *, command: str | None = None,
               actor: str | None = None, limit: float | None = None):
    """Aliases of the same resolved workspace share one process lock. The holder writes a record that a waiter reads
    to name it in the busy refusal (PLAN-STORY-854)."""
    if timeout is None:
        timeout = lock_timeout()
    path = beads_dir.resolve() / "plan.lock"
    if not beads_dir.is_dir():
        raise PlanError("selected Beads directory does not exist; initialize it explicitly first")
    if path.is_symlink():
        raise PlanError("workspace lock cannot be a symbolic link")
    holder_path: Path | None = None
    arrived, took = _wall(), None
    seen: set[str] = set()
    last: dict | None = None
    descriptor = os.open(path, os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0), 0o600)
    started = time.monotonic()
    wrote = False
    try:
        read_at = None
        while True:
            try:
                fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                ended = time.monotonic() - started >= timeout
                if read_at is None or ended or time.monotonic() - read_at >= 1.0:
                    read_at = time.monotonic()
                    found_folder = _waits_folder(beads_dir)
                    found = None if found_folder is None else _read_holder(found_folder / HOLDER_FILE)
                    if found is not None:
                        seen.add(found["lock_id"])
                        last = found
                if ended:
                    # The first sentence is matched by `sofa-publish` (its word `busy`): keep it as it is.
                    alive = last is not None and _pid_runs(last["pid"])
                    _append_wait(beads_dir, _wait_line(arrived, None, "busy", command, actor, seen, last), rotate=False)
                    tail = busy_tail(len(seen), last, alive, timeout, time.time())
                    raise StoreBusy(f"{BUSY_START} {tail}", tail=tail)
                time.sleep(0.05)
        took = _wall()
        try:
            (path.parent / OLD_HOLDER_FILE).unlink(missing_ok=True)
        except OSError:
            pass
        folder = _lock_folder(beads_dir)
        if folder is None:
            # A record that a killed holder left must not name the old holder (854 row 6).
            stale = _waits_folder(beads_dir)
            if stale is not None:
                try:
                    (stale / HOLDER_FILE).unlink(missing_ok=True)
                except OSError:
                    pass
        else:
            holder_path = folder / HOLDER_FILE
            wrote = _write_holder(holder_path, command, actor, limit)
        yield descriptor
    finally:
        # PLAN-STORY-982 (D-11030): append the took line before the holder record goes, so at each time from the take
        # to the unlock a lockless reader sees the holder record or the new took line.
        if took is not None:
            # Written while the lock is held, so only 1 call rotates the file (D-10137).
            _append_wait(beads_dir, _wait_line(arrived, took, "took", command, actor, seen, last), rotate=True)
        if wrote and holder_path is not None:
            try:
                holder_path.unlink(missing_ok=True)
            except OSError:
                pass
        # Unlock first: it frees the lock for each process that holds the descriptor, so a normal end leaves no holder.
        fcntl.flock(descriptor, fcntl.LOCK_UN)
        os.close(descriptor)


def _write_profile(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(prefix=".plan-profile-", dir=path.parent)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            json.dump(data, stream, indent=2, sort_keys=True)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        # Existing profiles are checked by setup before this function runs.
        os.link(temporary, path)
    except FileExistsError as exc:
        raise PlanError("workspace profile already exists; it was not overwritten") from exc
    finally:
        Path(temporary).unlink(missing_ok=True)


def _metadata(issue: dict) -> dict:
    value = issue.get("metadata") or {}
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except ValueError as exc:
            raise PlanError("Beads returned invalid metadata") from exc
    if not isinstance(value, dict):
        raise PlanError("Beads metadata must be an object")
    return value


def _workspace_control(backend) -> tuple[dict, dict] | None:
    """The 1 workspace control of the store and its data, or None when the store has none. 2 or more controls, or a
    control with a bad schema, raise. A store from shared mode has schema 2: setup binds it, and unshare converts it."""
    controls = [issue for issue in backend.issues() if "plan_workspace" in _metadata(issue)]
    if len(controls) > 1:
        raise PlanError("multiple Plan workspace controls exist; selection is ambiguous")
    if not controls:
        return None
    data = _metadata(controls[0])["plan_workspace"]
    if (not isinstance(data, dict) or type(data.get("schema_version")) is not int
            or data["schema_version"] not in {1, 2} or not isinstance(data.get("id"), str)):
        raise PlanError("unsupported Plan workspace control")
    return controls[0], data


def _embedded_metadata(data: dict) -> dict:
    """The embedded form of a server `metadata.json`: the inverse of the switch of `server move` (PLAN-STORY-856)."""
    kept = {key: data[key] for key in ("database", "backend", "dolt_database", "project_id") if key in data}
    return {**kept, "dolt_mode": "embedded"}


def _embedded_metadata_bytes(data: dict) -> bytes:
    """`_embedded_metadata` in the format of `bd init`: its key order, an indent of 2, and a newline (D-10439)."""
    value = _embedded_metadata(data)
    ordered = {key: value[key] for key in ("database", "backend", "dolt_mode", "dolt_database", "project_id")
               if key in value}
    return (json.dumps(ordered, indent=2) + "\n").encode("utf-8")


def _write_bytes(path: Path, data: bytes) -> None:
    """Replace a file with these bytes in 1 rename."""
    if path.is_symlink():
        raise PlanError("a Plan state file cannot be a symbolic link")
    descriptor, temporary = tempfile.mkstemp(prefix=".plan-state-", dir=path.parent)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temporary, 0o644)
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)


def _drop_queue(beads_dir: Path) -> None:
    """Remove `plan-github/`, the queue files of PLAN-STORY-988. With no files, the next `due` gives `full: first`."""
    folder = beads_dir / "plan-github"
    if folder.is_symlink() or folder.is_file():
        folder.unlink()
    elif folder.is_dir():
        shutil.rmtree(folder)


def _restore_rollback(beads_dir: Path, journal: dict) -> None:
    """Remove each name that the restore made, write the old metadata back, then remove the journal."""
    before = journal.get("before")
    if not isinstance(before, list) or any(not isinstance(name, str) for name in before):
        raise PlanError("the restore journal " + RESTORE_JOURNAL + " is not valid; no change was made")
    for entry in beads_dir.iterdir():
        if entry.name in before or entry.name in RESTORE_KEEP:
            continue
        if entry.is_dir() and not entry.is_symlink():
            shutil.rmtree(entry)
        else:
            entry.unlink()
    if isinstance(journal.get("metadata"), str):
        target = beads_dir / "metadata.json"
        descriptor, temporary = tempfile.mkstemp(prefix=".plan-restore-", dir=beads_dir)
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
                stream.write(journal["metadata"])
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, target)
        finally:
            Path(temporary).unlink(missing_ok=True)
    (beads_dir / RESTORE_JOURNAL).unlink(missing_ok=True)


def _check_address(address: str) -> None:
    """Refuse a remote address that git reads as an option (issue 3766)."""
    if not address or address.startswith("-"):
        raise PlanError("the backup remote address " + repr(scrub_url(address))
                        + " is not valid: it is empty or starts with -")


def _ls_data_ref(address: str, cwd: Path, env: dict, limit: float) -> str:
    """The commit of refs/dolt/data on the remote. Refuse when the remote cannot be read or has no backup."""
    _check_address(address)
    seen = capture(["git", "ls-remote", "--refs", "--", address, DATA_REF], cwd=cwd, env=env, timeout=limit)
    if seen.returncode:
        detail = scrub((seen.stderr or seen.stdout).strip())[:400]
        raise PlanError("cannot read the backup remote " + scrub_url(address) + ": " + detail)
    rows = [row.split() for row in seen.stdout.splitlines() if row.strip()]
    if not rows:
        raise PlanError("the backup remote " + scrub_url(address) + " has no Plan backup (" + DATA_REF + ")")
    if len(rows) != 1 or len(rows[0]) != 2 or rows[0][1] != DATA_REF:
        raise PlanError("the backup remote gave an unexpected " + DATA_REF + " row")
    return rows[0][0]


def _backup_ref(address: str, cwd: Path, env: dict, limit: float) -> tuple[str, str]:
    """Give `(data_commit, pushed_at)` of refs/dolt/data, with the commit time in UTC (PLAN-STORY-856).

    The commit time is the time of the last push that changed the data:
    a push with no new data does not move the ref."""
    commit = _ls_data_ref(address, cwd, env, limit)
    with tempfile.TemporaryDirectory(prefix="plan-restore-ref-") as folder:
        steps = (["git", "init", "--quiet", "--bare", folder],
                 ["git", "-C", folder, "fetch", "--quiet", "--no-write-fetch-head", "--depth=1", "--filter=blob:none",
                  "--", address, "+" + DATA_REF + ":refs/plan/data"],
                 ["git", "-C", folder, "log", "-1", "--format=%H %ct", "refs/plan/data"])
        result = None
        for step in steps:
            result = capture(step, cwd=cwd, env=env, timeout=limit)
            if result.returncode:
                detail = scrub((result.stderr or result.stdout).strip())[:400]
                raise PlanError("cannot read the time of the backup from " + scrub_url(address) + ": " + detail)
    parts = result.stdout.split()
    if len(parts) != 2 or not parts[1].isdecimal():
        raise PlanError("cannot read the time of the backup: git log gave no commit time")
    if parts[0] != commit:
        raise PlanError("the backup changed during the restore; another machine pushes to it, see ADR-0020")
    pushed_at = datetime.fromtimestamp(int(parts[1]), timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return commit, pushed_at


def _normalize_title(record: dict) -> None:
    """Give the record the one stored title form before a write, so Beads and Plan hold equal text."""
    fields = record.get("fields")
    if isinstance(fields, dict) and "title" in fields:
        fields["title"] = model.normalize_title(fields["title"])


class Workspace:
    def __init__(self, profile: Path, binary: str = "bd", actor: str = "agent:plan", *,
                 operation: str = "operation", request_id: str | None = None, named_actor: str | None = None):
        self.profile, self.config = self._read_profile(profile)
        if self.config["schema_version"] != 1:
            raise PlanError(UNSHARE)
        self.beads_dir = Path(self.config["beads_dir"]).resolve()
        self.queue_state = None  # "stale" when a write deleted the queue file wanted.json (PLAN-STORY-988)
        self.source_root = Path(self.config["source_root"]).resolve()
        if not self.beads_dir.is_dir() or not self.source_root.is_dir():
            raise PlanError("workspace store or source root is missing; no fallback was selected")
        self.id = self.config["workspace_id"]
        self.control_id = self.config["control_id"]
        self.backend = Beads(self.beads_dir, binary=binary, actor=actor)
        self.actor = actor
        self.operation, self.request_id = operation, request_id
        self.server_started: dict | None = None
        self.no_lock = False  # True: `read` never takes the store lock (`list --no-lock`, PLAN-STORY-1260)
        # The holder record of the store lock (PLAN-STORY-854): the actor that the caller gave, the part flag of a
        # `github apply`, and the push limit of a manual backup.
        self.named_actor, self.part = named_actor, False
        self.push_limit: float | None = None
        self._longest_push: float | None = None  # the longest of the last good server pushes, after its 1 read
        # The depth of the state lock in each thread: a nested save does not take it again (PLAN-STORY-853).
        self._state_depth = threading.local()
        self._locked = False
        self.drift_warnings: dict[str, str] = {}  # ID -> warning of a record whose copies differ (PLAN-STORY-959)
        self._control = None
        self._wrote = False
        # The result of the automatic push of the last lock, or None when no push was due.
        self.backup_result = None
        # The result of the 1 Dolt commit at the end of a lock of a deferred-commit operation, or None when none was due.
        self.commit_result: dict | None = None
        # The result of `github.apply` in this lock: True when it completed the publication, False when it ended with
        # complete: false, None when it made no normal return (PLAN-STORY-752).
        self.apply_complete: bool | None = None
        # PLAN-STORY-759: True during the part push of a `github apply` call that ends with complete: false; True during
        # the round push of the embedded form. They name the kind of each line of pushes.jsonl.
        self.part_push = False
        self._in_round = False

    @staticmethod
    def _read_profile(profile: Path) -> tuple[Path, dict]:
        """Read a profile. Schema 2 is the removed shared form; only unshare accepts it."""
        if profile.is_symlink():
            raise PlanError("workspace profile cannot be a symbolic link")
        profile = profile.resolve()
        try:
            config = json.loads(profile.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise PlanError("cannot read workspace profile; run plan setup with an explicit profile") from exc
        version = config.get("schema_version") if isinstance(config, dict) else None
        if type(version) is not int or version not in {1, 2}:
            raise PlanError("unsupported workspace profile format")
        if set(config) - {"backup"} != _PROFILE | ({"sharing"} if version == 2 else set()):
            raise PlanError("unsupported workspace profile format")
        if "backup" in config:
            block = config["backup"]
            if (version != 1 or not isinstance(block, dict) or set(block) != {"remote", "auto"}
                    or type(block["auto"]) is not bool or not isinstance(block["remote"], str)
                    or not _REMOTE.fullmatch(block["remote"])):
                raise PlanError("workspace profile has an invalid backup block")
        for field in _PROFILE - {"schema_version"}:
            if not isinstance(config[field], str) or not config[field]:
                raise PlanError(f"workspace profile has an invalid {field}")
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]+", config["control_id"]):
            raise PlanError("workspace control ID is invalid")
        return profile, config

    @classmethod
    def setup(cls, profile: Path, beads_dir: Path, source_root: Path, binary: str = "bd") -> dict:
        profile, beads_dir, source_root = profile.resolve(), beads_dir.resolve(), source_root.resolve()
        if not source_root.is_dir() or not beads_dir.is_dir():
            raise PlanError("source root and initialized Beads directory must exist")
        protected = (source_root / "docs/product").resolve()
        if profile.is_relative_to(protected) or beads_dir.is_relative_to(protected):
            raise PlanError("workspace files cannot be placed inside the read-only Product bundles")
        if profile.exists():
            existing = cls(profile, binary=binary)
            if existing.beads_dir != beads_dir or existing.source_root != source_root:
                raise PlanError("profile already selects another store or source; use a separate profile")
            with existing.lock():
                existing.control()
            return existing.config
        backend = Beads(beads_dir, binary=binary, actor="agent:plan-setup")
        backend.validate_local()
        with store_lock(beads_dir, command="setup"):
            backend.ensure_server()
            backend.info()
            found = _workspace_control(backend)
            if found:
                control, data = found
            else:
                data = {"schema_version": 1, "id": uuid.uuid4().hex, "retired_ids": [], "import_state": None}
                control = backend.create({"title": "Plan workspace", "issue_type": "chore", "status": "open",
                                          "description": "Plan workspace identity and import checkpoints; not executable work.",
                                          "labels": ["plan:workspace"], "metadata": {"plan_workspace": data}})
            config = {"schema_version": 1, "workspace_id": data["id"], "control_id": control["id"],
                      "beads_dir": str(beads_dir), "source_root": str(source_root)}
            _write_profile(profile, config)
            return config

    @classmethod
    def restore(cls, profile: Path, beads_dir: Path, source_root: Path, binary: str = "bd",
                timeout: float = 1800.0) -> dict:
        """Make the store of a new machine from the Plan backup on its Git remote, and write a profile
        (PLAN-STORY-856). It never makes an empty store or a new workspace."""
        profile, beads_dir, source_root = profile.resolve(), beads_dir.resolve(), source_root.resolve()
        if not source_root.is_dir() or not beads_dir.is_dir():
            raise PlanError(NO_TRACKED_BEADS)
        metadata_path = beads_dir / "metadata.json"
        if metadata_path.is_symlink() or not metadata_path.is_file():
            raise PlanError(NO_TRACKED_BEADS)
        if profile.exists() or profile.is_symlink():
            raise PlanError("profile exists; restore makes a new profile")
        protected = (source_root / "docs/product").resolve()
        if profile.is_relative_to(protected) or beads_dir.is_relative_to(protected):
            raise PlanError("workspace files cannot be placed inside the read-only Product bundles")
        backend = Beads(beads_dir, binary=binary, actor="agent:plan-restore", timeout=timeout)
        env = git_environment()
        env.setdefault("GIT_SSH_COMMAND", "ssh -o BatchMode=yes")
        journal_path = beads_dir / RESTORE_JOURNAL
        with store_lock(beads_dir, command="restore") as descriptor:
            backend.lock_fd = descriptor
            if journal_path.exists() or journal_path.is_symlink():
                try:
                    old = json.loads(journal_path.read_text(encoding="utf-8"))
                except (OSError, ValueError) as exc:
                    raise PlanError("cannot read the restore journal " + RESTORE_JOURNAL
                                    + "; no change was made") from exc
                if not isinstance(old, dict):
                    raise PlanError("the restore journal " + RESTORE_JOURNAL + " is not valid; no change was made")
                _restore_rollback(beads_dir, old)
            if any((beads_dir / name).exists() or (beads_dir / name).is_symlink() for name in ("embeddeddolt", "dolt")):
                raise PlanError("the Beads directory already has a store; use setup")
            _drop_queue(beads_dir)  # the queue files of an older store are not true for the restored store (PLAN-STORY-988)
            text = metadata_path.read_text(encoding="utf-8")
            try:
                data = json.loads(text)
            except ValueError as exc:
                raise PlanError("cannot read the Beads metadata.json of the clone") from exc
            server = isinstance(data, dict) and data.get("dolt_mode") == "server"
            journal = {"schema_version": 1, "started_at": model.timestamp(),
                       "before": sorted(entry.name for entry in beads_dir.iterdir()),
                       "metadata": text if server else None}
            atomic_json(journal_path, journal)
            try:
                if server:
                    atomic_json(metadata_path, _embedded_metadata(data))
                backend.validate_local()
                # Row 2: the remote text, as bd bootstrap finds it, and the Git address.
                remote = backend.config_value("sync.remote", timeout=timeout).strip()
                if not remote:
                    found = capture(["git", "remote", "get-url", "origin"], cwd=source_root, env=env, timeout=timeout)
                    remote = found.stdout.strip() if not found.returncode else ""
                if not remote:
                    raise PlanError("no backup remote: set sync.remote or the git origin")
                address = remote[4:] if remote.startswith("git+") else remote
                _check_address(address)
                data_commit, pushed_at = _backup_ref(address, source_root, env, timeout)
                dry = backend.bootstrap(dry_run=True, timeout=timeout)
                if dry.get("action") != "sync" or dry.get("has_existing") is not False:
                    raise PlanError("bd bootstrap would not sync from the backup (action " + str(dry.get("action"))
                                    + "); restore makes no empty store")
                if dry.get("sync_remote") != remote:
                    raise PlanError("bd bootstrap reads another remote: " + scrub_url(str(dry.get("sync_remote")))
                                    + ", Plan read " + scrub_url(remote))
                backend.bootstrap(dry_run=False, timeout=timeout)
                if _ls_data_ref(address, source_root, env, timeout) != data_commit:
                    raise PlanError("the backup changed during the restore; another machine pushes to it, see ADR-0020")
                backend.info()
                found_control = _workspace_control(backend)
                if found_control is None:
                    raise PlanError("the restored store has no Plan workspace control")
                control, control_data = found_control
                journal_path.unlink()
                config = {"schema_version": 1, "workspace_id": control_data["id"], "control_id": control["id"],
                          "beads_dir": str(beads_dir), "source_root": str(source_root)}
                _write_profile(profile, config)
            except BaseException as exc:
                if journal_path.exists():
                    _restore_rollback(beads_dir, journal)
                if isinstance(exc, (PlanError, BeadsError)):
                    raise PlanError(str(exc) + "; no store was made") from exc
                raise
        backup = {"url": scrub_url(remote), "data_ref": DATA_REF, "data_commit": data_commit, "pushed_at": pushed_at}
        try:
            from .service import Service
            restored = cls(profile, binary=binary, actor="agent:plan-restore", operation="list")
            rows = Service(restored, None).list()
            restored.operation = "check"
            checked = Service(restored, None).check()
        except (PlanError, BeadsError) as exc:
            raise PlanError("the store and the profile are restored from " + data_commit + " (pushed at " + pushed_at
                            + "), but this step failed: " + str(exc)) from exc
        newest = None
        for row in rows:
            for event in row.get("events") or []:
                at = event.get("at")
                if isinstance(at, str) and (newest is None or at > newest["at"]):
                    newest = {"at": at, "id": row.get("id"), "action": event.get("action")}
        note = "The store holds the data of the push at " + pushed_at + "."
        if newest:
            note += " Each Plan write on the old machine after " + newest["at"] + " is lost."
        return {"restored": True, "workspace_id": config["workspace_id"], "control_id": config["control_id"],
                "backup": backup, "newest_event": newest, "records": len(rows), "check_errors": checked["errors"],
                "store": {"form": "embedded"}, "next": ["backup --remote NAME --auto on", "server move"],
                "note": note, "saved": "local"}

    @classmethod
    def unshare(cls, profile: Path, binary: str = "bd") -> dict:
        """Convert a profile and a store from the removed shared mode to local, one time.

        This makes no network call and no Git call. Each step is safe to repeat,
        so a stopped run converges on the next run.
        """
        profile, config = cls._read_profile(profile)
        beads_dir = Path(config["beads_dir"]).resolve()
        if not beads_dir.is_dir():
            raise PlanError("workspace store is missing; no fallback was selected")
        backend = Beads(beads_dir, binary=binary, actor="agent:plan-unshare")
        backend.validate_local()
        changed = []
        with store_lock(beads_dir, command="unshare"):
            data = _metadata(backend.get(config["control_id"])).get("plan_workspace")
            if (not isinstance(data, dict) or data.get("id") != config["workspace_id"]
                    or type(data.get("schema_version")) is not int or data["schema_version"] not in {1, 2}):
                raise PlanError("selected store identity does not match the profile; nothing was changed")
            if data["schema_version"] != 1 or "sharing" in data:
                local = {key: value for key, value in data.items() if key != "sharing"}
                local["schema_version"] = 1
                backend.update(config["control_id"], {"metadata": {"plan_workspace": local}})
                if _metadata(backend.get(config["control_id"])).get("plan_workspace") != local:
                    raise PlanError("workspace control did not match its read-back; run unshare again")
                changed.append("control")
            if config["schema_version"] != 1:
                remote = config["sharing"].get("remote") if isinstance(config.get("sharing"), dict) else None
                config = {**{key: config[key] for key in _PROFILE}, "schema_version": 1}
                changed.append("profile")
                if isinstance(remote, str) and _REMOTE.fullmatch(remote):
                    # The shared remote becomes the backup remote, with the automatic push on.
                    config["backup"] = {"remote": remote, "auto": True}
                    changed.append("backup")
                atomic_json(profile, config)
            for name in LEFTOVERS:
                leftover = beads_dir / name
                if leftover.exists() or leftover.is_symlink():
                    leftover.unlink()
                    changed.append(name)
        return {"workspace_id": config["workspace_id"], "control_id": config["control_id"],
                "unshared": True, "changed": changed, "saved": "local"}

    @property
    def _state_path(self) -> Path:
        return self.profile.with_name(self.profile.stem + ".backup.json")

    def backup_state(self) -> dict:
        """Read the result of the last push from the state file beside the profile."""
        state = {"pending": False, "last_push_at": None, "last_error": None, "missed": 0}
        try:
            saved = json.loads(self._state_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return state
        if isinstance(saved, dict):
            state.update({key: saved[key] for key in state if key in saved})
        missed = state["missed"]
        # PLAN-STORY-960 row 6: a missing or bad count reads 0. No upper limit: a long outage keeps its count.
        if not isinstance(missed, int) or isinstance(missed, bool) or missed < 0:
            state["missed"] = 0
        if isinstance(state["last_error"], str):
            # A state file of an older push can hold a secret: scrub at read too (issue 2994).
            state["last_error"] = one_line(state["last_error"])
        return state

    def _hidden(self) -> dict:
        """The keys of the state file that `describe` does not show (HIDDEN_KEYS)."""
        try:
            saved = json.loads(self._state_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return {key: saved[key] for key in HIDDEN_KEYS if isinstance(saved, dict) and saved.get(key)}

    def _generation(self) -> int:
        """The count of the changes that marked data as pending. A file with no count, or a bad one, reads 0."""
        value = self._hidden().get("generation")
        return value if isinstance(value, int) and not isinstance(value, bool) and value > 0 else 0

    @contextmanager
    def state_lock(self):
        """Hold `<beads>/plan-state.lock` for 1 read-change-write of the state file. A holder waits for no other lock. A
        nested call in the same thread does not take it again (PLAN-STORY-853)."""
        depth = getattr(self._state_depth, "value", 0)
        if depth:
            self._state_depth.value = depth + 1
            try:
                yield
            finally:
                self._state_depth.value = depth
            return
        descriptor = _lock_file(self.beads_dir / STATE_LOCK_FILE)
        try:
            if not _take(descriptor, STATE_LOCK_SECONDS):
                raise PlanError("the backup state file is busy")
            self._state_depth.value = 1
            try:
                yield
            finally:
                self._state_depth.value = 0
                fcntl.flock(descriptor, fcntl.LOCK_UN)
        finally:
            os.close(descriptor)

    def _mark_pending(self) -> None:
        """Mark new data as pending: `pending` and 1 more generation, in 1 section."""
        with self.state_lock():
            self._save_state(pending=True, generation=self._generation() + 1)

    def _record_failure(self, error: BaseException, limit: float | None = None, count: bool = True) -> None:
        """The failure record of a push. It records no new data, so the generation does not change.

        PLAN-STORY-960: `limit` is the limit of an automatic server push that reached it (1 more `limit_failures`); else
        `limit_failures` goes. `count` adds 1 to `missed` (an automatic push). `push_try` goes: this push ended."""
        with self.state_lock():
            missed = self.backup_state()["missed"] + 1 if count else self.backup_state()["missed"]
            self._save_state(pending=True, last_error=one_line(error), failed_at=model.timestamp(),
                             failures=min(self._failures() + 1, MAX_FAILURES), missed=missed,
                             limit_failures=self._limit_failures() + 1 if limit is not None else None, push_try=None)

    def _limit_failures(self) -> int:
        """The count of time-limit failures in a row (PLAN-STORY-960, D-11050). A bad value reads 0."""
        count = self._hidden().get("limit_failures")
        return count if isinstance(count, int) and not isinstance(count, bool) and count > 0 else 0

    def _limit_after(self, failures: int) -> float:
        """The limit of an automatic server push after `failures` time-limit failures in a row: it doubles from the base,
        up to PLAN_BACKUP_MAX_TIMEOUT. The 2 variables come from this process (accepted, PLAN-STORY-960)."""
        return min(self._push_base() * 2 ** min(failures, MAX_DOUBLINGS), backup_max_timeout())

    def _push_base(self) -> float:
        """The limit of a push after no failure. In the server form, it is 2 times the longest of the last good pushes, from
        PLAN_BACKUP_TIMEOUT to PLAN_BACKUP_MAX_TIMEOUT (PLAN-STORY-1288). 1 command reads the log 1 time. In the embedded
        form, the push holds the store lock, so it is PLAN_BACKUP_TIMEOUT."""
        if self.backend.form != "server":
            return backup_timeout()
        if self._longest_push is None:
            took = [row["took"] for row in self._server_pushes() if row["outcome"] == "pushed"]
            self._longest_push = max(took[-BASE_PUSHES:], default=0.0)
        return min(max(backup_timeout(), 2 * self._longest_push), backup_max_timeout())

    def _server_pushes(self) -> list[dict]:
        """The lines of the push log of the server form, in time order. A failed read gives no line."""
        try:
            rows, _bad = _read_lines(self.beads_dir, (PUSHES_OLD, PUSHES_FILE), _good_push)
        except Exception:  # noqa: BLE001 - the log is a report; it never fails a command
            return []
        return sorted((row for row in rows if row["form"] == "server"), key=lambda row: row["at"])

    def _auto_limit(self) -> float:
        return self._limit_after(self._limit_failures())

    def _add_missed(self) -> None:
        """1 more automatic push that sent no data (PLAN-STORY-960 row 7)."""
        with self.state_lock():
            self._save_state(missed=self.backup_state()["missed"] + 1)

    def _failed_at(self):
        """Give the time of the last failed push, or None."""
        return model.parse_time(self._hidden().get("failed_at"))

    def _failures(self) -> int:
        """Give the count of failed pushes in a row. A state file of 0.6.2 has `failed_at` and no count: 1 failure."""
        hidden = self._hidden()
        count = hidden.get("failures")
        if isinstance(count, int) and not isinstance(count, bool) and count > 0:
            return min(count, MAX_FAILURES)
        return 1 if hidden.get("failed_at") else 0

    def backup_status(self) -> dict:
        block = self.config.get("backup") or {}
        status = {"remote": block.get("remote"), "auto": bool(block.get("auto")), **self.backup_state(),
                  "integrity": self._integrity() if block else None}
        if self.compact_joined():
            status["compact"] = COMPACT_OPEN
        return status

    def compact_joined(self) -> bool:
        """True when the journal of `compact` has the phase `joined` (PLAN-STORY-1191, "Re-run after a stop")."""
        try:
            journal = read_compact_journal(self.beads_dir)
        except PlanError:
            return False
        return journal is not None and journal.get("phase") == "joined"

    def _integrity(self) -> dict | None:
        """The size of the checked data and the times of the last server pushes (PLAN-STORY-1183). bd does not give the time
        of the check alone, so a time is that of the full push. No lock, no server start. None in the embedded form."""
        if self.backend.form != "server":
            return None
        name = self.backend._read_metadata().get("dolt_database")
        valid = isinstance(name, str) and name not in ("", ".", "..") and not set(name) & {"/", "\0"}
        rows, limit = self._server_pushes(), backup_max_timeout()
        took = [row["took"] for row in rows if row["outcome"] == "pushed"][-CHECK_LINES:]
        growth, days = push_growth(rows, _wall(), limit)
        return {"bytes": _folder_bytes(self.beads_dir / "dolt" / str(name) / ".dolt" / "noms") if valid else None,
                "last_seconds": took[-1] if took else None, "median_seconds": round(median(took), 3) if took else None,
                "limit_seconds": limit,
                # D-12966: a stop at a smaller limit is a normal step, because the next push gets more time.
                "slow_checks": sum(row["outcome"] == "check-limit" and row["limit"] >= limit
                                   for row in rows[-CHECK_LINES:]),
                "growth_seconds_per_day": growth, "days_left": days}

    def round_warning(self) -> str | None:
        """The warning of `integrity_warning` after a good push of the kind `round`, else None (D-12968). The data is
        saved and pushed here, so an error gives no warning and does not fail the command."""
        if not self._is_round():
            return None
        try:
            return integrity_warning(self._integrity())
        except (PlanError, BeadsError, OSError, ValueError):
            return None

    def _is_round(self) -> bool:
        """The push of the apply that completes a publication is a round push in both forms (D-11769)."""
        # `_in_round` is True only inside `_round_push`, so it serves only the push log: it is False again when `plan.py`
        # calls `round_warning`.
        return self._in_round or (self.operation in DEFERRED_COMMIT_OPERATIONS and self.apply_complete is True)

    def _save_state(self, **changes) -> None:
        with self.state_lock():
            state = {**self.backup_state(), **self._hidden(), **changes}
            atomic_json(self._state_path, {key: value for key, value in state.items()
                                           if key not in HIDDEN_KEYS or value})

    def _remote_url(self, remote: str, env: dict, timeout: float) -> tuple[str, bool]:
        """Give the address that Beads saved for the remote. Add the remote when Beads has none."""
        if not isinstance(remote, str) or not _REMOTE.fullmatch(remote):
            raise PlanError("backup remote name is invalid")
        url = self.backend.remotes(timeout=timeout).get(remote)
        added = url is None
        if added:
            # Beads has no remote of this name. Use the address of the same Git remote of the source.
            found = capture(["git", "-C", str(self.source_root), "remote", "get-url", "--all", remote],
                            cwd=self.source_root, env=env, timeout=timeout)
            rows = found.stdout.splitlines()
            if found.returncode or len(rows) != 1:
                raise PlanError("backup remote " + remote + " is not a Beads remote and not one Git remote of the source; nothing was pushed")
            url = dolt_url(rows[0])
            self.backend.add_remote(remote, url)
        if not isinstance(url, str) or not url.startswith("git+"):
            raise PlanError("backup needs a Git remote; nothing was pushed")
        return url, added

    def _push(self, remote: str, *, confirm: bool, limit: float | None = None) -> dict:
        """Commit and push one time, inside the time limit. The caller holds the lock."""
        limit = backup_timeout() if limit is None else limit
        deadline = time.monotonic() + limit

        def left() -> float:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise CommandTimeout("backup reached its time limit; the push is not confirmed")
            return remaining
        tracked = (self.config.get("backup") or {}).get("remote") == remote
        size, started = self._store_bytes(), time.monotonic()
        try:
            env = git_environment()
            env.setdefault("GIT_SSH_COMMAND", "ssh -o BatchMode=yes")
            url, added = self._remote_url(remote, env, left())
            if tracked:
                # A push that stops without an answer stays visible as pending.
                self._mark_pending()
            committed = self.backend.commit_pending(timeout=left())
            self.backend.push(remote, timeout=left())
            commit = None
            if confirm:
                # Read the pushed ref from the address that Beads saved.
                seen = capture(["git", "ls-remote", "--refs", url[4:], DATA_REF],
                               cwd=self.source_root, env=env, timeout=left())
                rows = [row.split() for row in seen.stdout.splitlines()]
                if seen.returncode or len(rows) != 1 or len(rows[0]) != 2 or rows[0][1] != DATA_REF:
                    raise PlanError("backup push was not confirmed; the remote has no readable " + DATA_REF)
                commit = rows[0][0]
        except (PlanError, BeadsError, OSError, ValueError) as exc:
            error = self._timeout_error(exc, limit)
            if tracked:
                try:
                    self._record_failure(error, count=not confirm)
                except (PlanError, OSError):
                    pass
            self._log_push(started, limit, exc, confirm, size)
            if error is exc:
                raise
            raise error from exc
        if tracked:
            self._save_state(pending=False, last_push_at=model.timestamp(), last_error=None, failed_at=None,
                             failures=None, **GOOD_PUSH)
        self._log_push(started, limit, None, confirm, size)
        # The address of a remote can hold a user and a password (issue 2995). The user's own path stays.
        return {"remote": remote, "url": scrub_url(url), "remote_added": added, "committed": committed,
                "data_commit": commit}

    def _store_bytes(self) -> int | None:
        """The size of the store data folder: the sum of the lstat sizes of its files (D-11272). Not the size of the pushed
        data, which Dolt does not give. A walk error gives None."""
        return _folder_bytes(self.beads_dir / ("dolt" if self.backend.form == "server" else "embeddeddolt"))

    def _log_push(self, started: float, limit: float, error: BaseException | None, confirm: bool,
                  size: int | None) -> None:
        """Append 1 line for 1 push try to plan-lock/pushes.jsonl (PLAN-STORY-759, D-11271). The line has no path, no
        remote and no error text. A failed append or read never fails the push or the command."""
        try:
            kind = "part" if self.part_push else "round" if self._is_round() else "manual" if confirm else "write"
            outcome = ("pushed" if error is None else
                       "time-limit" if isinstance(error, CommandTimeout) else
                       "check-limit" if isinstance(error, CheckTimeout) else "failed")
            row = {"at": round(_wall(), 3), "kind": kind, "form": self.backend.form,
                   "took": round(max(time.monotonic() - started, 0.0), 3), "limit": float(limit), "outcome": outcome,
                   "store_bytes": size, "pending_after": bool(self.backup_state()["pending"])}
            _append_wait(self.beads_dir, (json.dumps(row, sort_keys=True) + "\n").encode(), True, PUSHES_FILE,
                         PUSHES_OLD)
        except Exception:  # noqa: BLE001 - the log is a report; it never fails a push
            pass

    def backup_pushes(self, hours: int) -> dict:
        """The report of the push log (PLAN-STORY-759): no lock, no Beads call, no start. It writes nothing."""
        rows, bad = _read_lines(self.beads_dir, (PUSHES_OLD, PUSHES_FILE), _good_push)
        since = _wall() - hours * 3600
        window = sorted((row for row in rows if row["at"] >= since), key=lambda row: row["at"])
        took = sorted(row["took"] for row in window)
        good = [row["at"] for row in window if row["outcome"] == "pushed"]
        gaps = [later - earlier for earlier, later in zip(good, good[1:])]
        return {"workspace_id": self.id, "hours": hours, "tries": len(window),
                "pushed": len(good), "time_limit": sum(row["outcome"] == "time-limit" for row in window),
                "check_limit": sum(row["outcome"] == "check-limit" for row in window),
                "failed": sum(row["outcome"] == "failed" for row in window),
                "took_max": round(took[-1], 1) if took else None,
                "took_p50": round(took[(len(took) - 1) // 2], 1) if took else None,
                "limit_max": max((row["limit"] for row in window), default=None),
                "store_bytes_last": window[-1]["store_bytes"] if window else None,
                "gap_max": round(max(gaps), 1) if gaps else None, "bad_lines": bad}

    def _timeout_error(self, exc: BaseException, limit: float) -> BaseException:
        """bd writes no error text before the stop at the time limit, so Plan writes the cause (PLAN-STORY-675, E3). The
        text for a check that reached its limit has no text of bd, and one_line does not cut it (PLAN-STORY-1183)."""
        if not isinstance(exc, (CommandTimeout, CheckTimeout)):
            return exc
        last = self.backup_state()["last_push_at"] or "none"
        if isinstance(exc, CheckTimeout):
            return PlanError(f"the integrity check of Beads reached its limit of {exc.seconds} seconds, so nothing was "
                             f"pushed; this does not show damage in the store; the last good push: {last}; run backup "
                             f"--timeout SECONDS, with more than {whole_seconds(limit)} seconds (with SOFA_PLAN_TIMEOUT "
                             "above it)" + (LIMIT_STEP if self.backend.form == "server" and limit >= backup_max_timeout()
                                            else ""))
        return PlanError(f"push reached its time limit of {whole_seconds(limit)} seconds; the last good push: {last}; "
                         "a push of all the pending data can need more time: run backup --timeout SECONDS")

    def backup(self, remote: str | None = None, timeout: float | None = None) -> dict:
        """Commit pending Dolt changes and push the data to one Git remote, one time."""
        remote = remote or (self.config.get("backup") or {}).get("remote")
        if not remote:
            raise PlanError("backup has no remote; give --remote NAME, or save one with backup --remote NAME --auto on")
        if not isinstance(remote, str) or not _REMOTE.fullmatch(remote):
            raise PlanError("backup remote name is invalid")
        if self.compact_joined():
            raise PlanError(COMPACT_OPEN)
        self.push_limit = self._push_base() if timeout is None else timeout
        if self.backend.form == "server":
            done = self._server_backup(remote, self.push_limit)
        else:
            with self.lock():
                self.control()
                # A manual push has its own limit (`--timeout`), and no lock budget: it is a step of a person.
                done = self._push(remote, confirm=True, limit=timeout)
        return {"workspace_id": self.id, "backed_up": True, "remote": remote, "url": done["url"],
                "remote_added": done["remote_added"], "committed": done["committed"], "data_ref": DATA_REF,
                "data_commit": done["data_commit"], "saved": "local"}

    def configure_backup(self, remote: str | None, auto: bool) -> dict:
        """Save the backup remote and the automatic push setting in the profile. No push."""
        remote = remote or (self.config.get("backup") or {}).get("remote")
        if remote is not None and (not isinstance(remote, str) or not _REMOTE.fullmatch(remote)):
            raise PlanError("backup remote name is invalid")
        if remote is None and auto:
            raise PlanError("backup has no remote; give --remote NAME with --auto on")
        with self.lock():
            self.control()
            if remote is not None:
                if auto:
                    env = git_environment()
                    self._remote_url(remote, env, self.backend.timeout)
                config = {**self.config, "backup": {"remote": remote, "auto": auto}}
                if config != self.config:
                    atomic_json(self.profile, config)
                    self.config = config
        return {"workspace_id": self.id, "configured": True, "backup": self.backup_status(), "saved": "local"}

    def _after_write(self, failed: bool) -> bool:
        """Push after a content write when the profile says so. A failed push never fails the write.

        Give True when the push of a `github apply` round is due after the lock ends (PLAN-STORY-752)."""
        block = self.config.get("backup")
        if not (self._wrote and self.operation in CONTENT_OPERATIONS and block and block["auto"]):
            return False
        if failed:
            # The command stopped after a write. Record it; the next push sends it.
            try:
                self._mark_pending()
            except (PlanError, OSError):
                pass
            return False
        deferred = self.operation in DEFERRED_COMMIT_OPERATIONS
        if deferred and self.apply_complete is not True and not self.part_push:
            # The next part follows; its data and this data go in 1 push (PLAN-STORY-752, D-9643).
            self._skipped(block, JIRA_PART_SKIP if self.operation == "jira-apply" else PART_SKIP, count=False)
            return False
        if self.backend.form == "server":
            # The push runs after the store lock, under the push lock (PLAN-STORY-853). The call that completes a
            # publication pushes as each other write.
            return self._server_start(block)
        if deferred:
            # The apply held the lock for most of the lock budget: push after the lock ends, in a new lock (D-9644).
            # A stop before that push leaves `pending` set.
            try:
                self._mark_pending()
            except (PlanError, OSError):
                pass
            return True
        self._push_due(block)
        return False

    def _paused(self, block: dict) -> bool:
        """The pause after failed pushes in a row: a skip with no push (D-9251)."""
        failed, failures = self._failed_at(), self._failures()
        grown = self._limit_failures()
        if self.backend.form == "server" and grown and self._auto_limit() > self._limit_after(grown - 1):
            # PLAN-STORY-960 row 5: the last push reached a limit below the largest limit; the next one tries the larger
            # limit with no pause.
            return False
        pause = pause_after(failures)
        if failed is not None and 0 <= (model.utcnow() - failed).total_seconds() < pause:
            self._skipped(block, f"{failures} failed push(es) in a row, the last one less than "
                                 f"{pause:g} seconds ago; a later push sends the data")
            return True
        return False

    def _server_start(self, block: dict):
        """The part of a server push inside plan.lock: mark the data, try the push lock, commit, read the generation.

        Give the marker of the push after the lock, or False when no push follows. It never fails the write."""
        if self._paused(block):
            return False
        remote = block["remote"]
        started = time.monotonic()
        limit = self._auto_limit()  # PLAN-STORY-960: the limit grows after a time-limit failure
        deadline = time.monotonic() + limit
        handle = None
        try:
            env = git_environment()
            env.setdefault("GIT_SSH_COMMAND", "ssh -o BatchMode=yes")
            url, _added = self._remote_url(remote, env, max(deadline - time.monotonic(), 0.001))
            # The hand-off: the mark and the try of the push lock are 1 section under the state lock (row 6).
            with self.state_lock():
                self._save_state(pending=True, generation=self._generation() + 1)
                try:
                    handle = push_lock(self.beads_dir, 0)
                except PushBusy:
                    handle = None
                if handle is not None:
                    # PLAN-STORY-960 row 8: only the holder of the push lock writes `push_try`. A record that is still
                    # there is a push that a stop from outside ended: 1 missed push, and the limit does not grow.
                    changes = {"push_try": {"limit": limit, "at": model.timestamp()}}
                    if self._hidden().get("push_try"):
                        changes["missed"] = self.backup_state()["missed"] + 1
                    self._save_state(**changes)
            if handle is None:
                self._skipped(block, PUSH_BUSY, mark=False, count=False)
                return False
            self.backend.commit_pending(timeout=max(deadline - time.monotonic(), 0.001))
            generation = self._generation()
        except (PlanError, BeadsError, OSError, ValueError) as exc:
            error = self._timeout_error(exc, limit)
            grew = limit if isinstance(exc, CommandTimeout) else None
            try:
                if handle is None:
                    self._mark_pending()
                    self._record_failure(error, grew)
                else:
                    with self.state_lock():
                        self._record_failure(error, grew)
                        handle.release()
            except (PlanError, OSError):
                pass
            finally:
                if handle is not None:
                    handle.release()
            # A failure before the upload is a try, as in `_push`; plan.lock is held here (D-11770).
            self._log_push(started, limit, exc, False, self._store_bytes())
            self.backup_result = {"pushed": False, "remote": remote, "error": one_line(error), **self._stale()}
            return False
        return ("push", handle, generation, remote, url, deadline, limit)

    def _server_write_push(self, marker: tuple) -> None:
        """The push of a write after plan.lock is free. A failed push never fails the write."""
        _kind, handle, generation, remote, url, deadline, limit = marker
        try:
            self._server_push(handle, generation, remote, url, deadline, limit, tracked=True, confirm=False)
            self.backup_result = {"pushed": True, "remote": remote}
        except (PlanError, BeadsError, OSError, ValueError) as exc:
            self.backup_result = {"pushed": False, "remote": remote, "error": one_line(exc), **self._stale()}

    def _server_push(self, handle: PushLock, generation, remote: str, url: str, deadline: float, limit: float, *,
                     tracked: bool, confirm: bool) -> str | None:
        """Push under the push lock, with plan.lock free (PLAN-STORY-853). Give the pushed data commit when `confirm`.

        The first push raises its error. After a good push, a write that came during it makes 1 more pass in a new
        plan.lock, inside the same deadline; an error of a pass goes only into the state file."""
        def left() -> float:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise CommandTimeout("backup reached its time limit; the push is not confirmed")
            return remaining
        first = True
        try:
            while True:
                # The bd push child holds the push lock, not plan.lock.
                self.backend.lock_fd = handle.descriptor
                size, started = self._store_bytes(), time.monotonic()
                try:
                    self.backend.push(remote, timeout=left())
                except (PlanError, BeadsError, OSError, ValueError) as exc:
                    error = self._timeout_error(exc, limit)
                    logged = False
                    if tracked:
                        # PLAN-STORY-960: only an automatic push (no confirm) grows its limit and counts as missed.
                        slow = isinstance(exc, (CommandTimeout, CheckTimeout))
                        grew = limit if slow and not confirm else None
                        try:
                            with self.state_lock():
                                self._record_failure(error, grew, count=not confirm)
                                # Decision 6 of PLAN-STORY-759: only a lock holder rotates the log (D-11768).
                                self._log_push(started, limit, exc, confirm, size)
                                logged = True
                                handle.release()
                        except (PlanError, OSError):
                            pass
                    if not logged:
                        # The push lock is still held here: the finally below frees it.
                        self._log_push(started, limit, exc, confirm, size)
                    if not first:
                        break
                    if error is exc:
                        raise
                    raise error from exc
                first = False
                took = time.monotonic() - started
                good = {"last_error": None, "failed_at": None, "failures": None, **GOOD_PUSH}
                if not tracked:
                    self._log_push(started, limit, None, confirm, size)
                    break
                with self.state_lock():
                    if self._generation() == generation:
                        self._save_state(pending=False, last_push_at=model.timestamp(), **good)
                        self._log_push(started, limit, None, confirm, size)
                        handle.release()
                        break
                    # A write came during the push: its data waits for the pass.
                    self._save_state(last_push_at=model.timestamp(), **good)
                self._log_push(started, limit, None, confirm, size)
                generation = self._server_pass(handle, deadline, took)
                if generation is None:
                    break
        finally:
            self.backend.lock_fd = None
            handle.release()
        if not confirm:
            return None
        env = git_environment()
        env.setdefault("GIT_SSH_COMMAND", "ssh -o BatchMode=yes")
        seen = capture(["git", "ls-remote", "--refs", url[4:], DATA_REF], cwd=self.source_root, env=env,
                       timeout=left())
        rows = [row.split() for row in seen.stdout.splitlines()]
        if seen.returncode or len(rows) != 1 or len(rows[0]) != 2 or rows[0][1] != DATA_REF:
            raise PlanError("backup push was not confirmed; the remote has no readable " + DATA_REF)
        return rows[0][0]

    def _server_pass(self, handle: PushLock, deadline: float, took: float):
        """Commit the data of the writes that came during a push, in a new plan.lock. Give the new generation, or None
        when no pass runs: the push lock is then free and `pending` stays for the next push. It never calls
        `Workspace.lock()` or `ensure_server()`. `took` is the time of the push before it: a pass with less time left would
        fail (PLAN-STORY-1183)."""
        left = deadline - time.monotonic()
        try:
            if left < max(MIN_PUSH_SECONDS, took):
                raise StoreBusy("too little time is left for 1 more push")
            self.backend.lock_fd = None
            self.backend.validate_local()
            with store_lock(self.beads_dir, timeout=min(ROUND_WAIT_SECONDS, left), command="backup push",
                            actor=self.named_actor, limit=lock_budget()) as descriptor:
                leftover = self.beads_dir / LEFTOVERS[0]
                if leftover.exists() or leftover.is_symlink():
                    raise PlanError(UNSHARE)
                self.backend.lock_fd = descriptor
                try:
                    self.backend.commit_pending(timeout=max(deadline - time.monotonic(), 0.001))
                    return self._generation()
                finally:
                    self.backend.lock_fd = None
        except StoreBusy:
            try:
                with self.state_lock():
                    handle.release()
            except (PlanError, OSError):
                pass
        except (PlanError, BeadsError, OSError, ValueError) as exc:
            try:
                with self.state_lock():
                    # The first push of this call sent data, so this is no missed push (PLAN-STORY-960 row 9).
                    self._record_failure(exc, count=False)
                    handle.release()
            except (PlanError, OSError):
                pass
        return None

    def _server_backup(self, remote: str, limit: float) -> dict:
        """A manual push in the server form: commit in plan.lock, then wait for the push lock inside the time limit."""
        started = time.monotonic()
        deadline = started + limit
        tracked = (self.config.get("backup") or {}).get("remote") == remote
        generation = None
        with self.lock():
            self.control()
            try:
                env = git_environment()
                env.setdefault("GIT_SSH_COMMAND", "ssh -o BatchMode=yes")
                url, added = self._remote_url(remote, env, max(deadline - time.monotonic(), 0.001))
                if tracked:
                    self._mark_pending()
                committed = self.backend.commit_pending(timeout=max(deadline - time.monotonic(), 0.001))
                if tracked:
                    generation = self._generation()
            except (PlanError, BeadsError, OSError, ValueError) as exc:
                error = self._timeout_error(exc, limit)
                if tracked:
                    try:
                        self._record_failure(error, count=False)
                    except (PlanError, OSError):
                        pass
                # plan.lock is held here, so the rotation is allowed (D-11777).
                self._log_push(started, limit, exc, True, self._store_bytes())
                if error is exc:
                    raise
                raise error from exc
        try:
            handle = push_lock(self.beads_dir, max(deadline - time.monotonic(), 0.0))
        except PushBusy:
            raise PlanError(BACKUP_BUSY) from None
        commit = self._server_push(handle, generation, remote, url, deadline, limit, tracked=tracked, confirm=True)
        return {"remote": remote, "url": scrub_url(url), "remote_added": added, "committed": committed,
                "data_commit": commit}

    def _push_due(self, block: dict) -> None:
        """The pause check and the push of an automatic push, inside the lock budget. The caller holds the lock."""
        # Do not hold the lock for 1 more failure; a later push sends all the data.
        if self._paused(block):
            return
        budget = lock_budget()
        held = time.monotonic() - self._locked_at
        if budget - held < MIN_PUSH_SECONDS:
            # The write and its push must free the lock inside the wait of another session (PLAN-STORY-675).
            self._skipped(block, f"the write held the store lock for {held:.0f} seconds, and less than "
                                 f"{MIN_PUSH_SECONDS:g} seconds of the lock budget ({budget:g} seconds) are left; "
                                 "a later push sends the data")
            return
        try:
            self._push(block["remote"], confirm=False, limit=min(backup_timeout(), budget - held))
            self.backup_result = {"pushed": True, "remote": block["remote"]}
        except (PlanError, BeadsError, OSError, ValueError) as exc:
            self.backup_result = {"pushed": False, "remote": block["remote"], "error": one_line(exc),
                                  **self._stale()}

    def _stale(self) -> dict:
        """The keys that make a stale backup visible in a write result (D-9251), and `missed` (PLAN-STORY-960)."""
        state = self.backup_state()
        return {"pending": state["pending"], "last_push_at": state["last_push_at"], "missed": state["missed"]}

    def _skipped(self, block: dict, detail: str, mark: bool = True, count: bool = True) -> None:
        """A skip is not a failed push: it saves `pending` only, and its error starts with SKIP_PREFIX. With `count`, it
        is 1 more missed push in the same state lock section (PLAN-STORY-960 row 7)."""
        if mark or count:
            try:
                with self.state_lock():
                    if mark:
                        self._mark_pending()
                    if count:
                        self._add_missed()
            except (PlanError, OSError):
                pass
        self.backup_result = {"pushed": False, "remote": block["remote"], "error": SKIP_PREFIX + detail,
                              **self._stale()}

    def _round_push(self) -> None:
        """The push at the end of a `github apply` round, in a new store lock (PLAN-STORY-752, D-9644, D-9648).

        It never fails the apply: a busy lock is a skip, and each other error goes into the result block only."""
        block = self.config.get("backup")
        time.sleep(YIELD_SECONDS)  # a session that waits for the lock gets it first
        try:
            self.backend.validate_local()
            with store_lock(self.beads_dir, timeout=ROUND_WAIT_SECONDS, command="round push", actor=self.named_actor,
                            limit=lock_budget()) as descriptor:
                leftover = self.beads_dir / LEFTOVERS[0]
                if leftover.exists() or leftover.is_symlink():
                    raise PlanError(UNSHARE)
                self._locked, self._control, self._in_round = True, None, True
                self._locked_at = time.monotonic()  # a new lock budget: the time of the apply does not cut the push
                self.backend.lock_fd = descriptor
                try:
                    self._push_due(block)
                finally:
                    self._locked, self._control, self._in_round = False, None, False
                    self.backend.lock_fd = None
        except StoreBusy:
            # No lock is held, and another session can have pushed in the yield. PLAN-STORY-960 row 7: count a missed
            # push only when the data is still pending, so a push of another session in the yield is not undone.
            try:
                with self.state_lock():
                    if self.backup_state()["pending"]:
                        self._add_missed()
            except (PlanError, OSError):
                pass
            self.backup_result = {"pushed": False, "remote": block["remote"],
                                  "error": SKIP_PREFIX + f"the store lock stayed busy for {ROUND_WAIT_SECONDS:g} seconds "
                                           "after the last part; a later push sends the data", **self._stale()}
        except (PlanError, BeadsError, OSError, ValueError) as exc:
            self.backup_result = {"pushed": False, "remote": block["remote"], "error": one_line(exc), **self._stale()}

    def _marker_change(self) -> None:
        """Change a store that Plan 0.17.16 or earlier moved to the server marker, in 1 step under the store lock
        (PLAN-STORY-903, D-10439). The order (a) marker, (b) embedded metadata.json, (c) no metadata.embedded.json keeps
        the form `server` at each step for a read with no lock."""
        beads = self.beads_dir
        if has_journal(beads) or not (beads / "dolt").is_dir():
            return
        metadata = beads / "metadata.json"
        saved = beads / "metadata.embedded.json"
        try:
            data = json.loads(metadata.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        if not isinstance(data, dict):
            return
        if data.get("dolt_mode") != "server":
            # A change that stopped after step (b): complete step (c).
            if has_marker(beads) and (saved.exists() or saved.is_symlink()):
                saved.unlink()
                self.store_form_change = "marker"
            return
        socket = data.get("dolt_server_socket")
        if not isinstance(socket, str) or not os.path.isabs(socket):
            return
        if not has_marker(beads):
            write_marker(beads / "dolt", Path(socket))
        content = None
        if saved.is_file() and not saved.is_symlink():
            try:
                if json.loads(saved.read_text(encoding="utf-8")) == _embedded_metadata(data):
                    content = saved.read_bytes()
            except (OSError, ValueError):
                content = None
        _write_bytes(metadata, content if content is not None else _embedded_metadata_bytes(data))
        saved.unlink(missing_ok=True)
        self.store_form_change = "marker"

    def hold_command(self) -> str:
        """The command words of the holder record (D-9978)."""
        for prefix in ("github-", "jira-", "server-"):
            if self.operation.startswith(prefix):
                return prefix[:-1] + " " + self.operation[len(prefix):]
        return self.operation

    def hold_limit(self) -> float | None:
        """The latest normal end of this holder in seconds from its start, or None when nothing bounds it (D-9980)."""
        # A `github apply` takes the store lock only for its short store holds (PLAN-STORY-985), so each hold has the
        # normal lock budget.
        if self.operation in ("migrate", "server-move"):
            return None
        if self.operation == "compact" and self.push_limit is not None:
            # PLAN-STORY-1191, step 1: 2 pushes, the copy and the join.
            return 2 * self.push_limit + LOCK_MARGIN + COMPACT_JOIN_SECONDS
        if self.operation == "backup" and self.push_limit is not None and self.backend.form != "server":
            # In the server form, the push of `backup` runs after the store lock (PLAN-STORY-853).
            return self.push_limit + LOCK_MARGIN
        return lock_budget()

    @contextmanager
    def lock(self):
        """Serialize the sessions of this machine on one store."""
        self.apply_complete = None
        round_due = False  # True: the embedded round push; a tuple: the server push after the lock (PLAN-STORY-853)
        moving = self.operation == "server-move"
        self.backend.validate_local(allow_move_journal=moving)
        with store_lock(self.beads_dir, command=self.hold_command(), actor=self.named_actor,
                        limit=self.hold_limit()) as descriptor:
            if not moving:
                self._marker_change()
                # Each start runs in plan.lock, so only 1 start runs at a time (PLAN-STORY-855, row 4).
                # The move starts and
                # stops its own servers.
                self.server_started = self.backend.ensure_server(self._restart_guard)
            leftover = self.beads_dir / LEFTOVERS[0]
            if leftover.exists() or leftover.is_symlink():
                raise PlanError(UNSHARE)
            self._locked, self._control, self._wrote = True, None, False
            self._locked_at = time.monotonic()  # the start of the lock budget (PLAN-STORY-675)
            # Each bd child holds the lock: it stays held until the last process of a stopped command ends.
            self.backend.lock_fd = descriptor
            deferred = self.operation in DEFERRED_COMMIT_OPERATIONS
            if deferred:
                self.backend.auto_commit = "off"
            try:
                yield
            except BaseException as exc:
                # An error commits the writes that the call made. A stop (an interrupt, an exit) ends at once: its writes
                # stay in the working set, and the next commit of any Plan command records them.
                if deferred and isinstance(exc, Exception):
                    self._commit_deferred()
                self._after_write(failed=True)
                raise
            else:
                if deferred:
                    self._commit_deferred()
                # The embedded form: the push runs inside the lock, because bd lets 1 process use the store at a time,
                # so a
                # push outside the lock would make the next call wait in bd, past its own limit (PLAN-STORY-675, E1 and
                # E2). A `github-apply` lock pushes no data: the call that completes the publication pushes after it
                # frees the lock, in a new lock (PLAN-STORY-752). The server form: the server lets each client write
                # during a push, so the push runs after the lock, under the push lock (PLAN-STORY-853).
                round_due = self._after_write(failed=False)
            finally:
                self._locked, self._control, self._wrote = False, None, False
                self.backend.lock_fd = None
                self.backend.auto_commit = "on"
        if isinstance(round_due, tuple):
            self._server_write_push(round_due)
        elif round_due:
            self._round_push()

    def part_due(self) -> bool:
        """The part push of PLAN-STORY-759 (D-11268): automatic push on, a `github apply` call, pending data, and a last
        good push that is missing, in the future, or older than PART_PUSH_AGE."""
        block = self.config.get("backup")
        if not (block and block.get("auto") and self.operation in DEFERRED_COMMIT_OPERATIONS):
            return False
        state = self.backup_state()
        if not state["pending"]:
            return False
        last = model.parse_time(state["last_push_at"])
        if last is None:
            return True
        age = (model.utcnow() - last).total_seconds()
        return not 0 <= age < PART_PUSH_AGE

    def part_end(self) -> None:
        """At the end of a `github apply` call that does not complete the publication, after its last store hold: 1 push
        when it is due (D-11267, D-11269). Each form uses its own push path; the push never fails the apply (D-11270)."""
        if self._locked or not self.part_due():
            return
        block = self.config["backup"]
        committed, complete = self.commit_result, self.apply_complete
        self.part_push = True
        try:
            with self.lock():
                self._wrote = True
        except (PlanError, BeadsError, OSError, ValueError) as exc:
            # A busy store or a failed hold is no failed push: the data stays pending for the next part (D-11270).
            self.backup_result = {"pushed": False, "remote": block["remote"],
                                  "error": SKIP_PREFIX + "the part push got no store hold: " + one_line(exc),
                                  **self._stale()}
        finally:
            self.part_push = False
            # The part push keeps the commit result and the result of the call (as the queue hold of _queue_full).
            self.commit_result, self.apply_complete = committed, complete

    @contextmanager
    def hold(self):
        """A short store hold of `github apply` (PLAN-STORY-985, D-11165): take `lock()` when no lock is held, else yield
        at once. Each hold of a deferred-commit operation makes 1 Dolt commit when it wrote."""
        if self._locked:
            yield
            return
        with self.lock():
            yield

    # PLAN-STORY-851: a read of the server form with no lock. ------------------------------------------------------

    def _lockless_ready(self) -> bool:
        """The gate of a read with no lock. It reads only files and the socket; it starts and writes nothing."""
        return self._lock_case() is None

    def _lock_case(self) -> str | None:
        """The case that sends a read to the store lock, or None when a read with no lock is possible. `list --no-lock`
        stops with this text (PLAN-STORY-1260)."""
        from . import server as dolt_server
        if self.backend.form != "server":
            return "the store has the embedded form"
        if has_journal(self.beads_dir):
            return "a store move runs or stopped before its end"
        compact_journal = self.beads_dir / COMPACT_JOURNAL  # also a journal that cannot be read (PLAN-STORY-1259)
        if compact_journal.exists() or compact_journal.is_symlink():
            return "a compact run is not complete"
        path = self.beads_dir / LEFTOVERS[0]
        if path.exists() or path.is_symlink():
            return "a leftover of unshare is there"
        record = dolt_server.read_record(self.beads_dir)
        if record is None:
            return "the server record is missing"
        if record.get("auth") != "password":
            return "the server record has no password login"
        try:
            if dolt_server.read_password(self.backend.server_data) is None:
                return "the server password file is missing"
        except dolt_server.ServerError:
            return "the server password file cannot be read"
        if self.operation == "github-preview" and not self._epoch_files_safe():
            return "the lock files are not safe"
        if not dolt_server.answers(self.backend.socket_path()):
            return "no store server answers"
        return None

    def _epoch_files_safe(self) -> bool:
        """PLAN-STORY-982 (D-11031): the lock epoch can be read only when plan-lock is a folder (or absent) and its
        holder record and waits file are not symbolic links."""
        folder = self.beads_dir.resolve() / WAITS_FOLDER
        try:
            found = os.lstat(folder)
        except FileNotFoundError:
            return True
        except OSError:
            return False
        if not stat.S_ISDIR(found.st_mode):
            return False
        return not any((folder / name).is_symlink() for name in (HOLDER_FILE, WAITS_FILE))

    def _lock_epoch(self):
        """PLAN-STORY-982 (D-11030): the inode and size of waits.jsonl. A holder record means a held lock: a new try."""
        folder = self.beads_dir.resolve() / WAITS_FOLDER
        try:
            os.lstat(folder / HOLDER_FILE)
        except FileNotFoundError:
            pass
        else:
            raise PlanError("the store lock is held; the lockless read tries again")
        try:
            found = os.lstat(folder / WAITS_FILE)
        except FileNotFoundError:
            return None
        return found.st_ino, found.st_size

    def epoch_take(self, take):
        """Run `take()` between 2 reads of the lock epoch, with no check in the lock (PLAN-STORY-982, D-11030).
        A lock that was held during `take()` gives a PlanError, so `read` tries again."""
        if self._locked:
            return take()
        before = self._lock_epoch()
        result = take()
        if self._lock_epoch() != before:
            raise PlanError("the store lock was taken during the lockless read; the read tries again")
        return result

    def read(self, take, *, sleep=time.sleep, clock=time.monotonic):
        """Give `take()`, the snapshot step of a read. In the server form, a read takes no lock and tries again when it
        sees a write in the middle; when its time ends, it reads on the locked path
        (PLAN-STORY-851, D-10163, D-10164). With `no_lock` (`list --no-lock`, PLAN-STORY-1260), it never takes the lock:
        it stops with the case that sends each other read to the lock."""
        limit = read_retry()
        if self.operation not in READ_COMMANDS:
            case: str | None = "this command is not a read"
        elif limit <= 0:
            case = "PLAN_READ_RETRY is 0"
        else:
            case = self._lock_case()
        if case is None:
            self.backend.validate_local()
            start, first = clock(), True
            while True:
                self.backend.read_only = True
                try:
                    return take()
                except (PlanError, BeadsError) as exc:
                    last = one_line(exc)
                finally:
                    self.backend.read_only = False
                if not first and clock() - start >= limit:
                    case = f"the retry time ended; the last error: {last}"
                    break
                first = False
                sleep(READ_RETRY_PAUSE)
                case = self._lock_case()
                if case is not None:
                    break
        if self.no_lock:
            raise PlanError(f"no read without the store lock: {case}")
        with self.lock():
            return take()

    # PLAN-STORY-855: the server store. ----------------------------------------------------------------------------

    def server_status(self) -> dict:
        """No lock, no store read, no start."""
        return {"workspace_id": self.id, "form": self.backend.form, "marker": has_marker(self.beads_dir),
                **self.backend.server_status()}

    def lock_waits(self, hours: int) -> dict:
        """The report of the lock waits (D-10138): no lock, no Beads call, no start. It writes nothing."""
        rows, bad = _read_waits(self.beads_dir)
        since = time.time() - hours * 3600
        window = []
        for call in rows:
            if call["arrived"] < since:
                continue
            end = call["took"] if call["result"] == "took" else call["left"]
            passes = sum(1 for x in rows
                         if x["arrived"] > call["arrived"] and x["took"] is not None and x["took"] < end)
            window.append({**call, "wait": max(end - call["arrived"], 0.0), "passes": passes,
                           "push": call["command"] == "round push"})
        busy = [c for c in window if c["result"] == "busy" and not c["push"]]
        counted = [c for c in window if not c["push"]]
        waits = sorted(c["wait"] for c in window)
        p90 = waits[min(len(waits) - 1, math.ceil(0.9 * len(waits)) - 1)] if waits else 0.0
        actors: dict = {}
        for call in window:
            row = actors.setdefault(call["actor"], {"actor": call["actor"], "calls": 0, "busy": 0, "max_wait": 0.0})
            row["calls"] += 1
            row["busy"] += call["result"] == "busy" and not call["push"]
            row["max_wait"] = max(row["max_wait"], round(call["wait"], 1))
        worst = sorted(window, key=lambda c: (-c["passes"], -c["wait"]))[:10]
        return {"workspace_id": self.id, "hours": hours, "calls": len(window),
                "took": sum(c["result"] == "took" for c in window), "busy": len(busy),
                "round_push_skips": sum(c["push"] and c["result"] == "busy" for c in window), "bad_lines": bad,
                "wait": {"max": round(waits[-1], 1) if waits else 0.0, "p90": round(p90, 1)},
                "passes": {"max": max((c["passes"] for c in window), default=0),
                           "calls_passed_5_or_more": sum(c["passes"] >= 5 for c in window)},
                "busy_after_pass": sum(c["passes"] >= 1 for c in busy),
                "starvation": any(c["passes"] >= 5 or (c["result"] == "busy" and c["passes"] >= 1) for c in counted),
                "actors": sorted(actors.values(), key=lambda r: (-r["busy"], -r["calls"])),
                "worst": [{"arrived": _clock(c["arrived"]), "command": c["command"], "actor": c["actor"],
                           "wait": round(c["wait"], 1), "passes": c["passes"], "result": c["result"]} for c in worst]}

    def _restart_guard(self) -> PushLock:
        """The restart of a server that answers takes the push lock with no wait, so it never stops the server during a
        backup push (PLAN-STORY-853, row 9). The caller frees it after the new server answers or the start fails."""
        try:
            return push_lock(self.beads_dir, 0)
        except PushBusy:
            raise PlanError(RESTART_BUSY) from None

    def stop_server(self) -> dict:
        """Wait for a push that runs, then take plan.lock directly, so nothing starts and no command runs during the
        stop.
        The lock order: plan-push.lock before plan.lock (PLAN-STORY-853)."""
        self.backend.validate_local()
        try:
            handle = push_lock(self.beads_dir, backup_max_timeout())  # PLAN-STORY-960 row 11
        except PushBusy:
            raise PlanError(STOP_BUSY) from None
        with handle:
            with store_lock(self.beads_dir, command="server stop", actor=self.named_actor, limit=lock_budget()):
                return {"workspace_id": self.id, **self.backend.stop_server()}

    def _git_status(self) -> str:
        # The move writes only in the Beads directory, so the compare leaves it out.
        command = ["git", "status", "--porcelain", "--", "."]
        try:
            inside = self.beads_dir.resolve().relative_to(Path(self.source_root).resolve())
            command.append(":(exclude)" + inside.as_posix())
        except ValueError:
            pass
        result = capture(command, cwd=self.source_root, env=git_environment(), timeout=120)
        if result.returncode:
            raise PlanError("git status of the source root failed; the move did not start")
        return result.stdout

    @staticmethod
    def _view(backend, timeout: float) -> dict:
        issues = {issue["id"]: issue for issue in backend.issues()}
        return {"issues": issues, "remotes": backend.remotes(timeout=timeout),
                "head": backend.head_commit(timeout=timeout)}

    @staticmethod
    def _differences(before: dict, after: dict) -> list[str]:
        """Give only IDs and part names, never values: a view holds claim tokens."""
        found = [name for name in ("head", "remotes") if before[name] != after[name]]
        ids = sorted(set(before["issues"]) | set(after["issues"]))
        found += [identifier for identifier in ids
                  if json.dumps(before["issues"].get(identifier), sort_keys=True)
                  != json.dumps(after["issues"].get(identifier), sort_keys=True)]
        return found

    def _move_rollback(self) -> None:
        """Give back the embedded store: stop the live server, move the data back, put back metadata.json."""
        from . import server as dolt_server
        beads = self.beads_dir
        live = self.backend.socket_path() if self.backend.form == "server" else beads / dolt_server.SOCKET
        info = dolt_server.read_record(beads) or {}
        pid = info.get("pid")
        if isinstance(pid, int) and pid > 1:
            args = dolt_server.arguments(pid)
            if "dolt" in args and "sql-server" in args and str(live) in args:
                dolt_server.stop_pid(pid)
        dolt_server.remove_records(beads)
        data = beads / "dolt"
        if data.is_dir() and not data.is_symlink():
            target = beads / MOVE_FOLDER / ".beads" / "dolt"
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.exists():
                raise PlanError("the rollback cannot move the dolt folder back: plan-move/.beads/dolt is there; "
                                "the journal stays")
            os.rename(data, target)
        saved = beads / "metadata.embedded.json"
        if saved.is_file():
            _copy_file(saved, beads / "metadata.json")
        for path in journal_paths(beads):
            path.unlink(missing_ok=True)

    def move_to_server(self, timeout: float = 1800) -> dict:
        """Move the store from the embedded form to the server form, 1 time, with the team stopped (PLAN-STORY-855)."""
        from . import server as dolt_server
        beads = self.beads_dir
        with self.lock():
            if has_journal(beads):
                self._move_rollback()
                raise PlanError("a stopped move was rolled back; the store is embedded; run server move again")
            if self.backend.form == "server":
                raise PlanError("the store is already a server store; nothing was moved")
            folder = private_folder(beads, dolt_server.SERVER_FOLDER)
            if folder is None:
                raise PlanError("Plan cannot make the folder plan-server in the Beads directory; remove a file or a "
                                "symbolic link with that name, then run server move again; nothing was moved")
            dolt_server.migrate(beads)
            self.backend.check_dolt()
            if any(record.get("pending") for record in self.records(allow_incomplete=True)):
                raise PlanError("a record has an unfinished write; run recover first; nothing was moved")
            if (beads / "dolt").exists() or (beads / "dolt").is_symlink():
                raise PlanError("the Beads directory already has a dolt folder; nothing was moved")
            stage = beads / MOVE_FOLDER
            if stage.exists():
                raise PlanError("plan-move is in the Beads directory from an earlier move; remove it, "
                                "then run server move "
                                "again; nothing was moved")
            self.backend.timeout = timeout
            # 2 and 3: commit, then read the "before" view.
            self.backend.commit_pending(timeout=timeout, message="Plan server move")
            info = self.backend.info()
            database = self.backend._read_metadata().get("dolt_database")
            prefix = (info.get("config") or {}).get("issue_prefix") or info.get("issue_prefix")
            if not isinstance(database, str) or not database or not isinstance(prefix, str) or not prefix:
                raise PlanError("the store does not give its database name and prefix; nothing was moved")
            before = self._view(self.backend, timeout)
            git_before = self._git_status()
            # 4: the backup of the embedded store.
            stage.mkdir(mode=0o700)
            # Git does not ignore plan-move/init-data/plan-server.password (PLAN-STORY-869, E5).
            (stage / ".gitignore").write_text("*\n", encoding="utf-8")
            self.backend.backup_to(stage / "backup", timeout=timeout)
            # 5: the staging server store.
            stage_beads = stage / ".beads"
            stage_beads.mkdir(mode=0o700)
            sock = beads / MOVE_SOCKET
            stage_data = stage / "init-data"
            staging = Beads(stage_beads, binary=self.backend.binary, actor=self.actor, timeout=timeout)
            staging.server_data = stage_data
            started = None
            try:
                started = dolt_server.start(stage_beads, stage_data, sock, self.backend.server_environment(),
                                            self.backend.dolt, record=False)
                staging.init_server(sock, database, prefix, timeout=timeout)
                staging.restore_from(stage / "backup", timeout=timeout)
                saved = staging.remotes(timeout=timeout)
                for name, url in before["remotes"].items():
                    if saved.get(name) != url:
                        staging.add_remote(name, url)
                # 6: compare.
                after = self._view(staging, timeout)
                differences = self._differences(before, after)
                if self._git_status() != git_before:
                    differences.append("git status of the source root")
            except dolt_server.ServerError as exc:
                raise PlanError(str(exc)) from exc
            finally:
                if started:
                    dolt_server.stop_pid(started["pid"])
                sock.unlink(missing_ok=True)
            if differences:
                raise PlanError("the moved store does not match; the live store did not change; see plan-move in the "
                                "Beads directory (differences: " + ", ".join(differences[:20]) + ")")
            empty = stage_beads / "dolt"
            if empty.is_dir() and not any(empty.iterdir()):
                empty.rmdir()
            os.rename(stage_data, stage_beads / "dolt")
            # The server form goes in the ignored data folder; the tracked metadata.json does not change (D-10440).
            write_marker(stage_beads / "dolt", beads / dolt_server.SOCKET)
            # 7: the switch: the rename of the data with its marker.
            atomic_json(folder / MOVE_JOURNAL_FILE, {"phase": "switch"})
            try:
                os.rename(stage_beads / "dolt", beads / "dolt")
                self.server_started = self.backend.ensure_server()
                again = self._view(self.backend, timeout)
                differences = self._differences(before, again)
                if differences:
                    raise PlanError("the moved store does not match after the switch; the move was rolled back "
                                    "(differences: " + ", ".join(differences[:20]) + ")")
                # 8: the store form in the control record.
                control = self.control()
                control["store_form"] = {"form": "server", "moved_at": model.timestamp()}
                self.save_control(control)
            except Exception:
                self._move_rollback()
                raise
            (folder / MOVE_JOURNAL_FILE).unlink()
            count = len([identifier for identifier in before["issues"] if identifier != self.control_id])
        # 9: the push of a person, after the lock.
        server = self.server_started or {}
        result = {"workspace_id": self.id, "moved": True, "records": count, "head_before": before["head"],
                  "server": {key: server.get(key) for key in ("port", "bind", "socket")}}
        if (self.config.get("backup") or {}).get("remote"):
            try:
                pushed = self.backup(timeout=timeout)
                result["backup"] = {"pushed": True, "remote": pushed["remote"], "data_commit": pushed["data_commit"]}
            except (PlanError, BeadsError, OSError, ValueError) as exc:
                result["backup"] = {"pushed": False, "error": one_line(exc)}
        else:
            result["backup"] = {"pushed": False, "error": "the profile has no backup remote"}
        return result

    def _commit_deferred(self) -> None:
        """Make the 1 Dolt commit of a deferred-commit lock. A failed commit never fails the operation: each write is
        durable in the working set, and the next commit of any Plan command (or the backup push) records it."""
        self.commit_result = None
        self.backend.auto_commit = "on"  # each later store write of the call (and the round push) commits as in each other command
        if not self._wrote:
            return
        try:
            self.commit_result = {"committed": self.backend.commit_pending(
                message=JIRA_COMMIT_MESSAGE if self.operation == "jira-apply" else PART_COMMIT_MESSAGE)}
        except (PlanError, BeadsError, OSError, ValueError) as exc:
            self.commit_result = {"committed": False, "error": one_line(exc)}

    def control(self) -> dict:
        # Each Plan writer holds the store lock, so one read is valid until the lock ends.
        if self._locked and self._control is not None:
            return copy.deepcopy(self._control)
        issue = self.backend.get(self.control_id)
        data = _metadata(issue).get("plan_workspace")
        if isinstance(data, dict) and data.get("id") == self.id and (data.get("schema_version") == 2 or "sharing" in data):
            raise PlanError(UNSHARE)
        if (not isinstance(data, dict) or type(data.get("schema_version")) is not int
                or data.get("schema_version") != 1 or data.get("id") != self.id):
            raise PlanError("selected store identity does not match the profile; no fallback was selected")
        if self._locked:
            self._control = copy.deepcopy(data)
        return copy.deepcopy(data)

    def save_control(self, data: dict) -> None:
        self._control, self._wrote = None, True
        self.backend.update(self.control_id, {"metadata": {"plan_workspace": data}})
        if self.control() != data:
            raise PlanError("workspace checkpoint did not match its read-back; outcome is not confirmed")

    def records(self, allow_incomplete: bool = False, *, issues: list[dict] | None = None) -> list[dict]:
        """Read and check each record. `issues` is one store read that the caller made in the same lock."""
        control = self.control()
        importing = control.get("import_state")
        if not allow_incomplete and importing and importing.get("status") != "complete":
            raise PlanError("roadmap import is incomplete; resume the same migration before using this workspace")
        result = []
        if issues is None:
            issues = self.backend.issues()
        by_id = {issue["id"]: issue for issue in issues}
        for issue in issues:
            record = _metadata(issue).get("plan")
            if record is None:
                continue
            if not isinstance(record, dict) or record.get("schema_version") != 1 or record.get("workspace_id") != self.id:
                raise PlanError("a Plan record belongs to an unsupported or different workspace")
            record = copy.deepcopy(record)
            errors = model.shape_errors([record])
            if errors:
                raise PlanError("invalid Plan record: " + "; ".join(errors))
            record["native_id"] = issue["id"]
            if self.heal_cases(record, issue):
                # Beads trims the ends of a title on update. Give the Beads text;
                # a read writes nothing, and the next locked write saves it.
                record["heal"] = {"field": "title", "old": record["fields"]["title"], "new": issue["title"]}
                record["fields"]["title"] = issue["title"]
            if not allow_incomplete and record.get("pending"):
                raise PlanError(f"{record.get('id')}: a write is incomplete; run recover before further work")
            if not allow_incomplete:
                if different := self.field_differences(record, issue):
                    # A difference stops only the calls of this record (PLAN-STORY-959, row 9). The mark is not saved.
                    record["drift"] = different
            result.append(record)
        result = model.Records(sorted(result, key=lambda record: record["id"]))
        if not allow_incomplete:
            errors, _warnings = model.validate(result, control.get("retired_ids") or [])
            if errors:
                raise PlanError("workspace graph is invalid: " + "; ".join(errors))
            for record in result:
                if not self.edges_match(record, result, by_id[record["native_id"]].get("dependencies", [])):
                    record.setdefault("drift", []).append("relationships")
            self.drift_warnings.update({record["id"]: self.drift_message(record["id"], field)
                                        for record in result for field in record.get("drift", [])[:1]})
        return result

    @staticmethod
    def drift_message(identifier: str, field: str) -> str:
        if field == "relationships":
            return f"{identifier}: native relationships differ from Plan data; use recover to restore them"
        return f"{identifier}: native {field} differs from Plan data; use recover to restore the recorded projection"

    def native_id(self, logical_id: str) -> str:
        # The workspace control was allocated by Beads, so it supplies the native
        # prefix rather than guessing that the caller's repository uses 'plan'.
        prefix, separator, _suffix = self.control_id.rpartition("-")
        if not separator or not prefix:
            raise PlanError("cannot determine the selected store's native ID prefix")
        token = hashlib.sha256((self.id + "\0" + logical_id).encode()).hexdigest()[:16]
        return prefix + "-" + token

    @staticmethod
    def projection(record: dict) -> dict:
        fields = record["fields"]
        kind = fields["type"]
        state = fields.get("state", "backlog")
        native_type = kind.lower() if kind in {*model.WORK_TYPES, "Milestone"} else "task"
        status = "closed" if state in model.CLOSED or fields.get("status") == "deprecated" else (
            "blocked" if state == "blocked" else "in_progress" if state in {"claimed", "in_progress", "in_review"} else "open")
        return {"title": fields["title"], "issue_type": native_type, "status": status,
                "assignee": fields.get("owner") or "", "description": record["body"]}

    def field_differences(self, record: dict, issue: dict) -> list[str]:
        healed = self.heal_cases(record, issue)
        return [field for field, wanted in self.projection(record).items()
                if field not in healed
                and (issue.get(field) or ("" if field in {"description", "assignee"} else None)) != wanted]

    @staticmethod
    def heal_cases(record: dict, issue: dict) -> list[str]:
        """Give ["title"] when Beads holds the Plan title with its ends trimmed.

        This is the change that `bd update --title` makes. A difference of inner
        whitespace, or an end space in Beads only, is not a heal case.
        """
        wanted = record["fields"].get("title")
        observed = issue.get("title")
        if isinstance(wanted, str) and isinstance(observed, str) and observed != wanted and observed == wanted.strip():
            return ["title"]
        return []

    def heal_event(self, record: dict) -> dict:
        heal = record["heal"]
        return {"action": "heal", "field": heal["field"], "old": heal["old"], "new": heal["new"],
                "actor": self.actor, "at": model.timestamp()}

    def native_edges(self, record: dict, records: list[dict]) -> list[dict]:
        # Beads permits one edge per target and gives native blockers different
        # rules. Keep exact typed edges in Plan metadata, and a browseable native
        # hierarchy plus non-blocking links. Plan computes all readiness rules.
        targets = {}
        for relation, target in model.relations(record):
            if relation == "traces":
                continue
            other = model.resolve(records, target)
            native_id = other.get("native_id") or self.native_id(other["id"])
            if native_id not in targets or relation == "parent":
                targets[native_id] = "parent-child" if relation == "parent" else "related"
        return [{"depends_on_id": target, "type": kind} for target, kind in sorted(targets.items())]

    def _native(self, record: dict) -> dict:
        data = copy.deepcopy(record)
        data.pop("native_id", None)
        data.pop("heal", None)
        data.pop("drift", None)
        if "title" in data.get("fields", {}):
            data["fields"]["title"] = model.normalize_title(data["fields"]["title"])
            record = {**record, "fields": {**record["fields"], "title": data["fields"]["title"]}}
        data["schema_version"] = 1
        data["workspace_id"] = self.id
        return {"id": record.get("native_id") or self.native_id(record["id"]), **self.projection(record),
                "metadata": {"plan": data}, "labels": ["plan:item", "plan:type:" + record["fields"]["type"].lower()]}

    def _update_native(self, native: dict) -> None:
        fields = {key: value for key, value in native.items() if key not in {"id", "labels"}}
        closing = fields.get("status") == "closed"
        if closing:
            fields.pop("status")
        self.backend.update(native["id"], fields)
        if closing:
            # Product permits parent completion with open children as a warning.
            # Never combine this close override with an ownership change.
            self.backend.update(native["id"], {"status": "closed", "force_close": True})

    def commit(self, record: dict, records: list[dict], event: dict, *, creating: bool = False) -> dict:
        """Save a recoverable intent, project its edges, then record completion.

        The caller holds the workspace lock. A failed projection remains
        visible as pending; no ordinary operation can treat it as accepted work.
        """
        self._wrote = True
        candidate = copy.deepcopy(record)
        if heal := candidate.pop("heal", None):
            candidate.setdefault("events", []).append(self.heal_event({"heal": heal}))
            from . import queue
            queue.stale(self)  # a heal makes the queue stale (PLAN-STORY-988 decision 3d)
        _normalize_title(candidate)
        candidate["revision"] = record.get("revision", 0) + 1
        candidate["pending"] = event
        candidate["schema_version"] = 1
        candidate["workspace_id"] = self.id
        candidate["native_id"] = record.get("native_id") or self.native_id(record["id"])
        native = self._native(candidate)
        if creating:
            self.backend.create(native)
        else:
            self._update_native(native)
        desired = [candidate if other["id"] == candidate["id"] else other for other in records]
        if creating:
            desired.append(candidate)
        return self.finish(candidate, desired)

    def edges_match(self, record: dict, records: list[dict], actual: list[dict]) -> bool:
        wanted = {(edge["depends_on_id"], edge["type"]) for edge in self.native_edges(record, records)}
        try:
            observed = {(edge["depends_on_id"], edge["type"]) for edge in actual}
        except (KeyError, TypeError) as exc:
            raise PlanError("Beads returned invalid relationships") from exc
        return observed == wanted

    def check_edges(self, record: dict, records: list[dict], actual: list[dict]) -> None:
        if not self.edges_match(record, records, actual):
            raise PlanError(f"{record['id']}: native relationships differ from Plan data; use recover to restore them")

    def finish(self, record: dict, records: list[dict]) -> dict:
        self._wrote = True
        records = records if isinstance(records, model.Records) else model.Records(records)
        unchanged = self.backend.set_dependencies(record["native_id"], self.native_edges(record, records))
        # After a change, read the edges again. Without a change, check the edges that Beads reported.
        actual = unchanged if unchanged is not None else self.backend.dependencies(record["native_id"])
        self.check_edges(record, records, actual)
        finished = copy.deepcopy(record)
        _normalize_title(finished)
        event = finished.pop("pending", None)
        if event:
            finished.setdefault("events", []).append(event)
        native = self._native(finished)
        self._update_native(native)
        observed_issue = self.backend.get(finished["native_id"])
        observed = _metadata(observed_issue).get("plan")
        expected = native["metadata"]["plan"]
        if different := self.field_differences(finished, observed_issue):
            raise PlanError(f"Beads read-back of {different[0]} did not match; outcome is not confirmed")
        if observed != expected:
            raise PlanError("Beads read-back did not match the operation; outcome is not confirmed")
        from . import queue  # PLAN-STORY-988 decision 3a: the queue entries of the written record and its affected set
        queue.update(self, finished, [finished if other["id"] == finished["id"] else other for other in records])
        return finished

    def recover(self) -> list[str]:
        from . import queue
        queue.stale(self)  # a recover writes records outside an operation (PLAN-STORY-988 decision 3d)
        records = self.records(allow_incomplete=True)
        importing = self.control().get("import_state")
        if importing and importing.get("status") != "complete":
            raise PlanError("resume migrate --apply for an incomplete import; recover does not guess missing source data")
        by_id = {issue["id"]: issue for issue in self.backend.issues()}
        fixed = []
        for record in records:
            issue = by_id[record["native_id"]]
            # Repair only a record with an unfinished write or a changed native projection.
            if (record.get("pending") or record.get("heal") or self.field_differences(record, issue)
                    or not self.edges_match(record, records, issue.get("dependencies", []))):
                if heal := record.pop("heal", None):
                    record.setdefault("events", []).append(self.heal_event({"heal": heal}))
                self.finish(record, records)
                fixed.append(record["id"])
        return fixed
