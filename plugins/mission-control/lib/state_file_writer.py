"""Serialized writers for shared state files.

ADR-026 established fcntl.flock for mission-status.json. This module
generalizes the pattern for execution-state.yaml (locked_state_write)
and subagent-events.jsonl (locked_append).

POSIX-only (Windows deferred per ADR-026 scope).
"""
import fcntl
import os
import time
from contextlib import contextmanager
from pathlib import Path

import yaml


@contextmanager
def locked_state_write(path: Path, timeout: float = 5.0):
    """Acquire exclusive lock on path, yield parsed YAML dict, write back on exit.

    Creates the file (empty dict) if absent. Non-blocking lock acquisition with
    polling; raises TimeoutError on timeout expiry.

    Uses ``open(path, "a+")`` to atomically create-if-absent and open for read/write
    in a single syscall. The prior ``exists() + write_text('') + open('r+')``
    sequence raced: between exists() returning False and write_text() executing,
    a concurrent caller could create + mutate the file, and this caller would
    subsequently truncate it on write-back — the exact multi-writer scenario this
    module was built to serialize.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    # "a+" atomically creates the file if absent AND opens it for read/write.
    # The implicit append-mode positioning is irrelevant because we explicitly
    # seek(0) before reading and seek(0)+truncate() before writing.
    f = open(path, "a+")
    deadline = time.monotonic() + timeout
    try:
        while True:
            try:
                fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() >= deadline:
                    raise TimeoutError(f"lock acquisition timed out for {path}")
                time.sleep(0.05)
        f.seek(0)
        content = f.read()
        state = yaml.safe_load(content) if content.strip() else {}
        if state is None:
            state = {}
        yield state
        # Serialize BEFORE mutating the file: any safe_dump error must happen
        # before truncate() so readers never observe a half-written file.
        text = yaml.safe_dump(state, sort_keys=False)
        f.seek(0)
        f.truncate()
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    finally:
        try:
            fcntl.flock(f.fileno(), fcntl.LOCK_UN)
        finally:
            f.close()


@contextmanager
def locked_append(path: Path, timeout: float = 5.0):
    """Acquire exclusive lock, yield a file handle open for append, release on exit.

    Used for JSONL event logs (subagent-events.jsonl) where multiple writers may
    append simultaneously. JSONL append is not atomic for arbitrary-length lines
    across concurrent writers without a lock.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    f = open(path, "a")
    deadline = time.monotonic() + timeout
    try:
        while True:
            try:
                fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() >= deadline:
                    raise TimeoutError(f"lock acquisition timed out for {path}")
                time.sleep(0.05)
        yield f
        # Ensure bytes hit disk before we release the lock so a concurrent
        # reader acquiring the lock next sees a durable append.
        f.flush()
        os.fsync(f.fileno())
    finally:
        try:
            fcntl.flock(f.fileno(), fcntl.LOCK_UN)
        finally:
            f.close()
