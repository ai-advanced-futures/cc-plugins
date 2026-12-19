"""`compact`: make the local store smaller and replace the backup ref with 1 forced Beads push (PLAN-STORY-1191).

ADR-0035 decision 6 and ADR-0020 decision 9 give the rules. The old history stays on the remote as Dolt data that a
clone of `refs/dolt/data` can read (D-12477, D-12589), not as Git ancestors: Dolt starts a new Git history after 64
commits. The only `--force` of a push in Plan is the 1 forced Beads push of `_force_push` here.
"""
from __future__ import annotations

import contextlib
import hashlib
import json
import os
import re
import shutil
import tempfile
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import yaml

from . import PlanError, model
from . import workspace as plan_workspace
from .beads import CHECK_TIMED_OUT, FSCK_SHARE, BeadsError, CheckTimeout
from .proc import (
    DATA_REF,
    CommandTimeout,
    atomic_json,
    capture,
    git_environment,
    private_folder,
    scrub,
)

JOURNAL = plan_workspace.COMPACT_JOURNAL
RUN_LOCK = "plan-compact.lock"  # 1 run at a time, from the journal read to the end of the restore check
COPY = "plan-compact-copy"
FAILED = "plan-compact-failed"
GATE = "Only the operator runs the Plan command that replaces the backup on"
OPERATOR = re.compile(r"agent:[a-z0-9][a-z0-9-]*-operator\Z")
GIT_COMMIT = r"[0-9a-f]{40}|[0-9a-f]{64}"
DOLT_HASH = r"[0-9a-v]{32}"
# Each journal phase, and the keys that a re-run from it reads, with the form of each value. LISTS: a list of values.
LISTS = {"roots"}
COUNT = r"[1-9][0-9]*"  # a number in the journal, not a string
# `head` and `commits`: the Dolt head of the store before the join, and the number of commits in its history.
# `sent`: the Dolt head that the push sent. `hp`: the hash of the data at `sent`.
OLD_HISTORY = {"head": DOLT_HASH, "commits": COUNT}
PUSHED = {"r1": GIT_COMMIT, "n": GIT_COMMIT, **OLD_HISTORY, "sent": DOLT_HASH, "hp": r"[0-9a-f]{64}"}
PHASES: dict[str, dict[str, str]] = {
    "copied": {"r1": GIT_COMMIT, **OLD_HISTORY, "roots": DOLT_HASH},
    "joined": {"r1": GIT_COMMIT, **OLD_HISTORY},
    "pushed": PUSHED,
    "check-failed": PUSHED,
    "done": {},
}
CHECK_BRANCH = "plan-compact-old-history"  # the Dolt branch at the old head, only in the store of the restore check
JOIN_BRANCH = "flatten-tmp"  # the Dolt branch of `bd flatten`; `flatten` removes the one of a stopped join
JOIN_SECONDS = plan_workspace.COMPACT_JOIN_SECONDS
CHECK_SECONDS = 1800.0  # the limit of each child of the restore check (a fetch of the live backup takes about 300 s)
LOCKED_FETCH_SECONDS = 60.0  # the limit of a fetch under the locks (D-12603): a station write waits 240 s for them
# The end of each stop line (D-12651): each try needs its own TASK, also a try after a stop.
WAIT = ("do not start compact again; send this line and the journal phase to the orchestrator, and wait for a new "
        "TASK")
READ_NEXT = "the store works; the next re-run reads the backup with no lock"
BY_HAND_HEADING = "After a stop at step 7"
BY_HAND = f'the steps for a person are in "{BY_HAND_HEADING}" of references/cli.md'


FORM_CHANGED = "compact refused: the form of the store changed before the store lock; nothing changed"


class Refused(PlanError):
    """A refusal of `compact` before a change of a file and before a bd call. The CLI exits 2."""


class Stopped(PlanError):
    """A stop of `compact` in one of its steps. The CLI exits 1, with the step and the journal phase."""

    def __init__(self, step: int, phase: str, detail: str):
        super().__init__(f"compact stopped at step {step}; journal phase: {phase}; {detail}; {WAIT}")


@dataclass
class _At:
    """The step of the spec (1 to 11) that runs now. `compact` puts it in the text of a stop."""

    step: int = 1


# ----------------------------------------------------------------------------------------------------------------------
# Files and measures.

def _store_name(workspace) -> str:
    return "dolt" if workspace.backend.form == "server" else "embeddeddolt"


def _database(workspace) -> str:
    name = workspace.backend._read_metadata().get("dolt_database")
    if not isinstance(name, str) or name in ("", ".", "..") or set(name) & {"/", "\0"}:
        raise Refused("compact refused: the Beads metadata.json has no valid dolt_database")
    return name


def _database_dir(root: Path, workspace) -> Path:
    """The Dolt database folder below a store folder `root` (`embeddeddolt` or `dolt`, or its copy)."""
    return root / _database(workspace)


