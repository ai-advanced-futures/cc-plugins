"""chat_watch: the chat watch of the chat-connector, over the Slack spool and the Teams chat inbox (the code of the
script chat-watch, STORY-526).

  chat-watch watch --root MAIN_FOLDER
      Print 1 JSON line for each new event of Slack and of Teams, each second. 1 owner (.sofa/chat-watch.lock). The
      first line is {"type": "watch-start", ...}; a second watch prints {"type": "watch-running", "pid": N} and exits 0.
  chat-watch ack (--seq N | --key KEY) [--action route|answer|wake] --root MAIN_FOLDER
  chat-watch drop (--seq N | --key KEY) --reason WORDS --root MAIN_FOLDER
  chat-watch drops [--since HOURS] --root MAIN_FOLDER
  chat-watch show (--seq N | --key KEY) --root MAIN_FOLDER
  chat-watch status --root MAIN_FOLDER
      Print 1 JSON line: slack, teams, the process of the watch, the heartbeat of the watch, the Slack position and the
      count of the open Teams events. Exit 0, also with no watch.

An event of a chat adapter (ADR-0055: slack, or generic, the adapter script of the sofa instance) is a line of the
chat spool of that adapter (.sofa/chat/<adapter>/spool.<first>.jsonl), named by its seq; --adapter names the adapter
of a --seq (needed when the team has a generic adapter). A line of an old Slack spool (.sofa/slack-events.jsonl) keeps its seq. The watch prints
no result line of a send; it prints {"type": "send-late", ...} for a result that came after the wait of sofa-chat
ended, and {"type": "adapter-stale", ...} when the generic script writes no heartbeat. It prints {"type": "card-work",
"card": KEY} when a card with buttons (chat_cards.py) has new open work, at the start of the watch, and again each 30
minutes while the work stays; this line has no seq and needs no receipt, because the card file keeps the work. The work
`close` gives no line, because the watch does not read the asks: hitl finds it with `sofa-chat card todo`. A Teams event is a
file of the chat inbox (.sofa/chat/inbox/sofa-hitl/ and sofa-requests/, and their taken/ folders), named by its key
<folder>/<file name>. The receipts are in .sofa/chat-receipts.jsonl (mode 600): 1 line with at, seq or key, action and
reason, and no text. Each append holds the lock .sofa/chat-receipts.lock, and each hour the watch writes the file again
with only the live lines (decision 6). "Slack is set up" comes from the Slack row of section 1 of docs/adlc.md;
"Teams is set up" comes from `sofa-chat show`. The watch writes to the store only with sofa-state.

Exit code: 0 on success, 1 on a failed check, 2 on a usage error.
"""

import argparse
import contextlib
import fcntl
import json
import os
import re
import signal
import stat
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import chat_contract as cc  # noqa: E402
import readiness as rd  # noqa: E402
import slack_listen as sl  # noqa: E402
from chat_cards import Cards, pieces as card_pieces  # noqa: E402

Fail = sl.Fail

# Each key is built from parts: a quoted "chat.<word>.<word>" reads as a Slack method to the scope test of sofa-slack.
KV_CHAT = "chat."
WATCH_HEARTBEAT_KEY = KV_CHAT + "watch.heartbeat"
TEAMS_START_KEY = KV_CHAT + "watch.teams_start"
SEQ_KEY = KV_CHAT + "connector.seq"
PAUSED_KEY = KV_CHAT + "connector.paused"
HANDOVER_KEY = KV_CHAT + "connector.handover"
GENERIC_KEY = KV_CHAT + "adapter.generic.command"
ROUTE_KEY = KV_CHAT + "route."  # chat.route.<adapter>.<message id>
LINK_KEY = KV_CHAT + "link.generic."  # chat.link.generic.<n>: the record of the link card LINK-<n> (chat_door.py)
KEEP_DONE = sl.KEEP_DONE

INBOX_FOLDERS = ("sofa-hitl", "sofa-requests")
PRPOST = "requests:prpost:"
REPORT = "requests:report:"
STATES_SECONDS = 60
HEARTBEAT_SECONDS = 60
POLLER_SECONDS = 180
PRUNE_SECONDS = 3600
REWRITE_SECONDS = 3600
RELEASE_SECONDS = 10  # the time between 2 looks at the held messages of the link cards
KEEP_TAKEN = 30 * 86400
CHAT_TIMEOUT = 30
KILL_GRACE = 5
STALE_SECONDS = 180
STALE_REPEAT_SECONDS = 600
CARD_REPEAT_SECONDS = 1800
CARD_POST_SECONDS = 120  # a card with no message ID is work after this time, because its post can still run
TEXT_CUT = 3000
REASON_MAX = 80
LINE_MAX = 300
EVENT_LIMIT = 1024 * 1024
EVENT_FIELDS = ("card_id", "kind", "event", "turn", "answer")
CARD_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}")
ROUTE_KEYS = (("slack.route.", None), ("hitl.thread.", "hitl:thread:"), ("hitl.option.", "hitl:option:"), ("hitl.", "hitl:card:"))
# decision 16 and 21: the route of a Teams event by the folder of its file and its card ID
TEAMS_ROUTE_KEYS = {
    "sofa-hitl": (("hitl.card.", "hitl:card:"), ("hitl.digest.", "hitl:digest:"), ("hitl.post.card.", PRPOST)),
    "sofa-requests": (("teams.route.", None), ("requests.card.", "requests:request:")),
}


