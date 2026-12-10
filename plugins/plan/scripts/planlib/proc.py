"""Bounded child commands, the Git environment for Beads, and atomic JSON files."""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import signal
import stat
import subprocess
import tempfile

from . import PlanError

DATA_REF = "refs/dolt/data"

REPO_ENV_KEYS = {
    "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_CONFIG", "GIT_OBJECT_DIRECTORY", "GIT_DIR",
    "GIT_WORK_TREE", "GIT_IMPLICIT_WORK_TREE", "GIT_GRAFT_FILE", "GIT_INDEX_FILE",
    "GIT_NO_REPLACE_OBJECTS", "GIT_REPLACE_REF_BASE", "GIT_PREFIX", "GIT_SHALLOW_FILE",
    "GIT_COMMON_DIR", "GIT_NAMESPACE",
}

MAX_BELOW = 4096  # the most pids that a stop reads below a child

_URL_REWRITE = re.compile(r"url\..*\.(?:push)?insteadof", re.IGNORECASE | re.DOTALL)


class CommandError(PlanError):
    """A child command has an unknown effect, not a validation refusal."""


class CommandTimeout(CommandError):
    """A child command reached its time limit (PLAN-STORY-675)."""


# The user part ends at the last @ before the first / (issue 2997). The scheme starts only where no scheme character
# comes before it, so a long run of such characters is read 1 time and not at each word boundary (issue 2996).
_USERINFO = re.compile(r"(?i)(?<![a-z0-9+.-])([a-z][a-z0-9+.-]*://)[^/\s]*@")
# PLAN-STORY-699 (D-11279): also a Slack token, an `sk-ant-` key and an AWS key ID, the shapes of the public content gate.
_TOKEN = re.compile(r"\b(?:gh[opusr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|xox[abprs]-[A-Za-z0-9-]{10,}"
                    r"|sk-ant-[A-Za-z0-9_-]{20,}|(?:AKIA|ASIA)[0-9A-Z]{16}\b)")
# PLAN-STORY-699 (D-11280): a private key block, to its END line with the same words or to the end of the text.
_KEY_BLOCK = re.compile(r"-----BEGIN ([A-Z ]{0,40})PRIVATE KEY-----[\s\S]*?(?:-----END \1PRIVATE KEY-----|\Z)")
_FILE_URL = re.compile(r"(?i)\bfile://[^\s'\"(),;]*")
_PATH = re.compile(r"(?<![\w.~/:-])/[^\s'\"(),;]+")
# PLAN-STORY-691 (issue 3026). A run of text with no space and no / that ends at its last @: the part before the first : of
# the run can be a user, and the part after it a password, also with no scheme (`root:pw@tcp(host)/db`). The run starts only
# where no run character comes before it, so each character is read 1 time (issue 2996).
_AT_RUN = re.compile(r"(?<![^\s/])[^\s/]*@")
_USER_STOPS = "'\"(<[{,;="
# A pair whose name holds a secret word, in any case: `NAME=value`, or `NAME:` and 1 or more spaces or tabs, then the value
# (PLAN-STORY-699, D-11277). `sig`, `pat` and `otp` count only as a whole part of a name, so `PATH` and `design` stay
# (D-11276). The value is a quoted text to its closing quote (a quote after a backslash does not close it, and the text can
# hold a line break) or to the end of the text. Else, for a name that holds `authorization`, `bearer` or `cookie`, the rest of
# the line; for each other name, the text to the next space (D-11278).
_SECRET_NAME = (r"(?<![\w.-])(?!(?:--)?claim-token-file(?:=|:[ \t]))(?=[\w.-]*?(?:pass|pwd|secret|token|key|cred|auth|cookie|session|signature|jwt|bearer"
                r"|(?<![a-z0-9])(?:sig|pat|otp)(?![a-z0-9])))([\w.-]+)(=|:[ \t]+)")
_QUOTED = r"\"(?:[^\"\\]|\\.)*\"?|'(?:[^'\\]|\\.)*'?"
_LINE_PAIR = re.compile(r"(?is)(?<![\w.-])(?=[\w.-]*?(?:authorization|bearer|cookie))" + _SECRET_NAME + r"(?:" + _QUOTED + r"|\S[^\r\n]*)")
_PAIR = re.compile(r"(?is)" + _SECRET_NAME + r"(?:" + _QUOTED + r"|\S+)")
# PLAN-STORY-1027 (D-11554, D-11557): the space form `--claim-token VALUE`, and a bare claim token: a run of exactly 32 hex
# characters with no hex character at each side. The name must end after `token`, so `--claim-token-file PATH` stays. Each
# rule reads each character 1 time (issue 2996).
_CLAIM_TOKEN_SPACE = re.compile(r"(?<![\w.-])--claim-token[ \t]+[^\s]+")
_BARE_TOKEN = re.compile(r"(?<![0-9a-fA-F])[0-9a-fA-F]{32}(?![0-9a-fA-F])")


