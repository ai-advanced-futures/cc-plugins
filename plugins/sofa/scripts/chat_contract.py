"""chat_contract: the chat contract of sofa (ADR-0055), and the helper of a chat adapter script.

A chat adapter is 1 process that connects 1 chat tool. It has 1 folder, .sofa/chat/<adapter>/ of the main folder:

  spool.<first>.jsonl   The chat spool: 1 JSON line for each incoming event and each send result. <first> is the
                        number of the first line of the file. Only the process that holds the adapter lock appends.
  outbox/new/           The chat outbox: 1 file for each send that the door (sofa-chat) wrote.
  outbox/taken/         The adapter renames an entry to this folder BEFORE it sends.
  outbox/uncertain/     The door moves an entry here when its wait ended after the adapter took the entry.
  outbox/done/          An entry with a result.
  cards/                1 file for each decision card with buttons (chat_cards.py), for an adapter that has cards.
  heartbeat             The adapter changes the time of this file at least each 60 seconds.

A spool line is 1 JSON object with a "type":

  message           id, user, text, and thread (the id of the first message of the thread) for a reply
  reaction_added    target (the id of the message), user, reaction (a Slack reaction name, no colons)
  reaction_removed  the same fields
  gap               from, to: the adapter did not listen in this time
  result            entry (the file name of the outbox entry), state (sent, not-sent or uncertain), id (the id of
                    the new message, for a sent post), error (1 line), items (the lines of a read), url (the
                    http or https URL of the message, for a sent link)

The reader gives each line its number: the number of the first line of the file, plus the lines before it. It
accepts only a whole line (it ends with a new line) that is valid. A bad line keeps its number and is skipped.

An outbox entry is 1 JSON object with an "op": post (text, and thread for a reply), react and unreact (target,
reaction), read (target: the id of the first message of a thread), link (target: the id of the message), and card
(key: post the card of this file). The text uses the Slack mark form. read, link and card are optional: sofa-chat
adapter set says which ones the script has.

An adapter script uses the class Adapter (Python), or the commands of this file:

  python3 chat_contract.py message --id ID --user U --text-file F [--thread ID]
  python3 chat_contract.py reaction --target ID --user U --reaction NAME [--removed]
  python3 chat_contract.py take          Print {"entry": NAME, ...the entry} of the next send, or nothing. A card
                                         has its "view", which the script draws.
  python3 chat_contract.py result --entry NAME --state sent|not-sent|uncertain [--id ID] [--error WORDS]
          [--url URL]
  python3 chat_contract.py beat

A script that has cards uses Adapter.cards(), or these commands. An exit code is the code of chat_cards.CardError:

  python3 chat_contract.py card-stale    Print {"message": ID, "view": ...} for each message to edit.
  python3 chat_contract.py card-shown --key KEY --message ID --version N
                                         After an edit, and after a post before its result: ID shows version N of the view.
  python3 chat_contract.py card-press --key KEY --message ID --press ID --user U --name NAME --do choose|ask|undo
          [--option N] [--text-file F] [--rule] [--answer ID]
                                         Print {"view": ..., "words": a line for this person or null}.

The script gets the paths in SOFA_CHAT_SPOOL, SOFA_CHAT_OUTBOX and SOFA_CHAT_HEARTBEAT, and its name in
SOFA_CHAT_ADAPTER. This file uses only the standard library, and no part of it knows a chat tool.
"""

import argparse
import json
import os
import re
import secrets
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

ADAPTERS = ("slack", "generic")      # teams is a reserved name: the Teams mailbox path is outside the contract
EVENT_TYPES = ("message", "reaction_added", "reaction_removed", "gap")
RESULT = "result"
STATES = ("sent", "not-sent", "uncertain")
OPS = ("post", "react", "unreact", "read", "link", "card")
LINE_MAX_BYTES = 256 * 1024
SPOOL_MAX_BYTES = 1024 * 1024
TEXT_MAX_BYTES = 40000
ID_MAX = 256
URL_MAX = 2048
TIME_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
ENTRY_RE = re.compile(r"[0-9]{10,20}-[0-9a-f]{8}\.json")
REACTION_RE = re.compile(r"[a-z0-9_+-]{1,64}")
KEY_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,79}")      # the key of a card: its question ID
# Each character that is not visible ASCII, and each one that breaks a Slack link.
URL_BAD_RE = re.compile(r"""[^!-~]|[<>|"\\]""")
SPOOL_FILE_RE = re.compile(r"spool\.([0-9]{1,18})\.jsonl")
ENV_SPOOL, ENV_OUTBOX, ENV_HEARTBEAT, ENV_ADAPTER = ("SOFA_CHAT_SPOOL", "SOFA_CHAT_OUTBOX", "SOFA_CHAT_HEARTBEAT",
                                                     "SOFA_CHAT_ADAPTER")