def lock_path(root):
    return sl.Paths(root).sofa / "chat-watch.lock"


def inbox_dir(root):
    return sl.Paths(root).sofa / "chat" / "inbox"


def receipts_lock_path(root):
    return sl.Paths(root).sofa / "chat-receipts.lock"


@contextlib.contextmanager
def receipts_lock(root):
    """Decision 6: an exclusive flock on .sofa/chat-receipts.lock. It waits for the holder. The rewrite and
    each receipt append take it, so no append goes to a receipts file that the rewrite renames over."""
    fd = os.open(receipts_lock_path(root), os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)  # the close releases the lock


# ---------------------------------------------------------------- receipts

def write_receipt(root, action, seq=None, key=None, reason=None, adapter="slack", card=None):
    line = {"seq": seq} if key is None else {"key": key}
    if key is None and adapter != "slack":  # a receipt with no adapter is a receipt of slack, as before ADR-0055
        line["adapter"] = adapter
    line["action"] = action
    if reason is not None:
        line["reason"] = reason
    if card is not None:  # the link card that a `hold` waits for (PLAN-STORY-1327)
        line["card"] = card
    line["at"] = sl.iso(time.time())
    try:
        with receipts_lock(root):  # append_private opens the file after the lock: the rewrite can make a new file
            sl.append_private(sl.Paths(root).receipts, json.dumps(line, ensure_ascii=False) + "\n")
    except OSError as e:
        raise Fail(f"cannot write a receipt to {sl.Paths(root).receipts.name} ({type(e).__name__})") from None


def spool_floor(root, adapter="slack"):
    """The first seq of the oldest spool file of ADAPTER that is kept, or None when no spool file has a line. The live
    spool is read before the list of the rotated files: a rotation between the 2 reads then gives the same first seq 2
    times, not a first seq that is too high."""
    firsts = [first for first, path in cc.spool_files(sl.chat_dir(root, adapter))[:1] if cc.count_lines(path)]
    if adapter == "slack":
        paths = sl.Paths(root)
        firsts += [line["seq"] for line in sl.read_lines(paths.spool)[:1]]
        firsts += [first for first, _ in paths.rotated()]
    return min(firsts) if firsts else None


def rewrite_receipts(root):
    """Decision 6: write the receipts file again with only the live lines. A seq line is live when its seq is
    at or above spool_floor (each seq line is live when no spool file has a line), and a key line when its file is in
    1 of the 4 Teams folders. No line goes by its age. Return the count of the removed lines. With no receipts file, or
    with no line to remove, it writes nothing. A Teams folder that cannot be read, and each other OSError (the lock,
    the temporary file, the write, the rename), stop the rewrite with a Fail and leave the receipts file as it was."""
    try:
        return _rewrite_receipts(root)
    except OSError as e:
        raise Fail(f"rewrite of the receipts failed ({type(e).__name__})") from None


def _rewrite_receipts(root):
    paths = sl.Paths(root)
    with receipts_lock(root):
        try:
            raw = paths.receipts.read_bytes().decode("utf-8", "replace").split("\n")
        except FileNotFoundError:
            return 0
        except OSError as e:
            raise Fail(f"rewrite of the receipts: cannot read {paths.receipts.name} ({type(e).__name__})") from None
        floors = {adapter: spool_floor(root, adapter) for adapter in cc.ADAPTERS}
        try:
            keys = scan_inbox(root, strict=True)
        except OSError as e:
            raise Fail(f"rewrite of the receipts skipped: a Teams folder cannot be read ({type(e).__name__})") from None
        kept = []
        for text in raw:
            try:
                obj = json.loads(text)
            except ValueError:
                continue
            if not isinstance(obj, dict):
                continue
            seq, key = obj.get("seq"), obj.get("key")
            if isinstance(seq, int) and not isinstance(seq, bool):
                floor = floors.get(obj.get("adapter", "slack"))
                if floor is None or seq >= floor:
                    kept.append(text)
            elif isinstance(key, str) and key in keys:
                kept.append(text)
        removed = sum(1 for text in raw if text.strip()) - len(kept)
        if removed == 0:
            return 0
        fd, tmp = tempfile.mkstemp(prefix=".chat-receipts.", suffix=".tmp", dir=paths.sofa)
        try:
            with os.fdopen(fd, "wb") as fh:  # a buffered write writes each byte; os.write can write fewer
                os.fchmod(fh.fileno(), 0o600)
                fh.write("".join(text + "\n" for text in kept).encode("utf-8"))
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp, paths.receipts)
        except BaseException:
            with contextlib.suppress(OSError):
                os.unlink(tmp)
            raise
        return removed


def file_mark(path):
    """The inode, size and change time of PATH, or None when it is not there: a change of the file changes it."""
    try:
        st = os.stat(path)
    except OSError:
        return None
    return st.st_ino, st.st_size, st.st_mtime_ns


def key_receipts(root):
    """The receipts of the Teams events: key -> the list of its receipt lines, in order."""
    out = {}
    for line in sl.read_objects(sl.Paths(root).receipts):
        if isinstance(line.get("key"), str):
            out.setdefault(line["key"], []).append(line)
    return out