def _bare_userinfo(match) -> str:
    run = match.group(0)
    colon = run.find(":")
    if colon < 0:
        return run
    start = max(run.rfind(stop, 0, colon) for stop in _USER_STOPS) + 1
    return run[:start] + "<credentials>@"


def scrub(text: str, paths: bool = True) -> str:
    """Remove from the text of a child: the user and password of a URL or of an address with no scheme, a private key block,
    the value of a `NAME=value` or `NAME: value` pair whose name holds a secret word, a GitHub or Slack token, an `sk-ant-`
    key, an AWS key ID, and each absolute path (PLAN-STORY-691, PLAN-STORY-699).

    The home path becomes `~`. With `paths`, each other absolute path, also of a `file://` URL, becomes `<path>`
    (PLAN-STORY-675, D-9251). The error line of plan.py keeps the other paths, because they name the file to fix."""
    text = _KEY_BLOCK.sub("<private key>", _USERINFO.sub(r"\1<credentials>@", text))
    text = _PAIR.sub(r"\1\2<secret>", _LINE_PAIR.sub(r"\1\2<secret>", text))
    text = _TOKEN.sub("<token>", _AT_RUN.sub(_bare_userinfo, text))
    text = _BARE_TOKEN.sub("<token>", _CLAIM_TOKEN_SPACE.sub("--claim-token <token>", text))
    home = os.path.expanduser("~").rstrip("/")
    if len(home) > 1:
        text = re.sub(re.escape(home) + r"(?=/|\b|$)", "~", text)
    return _PATH.sub("<path>", _FILE_URL.sub("file://<path>", text)) if paths else text


_SSH_USER = re.compile(r"(?i)(?:git\+)?ssh://[^/\s:@]+@[^/\s@]*(?:/|$)")


def scrub_url(url: str) -> str:
    """Scrub the address of a remote for a result (issue 2995). An ssh address with a user and no password keeps its
    user (`git@host`): it is no secret. A password, a token and the home path never stay."""
    return _TOKEN.sub("<token>", url) if _SSH_USER.match(url) else scrub(url, paths=False)


def git_environment():
    """Keep session credentials and identity; remove only repository routing."""
    env = {key: value for key, value in os.environ.items() if key not in REPO_ENV_KEYS}
    env.update({"GIT_TERMINAL_PROMPT": "0", "GIT_ASKPASS": ""})
    count = env.get("GIT_CONFIG_COUNT", "0")
    if not count.isdecimal() or not 0 <= int(count) <= 128:
        raise PlanError("session Git configuration count is invalid")
    count = int(count)
    if any("GIT_CONFIG_KEY_" + str(i) not in env or "GIT_CONFIG_VALUE_" + str(i) not in env for i in range(count)):
        raise PlanError("session Git configuration is incomplete")
    # A session URL rewrite routes the backup remote to another address than Beads saved.
    pairs = [(env.pop("GIT_CONFIG_KEY_" + str(i)), env.pop("GIT_CONFIG_VALUE_" + str(i))) for i in range(count)]
    pairs = [(key, value) for key, value in pairs if not _URL_REWRITE.fullmatch(key)]
    for index, (key, value) in enumerate(pairs):
        env["GIT_CONFIG_KEY_" + str(index)] = key
        env["GIT_CONFIG_VALUE_" + str(index)] = value
    count = len(pairs)
    for key, value in (("core.hooksPath", os.devnull), ("protocol.ext.allow", "never"), ("commit.gpgsign", "false")):
        env["GIT_CONFIG_KEY_" + str(count)] = key
        env["GIT_CONFIG_VALUE_" + str(count)] = value
        count += 1
    env["GIT_CONFIG_COUNT"] = str(count)
    return env


def _below(pid):
    """The pids below `pid`, from 1 read of the process table (the parent of each process). No table gives `[]`.

    The table is read row by row while processes start and end, so the walk keeps a set of seen pids and a cap, and it never
    lists the pid of this process or of its parent."""
    try:
        table = subprocess.run(["ps", "-A", "-o", "pid=,ppid="], capture_output=True, text=True, timeout=10,
                               env={"PATH": "/bin:/usr/bin"}, start_new_session=True)  # a leaf: no process below it
    except (OSError, subprocess.SubprocessError):
        return []
    children = {}
    for line in table.stdout.splitlines():
        parts = line.split()
        if len(parts) == 2 and all(part.isdigit() for part in parts):
            children.setdefault(int(parts[1]), []).append(int(parts[0]))
    skip = {os.getpid(), os.getppid()}
    found, seen, queue = [], {pid}, [pid]
    while queue:
        for child in children.get(queue.pop(), []):
            if child in seen or child in skip or len(found) >= MAX_BELOW:
                continue
            seen.add(child)
            found.append(child)
            queue.append(child)
    return found