# The secret shapes that the door refuses in a text. The same rules as SECRET_SHAPES of sofa-slack; a test compares them.
SECRET_SHAPES = [(name, re.compile(pattern)) for name, pattern in (
    ("secret-slack-token", r"xox[abprs]-[A-Za-z0-9-]{10,}"),
    ("secret-slack-webhook", r"hooks\.slack\.com/services/\S+"),
    ("secret-anthropic-key", r"sk-ant-[A-Za-z0-9_-]{20,}"),
    ("secret-github-token", r"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{20,})"),
    ("secret-aws-key", r"\bAKIA[0-9A-Z]{16}\b"),
    ("secret-google-key", r"\bAIza[0-9A-Za-z_-]{35}\b"),
    ("secret-private-key", r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    ("secret-slack-app-token", r"xapp-[A-Za-z0-9-]{10,}"),
)]


class ContractError(Exception):
    """A value that breaks the chat contract."""


def iso(seconds):
    return datetime.fromtimestamp(seconds, timezone.utc).strftime(TIME_FORMAT)


def secret_problem(text):
    """The (rule, line number) of the first secret shape in TEXT, or None."""
    for number, line in enumerate(text.splitlines(), 1):
        for rule, pattern in SECRET_SHAPES:
            if pattern.search(line):
                return rule, number
    return None


def url_problem(value):
    """Why VALUE is not a plain http or https URL of a message, or None for a good one. The reason never holds VALUE."""
    if not isinstance(value, str) or not value:
        return "the result has no url"
    try:
        parts = urlsplit(value)
        # A port out of its range raises. Python 3.9 also takes 8_0 as a port, so the digits are checked here.
        plain = (parts.scheme in ("http", "https") and parts.hostname
                 and (parts.port is None or re.search(r":[0-9]+$", parts.netloc)))
    except ValueError:
        plain = False
    if not plain or len(value) > URL_MAX or URL_BAD_RE.search(value):
        return "the url is not an http or https URL"
    if "@" in parts.netloc or secret_problem(value):
        return "the url holds a login or a secret"
    return None


# ---------------------------------------------------------------- the folder of an adapter

class Folder:
    """The files of 1 chat adapter, below the folder .sofa of the main folder."""

    def __init__(self, sofa, adapter):
        if adapter not in ADAPTERS:
            raise ContractError(f"no chat adapter with the name {adapter}")
        self.adapter = adapter
        self.dir = Path(sofa) / "chat" / adapter
        self.outbox = self.dir / "outbox"
        self.heartbeat = self.dir / "heartbeat"
        self.lock = self.dir / "adapter.lock"
        self.log = self.dir / "adapter.log"

    def make(self):
        for path in (self.dir.parent, self.dir, self.outbox):
            path.mkdir(mode=0o700, parents=True, exist_ok=True)
        make_outbox(self.outbox)
        return self

    def spool_files(self):
        return spool_files(self.dir)

    def live_spool(self):
        """The spool file that gets the next line. With no file, the first one, whose first number is FIRST."""
        files = self.spool_files()
        return files[-1][1] if files else self.dir / "spool.1.jsonl"


def make_outbox(outbox):
    for name in ("new", "taken", "uncertain", "done"):
        (Path(outbox) / name).mkdir(mode=0o700, parents=True, exist_ok=True)


# ---------------------------------------------------------------- the lines

def is_id(value):
    return (isinstance(value, str) and 0 < len(value) <= ID_MAX
            and not any(ord(c) < 32 or ord(c) == 127 for c in value))


def is_key(value):
    return isinstance(value, str) and KEY_RE.fullmatch(value) is not None


def line_problem(obj):
    """Why OBJ is not a valid spool line, or None when it is valid."""
    if not isinstance(obj, dict):
        return "not a JSON object"
    kind = obj.get("type")
    if kind == "message":
        if not is_id(obj.get("id")):
            return "a message needs an id"
        if "thread" in obj and obj["thread"] is not None and not is_id(obj["thread"]):
            return "thread is not an id"
        if not isinstance(obj.get("user"), str) or not isinstance(obj.get("text"), str):
            return "a message needs user and text"
        return None
    if kind in ("reaction_added", "reaction_removed"):
        if not is_id(obj.get("target")):
            return "a reaction needs a target"
        if not isinstance(obj.get("user"), str) or not isinstance(obj.get("reaction"), str):
            return "a reaction needs user and reaction"
        return None
    if kind == "gap":
        if obj.get("from") is not None and not isinstance(obj["from"], str):
            return "from is not a time"
        return None if isinstance(obj.get("to"), str) else "a gap needs to"
    if kind == RESULT:
        if not isinstance(obj.get("entry"), str) or not ENTRY_RE.fullmatch(obj["entry"]):
            return "a result needs the name of its entry"
        if obj.get("state") not in STATES:
            return "state is not sent, not-sent or uncertain"
        if "id" in obj and obj["id"] is not None and not is_id(obj["id"]):
            return "id is not an id"
        if "items" in obj and not isinstance(obj["items"], list):
            return "items is not a list"
        return None
    return "no known type"


def entry_problem(obj):
    """Why OBJ is not a valid outbox entry, or None when it is valid."""
    if not isinstance(obj, dict):
        return "not a JSON object"
    op = obj.get("op")
    if op == "post":
        if not isinstance(obj.get("text"), str) or not obj["text"].strip():
            return "a post needs a text"
        if len(obj["text"].encode("utf-8")) > TEXT_MAX_BYTES:
            return f"the text is larger than {TEXT_MAX_BYTES} bytes"
        if obj.get("thread") is not None and not is_id(obj["thread"]):
            return "thread is not an id"
        return None
    if op in ("react", "unreact"):
        if not is_id(obj.get("target")):
            return "a reaction needs a target"
        if not isinstance(obj.get("reaction"), str) or not REACTION_RE.fullmatch(obj["reaction"]):
            return "the reaction is not a reaction name"
        return None
    if op in ("read", "link"):
        return None if is_id(obj.get("target")) else f"a {op} needs a target"
    if op == "card":
        return None if is_key(obj.get("key")) else "a card needs a key"
    return "no known op"


def append_line(path, obj):
    """Append OBJ to the spool file PATH as 1 whole line, in 1 write. When the file ends with a part of a line (a
    process stopped in a write), that part gets its new line first, so it stays 1 bad line and takes no later line
    with it. A file that this makes has mode 600. Only the holder of the adapter lock calls it."""
    data = (json.dumps(obj, ensure_ascii=False) + "\n").encode("utf-8")
    if len(data) > LINE_MAX_BYTES:
        raise ContractError(f"a spool line is larger than {LINE_MAX_BYTES} bytes")
    fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_APPEND, 0o600)
    try:
        size = os.fstat(fd).st_size
        if size and os.pread(fd, 1, size - 1) != b"\n":
            data = b"\n" + data
        view = memoryview(data)
        while view:
            view = view[os.write(fd, view):]
    finally:
        os.close(fd)