def teams_done(lines, in_taken, handover):
    """Decision 14: a route, an answer or a drop; or a wake when the file is in taken/ or before the handover."""
    actions = {line.get("action") for line in lines}
    return bool(actions & {"route", "answer", "drop"}) or ("wake" in actions and (in_taken or not handover))


# ---------------------------------------------------------------- the Teams inbox

def scan_inbox(root, strict=False):
    """The event files: key -> (path, in_taken), each folder then its taken/ folder. Only a regular file whose name
    does not start with "." counts; a symbolic link does not. STRICT: an error other than a missing folder or file
    raises, so a folder that cannot be read does not read as a folder with no file."""
    found = {}
    for folder in INBOX_FOLDERS:
        base = inbox_dir(root) / folder
        for sub, in_taken in ((base, False), (base / "taken", True)):
            try:
                entries = list(os.scandir(sub))
            except FileNotFoundError:
                continue
            except OSError:
                if strict:
                    raise
                continue
            for entry in entries:
                try:
                    regular = entry.is_file(follow_symlinks=False)
                except FileNotFoundError:
                    regular = False
                except OSError:
                    if strict:
                        raise
                    regular = False
                if regular and not entry.name.startswith("."):
                    found[f"{folder}/{entry.name}"] = (Path(entry.path), in_taken)
    return found


def name_order(key):
    """Oldest first by the time_ns head of the name of the waker, then by the name and the folder."""
    folder, name = key.split("/", 1)
    head = name.split("-", 1)[0]
    return (int(head) if head.isdigit() else -1, name, folder)


def read_event(path):
    """(the event, its time) of the file PATH. The event is None when the file holds no JSON object. Return None
    when the file is gone, is a link or is not a regular file."""
    try:
        fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
    except OSError:
        return None
    with os.fdopen(fd, "rb") as handle:
        info = os.fstat(handle.fileno())
        if not stat.S_ISREG(info.st_mode):
            return None
        data = handle.read(EVENT_LIMIT + 1)
    try:
        value = json.loads(data.decode("utf-8")) if len(data) <= EVENT_LIMIT else None
    except (UnicodeDecodeError, ValueError):
        value = None
    return (value if isinstance(value, dict) else None), info.st_mtime


def card_of(event):
    card = event.get("card_id")
    return card if isinstance(card, str) and CARD_RE.fullmatch(card) else None


def teams_route(state_get, folder, event):
    card = card_of(event)
    if card is None:
        return None
    for prefix, label in TEAMS_ROUTE_KEYS[folder]:
        value = state_get(prefix + card)
        if value is not None:
            return value if label is None else label + value
    return f"hitl:teams:{card}" if folder == "sofa-hitl" else None


def cut_texts(event):
    """The event with each text of a message (a dict in a list) cut at TEXT_CUT, and True when a text was cut."""
    cut = False
    shown = {}
    for name, value in event.items():
        if isinstance(value, list):
            items = []
            for item in value:
                if isinstance(item, dict) and isinstance(item.get("text"), str) and len(item["text"]) > TEXT_CUT:
                    item = dict(item, text=item["text"][:TEXT_CUT])
                    cut = True
                items.append(item)
            value = items
        shown[name] = value
    return shown, cut


def prune_taken(root, now):
    for folder in INBOX_FOLDERS:
        taken = inbox_dir(root) / folder / "taken"
        try:
            entries = list(os.scandir(taken))
        except OSError:
            continue
        for entry in entries:
            try:
                if entry.is_file(follow_symlinks=False) and now - entry.stat(follow_symlinks=False).st_mtime >= KEEP_TAKEN:
                    os.unlink(entry.path)
            except OSError:
                continue


def held_cards(root):
    """{seq: card} of each generic message whose last receipt is a hold."""
    return {seq: line.get("card") for seq, line in sl.receipts(root, "generic").items() if line.get("action") == "hold"}


def prune_generic(root, now):
    """The generic spool: delete a file that is not the live one, that the position has passed and that is
    RETAIN_DAYS old, and each such file MAX_AGE_DAYS old. Delete each old file of outbox/done and each old card.
    A file with a held message (PLAN-STORY-1327) stays until MAX_AGE_DAYS, because its text is still necessary after
    the answer."""
    folder = sl.chat_dir(root, "generic")
    files = cc.spool_files(folder)
    at = sl.position(root, "generic") if len(files) > 1 else 0
    held = held_cards(root) if len(files) > 1 else {}
    for (first, path), (nxt, _) in zip(files, files[1:]):
        try:
            age = now - path.stat().st_mtime
        except OSError:
            continue
        if age >= sl.MAX_AGE_DAYS * 86400 or (
                age >= sl.RETAIN_DAYS * 86400 and at >= nxt - 1 and not any(first <= seq < nxt for seq in held)):
            path.unlink(missing_ok=True)
    cc.prune_done(folder / "outbox", now, KEEP_DONE)
    Cards(folder, clock=lambda: now).prune(KEEP_DONE)


# ---------------------------------------------------------------- the 2 states and sofa-chat

