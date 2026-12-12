"""The queue of changed items of PLAN-STORY-988: 3 cache files in `<beads>/plan-github/`.

`wanted.json` holds the `plan_hash` of each publishable record, `published.json` the `plan_hash` of the value that an apply
published, and `marks.json` the marks of the sweep. `due` and `mark` read and replace only these files under
`plan-github/files.lock`, and take no store lock (ADR-0035, the 3rd exception). The store stays the truth: a file that is
missing or bad gives `stale` or `full`, never an empty due list."""
from __future__ import annotations

import copy
import errno
import fcntl
import json
import os
import time
from contextlib import contextmanager
from pathlib import Path

from . import PlanError, model
from .proc import atomic_json, folder_of, private_folder

FOLDER = "plan-github"
WANTED, PUBLISHED, MARKS, LOCK = "wanted.json", "published.json", "marks.json", "files.lock"
LOCK_WAIT = 5.0  # seconds; a holder of files.lock waits for no other lock (decision 10)
VOLATILE = ("events", "revision", "pending", "native_id", "heal", "drift")  # record keys that no render reads
PUBLISHABLE = {*model.WORK_TYPES, "Milestone"}


def _folder(workspace, make=False):
    beads = Path(workspace.beads_dir)
    folder = private_folder(beads, FOLDER) if make else folder_of(beads, FOLDER)
    if folder is None:
        raise PlanError(f"{FOLDER} is not a folder")
    return folder


@contextmanager
def files_lock(workspace):
    """Hold `plan-github/files.lock` for 1 read or 1 replace. Wait at most 5 s."""
    folder = _folder(workspace, make=True)
    descriptor = os.open(folder / LOCK, os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0), 0o600)
    try:
        end = time.monotonic() + LOCK_WAIT
        while True:
            try:
                fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError as exc:
                if exc.errno not in (errno.EAGAIN, errno.EACCES) or time.monotonic() >= end:
                    raise PlanError(f"{FOLDER}/{LOCK} is busy; run the command again") from None
                time.sleep(0.05)
        yield folder
    finally:
        os.close(descriptor)


