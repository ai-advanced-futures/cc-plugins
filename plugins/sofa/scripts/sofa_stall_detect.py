# NOTES (a new note goes as a comment at its function, not here)
# `sofa_stall_detect.py`: the stall detector of 1 station (PLAN-STORY-1080, ADR-0051). The entry is `sofa-stall-detect`.
# `scan --db DB [--projects DIR] [--now ISO] [--dry-run]` reads the transcript of each live station of the store, and writes at most 1 stall record of each kind (`stuck`, `retry`) for each stall episode, through `sofa-dispatch-gate record`.
# It takes no recovery action, runs no model turn, and is off until a person runs it.
# The 1 `claude` call is the read of `claude agents --json --all`.
# Output: 1 line for each finding, `<station> <cause> <source> written|replay|dry-run`, or `<station> unread`.
# Exit 0: the scan ended. Exit 2: a usage error. Exit 5: the store or `claude agents` cannot be read, or `record` failed.
# Test hooks (environment): SOFA_STALL_DETECT_CLAUDE (the claude command), SOFA_STALL_DETECT_GATE (the gate command).
# END NOTES
"""sofa-stall-detect: code finds a stall of 1 station and writes the stall record (PLAN-STORY-1080)."""
import argparse
import glob
import json
import os
import pathlib
import re
import signal
import sqlite3
import subprocess
import sys
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.realpath(__file__))
STUCK_WAIT = 60          # S1(d): seconds with no transcript write
RETRY_LIMIT = 600        # S2: an open retry run is a stall only when it is older (deployment-6)
AGE_LIMIT = 3600         # D14: the first entry of the episode is not older
CALL_LIMIT = 120         # the time limit of the `claude agents` call and of each `record` call
UUID = re.compile(r"[0-9a-fA-F]{8}(-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}")     # D12: the only ID form
CUTS = ("stale_connection", "watchdog", "timed_out")
STUCK, RETRY = "stuck", "retry"


class Stop(Exception):
    def __init__(self, code, line):
        super().__init__(line)
        self.code, self.line = code, line


class Unread(Exception):
    """The transcript of 1 station cannot be read (D12)."""


def is_uuid(text):
    """D12: the full TEXT has the UUID form (`uuid.UUID()` also accepts other forms)."""
    return isinstance(text, str) and UUID.fullmatch(text) is not None


# --- time ---

def parse_time(text):
    """A time of a transcript or of the store, as UTC. None when TEXT is not a time."""
    if not isinstance(text, str):
        return None
    try:
        d = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


# --- 1 command in its own process group (docs/adlc.md, rules 16 and 26) ---

def call(argv):
    """Run ARGV and return (exit code, stdout). At the time limit, stop the full group and return (None, '')."""
    try:
        p = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
                             start_new_session=True)
    except OSError:
        return None, ""
    try:
        out, _ = p.communicate(timeout=CALL_LIMIT)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(os.getpgid(p.pid), signal.SIGKILL)
        except OSError:
            pass
        p.wait()
        return None, ""
    return p.returncode, out


def live_sessions():
    """D3: the session IDs that `claude agents --json --all` gives a status. Stop 5 when the read fails."""
    code, out = call([os.environ.get("SOFA_STALL_DETECT_CLAUDE") or "claude", "agents", "--json", "--all"])
    try:
        rows = json.loads(out) if code == 0 else None
    except (ValueError, RecursionError):
        rows = None
    if not isinstance(rows, list):
        raise Stop(5, "claude agents cannot be read; nothing written")
    return [r["sessionId"] for r in rows
            if isinstance(r, dict) and isinstance(r.get("sessionId"), str) and r.get("status") is not None]


# --- the store reads ---

def same_id(stored, full):
    """A store id of 8 characters is the start of the full session ID (as `sofa_lifecycle.py`)."""
    return bool(stored) and (stored == full or (len(stored) == 8 and full.startswith(stored)))


def stations(con, live):
    """D3: (station, full session ID) of each store row with a session ID that is a live session."""
    out = []
    for name, sid in con.execute("SELECT name, id FROM sessions WHERE id IS NOT NULL AND id != '' ORDER BY name"):
        full = next((s for s in live if same_id(sid, s)), None)
        if full is not None:
            out.append((name, full))
    return out


def attempt_of(con, station, session, last):
    """D10: the attempt of a finding whose last entry has the time LAST: the row of the station with the highest
    generation whose `opened_at` is not after LAST. Return (generation, opened_at) when that row is of SESSION,
    else (None, None)."""
    try:
        rows = con.execute("SELECT generation, session_id, opened_at FROM attempts WHERE station = ? "
                           "ORDER BY generation DESC", (station,)).fetchall()
    except sqlite3.OperationalError:
        return None, None
    for generation, session_id, opened_at in rows:
        opened = parse_time(opened_at)
        if opened is not None and opened <= last:
            return (generation, opened) if same_id(session_id, session) else (None, None)
    return None, None