def run_chat(root, args):
    """Run sofa-chat (or $SOFA_CHAT) with ARGS and --root ROOT, in its own process group, with a time limit.
    Return (exit code, stdout, stderr)."""
    command = [os.environ["SOFA_CHAT"]] if os.environ.get("SOFA_CHAT") else [sys.executable, str(HERE / "sofa-chat")]
    env = dict(os.environ, SOFA_STATE_DB=str(sl.Paths(root).db))
    try:
        proc = subprocess.Popen([*command, *args, "--root", str(root)], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True, env=env, start_new_session=True)
    except OSError as e:
        return 127, "", f"sofa-chat did not start ({type(e).__name__})"
    try:
        out, err = proc.communicate(timeout=CHAT_TIMEOUT)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
        try:
            proc.communicate(timeout=KILL_GRACE)
        except subprocess.TimeoutExpired:
            pass
        return 124, "", f"sofa-chat did not end after {CHAT_TIMEOUT} seconds"
    return proc.returncode, out, err


def last_line(text):
    lines = [x.strip() for x in (text or "").splitlines() if x.strip()]
    return lines[-1][:LINE_MAX] if lines else ""


def slack_row(root):
    """Decision 17: Slack is set up when the Slack row of section 1 names a channel (not none, not a placeholder)."""
    value = rd.first_token(rd.Repo(root).setup_values().get("Slack", ""))
    return bool(value) and value.lower() != "none" and not value.startswith("<")


def teams_show(sofa_chat):
    """(teams, error): teams is True or False, or None with the error line when `sofa-chat show` fails."""
    code, out, err = sofa_chat(["show"])
    if code == 0:
        try:
            return bool(json.loads(out).get("teams")), None
        except (ValueError, AttributeError):
            return None, {"type": "watch-error", "what": "sofa-chat show", "exit": 0, "line": "the output is no JSON object"}
    return None, {"type": "watch-error", "what": "sofa-chat show", "exit": code, "line": last_line(err)}


# ---------------------------------------------------------------- the watch

