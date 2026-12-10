"""The live artifact of the sofa Board (slice F of the spec
`docs/superpowers/specs/2026-12-02-sofa-board-is-a-product-dashboard-with-its-own-server-and-live-artifact-design.md`,
section 4.6, as changed on 2026-12-06). The standard library only. `sofa-board live-shell`, `live-data` and `live-stop` are
its command line.

The artifact is published from files. A team session and a person's session have no `ArtifactData` tool (D-9895), and the
`db` tool of the claude-artifacts server takes the data inline: a Board of 500 KB costs about 150k output tokens. The
`publish_files` tool sends files from disk, and an artifact page may fetch the files beside it, so a refresh replaces
`data.json` and costs no token for the data. The spike of 2026-12-06 showed that an open page, with no reload, reads the
`data.json` of a later publish.

`live-shell` writes the page (`index.html`, the adapter `artifact`: it fetches `data.json` and `live.json` each 30 seconds).
`live-data` writes `data.json` (the data text) and `state.json` (what the writer keeps). `live-stop` writes `live.json`,
the file that makes the page say that it is not live since a time.

Two digests:

- `digest` is the digest of the data text of this write. It changes at each write, because the text holds the stamp `asOf`.
- `change` is the digest of the data with the stamps left out (`sofa_board_serve.stable`). It changes only when the
  content changes. The writer keeps it as `since`: a tick with the same `change` writes nothing (exit 3) while the last
  write is younger than `QUIET_MINUTES`. After that the data is written again with a new stamp, so the page does not show
  a quiet Board as stale (it marks data older than 2 hours on the artifact).
"""
import datetime as dt
import importlib.machinery
import importlib.util
import json
import os
import signal
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.realpath(__file__))
QUIET_MINUTES = 30
FORECAST_LIMIT = 900  # seconds; the limit of 1 forecast-job child (PLAN-STORY-943)
MEMO_FILE = "board-live-memo.json"
JOB_FILE = "board-live-forecast-job.json"
LOCK_FILE = "board-live-forecast.lock"
LOCK_GRACE = 10  # seconds; an empty lock younger than this is live (PLAN-STORY-1007)


def _load(name, file):
    loader = importlib.machinery.SourceFileLoader(name, os.path.join(HERE, file))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader(name, loader))
    loader.exec_module(module)
    return module


sofa_live = _load("sofa_live", "sofa_live.py")
sofa_board = _load("sofa_board", "sofa_board.py")
sofa_board_serve = _load("sofa_board_serve", "sofa_board_serve.py")


def change_digest(data):
    """The digest of DATA with its stamps left out."""
    return sofa_live.digest16(json.dumps(sofa_board_serve.stable(data), sort_keys=True))


def shell_page(now=None):
    """The page of the live artifact: the template with the adapter `artifact` and no data. The page holds only a stamp of
    its own build; the data comes from the `data.json` beside it."""
    now = now or dt.datetime.now(dt.timezone.utc)
    return sofa_board.build_page({"asOf": now.isoformat(), "mainHead": "0000000", "title": "Board"}, adapter="artifact")


def parse_since(since, since_at):
    """`(change digest, time of the last write)` from the options. A time that is not an ISO time with an offset is None."""
    when = None
    if since_at:
        try:
            when = dt.datetime.fromisoformat(since_at)
        except ValueError:
            when = None
        if when is not None and when.tzinfo is None:
            when = None
    return (since or None), when


def unchanged(change, since, since_at, now, quiet_minutes=QUIET_MINUTES):
    """True when nothing needs a write: CHANGE is SINCE, and the last write (SINCE_AT) is younger than QUIET_MINUTES. With
    no time of the last write the same digest is enough."""
    if not since or change != since:
        return False
    if since_at is None:
        return True
    return (now - since_at) < dt.timedelta(minutes=quiet_minutes)


def write_live(out_dir, data, change, now=None):
    """Write `data.json` and `state.json` of DATA into OUT_DIR, and return the state. Files of an earlier write in OUT_DIR
    (also the parts of the earlier design) are removed first, so the folder holds exactly the files of this write."""
    now = now or dt.datetime.now(dt.timezone.utc)
    text = sofa_board.data_lines(data)
    os.makedirs(out_dir, exist_ok=True)
    for name in os.listdir(out_dir):
        if name in ("data.json", "state.json") or (name.startswith("part-") and name.endswith(".json")):
            os.unlink(os.path.join(out_dir, name))
    with open(os.path.join(out_dir, "data.json"), "w", encoding="utf-8") as f:
        f.write(text)
    state = {"taken_at": now.isoformat(), "as_of": data.get("asOf"), "main_head": data.get("mainHead"),
             "digest": sofa_live.digest16(text), "change": change, "bytes": len(text.encode("utf-8"))}
    with open(os.path.join(out_dir, "state.json"), "w", encoding="utf-8") as f:
        json.dump(state, f, sort_keys=True)
    return state


def write_stop(path, now=None):
    """Write `live.json`, `{"stopped_at": <ISO time with an offset>}`, to PATH. The page says that it is not live since then."""
    now = now or dt.datetime.now(dt.timezone.utc)
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"stopped_at": now.isoformat(timespec="seconds")}, f)


def load_memo(path):
    """The forecast memo that an earlier run saved at PATH, or an empty one. A file that is missing or not a JSON object
    is an empty memo, because the memo is only a cache."""
    try:
        with open(path, encoding="utf-8") as f:
            memo = json.load(f)
    except (OSError, ValueError):
        return {}
    return memo if isinstance(memo, dict) else {}


