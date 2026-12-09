import fcntl, json, os, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import call, claude_agents
HERE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.expanduser(os.environ.get("BG_WATCH_STATE", "~/.claude/bg-watch"))
os.makedirs(STATE, exist_ok=True)
P = lambda n: os.path.join(STATE, n)
# 1 check at a time (STORY-508). build_info.py gets the lock file too (pass_fds), so the lock ends only when
# run.py and build_info.py have both ended, also after a kill. No other child gets it: a session that claude respawn
# starts must not hold the lock.
# check.lock, not run.lock: a scheduler can hold its own lock file around the call that runs this script, and this
# script cannot take a lock that its caller holds. Never delete check.lock: a new file would let 2 checks run.
LOCK = open(P("check.lock"), "a")
try: fcntl.flock(LOCK, fcntl.LOCK_EX | fcntl.LOCK_NB)
except BlockingIOError:
    print("another check is running"); print("RETRY_TO: []"); sys.exit(0)
# stderr stays visible, so that a failure of build_info.py shows its cause
build = subprocess.run([sys.executable, os.path.join(HERE, "build_info.py")],stdout=subprocess.DEVNULL,pass_fds=(LOCK.fileno(),))
# a code below 0 is a signal: sys.exit(-9) would give the shell exit 247
if build.returncode: sys.exit(build.returncode if build.returncode > 0 else f"bg-watch: build_info.py stopped on signal {-build.returncode}")
info = {}
for line in open(P("sessions.jsonl")):
    o = json.loads(line); info[o["id"]] = o