class Watcher:
    """The work of the watch, with the store, sofa-chat, the Slack row and the clock given to it."""

    def __init__(self, root, state_get, state_set, sofa_chat, slack_row, clock=time.time):
        self.root, self.state_get, self.state_set, self.clock = root, state_get, state_set, clock
        self.sofa_chat, self.slack_row = sofa_chat, slack_row
        self.slack = self.teams = self.generic = False
        self.handover = False
        self.show_failed = False
        self.printed = {adapter: sl.position(root, adapter) for adapter in cc.ADAPTERS}
        # The send results of each adapter: the ids of the own posts, the result of each entry, and the last line read.
        self.own = {adapter: set() for adapter in cc.ADAPTERS}
        self.results = {adapter: {} for adapter in cc.ADAPTERS}
        self.results_at = {adapter: 0 for adapter in cc.ADAPTERS}
        self.adapter_stale_at = None
        self.cards = Cards(sl.chat_dir(root, "generic"))
        self.cards_printed = {}  # the key of a card -> (the work of its last card-work line, the time of that line)
        self.teams_printed = set()
        self.last_states = self.last_heartbeat = self.last_ensure = self.last_prune = self.last_rewrite = None
        self.stale_at = None
        self.released, self.last_release = set(), None  # (seq, card) of each held message that this process printed again
        self.error = None  # the text of the Fail that stopped the last step, for stderr
        # The marks of the files at the last full read: a step with the same marks reads no file again.
        self.spool_mark = {adapter: None for adapter in cc.ADAPTERS}
        self.receipts_mark = None
        self.receipts_cache = {}
        self.bad_seen = {}

    def start(self):
        out = self.read_states(self.clock(), first=True)
        print_open = self.open_count() if self.teams else 0
        out.append({"type": "watch-start", "slack": self.slack, "teams": self.teams, "generic": self.generic,
                    "from_seq": self.printed["slack"], "generic_from_seq": self.printed["generic"],
                    "teams_open": print_open})
        return out

    def read_states(self, now, first=False):
        """Read the 2 states (decision 17) and the handover key. Print a chats line on a change, a watch-error for a
        failed show 1 time until a run passes, and do the Teams first start when Teams is set up."""
        self.last_states = now
        out = []
        slack = bool(self.slack_row())
        generic = self.state_get(GENERIC_KEY) is not None
        teams, error = teams_show(self.sofa_chat)
        if error is not None:
            if not self.show_failed:
                out.append(error)
            self.show_failed = True
            teams = self.teams
        else:
            self.show_failed = False
        was_handover, self.handover = self.handover, self.state_get(HANDOVER_KEY) == "done"
        if self.handover and not was_handover:
            self.forget_not_done()
        changed = (slack, teams, generic) != (self.slack, self.teams, self.generic)
        was_teams = self.teams
        self.slack, self.teams, self.generic = slack, teams, generic
        if changed and not first:
            out.append({"type": "chats", "slack": slack, "teams": teams, "generic": generic})
        if teams and not was_teams:
            self.last_ensure = None
        if teams and (first or not was_teams):
            self.first_start(now)
        return out

    def forget_not_done(self):
        """Decision 14: at the handover, forget the printed mark of each Teams event that is not done now, so
        a file with a wake receipt and no take prints again in this process."""
        done = self.receipts()
        found = scan_inbox(self.root)
        self.teams_printed = {key for key in self.teams_printed
                              if key not in found or teams_done(done.get(key, []), found[key][1], True)}

    def first_start(self, now):
        """Decision 14: with no key chat.watch.teams_start, each taken file gets the drop teams-first-start."""
        if self.state_get(TEAMS_START_KEY) is not None:
            return
        done = key_receipts(self.root)
        for key, (_, in_taken) in sorted(scan_inbox(self.root).items(), key=lambda kv: name_order(kv[0])):
            if in_taken and not teams_done(done.get(key, []), True, self.handover):
                write_receipt(self.root, "drop", key=key, reason="teams-first-start")
        self.state_set(TEAMS_START_KEY, sl.iso(now))

    def open_count(self):
        done = key_receipts(self.root)
        return sum(1 for key, (_, in_taken) in scan_inbox(self.root).items()
                   if not teams_done(done.get(key, []), in_taken, self.handover))

    def step(self):
        """The work of 1 second. Return the objects to print. A Fail stops the work of the step, keeps the objects
        that the step has already, and goes to self.error, because the position of each of them has moved."""
        out = []
        try:
            self.work(out)
        except Fail as e:
            self.error = str(e)
        return out

    def work(self, out):
        now = self.clock()
        if self.last_rewrite is None or now - self.last_rewrite >= REWRITE_SECONDS:
            # Before the reads of the step, so the reads see the new file. A Fail goes to stderr and does not stop the
            # step; the next try is 1 hour later.
            self.last_rewrite = now
            try:
                rewrite_receipts(self.root)
            except Fail as e:
                self.error = str(e)
        if self.state_get(PAUSED_KEY) != "1":
            if self.last_states is None or now - self.last_states >= STATES_SECONDS:
                out.extend(self.read_states(now))
            if self.slack:
                self.adapter_lines("slack", out)
                out.extend(self.stale(now))
            if self.generic:
                self.held_lines(now, out)  # first, so an older held message goes before a new one
                self.adapter_lines("generic", out)
                out.extend(self.adapter_stale(now))
                out.extend(self.card_lines(now))
            if self.teams:
                self.teams_lines(out)
                if self.last_ensure is None or now - self.last_ensure >= POLLER_SECONDS:
                    out.extend(self.ensure(now))
        if self.last_heartbeat is None or now - self.last_heartbeat >= HEARTBEAT_SECONDS:
            self.last_heartbeat = now
            at = sl.position(self.root)
            beat = {"at": sl.iso(now), "pid": os.getpid(), "position": at, "teams_open": self.open_count() if self.teams else 0}
            if self.generic:
                beat["generic_position"] = sl.position(self.root, "generic")
            self.state_set(WATCH_HEARTBEAT_KEY, json.dumps(beat))
            self.state_set(SEQ_KEY, str(at))
        if self.last_prune is None or now - self.last_prune >= PRUNE_SECONDS:
            self.last_prune = now
            prune_taken(self.root, time.time())  # a file time is wall-clock time, not the clock of the watch
            if self.generic:
                prune_generic(self.root, time.time())
            # An outbox entry with a result holds the words of a message: it goes after KEEP_DONE.
            cc.prune_done(sl.chat_dir(self.root, "slack") / "outbox", time.time(), KEEP_DONE)

    def route_of(self, line, adapter="slack"):
        """Decision 2 and ADR-0055: the value of chat.route.<adapter>.<id>, else of slack.route.<id> (slack only, a key
        of an older version), else a form of the hitl keys, else None. A message uses the id of its thread (its own id
        at the top level), a reaction the id of its message."""
        key = line.get("target") if line["type"] in ("reaction_added", "reaction_removed") else (line.get("thread") or line.get("id"))
        if line["type"] == "gap" or not key:
            return None
        keys = ((ROUTE_KEY + adapter + ".", None),) + (ROUTE_KEYS if adapter == "slack" else ROUTE_KEYS[1:])
        for prefix, label in keys:
            value = self.state_get(prefix + key)
            if value is not None:
                return value if label is None else label + value
        return None

    def read_results(self, adapter, out):
        """Read the new result lines of ADAPTER: keep the id of each own post, and print send-late for a result of an
        entry that the door left in uncertain/ (the wait of sofa-chat ended before the result)."""
        for line in sl.spool_lines(self.root, self.results_at[adapter], adapter, kinds=(cc.RESULT,)):
            self.results_at[adapter] = line["seq"]
            self.results[adapter].setdefault(line["entry"], line)
            if line.get("id"):
                self.own[adapter].add(line["id"])
        outbox = sl.chat_dir(self.root, adapter) / "outbox"
        try:
            names = sorted(os.listdir(outbox / "uncertain"))
        except OSError:
            names = []
        for name in names:
            found = self.results[adapter].get(name)
            if found is not None and cc.move(outbox, name, "uncertain", "done"):
                late = {"type": "send-late", "chat": adapter, "entry": name, "state": found["state"]}
                late.update({k: found[k] for k in ("id", "error") if found.get(k)})
                out.append(late)

    @staticmethod
    def shown(adapter, line, route):
        shown = {"chat": adapter, **line, "route": route}
        if len(shown.get("text") or "") > TEXT_CUT:
            shown["text"], shown["text_cut"] = shown["text"][:TEXT_CUT], True
        return shown

    def held_lines(self, now, out):
        """Print each held message again, in order, when its link card is not open any more (PLAN-STORY-1327). It runs
        each RELEASE_SECONDS, and at once when the spool changed. The chat-connector runs `sofa-chat user hold` on the
        line again, and that call says if the user is linked or refused. After a restart, a held message can come after
        a message with no receipt: adapter_lines prints that one in this same step, so it is not printed here."""
        files = cc.spool_files(sl.chat_dir(self.root, "generic"))
        mark = (tuple(files), file_mark(files[-1][1]) if files else None)
        seen = self.spool_mark["generic"]
        if (self.last_release is not None and now - self.last_release < RELEASE_SECONDS and seen and seen[0] == mark):
            return
        self.last_release = now
        held = held_cards(self.root)
        self.released &= set(held.items())
        waiting = set(held.items()) - self.released
        closed = {card for card in {card for _, card in waiting} if not self.card_open(card)}
        free = {seq: card for seq, card in waiting if card in closed}
        if not free:
            return
        for line in sl.spool_lines(self.root, min(free) - 1, "generic"):
            if line["seq"] in free:
                if line["seq"] <= self.printed["generic"]:
                    out.append(self.shown("generic", line, self.route_of(line, "generic")))
                self.released.add((line["seq"], free[line["seq"]]))

    def card_open(self, card):
        """True when the record of the link card CARD is open. A record that cannot be read counts as open: the message
        stays held, and no message is lost."""
        value = self.state_get(LINK_KEY + str(card).removeprefix("LINK-"))
        try:
            return json.loads(value)["state"] == "open"
        except (TypeError, ValueError, KeyError):
            return True

    def adapter_lines(self, adapter, out):
        """Add the new event lines of the spool of ADAPTER to OUT. The position moves only after the route read of a
        line. With no change of a spool file since the last read that ended, the step reads no file."""
        files = cc.spool_files(sl.chat_dir(self.root, adapter))
        mark = (sl.Paths(self.root).marks() if adapter == "slack" else (tuple(files), file_mark(files[-1][1]) if files else None),
                file_mark(sl.chat_dir(self.root, adapter) / "outbox" / "uncertain"))
        if mark == self.spool_mark[adapter]:
            return
        self.spool_mark[adapter] = None  # a Fail below leaves lines to read, so the next step reads again
        self.read_results(adapter, out)
        bad = []
        for line in sl.spool_lines(self.root, self.printed[adapter], adapter, bad=lambda number, why: bad.append((number, why))):
            route = self.route_of(line, adapter)
            self.printed[adapter] = line["seq"]
            if line["type"] == "message" and line.get("id") in self.own[adapter]:
                # ADR-0055 item 8: the adapter drops its own posts, and the watch drops one that still came.
                write_receipt(self.root, "drop", seq=line["seq"], reason="own-post", adapter=adapter)
                continue
            if line["type"] in ("reaction_added", "reaction_removed"):
                if route is None:
                    write_receipt(self.root, "drop", seq=line["seq"], reason="reaction-not-routed", adapter=adapter)
                    continue
                if route.startswith(PRPOST):
                    write_receipt(self.root, "drop", seq=line["seq"], reason="prpost-read", adapter=adapter)
                    continue
                if route.startswith(REPORT):
                    write_receipt(self.root, "drop", seq=line["seq"], reason="report-read", adapter=adapter)
                    continue
            out.append(self.shown(adapter, line, route))
        seen = self.bad_seen.setdefault(adapter, set())
        for number, why in bad:
            if number not in seen:  # a bad line is skipped and logged 1 time (ADR-0055 item 4)
                seen.add(number)
                self.error = f"the {adapter} spool line {number} is skipped: {why}"
        self.spool_mark[adapter] = mark

    def adapter_stale(self, now):
        """adapter-stale when the heartbeat file of the generic script is older than STALE_SECONDS, or is not there."""
        try:
            at = os.stat(sl.chat_dir(self.root, "generic") / "heartbeat").st_mtime
        except OSError:
            at = None
        if at is not None and time.time() - at <= STALE_SECONDS:  # a file time is wall-clock time
            self.adapter_stale_at = None
            return []
        if self.adapter_stale_at is not None and now - self.adapter_stale_at < STALE_REPEAT_SECONDS:
            return []
        self.adapter_stale_at = now
        return [{"type": "adapter-stale", "adapter": "generic", "heartbeat_at": sl.iso(at) if at is not None else None}]

    def card_lines(self, now):
        """card-work for each card whose open work has a new piece, or whose line is CARD_REPEAT_SECONDS old. hitl then
        runs `sofa-chat card todo`, which calculates the work again, so a lost or a second line does no harm."""
        out, before, self.cards_printed = [], self.cards_printed, {}
        for card in self.cards.all():
            pieces = {piece for piece in card_pieces(card)
                      if piece[0] != "post" or now - card["made_at"] >= CARD_POST_SECONDS}
            if not pieces:
                continue
            old, at = before.get(card["key"], (set(), None))
            if pieces - old or now - at >= CARD_REPEAT_SECONDS:
                at = now
                out.append({"type": "card-work", "card": card["key"]})
            self.cards_printed[card["key"]] = (pieces, at)
        return out

    def receipts(self):
        """key_receipts, read again only when the receipts file changed."""
        mark = file_mark(sl.Paths(self.root).receipts)
        if mark is None or mark != self.receipts_mark:
            self.receipts_cache, self.receipts_mark = key_receipts(self.root), mark
        return self.receipts_cache

    def teams_lines(self, out):
        """Add the new events of the Teams inbox to OUT. A key counts as printed only after its route read."""
        done = self.receipts()
        for key, (path, in_taken) in sorted(scan_inbox(self.root).items(), key=lambda kv: name_order(kv[0])):
            if key in self.teams_printed or teams_done(done.get(key, []), in_taken, self.handover):
                continue
            read = read_event(path)
            if read is None and not in_taken:  # moved to taken/ between the scan and the read: read it there
                read = read_event(path.parent / "taken" / path.name)
            if read is None:
                continue
            event, mtime = read
            if event is None:
                self.teams_printed.add(key)
                write_receipt(self.root, "drop", key=key, reason="teams-file-not-json")
                continue
            folder = key.split("/", 1)[0]
            route = teams_route(self.state_get, folder, event)
            self.teams_printed.add(key)
            if route is not None and route.startswith(PRPOST) and event.get("event") in ("answered", "expired"):
                write_receipt(self.root, "drop", key=key, reason="prpost-read")
                continue
            body, cut = cut_texts(event)
            shown = {"chat": "teams", "key": key, "received": sl.iso(mtime)}
            shown.update({name: None for name in EVENT_FIELDS})
            shown.update(body)
            shown.update(chat="teams", key=key, received=sl.iso(mtime), route=route)
            if cut:
                shown["text_cut"] = True
            out.append(shown)

    def ensure(self, now):
        """Decision 11: sofa-chat poller ensure. Print only a started or held: line, and an exit that is not 0."""
        self.last_ensure = now
        code, out, err = self.sofa_chat(["poller", "ensure"])
        if code != 0:
            return [{"type": "watch-error", "what": "sofa-chat poller ensure", "exit": code, "line": last_line(err)}]
        return [{"type": "poller", "line": text.strip()[:LINE_MAX]} for text in out.splitlines()
                if text.startswith("started") or text.startswith("held:")]

    def stale(self, now):
        value = self.state_get(sl.HEARTBEAT_KEY)
        try:
            beat = json.loads(value) if value else None
        except ValueError:
            beat = None
        at = sl.parse_iso(beat.get("at")) if isinstance(beat, dict) else None
        if at is not None and now - at <= STALE_SECONDS:
            self.stale_at = None
            return []
        if self.stale_at is not None and now - self.stale_at < STALE_REPEAT_SECONDS:
            return []
        self.stale_at = now
        return [{"type": "listener-stale", "heartbeat_at": sl.iso(at) if at is not None else None}]


