"""The live artifact of the sofa Board (slice F of the spec
`docs/superpowers/specs/2026-12-02-sofa-board-is-a-product-dashboard-with-its-own-server-and-live-artifact-design.md`,
section 4.6). The standard library only. `sofa-board live-shell` and `sofa-board live-data` are its command line.

The Board is read-only for the viewer, so there is no `requests` collection: the capabilities are 2 rules of `db`.

`live-data` writes the data of the Board as `part-<n>.json` (n from 0, `{"n", "html"}`, `html` is a piece of the data text)
and `state.json`. The writer (the role `board-writer`) sets `board_parts/<digest>-<n>` from the parts, then `board/state`
from the state, last. The digest in the name of a part is the digest of the text that the parts hold, so a write that
needs 2 batches never mixes 2 versions, and a page reads only the parts that its state names.

Two digests:

- `digest` is the digest of the data text of this write. It names the parts. It changes at each write, because the text
  holds the stamp `asOf`.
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

HERE = os.path.dirname(os.path.realpath(__file__))
QUIET_MINUTES = 30
LIVE_CAPABILITIES = {"db": {"rules": [
    {"path": "board", "read": "view", "write": "owner"},
    {"path": "board_parts", "read": "view", "write": "owner"}]}}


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
    """The page of the live artifact: the template with the adapter `snapshot` and no data. The page holds only a stamp of
    its own build; the data comes from `board/state` and `board_parts/*`."""
    now = now or dt.datetime.now(dt.timezone.utc)
    return sofa_board.build_page({"asOf": now.isoformat(), "mainHead": "0000000", "title": "Board"}, adapter="snapshot")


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
    """Write the parts and the state of DATA into OUT_DIR, and return the state. Parts of an earlier write in OUT_DIR are
    removed first, so the folder holds exactly the files of this write."""
    now = now or dt.datetime.now(dt.timezone.utc)
    text = sofa_board.data_lines(data)
    parts = sofa_live.split_parts(text, sofa_live.LIVE_PART_BYTES)  # the document of a part, escaped, is at most that
    os.makedirs(out_dir, exist_ok=True)
    for name in os.listdir(out_dir):
        if name == "state.json" or (name.startswith("part-") and name.endswith(".json")):
            os.unlink(os.path.join(out_dir, name))
    sofa_live.write_parts(out_dir, parts, lambda n: "part-%d.json" % n)
    state = {"taken_at": now.isoformat(), "as_of": data.get("asOf"), "main_head": data.get("mainHead"),
             "digest": sofa_live.digest16(text), "change": change, "parts": len(parts), "bytes": len(text.encode("utf-8"))}
    with open(os.path.join(out_dir, "state.json"), "w", encoding="utf-8") as f:
        json.dump(state, f, sort_keys=True)
    return state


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
