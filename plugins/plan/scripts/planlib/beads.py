"""Beads CLI adapter. Supported release: bd 1.3.4 (7ef2fd05e)."""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import tempfile

from . import server as dolt_server
from .proc import atomic_json, folder_of, scrub, capture, git_environment

# The journal of server move, in the folder of the server files (PLAN-STORY-880), and at its place of plan 0.17.21 or
# earlier.
MOVE_JOURNAL_FILE = "move.json"
OLD_MOVE_JOURNAL = "plan-move.json"
JOURNAL_ERROR = "a store move stopped before its end; run server move again to roll it back"
# The local server marker, in the ignored data folder (PLAN-STORY-903, D-10437). It gives the server form, so the tracked
# metadata.json stays in the embedded form.
MARKER = "plan-store.json"
MARKER_KEYS = {"schema_version", "dolt_mode", "dolt_server_socket"}
MARKER_ERROR = "the server marker plan-store.json is not valid"
NO_MARKER_ERROR = ("the Beads directory has server data in dolt/ but no server marker plan-store.json; Plan does not open "
                   "the old embedded data. To keep the server store, write .beads/dolt/plan-store.json (mode 0600) with "
                   '{{"schema_version": 1, "dolt_mode": "server", "dolt_server_socket": "{socket}"}} and run the command '
                   "again")


def marker_path(beads_dir: Path) -> Path:
    return Path(beads_dir) / "dolt" / MARKER


def has_marker(beads_dir: Path) -> bool:
    path = marker_path(beads_dir)
    return path.exists() or path.is_symlink()


def read_marker(beads_dir: Path) -> dict | None:
    """The server marker of a Beads directory, or None when it is not there. A link or a bad value raises (row 2)."""
    path = marker_path(beads_dir)
    if path.is_symlink():
        raise BeadsError(MARKER_ERROR + ": it is a symbolic link")
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise BeadsError(MARKER_ERROR) from exc
    if (not isinstance(data, dict) or not set(data) <= MARKER_KEYS or type(data.get("schema_version")) is not int
            or data["schema_version"] != 1 or data.get("dolt_mode") != "server"):
        raise BeadsError(MARKER_ERROR)
    return data


def write_marker(data_dir: Path, socket: Path) -> None:
    """Write the server marker into a data folder, mode 0600 (D-10437)."""
    atomic_json(Path(data_dir) / MARKER, {"schema_version": 1, "dolt_mode": "server",
                                          "dolt_server_socket": str(socket)})
    os.chmod(Path(data_dir) / MARKER, 0o600)


def journal_paths(beads_dir: Path) -> list[Path]:
    """The 2 places of the move journal. The new one counts only in a real folder plan-server (D-10289)."""
    paths = [Path(beads_dir) / OLD_MOVE_JOURNAL]
    folder = folder_of(beads_dir, dolt_server.SERVER_FOLDER)
    if folder is not None:
        paths.append(folder / MOVE_JOURNAL_FILE)
    return paths


def has_journal(beads_dir: Path) -> bool:
    return any(path.exists() or path.is_symlink() for path in journal_paths(beads_dir))


class BeadsError(RuntimeError):
    """A Beads command failed or returned invalid data."""


# PLAN-STORY-1183: the part of the time limit of a push that the integrity check of bd gets. The rest is for the upload.
FSCK_SHARE = 0.8
CHECK_TIMED_OUT = "pre-push integrity check timed out"  # the start of both time-out texts of bd 1.3.4


class CheckTimeout(BeadsError):
    """The integrity check of a push reached its limit of `seconds`. bd pushed nothing. This does not show damage."""

    def __init__(self, message: str, seconds: int):
        super().__init__(message)
        self.seconds = seconds


