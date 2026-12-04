"""The local Dolt server of a Beads server store (PLAN-STORY-855).

Plan starts `dolt sql-server` on a Unix socket in the Beads directory, checks that it listens only on 127.0.0.1 and
that its files are closed to other users, and records it in `plan-server.json`. The server has its own session and no
lock descriptor, so a stop of a Plan process group does not stop it, and it never holds `plan.lock`."""

from __future__ import annotations

import datetime
import json
import os
from pathlib import Path
import shutil
import signal
import socket
import subprocess
import time

from .proc import atomic_json

DOLT_VERSION = "dolt version 2.2.0"
DOLT_ERROR = "Plan requires dolt 2.2.0 for a server store; no store command was run"
SOCKET = "plan-dolt.sock"
RECORD = "plan-server.json"
LOG = "plan-server.log"
START_SECONDS = 20.0
STOP_SECONDS = 15.0
# macOS keeps 104 bytes for a socket path, with the end byte.
SOCKET_MAX_BYTES = 103


class ServerError(RuntimeError):
    """The store server did not start, or failed a check."""


def dolt_binary() -> str:
    return os.environ.get("PLAN_DOLT") or shutil.which("dolt") or "dolt"


def lsof_binary() -> str | None:
    for candidate in (os.environ.get("PLAN_LSOF"), shutil.which("lsof"), "/usr/sbin/lsof"):
        if candidate and os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return candidate
    return None


