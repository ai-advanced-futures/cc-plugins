"""slack_listen: the Slack listener of the chat-connector (the code of the script slack-listen).

  slack-listen start --root MAIN_FOLDER [--channel NAME]
      Start the listener (run) in a new session and wait up to 20 seconds for its first heartbeat. When the
      listener runs already, print "running pid N". Else print "started pid N". The tokens never go on a command line.
  slack-listen run --root MAIN_FOLDER [--channel NAME]
      The listener: 1 Socket Mode connection under an exclusive lock on .sofa/slack-listen.pid.lock. It works until
      SIGTERM. The command start runs it with uv, from the lock file slack-listen.lock.
  slack-listen status --root MAIN_FOLDER
      Print 1 JSON line: the listener heartbeat, the last seq of the spool and the process of the listener (null when
      there is none). Exit 1 when there is no heartbeat.
  slack-listen stop --root MAIN_FOLDER
      Send SIGTERM to the process that holds the lock of the listener. Exit 1 when no process holds it.

The watch of the spool, and its receipts (chat-receipts.jsonl), are in chat-watch (chat_watch.py). The files of the
listener are in .sofa/ of the main folder (git ignores it), each with mode 600: slack-events.jsonl (the spool, 1 JSON
line for each human event), slack-listen.log and the lock file. No file and no output holds a token. The state store
holds the heartbeat (slack.listen.heartbeat) and the listen mark (slack.listen.mark) of the listener. The listener
writes to the store only with sofa-state, never with SQLite.

Exit code: 0 on success, 1 on a failed check or a failed start, 2 on a usage error, 3 when a token is missing
(SLACK_BOT_TOKEN must start with xoxb-, SLACK_APP_TOKEN with xapp-; the fix is /sofa:readiness, item slack-socket).
"""

import argparse
import fcntl
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
import urllib.parse
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import readiness as rd  # noqa: E402
from slack_web import LOOPBACK_HOSTS, Fail, api_base, find_channel_id, slack_call, slack_pages  # noqa: E402

SPOOL_MAX_BYTES = 1024 * 1024      # the spool rotates above this size
RECENT_KEYS = 5000                 # the dedup keys: the last lines of the spool
GAP_SECONDS = 5                    # an outage longer than this gives a gap line
HEARTBEAT_SECONDS = 60
RECOVERY_DAYS = 14
CLOCK_SKEW_SECONDS = 120
RECOVERY_RETRY_SECONDS = 60
STATE_TIMEOUT = 30
START_WAIT_SECONDS = 20
RETAIN_DAYS = 7                    # a rotated file that the connector has read is deleted after this age
MAX_AGE_DAYS = 30                  # each rotated file is deleted after this age

HEARTBEAT_KEY = "slack.listen.heartbeat"
MARK_KEY = "slack.listen.mark"
TIME_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
HUMAN_SUBTYPES = (None, "file_share", "thread_broadcast")
TS_RE = re.compile(r"[0-9]{1,12}\.[0-9]{1,9}")
SLACK_HOST_RE = re.compile(r"[a-z0-9-]+(\.[a-z0-9-]+)*\.slack\.com")


# ---------------------------------------------------------------- time, log, files

def iso(seconds):
    return datetime.fromtimestamp(seconds, timezone.utc).strftime(TIME_FORMAT)


def parse_iso(text):
    try:
        return datetime.strptime(text, TIME_FORMAT).replace(tzinfo=timezone.utc).timestamp()
    except (TypeError, ValueError):
        return None


def slack_ts(seconds):
    return f"{seconds:.6f}"


class Paths:
    """The files of the listener, and the receipts of chat-watch, in .sofa/ of the main folder."""

    def __init__(self, root):
        self.root = Path(root)
        self.sofa = self.root / ".sofa"
        self.db = self.sofa / "state.db"
        self.listen_lock = self.sofa / "slack-listen.pid.lock"
        self.log = self.sofa / "slack-listen.log"
        self.spool = self.sofa / "slack-events.jsonl"
        self.receipts = self.sofa / "chat-receipts.jsonl"

    def rotated(self):
        """The rotated spool files, oldest first, as (first seq, path)."""
        found = []
        for path in self.sofa.glob("slack-events.*.jsonl"):
            middle = path.name[len("slack-events."):-len(".jsonl")]
            if middle.isascii() and middle.isdigit():
                found.append((int(middle), path))
        return sorted(found)

    def spool_files(self):
        """Each spool file in the order of its seq numbers."""
        files = [path for _, path in self.rotated()]
        return files + ([self.spool] if self.spool.exists() else [])