def spool_files(folder):
    """The spool files of FOLDER as (first number, path), in the order of the numbers."""
    found = []
    try:
        names = os.listdir(folder)
    except OSError:
        return []
    for name in names:
        match = SPOOL_FILE_RE.fullmatch(name)
        if match:
            found.append((int(match.group(1)), Path(folder) / name))
    return sorted(found)


def read_file(path, first, bad=None):
    """The whole lines of the spool file PATH as (number, object). The object is None for a bad line. BAD(number, why)
    gets each bad line. A last part with no new line is not a line yet."""
    try:
        with open(path, "rb") as fh:
            parts = fh.read().split(b"\n")
    except OSError:
        return []
    out = []
    for index, raw in enumerate(parts[:-1]):
        number, obj, why = first + index, None, None
        if len(raw) > LINE_MAX_BYTES:
            why = "too large"
        else:
            try:
                obj = json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, ValueError):
                why = "not JSON"
            else:
                why = line_problem(obj)
        if why is not None:
            obj = None
            if bad is not None:
                bad(number, why)
        out.append((number, obj))
    return out


def count_lines(path):
    """The count of the whole lines of PATH."""
    try:
        with open(path, "rb") as fh:
            return fh.read().count(b"\n")
    except OSError:
        return 0


def last_number(folder):
    """The number of the last whole line of the spool of FOLDER (0 with no line)."""
    files = spool_files(folder)
    if not files:
        return 0
    first, path = files[-1]
    return first + count_lines(path) - 1


