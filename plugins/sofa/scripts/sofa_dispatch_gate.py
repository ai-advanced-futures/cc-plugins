"""sofa-dispatch-gate: the shared-failure rule of a sofa team (PLAN-STORY-1003, ADR-0051).

A detector writes 1 stall record for each station that an API failure blocks. When N or more stations have a
grouped stall in the window W, the gate opens a hold of the shared scope (route, host, account), or of the factory
when the scope cannot be established. A hold pauses new dispatches of its scope, and reopens in steps after
verified progress, with bounded probes. Each run evaluates in 1 `BEGIN IMMEDIATE` transaction. No daemon.

The gate is off until `kv dispatch.gate` is `on`. Off: `record` and `profile` still write, and `check` exits 0.
Exit codes: 0 allowed (or `probe <hold>`), 2 bad argument, 5 gate-unread, 8 paused.
Test hook (environment): SOFA_GATE_NOW, a fixed clock (ISO-8601 UTC).
"""
import argparse
import json
import importlib.util
import os
import re
import sqlite3
import sys
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.realpath(__file__))
_spec = importlib.util.spec_from_file_location("sofa_state_for_gate", os.path.join(HERE, "sofa_state.py"))
ss = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ss)

TABLES = """
CREATE TABLE IF NOT EXISTS stall_events (
  id INTEGER PRIMARY KEY, request TEXT NOT NULL UNIQUE,
  station TEXT NOT NULL, session TEXT NOT NULL, generation INTEGER,
  cause TEXT NOT NULL, source TEXT NOT NULL, observed_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS dispatch_profiles (
  id INTEGER PRIMARY KEY, station TEXT NOT NULL, generation INTEGER NOT NULL,
  route TEXT NOT NULL, host TEXT NOT NULL, account TEXT NOT NULL,
  recorded_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS dispatch_holds (
  hold TEXT PRIMARY KEY, scope TEXT NOT NULL,
  state TEXT NOT NULL, step INTEGER NOT NULL DEFAULT 0,
  failed_probes INTEGER NOT NULL DEFAULT 0, cool_until TEXT,
  evidence TEXT, opened_at TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE UNIQUE INDEX IF NOT EXISTS dispatch_holds_open
  ON dispatch_holds(scope) WHERE state NOT IN ('closed', 'released');
CREATE TABLE IF NOT EXISTS dispatch_probes (
  hold TEXT NOT NULL, station TEXT NOT NULL, generation INTEGER,
  request TEXT, admitted_at TEXT NOT NULL, result TEXT, failed_at TEXT,
  PRIMARY KEY (hold, station, admitted_at));
"""

GROUPED = ("api-stall", "api-overload", "api-server")
CAUSES = GROUPED + ("auth", "permission", "usage", "other", "executor-unavailable")
EXECUTOR = "executor"                    # a fixed word in the station field (X3), not a station
ACTIVE = ("open", "probing", "held")
PARAMS = ("W", "N", "T_cool", "T_cool_max", "T_probe", "P", "R_max", "T_lock")
KEYS = ("account", "host", "route")
ROUTES = (("CLAUDE_CODE_USE_BEDROCK", "bedrock"), ("CLAUDE_CODE_USE_VERTEX", "vertex"),
          ("CLAUDE_CODE_USE_FOUNDRY", "foundry"))
DEFAULT_HOSTS = {"anthropic": "api.anthropic.com", "bedrock": "unknown", "vertex": "unknown", "foundry": "unknown"}
_LABEL = re.compile(r"[a-z0-9-]{1,32}")
_HOST = re.compile(r"[A-Za-z0-9.-]{1,253}")
_APPROVED = re.compile(r"D-[0-9]{1,9}|PR [0-9]{1,9}|#[0-9]{1,9}")


class Stop(Exception):
    def __init__(self, code, line):
        super().__init__(line)
        self.code, self.line = code, line


# --- time ---

def now_s():
    fixed = os.environ.get("SOFA_GATE_NOW")
    return secs(fixed) if fixed else int(datetime.now(timezone.utc).timestamp())