class Beads:
    """Use one explicit local Beads directory."""

    def __init__(self, beads_dir: Path, binary: str = "bd", actor: str = "agent:plan", timeout: float = 60):
        self.beads_dir = Path(beads_dir).expanduser().resolve()
        self.binary = str(binary)
        self.actor = actor
        self.timeout = timeout
        # The store lock descriptor, set by `Workspace.lock()` for the time that it holds the lock. Each bd child gets it, so
        # the lock stays held until the last process of a stopped command ends.
        self.lock_fd = None
        # A read of the server form with no lock gives each bd child --readonly (PLAN-STORY-851, D-10163).
        self.read_only = False
        # The Dolt commit policy of each bd child: "on" commits after each write. "off" keeps each write in the working set
        # (durable, and each later bd child reads it) until `commit_pending` makes 1 commit (PLAN-STORY-674).
        self.auto_commit = "on"
        self.dolt = dolt_server.dolt_binary()
        # The data folder of the server, which holds the password file (PLAN-STORY-869). The move sets the stage folder.
        self.server_data = self.beads_dir / "dolt"
        # validate_local(allow_move_journal=True) lets the rollback of a move see dolt/ with no marker (D-10438).
        self._journal_allowed = False

    def _readonly(self) -> tuple[str, ...]:
        return ("--readonly",) if self.read_only else ()

    def _lock_fds(self) -> tuple[int, ...]:
        return () if self.lock_fd is None else (self.lock_fd,)

    def _password(self) -> str:
        """The password of root for bd. With no file, a throwaway one, so an open server refuses it (row 6)."""
        try:
            found = dolt_server.read_password(self.server_data)
        except dolt_server.ServerError as exc:
            raise BeadsError(str(exc)) from exc
        return found if found is not None else secrets.token_hex(32)

    def _environment(self, password: bool = True) -> dict[str, str]:
        # Do not let another workspace or session redirect this store.
        env = {key: value for key, value in git_environment().items()
               if not key.startswith(("BEADS_", "BD_", "DOLT_", "GT_")) and key != "CLAUDE_SESSION_ID"}
        if "GIT_SSH_COMMAND" not in env:
            env["GIT_SSH_COMMAND"] = "ssh -o BatchMode=yes"
        env.update({"BEADS_DIR": str(self.beads_dir), "BD_NO_REMOTE_ADOPT": "1",
                    "BD_DISABLE_METRICS": "1", "BD_DISABLE_EVENT_FLUSH": "1",
                    "BD_IMPORT_AUTO": "false", "BD_LAST_TOUCHED_FALLBACK": "0",
                    "BEADS_DB": "", "BD_DB": "", "BEADS_DOLT_SERVER_DATABASE": "",
                    "BEADS_DOLT_SERVER_MODE": "0", "BEADS_DOLT_SHARED_SERVER": "0",
                    "BD_DOLT_SHARED_SERVER": "false", "NO_COLOR": "1"})
        data = self._server_metadata()
        if data.get("dolt_mode") == "server":
            env.update({"BEADS_DOLT_SERVER_MODE": "1", "BEADS_DOLT_SERVER_SOCKET": str(self.socket_path()),
                        "BEADS_DOLT_SERVER_DATABASE": str(data.get("dolt_database") or ""),
                        "BEADS_DOLT_SERVER_USER": "root"})
            if password:
                env["BEADS_DOLT_PASSWORD"] = self._password()
            # bd runs `dolt` for an SSH push (E1): the checked dolt comes first.
            folder = os.path.dirname(self.dolt)
            if folder:
                env["PATH"] = os.pathsep.join([folder, env.get("PATH", "")])
        return env

    def _read_metadata(self) -> dict:
        try:
            data = json.loads((self.beads_dir / "metadata.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return data if isinstance(data, dict) else {}

    def _read_marker(self) -> dict | None:
        return read_marker(self.beads_dir)

    def _server_metadata(self) -> dict:
        """metadata.json, with dolt_mode and dolt_server_socket from the marker when it is there (D-10437)."""
        data = self._read_metadata()
        marker = self._read_marker()
        if marker is not None:
            data = {key: value for key, value in data.items() if key != "dolt_server_socket"}
            data["dolt_mode"] = "server"
            if "dolt_server_socket" in marker:
                data["dolt_server_socket"] = marker["dolt_server_socket"]
        return data

    def write_marker(self, data_dir: Path, socket: Path) -> None:
        write_marker(data_dir, socket)

    @property
    def form(self) -> str:
        """The store form from the marker or metadata.json, never from the caller environment (D-10438)."""
        if has_marker(self.beads_dir):
            return "server"
        return "server" if self._read_metadata().get("dolt_mode") == "server" else "embedded"

    def socket_path(self) -> Path:
        saved = self._server_metadata().get("dolt_server_socket")
        return Path(saved) if isinstance(saved, str) and saved else self.beads_dir / dolt_server.SOCKET

    def server_environment(self) -> dict[str, str]:
        """Step 0 of PLAN-STORY-855: `dolt sql-server` makes the SSH push, so the server gets the Git environment
        of bd."""
        env = {key: value for key, value in self._environment(password=False).items()
               if not key.startswith(("BEADS_", "BD_"))}
        return env

    def _check_layout(self) -> None:
        if not self.beads_dir.is_dir():
            raise BeadsError("Beads directory does not exist; initialize the selected workspace first")
        redirect = self.beads_dir / "redirect"
        if redirect.exists() or redirect.is_symlink():
            raise BeadsError("Beads redirects are not supported; select the actual local store directory")
        metadata = self.beads_dir / "metadata.json"
        try:
            if metadata.is_symlink():
                raise BeadsError("Beads metadata must be a local file, not a symbolic link")
            data = json.loads(metadata.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise BeadsError("Cannot read local Beads metadata; initialize the selected store with bd 1.3.4") from exc
        marker = self._read_marker()
        if marker is not None and isinstance(data, dict):
            data = {**data, "dolt_mode": "server", "dolt_server_socket": marker.get("dolt_server_socket")}
        if (not isinstance(data, dict) or data.get("backend") != "dolt"
                or data.get("dolt_mode") not in ("embedded", "server")):
            raise BeadsError("Plan supports only a local embedded or local server Dolt store; "
                             "proxy layouts are not supported")
        if data.get("database") != "dolt" or data.get("dolt_data_dir"):
            raise BeadsError("Beads database path aliases and custom data directories are not supported")
        if data["dolt_mode"] == "server":
            host = data.get("dolt_server_host")
            if host not in (None, "", "127.0.0.1", "localhost"):
                raise BeadsError("a Plan server store must use a local host (127.0.0.1)")
            saved = data.get("dolt_server_socket")
            if not isinstance(saved, str) or not os.path.isabs(saved):
                raise BeadsError("a Plan server store must save an absolute socket path")
            if len(os.fsencode(saved)) > dolt_server.SOCKET_MAX_BYTES:
                raise BeadsError(f"the socket path of the store is longer than {dolt_server.SOCKET_MAX_BYTES} bytes")
            if not isinstance(data.get("dolt_database"), str) or not data["dolt_database"]:
                raise BeadsError("a Plan server store must save its database name")
        for name in ("embeddeddolt", "dolt"):
            if not (self.beads_dir / name).resolve().is_relative_to(self.beads_dir):
                raise BeadsError("Beads data directory must stay inside the selected store")
        old = self.beads_dir / "dolt"
        if data["dolt_mode"] == "embedded" and (old.exists() or old.is_symlink()):
            if not (self._journal_allowed and has_journal(self.beads_dir)):
                raise BeadsError(NO_MARKER_ERROR.format(socket=self.beads_dir / dolt_server.SOCKET))

    def validate_local(self, allow_move_journal: bool = False) -> None:
        """Check the layout and pinned tools before the caller creates a lock. It starts nothing."""
        if not allow_move_journal and has_journal(self.beads_dir):
            raise BeadsError(JOURNAL_ERROR)
        self._journal_allowed = allow_move_journal
        self._check_layout()
        try:
            result = subprocess.run([self.binary, "--version"], capture_output=True, text=True,
                                    encoding="utf-8", errors="replace", timeout=self.timeout,
                                    cwd=self.beads_dir.parent, env=self._environment(), check=False)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise BeadsError("Cannot check Beads version; install the pinned bd 1.3.4 release") from exc
        if result.returncode or result.stdout.strip() != "bd version 1.3.4 (7ef2fd05e)":
            raise BeadsError("Plan requires bd 1.3.4 (7ef2fd05e); no store command was run")
        if self.form == "server":
            self.check_dolt()

    def check_dolt(self) -> None:
        try:
            dolt_server.check_dolt(self.dolt, self.server_environment())
        except dolt_server.ServerError as exc:
            raise BeadsError(str(exc)) from exc

    def ensure_server(self, restart_guard=None) -> dict:
        """Start the server of a server store when its socket does not answer. The caller holds `plan.lock`; the server
        never gets the lock descriptor. `restart_guard` gives a context manager that holds the restart of a server that
        answers, from before the stop until the new server answers or the start fails (PLAN-STORY-853, row 9)."""
        if not has_journal(self.beads_dir):
            dolt_server.migrate(self.beads_dir)
        sock = self.socket_path()
        if self.form != "server":
            return {"form": "embedded"}
        if dolt_server.answers(sock):
            record = dolt_server.read_record(self.beads_dir)
            if record is None:
                return {"started_now": False}
            if record.get("auth") == "password" and self._has_password():
                return {"started_now": False, **self._recorded()}
            # A server of an earlier Plan version, an unchecked login, or no password file: restart it (row 5).
            with restart_guard() if restart_guard else contextlib.nullcontext():
                if not self.stop_recorded():
                    raise BeadsError("a store server that Plan did not start answers on the socket; stop it, "
                                     "then run the command again")
                return self._start(sock)
        self.stop_recorded()
        return self._start(sock)

    def _start(self, sock: Path) -> dict:
        try:
            info = dolt_server.start(self.beads_dir, self.beads_dir / "dolt", sock, self.server_environment(),
                                    self.dolt)
        except dolt_server.ServerError as exc:
            raise BeadsError(str(exc)) from exc
        return {"started_now": True, **info}

    def head_commit(self, timeout=None) -> str:
        """`bd vc status` gives the HEAD commit in both forms (step 0b of PLAN-STORY-855)."""
        value = self._object(self._network("vc", "status", timeout=timeout), "vc status")
        commit = value.get("commit")
        if not isinstance(commit, str) or not commit:
            raise BeadsError("bd vc status did not give the HEAD commit")
        return commit

    def backup_to(self, folder: Path, timeout=None) -> None:
        self._network("backup", "init", str(folder), json_result=False, timeout=timeout)
        self._network("backup", "sync", json_result=False, timeout=timeout)

    def restore_from(self, folder: Path, timeout=None) -> None:
        self._network("backup", "restore", "--force", str(folder), json_result=False, timeout=timeout)

    def init_server(self, sock: Path, database: str, prefix: str, timeout=None) -> None:
        """Run `bd init --server` against a server that answers on `sock`. bd makes an empty `<beads>/dolt`."""
        env = self._environment()
        env.update({"BEADS_DOLT_SERVER_MODE": "1", "BEADS_DOLT_SERVER_SOCKET": str(sock),
                    "BEADS_DOLT_SERVER_DATABASE": database, "BEADS_DOLT_SERVER_USER": "root",
                    "BEADS_DOLT_PASSWORD": self._password()})
        command = [self.binary, "--sandbox", "--actor", self.actor, "init", "--server", "--external", "--server-socket",
                   str(sock), "--database", database, "--skip-hooks", "--skip-agents", "--prefix=" + prefix,
                   "--non-interactive"]
        # bd refuses an init with a working folder inside a .beads directory, and the stage is in the live one.
        with tempfile.TemporaryDirectory(prefix="plan-init-") as folder:
            result = capture(command, cwd=folder, env=env, timeout=self.timeout if timeout is None else timeout,
                             own_group=False, pass_fds=self._lock_fds())
        if result.returncode:
            detail = scrub((result.stderr or result.stdout).strip())[:1200]
            raise BeadsError(f"bd init --server failed (exit {result.returncode}): {detail}")

    def _has_password(self) -> bool:
        try:
            return dolt_server.read_password(self.server_data) is not None
        except dolt_server.ServerError as exc:
            raise BeadsError(str(exc)) from exc

    def stop_recorded(self) -> bool:
        """Stop a recorded server of this socket that still runs, so a new start does not find its data folder held.
        Give True when it stopped a process."""
        info = dolt_server.read_record(self.beads_dir) or {}
        pid = info.get("pid")
        stopped = False
        if isinstance(pid, int) and pid > 1:
            args = dolt_server.arguments(pid)
            if "dolt" in args and "sql-server" in args and str(self.socket_path()) in args:
                dolt_server.stop_pid(pid)
                stopped = True
        dolt_server.remove_records(self.beads_dir)
        return stopped

    def _recorded(self) -> dict:
        info = dolt_server.read_record(self.beads_dir) or {}
        return {key: info[key] for key in ("port", "bind") if key in info}

    def server_status(self) -> dict:
        return dolt_server.status(self.beads_dir, self.socket_path())

    def stop_server(self) -> dict:
        try:
            return dolt_server.stop(self.beads_dir, self.socket_path())
        except dolt_server.ServerError as exc:
            raise BeadsError(str(exc)) from exc

    def _run(self, *args: str, stdin: str | None = None, jsonl: bool = False):
        self._check_layout()
        command = [self.binary, "--sandbox", *self._readonly(), "--json", "--actor", self.actor,
                   "--dolt-auto-commit=" + self.auto_commit, *args]
        try:
            result = subprocess.run(command, input=stdin, capture_output=True, text=True,
                                    encoding="utf-8", errors="replace", timeout=self.timeout,
                                    cwd=self.beads_dir.parent, env=self._environment(), check=False,
                                    pass_fds=self._lock_fds())
        except subprocess.TimeoutExpired as exc:
            raise BeadsError(f"bd {args[0]} exceeded {self.timeout:g} seconds; check the store before retrying") from exc
        except OSError as exc:
            raise BeadsError(f"Cannot run Beads: {str(exc)[:600]}") from exc
        if result.returncode:
            # The text of a failed bd command can hold a secret (PLAN-STORY-691). The scrub comes before the cut, so that the
            # cut cannot split a secret from the form that the scrub finds. Other paths stay, as in the error line (D-9276).
            detail = scrub((result.stderr or result.stdout).strip(), paths=False)[:1200]
            raise BeadsError(f"bd {args[0]} failed (exit {result.returncode}): {detail}")
        try:
            if jsonl:
                data = [json.loads(line) for line in result.stdout.splitlines() if line.strip()]
            else:
                data = json.loads(result.stdout)
        except (ValueError, TypeError) as exc:
            raise BeadsError(f"bd {args[0]} returned invalid JSON") from exc
        return data

    @staticmethod
    def _id(value: object) -> str:
        if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", value):
            raise BeadsError("Invalid Beads issue ID")
        return value

    @staticmethod
    def _object(value, operation: str) -> dict:
        if not isinstance(value, dict):
            raise BeadsError(f"bd {operation} did not return an object")
        return value

    @staticmethod
    def _list(value, operation: str) -> list[dict]:
        # bd emits null for some empty result sets.
        if value is None:
            return []
        if not isinstance(value, list) or any(not isinstance(row, dict) for row in value):
            raise BeadsError(f"bd {operation} did not return an issue list")
        return value

    def info(self) -> dict:
        return self._object(self._run("info", "--schema"), "info")

    def _network(self, *args, json_result=True, timeout=None, extra: dict[str, str] | None = None):
        """Run one Beads command that can reach a Git remote; stop its children at the time limit.

        bd stays in the group of its caller, so a stop of that group stops it. It starts its `git` children in their own
        session, so the lock descriptor keeps the store locked until each of them ends. `extra` adds variables for this
        command only."""
        self._check_layout()
        command = [self.binary, "--sandbox", *self._readonly(), "--json", "--actor", self.actor,
                   "--dolt-auto-commit=" + self.auto_commit, *args]
        result = capture(command, cwd=self.beads_dir.parent, env={**self._environment(), **(extra or {})},
                         timeout=self.timeout if timeout is None else timeout,
                         own_group=False, pass_fds=self._lock_fds())
        if result.returncode:
            # The text of a failed push can hold the credentials of a URL, a token, or the home path (PLAN-STORY-675).
            detail = scrub((result.stderr or result.stdout).strip())[:1200]
            raise BeadsError(f"bd {' '.join(args[:2])} failed (exit {result.returncode}): {detail}")
        if not json_result:
            return result.stdout
        try:
            return json.loads(result.stdout)
        except ValueError as exc:
            raise BeadsError(f"bd {' '.join(args[:2])} returned invalid JSON") from exc

    def bootstrap(self, dry_run: bool, timeout=None):
        """`bd bootstrap` (PLAN-STORY-856). The dry run gives its object (`action`, `has_existing`, `sync_remote`); the
        real run gives nothing: exit 0 is success, and the checks of the caller decide."""
        if dry_run:
            return self._object(self._network("bootstrap", "--dry-run", timeout=timeout), "bootstrap")
        self._network("bootstrap", "--yes", json_result=False, timeout=timeout)
        return None

    def config_value(self, key: str, timeout=None) -> str:
        """`bd config get KEY`: its value, or "" when it is not set. It works with no store."""
        text = self._network("config", "get", key, json_result=False, timeout=timeout)
        start = text.find("{")
        try:
            value = json.JSONDecoder().raw_decode(text[start:])[0] if start >= 0 else {}
        except ValueError as exc:
            raise BeadsError("bd config get returned invalid JSON") from exc
        found = value.get("value") if isinstance(value, dict) else None
        return found if isinstance(found, str) else ""

    def remotes(self, timeout=None) -> dict[str, str]:
        """Give the address that Beads saved for each remote name."""
        rows = self._list(self._network("dolt", "remote", "list", timeout=timeout), "remote list")
        return {row.get("name"): row.get("url") for row in rows}  # type: ignore[misc]  # a row can lack a key: as before

    def add_remote(self, name: str, url: str) -> None:
        # The backup goes to refs/dolt/data of the git origin by design (ADR-0020), and bd 1.3.4 refuses a remote
        # whose URL matches the git origin unless this option is given.
        self._network("dolt", "remote", "add", "--allow-git-origin", name, url)
        if self.remotes().get(name) != url:
            raise BeadsError("Beads did not save the backup remote")

    def commit_pending(self, timeout=None, message="Plan backup") -> bool:
        """Commit a pending working set. Return False when there is nothing to commit."""
        raw = self._network("diff", "HEAD", "WORKING", json_result=False, timeout=timeout)
        # Pinned bd prints this text instead of JSON for an empty diff.
        if raw.strip() == "No changes between HEAD and WORKING":
            return False
        self._network("dolt", "commit", "-m", message, json_result=False, timeout=timeout)
        return True

    def push(self, remote: str, timeout=None) -> None:
        """Push the Dolt data to refs/dolt/data of one saved remote. No force, no adopted remote.

        bd checks the store before a push and stops the check after 30 seconds by default. PLAN-STORY-1183: the check
        gets FSCK_SHARE of the limit of this push."""
        limit = self.timeout if timeout is None else timeout
        seconds = max(int(limit * FSCK_SHARE), 1)
        try:
            self._network("dolt", "push", "--no-adopt", "--remote=" + remote, json_result=False, timeout=limit,
                          extra={"BEADS_FSCK_TIMEOUT": f"{seconds}s"})
        except BeadsError as exc:
            if CHECK_TIMED_OUT in str(exc):
                raise CheckTimeout(str(exc), seconds) from exc
            raise

    def deterministic_id(self, key: str) -> str:
        """Make a repeat-safe ID with the prefix of the selected database."""
        info = self.info()
        prefix = info.get("schema", {}).get("config", {}).get("issue_prefix")
        if not isinstance(prefix, str) or not prefix:
            raise BeadsError("Beads did not report its issue prefix")
        digest = hashlib.sha256(key.encode("utf-8")).hexdigest()[:24]
        return self._id(f"{prefix}-plan{digest}")

    def issues(self) -> list[dict]:
        # Export bulk-loads full outgoing edges. Its owner filters cannot be
        # disabled, so compare IDs with the unfiltered list before using it.
        exported = self._list(self._run("export", "--all", "--no-memories", jsonl=True), "export")
        listed = self._list(self._run("list", "--all", "--limit=0", "--include-infra",
                                      "--include-gates", "--include-templates", "--include-ephemeral"), "list")
        try:
            export_ids = {self._id(row["id"]) for row in exported}
            list_ids = {self._id(row["id"]) for row in listed}
        except KeyError as exc:
            raise BeadsError("Beads export or list returned an issue without an ID") from exc
        if export_ids != list_ids or len(export_ids) != len(exported) or len(list_ids) != len(listed):
            raise BeadsError("Beads export and list disagree; remove export owner filters or retry a changed store")
        for row in exported:
            edges = self._list(row.get("dependencies"), "export dependencies")
            if any(edge.get("issue_id") != row["id"] for edge in edges):
                raise BeadsError("Beads export returned a dependency for another source issue")
            row["dependencies"] = edges
        return exported

    def get(self, issue_id: str) -> dict:
        rows = self._list(self._run("show", self._id(issue_id)), "show")
        if len(rows) != 1 or rows[0].get("id") != issue_id:
            raise BeadsError("Beads did not return the requested issue")
        return rows[0]

    @staticmethod
    def _content_file(directory: Path, name: str, content: str) -> str:
        path = directory / name
        path.write_text(content, encoding="utf-8")
        path.chmod(0o600)
        return str(path)

    def _fields(self, fields: dict, *, create: bool, directory: Path) -> list[str]:
        mapping = {"title": "title", "description": "description", "issue_type": "type",
                   "priority": "priority", "status": "status", "assignee": "assignee",
                   "parent": "parent", "notes": "notes", "design": "design",
                   "acceptance_criteria": "acceptance", "external_ref": "external-ref",
                   "metadata": "metadata"}
        if create:
            mapping["id"] = "id"
        else:
            mapping.update({"if_status": "if-status", "if_assignee": "if-assignee"})
        booleans = set() if create else {"claim", "force_close"}
        unknown = fields.keys() - mapping.keys() - booleans - {"labels"}
        if unknown:
            raise BeadsError("Unsupported Beads fields: " + ", ".join(sorted(unknown)))
        if fields.get("force_close"):
            if fields.get("status") != "closed" or "assignee" in fields or "claim" in fields:
                raise BeadsError("force_close requires status=closed and no assignee or claim field")
        args = []
        for key, value in fields.items():
            if key in booleans:
                if not isinstance(value, bool):
                    raise BeadsError(f"Beads {key} must be true or false")
                if value:
                    args.append("--force" if key == "force_close" else "--" + key)
            elif key == "labels":
                if not isinstance(value, list) or any(not isinstance(label, str) or "," in label for label in value):
                    raise BeadsError("Beads labels must be a list of strings with no comma")
                args.append("--" + ("labels" if create else "set-labels") + "=" + ",".join(value))
            elif key == "metadata":
                if not isinstance(value, dict):
                    raise BeadsError("Beads metadata must be an object")
                content = json.dumps(value, ensure_ascii=False, allow_nan=False)
                args.append("--metadata=@" + self._content_file(directory, "metadata.json", content))
            elif key == "description":
                if not isinstance(value, str):
                    raise BeadsError("Beads description must be text")
                args.append("--body-file=" + self._content_file(directory, "description.txt", value))
                if not value:
                    args.append("--allow-empty-description")
            else:
                if key in {"id", "parent"} and value:
                    self._id(value)
                if not isinstance(value, (str, int)) or isinstance(value, bool):
                    raise BeadsError(f"Invalid value for Beads {key}")
                args.append("--" + mapping[key] + "=" + str(value))
        return args

    def create(self, issue: dict) -> dict:
        with tempfile.TemporaryDirectory(prefix="plan-beads-") as directory:
            args = self._fields(issue, create=True, directory=Path(directory))
            return self._object(self._run("create", *args), "create")

    def update(self, issue_id: str, fields: dict) -> dict:
        issue_id = self._id(issue_id)
        fields = dict(fields)
        if "id" in fields and fields.pop("id") != issue_id:
            raise BeadsError("Beads update ID does not match the requested issue")
        if not fields:
            raise BeadsError("A Beads update needs at least one field")
        with tempfile.TemporaryDirectory(prefix="plan-beads-") as directory:
            args = self._fields(fields, create=False, directory=Path(directory))
            result = self._run("update", issue_id, *args)
        rows = self._list(result, "update")
        if len(rows) != 1 or rows[0].get("id") != issue_id:
            raise BeadsError("Beads did not return the updated issue")
        return rows[0]

    def import_issues(self, issues: list[dict]) -> dict:
        """Import JSONL. Beads can commit a partial import; callers must preflight."""
        if not isinstance(issues, list) or any(not isinstance(row, dict) for row in issues):
            raise BeadsError("Beads import needs a list of issue objects")
        data = "".join(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n" for row in issues)
        return self._object(self._run("import", "-", stdin=data), "import")

    def import_rows(self, rows: list[dict]) -> dict:
        """Upsert full `bd export` rows in 1 process (PLAN-STORY-986). `--allow-stale` writes a row in the same second as the
        last write of its issue. Beads can commit a prefix of the rows; the caller reads back each row."""
        if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
            raise BeadsError("Beads import needs a list of issue objects")
        data = "".join(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n" for row in rows)
        with tempfile.TemporaryDirectory(prefix="plan-beads-") as directory:
            path = self._content_file(Path(directory), "rows.jsonl", data)
            return self._object(self._run("import", path, "--allow-stale"), "import")

    def dependencies(self, issue_id: str) -> list[dict]:
        rows = self._list(self._run("dep", "list", self._id(issue_id), "--direction=down"), "dep list")
        try:
            # Native dep list returns target issues, not the export edge shape.
            return [{"issue_id": issue_id, "depends_on_id": self._id(row["id"]),
                     "type": row["dependency_type"]} for row in rows]
        except KeyError as exc:
            raise BeadsError("bd dep list returned an invalid dependency") from exc

    def set_dependencies(self, issue_id: str, desired: list[dict]) -> list[dict] | None:
        """Replace outgoing edges in one native Beads batch transaction.

        Return the edges that Beads reported when they already match, so the
        caller does not read them again. Return None after a change.
        """
        issue_id = self._id(issue_id)
        edges = set()
        targets = set()
        for edge in desired:
            target = self._id(edge.get("depends_on_id"))
            kind = edge.get("type", "blocks")
            if not isinstance(kind, str) or not re.fullmatch(r"[a-z][a-z-]*", kind):
                raise BeadsError("Invalid Beads dependency type")
            if target in targets:
                raise BeadsError("Each Beads dependency target must occur once")
            targets.add(target)
            edges.add((target, kind))
        reported = self.dependencies(issue_id)
        current = {(self._id(edge["depends_on_id"]), edge["type"]) for edge in reported}
        lines = [f"dep remove {issue_id} {target}" for target, _ in sorted(current - edges)]
        lines += [f"dep add {issue_id} {target} {kind}" for target, kind in sorted(edges - current)]
        if not lines:
            return reported
        self._object(self._run("batch", stdin="\n".join(lines) + "\n"), "batch")
        return None