def save_memo(path, memo):
    """Save the forecast memo through a temporary file (mode 600). A failure is not an error: the next run builds it again."""
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = "%s.%d.tmp" % (path, os.getpid())
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(memo, f, sort_keys=True)
        os.replace(tmp, path)
    except OSError:
        pass


def load_prs(path, good):
    """The PR nodes that an earlier run saved at PATH, or an empty list. A file that is missing, not JSON, or not a list
    of nodes that GOOD accepts gives an empty list, so the run does a full read: the file is only a cache."""
    try:
        with open(path, encoding="utf-8") as f:
            nodes = json.load(f)
    except (OSError, ValueError):
        return []
    if not isinstance(nodes, list) or not all(isinstance(n, dict) and good(n) for n in nodes):
        return []
    return nodes


def save_prs(path, nodes):
    """Save the PR nodes through a temporary file (mode 600). A failure is not an error: the next run does a full read."""
    save_memo(path, list(nodes))


# The forecast out of the tick (PLAN-STORY-943, D-11139, D-11256). On a memo miss, `live-data` writes the job file and
# starts 1 detached `sofa-board forecast-job` child. The child runs the forecast, writes the memo, and runs the newest job
# again when the job file changed during its run. Only the child writes the memo.

def _sofa(root, name):
    return os.path.join(root, ".sofa", name)


def _write_private(path, value):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = "%s.%d.tmp" % (path, os.getpid())
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(value, f, sort_keys=True, default=str)
    os.replace(tmp, path)


def job_args(args):
    """The forecast args as JSON values: `now` (item 5) is ISO text."""
    args = list(args)
    args[5] = args[5].isoformat()
    return args


def args_from_job(args):
    """The forecast args of a job file: `now` back to a `datetime`."""
    args = list(args)
    args[5] = dt.datetime.fromisoformat(args[5])
    return tuple(args)


def lock_live(path, limit=FORECAST_LIMIT, now=None):
    """True when the lock at PATH belongs to a child that runs: its pid is alive and the file is younger than LIMIT + 60
    seconds. A stale lock is removed."""
    try:
        age = (now or time.time()) - os.stat(path).st_mtime
        with open(path, encoding="utf-8") as f:
            text = f.read().strip()
    except FileNotFoundError:
        return False
    except OSError:
        text, age = "x", 0
    if not text and age < LOCK_GRACE:
        return True  # a new child made the lock and did not write its pid yet (PLAN-STORY-1007)
    try:
        pid = int(text or 0)
    except ValueError:
        pid = 0
    alive = pid > 0
    if alive:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            alive = False
        except PermissionError:
            pass
    if alive and age <= limit + 60:
        return True
    try:
        os.remove(path)
    except OSError:
        pass
    return False


def _spawn(root):
    subprocess.Popen([sys.executable, os.path.join(HERE, "sofa-board"), "--repo", root, "forecast-job"],
                     start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, close_fds=True)


def start_forecast_job(root, key, args, spawn=None, limit=FORECAST_LIMIT):
    """The `forecast_later` of `live-data`: write the job file, and start 1 child when no child runs. It does not wait.
    A failure is not an error: the page shows the last forecast, and the next miss tries again."""
    try:
        _write_private(_sofa(root, JOB_FILE), {"key": key, "args": job_args(args)})
        if not lock_live(_sofa(root, LOCK_FILE), limit):
            (spawn or _spawn)(root)
    except (OSError, ValueError, TypeError):
        pass


class ForecastLimit(Exception):
    """The forecast-job child passed its limit."""


def _alarm(signum, frame):
    raise ForecastLimit()


def _take_lock(path, limit):
    for _ in range(2):
        try:
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            if lock_live(path, limit):
                return False
            continue
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(str(os.getpid()))
        return True
    return False


def _read_job(root):
    with open(_sofa(root, JOB_FILE), encoding="utf-8") as f:
        job = json.load(f)
    return job["key"], job["args"]


def run_forecast_job(root, limit=FORECAST_LIMIT, simulate=None):
    """The work of `sofa-board forecast-job`: take the lock, run the newest job, write the memo `{KEY: FORECAST}`, and
    run again when the job file got a new key. At LIMIT seconds a `SIGALRM` handler stops the work with no memo write.
    The lock goes in each case. It returns 0."""
    simulate = simulate or sofa_board.run_forecast
    lock = _sofa(root, LOCK_FILE)
    if not _take_lock(lock, limit):
        return 0
    held = True
    tried = None
    memo_path = _sofa(root, MEMO_FILE)
    old = signal.signal(signal.SIGALRM, _alarm)
    signal.alarm(int(limit))
    try:
        key, args = _read_job(root)
        while True:
            try:
                forecast = simulate(args_from_job(args))
            except (ValueError, KeyError, TypeError):
                forecast = None
            else:
                memo = load_memo(memo_path)
                memo.clear()
                memo[key] = forecast
                save_memo(memo_path, memo)
            tried = key
            key, args = _read_job(root)
            if key != tried:
                continue
            # The writer writes the job file, then reads the lock; so remove the lock, then read the job file.
            held = False
            os.remove(lock)
            key, args = _read_job(root)
            if key == tried or not _take_lock(lock, limit):
                break
            held = True
    except (ForecastLimit, OSError, ValueError, KeyError, TypeError):
        pass
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, old)
        for path in ([lock] if held else []) + ["%s.%d.tmp" % (memo_path, os.getpid())]:
            try:
                os.remove(path)
            except OSError:
                pass
    return 0