def check_dolt(binary: str, env: dict, timeout: float = 30) -> None:
    try:
        result = subprocess.run(
            [binary, "version"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            env=env,
            check=False,
            stdin=subprocess.DEVNULL,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ServerError(DOLT_ERROR) from exc
    lines = result.stdout.splitlines()
    if result.returncode or not lines or lines[0].strip() != DOLT_VERSION:
        raise ServerError(DOLT_ERROR)


def answers(path: Path, timeout: float = 2.0) -> bool:
    """A connect that reads the first MySQL packet within the time limit."""
    if not path.is_socket():
        return False
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as conn:
            conn.settimeout(timeout)
            conn.connect(str(path))
            return bool(conn.recv(4))
    except OSError:
        return False


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def listen_addresses(pid: int) -> tuple[list[str] | None, str]:
    """Give the TCP listen addresses of a pid from lsof, or None and the cause."""
    binary = lsof_binary()
    if not binary:
        return None, "lsof is missing"
    try:
        result = subprocess.run(
            [binary, "-nP", "-a", "-p", str(pid), "-iTCP", "-sTCP:LISTEN", "-Fn"],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
            stdin=subprocess.DEVNULL,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return None, "lsof did not run: " + type(exc).__name__
    if result.returncode:
        return None, f"lsof exited {result.returncode}"
    found = [line[1:] for line in result.stdout.splitlines() if line.startswith("n")]
    if not found:
        return None, "lsof shows no TCP listener"
    return found, ""


def check_bind(pid: int, port: int) -> list[str]:
    found, cause = listen_addresses(pid)
    if found is None:
        raise ServerError(f"Plan cannot check the address of the store server: {cause}; it was stopped")
    for address in found:
        if address != f"127.0.0.1:{port}":
            raise ServerError(f"the Plan store server listens on {address}, not only on 127.0.0.1; it was stopped")
    return found


def check_modes(*paths: Path) -> None:
    for path in paths:
        if path.lstat().st_mode & 0o077:
            raise ServerError(
                f"{path.name} in the Beads directory is open to other users; the store server was stopped"
            )


def stop_pid(pid: int, sleep=time.sleep, clock=time.monotonic) -> None:
    if pid > 1:
        try:
            os.kill(pid, signal.SIGTERM)
        except (ProcessLookupError, PermissionError):
            return
    else:
        return
    deadline = clock() + STOP_SECONDS
    while clock() < deadline:
        if not _alive(pid):
            return
        sleep(0.1)
    if pid > 1:
        try:
            os.kill(pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass


def _alive(pid: int) -> bool:
    try:
        finished, _ = os.waitpid(pid, os.WNOHANG)
        if finished:
            return False
    except ChildProcessError:
        pass
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def arguments(pid: int) -> str:
    try:
        result = subprocess.run(
            [shutil.which("ps") or "/bin/ps", "-o", "args=", "-p", str(pid)],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
            stdin=subprocess.DEVNULL,
        )
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return result.stdout.strip() if not result.returncode else ""


def read_record(beads_dir: Path) -> dict | None:
    path = beads_dir / RECORD
    try:
        if path.is_symlink():
            return None
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def start(
    beads_dir: Path,
    data_dir: Path,
    sock: Path,
    env: dict,
    binary: str,
    *,
    record: bool = True,
    popen=subprocess.Popen,
    clock=time.monotonic,
    sleep=time.sleep,
) -> dict:
    """Start 1 server; check its socket, bind and modes; write its record. The caller holds `plan.lock`."""
    if sock.exists() or sock.is_symlink():
        sock.unlink()
    data_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(data_dir, 0o700)
    log = beads_dir / LOG
    descriptor = os.open(log, os.O_WRONLY | os.O_CREAT | os.O_APPEND | getattr(os, "O_NOFOLLOW", 0), 0o600)
    os.fchmod(descriptor, 0o600)
    port = free_port()
    try:
        child = popen(
            [
                binary,
                "sql-server",
                "--data-dir",
                str(data_dir),
                "--socket",
                str(sock),
                "--host",
                "127.0.0.1",
                "--port",
                str(port),
                "--loglevel",
                "warning",
            ],
            cwd=str(beads_dir),
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=descriptor,
            stderr=descriptor,
            start_new_session=True,
            close_fds=True,
            umask=0o077,
        )
    except OSError as exc:
        raise ServerError(
            f"the Plan store server did not start: {type(exc).__name__}; see {LOG} in the Beads directory"
        ) from exc
    finally:
        os.close(descriptor)
    deadline = clock() + START_SECONDS
    while not answers(sock):
        if clock() >= deadline or child.poll() is not None:
            stop_pid(child.pid, sleep=sleep, clock=clock)
            raise ServerError(
                f"the Plan store server did not start in {START_SECONDS:g} seconds; see {LOG} in the Beads directory"
            )
        sleep(0.2)
    try:
        bind = check_bind(child.pid, port)
        check_modes(sock, data_dir, log)
    except ServerError:
        stop_pid(child.pid, sleep=sleep, clock=clock)
        raise
    info = {
        "pid": child.pid,
        "port": port,
        "bind": bind,
        "socket": str(sock),
        "dolt_version": DOLT_VERSION.split()[-1],
        "started_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
    }
    if record:
        atomic_json(beads_dir / RECORD, info)
    return info


def status(beads_dir: Path, sock: Path) -> dict:
    """No lock, no store read, no start."""
    info = read_record(beads_dir) or {}
    state = "running" if answers(sock) else "stopped"
    result = {
        "state": state,
        "pid": info.get("pid"),
        "port": info.get("port"),
        "socket": str(sock),
        "dolt_version": info.get("dolt_version"),
    }
    pid = info.get("pid")
    if state == "running" and isinstance(pid, int):
        found, cause = listen_addresses(pid)
        result["bind"] = found if found is not None else "unknown"
        if found is None:
            result["bind_error"] = cause
    else:
        result["bind"] = None
    return result


def stop(beads_dir: Path, sock: Path, sleep=time.sleep, clock=time.monotonic) -> dict:
    """The caller holds `plan.lock`. Stop only a dolt server with this socket in its arguments."""
    info = read_record(beads_dir)
    pid = info.get("pid") if info else None
    if not isinstance(pid, int) or pid <= 1:
        (beads_dir / RECORD).unlink(missing_ok=True)
        return {"stopped": False, "state": "stopped"}
    args = arguments(pid)
    if not args:
        (beads_dir / RECORD).unlink(missing_ok=True)
        return {"stopped": False, "state": "stopped"}
    if "dolt" not in args or "sql-server" not in args or str(sock) not in args:
        raise ServerError("the pid in plan-server.json is not the Plan store server; nothing was stopped")
    stop_pid(pid, sleep=sleep, clock=clock)
    (beads_dir / RECORD).unlink(missing_ok=True)
    return {"stopped": True, "state": "stopped", "pid": pid}
