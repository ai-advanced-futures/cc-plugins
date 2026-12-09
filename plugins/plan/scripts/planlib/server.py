"""The local Dolt server of a Beads server store (PLAN-STORY-855).

Plan starts `dolt sql-server` on a Unix socket in the Beads directory, checks that it listens only on 127.0.0.1 and
that its files are closed to other users, and records it in `plan-server/record.json`. The server has its own session and no
lock descriptor, so a stop of a Plan process group does not stop it, and it never holds `plan.lock`."""

from __future__ import annotations

import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import signal
import socket
import stat
import struct
import subprocess
import time

from .proc import atomic_json, folder_of, private_folder

DOLT_VERSION = "dolt version 2.2.0"
DOLT_ERROR = "Plan requires dolt 2.2.0 for a server store; no store command was run"
SOCKET = "plan-dolt.sock"
# The files of the server, in a folder with its own .gitignore (PLAN-STORY-880, D-10286).
SERVER_FOLDER = "plan-server"
RECORD_FILE = "record.json"
LOG_FILE = "server.log"
# The places of plan 0.17.0 to 0.17.21, at the top of the Beads directory.
OLD_RECORD = "plan-server.json"
OLD_LOG = "plan-server.log"
FOLDER_ERROR = ("the Plan store server did not start: Plan cannot make the folder plan-server in the Beads directory; "
                "remove a file or a symbolic link with that name, then run the command again")
# The password of the server user root (PLAN-STORY-869). dolt reads DOLT_ROOT_PASSWORD only when it makes PRIVILEGES.
PASSWORD = "plan-server.password"
PRIVILEGES = Path(".doltcfg") / "privileges.db"
LOGIN_SECONDS = 5.0
PASSWORD_ERROR = ("plan-server.password in the dolt folder of the Beads directory is not a Plan password; remove it, "
                  "then run the command again")
OPEN_ERROR = ("the Plan store server accepts the user root with no password; it was stopped; remove "
              "plan-server.password from the dolt folder of the Beads directory, then run the command again")
OTHER_ERROR = ("the Plan store server gave a login reply that Plan does not know; it was stopped; see "
               "plan-server/server.log in the Beads directory")
_HEX64 = re.compile(r"[0-9a-f]{64}")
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


def read_password(data_dir: Path) -> str | None:
    """The password of root, or None when the file is not there. The error text never holds the content."""
    path = Path(data_dir) / PASSWORD
    try:
        descriptor = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    except FileNotFoundError:
        if path.is_symlink():
            raise ServerError(PASSWORD_ERROR) from None
        return None
    except OSError:
        raise ServerError(PASSWORD_ERROR) from None
    try:
        info = os.fstat(descriptor)
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise ServerError(PASSWORD_ERROR)
        data = os.read(descriptor, 65)
    except OSError:
        raise ServerError(PASSWORD_ERROR) from None
    finally:
        os.close(descriptor)
    try:
        text = data.decode("ascii")
    except UnicodeDecodeError:
        raise ServerError(PASSWORD_ERROR) from None
    if not _HEX64.fullmatch(text):
        raise ServerError(PASSWORD_ERROR)
    return text


def ensure_password(data_dir: Path) -> str:
    """Give the password of root. With no file: remove privileges.db first, then write a new file (row 3)."""
    data_dir = Path(data_dir)
    found = read_password(data_dir)
    if found is not None:
        return found
    (data_dir / PRIVILEGES).unlink(missing_ok=True)
    temporary = data_dir / (PASSWORD + ".tmp-" + secrets.token_hex(8))
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(temporary, flags, 0o600)
    try:
        try:
            os.fchmod(descriptor, 0o600)
            os.write(descriptor, secrets.token_hex(32).encode("ascii"))
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
        os.replace(temporary, data_dir / PASSWORD)
    finally:
        temporary.unlink(missing_ok=True)
    found = read_password(data_dir)
    if found is None:
        raise ServerError(PASSWORD_ERROR)
    return found


def _read_packet(conn) -> tuple[int, bytes]:
    head = b""
    while len(head) < 4:
        chunk = conn.recv(4 - len(head))
        if not chunk:
            raise OSError("closed")
        head += chunk
    size = head[0] | head[1] << 8 | head[2] << 16
    body = b""
    while len(body) < size:
        chunk = conn.recv(size - len(body))
        if not chunk:
            raise OSError("closed")
        body += chunk
    return head[3], body


def _send_packet(conn, seq: int, body: bytes) -> None:
    conn.sendall(struct.pack("<I", len(body))[:3] + bytes([(seq) & 0xFF]) + body)


def _scramble(password: str, salt: bytes) -> bytes:
    if not password:
        return b""
    one = hashlib.sha1(password.encode()).digest()
    two = hashlib.sha1(one).digest()
    three = hashlib.sha1(salt + two).digest()
    return bytes(a ^ b for a, b in zip(one, three, strict=True))


def _error_code(packet: bytes) -> int:
    if len(packet) < 3:
        raise ValueError("short error packet")
    return struct.unpack("<H", packet[1:3])[0]