def recorded(con, key):
    """D16: the store has a stall row of KEY."""
    try:
        return con.execute("SELECT 1 FROM stall_events WHERE request = ?", (key,)).fetchone() is not None
    except sqlite3.OperationalError:
        return False


# --- the transcript ---

def content(rec):
    msg = rec.get("message")
    c = msg.get("content") if isinstance(msg, dict) else None
    return c if isinstance(c, list) else []


def is_progress(rec):
    """Transcript progress (PLAN-STORY-999, D-11340): a tool result, or assistant text or a tool call of a
    successful response."""
    if rec.get("type") == "user":
        return any(isinstance(b, dict) and b.get("type") == "tool_result" for b in content(rec))
    if rec.get("type") == "assistant" and not rec.get("isApiErrorMessage"):
        return any(isinstance(b, dict) and b.get("type") in ("text", "tool_use") for b in content(rec))
    return False


def cause_of(entry):
    """D7: the cause class of 1 error entry, from its closed fields only."""
    status, word, cut = entry["status"], entry["word"], entry["cut"]
    if status in (429, 529) or word in ("overloaded_error", "rate_limit_error"):
        return "api-overload"
    if entry["kind"] == STUCK and cut in CUTS:
        return "api-stall"
    if (entry["kind"] == STUCK and word == "server_error") or \
            (entry["kind"] == RETRY and isinstance(status, int) and 500 <= status <= 599):
        return "api-server"
    if word == "authentication_failed" or status == 401:
        return "auth"
    if status == 403:
        return "permission"
    if entry["kind"] == STUCK and word == "rate_limit":        # the name of a reached usage limit, with status 429
        return "usage"
    if isinstance(word, str) and ("usage" in word or "billing" in word):
        return "usage"
    return "other"


def error_entry(rec):
    """The closed fields of an API error entry or of a retry record; None for each other entry. No text is kept."""
    err = rec.get("error")
    if rec.get("type") == "system" and rec.get("subtype") == "api_error":
        err = err if isinstance(err, dict) else {}
        inner = err.get("error") if isinstance(err.get("error"), dict) else {}
        word = err.get("type") if isinstance(err.get("type"), str) else inner.get("type")
        status = err.get("status")
        return {"kind": RETRY, "status": status if isinstance(status, int) else None,
                "word": word if isinstance(word, str) else None, "cut": None}
    if rec.get("type") == "assistant" and rec.get("isApiErrorMessage"):
        return {"kind": STUCK, "status": None, "word": err if isinstance(err, str) else None,
                "cut": rec.get("streamCutCause")}
    return None


def records(path):
    """Each main-session record of 1 transcript, in file order. Unread when the file or 1 line cannot be read. K15 of
    `sofa_lifecycle.py` reads the same records (PLAN-STORY-1152). It reads line by line, because a transcript can
    have hundreds of megabytes."""
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                if not line.strip():
                    continue
                try:
                    rec = json.loads(line)
                except (ValueError, RecursionError):
                    raise Unread() from None
                if not isinstance(rec, dict):
                    raise Unread()
                if not rec.get("isSidechain"):
                    yield rec
    except OSError:
        raise Unread() from None


def read_transcript(path):
    """Read the main-session entries of 1 transcript (D4). Return (run, last, retries):
    RUN is the list of the error and retry entries after the last transcript progress, in file order;
    LAST is the kind of the last `user` or `assistant` entry (an `isMeta` user entry does not count);
    RETRIES is the list of the records of the open retry run (D6): the retry records after the last `user` or
    `assistant` entry of LAST."""
    run, last, retries = [], None, []
    for rec in records(path):
        entry = error_entry(rec)
        if entry is not None:
            entry["at"], entry["uuid"] = parse_time(rec.get("timestamp")), rec.get("uuid")
            run.append(entry)
            if entry["kind"] == STUCK:
                last, retries = entry, []
            else:
                retries.append(entry)
        elif rec.get("type") in ("user", "assistant") and not (rec.get("type") == "user" and rec.get("isMeta")):
            last, retries = None, []
            if is_progress(rec):
                run = []                  # an entry that is not progress keeps the episode
    return run, last, retries


def newer_work(folder, at, strict=False):
    """S1(c): a file below `subagents/` or `workflows/` of the session is newer than AT. A folder that is not there
    has no file. With STRICT, each other failed read is Unread; without it, the read skips the file or the folder."""
    def failed(err):
        if strict and not isinstance(err, FileNotFoundError):
            raise Unread()

    for sub in ("subagents", "workflows"):
        for root, _, files in os.walk(os.path.join(folder, sub), onerror=failed):
            for name in files:
                try:
                    if os.path.getmtime(os.path.join(root, name)) > at.timestamp():
                        return True
                except OSError as err:
                    failed(err)
    return False


def episode(con, station, session, run, end, now):
    """D9, D10, D14: (first entry, generation, `opened_at` of the attempt) of the episode that ends at the entry END
    of RUN. None when the episode cannot be read, or when its first entry is older than the age limit."""
    if end["at"] is None:
        return None
    generation, opened = attempt_of(con, station, session, end["at"])
    upto = run[:next(i for i, e in enumerate(run) if e is end) + 1]
    if opened is not None:                                    # a new attempt ends the episode
        upto = [e for e in upto if e["at"] is not None and e["at"] >= opened]
    first = upto[0] if upto else None
    if first is None or first["at"] is None:
        return None
    if (now - first["at"]).total_seconds() > AGE_LIMIT:
        return None
    return first, generation, opened