def append_private(path, text):
    """Append TEXT to PATH. A file that this makes has mode 600, and an older one gets mode 600."""
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    try:
        os.fchmod(fd, 0o600)
        data = memoryview(text.encode("utf-8"))
        while data:  # os.write can write fewer bytes than it gets: write the rest
            data = data[os.write(fd, data):]
    finally:
        os.close(fd)


def read_objects(path):
    """The JSON objects of a JSON lines file. A line that is not a JSON object (a torn write) is skipped."""
    try:
        with open(path, encoding="utf-8") as fh:
            raw = fh.read().split("\n")
    except OSError:
        return []
    lines = []
    for text in raw:
        try:
            obj = json.loads(text)
        except ValueError:
            continue
        if isinstance(obj, dict):
            lines.append(obj)
    return lines


def read_lines(path):
    """The lines of a spool or receipts file that have a seq (a receipt of a Teams key has none)."""
    return [obj for obj in read_objects(path) if isinstance(obj.get("seq"), int) and not isinstance(obj.get("seq"), bool)]


_SECRETS: list[str] = []


def log(message):
    """1 line on stderr (start puts stderr in the log file). Each token that the process knows is cut out."""
    for secret in _SECRETS:
        message = message.replace(secret, "<token>")
    print(f"{iso(time.time())} {message}", file=sys.stderr, flush=True)


# ---------------------------------------------------------------- the lock

def take_lock(path):
    """An exclusive lock on PATH. Return (fd, None) when this process holds it now, else (None, pid of the holder)."""
    fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        pid = holder_pid_from(fd)
        os.close(fd)
        return None, pid
    os.ftruncate(fd, 0)
    os.write(fd, f"{os.getpid()}\n".encode())
    return fd, None


def holder_pid_from(fd):
    try:
        text = os.pread(fd, 32, 0).decode().strip()
    except OSError:
        return None
    return int(text) if text.isascii() and text.isdigit() else None


def lock_holder(path):
    """The pid in the lock file PATH when a process holds the lock, else None. It takes no lock for good."""
    if not Path(path).exists():
        return None
    fd = os.open(path, os.O_RDWR)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return holder_pid_from(fd) or 0
        fcntl.flock(fd, fcntl.LOCK_UN)
        return None
    finally:
        os.close(fd)


# ---------------------------------------------------------------- the state store

def state(root, *args, check=True):
    """Run sofa-state with the store of ROOT. Return its stdout, or None for an exit that is not 0 when CHECK is
    False. Never touches SQLite."""
    code, out, _ = run_state(root, *args)
    if check and code != 0:
        raise Fail(f"sofa-state {' '.join(args[:2])} failed (exit {code})")
    return out if code == 0 else None


def run_state(root, *args):
    """Run sofa-state with the store of ROOT. Return the exit code, stdout and stderr."""
    cmd = [sys.executable, str(HERE / "sofa-state"), "--db", str(Paths(root).db), *args]
    # Its own process group, so the time limit stops sofa-state and each git that it started (rule 16).
    proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                            start_new_session=True)
    try:
        out, err = proc.communicate(timeout=STATE_TIMEOUT)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
        try:
            proc.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            pass
        raise Fail(f"sofa-state did not end after {STATE_TIMEOUT} seconds")
    return proc.returncode, out, err


def kv_get(root, key):
    """The value of KEY, or None when the store has no such key. Each other failure of the read is a Fail, because a
    store error that reads as a missing key would drop a routed event or reset the listen mark."""
    code, out, err = run_state(root, "kv", "get", key)
    if code == 0:
        return out.rstrip("\n")
    if code == 1 and err == f"sofa-state: no key {key}\n":
        return None
    raise Fail(f"sofa-state kv get failed (exit {code})")


def mark_of(value):
    """The listen mark as seconds, or None when the store has none or holds no number."""
    try:
        seconds = float(value)
    except (TypeError, ValueError):
        return None
    return seconds if seconds > 0 and seconds < 1e11 else None