def emit(obj):
    print(json.dumps(obj, ensure_ascii=False), flush=True)


# ---------------------------------------------------------------- the commands

def root_of(args):
    root = Path(args.root).resolve()
    sl.sofa_dir(root)
    return root


def spool_line(root, seq, adapter="slack"):
    for line in sl.spool_lines(root, seq - 1, adapter):
        if line["seq"] == seq:
            return line
    return None


def check_seq(root, seq, adapter="slack"):
    if spool_line(root, seq, adapter) is None:
        raise Fail(f"no {adapter} spool line with seq {seq}", 2)


def check_key(root, key):
    """The path of the file of KEY and True when it is in taken/. Exit 2 for a key of another form or with no file."""
    folder, _, name = key.partition("/")
    if folder not in INBOX_FOLDERS or not name or "/" in name or ".." in name or name.startswith(".") or "\0" in name:
        raise Fail("--key must be sofa-hitl/<name> or sofa-requests/<name>, with no /, no .. and no leading . in the name", 2)
    base = inbox_dir(root) / folder
    for path, in_taken in ((base / name, False), (base / "taken" / name, True)):
        try:
            if stat.S_ISREG(os.lstat(path).st_mode):
                return path, in_taken
        except OSError:
            continue
    raise Fail(f"no event file for the key {key}", 2)