known = set(json.load(open(P("agents.json"))))
# the live sessions whose claude logs call timed out or failed: no verdict in this check (STORY-518)
nj = json.load(open(P("not-judged.json")))
unjudged = {o["id"]: o for o in nj["sessions"]}
logs_unjudged = set(unjudged)   # claude logs did not judge these sessions: no transcript read (STORY-562)
now = datetime.now(timezone.utc)
T = now.strftime("%Y-%m-%dT%H:%M:%S.") + "%03dZ" % (now.microsecond // 1000)   # the format of a transcript timestamp
# The transcript read (STORY-562, STORY-149): read the transcript of each live session that claude logs judged, up to
# the check time T. It is the second source of the verdict, so it runs before the verdicts. Each read has its own limit
# and all reads share 1 budget, both inside the check limit (call.limit). A failed or late read writes its cause.
def read_transcript(s):
    sid = s["id"]
    o = {"id": sid, "logs_error": sid in info, "logs_stuck": bool(info.get(sid, {}).get("stuck")),
         "errors": None, "quote": None, "stuck": None, "work_running": None, "cause": ""}
    try:
        if not s.get("sessionId"):
            o["cause"] = "no sessionId"; return o
        left = t_end - time.monotonic()
        if left <= 0:   # the budget of the shadow reads is spent, not the check limit (call.cause)
            o["cause"] = f"not started: the transcript budget of {call.secs(call.TRANSCRIPT_TOTAL)} is spent"; return o
        lim = call.limit(min(call.TRANSCRIPT, left))
        r = call.run([sys.executable, os.path.join(HERE, "transcript.py"), s["sessionId"], T], lim)
        if r is None: o["cause"] = call.cause(lim)
        elif r.returncode: o["cause"] = ((r.stderr or "").strip().splitlines() or [f"exit {r.returncode}"])[0][:110]
        else:
            try: o.update({k: json.loads(r.stdout)[k] for k in ("errors", "quote", "stuck", "work_running")})
            except (ValueError, KeyError, TypeError): o["cause"] = "the output of transcript.py is not its JSON"
    except Exception as x:   # a fault of 1 read (for example a sessionId that is not text) stops no check: the row,
        # the count lines, the table and RETRY_TO still come
        o.update({"errors": None, "quote": None, "stuck": None, "work_running": None, "cause": f"shadow error: {type(x).__name__}"})
    return o
t0 = time.monotonic(); t_end = t0 + call.TRANSCRIPT_TOTAL
try: live = json.load(open(P("live.json")))
except (OSError, ValueError): live = []
with ThreadPoolExecutor(8) as pool:
    shadow = list(pool.map(read_transcript, [s for s in live if s["id"] not in logs_unjudged]))
# The stuck list has 2 sources (STORY-149): the stuck flag of build_info.py (the screen rule of STORY-95), and the
# transcript read above (the last user or assistant entry is an API error entry). No other program decides.
tr = {o["id"]: o for o in shadow}
names = {s["id"]: s.get("name") for s in live}
by_logs = {k for k, o in info.items() if o["stuck"]}
by_tr = {k for k, o in tr.items() if o["stuck"] is True}
for k in by_tr - set(info):   # a transcript candidate with no API Error line in claude logs
    info[k] = {"id": k, "name": names.get(k), "status": "", "api_errors_in_log": tr[k]["errors"] or 0, "stuck": True}
stuck = sorted(by_logs | by_tr)
reasons = {info[k]["name"]: "logs+transcript" if k in by_logs and k in by_tr else "logs" if k in by_logs else "transcript"
           for k in stuck}
# a stuck session whose subagents or workflows still write after the error: no respawn, no retry (STORY-149)
working = {k for k in stuck if tr.get(k, {}).get("work_running") is True}
# history + rescue (claude respawn only: no claude stop, no --all, never rm); sessions that no longer exist
# leave the history
hist = json.load(open(P("failure-history.json"))) if os.path.exists(P("failure-history.json")) else {}
hist = {k: v for k, v in hist.items() if k in known}
def agents_now():
    # None when the read fails: an empty output or a failed read is not "no session" (claude_agents.read)
    d, cause = claude_agents.read()
    if d is None: print("the read of claude agents --json --all failed:", cause)
    return None if d is None else {s["id"]: s for s in d if s.get("id")}
rescued, failed = {}, {}
for sid, o in info.items():
    h = hist.setdefault(sid, {"name": o["name"], "count": 0, "keys": []})
    h["name"] = o["name"]; h["count"] = max(h["count"], o["api_errors_in_log"]); h["faulty_last_check"] = sid in stuck
if stuck:
    # read the status again: the logs take time, and a session can start a turn in that time
    fresh = agents_now()
    for sid in stuck:
        if sid in working:
            info[sid]["status"] = "stuck, work running"; continue
        if fresh is None:   # no fresh status: a respawn could cut a turn that started after the first read
            info[sid]["status"] = "agents read failed"; continue
        # Only an idle session gets a respawn. busy: a respawn cuts its turn. No status: no live process (stopped).
        # Another value: unknown. Each of them is left alone, and the table names it.
        status = fresh.get(sid, info[sid]).get("status") or ""
        if status != "idle":
            info[sid]["status"] = status or "stopped"; continue
        lim = call.limit(call.RESPAWN)
        r = call.run(["claude","respawn",sid], lim)
        if r is None: failed[sid] = call.cause(lim)
        elif r.returncode: failed[sid] = (r.stderr or r.stdout).strip()[:110]
        else: rescued[sid] = "?"
    if rescued:
        fresh = agents_now() or {}   # a failed read leaves the state of each rescued session as "?"
        rescued = {sid: fresh.get(sid, {}).get("state") or "?" for sid in rescued}
json.dump(hist, open(P("failure-history.json"),"w"), indent=1)
# 1 row for each check (STORY-125). The files of an older version in the state folder stay as they are.
with open(P("check-log.jsonl"),"a") as f:
    f.write(json.dumps({"at": now.isoformat(), "stuck": [info[k]["name"] for k in stuck], "reasons": reasons,
                        "not_judged": nj["sessions"], "work_running": [info[k]["name"] for k in working],
                        "restarted": [info[k]["name"] for k in rescued],
                        "transcript": {"at": T, "seconds": round(time.monotonic() - t0, 2), "sessions": shadow}},
                       ensure_ascii=False)+"\n")
print("stuck:", ", ".join(f"{n} ({r})" for n, r in reasons.items()) or "none")
causes = [o["cause"] for o in nj["sessions"]]
# each session that is not judged counts on 1 line
print(f'{causes.count("timeout")} of {nj["live"]} not judged: timeout')
print(f'{causes.count("logs failed")} of {nj["live"]} not judged: logs failed')
print("| Session | Name | Total failures seen | Status now |\n|---|---|---|---|")
for sid, h in sorted(hist.items(), key=lambda kv: -kv[1]["count"]):
    if sid in stuck:
        now_s = "STUCK (+1), " + ("stuck, work running" if sid in working else f"restarted: {rescued[sid]}" if sid in rescued
                                  else f"respawn failed: {failed[sid]}" if sid in failed
                                  else f"skipped ({info[sid]['status']})")
    elif sid in unjudged: now_s = f'not judged: {unjudged[sid]["cause"]}'
    elif sid in info: now_s = "recovered"
    else: now_s = "recovered (not in log window)"
    print(f'| `{sid}` | {h["name"]} | {h["count"]} | {now_s} |')
for sid, o in unjudged.items():   # a session with no failure history: 1 line too
    if sid not in hist: print(f'| `{sid}` | {o["name"]} | 0 | not judged: {o["cause"]} |')
print("RETRY_TO:", json.dumps([info[s]["name"] for s in rescued]))