def read_spool(folder, after=0, bad=None):
    """The valid lines of the spool of FOLDER with a number above AFTER, as (number, object), in order."""
    files = spool_files(folder)
    out = []
    for index, (first, path) in enumerate(files):
        nxt = files[index + 1][0] if index + 1 < len(files) else None
        if nxt is not None and nxt - 1 <= after:
            continue  # the file ends before the first number of the next file
        for number, obj in read_file(path, first, bad):
            if obj is not None and number > after and (nxt is None or number < nxt):
                out.append((number, obj))
    return out


def rotate(folder, max_bytes=SPOOL_MAX_BYTES):
    """Start a new spool file when the live one is above MAX_BYTES. Return the path of the live file. Only the holder
    of the adapter lock calls it. The old file gets a last new line first, so its count of lines does not change."""
    files = spool_files(folder)
    if not files:
        return Path(folder) / "spool.1.jsonl"
    first, path = files[-1]
    try:
        size = path.stat().st_size
    except OSError:
        return path
    if size <= max_bytes:
        return path
    with open(path, "rb+") as fh:
        fh.seek(-1, os.SEEK_END)
        if fh.read(1) != b"\n":
            fh.write(b"\n")
    fresh = Path(folder) / f"spool.{first + count_lines(path)}.jsonl"
    os.close(os.open(fresh, os.O_WRONLY | os.O_CREAT, 0o600))
    return fresh


# ---------------------------------------------------------------- the outbox