def root_login(address, timeout: float = LOGIN_SECONDS) -> str:
    """Log in as root with no password (mysql_native_password). Give no answer, accepted, refused, or other."""
    target: str | tuple[str, int]
    if isinstance(address, (str, Path)):
        if not Path(address).is_socket():
            return "no answer"
        family, target = socket.AF_UNIX, str(address)
    else:
        family, target = socket.AF_INET, tuple(address)
    try:
        with socket.socket(family, socket.SOCK_STREAM) as conn:
            conn.settimeout(timeout)
            conn.connect(target)
            seq, hello = _read_packet(conn)
            if hello[:1] == b"\xff":
                return "no answer"
            pos = hello.index(b"\0", 1) + 1 + 4
            salt = hello[pos:pos + 8]
            pos += 9 + 2 + 1 + 2 + 2
            data_len = hello[pos]
            pos += 1 + 10
            more = max(13, data_len - 8)
            salt += hello[pos:pos + more].rstrip(b"\0")
            if len(salt) < 20:
                raise ValueError("short salt")
            flags = 0x1 | 0x200 | 0x2000 | 0x8000 | 0x80000
            body = (struct.pack("<IIB", flags, 1 << 24, 33) + b"\0" * 23 + b"root\0" + b"\0"
                    + b"mysql_native_password\0")
            _send_packet(conn, seq + 1, body)
            seq, reply = _read_packet(conn)
            if reply[:1] == b"\xfe":
                name = reply[1:].partition(b"\0")[0]
                if name != b"mysql_native_password":
                    return "other"
                _send_packet(conn, seq + 1, b"")
                seq, reply = _read_packet(conn)
            first = reply[0]
            if first == 0x00:
                return "accepted"
            if first == 0xFF:
                return "refused" if _error_code(reply) == 1045 else "no answer"
            return "other"
    except OSError:
        return "no answer"
    except (ValueError, IndexError, struct.error):
        return "other"


def check_login(sock: Path, port: int) -> str:
    """The check of row 4 after each start: give the auth word, or raise ServerError for a server that lets root in."""
    word = root_login(sock)
    if word == "refused":
        word = root_login(("127.0.0.1", port))
        if word == "refused":
            return "password"
    if word == "accepted":
        raise ServerError(OPEN_ERROR)
    if word == "other":
        raise ServerError(OTHER_ERROR)
    return "unchecked"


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


def _read_json(path: Path) -> dict | None:
    try:
        if path.is_symlink():
            return None
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def read_record(beads_dir: Path) -> dict | None:
    """The record at the old place first, because only an earlier Plan version writes it (D-10288)."""
    record = _read_json(beads_dir / OLD_RECORD)
    if record is not None:
        return record
    folder = folder_of(beads_dir, SERVER_FOLDER)
    return None if folder is None else _read_json(folder / RECORD_FILE)


def remove_records(beads_dir: Path) -> None:
    (beads_dir / OLD_RECORD).unlink(missing_ok=True)
    folder = folder_of(beads_dir, SERVER_FOLDER)
    if folder is not None:
        (folder / RECORD_FILE).unlink(missing_ok=True)


def migrate(beads_dir: Path) -> None:
    """Move the record and the log of an earlier Plan version into plan-server/. The caller holds `plan.lock`."""
    folder = None
    for old, new in ((OLD_RECORD, RECORD_FILE), (OLD_LOG, LOG_FILE)):
        path = beads_dir / old
        try:
            if path.is_symlink():
                path.unlink(missing_ok=True)
                continue
            if not path.is_file():
                continue
        except OSError:
            continue
        if folder is None:
            folder = private_folder(beads_dir, SERVER_FOLDER)
            if folder is None:
                return
        try:
            os.replace(path, folder / new)
        except OSError:
            pass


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
    folder = private_folder(beads_dir, SERVER_FOLDER)
    if folder is None:
        raise ServerError(FOLDER_ERROR)
    if sock.exists() or sock.is_symlink():
        sock.unlink()
    data_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(data_dir, 0o700)
    password = ensure_password(data_dir)
    env = dict(env)
    if not (data_dir / PRIVILEGES).exists():
        # dolt reads these only when it makes privileges.db. Never put the password in the argv.
        env["DOLT_ROOT_PASSWORD"] = password
        env["DOLT_ROOT_HOST"] = "localhost"
    log = folder / LOG_FILE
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
            f"the Plan store server did not start: {type(exc).__name__}; see {SERVER_FOLDER}/{LOG_FILE} in the Beads directory"
        ) from exc
    finally:
        os.close(descriptor)
    deadline = clock() + START_SECONDS
    while not answers(sock):
        if clock() >= deadline or child.poll() is not None:
            stop_pid(child.pid, sleep=sleep, clock=clock)
            raise ServerError(
                f"the Plan store server did not start in {START_SECONDS:g} seconds; see {SERVER_FOLDER}/{LOG_FILE} in the Beads directory"
            )
        sleep(0.2)
    try:
        bind = check_bind(child.pid, port)
        check_modes(sock, data_dir, log, data_dir / PASSWORD)
        auth = check_login(sock, port)
    except ServerError:
        stop_pid(child.pid, sleep=sleep, clock=clock)
        raise
    info = {
        "pid": child.pid,
        "port": port,
        "bind": bind,
        "socket": str(sock),
        "dolt_version": DOLT_VERSION.split()[-1],
        "auth": auth,
        "started_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
    }
    if record:
        atomic_json(folder / RECORD_FILE, info)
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
        "auth": info.get("auth") or "unknown",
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
        remove_records(beads_dir)
        return {"stopped": False, "state": "stopped"}
    args = arguments(pid)
    if not args:
        remove_records(beads_dir)
        return {"stopped": False, "state": "stopped"}
    if "dolt" not in args or "sql-server" not in args or str(sock) not in args:
        raise ServerError("the recorded pid is not the Plan store server; nothing was stopped")
    stop_pid(pid, sleep=sleep, clock=clock)
    remove_records(beads_dir)
    return {"stopped": True, "state": "stopped", "pid": pid}