def move_after_handover(root, key, path, in_taken):
    """Decision 14: after the handover, a route, an answer or a drop of a key moves its file to taken/."""
    if in_taken or sl.kv_get(root, HANDOVER_KEY) != "done":
        return
    target = path.parent / "taken" / path.name
    target.parent.mkdir(mode=0o700, exist_ok=True)
    try:
        os.replace(path, target)
    except FileNotFoundError:
        if target.is_file():  # sofa-chat inbox take moved it first: the file is in taken/, as this move wants
            return
        raise Fail(f"the event file of the key {key} is gone; the receipt is written") from None
    os.utime(target, None)


def seq_adapter(root, args):
    """Set args.adapter for a --seq. With no --adapter it is slack, but only for a team with no generic adapter: with
    both adapters, a Slack line and a generic line can have the same seq, so a call with no --adapter is refused."""
    if args.adapter is None:
        if sl.Paths(root).db.exists() and sl.kv_get(root, GENERIC_KEY) is not None:
            raise Fail("give --adapter slack or --adapter generic (the chat value of the line): "
                       "the team has a generic adapter, and each adapter has its own seq numbers", 2)
        args.adapter = "slack"


def cmd_ack(args):
    root = root_of(args)
    if args.key is None:
        if args.action == "wake":
            raise Fail("--action wake is only for a --key", 2)
        seq_adapter(root, args)
        check_seq(root, args.seq, args.adapter)
        write_receipt(root, args.action, seq=args.seq, adapter=args.adapter)
        return 0
    path, in_taken = check_key(root, args.key)
    write_receipt(root, args.action, key=args.key)
    if args.action != "wake":
        move_after_handover(root, args.key, path, in_taken)
    return 0