def _load(folder, name):
    try:
        value = json.loads((folder / name).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return value if isinstance(value, dict) else None


def _inputs(record):
    """The digest of the parts of a record that a render can read. A heartbeat or a binding save of an apply keeps it."""
    data = copy.deepcopy({key: value for key, value in record.items() if key not in VOLATILE})
    fields = data.get("fields", {})
    fields.pop("claim", None)
    bound = fields.pop("github", None) or {}
    fields.pop("jira", None)  # the binding of the Jira provider is no input of a GitHub render (PLAN-FEATURE-99)
    fields["github_number"] = bound.get("number")
    return model.digest(data)


def _identity(record):
    return model.digest([record["id"], record["fields"].get("aliases") or [], record.get("path")])


def _links(record, records):
    """The IDs that the wanted value of `record` reads by a field: parent, blockers, milestone, and its item (a criterion)."""
    fields = record["fields"]
    names = [fields.get("parent"), fields.get("milestone"), *(fields.get("blocked_by") or [])]
    if fields["type"] == "AcceptanceCriterion":
        names.append(fields.get("item"))
    found = []
    for name in filter(None, names):
        try:
            found.append(model.resolve(records, name)["id"])
        except PlanError:
            continue
    return found


def _compute(workspace, records, selected, display=None):
    from . import github  # github imports this module

    config = github._config(records)
    display = display or github._PublicationText(workspace, records)
    criteria = github._criteria(records)
    items = {}
    for record in selected:
        try:
            value, refs = github._plan_side(workspace, records, record, config, display, criteria)
            items[record["id"]] = {"plan_hash": github.plan_hash(value), "refs": refs,
                                   "keys": github.sweep_keys(workspace, record["id"], value, config),  # PLAN-STORY-989
                                   "number": (record["fields"].get("github") or {}).get("number")}
            if "labels" in value:
                items[record["id"]]["managed"] = value["labels"]
        except PlanError as exc:
            # A record that cannot render is not due: its apply would stop on the same error (D-11392).
            items[record["id"]] = {"plan_hash": None, "refs": [], "error": str(exc)}
    return items, display.prd_hash


def _depth(record, records):
    depth, seen, current = 0, set(), record
    while current["fields"].get("parent") and current["id"] not in seen:
        seen.add(current["id"])
        try:
            current = model.resolve(records, current["fields"]["parent"])
        except PlanError:
            break
        depth += 1
    return depth


def _table(records):
    """The inputs, the identity and the links of each record: what `update` compares with the next write."""
    return {r["id"]: {"inputs": _inputs(r), "identity": _identity(r), "links": _links(r, records),
                      "type": r["fields"]["type"]} for r in records}


def rebuild(workspace, records):
    """Write the full `wanted.json` from 1 store read. The caller holds the store lock."""
    from . import github

    records = model.Records(records)
    selected = [r for r in records if r["fields"]["type"] in PUBLISHABLE]
    items, prd = _compute(workspace, records, selected)
    for record in selected:
        items[record["id"]]["depth"] = _depth(record, records)
    value = {"render": github.RENDER, "prd": prd, "items": items, "records": _table(records),
             "project": github._config(records)}  # the board config of the sweep, which reads no store (PLAN-STORY-989)
    with files_lock(workspace) as folder:
        atomic_json(folder / WANTED, value)
        # D-11511: a mark of an ID that is not in the new items is removed in the same files.lock hold.
        marks = _load(folder, MARKS)
        dropped = sorted(key for key in (marks or {}).get("marks") or {} if key not in items)
        if dropped:
            marks["marks"] = {key: row for key, row in marks["marks"].items() if key in items}
            atomic_json(folder / MARKS, marks)
    return {"rebuilt": len(items), "dropped_marks": dropped}


def stale(workspace):
    """Delete `wanted.json`, so the next `due` asks for a rebuild. A failed delete is ignored (decision 3d)."""
    try:
        folder = folder_of(Path(workspace.beads_dir), FOLDER)
        if folder is not None:
            (folder / WANTED).unlink(missing_ok=True)
    except OSError:
        pass
    workspace.queue_state = "stale"


def update(workspace, written, records):
    """Update the entries of the written record and of its affected set after a store write (decision 3a).
    The caller holds the store lock. An error deletes `wanted.json`."""
    try:
        _update(workspace, written, records if isinstance(records, model.Records) else model.Records(records))
    except Exception:
        stale(workspace)


def _update(workspace, written, records):
    from . import github

    folder = folder_of(Path(workspace.beads_dir), FOLDER)
    if folder is None or not (folder / WANTED).exists():
        return  # no file: `due` already gives `stale` or `full`
    with files_lock(workspace) as folder:
        wanted = _load(folder, WANTED)
    if not wanted or wanted.get("render") != github.RENDER or not isinstance(wanted.get("records"), dict):
        return stale(workspace)
    table = wanted["records"]
    old = table.get(written["id"])
    if old is None or old["identity"] != _identity(written) or set(table) != {r["id"] for r in records}:
        return stale(workspace)  # a new, removed or renamed record: a text name can resolve to another record (D-11191)
    if written["fields"]["type"] == "Project":
        return stale(workspace)  # the publication config
    if old["inputs"] == _inputs(written):
        return
    name = written.get("path") or written["id"]
    affected = {written["id"], *old["links"], *_links(written, records)}
    affected.update(identifier for identifier, row in table.items() if written["id"] in row["links"])
    affected.update(identifier for identifier, item in wanted["items"].items() if name in item.get("refs", ()))
    selected = [r for r in records if r["id"] in affected and r["fields"]["type"] in PUBLISHABLE]
    items, prd = _compute(workspace, records, selected)
    if prd != wanted.get("prd"):
        return stale(workspace)
    for record in selected:
        items[record["id"]]["depth"] = _depth(record, records)
    with files_lock(workspace) as folder:
        current = _load(folder, WANTED)
        if current is None or current.get("render") != github.RENDER:
            return stale(workspace)
        current["items"].update(items)
        current["records"][written["id"]] = _table([written])[written["id"]]
        current["records"][written["id"]]["links"] = _links(written, records)
        atomic_json(folder / WANTED, current)


def due(workspace):
    """The due list (decision 4). Files only: no store lock and no GitHub call."""
    from . import github

    folder = folder_of(Path(workspace.beads_dir), FOLDER)
    if folder is None:
        return {"full": "first", "stale": False, "due": []}
    with files_lock(workspace) as folder:
        wanted, published, marks = _load(folder, WANTED), _load(folder, PUBLISHED), _load(folder, MARKS) or {}
    if published is None:
        return {"full": "first", "stale": False, "due": []}
    if published.get("render") != github.RENDER or (wanted is not None and wanted.get("render") != github.RENDER):
        return {"full": "render", "stale": False, "due": []}
    if wanted is None or not isinstance(wanted.get("items"), dict) or _before_989(wanted):
        return {"full": None, "stale": True, "due": []}
    if wanted.get("prd") != github._PublicationText.prd_digest(workspace):
        return {"full": None, "stale": True, "due": []}
    done = published.get("items") or {}
    rows, errors = [], []
    for identifier, item in wanted["items"].items():
        if item.get("plan_hash") is None:
            errors.append(identifier)  # D-11441: not due, and not silent
            continue
        since = None
        if identifier in (marks.get("marks") or {}):
            reason = "mark"
            since = (marks["marks"][identifier] or {}).get("since")
        elif identifier not in done:
            reason = "new"
        elif done[identifier].get("plan_hash") != item["plan_hash"]:
            reason = "changed"
        else:
            continue
        row = {"id": identifier, "plan_hash": item["plan_hash"], "reason": reason}
        if reason == "mark":
            row["since"] = since
        rows.append((item.get("depth", 0), identifier, row))
    # D-11511: a mark of an ID that is not in wanted.json is not a due row.
    result = {"full": None, "stale": False, "due": [row for _depth, _id, row in sorted(rows, key=lambda x: (x[0], x[1]))]}
    if errors:
        result["errors"] = {"count": len(errors), "ids": sorted(errors),
                            "note": "these records cannot render, so they are not due; a full apply stops on the same error"}
    return result


def _before_989(wanted):
    """True for a file of a build before PLAN-STORY-989: no `project` block, or an entry with a `plan_hash` and no `keys` or
    no `number`."""
    return not isinstance(wanted.get("project"), dict) or any(
        isinstance(item, dict) and item.get("plan_hash") is not None
        and (not isinstance(item.get("keys"), dict) or "number" not in item)
        for item in wanted["items"].values())


def sweep_files(workspace):
    """`wanted.json` and `published.json` for the sweep, in 1 files.lock hold. The caller checked them with `due`."""
    with files_lock(workspace) as folder:
        wanted, published = _load(folder, WANTED), _load(folder, PUBLISHED)
    if wanted is None or published is None or _before_989(wanted):
        raise PlanError("the queue files changed during the sweep; run the sweep again")
    return wanted, published


def sweep_mark(workspace, marks):
    """Add the marks of a sweep (PLAN-STORY-989 decision 3) in 1 files.lock hold. An item that is marked keeps its older
    `since`, and an ID that is no longer wanted gets no mark. None when a full apply started during the sweep."""
    with files_lock(workspace) as folder:
        published, wanted = _load(folder, PUBLISHED) or {}, _load(folder, WANTED) or {}
        if published.get("active"):
            return None
        current = _load(folder, MARKS) or {}
        table = current.setdefault("marks", {})
        since, added = model.timestamp(), []
        for identifier, reason in sorted(marks.items()):
            if identifier in (wanted.get("items") or {}) and identifier not in table:
                table[identifier] = {"since": since, "reason": reason}
                added.append(identifier)
        if added:
            atomic_json(folder / MARKS, current)
    return added


def active(workspace, on):
    """Set or clear `active` in `published.json` (PLAN-STORY-989 decision 4): a full apply runs, so the board is half written.
    With no `published.json` the queue gives `full`, so nothing is written."""
    with files_lock(workspace) as folder:
        value = _load(folder, PUBLISHED)
        if value is None or bool(value.get("active")) == on:
            return
        if on:
            value["active"] = True
        else:
            value.pop("active", None)
        atomic_json(folder / PUBLISHED, value)


def mark(workspace, identifiers, reason):
    """Add marks under files.lock only (decision 4). PLAN-STORY-989 calls it."""
    if not reason or not identifiers:
        raise PlanError("mark needs at least 1 ID and --reason")
    with files_lock(workspace) as folder:
        # Each ID maps to the ID of a publishable item in wanted.json (no store lock). An unknown ID is refused:
        # its apply would fail on each run, and a lower-case ID would never clear (PR 4340 review).
        wanted = _load(folder, WANTED)
        if wanted is None or not isinstance(wanted.get("items"), dict):
            raise PlanError("the queue has no wanted items; run plan github due --rebuild, then mark again")
        known = {key.upper(): key for key in wanted["items"]}
        canonical, unknown = [], []
        for identifier in identifiers:
            found = known.get(str(identifier).upper())
            (canonical if found else unknown).append(found or identifier)
        if unknown:
            raise PlanError(f"mark refuses an ID that is not a publishable item: {', '.join(sorted(unknown))}; "
                            "nothing was marked")
        marks = _load(folder, MARKS) or {}
        table = marks.setdefault("marks", {})
        since = model.timestamp()
        for identifier in canonical:
            table[identifier] = {"since": since, "reason": reason}
        atomic_json(folder / MARKS, marks)
    return {"marked": sorted(set(canonical)), "since": since}


def published(workspace, entries, started):
    """Save the entries of published items (decision 5), and remove each mark of these items that is older than `started`."""
    from . import github

    with files_lock(workspace) as folder:
        value = _load(folder, PUBLISHED)
        if value is None or value.get("render") != github.RENDER:
            value = {"render": github.RENDER, "items": {}}
        value["items"].update(entries)
        atomic_json(folder / PUBLISHED, value)
        marks = _load(folder, MARKS)
        if marks and marks.get("marks"):
            kept = {key: mark for key, mark in marks["marks"].items() if key not in entries or mark["since"] >= started}
            if kept != marks["marks"]:
                marks["marks"] = kept
                atomic_json(folder / MARKS, marks)


def known(workspace, identifier):
    """The published entry and the mark of 1 item, for the `same` outcome. None when a file is missing."""
    from . import github

    folder = folder_of(Path(workspace.beads_dir), FOLDER)
    if folder is None or not (folder / PUBLISHED).exists():
        return None, None
    with files_lock(workspace) as folder:
        value, marks = _load(folder, PUBLISHED), _load(folder, MARKS) or {}
    if not value or value.get("render") != github.RENDER:
        return None, None
    return (value.get("items") or {}).get(identifier), (marks.get("marks") or {}).get(identifier)