def kv_set(root, key, value):
    state(root, "kv", "set", key, value)


# ---------------------------------------------------------------- the spool

def dedup_keys(record):
    """The keys that make a repeat of an event known: the Slack event id, and for a message its channel and ts."""
    keys = []
    if record.get("event_id"):
        keys.append("ev:" + record["event_id"])
    if record.get("type") == "message":
        keys.append(f"msg:{record['channel']}:{record['ts']}")
    return keys


class Spool:
    """.sofa/slack-events.jsonl: 1 JSON line for each human event, with a seq number that rises by 1. One lock makes
    the dedup, the seq number and the append 1 step."""

    def __init__(self, root, clock=time.time):
        self.paths = Paths(root)
        self.clock = clock
        self.lock = threading.Lock()
        self.seq = 0
        self.keys = {}
        self._load()

    def _remember(self, keys):
        for key in keys:
            self.keys.pop(key, None)
            self.keys[key] = True
        while len(self.keys) > RECENT_KEYS:
            del self.keys[next(iter(self.keys))]

    def _load(self):
        """The last seq number, and the dedup keys of the last RECENT_KEYS lines."""
        recent = []
        for path in reversed(self.paths.spool_files()):
            recent = read_lines(path) + recent
            if len(recent) >= RECENT_KEYS:
                break
        if recent:
            self.seq = max(line["seq"] for line in recent)
        for line in recent[-RECENT_KEYS:]:
            self._remember(dedup_keys(line))

    def append(self, record):
        """Add RECORD (the keys of a spool line after received) and return its seq, or None for a repeat."""
        with self.lock:
            keys = dedup_keys(record)
            if any(key in self.keys for key in keys):
                return None
            self._rotate()
            self.seq += 1
            line = {"seq": self.seq, "received": iso(self.clock())}
            line.update(record)
            append_private(self.paths.spool, json.dumps(line, ensure_ascii=False) + "\n")
            self._remember(keys)
            return self.seq

    def _rotate(self):
        path = self.paths.spool
        try:
            if path.stat().st_size <= SPOOL_MAX_BYTES:
                return
        except OSError:
            return
        first = read_lines(path)[:1]
        if not first:
            return
        os.replace(path, self.paths.sofa / f"slack-events.{first[0]['seq']}.jsonl")
        self.prune()

    def prune(self):
        """Delete a rotated file that the position has passed and that is RETAIN_DAYS old, and each one MAX_AGE_DAYS old."""
        now = self.clock()
        at = position(self.paths.root)
        for _, path in self.paths.rotated():
            try:
                age = now - path.stat().st_mtime
            except OSError:
                continue
            lines = read_lines(path)
            last = lines[-1]["seq"] if lines else 0
            if age >= MAX_AGE_DAYS * 86400 or (age >= RETAIN_DAYS * 86400 and at >= last):
                path.unlink(missing_ok=True)


def spool_lines(root, after=0):
    """The spool lines with a seq above AFTER, in order."""
    paths = Paths(root)
    rotated = paths.rotated()
    files = []
    for index, (_, path) in enumerate(rotated):
        # A rotated file ends before the first seq of the next file, so a file below AFTER is not read.
        nxt = rotated[index + 1][0] if index + 1 < len(rotated) else None
        if nxt is not None and nxt - 1 <= after:
            continue
        files.append(path)
    if paths.spool.exists():
        files.append(paths.spool)
    return [line for path in files for line in read_lines(path) if line["seq"] > after]


def receipts(root):
    """The receipts of the Slack lines: seq -> the last receipt line of that seq."""
    return {line["seq"]: line for line in read_lines(Paths(root).receipts)}


def position(root):
    """The highest seq S such that each spool line up to S has a receipt (0 when the first line has none and no line
    went before it). The order of the receipts does not count."""
    done = receipts(root)
    seqs = [line["seq"] for line in spool_lines(root)]
    at = (seqs[0] - 1) if seqs else 0
    for seq in seqs:
        if seq not in done:
            break
        at = seq
    return at


# ---------------------------------------------------------------- what the listener keeps