def secs(iso):
    return int(datetime.strptime(iso, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp())


def iso(s):
    return datetime.fromtimestamp(s, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# --- store reads ---

def ensure(con):
    con.executescript(TABLES)
    ss.add_column(con, "dispatch_probes", "failed_at", "TEXT")      # a store from before PLAN-STORY-1155


def kv(con, key):
    row = con.execute("SELECT value FROM kv WHERE key = ?", (key,)).fetchone()
    return row[0] if row else None


def gate_on(con):
    return kv(con, "dispatch.gate") == "on"


def params(con):
    """The parameters, and the names that are not set or not a positive integer."""
    out, missing = {}, []
    for name in PARAMS:
        raw = kv(con, f"dispatch.gate.{name}")
        if raw is not None and str(raw).isdigit() and int(raw) > 0:
            out[name] = int(raw)
        else:
            missing.append(name)
    return out, missing


def account_of(con, station):
    for key in (f"dispatch.account.{station}", "dispatch.account"):
        value = kv(con, key)
        if value and _LABEL.fullmatch(value):
            return value
    return "unknown"


def route_host(env):
    """G3: the route word and the host name of 1 launch, from 1 env mapping (no value of a key is kept)."""
    route = "anthropic"
    # With 2 route keys set, the first of ROUTES wins (bedrock, then vertex, then foundry).
    for key, word in ROUTES:
        if str(env.get(key, "")).strip().lower() not in ("", "0", "false"):
            route = word
            break
    base = str(env.get("ANTHROPIC_BASE_URL", "")).strip()
    if base:
        host = re.sub(r"^[a-z][a-z0-9+.-]*://", "", base).split("/")[0].split("@")[-1].split(":")[0]
        host = host if _HOST.fullmatch(host or "") else "unknown"
    else:
        host = DEFAULT_HOSTS[route]
    return route, host


def next_start(con, station):
    """The profile of the next start of STATION from this process (PLAN-STORY-1169): the route and the host of its
    environment, and the account label of the store. None when the station has no launch record (D-12179)."""
    if last_profile(con, station) is None:
        return None
    route, host = route_host(os.environ)
    return {"route": route, "host": host, "account": account_of(con, station)}


def profile_of_record(con, rec):
    """The profile of 1 stall record (PLAN-STORY-1128 D1, D-12031): the last row of its station and generation at or
    before its time, else the last row of its station at or before its time. A --resume and a respawn open a
    generation that has no row."""
    # With no generation in the record, the first sort key is NULL for each row, so the last row is first.
    row = con.execute("SELECT * FROM dispatch_profiles WHERE station = ? AND recorded_at <= ? "
                      "ORDER BY generation = ? DESC, recorded_at DESC, id DESC",
                      (rec["station"], rec["observed_at"], rec["generation"])).fetchone()
    return dict(row) if row else None


# The profile reads take the last row by recorded_at; `id DESC` breaks a tie of 1 second.
def last_profile(con, station):
    row = con.execute("SELECT * FROM dispatch_profiles WHERE station = ? ORDER BY recorded_at DESC, id DESC",
                      (station,)).fetchone()
    return dict(row) if row else None


def known(profile):
    """A profile that is there and has no `unknown` value (G5)."""
    return profile is not None and all(profile[k] != "unknown" for k in KEYS)


def scope_of(profiles):
    """G5: each key that is the same in each profile. With no such key, no profile or 1 unknown value: `factory`,
    because the unknown key can be the key that the stations share (D-12251)."""
    if not profiles or not all(known(p) for p in profiles):
        return "factory"
    keys = [f"{k}={profiles[0][k]}" for k in KEYS if all(p[k] == profiles[0][k] for p in profiles)]
    return ";".join(keys) if keys else "factory"


def in_scope(scope, profile):
    """P1, P2: a dispatch is independent only when its profile is known and different in each affected key."""
    if scope == EXECUTOR:
        return False
    if scope == "factory" or profile is None:
        return True
    pairs = [part.split("=", 1) for part in scope.split(";")]
    return not all(profile.get(k, "unknown") not in ("unknown", v) for k, v in pairs)


# --- verified progress (R1, ADR-0047 decision 9) ---

def progress(con, station, after, until=None, generation=None):
    until = until or "9999"
    g = generation if generation is not None else -1
    if con.execute("SELECT 1 FROM checkpoints WHERE station = ? AND generation >= ? AND result = 'ok' "
                   "AND at > ? AND at <= ?", (station, g, after, until)).fetchone():
        return True
    if con.execute("SELECT 1 FROM effects WHERE station = ? AND generation >= ? AND outcome = 'done' "
                   "AND COALESCE(ended_at, begun_at) > ? AND COALESCE(ended_at, begun_at) <= ?",
                   (station, g, after, until)).fetchone():
        return True
    return con.execute("SELECT 1 FROM item_history h JOIN items i ON i.id = h.item WHERE i.session = ? "
                       "AND h.at > ? AND h.at <= ? AND h.new_state IN ('in review', 'done', 'merged')",
                       (station, after, until)).fetchone() is not None


# --- the records of a hold ---

def holds(con, states=ACTIVE):
    return [dict(r) for r in con.execute(
        "SELECT * FROM dispatch_holds WHERE state IN (%s) ORDER BY opened_at, hold" % ",".join("?" * len(states)),
        states)]


def record_in_scope(con, hold, rec):
    if hold["scope"] == EXECUTOR:
        return rec["cause"] == "executor-unavailable"
    return rec["cause"] in GROUPED and in_scope(hold["scope"], profile_of_record(con, rec))


def probe_excused(con, hold, rec):
    """The record of an admitted probe: its request is the request of a probe row of the hold."""
    return con.execute("SELECT 1 FROM dispatch_probes WHERE hold = ? AND request = ?",
                       (hold["hold"], rec["request"])).fetchone() is not None


def launch_between(con, station, a, b):
    return con.execute("SELECT 1 FROM dispatch_profiles WHERE station = ? AND recorded_at > ? AND recorded_at <= ?",
                       (station, a, b)).fetchone() is not None


def group_start(hold, p):
    return iso(secs(hold["opened_at"]) - p.get("W", 0)) if "W" in p else "0000"


def same_episode(con, hold, rec, p):
    """A second record of 1 stall episode that the hold already holds, or the first record of a probe station after
    the time limit or the manual failure of its probe (PLAN-STORY-1128 D3, D4)."""
    if hold["scope"] == EXECUTOR:
        return False
    probe = con.execute("SELECT * FROM dispatch_probes WHERE hold = ? AND station = ? AND admitted_at <= ? "
                        "ORDER BY admitted_at DESC", (hold["hold"], rec["station"], rec["observed_at"])).fetchone()
    since = probe["admitted_at"] if probe else group_start(hold, p)
    earlier = False
    for e in con.execute("SELECT * FROM stall_events WHERE station = ? AND observed_at >= ? AND observed_at <= ?",
                         (rec["station"], since, rec["observed_at"])):
        if (e["observed_at"], e["id"]) >= (rec["observed_at"], rec["id"]) or not record_in_scope(con, hold, e):
            continue
        if probe and probe_excused(con, hold, e):
            continue
        earlier = True
        if e["generation"] is not None and rec["generation"] is not None:
            if e["generation"] == rec["generation"] and \
                    not progress(con, rec["station"], e["observed_at"], rec["observed_at"]):
                return True
        elif e["session"] == rec["session"] and \
                not launch_between(con, rec["station"], e["observed_at"], rec["observed_at"]):
            return True
    return bool(probe) and not earlier and after_time_limit(con, probe, rec, p)


def after_time_limit(con, probe, rec, p):
    """D4: REC is the stall that stopped a probe that its time limit or `probe-result` failed. The checks for an
    attempt and for a launch start at the failure: the time limit, or `failed_at` when that is earlier
    (PLAN-STORY-1155). An attempt or a launch at or before the failure does not make REC new, because the probe
    dispatch itself can make it (PLAN-STORY-1147). The check of verified progress starts at the admission. With no
    T_probe there is no time limit."""
    if probe["result"] != "fail" or "T_probe" not in p:
        return False
    station, admitted, t = probe["station"], probe["admitted_at"], rec["observed_at"]
    end = iso(secs(admitted) + p["T_probe"])
    if probe["failed_at"]:
        end = min(end, probe["failed_at"])
    return not (con.execute("SELECT 1 FROM attempts WHERE station = ? AND opened_at > ? AND opened_at <= ?",
                            (station, end, t)).fetchone()
                or launch_between(con, station, end, t) or progress(con, station, admitted, t))


def new_stalls(con, hold, p, since):
    """The new grouped stalls in the scope of the hold after SINCE."""
    out = []
    for rec in con.execute("SELECT * FROM stall_events WHERE observed_at > ? ORDER BY observed_at, id", (since,)):
        if record_in_scope(con, hold, rec) and not probe_excused(con, hold, rec) \
                and not same_episode(con, hold, rec, p):
            out.append(rec)
    return out


def not_new(con, p, rec):
    """Decision 8 against the last hold of the scope of the record, in each state: an admitted probe or a second
    record of 1 episode is not a new grouped stall (spec Evaluation step 1, ADR-0051 decision 5)."""
    last = [h for h in holds(con, ACTIVE + ("closed", "released")) if record_in_scope(con, h, rec)]
    if not last:
        return False
    h = last[-1]
    return probe_excused(con, h, rec) or same_episode(con, h, rec, p)


def covered(con, rec):
    """A hold covers a record in its scope, while active, or up to the time it closed. An active hold of named keys
    does not cover a record with no profile or with 1 `unknown` value, so a later group of such records opens a
    `factory` hold (spec evaluation step 1, D-12372). A closed or released hold covers each record in its scope up to
    its end (ADR-0051 decision 5)."""
    # The close time is `updated_at`: no write changes the row of a closed or released hold after the close.
    for h in holds(con, ACTIVE + ("closed", "released")):
        if not record_in_scope(con, h, rec):
            continue
        if h["state"] not in ACTIVE:
            if rec["observed_at"] <= h["updated_at"]:
                return True
        elif h["scope"] in ("factory", EXECUTOR) or known(profile_of_record(con, rec)):
            return True
    return False


# --- the evaluation (each run) ---

def evaluate(con, now):
    p, missing = params(con)
    t = iso(now)
    trigger(con, p, missing, now, False)
    trigger(con, p, missing, now, True)
    for h in holds(con, ("open", "probing")):
        step_hold(con, h, p, missing, now, t)


def trigger(con, p, missing, now, executor):
    # A missing W reads each record, and a missing N reads 2: the hold that opens is `held` (section "Parameters").
    since = iso(now - p["W"]) if "W" in p else "0000"
    n = p.get("N", 2)
    if executor:
        recs = con.execute("SELECT * FROM stall_events WHERE cause = 'executor-unavailable' AND observed_at > ? "
                           "AND observed_at <= ? ORDER BY observed_at, id", (since, iso(now))).fetchall()
    else:
        recs = con.execute("SELECT * FROM stall_events WHERE cause IN (?, ?, ?) AND observed_at > ? "
                           "AND observed_at <= ? ORDER BY observed_at, id", (*GROUPED, since, iso(now))).fetchall()
    recs = [r for r in recs if not covered(con, r) and not not_new(con, p, r)]
    count = len(recs) if executor else len({r["station"] for r in recs})       # X2 rows; G4 stations
    if count < n:
        return
    scope = EXECUTOR if executor else scope_of([profile_of_record(con, r) for r in recs])
    if con.execute("SELECT 1 FROM dispatch_holds WHERE scope = ? AND state IN ('open', 'probing', 'held')",
                   (scope,)).fetchone():
        return
    last = max(secs(r["observed_at"]) for r in recs)
    state = "held" if missing else "open"
    cool = iso(last + p["T_cool"]) if "T_cool" in p else None
    hold = f"hold.{scope.replace('=', '-').replace(';', '.')}.{now}"
    con.execute("INSERT INTO dispatch_holds (hold, scope, state, step, failed_probes, cool_until, evidence, "
                "opened_at, updated_at) VALUES (?, ?, ?, 0, 0, ?, ?, ?, ?)",
                (hold, scope, state, cool, " ".join(f"stall:{r['id']}" for r in recs[:5]), iso(now), iso(now)))


def fail(con, h, p, now, ev):
    """The hold goes back to its wait. The caller gave `fail` to each probe that failed; a probe that is still in
    flight gets `ended`, so it cannot fail at a later step (PLAN-STORY-1128 D2)."""
    con.execute("UPDATE dispatch_probes SET result = 'ended' WHERE hold = ? AND result IS NULL", (h["hold"],))
    f = h["failed_probes"] + 1
    state = "held" if f >= p["P"] else "open"
    cool = iso(now + min(p["T_cool"] * 2 ** f, p["T_cool_max"]))
    con.execute("UPDATE dispatch_holds SET state = ?, step = 0, failed_probes = ?, cool_until = ?, evidence = ?, "
                "updated_at = ? WHERE hold = ?", (state, f, cool, ev, iso(now), h["hold"]))


def step_hold(con, h, p, missing, now, t):
    if missing:
        con.execute("UPDATE dispatch_holds SET state = 'held', updated_at = ? WHERE hold = ?", (t, h["hold"]))
        return
    stalls = new_stalls(con, h, p, h["updated_at"])
    if stalls:                                                                      # step 5: a new grouped stall
        for rec in stalls:
            con.execute("UPDATE dispatch_probes SET result = 'fail' WHERE hold = ? AND station = ? "
                        "AND admitted_at <= ? AND result IS NULL", (h["hold"], rec["station"], rec["observed_at"]))
        fail(con, h, p, now, f"stall:{stalls[-1]['id']}")
        return
    if h["state"] == "open":                                                        # step 2: cooling
        if now >= secs(h["cool_until"]):
            con.execute("UPDATE dispatch_holds SET state = 'probing', step = 1, updated_at = ? WHERE hold = ?",
                        (t, h["hold"]))
        return
    # step 4: the results of the probes of this step
    step_start = h["updated_at"]
    late = None
    for pr in con.execute("SELECT * FROM dispatch_probes WHERE hold = ? AND result IS NULL", (h["hold"],)).fetchall():
        end = iso(secs(pr["admitted_at"]) + p["T_probe"])
        if h["scope"] != EXECUTOR and progress(con, pr["station"], pr["admitted_at"], end, pr["generation"]):
            con.execute("UPDATE dispatch_probes SET result = 'ok' WHERE hold = ? AND station = ? AND admitted_at = ?",
                        (h["hold"], pr["station"], pr["admitted_at"]))
        elif now > secs(end):
            con.execute("UPDATE dispatch_probes SET result = 'fail' WHERE hold = ? AND station = ? AND admitted_at = ?",
                        (h["hold"], pr["station"], pr["admitted_at"]))
            late = pr
    if late is not None:
        fail(con, h, p, now, f"probe:{late['station']}.{late['generation']}")
        return
    # The min keeps the cap at R_max; the hold also closes at cap >= R_max, so the min changes no result today.
    cap = min(2 ** (h["step"] - 1), p["R_max"])
    ok = con.execute("SELECT COUNT(*) FROM dispatch_probes WHERE hold = ? AND admitted_at >= ? AND result = 'ok'",
                     (h["hold"], step_start)).fetchone()[0]
    if healthy_progress(con, h, step_start):
        ok += 1
    if ok < cap:
        return
    if cap >= p["R_max"]:
        con.execute("UPDATE dispatch_holds SET state = 'closed', updated_at = ? WHERE hold = ?", (t, h["hold"]))
    else:
        con.execute("UPDATE dispatch_holds SET step = step + 1, updated_at = ? WHERE hold = ?", (t, h["hold"]))


def healthy_progress(con, h, since):
    """Verified progress of a healthy active job in the scope (not a probe station of the step) counts as 1."""
    if h["scope"] == EXECUTOR:
        return False
    probes = {r[0] for r in con.execute("SELECT station FROM dispatch_probes WHERE hold = ? AND admitted_at >= ?",
                                        (h["hold"], since))}
    for (station,) in con.execute("SELECT DISTINCT station FROM dispatch_profiles"):
        if station in probes or not in_scope(h["scope"], last_profile(con, station)):
            continue
        if progress(con, station, max(since, h["opened_at"])):
            return True
    return False


# --- the check of 1 dispatch (the caller holds BEGIN IMMEDIATE) ---

def check(con, station, kind, profile, request=None, generation=None, dry_run=False, coming=None):
    """Return ('allowed'|'paused'|'probe', hold, scope). The caller commits (or rolls back on dry_run).
    COMING is an optional second profile: a hold applies when 1 of the 2 profiles is in its scope."""
    profiles = [profile] if coming is None else [profile, coming]
    now = now_s()
    if not dry_run:
        evaluate(con, now)
    found = []
    for h in holds(con):
        if h["scope"] == EXECUTOR:
            if kind == "lifecycle":
                found.append(h)
        elif station != EXECUTOR and any(in_scope(h["scope"], p) for p in profiles):
            found.append(h)
    if not found:
        return "allowed", None, None
    for h in found:
        if h["state"] != "probing" or (h["scope"] == EXECUTOR) != (station == EXECUTOR):
            return "paused", h["hold"], h["scope"]
    for h in found:
        cap = min(2 ** (h["step"] - 1), params(con)[0].get("R_max", 1))
        n = con.execute("SELECT COUNT(*) FROM dispatch_probes WHERE hold = ? AND admitted_at >= ?",
                        (h["hold"], h["updated_at"])).fetchone()[0]
        if n >= cap:
            return "paused", h["hold"], h["scope"]
    if dry_run:
        return "probe", found[0]["hold"], found[0]["scope"]
    for h in found:
        try:
            con.execute("INSERT INTO dispatch_probes (hold, station, generation, request, admitted_at) "
                        "VALUES (?, ?, ?, ?, ?)", (h["hold"], station, generation, request, iso(now)))
        except sqlite3.IntegrityError:
            return "paused", h["hold"], h["scope"]
    return "probe", found[0]["hold"], found[0]["scope"]


def record(con, request, station, session, generation, cause, source, observed_at=None):
    """Write 1 stall record. A second write of 1 request key writes nothing. The caller commits."""
    con.execute("INSERT OR IGNORE INTO stall_events (request, station, session, generation, cause, source, "
                "observed_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (request, station, session, generation, cause, source, observed_at or iso(now_s())))


def probe_result(con, hold, station, result):
    row = con.execute("SELECT admitted_at FROM dispatch_probes WHERE hold = ? AND station = ? AND result IS NULL "
                      "ORDER BY admitted_at DESC", (hold, station)).fetchone()
    if row is None:
        return False
    con.execute("UPDATE dispatch_probes SET result = ?, failed_at = ? WHERE hold = ? AND station = ? "
                "AND admitted_at = ?", (result, iso(now_s()) if result == "fail" else None, hold, station, row[0]))
    if result == "fail":
        h = con.execute("SELECT * FROM dispatch_holds WHERE hold = ?", (hold,)).fetchone()
        p, missing = params(con)
        if h is not None and h["state"] == "probing" and not missing:
            fail(con, dict(h), p, now_s(), f"probe:{station}.{row[0]}")
    return True


def lifecycle_launch(con, station):
    """L1: SOFA_LIFECYCLE_OP is a row of STATION in state `launching`; K14 admitted its operation."""
    op = os.environ.get("SOFA_LIFECYCLE_OP") or ""
    if not op:
        return False
    try:
        row = con.execute("SELECT station, state FROM lifecycle_ops WHERE op = ?", (op,)).fetchone()
    except sqlite3.OperationalError:
        return False
    return row is not None and row["state"] == "launching" and row["station"] == station


def next_generation(con, station, resume):
    """Q3 of D-11995: a fresh launch is max + 1, a --resume keeps max (0 when the station has no attempt)."""
    row = con.execute("SELECT MAX(generation) FROM attempts WHERE station = ?", (station,)).fetchone()
    top = row[0] if row and row[0] is not None else 0
    return top if resume else top + 1


# --- commands ---

def tx(con):
    con.execute("BEGIN IMMEDIATE")


def cmd_record(con, a):
    if a.cause not in CAUSES:
        raise Stop(2, "bad --cause")
    try:
        ss.check_request_key(a.request)
    except ss.UsageError as e:
        raise Stop(2, str(e)) from None
    tx(con)
    record(con, a.request, a.station, a.session, a.generation, a.cause, a.source)
    if gate_on(con):
        evaluate(con, now_s())
    con.commit()
    print("recorded")


def settings_route_host(settings):
    """The route and the host of a launch: the env of its `--settings` when that env sets 1 of the route keys,
    else the env of the launch."""
    try:
        env = (json.loads(settings or "{}") or {}).get("env") or {}
    except (ValueError, AttributeError):
        raise Stop(2, "bad --settings") from None
    keys = [k for k, _ in ROUTES] + ["ANTHROPIC_BASE_URL"]
    return route_host(env if any(k in env for k in keys) else os.environ)


def cmd_profile(con, a):
    if a.settings is not None:
        route, host = settings_route_host(a.settings)
    else:
        route, host = a.route or "unknown", a.host or "unknown"
    gen = a.generation if a.generation is not None else next_generation(con, a.station, a.resume)
    account = account_of(con, a.station)
    print(f"profile {a.station} generation={gen} route={route} host={host} account={account}")
    if a.dry_run:
        return
    tx(con)
    con.execute("INSERT INTO dispatch_profiles (station, generation, route, host, account, recorded_at) "
                "VALUES (?, ?, ?, ?, ?, ?)", (a.station, gen, route, host, account, iso(now_s())))
    con.commit()


def cmd_check(con, a):
    if a.kind not in ("launch", "lifecycle", "task"):
        raise Stop(2, "bad --kind")
    if not gate_on(con):
        return 0
    if a.kind == "launch" and lifecycle_launch(con, a.station):
        print("allowed lifecycle-op")
        return 0
    coming = None
    if a.station == EXECUTOR:
        prof = None
    elif a.settings is not None or a.profile_from_env:
        r, h = settings_route_host(a.settings) if a.settings is not None else route_host(os.environ)
        prof = {"route": r, "host": h, "account": account_of(con, a.station)}
    else:
        prof = last_profile(con, a.station)
        if a.kind == "task":
            # The session that runs uses the launch record, and its next start uses `next_start` (D-12177). Limit:
            # the environment is the one of the caller of this check (D-12178).
            coming = next_start(con, a.station)
    gen = a.generation
    if gen is None and prof is not None and a.station != EXECUTOR:
        gen = prof.get("generation")
    tx(con)
    try:
        verdict, hold, scope = check(con, a.station, a.kind, prof, a.request, gen, a.dry_run, coming)
        con.rollback() if a.dry_run else con.commit()
    except BaseException:
        if con.in_transaction:
            con.rollback()
        raise
    if verdict == "paused":
        print(f"paused {hold} {scope}")
        return 8
    if verdict == "probe":
        print(f"probe {hold}")
    return 0


def cmd_probe_result(con, a):
    if a.result not in ("ok", "fail"):
        raise Stop(2, "bad --result")
    tx(con)
    found = probe_result(con, a.hold, a.station, a.result)
    if gate_on(con):
        evaluate(con, now_s())
    con.commit()
    print("written" if found else "no open probe")


def cmd_show(con, a):
    tx(con)
    if gate_on(con):
        evaluate(con, now_s())
    con.commit()
    p, missing = params(con)
    print(f"gate: {'on' if gate_on(con) else 'off'}")
    for name in PARAMS:
        print(f"gate: parameter {name} not set" if name in missing else f"gate: parameter {name} = {p[name]}")
    for h in holds(con, ACTIVE) if a.open else holds(con, ACTIVE + ("closed", "released")):
        print(f"{h['hold']} {h['state']} scope={h['scope']} step={h['step']} failed={h['failed_probes']} "
              f"cool_until={h['cool_until'] or '-'} evidence={h['evidence'] or '-'}")


def cmd_release(con, a):
    if not _APPROVED.fullmatch(a.approved_by or ""):
        raise Stop(2, "--approved-by is D-<n>, PR <n> or #<n>")
    tx(con)
    n = con.execute("UPDATE dispatch_holds SET state = 'released', evidence = ?, updated_at = ? "
                    "WHERE hold = ? AND state IN ('held', 'open', 'probing')",
                    (a.approved_by, iso(now_s()), a.hold)).rowcount
    con.commit()
    if not n:
        raise Stop(2, f"no active hold {a.hold}")
    print(f"{a.hold} released")


def build_parser():
    p = argparse.ArgumentParser(prog="sofa-dispatch-gate")
    p.add_argument("--db")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("record")
    r.add_argument("--request", required=True)
    r.add_argument("--station", required=True)
    r.add_argument("--session", required=True)
    r.add_argument("--generation", type=int)
    r.add_argument("--cause", required=True)
    r.add_argument("--source", required=True)
    f = sub.add_parser("profile")
    f.add_argument("--station", required=True)
    f.add_argument("--generation", type=int)
    f.add_argument("--resume", action="store_true")
    f.add_argument("--route")
    f.add_argument("--host")
    f.add_argument("--settings")
    f.add_argument("--dry-run", action="store_true")
    c = sub.add_parser("check")
    c.add_argument("--station", required=True)
    c.add_argument("--kind", required=True)
    c.add_argument("--request")
    c.add_argument("--generation", type=int)
    c.add_argument("--profile-from-env", action="store_true")
    c.add_argument("--settings")
    c.add_argument("--dry-run", action="store_true")
    q = sub.add_parser("probe-result")
    q.add_argument("--hold", required=True)
    q.add_argument("--station", required=True)
    q.add_argument("--result", required=True)
    s = sub.add_parser("show")
    s.add_argument("--open", action="store_true")
    x = sub.add_parser("release")
    x.add_argument("--hold", required=True)
    x.add_argument("--approved-by", required=True)
    return p


def main(argv=None):
    try:
        a = build_parser().parse_args(argv)
    except SystemExit as e:
        return 2 if e.code else 0
    gate_read = None
    try:
        path = ss.db_path(a.db, make=a.cmd not in ("check", "profile"))
        if a.cmd in ("check", "profile") and not os.path.exists(path):
            return 0                                     # D-11995 Q1: no store, no hold; make no store
        con = ss.open_db(path)
        gate_read = gate_on(con)
        ensure(con)
        handler = {"record": cmd_record, "profile": cmd_profile, "check": cmd_check,
                   "probe-result": cmd_probe_result, "show": cmd_show, "release": cmd_release}[a.cmd]
        return handler(con, a) or 0
    except Stop as e:
        print(f"sofa-dispatch-gate: {e.line}", file=sys.stderr)
        return e.code
    except sqlite3.Error as e:
        # X5. The word after gate-unread says if the run read `dispatch.gate` as on (D-11995 Q1).
        word = "on" if gate_read else "unknown"
        print(f"gate-unread {word}")
        print(f"sofa-dispatch-gate: the store cannot be read or written ({type(e).__name__})", file=sys.stderr)
        return 5
    except Exception:                                    # not in a git repository and no --db
        print("gate-unread unknown")
        print("sofa-dispatch-gate: no store; give --db", file=sys.stderr)
        return 5


if __name__ == "__main__":
    sys.exit(main())