def put(outbox, entry):
    """The door: write ENTRY as a new file of OUTBOX/new and return its name. The file comes by a rename, so the
    adapter never reads a part of it."""
    why = entry_problem(entry)
    if why:
        raise ContractError(why)
    make_outbox(outbox)
    name = f"{time.time_ns()}-{secrets.token_hex(4)}.json"
    tmp = Path(outbox) / ("." + name + ".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(entry, fh, ensure_ascii=False)
        fh.flush()
        os.fsync(fh.fileno())
    os.rename(tmp, Path(outbox) / "new" / name)
    return name


def waiting(outbox):
    """The names of the entries of OUTBOX/new, oldest first."""
    try:
        names = os.listdir(Path(outbox) / "new")
    except OSError:
        return []
    return sorted(name for name in names if ENTRY_RE.fullmatch(name))


def move(outbox, name, source, target):
    """Rename the entry NAME from the folder SOURCE to TARGET. False when it is not in SOURCE."""
    try:
        os.rename(Path(outbox) / source / name, Path(outbox) / target / name)
    except FileNotFoundError:
        return False
    return True


def take(outbox):
    """The adapter: take the oldest entry of OUTBOX/new by a rename to taken/, BEFORE the send. Return (name, entry),
    or None with no entry. The entry is None when the file is not a valid entry: the adapter then writes the result
    not-sent and sends nothing. The adapter never reads taken/ again, so no entry is sent 2 times."""
    for name in waiting(outbox):
        if not move(outbox, name, "new", "taken"):
            continue  # the door took it back in the same moment
        try:
            with open(Path(outbox) / "taken" / name, encoding="utf-8") as fh:
                entry = json.load(fh)
        except (OSError, ValueError):
            entry = None
        return name, (entry if entry_problem(entry) is None else None)
    return None


def where(outbox, name):
    """The folder of the entry NAME (new, taken, uncertain or done), or None."""
    for folder in ("new", "taken", "uncertain", "done"):
        if (Path(outbox) / folder / name).is_file():
            return folder
    return None


def results(lines):
    """entry name -> its first result line, of the (number, object) pairs LINES."""
    found = {}
    for _, obj in lines:
        if obj.get("type") == RESULT:
            found.setdefault(obj["entry"], obj)
    return found


def sweep(folder, adapter, append=None):
    """The holder of the adapter lock, before the adapter starts: each entry of taken/ with no result gets the result
    uncertain, because a process stopped between the take and the result, and no code can know if the send went out.
    Each entry of taken/ then goes to done/. An entry of uncertain/ stays: the door gave its result already.
    APPEND(line) writes the line; with none, the line goes to the live spool file."""
    outbox = Path(folder) / "outbox"
    make_outbox(outbox)
    known = results(read_spool(folder))
    for name in sorted(os.listdir(outbox / "taken")):
        if not ENTRY_RE.fullmatch(name):
            continue
        if name not in known:
            line = {"type": RESULT, "entry": name, "state": "uncertain", "adapter": adapter,
                    "error": "the adapter stopped after it took the entry", "at": iso(time.time())}
            if append is None:
                files = spool_files(folder)
                append_line(files[-1][1] if files else Path(folder) / "spool.1.jsonl", line)
            else:
                append(line)
        move(outbox, name, "taken", "done")


def prune_done(outbox, now, keep_seconds):
    """Delete each file of OUTBOX/done that is older than KEEP_SECONDS, because it holds the words of a message."""
    try:
        entries = list(os.scandir(Path(outbox) / "done"))
    except OSError:
        return
    for entry in entries:
        try:
            if entry.is_file(follow_symlinks=False) and now - entry.stat(follow_symlinks=False).st_mtime >= keep_seconds:
                os.unlink(entry.path)
        except OSError:
            continue


def send(folder, entry, wait_seconds, sleep=time.sleep, clock=time.monotonic):
    """The door: put ENTRY in the outbox of FOLDER and wait up to WAIT_SECONDS for its result line. Return the result
    object, with "entry". When the wait ends and the entry is still in new/, the door takes it back by a rename and
    the state is not-sent. When the adapter took it, the state is uncertain, and the entry goes to uncertain/."""
    outbox = Path(folder) / "outbox"
    mark = last_number(folder)
    name = put(outbox, entry)
    deadline = clock() + wait_seconds
    while True:
        found = results(read_spool(folder, mark)).get(name)
        if found is not None:
            move(outbox, name, "taken", "done")
            return dict(found)
        if clock() >= deadline:
            break
        sleep(0.1)
    if move(outbox, name, "new", "done"):
        return {"type": RESULT, "entry": name, "state": "not-sent",
                "error": f"the adapter did not take the entry in {wait_seconds:g} seconds; it is not sent"}
    found = results(read_spool(folder, mark)).get(name)
    if found is not None:
        move(outbox, name, "taken", "done")
        return dict(found)
    move(outbox, name, "taken", "uncertain")
    return {"type": RESULT, "entry": name, "state": "uncertain",
            "error": f"the adapter took the entry and gave no result in {wait_seconds:g} seconds; do not send it again"}


# ---------------------------------------------------------------- the helper of an adapter script

class Adapter:
    """The file work of a chat adapter script. Make it with Adapter.from_env(). The script calls beat() at least each
    60 seconds, message() and reaction() for each event of the chat tool that a person made (never for its own post or
    its own reaction), and take() then result() for each send."""

    def __init__(self, spool, outbox, heartbeat, name="generic"):
        self.spool, self.outbox, self.heartbeat, self.name = Path(spool), Path(outbox), Path(heartbeat), name
        self._cards, self._drawn = None, {}                      # take(): the name of a card entry -> (key, version)
        make_outbox(self.outbox)

    @classmethod
    def from_env(cls, env=None):
        env = os.environ if env is None else env
        missing = [name for name in (ENV_SPOOL, ENV_OUTBOX, ENV_HEARTBEAT) if not env.get(name)]
        if missing:
            raise ContractError("not set: " + ", ".join(missing) + ". sofa-chat adapter start sets them")
        return cls(env[ENV_SPOOL], env[ENV_OUTBOX], env[ENV_HEARTBEAT], env.get(ENV_ADAPTER, "generic"))

    def _append(self, obj):
        obj = dict(obj, adapter=self.name, at=iso(time.time()))
        why = line_problem(obj)
        if why:
            raise ContractError(why)
        append_line(self.spool, obj)

    def beat(self):
        """Change the time of the heartbeat file."""
        fd = os.open(self.heartbeat, os.O_WRONLY | os.O_CREAT, 0o600)
        try:
            os.utime(fd, None)
        finally:
            os.close(fd)

    def message(self, id, user, text, thread=None):
        obj = {"type": "message", "id": id, "user": user, "text": text}
        if thread is not None and thread != id:
            obj["thread"] = thread
        self._append(obj)

    def reaction(self, target, user, reaction, removed=False):
        self._append({"type": "reaction_removed" if removed else "reaction_added", "target": target, "user": user,
                      "reaction": reaction})

    def gap(self, start, end):
        self._append({"type": "gap", "from": start, "to": end})

    def take(self):
        """The next send as (name, entry), or None. The entry of a card has the `view` to draw. These get their result
        here: a file that is no valid entry, a card that cannot be read, and a card that has a message already, because
        an earlier post of it ended after the wait of the door."""
        while True:
            got = take(self.outbox)
            if got is None:
                return None
            name, entry = got
            why = "the entry is not valid"
            if entry is not None and entry["op"] == "card":
                try:
                    there = self.cards().get(entry["key"])["messages"]
                    if there:
                        self.result(name, "sent", id=there[0]["id"])
                        continue
                    entry["view"] = self.cards().view(entry["key"])
                    self._drawn[name] = entry["key"], entry["view"]["version"]
                except (ContractError, OSError) as e:
                    entry, why = None, e
            if entry is not None:
                return name, entry
            self.result(name, "not-sent", error=why)

    def result(self, entry, state, id=None, error=None, items=None, url=None):
        """The result of the send ENTRY. For a card, the ID of its message goes to the card file first, so the edits find
        the message also after the door stopped its wait."""
        key, version = self._drawn.pop(entry, (None, 0))
        if key and state == "sent" and is_id(id):
            try:
                self.cards().shown(key, id, version)
            except (ContractError, OSError) as e:                # the door writes it again
                print(f"chat_contract: the message of a card is not saved: {e}", file=sys.stderr, flush=True)
        obj = {"type": RESULT, "entry": entry, "state": state}
        if id is not None:
            obj["id"] = id
        if error is not None:
            obj["error"] = " ".join(str(error).split())[:300]
        if items is not None:
            obj["items"] = items
        if url is not None:
            obj["url"] = url
        self._append(obj)

    def cards(self):
        """The cards with buttons of this adapter (chat_cards.Cards). A helper of an older version has no cards()."""
        if self._cards is None:
            from chat_cards import Cards        # chat_cards uses this module
            self._cards = Cards(self.spool.parent)
        return self._cards


def card_command(cards, args):
    """Run 1 of the commands card-..., for a script in another language."""
    if args.command == "card-stale":
        for message, got in cards.stale():
            print(json.dumps({"message": message, "view": got}, ensure_ascii=False))
    elif args.command == "card-shown":
        cards.shown(args.key, args.message, args.version)
    else:
        text = Path(args.text_file).read_text(encoding="utf-8") if args.text_file else ""
        got, words = cards.press(args.key, args.message, args.press, args.user, args.name, args.do,
                                 option=args.option, text=text, rule=args.rule, answer=args.answer)
        print(json.dumps({"view": got, "words": words}, ensure_ascii=False))
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(prog="chat_contract.py", description="the helper of a sofa chat adapter script")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("message")
    p.add_argument("--id", required=True)
    p.add_argument("--user", required=True)
    p.add_argument("--text-file", required=True)
    p.add_argument("--thread")
    p = sub.add_parser("reaction")
    p.add_argument("--target", required=True)
    p.add_argument("--user", required=True)
    p.add_argument("--reaction", required=True)
    p.add_argument("--removed", action="store_true")
    sub.add_parser("take")
    p = sub.add_parser("result")
    p.add_argument("--entry", required=True)
    p.add_argument("--state", required=True, choices=STATES)
    p.add_argument("--id")
    p.add_argument("--error")
    p.add_argument("--url")
    sub.add_parser("beat")
    sub.add_parser("card-stale")
    for name in ("card-shown", "card-press"):
        p = sub.add_parser(name)
        p.add_argument("--key", required=True)
        p.add_argument("--message", required=True)
        if name == "card-shown":
            p.add_argument("--version", required=True, type=int)
    p.add_argument("--press")
    p.add_argument("--user", required=True)
    p.add_argument("--name", default="")
    p.add_argument("--do", required=True, choices=("choose", "ask", "undo"))
    p.add_argument("--option", type=int)
    p.add_argument("--text-file")
    p.add_argument("--rule", action="store_true")
    p.add_argument("--answer")
    args = parser.parse_args(argv)
    try:
        adapter = Adapter.from_env()
        if args.command.startswith("card-"):
            return card_command(adapter.cards(), args)
        if args.command == "message":
            with open(args.text_file, encoding="utf-8") as fh:
                adapter.message(args.id, args.user, fh.read(), args.thread)
        elif args.command == "reaction":
            adapter.reaction(args.target, args.user, args.reaction, args.removed)
        elif args.command == "take":
            got = adapter.take()
            if got is not None:
                print(json.dumps(dict(got[1], entry=got[0]), ensure_ascii=False))
        elif args.command == "result":
            adapter.result(args.entry, args.state, args.id, args.error, url=args.url)
        else:
            adapter.beat()
    except (ContractError, OSError) as e:
        print(f"chat_contract: {e}", file=sys.stderr)
        return getattr(e, "code", 1)
    return 0


if __name__ == "__main__":
    sys.modules["chat_contract"] = sys.modules[__name__]         # chat_cards imports it: 1 module, so 1 ContractError
    sys.exit(main())