def classify(event, channel, bot_user):
    """The spool record (the keys after received) for a Slack event, or None for each event that the listener drops with
    no line: another channel, a message or a reaction of the app, a message subtype that is not a human message, and
    each other event type."""
    kind = event.get("type")
    if kind == "message":
        if event.get("channel") != channel or event.get("bot_id") or event.get("user") == bot_user:
            return None
        if event.get("subtype") not in HUMAN_SUBTYPES or not isinstance(event.get("ts"), str):
            return None
        record = {"type": "message", "channel": channel, "ts": event["ts"]}
        if event.get("thread_ts") and event["thread_ts"] != event["ts"]:
            record["thread_ts"] = event["thread_ts"]
        record["user"] = str(event.get("user") or "")
        record["text"] = str(event.get("text") or "")
        return record
    if kind in ("reaction_added", "reaction_removed"):
        item = event.get("item") or {}
        if item.get("type") != "message" or item.get("channel") != channel or event.get("user") == bot_user:
            return None
        if not isinstance(event.get("event_ts"), str) or not isinstance(item.get("ts"), str):
            return None
        return {"type": kind, "channel": channel, "ts": event["event_ts"], "user": str(event.get("user") or ""),
                "reaction": str(event.get("reaction") or ""), "item_ts": item["ts"]}
    return None