def _noms_bytes(workspace, root: Path) -> int | None:
    """The size of the Dolt chunk folder of the database below the store folder `root`."""
    return plan_workspace._folder_bytes(_database_dir(root, workspace) / ".dolt" / "noms")


def read_journal(beads_dir: Path) -> dict | None:
    try:
        journal = plan_workspace.read_compact_journal(beads_dir)
    except PlanError as exc:
        raise Refused("compact refused: " + str(exc)) from None
    if journal is None:
        return None
    phase = journal.get("phase")
    if not isinstance(phase, str) or phase not in PHASES:
        raise Refused("compact refused: the journal " + JOURNAL + " has a phase that compact does not know")
    for key, form in PHASES[phase].items():
        value = journal.get(key)
        items = value if key in LISTS else [value]
        kind = int if form == COUNT else str
        if (not isinstance(items, list) or not items
                or not all(type(item) is kind and re.fullmatch(form, str(item)) for item in items)):
            raise Refused(f"compact refused: the journal {JOURNAL} has no valid value {key} for its phase {phase}")
    return journal


def _journal_of(workspace, remote: str) -> dict | None:
    """The journal. Refuse a run for another remote than the one of the stopped run: `R1` is a commit of that remote."""
    journal = read_journal(workspace.beads_dir)
    if journal is not None and journal["phase"] != "done" and journal.get("remote") != remote:
        raise Refused(f"compact refused: the run that stopped has the remote {journal.get('remote')}, not {remote}")
    return journal


def _write_journal(beads_dir: Path, journal: dict, phase: str, **changes) -> dict:
    journal = {**journal, **changes, "phase": phase}
    atomic_json(beads_dir / JOURNAL, journal)
    return journal


def _remote_url(workspace, remote: str) -> str:
    """The address that Dolt saved for the remote, from the repo_state.json of the store. No bd call (refusal 4)."""
    path = _database_dir(workspace.beads_dir / _store_name(workspace), workspace) / ".dolt" / "repo_state.json"
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
        url = state["remotes"][remote]["url"]
    except (OSError, ValueError, KeyError, TypeError):
        raise Refused(f"compact refused: the store has no readable address for the remote {remote}") from None
    if not isinstance(url, str) or not url.startswith("git+"):
        raise Refused(f"compact refused: the remote {remote} is not a Git remote of the store")
    try:
        plan_workspace._check_address(url[4:])
    except PlanError:
        raise Refused(f"compact refused: the address of the remote {remote} is not valid") from None
    return url


def _env() -> dict:
    env = git_environment()
    env.setdefault("GIT_SSH_COMMAND", "ssh -o BatchMode=yes")
    return env


def _run(command: list[str], cwd: Path, limit: float, what: str) -> str:
    result = capture(command, cwd=cwd, env=_env(), timeout=limit)
    if result.returncode:
        raise PlanError(what + " failed: " + scrub((result.stderr or result.stdout).strip())[:400])
    return result.stdout


# Seams of the steps that the unit tests replace (FakeBeads has no Dolt folder, no flatten and no Git ref).

def read_ref(workspace, address: str, limit: float) -> str:
    """The commit of refs/dolt/data on the remote (`git ls-remote`)."""
    return plan_workspace._ls_data_ref(address, workspace.source_root, _env(), limit)


def _copy(source: Path, target: Path, what: str) -> None:
    """`cp -Rp` (a clone on APFS)."""
    _run([shutil.which("cp") or "/bin/cp", "-Rp", "--", str(source), str(target)], source.parent, CHECK_SECONDS,
         "the copy of " + what)


def copy_store(workspace, target: Path) -> None:
    """Copy the store folder, metadata.json and config.yaml to `target`."""
    for name in (_store_name(workspace), "metadata.json", "config.yaml"):
        source = workspace.beads_dir / name
        if source.exists():
            _copy(source, target / name, name)


def fsck(workspace, root: Path) -> float:
    """Run `dolt fsck --quiet` in the database below the store folder `root`. Give its time in seconds."""
    started = time.monotonic()
    _run([workspace.backend.dolt, "fsck", "--quiet"], _database_dir(root, workspace), CHECK_SECONDS, "dolt fsck")
    return round(time.monotonic() - started, 3)


def flatten(workspace, limit: float) -> dict:
    """`bd flatten --force --json`: join all Dolt commits into 1, prune the remote-tracking refs, and run a full gc.

    bd makes the join on the branch JOIN_BRANCH and then moves `main` to it. A stopped join can leave that branch, and
    then no join runs. The caller holds the store lock, so no other join uses the branch."""
    if _sql(workspace, f"SELECT name FROM dolt_branches WHERE name = '{JOIN_BRANCH}'"):
        _sql(workspace, f"CALL DOLT_BRANCH('-D', '{JOIN_BRANCH}')")
    result = workspace.backend._network("flatten", "--force", "--json", timeout=limit)
    if not isinstance(result, dict) or result.get("success") is not True:
        raise PlanError("bd flatten did not report success")
    return result


