"""The live artifact of the sofa Board (slice F of the spec
`docs/superpowers/specs/2026-12-02-sofa-board-is-a-product-dashboard-with-its-own-server-and-live-artifact-design.md`,
section 4.6, as changed on 2026-12-06). The standard library only. `sofa-board live-shell`, `live-data` and `live-stop` are
its command line.

The artifact is published from files, and its page reads no database (ADR-0024, decision 4). The `db_write` tool of the
claude-artifacts server takes the data inline: a Board of 500 KB costs about 150k output tokens. The `publish_files` tool
sends files from disk, and an artifact page may fetch the files beside it, so a refresh replaces
`data.json`. The spike of 2026-12-06 showed that an open page, with no reload, reads the
`data.json` of a later publish.

`live-shell` writes the page (`index.html`, the adapter `artifact`: it fetches `data.json` and `live.json` each 30 seconds).
`live-data` writes `data.json` (the data text) and `state.json` (what the writer keeps). `live-stop` writes `live.json`,
the file that makes the page say that it is not live since a time.

`publish_files` publishes a file that Claude did not write only after Claude reads the whole file, so `data.json` holds a
small form of the data (`small_data`, PLAN-STORY-794): short lists and exact counts. `sofa-board serve` keeps the full data.

Three digests:

- `digest` is the digest of the data text of this write. It changes at each write, because the text holds the stamp `asOf`.
- `change` is the digest of the data with the stamps left out (`sofa_board_serve.stable`). It changes only when the
  content changes. The writer keeps it as `since`: a tick with the same `change` writes nothing (exit 3) while the last
  write is younger than `QUIET_MINUTES`. After that the data is written again with a new stamp, so the page does not show
  a quiet Board as stale (it marks data older than 2 hours on the artifact).
- `page` is the digest of `index.html`. The page has no stamp, so it changes only when the plugin changes, and a tick
  publishes it only then.
"""
import collections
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
DATA_LIMIT = 40_000  # bytes of data.json: 1 default `Read` returns at most 25,000 tokens (PLAN-STORY-794, D-12615)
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


def shell_page():
    """The page of the live artifact: the template with the adapter `artifact`, no data and no stamp, so 2 runs of 1 plugin
    version give the same text. The data, with its time, comes from the `data.json` beside it."""
    page = sofa_board.build_page({"asOf": "1970-01-01T00:00:00Z", "mainHead": "0000000", "title": "Board"}, adapter="artifact")
    return sofa_board.STAMP.sub("", page, count=1)


# ---------------------------------------------------------------- the small data form (PLAN-STORY-794, D-12614)

# The Plan states of a story that is listed. The page puts each other story that is not done or released in Backlog (its
# function `tally`), so a new cut that leaves out 1 of these states must also change the page. A feature is listed when 1 of
# its stories is listed or when people hold 1 of them (`held_ids`), so the size follows the work and not the backlog (D-13351).
LISTED_STATES = ("ready", "claimed", "in_progress", "in_review", "blocked")
DONE = sofa_board.sofa_board_forecast.DONE  # the columns of a finished story
TIMELINE_DAYS = 60
STORY_KEYS = ("id", "title", "feature", "milestone", "state", "col", "owner", "blockedBy", "openPrs")
REF_KEYS = ("id", "feature", "milestone", "state", "col")  # no title: the page shows the id
FEATURE_KEYS = ("id", "title", "milestone")


def _pick(record, keys):
    return {k: record.get(k) for k in keys}


def rows(records):
    """RECORDS as a table (D-13349): the first row is the field names, in the order in which they first occur, and each other
    row is the values of 1 record. A field that a record does not have is None. The page makes the records again."""
    names = list(dict.fromkeys(k for r in records for k in r))
    return [names] + [[r.get(k) for k in names] for r in records] if records else []


def unlisted_column(n):
    """The column of a feature that is not listed, from N (its stories by Plan state), as the page gives it."""
    if any(state not in DONE for state in n):
        return "backlog"
    return "done" if n.get("done") else "released"


def default_choice(forecast):
    """The key of the scenario that the page shows first: its defaults 2 implementers and weight 1, else the first choice of
    the file, with the gate closed."""
    def pick(values, want):
        return want if want in values else values[0]
    weight = sofa_board.sofa_board_forecast.weight_key(pick(forecast["weights"], 1))
    return f"{pick(forecast['implementers'], 2)}|{weight}|now"


def bucket(chance):
    """The group of a story in `What finishes by` of the page (its function `buckets`), from [chance done, chance started]."""
    if chance[0] >= 0.7:
        return "likely"
    if chance[0] >= 0.3:
        return "could"
    return "started" if chance[1] >= 0.3 else "none"