def _stop_tree(child):
    """Stop the child and each process below it by pid, and never the group of the caller.

    A child that stays in the group of its caller leads no group. `SIGSTOP` first, so it starts no new child while the table is
    read. Accepted: a process that double-forked before the limit has no parent that leads to the child."""
    if child.returncode is not None:  # reaped already (the wait of `communicate` at a Ctrl-C can do it): its pid may be another process
        return
    try:
        os.kill(child.pid, signal.SIGSTOP)
    except (ProcessLookupError, PermissionError):
        pass
    below = []
    try:
        below = _below(child.pid)  # no table: the child still gets its kill below
    finally:
        try:
            os.kill(child.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
    for pid in below:
        if pid > 1:  # a bad row of the table must not reach init
            try:
                os.kill(pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass  # gone, or (macOS: EPERM) a zombie


def _reap(child):
    try:
        child.communicate(timeout=2)
    except subprocess.TimeoutExpired:
        for stream in (child.stdin, child.stdout, child.stderr):
            if stream:
                stream.close()


def capture(command, *, cwd, env, timeout=60, stdin=None, own_group=True, pass_fds=()):
    """Bound the command and its children, including a pipe held by a child.

    `own_group=False` keeps the child in the process group of the caller, so a stop of that group (or a Ctrl-C) also stops it.
    The limit then stops the child and each process below it by pid. `pass_fds` keeps these descriptors open in the child (the
    store lock): the child and each process that it starts hold the lock until they end."""
    try:
        child = subprocess.Popen(command, cwd=cwd, env=env, stdin=subprocess.PIPE,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                 encoding="utf-8", errors="replace", start_new_session=own_group, pass_fds=pass_fds)
    except OSError as exc:
        raise CommandError("cannot start a command") from exc
    try:
        out, err = child.communicate(stdin, timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        if own_group:
            try:
                os.killpg(child.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass
        else:
            _stop_tree(child)
        _reap(child)
        raise CommandTimeout("command timed out; its effect is unknown") from exc
    except KeyboardInterrupt:
        if not own_group:  # a SIGINT to this process alone: the child is not in a group that gets it
            _stop_tree(child)
            _reap(child)
        raise
    return subprocess.CompletedProcess(command, child.returncode, out, err)


def folder_of(parent: Path, name: str) -> Path | None:
    """The folder `name` of `parent`, or None when the path is a symbolic link or not a folder. It makes nothing."""
    folder = Path(parent).resolve() / name
    try:
        found = os.lstat(folder)
    except FileNotFoundError:
        return folder
    return folder if stat.S_ISDIR(found.st_mode) else None


def private_folder(parent: Path, name: str) -> Path | None:
    """Make the folder `name` of `parent` (mode 0700) and its .gitignore with `*` (D-10137, D-10287).
    None when a check or a write fails."""
    nofollow = getattr(os, "O_NOFOLLOW", 0)
    try:
        folder = folder_of(parent, name)
        if folder is None:
            return None
        try:
            folder.mkdir(mode=0o700)
        except FileExistsError:
            pass
        if folder_of(parent, name) is None:
            return None
        try:
            descriptor = os.open(folder / ".gitignore", os.O_WRONLY | os.O_CREAT | os.O_EXCL | nofollow, 0o600)
            try:
                os.write(descriptor, b"*\n")
            finally:
                os.close(descriptor)
        except FileExistsError:
            pass
        return folder
    except (OSError, ValueError, TypeError):
        return None


def atomic_json(path: Path, value: dict):
    if path.is_symlink():
        raise PlanError("a Plan state file cannot be a symbolic link")
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(prefix=".plan-state-", dir=path.parent)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        directory = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        Path(temporary).unlink(missing_ok=True)


def dolt_url(url: str) -> str:
    """Use only native Git transports, not Git external helper commands."""
    if url.startswith("/"):
        return "git+" + Path(url).resolve().as_uri()
    if url.startswith(("file://", "https://", "ssh://")):
        return "git+" + url
    match = re.fullmatch(r"([A-Za-z0-9_.@-]+):([^\s:]+)", url)
    if match and "@" in match[1]:
        return "git+ssh://" + match[1] + "/" + match[2]
    raise PlanError("backup needs an absolute file, HTTPS, or SSH Git remote")