def _sql(workspace, query: str) -> list[dict]:
    """The rows of 1 query with `dolt sql` in the database of the store. It works in both forms (bd sql does not)."""
    return _rows(workspace.backend.dolt, _database_dir(workspace.beads_dir / _store_name(workspace), workspace), query)


def _rows(dolt: str, folder: Path, query: str) -> list[dict]:
    """The rows of 1 query with `dolt sql` in the database folder."""
    text = _run([dolt, "sql", "-r", "json", "-q", query], folder, CHECK_SECONDS, "dolt sql")
    try:
        return json.loads(text).get("rows", [])  # no row: `{}`
    except (ValueError, AttributeError):
        raise PlanError("dolt sql gave no JSON") from None


def _value(workspace, query: str, name: str) -> str:
    """The column `name` of the first row of a query that always gives a row."""
    rows = _sql(workspace, query)
    if not rows or not isinstance(rows[0].get(name), str):
        raise PlanError("dolt sql gave no value for " + name)
    return rows[0][name]


def head_commit(workspace) -> str:
    """The Dolt hash of the head commit. Each join makes a new commit, also when the store was joined before."""
    return _value(workspace, "SELECT dolt_hashof('HEAD') AS head", "head")


def _in_log(commit: str) -> str:
    return f"SELECT commit_hash FROM dolt_log WHERE commit_hash = '{commit}'"


def _count_query(revision: str) -> str:
    return f"SELECT count(*) AS commits FROM dolt_log('{revision}')"


def _count(rows: list[dict]) -> int:
    """The number of a `_count_query`. With a running server, `dolt sql -r json` gives a count as text."""
    value = rows[0].get("commits") if rows else None
    if type(value) is not int and not (isinstance(value, str) and re.fullmatch(r"[0-9]+", value)):
        raise PlanError("dolt sql gave no whole number for commits")
    return int(value)


def commit_count(workspace, commit: str) -> int:
    """The number of Dolt commits in the history of the commit, with the commit itself."""
    return _count(_sql(workspace, _count_query(commit)))


def in_history(workspace, commit: str) -> bool:
    """True when the Dolt commit is in the history of the store. Writes keep it there; only a join drops it."""
    return bool(_sql(workspace, _in_log(commit)))


def head_root(workspace) -> str:
    """The Dolt hash of the data at the head commit. The join keeps this hash."""
    return _value(workspace, "SELECT dolt_hashof_db('HEAD') AS root", "root")


def joined_root(workspace) -> str:
    """The Dolt hash of the data at the commit that the join made: the second commit of a joined store, after the first
    commit of the database. Later station writes do not change it."""
    commits = _sql(workspace, "SELECT commit_hash FROM dolt_log ORDER BY commit_order LIMIT 2")
    if len(commits) != 2:
        raise PlanError("the store has no commit of a join")
    revision = _database(workspace) + "/" + commits[1]["commit_hash"]
    return _value(workspace, f"USE `{revision}`; SELECT dolt_hashof_db('HEAD') AS root", "root")


def _force_push(workspace, remote: str, limit: float) -> None:
    """The 1 forced Beads push of Plan (ADR-0035 decisions 5 and 6): `bd dolt push --force`. No `git push`."""
    seconds = max(int(limit * FSCK_SHARE), 1)  # the integrity check of bd gets a part of the limit (PLAN-STORY-1183)
    try:
        workspace.backend._network("dolt", "push", "--no-adopt", "--force", "--remote=" + remote, json_result=False,
                                   timeout=limit, extra={"BEADS_FSCK_TIMEOUT": f"{seconds}s"})
    except BeadsError as exc:
        if CHECK_TIMED_OUT in str(exc):
            raise CheckTimeout(str(exc), seconds) from exc
        raise


def data_hash(workspace) -> str:
    """The sha256 of the `plan list` rows and of the `bd export` rows. The caller holds the store lock."""
    from .service import Service
    records = workspace.records()
    service = Service(workspace, None)
    listing = [service.view(record, records) for record in records]
    exported = sorted(workspace.backend._run("export", "--all", "--no-memories", jsonl=True) or [],
                      key=lambda row: str(row.get("id")))
    text = json.dumps({"list": listing, "export": exported}, sort_keys=True, ensure_ascii=True, default=str)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def fetch_backup(address: str, folder: Path, cwd: Path, limit: float = CHECK_SECONDS) -> Path:
    """Fetch refs/dolt/data of the remote into a bare repository below `folder`. A second call for the same folder
    fetches only the new commits.

    Dolt clones only from a Git remote that has a branch, so the same commit is also `refs/heads/main` there."""
    bare = folder / "backup.git"
    if not bare.is_dir():
        _run(["git", "init", "--quiet", "--bare", str(bare)], cwd, CHECK_SECONDS, "git init")
    _run(["git", "-C", str(bare), "fetch", "--quiet", "--no-write-fetch-head", "--", address,
          "+" + DATA_REF + ":" + DATA_REF, "+" + DATA_REF + ":refs/heads/main"], cwd, limit, "the fetch of the backup")
    return bare