class Listener:
    """The work of the listener, with no Slack SDK: the clock, the Slack call and the store are given to it, so a test
    uses fake ones."""

    def __init__(self, root, channel, bot_user, bot_token, spool, state_get, state_set, clock=time.time, call=None,
                 pages=None):
        self.root, self.channel, self.bot_user, self.token = root, channel, bot_user, bot_token
        self.spool, self.state_get, self.state_set, self.clock = spool, state_get, state_set, clock
        self.call = call or slack_call
        self.pages = pages or slack_pages
        self.state = "connecting"
        self.since = iso(clock())
        self.recovering = False
        self.need_recovery = False
        self.recovery_running = False
        self.retry_at = 0.0
        self.last_heartbeat = 0.0
        self.state_lock = threading.Lock()

    # -- the store
    def _set(self, key, value):
        try:
            self.state_set(key, value)
        except Fail as e:
            log(f"cannot write {key}: {e}")

    def heartbeat(self):
        """The heartbeat of the listener. While the socket is connected and the recovery poll is not running, it also
        moves the listen mark to now."""
        now = self.clock()
        with self.state_lock:
            self.last_heartbeat = now
            body = {"at": iso(now), "pid": os.getpid(), "state": self.state, "seq": self.spool.seq, "since": self.since}
            move_mark = self.state == "connected" and not self.recovering
        self._set(HEARTBEAT_KEY, json.dumps(body))
        if move_mark:
            self._set(MARK_KEY, slack_ts(now))

    # -- the connection
    def on_connect(self):
        """The socket is connected (the hello of Slack)."""
        now = self.clock()
        try:
            mark, unread = mark_of(self.state_get(MARK_KEY)), False
        except Fail as e:
            # Not a first start: the mark stays, and the recovery poll reads it when the store reads again.
            log(f"no read of the listen mark: {e}")
            mark, unread = None, True
        with self.state_lock:
            self.state, self.since = "connected", iso(now)
            if mark is None and not unread:
                # A first start: no recovery poll; the gap line with no "from" asks for a recheck of each open card.
                self.recovering, self.need_recovery = False, False
            else:
                self.recovering, self.need_recovery = True, True
        if mark is None:
            if not unread:
                self._set(MARK_KEY, slack_ts(now))
                # A first start: no old message comes as a new one, but each open card gets a recheck.
                self.spool.append({"source": "socket", "type": "gap", "from": None, "to": iso(now)})
        elif now - mark > GAP_SECONDS:
            self.spool.append({"source": "socket", "type": "gap", "from": iso(mark), "to": iso(now)})
        self.heartbeat()

    def on_disconnect(self):
        """The socket is gone. The listen mark moves 1 time here, unless a recovery poll runs, and no more until the
        poll of the next connect ends."""
        now = self.clock()
        with self.state_lock:
            if self.state != "connected":
                return
            self.state, self.since = "disconnected", iso(now)
            move_mark = not self.recovering
        if move_mark:
            self._set(MARK_KEY, slack_ts(now))
        self.heartbeat()

    # -- the events
    def on_message(self, message, ack):
        """A message of the socket: the hello, or an envelope. ack(envelope_id) answers an envelope."""
        kind = message.get("type")
        if kind == "hello":
            self.on_connect()
            return
        envelope = message.get("envelope_id")
        if envelope:
            # The ack comes first: Slack sends the envelope again when it gets no ack in 3 seconds.
            try:
                ack(envelope)
            except Exception as e:  # the write below still runs; a repeat is dropped by the dedup keys
                log(f"ack failed ({type(e).__name__})")
        if kind != "events_api":
            return
        event = (message.get("payload") or {}).get("event") or {}
        record = classify(event, self.channel, self.bot_user)
        if record is None:
            return
        keyed = {"source": "socket"}
        if message["payload"].get("event_id"):
            keyed["event_id"] = message["payload"]["event_id"]
        keyed.update(record)
        self.spool.append(keyed)

    # -- the recovery poll
    def recover(self):
        """Read the history of the channel and spool each human message that the socket did not bring. The listen mark
        moves to the start of the poll only when the poll ends well. A failed read of the mark fails the poll, so it
        runs again later."""
        try:
            mark = mark_of(self.state_get(MARK_KEY))
        except Fail as e:
            log(f"recovery poll failed: {e}")
            return False
        if mark is None:
            return True
        started = self.clock()
        bound = Decimal(slack_ts(max(mark - CLOCK_SKEW_SECONDS, started - RECOVERY_DAYS * 86400)))
        oldest = slack_ts(started - RECOVERY_DAYS * 86400)
        try:
            parents = []
            for m in self.pages(self.token, "conversations.history", {"channel": self.channel, "oldest": oldest, "limit": 200},
                                "messages"):
                ts = m.get("ts")
                if not isinstance(ts, str) or not TS_RE.fullmatch(ts):
                    continue
                if m.get("thread_ts") not in (None, ts):
                    continue  # a reply that Slack shows in the channel too: the thread read brings it
                if Decimal(ts) > bound:
                    self._spool_recovered(dict(m, channel=self.channel))
                latest = m.get("latest_reply")
                if latest and TS_RE.fullmatch(str(latest)) and Decimal(str(latest)) > bound:
                    parents.append(ts)
            for parent in parents:
                for m in self.pages(self.token, "conversations.replies",
                                    {"channel": self.channel, "ts": parent, "oldest": str(bound), "limit": 200}, "messages"):
                    ts = m.get("ts")
                    if isinstance(ts, str) and TS_RE.fullmatch(ts) and ts != parent and Decimal(ts) > bound:
                        self._spool_recovered(dict(m, channel=self.channel, thread_ts=parent))
        except (Fail, ValueError) as e:
            log(f"recovery poll failed: {e}")
            return False
        self._set(MARK_KEY, slack_ts(started))
        return True

    def _spool_recovered(self, message):
        record = classify(dict(message, type="message"), self.channel, self.bot_user)
        if record is not None:
            self.spool.append({"source": "recovery", **record})

    def _recovery_thread(self):
        ok = False
        try:
            ok = self.recover()
        finally:
            with self.state_lock:
                self.recovery_running = False
                if ok:
                    self.recovering, self.need_recovery = False, False
                else:
                    self.retry_at = self.clock() + RECOVERY_RETRY_SECONDS

    def tick(self):
        """Once each second: start the recovery poll when one is due, and write the heartbeat each minute."""
        now = self.clock()
        with self.state_lock:
            start = (self.state == "connected" and self.need_recovery and not self.recovery_running
                     and now >= self.retry_at)
            if start:
                self.recovery_running = True
        if start:
            threading.Thread(target=self._recovery_thread, daemon=True).start()
        if now - self.last_heartbeat >= HEARTBEAT_SECONDS:
            self.heartbeat()


# ---------------------------------------------------------------- the WebSocket address

def check_wss_url(url):
    """Fail unless URL is a WebSocket address that the listener may connect to: the scheme wss, no user info, no port or
    the port 443, and a host that ends with .slack.com (not slack.com). The check reads the parts of the address with
    urlsplit, never a search in its text. When the base URL of the Slack API is an address on this computer (a test),
    ws and a host on this computer are allowed too."""
    try:
        parts = urllib.parse.urlsplit(url)
        host, port = parts.hostname, parts.port
    except ValueError:
        raise Fail("the WebSocket address of Slack is not a valid address")
    if parts.username is not None or parts.password is not None:
        raise Fail("the WebSocket address of Slack has user info; no connection is made")
    test_mode = urllib.parse.urlsplit(api_base()).hostname in LOOPBACK_HOSTS
    if test_mode and parts.scheme in ("ws", "wss") and host in LOOPBACK_HOSTS:
        return
    if parts.scheme == "wss" and port in (None, 443) and host and SLACK_HOST_RE.fullmatch(host):
        return
    raise Fail(f"the WebSocket address of Slack is not allowed (scheme {parts.scheme}, host {host}); no connection is made")