def request_key(session, first, kind):
    """D9: the request key of a finding. Unread when the `uuid` of the first entry has no UUID form (D12)."""
    if not is_uuid(first["uuid"]):
        raise Unread()
    return f"stall:{session}:{first['uuid']}:{kind}"


def findings(con, station, session, path, now):
    """The stall findings of 1 live station: a list of (kind, cause, key, generation)."""
    run, last, retries = read_transcript(path)
    out = []
    if last is not None and last["at"] is not None:                                     # S1
        idle = now.timestamp() - os.path.getmtime(path) >= STUCK_WAIT
        if idle and not newer_work(path[:-len(".jsonl")], last["at"]):
            ep = episode(con, station, session, run, last, now)
            if ep is not None:
                out.append((STUCK, cause_of(last), request_key(session, ep[0], STUCK), ep[1]))
    if retries:                                                                         # S2
        ep = episode(con, station, session, run, retries[-1], now)
        if ep is not None:
            mine = [e for e in retries if ep[2] is None or (e["at"] is not None and e["at"] >= ep[2])]
            opener = mine[0]                                 # never empty: the newest record is in the attempt
            if opener["at"] is not None and (now - opener["at"]).total_seconds() > RETRY_LIMIT:
                out.append((RETRY, cause_of(opener), request_key(session, ep[0], RETRY), ep[1]))
    return out


def transcript_of(projects, session):
    """The transcript of SESSION below PROJECTS (the newest file when 2 folders have one); None when missing."""
    paths = glob.glob(os.path.join(glob.escape(projects), "*", glob.escape(session) + ".jsonl"))
    return max(paths, key=os.path.getmtime) if paths else None


# --- the scan ---

def write(db, key, station, session, generation, cause, source):
    """Call `sofa-dispatch-gate record`. Return its exit code (None at the time limit)."""
    gate = os.environ.get("SOFA_STALL_DETECT_GATE") or os.path.join(HERE, "sofa-dispatch-gate")
    argv = [sys.executable, gate, "--db", db, "record", "--request", key, "--station", station,
            "--session", session, "--cause", cause, "--source", source]
    if generation is not None:
        argv += ["--generation", str(generation)]
    return call(argv)[0]


def scan(a, now):
    if not os.path.isfile(a.db):
        raise Stop(5, "the store cannot be read; nothing written")
    con = sqlite3.connect(pathlib.Path(a.db).resolve().as_uri() + "?mode=ro", uri=True, timeout=5)
    try:
        con.execute("SELECT 1 FROM sessions LIMIT 1").fetchone()
        live = live_sessions()
        for station, session in stations(con, live):
            try:                                              # D12: 1 bad station does not stop the scan
                if not is_uuid(session):
                    raise Unread()                                                # before a path is made
                path = transcript_of(a.projects, session)
                if path is None:
                    continue                                                      # D12: not a stall
                found = findings(con, station, session, path, now)
            except (Unread, OSError, ValueError, RecursionError):
                print(f"{station} unread")
                continue
            for kind, cause, key, generation in found:
                source = f"sofa-stall-detect.{kind}"
                if a.dry_run:
                    word = "dry-run"
                elif recorded(con, key):
                    word = "replay"
                else:
                    code = write(a.db, key, station, session, generation, cause, source)
                    if code == 2:                                                 # D9: `record` refuses the key
                        print(f"{station} unread")
                        continue
                    if code != 0:
                        raise Stop(5, f"sofa-dispatch-gate record failed for {station}")
                    word = "written"
                print(f"{station} {cause} {source} {word}")
    finally:
        con.close()
    return 0


def build_parser():
    p = argparse.ArgumentParser(prog="sofa-stall-detect")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("scan")
    s.add_argument("--db", required=True)
    s.add_argument("--projects")
    s.add_argument("--now")
    s.add_argument("--dry-run", action="store_true")
    return p


def main(argv=None):
    try:
        a = build_parser().parse_args(argv)
    except SystemExit as e:
        return 2 if e.code else 0
    now = datetime.now(timezone.utc)
    if a.now is not None:
        now = parse_time(a.now)
        if now is None:
            print("sofa-stall-detect: --now takes an ISO-8601 time", file=sys.stderr)
            return 2
    if not a.projects:
        base = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude")
        a.projects = os.path.join(base, "projects")
    try:
        return scan(a, now)
    except Stop as e:
        print(f"sofa-stall-detect: {e.line}", file=sys.stderr)
        return e.code
    except sqlite3.Error as e:
        print(f"sofa-stall-detect: the store cannot be read ({type(e).__name__}); nothing written", file=sys.stderr)
        return 5


if __name__ == "__main__":
    sys.exit(main())