def backup_head(workspace, address: str, folder: Path, limit: float,
                fetch_limit: float | None = None) -> tuple[str, str]:
    """The Git commit of the backup ref, and the Dolt head that it holds. The Git commit does not show the data of the
    remote: 1 Beads push writes the ref 2 times, and the first write keeps the old Dolt head. `limit`: for each child;
    `fetch_limit`: another limit for the fetch."""
    bare = fetch_backup(address, folder, workspace.source_root, limit if fetch_limit is None else fetch_limit)
    commit = _run(["git", "-C", str(bare), "rev-parse", DATA_REF], bare, limit, "git rev-parse").strip()
    clone = folder / "clone"
    shutil.rmtree(clone, ignore_errors=True)
    _run([workspace.backend.dolt, "clone", "--depth", "1", "--branch", "main", "git+" + bare.as_uri(), str(clone)],
         folder, limit, "dolt clone")
    rows = _rows(workspace.backend.dolt, clone, "SELECT dolt_hashof('HEAD') AS head")
    head = rows[0].get("head") if rows else None
    if not isinstance(head, str) or not re.fullmatch(DOLT_HASH, head):  # it goes into a query of the store
        raise PlanError("dolt gave no valid Dolt head of the backup")
    return commit, head


def old_history(dolt: str, database: Path, head: str, commits: int) -> str | None:
    """Prove that the full history of the old Dolt head is in the restored store (D-12589). Give the cause, or None.

    It makes `CHECK_BRANCH` at the old head and leaves it there. The count finds a missing commit. `dolt fsck` walks
    from each branch, so it also finds missing data of an old commit, which the count does not find."""
    try:
        _rows(dolt, database, f"CALL DOLT_BRANCH('{CHECK_BRANCH}', '{head}')")
        found = _count(_rows(dolt, database, _count_query(CHECK_BRANCH)))
        if found != commits:
            return f"the backup has {found} of the {commits} Dolt commits of the old history"
        _run([dolt, "fsck", "--quiet"], database, CHECK_SECONDS, "dolt fsck")
    except PlanError as exc:
        return "the old Dolt history is not complete in the backup: " + str(exc)[:200]
    return None


def _hash_at(restored, commit: str, folder: Path) -> str:
    """The data hash at the Dolt commit, made in a copy of the restored store in the new folder `folder`."""
    beads = folder / ".beads"
    _copy(restored.source_root, folder, "the restored store")
    profile = folder.with_suffix(".json")
    atomic_json(profile, {**restored.config, "beads_dir": str(beads), "source_root": str(folder)})
    copy = plan_workspace.Workspace(profile, restored.backend.binary, actor="agent:plan-compact",
                                    operation="compact-check")
    _run([copy.backend.dolt, "reset", "--hard", commit], _database_dir(beads / _store_name(copy), copy), CHECK_SECONDS,
         "dolt reset")
    with copy.lock():
        return data_hash(copy)


def restore_check(workspace, address: str, journal: dict) -> dict:
    """Step 10: fetch the backup, restore a store from it, prove the old Dolt history there, make H2 at the Dolt head
    that the push sent, and run `dolt gc --full` for the size. It takes no lock of the live store.

    Stations push after the forced push, so the backup can have later data, and Dolt can have started a new Git history.
    HP is the data of the sent head, so the check finds that head in the Dolt history and never uses a Git ancestor."""
    with tempfile.TemporaryDirectory(prefix="plan-compact-check-") as name:
        folder = Path(name).resolve()
        bare = fetch_backup(address, folder, workspace.source_root)
        source = folder / "source"
        beads = source / ".beads"
        beads.mkdir(parents=True)
        _run(["git", "init", "--quiet", str(source)], folder, CHECK_SECONDS, "git init")
        metadata = workspace.backend._read_metadata()
        atomic_json(beads / "metadata.json", plan_workspace._embedded_metadata(metadata)
                    if metadata.get("dolt_mode") == "server" else metadata)
        try:
            config = yaml.safe_load((workspace.beads_dir / "config.yaml").read_text(encoding="utf-8")) or {}
        except (OSError, yaml.YAMLError):
            config = {}
        if not isinstance(config, dict):
            config = {}
        sync = config.get("sync")
        config["sync"] = {**(sync if isinstance(sync, dict) else {}), "remote": "git+" + bare.as_uri()}
        (beads / "config.yaml").write_text(yaml.safe_dump(config, sort_keys=False), encoding="utf-8")
        profile = folder / "profile.json"
        plan_workspace.Workspace.restore(profile, beads, source, workspace.backend.binary, CHECK_SECONDS)
        restored = plan_workspace.Workspace(profile, workspace.backend.binary, actor="agent:plan-compact",
                                            operation="compact-check")
        database = beads / "embeddeddolt" / _database(workspace)
        dolt, sent = workspace.backend.dolt, journal["sent"]
        cause = old_history(dolt, database, journal["head"], journal["commits"])
        if cause is None and not _rows(dolt, database, _in_log(sent)):
            cause = "the Dolt head of the forced push is not in the history of the backup"
        if cause:
            return {"passed": False, "cause": cause}
        restored_hash = _hash_at(restored, sent, folder / "sent")
        # With no branch at the old head, the gc drops the old history, so the size is the size of the joined store.
        _rows(dolt, database, f"CALL DOLT_BRANCH('-D', '{CHECK_BRANCH}')")
        _run([dolt, "gc", "--full"], database, CHECK_SECONDS, "dolt gc --full")
        return {"passed": True, "hash": restored_hash,
                "noms_bytes": plan_workspace._folder_bytes(database / ".dolt" / "noms")}