def cmd_drop(args):
    root = root_of(args)
    reason = args.reason.strip()
    if not reason or len(reason) > REASON_MAX or "\n" in reason or "\r" in reason:
        raise Fail(f"--reason must be 1 line of 1 to {REASON_MAX} characters", 2)
    if args.key is None:
        seq_adapter(root, args)
        check_seq(root, args.seq, args.adapter)
        write_receipt(root, "drop", seq=args.seq, reason=reason, adapter=args.adapter)
        return 0
    path, in_taken = check_key(root, args.key)
    write_receipt(root, "drop", key=args.key, reason=reason)
    move_after_handover(root, args.key, path, in_taken)
    return 0


def cmd_drops(args):
    root = root_of(args)
    since = time.time() - args.since * 3600 if args.since is not None else 0
    counts = {}
    for line in sl.read_objects(sl.Paths(root).receipts):
        at = sl.parse_iso(line.get("at"))
        if line.get("action") == "drop" and (at or 0) >= since:
            reason = str(line.get("reason", ""))
            counts[reason] = counts.get(reason, 0) + 1
    print(json.dumps({"total": sum(counts.values()), "by_reason": dict(sorted(counts.items()))}, ensure_ascii=False))
    return 0


def cmd_show(args):
    root = root_of(args)
    if args.key is None:
        seq_adapter(root, args)
        line = spool_line(root, args.seq, args.adapter)
        if line is None:
            raise Fail(f"no {args.adapter} spool line with seq {args.seq}")
        print(json.dumps(line, ensure_ascii=False))
        return 0
    path, _ = check_key(root, args.key)
    read = read_event(path)
    if read is None or read[0] is None:
        raise Fail(f"the file of the key {args.key} holds no JSON object")
    print(json.dumps(dict(read[0], key=args.key), ensure_ascii=False))
    return 0


def cmd_status(args):
    root = root_of(args)
    teams, _ = teams_show(lambda a: run_chat(root, a))
    teams = bool(teams)
    value = sl.kv_get(root, WATCH_HEARTBEAT_KEY) if sl.Paths(root).db.exists() else None
    try:
        beat = json.loads(value) if value else None
    except ValueError:
        beat = None
    handover = sl.Paths(root).db.exists() and sl.kv_get(root, HANDOVER_KEY) == "done"
    opened = 0
    if teams:
        done = key_receipts(root)
        opened = sum(1 for key, (_, in_taken) in scan_inbox(root).items() if not teams_done(done.get(key, []), in_taken, handover))
    generic = sl.Paths(root).db.exists() and sl.kv_get(root, GENERIC_KEY) is not None
    print(json.dumps({"slack": slack_row(root), "teams": teams, "generic": generic, "watch": sl.lock_holder(lock_path(root)),
                      "heartbeat": beat if isinstance(beat, dict) else None, "position": sl.position(root),
                      "generic_position": sl.position(root, "generic"), "teams_open": opened}))
    return 0


def cmd_watch(args):
    root = Path(args.root).resolve()
    paths = sl.Paths(root)
    if not paths.db.is_file():
        print(f"chat-watch: {paths.db} is not there; give the main folder of the team with --root", file=sys.stderr)
        return 2
    fd, other = sl.take_lock(lock_path(root))
    if fd is None:
        emit({"type": "watch-running", "pid": other})
        return 0
    watcher = Watcher(root, lambda key: sl.kv_get(root, key), lambda key, value: sl.kv_set(root, key, value),
                      lambda a: run_chat(root, a), lambda: slack_row(root))
    stop = threading.Event()
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    for obj in watcher.start():
        emit(obj)
    while not stop.is_set():
        for obj in watcher.step():
            emit(obj)
        if watcher.error is not None:
            print(f"chat-watch: {watcher.error}", file=sys.stderr, flush=True)
            watcher.error = None
        stop.wait(1)
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(prog="chat-watch", description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)

    def leaf(name, run, target=False):
        p = sub.add_parser(name)
        p.add_argument("--root", default=".")
        p.set_defaults(run=run)
        if target:
            group = p.add_mutually_exclusive_group(required=True)
            group.add_argument("--seq", type=int)
            group.add_argument("--key")
            p.add_argument("--adapter", choices=cc.ADAPTERS, help="the chat adapter of --seq: the chat value of the line (needed when the team has a generic adapter)")
        return p

    leaf("watch", cmd_watch)
    leaf("status", cmd_status)
    leaf("ack", cmd_ack, True).add_argument("--action", choices=("route", "answer", "wake"), default="route")
    leaf("drop", cmd_drop, True).add_argument("--reason", required=True)
    leaf("drops", cmd_drops).add_argument("--since", type=float, help="count the drops of the last HOURS hours")
    leaf("show", cmd_show, True)
    args = parser.parse_args(argv)
    try:
        return args.run(args)
    except Fail as e:
        print(f"chat-watch: {e}", file=sys.stderr)
        return e.code