def small_forecast(forecast, stories, listed, features):
    """FORECAST with only the default scenario, and in it only the LISTED stories and FEATURES (sets of ids). `cut` of the
    scenario counts the open STORIES that are not listed, by the group of the page. `durationsHours` is the number of the
    durations, because the page shows only that (D-13350). A forecast that is off stays as it is."""
    if not forecast.get("scenarios"):
        return forecast
    key = default_choice(forecast)
    full = forecast["scenarios"][key]
    cut = collections.Counter(bucket(full["stories"].get(s["id"], (0, 0))) for s in stories
                              if s["id"] not in listed and s["col"] not in DONE)
    scenario = dict(full, stories={k: v for k, v in full["stories"].items() if k in listed},
                    features={k: v for k, v in full["features"].items() if k in features}, cut=dict(sorted(cut.items())))
    inputs = dict(forecast["inputs"], durationsHours=len(forecast["inputs"]["durationsHours"]))
    return dict(forecast, scenarios={key: scenario}, totals={key: forecast["totals"][key]}, inputs=inputs)


def held_ids(data):
    """The ids of the stories that people hold: an open waiting row or the `outside` of the forecast names them."""
    ids = set(data["forecast"].get("outside") or {})
    for row in data["waiting"]:
        if row.get("status") == "open":
            ids.update(row.get("blocks") or [])
    return ids


def named_ids(data, stories):
    """The ids of the stories that the page needs to name or to count as held: the blockers of STORIES, the held stories, and
    the road to the focus story."""
    return {b for s in stories for b in s["blockedBy"]} | held_ids(data) | set(data["demo"]["path"])


def small_data(data, items):
    """The small form of DATA (`sofa_board.build_data`) for the live artifact. ITEMS are the Plan items that DATA comes from:
    DATA does not list an old done story, and `n` counts it. Each count of the page stays exact, only the lists get shorter.
    `stories` are the stories in LISTED_STATES. `features` are the features with a listed story, or with a held story that is
    not done. `stories`, `features`, `refs` and `timeline` have the form of a table (`rows`).

    - `n` of `counts`, of a milestone and of a feature: all its stories by Plan state;
    - `at` of a feature with a story in another milestone: its `n` by milestone, for the feature filter of the page;
    - `cut`: the features that are not listed by column (also `cut` of a milestone), and the days that the timeline lost;
    - `refs`: short records of the stories that are not listed and that the page names or counts as held."""
    to_id = sofa_board.link_ids(items)
    by_feature, by_milestone = collections.defaultdict(collections.Counter), collections.defaultdict(collections.Counter)
    by_both: dict = collections.defaultdict(lambda: collections.defaultdict(collections.Counter))
    for item in items:
        fields, state = item["fields"], item["effective_state"]
        if fields.get("type") != "Story":
            continue
        feature, milestone = to_id(fields.get("parent")), to_id(fields.get("milestone"))
        by_feature[feature][state] += 1
        by_milestone[milestone][state] += 1
        by_both[feature][milestone][state] += 1

    def counts(n):
        return dict(sorted(n.items()))

    def all_of(groups):
        return counts(sum(groups.values(), collections.Counter()))
    stories = [_pick(s, STORY_KEYS) for s in data["stories"] if s["state"] in LISTED_STATES]
    listed, held = {s["id"] for s in stories}, held_ids(data)
    keep = {s["feature"] for s in data["stories"] if s["id"] in listed
            or (s["id"] in held and s["col"] not in DONE)}
    features, cut_of = [], collections.defaultdict(collections.Counter)
    for f in data["features"]:
        n = by_feature.get(f["id"])
        if not n:
            continue  # the page shows no feature with no story
        if f["id"] in keep:
            features.append(dict(_pick(f, FEATURE_KEYS), n=counts(n)))
            at = by_both[f["id"]]
            if set(at) != {f["milestone"]}:
                features[-1]["at"] = {m: counts(at[m]) for m in sorted(m for m in at if m)}
        else:
            cut_of[f["milestone"]][unlisted_column(n)] += 1
    names = named_ids(data, stories) - listed
    timeline = data["timeline"]
    small = {k: v for k, v in data.items() if k != "rates"}
    small.update(
        counts=dict(data["counts"], n=all_of(by_milestone)),
        milestones=[dict(m, n=counts(by_milestone[m["id"]]), cut=counts(cut_of[m["id"]])) for m in data["milestones"]],
        features=rows(features), stories=rows(stories), timeline=rows(timeline[-TIMELINE_DAYS:]),
        forecast=small_forecast(data["forecast"], data["stories"], listed, {f["id"] for f in features}),
        refs=rows([_pick(s, REF_KEYS) for s in data["stories"] if s["id"] in names]),
        cut={"features": all_of(cut_of), "days": max(0, len(timeline) - TIMELINE_DAYS)})
    return small


def over_limit(data, limit=DATA_LIMIT):
    """The error line when the text of DATA is over LIMIT bytes, else None."""
    size = len(sofa_board.data_lines(data).encode("utf-8"))
    if size <= limit:
        return None
    return f"the data of the live artifact is {size} bytes, over the limit of {limit} bytes; nothing was written"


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
             "digest": sofa_live.digest16(text), "change": change, "bytes": len(text.encode("utf-8")),
             "page": sofa_live.digest16(shell_page())}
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