# ----------------------------------------------------------------------------------------------------------------------
# Refusals (no change of a file, no bd call).

def refuse(workspace, actor: str | None, confirm: bool, remote: str | None) -> tuple[str, str, dict | None]:
    """The refusals 1 to 4 and 6 of the spec. Give the remote name, its saved address and the journal."""
    adlc = workspace.source_root / "docs" / "adlc.md"
    try:
        gate = GATE in adlc.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        gate = False
    if not gate:
        raise Refused("compact refused: docs/adlc.md of the source root does not name the operator as the only "
                      "session that replaces the backup")
    if not isinstance(actor, str) or not OPERATOR.fullmatch(actor):
        raise Refused("compact refused: the actor is not agent:<prefix>-operator")
    if not confirm:
        raise Refused("compact refused: give --confirm-replace-backup")
    saved = (workspace.config.get("backup") or {}).get("remote")
    if saved and remote and remote != saved:
        # The join changes the 1 local store. The remote of the profile would keep the old history, and each backup push
        # to it would fail as non-fast-forward.
        raise Refused(f"compact refused: the backup remote of the profile is {saved}, not {remote}")
    remote = remote or saved
    if not remote:
        raise Refused("compact refused: the profile has no backup remote; give --remote NAME")
    if not plan_workspace._REMOTE.fullmatch(remote):
        raise Refused("compact refused: the backup remote name is not valid")
    url = _remote_url(workspace, remote)
    return remote, url, _journal_of(workspace, remote)


def refuse_space(workspace) -> None:
    """Refusal 5: the free space of the file system of .beads is less than the size of the store folder."""
    size = plan_workspace._folder_bytes(workspace.beads_dir / _store_name(workspace))
    if size is None:
        raise Refused("compact refused: the size of the store folder cannot be read")
    if shutil.disk_usage(workspace.beads_dir).free < size:
        raise Refused(f"compact refused: the file system of .beads has less free space than the store ({size} bytes)")


# ----------------------------------------------------------------------------------------------------------------------
# The run.

@contextlib.contextmanager
def _run_lock(beads_dir: Path):
    """Take `<beads>/plan-compact.lock` with 1 try for the full run, with the restore check, or refuse. Only a holder
    writes the journal and the copy. The lock order: plan-compact.lock, then plan-push.lock, then plan.lock."""
    descriptor = plan_workspace._lock_file(beads_dir.resolve() / RUN_LOCK)
    try:
        if not plan_workspace._take(descriptor, 0.0):
            raise Refused("compact refused: another compact run is not complete")
        yield
    finally:
        os.close(descriptor)


@contextlib.contextmanager
def _locks(workspace, limit: float, form: str):
    """Step 1: the locks of a backup push. Embedded: the store lock. Server: plan-push.lock, then the store lock.
    `form` is the form that the run read before the locks. A `server move` can end while the run waits for the store
    lock: then the locks and the store path are those of the old form, so the run stops before each change
    (PLAN-STORY-1259)."""
    workspace.push_limit = limit
    if form == "server":
        try:
            handle: contextlib.AbstractContextManager = plan_workspace.push_lock(workspace.beads_dir, limit)
        except plan_workspace.PushBusy:
            raise PlanError(plan_workspace.BACKUP_BUSY) from None
    else:
        handle = contextlib.nullcontext()
    with handle, workspace.lock():
        if workspace.backend.form != form:
            raise Refused(FORM_CHANGED)
        workspace.control()
        yield


def _put_back(workspace, copy: Path, h0: str) -> tuple[bool, str]:
    """Step 6, put back: move the changed store folder to plan-compact-failed/, move the copy into its place, and
    compare the hash with H0. Only while the run holds the lock since step 1. Give True when the copy is the store."""
    name = _store_name(workspace)
    store = workspace.beads_dir / name
    if not (copy / name).is_dir():
        return False, "the copy is not there, so no folder moved; the remote keeps the data from before the join"
    try:
        failed = private_folder(workspace.beads_dir, FAILED)
        if failed is None:
            return False, "the folder " + FAILED + " cannot be made; the copy stays in .beads/" + COPY
        if workspace.backend.form == "server":
            workspace.backend.stop_server()  # a running server must not see its data folder move
        target = failed / (name + "-" + time.strftime("%Y%m%dT%H%M%S"))
        os.replace(store, target)
        try:
            os.replace(copy / name, store)
        except OSError:
            os.replace(target, store)  # a store stays in its place
            raise
    except (PlanError, BeadsError, OSError) as exc:
        return False, "the copy cannot go back and stays in .beads/" + COPY + ": " + str(exc)[:200]
    try:
        if workspace.backend.form == "server":
            workspace.backend.ensure_server()
        same = data_hash(workspace) == h0
    except (PlanError, BeadsError, OSError) as exc:
        return True, "the copy is back, but its hash cannot be made: " + str(exc)[:200]
    shutil.rmtree(copy, ignore_errors=True)
    return True, ("the copy is back and its data is equal to the start" if same
                  else "the copy is back, but its hash is not H0")