# ---------------------------------------------------------------- the commands

def tokens(root):
    """(bot token, app token). Exit 3 when one is missing or has the wrong prefix. No message holds a value."""
    bot, app = rd.slack_token(root), rd.slack_app_token(root)
    if not bot or not bot.startswith("xoxb-"):
        raise Fail("no SLACK_BOT_TOKEN (xoxb-) in the environment or in .claude/settings.local.json. Run /sofa:setup (step 5)", 3)
    if not app or not app.startswith("xapp-"):
        raise Fail("no SLACK_APP_TOKEN (xapp-) in the environment or in .claude/settings.local.json. "
                   "Run /sofa:readiness: the item slack-socket gives the steps", 3)
    _SECRETS.extend([bot, app])
    return bot, app


def channel_name(root, option):
    name = option
    if not name:
        repo = rd.Repo(root)
        if repo.adlc.exists():
            value = rd.first_token(repo.setup_values().get("Slack", ""))
            name = None if not value or value.lower() == "none" or value.startswith("<") else value
    if not name:
        raise Fail("no Slack channel: section 1 (Slack) of docs/adlc.md has none. Give --channel NAME")
    return name.lstrip("#")


def sofa_dir(root):
    if not Paths(root).sofa.is_dir():
        raise Fail(f"{Paths(root).sofa} is not a folder; give the main folder of the team with --root")
    return Paths(root)


def cmd_run(args):
    root = Path(args.root).resolve()
    paths = sofa_dir(root)
    fd, other = take_lock(paths.listen_lock)
    if fd is None:
        print(f"running pid {other}")
        return 0
    bot, app = tokens(root)
    name = channel_name(root, args.channel)
    channel = find_channel_id(bot, name)
    if channel is None:
        raise Fail(f"the bot cannot see #{name}")
    bot_user = slack_call(bot, "auth.test").get("user_id") or ""
    try:
        from slack_sdk import WebClient
        from slack_sdk.socket_mode import SocketModeClient
        import logging
    except ImportError:
        raise Fail("slack-sdk is not installed. Start the listener with: slack-listen start (it runs uv with slack-listen.lock)")
    stop = threading.Event()
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    spool = Spool(root)
    spool.prune()
    listener = Listener(root, channel, bot_user, bot, spool, lambda key: kv_get(root, key), lambda key, value: kv_set(root, key, value))
    logging.getLogger("slack_sdk").setLevel(logging.WARNING)  # a URL with a ticket goes to no log

    class CheckedClient(SocketModeClient):
        refused = False

        def issue_new_wss_url(self):
            # The app token goes through slack_call, not the WebClient of the SDK: the base URL rule, no proxy for an
            # address on this computer, and a redirect stops the call, so the token never follows a redirect.
            url = slack_call(app, "apps.connections.open").get("url")
            if not isinstance(url, str):
                raise Fail("apps.connections.open: the reply has no url")
            return url

        def connect(self):
            if self.wss_uri is None:
                self.wss_uri = self.issue_new_wss_url()
            try:
                check_wss_url(self.wss_uri)
            except Fail:
                self.refused = True
                raise
            super().connect()

    base = api_base()
    # The SDK sends no call through this client (it reads only its ssl value), so it gets no token.
    web = WebClient(base_url=base if base.endswith("/") else base + "/")
    client = CheckedClient(app_token=app, web_client=web, concurrency=1, logger=logging.getLogger("slack_sdk"))
    client.message_listeners.append(lambda c, message, raw: listener.on_message(
        message, lambda envelope: c.send_socket_mode_response({"envelope_id": envelope})))
    listener.heartbeat()
    try:
        client.connect()
    except Fail as e:
        log(f"no connection: {e}")
        return 1
    except Exception as e:
        log(f"no connection ({type(e).__name__})")
        return 1
    log("listener started")
    code = 0
    while not stop.is_set():
        if client.refused:
            log("a later WebSocket address was refused; the listener stops")
            code = 1
            break
        if listener.state == "connected" and not client.is_connected():
            listener.on_disconnect()
        listener.tick()
        stop.wait(1)
    client.close()
    listener.on_disconnect()
    log("listener stopped")
    return code