def _good_push_state(workspace, remote: str) -> None:
    if (workspace.config.get("backup") or {}).get("remote") == remote:
        workspace._save_state(pending=False, last_push_at=model.timestamp(), last_error=None,
                              failed_at=None, failures=None, **plan_workspace.GOOD_PUSH)


def _logged_push(workspace, remote: str, limit: float, size: int | None, push: Callable[[], None]) -> None:
    """Run 1 push that does not go through `Workspace._push`, and write its line in the push log with the kind `manual`
    (D-12601), also when it fails or reaches its limit. The caller holds the locks. `size`: the store size from before
    the push. The caller makes it, because nothing may run between the last read of the ref and a forced push."""
    started = time.monotonic()
    try:
        push()
    except (PlanError, BeadsError, OSError, ValueError) as exc:
        workspace._log_push(started, limit, exc, True, size)
        raise
    _good_push_state(workspace, remote)
    workspace._log_push(started, limit, None, True, size)


def _join_again(workspace, journal: dict, limit: float, result: dict) -> dict:
    """A re-run from `copied` with a joined store: the stop came in step 6, after the join and before the journal phase
    `joined`. Stations can have written since then, so the copy never goes back. The caller holds the locks."""
    beads = workspace.beads_dir
    if joined_root(workspace) not in journal["roots"]:
        raise PlanError("the data of the join is not the data before it; no forced push was made; the data before the "
                        "join stays in .beads/" + COPY + " and on the remote")
    # The stop can have come before the gc, so join again: it also runs the full gc. The journal first gets the data of
    # this join, so a re-run after a second stop here also knows it.
    workspace.backend.commit_pending(timeout=limit)
    root = head_root(workspace)
    journal = _write_journal(beads, journal, "copied", roots=[*journal["roots"], root])
    result["flatten"] = flatten(workspace, limit + JOIN_SECONDS)
    if joined_root(workspace) != root:
        raise PlanError("the second join changed the data; no forced push was made; the copy stays in .beads/" + COPY)
    result["fsck_seconds_after"] = fsck(workspace, beads / _store_name(workspace))
    return _write_journal(beads, journal, "joined")


def _write_sent(workspace, journal: dict) -> dict:
    """Write the Dolt head of the push and the hash of its data. The 2 values always belong together."""
    return _write_journal(workspace.beads_dir, journal, "joined", hp=data_hash(workspace), sent=head_commit(workspace))


def _ref_moved(workspace, journal: dict, remote: str, address: str, limit: float, head: str) -> dict:
    """Step 7 of a re-run from `joined` whose ref is not R1 ("The ref moved" of the spec), when the Dolt head of the
    backup (`head`) is not the head of step 5. The caller holds the locks."""
    if not in_history(workspace, head):
        raise PlanError("the backup ref moved, and the Dolt head of the backup is not in the history of this store; no "
                        "push was made; the store works; a re-run stops here while the ref stays moved; " + BY_HAND)
    # The forced push was complete, and stations can have pushed after it.
    def push() -> None:
        workspace.backend.commit_pending(timeout=limit)
        workspace.backend.push(remote, timeout=limit)

    try:
        _logged_push(workspace, remote, limit, workspace._store_bytes(), push)
    except (PlanError, BeadsError) as exc:
        raise PlanError("the normal push after a complete forced push failed: " + str(exc)[:300]) from exc
    # HP again: station writes after the stop can be in the normal push.
    journal = _write_sent(workspace, journal)
    return _write_journal(workspace.beads_dir, journal, "pushed", n=read_ref(workspace, address, limit))


def _from_joined(workspace, journal: dict, remote: str, address: str, limit: float, result: dict, at: _At,
                 head_at: Callable[[str], str] | None = None) -> dict:
    """Steps 7 and 8. The caller holds the locks. `head_at`: only in a re-run from `joined` that fetched the backup
    before step 1 and found other data than the old data; it gives the Dolt head of the backup at the commit of the
    ref."""
    at.step = 7
    beads = workspace.beads_dir
    ref = read_ref(workspace, address, limit)
    if ref != journal["r1"]:
        if head_at is None:  # no full fetch under the locks (D-12602)
            raise PlanError("the backup ref is not the commit R1 of the journal; this run made no forced push; "
                            + READ_NEXT)
        head = head_at(ref)
        if head == journal["head"]:  # a forced push of the old data only from a read with no lock (D-12605)
            raise PlanError("the backup ref moved again, and the backup has the Dolt head from before the join; this "
                            "run made no forced push; " + READ_NEXT)
        return _ref_moved(workspace, journal, remote, address, limit, head)
    workspace.backend.commit_pending(timeout=limit)
    journal = _write_sent(workspace, journal)
    size = workspace._store_bytes()
    # The hash takes time, so read the ref again in each run (D-12634). Nothing runs between this read and the push.
    if read_ref(workspace, address, limit) != ref:
        raise PlanError("the backup ref moved before the forced push; no push was made; " + READ_NEXT)
    at.step = 8
    started = time.monotonic()
    try:
        _logged_push(workspace, remote, limit, size, lambda: _force_push(workspace, remote, limit))
    except (PlanError, BeadsError) as exc:
        raise PlanError("the forced push failed: " + str(exc)[:300]) from exc
    result["force_push_seconds"] = round(time.monotonic() - started, 3)
    new = read_ref(workspace, address, limit)
    return _write_journal(beads, journal, "pushed", n=new)


def _check(workspace, journal: dict, address: str, result: dict, at: _At) -> dict:
    """Steps 10 and 11, with no store lock and no push lock. The caller holds the run lock."""
    at.step = 10
    beads = workspace.beads_dir
    try:
        checked = restore_check(workspace, address, journal)
    except (PlanError, BeadsError, OSError) as exc:
        checked = {"passed": False, "cause": str(exc)[:300]}
    at.step = 11
    if checked.get("passed") and checked.get("hash") != journal.get("hp"):
        checked = {"passed": False, "cause": "the restored data is not the data of the forced push"}
    result["check"] = {key: value for key, value in checked.items() if key != "hash"}
    if not checked["passed"]:
        _write_journal(beads, journal, "check-failed")
        raise PlanError("the restore check failed: " + checked["cause"] + "; the copy stays in .beads/" + COPY)
    _write_journal(beads, journal, "done")
    shutil.rmtree(beads / COPY, ignore_errors=True)
    (beads / JOURNAL).unlink(missing_ok=True)  # no untracked file stays in the source repository
    result["phase"] = "done"
    return result


def _phase(beads_dir: Path) -> str:
    """The journal phase on disk, for the text of a stop."""
    try:
        journal = read_journal(beads_dir)
    except Refused:
        return "not readable"
    return journal["phase"] if journal else "no journal"


def compact(workspace, *, actor: str | None, confirm: bool, remote: str | None = None,
            timeout: float | None = None) -> dict:
    """The command `compact` (spec PLAN-STORY-1191, "Sequence" and "Re-run after a stop")."""
    form = workspace.backend.form  # read 1 time before the locks, and again directly after them (PLAN-STORY-1259)
    remote, url, journal = refuse(workspace, actor, confirm, remote)
    if journal is None or journal["phase"] in ("done", "copied"):
        refuse_space(workspace)
    limit = plan_workspace.backup_max_timeout() if timeout is None else float(timeout)
    at = _At()
    with _run_lock(workspace.beads_dir):
        # Read the journal again: a run that ended between the refusals and the lock changed it. Only a holder of the
        # run lock writes it, so it stays the same in the wait for the store lock.
        journal = _journal_of(workspace, remote) or {}
        try:
            return _steps(workspace, journal, remote, url[4:], limit, at, form)
        except (PlanError, BeadsError, OSError, ValueError) as exc:
            if isinstance(exc, Refused) and at.step == 1:  # nothing changed yet
                raise
            detail = " ".join(scrub(str(exc)).split())[:900]
            raise Stopped(at.step, _phase(workspace.beads_dir), detail) from exc


def _steps(workspace, journal: dict, remote: str, address: str, limit: float, at: _At, form: str) -> dict:
    beads = workspace.beads_dir
    phase = journal.get("phase")
    store = beads / ("dolt" if form == "server" else "embeddeddolt")
    result: dict = {"workspace_id": workspace.id, "remote": remote, "form": form,
                    "remote_size": "unchanged: the backup keeps the old Dolt history", "saved": "local"}
    if phase in ("pushed", "check-failed"):
        result.update({"r1": journal["r1"], "n": journal["n"], "rerun_from": phase})
        return _check(workspace, journal, address, result, at)
    with tempfile.TemporaryDirectory(prefix="plan-compact-backup-") as name:
        journal = _locked_steps(workspace, journal, remote, address, limit, store, result, at, Path(name).resolve(),
                                form)
    result.update({"r1": journal["r1"], "n": journal["n"],
                   "store_bytes_after": plan_workspace._folder_bytes(store),
                   "noms_bytes_after": _noms_bytes(workspace, store)})
    return _check(workspace, journal, address, result, at)