def cmd_start(args):
    root = Path(args.root).resolve()
    paths = sofa_dir(root)
    tokens(root)
    uv = shutil.which("uv")
    if not uv:
        raise Fail("uv is not on PATH; the listener needs it (https://docs.astral.sh/uv/)")
    holder = lock_holder(paths.listen_lock)
    if holder is not None:
        print(f"running pid {holder}")
        return 0
    began = iso(time.time())
    out = os.open(paths.log, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    os.fchmod(out, 0o600)
    command = [uv, "run", "--locked", "--no-build", "--script", str(HERE / "slack-listen"), "run", "--root", str(root)]
    if args.channel:
        command += ["--channel", args.channel]
    try:
        proc = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=out, stderr=out, start_new_session=True, close_fds=True)
    finally:
        os.close(out)
    deadline = time.time() + START_WAIT_SECONDS
    while time.time() < deadline:
        if proc.poll() is not None:
            if proc.returncode == 0:  # the lock was taken by another start in the same moment
                print(f"running pid {lock_holder(paths.listen_lock) or 0}")
                return 0
            raise Fail(f"the listener ended at once (exit {proc.returncode}); read .sofa/slack-listen.log")
        beat = heartbeat_of(root)
        if beat and beat.get("state") == "connected" and beat.get("at", "") >= began and beat.get("pid"):
            print(f"started pid {beat['pid']}")
            return 0
        time.sleep(0.2)
    raise Fail(f"the listener runs (pid {proc.pid}) but did not connect in {START_WAIT_SECONDS} seconds; "
               "read .sofa/slack-listen.log and run status")


def heartbeat_of(root):
    value = kv_get(root, HEARTBEAT_KEY) if Paths(root).db.exists() else None
    try:
        beat = json.loads(value) if value else None
    except ValueError:
        return None
    return beat if isinstance(beat, dict) else None


def cmd_status(args):
    root = Path(args.root).resolve()
    paths = sofa_dir(root)
    beat = heartbeat_of(root)
    lines = spool_lines(root)
    print(json.dumps({"heartbeat": beat, "last_seq": lines[-1]["seq"] if lines else 0, "listener": lock_holder(paths.listen_lock)}))
    return 0 if beat else 1


def cmd_stop(args):
    paths = sofa_dir(Path(args.root).resolve())
    pid = lock_holder(paths.listen_lock)
    if not pid or pid <= 1:  # none, or a held lock with no readable pid: nothing to send a signal to
        print("not running")
        return 1
    refused = False
    try:
        if pid > 1:  # never 0 or 1: os.kill(0, ...) reaches the process group of the caller
            os.kill(pid, signal.SIGTERM)
    except (ProcessLookupError, PermissionError) as e:
        refused = isinstance(e, PermissionError)
        if not refused:
            print("not running")
            return 1
    if refused:
        raise Fail(f"pid {pid} holds the lock and is not a process of this user")
    for _ in range(100):
        if lock_holder(paths.listen_lock) is None:
            print(f"stopped pid {pid}")
            return 0
        time.sleep(0.1)
    raise Fail(f"pid {pid} got SIGTERM and still holds the lock after 10 seconds")


# ---------------------------------------------------------------- main

def main(argv=None):
    parser = argparse.ArgumentParser(prog="slack-listen", description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)

    def leaf(name, run):
        p = sub.add_parser(name)
        p.add_argument("--root", default=".")
        p.set_defaults(run=run)
        return p

    for name, run in (("start", cmd_start), ("run", cmd_run)):
        leaf(name, run).add_argument("--channel", help="the channel name (default: Slack of docs/adlc.md)")
    leaf("status", cmd_status)
    leaf("stop", cmd_stop)
    args = parser.parse_args(argv)
    try:
        return args.run(args)
    except Fail as e:
        print(f"slack-listen: {e}", file=sys.stderr)
        return e.code