def _locked_steps(workspace, journal: dict, remote: str, address: str, limit: float, store: Path, result: dict, at: _At,
                  folder: Path, form: str) -> dict:
    """Steps 1 to 9. A re-run from `joined` whose ref moved first reads the backup with no lock: a fetch of the live
    backup takes about 300 s, and a station write waits 240 s for the store lock. When the ref moves first under the
    locks, step 7 stops, and the next re-run does that read (D-12602)."""
    phase = journal.get("phase")
    found: tuple[str, str] | None = None  # the commit of the ref that was read last, and its Dolt head
    if phase == "joined":
        at.step = 7  # this read is a part of step 7, before the locks of step 1
        if read_ref(workspace, address, limit) != journal["r1"]:
            found = backup_head(workspace, address, folder, CHECK_SECONDS)
        at.step = 1

    def head_at(ref: str) -> str:
        nonlocal found
        if found is None or found[0] != ref:
            try:
                found = backup_head(workspace, address, folder, limit, min(LOCKED_FETCH_SECONDS, limit))
            except CommandTimeout as exc:
                raise PlanError("the backup ref moved again, and the read of the new commits under the locks reached "
                                "its limit; no push was made; " + READ_NEXT) from exc
        return found[1]

    with _locks(workspace, limit, form):
        held_from = time.monotonic()
        if phase == "copied":
            at.step = 6
            if not in_history(workspace, journal["head"]):  # a join ran after the copy of the run that stopped
                journal = _join_again(workspace, journal, limit, result)
                result["rerun_from"] = "joined"
                journal = _from_joined(workspace, journal, remote, address, limit, result, at)
            else:
                journal = _fresh(workspace, remote, address, limit, store, result, at)
        elif phase == "joined":
            result["rerun_from"] = "joined"
            at.step = 7
            read_again = head_at if found else None
            if found and found[1] == journal["head"]:
                # HEAD0: a forced push stopped between its 2 writes of the ref, and the backup still has the data that
                # this run may replace. Its commit is the new R1, so step 7 stops when the ref moved again (D-12605).
                read_again = None
                result["forced_push_again"] = True
                journal = _write_journal(workspace.beads_dir, journal, "joined", r1=found[0])
            journal = _from_joined(workspace, journal, remote, address, limit, result, at, read_again)
        else:
            journal = _fresh(workspace, remote, address, limit, store, result, at)
        result["lock_seconds"] = round(time.monotonic() - held_from, 3)
        at.step = 9
    return journal


def _fresh(workspace, remote: str, address: str, limit: float, store: Path, result: dict, at: _At) -> dict:
    """Steps 2 to 8 of a new run. The caller holds the locks."""
    at.step = 2
    beads = workspace.beads_dir
    started = time.monotonic()
    try:
        workspace._push(remote, confirm=True, limit=limit)
    except (PlanError, BeadsError, OSError, ValueError) as exc:
        raise PlanError("the normal backup push failed, nothing changed: " + str(exc)[:300]) from exc
    result["push_seconds"] = round(time.monotonic() - started, 3)
    at.step = 3
    r1 = read_ref(workspace, address, limit)
    at.step = 4
    h0 = data_hash(workspace)
    result.update({"store_bytes_before": plan_workspace._folder_bytes(store),
                   "noms_bytes_before": _noms_bytes(workspace, store)})
    at.step = 5
    # The copy of a run that stopped in the phase `copied` goes only now, after a good push.
    shutil.rmtree(beads / COPY, ignore_errors=True)
    if os.path.lexists(beads / COPY):  # `cp -Rp` would put the new copy inside the old folder
        raise PlanError("the old folder " + COPY + " cannot be deleted; the store did not change")
    (beads / JOURNAL).unlink(missing_ok=True)
    copy = private_folder(beads, COPY)
    if copy is None:
        raise PlanError("the folder " + COPY + " cannot be made; nothing changed")
    try:
        copy_store(workspace, copy)
        result["fsck_seconds_before"] = fsck(workspace, copy / _store_name(workspace))
        head, root = head_commit(workspace), head_root(workspace)
        commits = commit_count(workspace, head)
    except (PlanError, BeadsError, OSError) as exc:
        shutil.rmtree(copy, ignore_errors=True)
        raise PlanError("the copy or its check failed, nothing changed: " + str(exc)[:300]) from exc
    journal = _write_journal(beads, {"schema_version": 1, "r1": r1, "h0": h0, "head": head, "commits": commits,
                                     "roots": [root], "started_at": model.timestamp(), "actor": workspace.named_actor,
                                     "remote": remote}, "copied")
    at.step = 6
    try:
        result["flatten"] = flatten(workspace, limit + JOIN_SECONDS)
        h1 = data_hash(workspace)
        result["fsck_seconds_after"] = fsck(workspace, store)
        if h1 != h0:
            raise PlanError("the data after the join is not the data before it")
    except (PlanError, BeadsError, OSError) as exc:
        is_back, text = _put_back(workspace, copy, h0)
        if is_back:
            (beads / JOURNAL).unlink(missing_ok=True)
        raise PlanError("the join failed: " + str(exc)[:300] + "; " + text) from exc
    journal = _write_journal(beads, journal, "joined")
    return _from_joined(workspace, journal, remote, address, limit, result, at)
