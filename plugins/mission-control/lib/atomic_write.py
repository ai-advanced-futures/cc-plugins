"""Shared atomic-write helper module for mission-control.

Provides POSIX-atomic file writes via the tempfile + flush + fsync + os.replace pattern.
Hardened except-cleanup wraps each tmp.close()/os.unlink() in its own try/except so a
failing close does not mask the original raise and does not prevent the unlink of the
leftover temp file.

Public helpers: atomic_write_text, atomic_write_yaml (PyYAML safe_dump),
atomic_write_json (indent=2 + sort_keys=False), atomic_write_yaml_roundtrip
(ruamel round-trip, comment-preserving). Consumed by lib/persistence.py,
lib/lifecycle_runner.py, lib/synthesizer_checkpoint.py,
lib/capability_resolver.py, lib/brain_proposals.py, lib/dpo_descriptor.py,
lib/mission_progress_writer.py, lib/dpo_step.py, and lib/plan_revalidation.py.

POSIX-only: os.replace atomicity guarantee is POSIX-specific. Test suite asserts POSIX
semantics; Windows support is out of scope (matches mission-control CI matrix —
Linux + macOS only). See ADR-055 §Consequences.
"""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import IO, Any, Callable

import yaml


def _atomic_write(path: Path, write_fn: Callable[[IO[str]], object]) -> None:
    """Internal: atomic-write primitive — tempfile + flush + fsync + os.replace +
    hardened except-cleanup.

    Public wrappers (atomic_write_text, atomic_write_yaml) provide the serialization
    layer. Centralizes the primitive so future hardening (e.g., fdatasync variants,
    O_DIRECT) lands in one place.
    """
    tmp = tempfile.NamedTemporaryFile(
        mode="w",
        dir=path.parent,
        prefix=f".{path.name}.",
        suffix=".tmp",
        delete=False,
    )
    try:
        write_fn(tmp)
        tmp.flush()
        os.fsync(tmp.fileno())  # durability — survives crash mid-write
        tmp.close()
        os.replace(tmp.name, path)  # atomic on POSIX same-fs
    except Exception:
        # Hardened cleanup: each step in its own try/except so a failing close()
        # does not mask the original raise and does not prevent the unlink of
        # the leftover temp file.
        try:
            tmp.close()
        except Exception:
            pass
        try:
            os.unlink(tmp.name)
        except FileNotFoundError:
            pass
        raise


def atomic_write_text(path: Path, content: str) -> None:
    """Atomically write `content` (text) to `path`.

    Uses sibling temp file in path.parent + os.replace for POSIX atomicity.
    The parent directory MUST exist; caller is responsible for mkdir.

    Raises:
        OSError: parent directory missing, disk full, permission denied, rename failure.
        TypeError: if `content` is not a string.
    """
    _atomic_write(path, lambda tmp: tmp.write(content))


def atomic_write_yaml(path: Path, obj: dict[str, Any]) -> None:
    """Atomically write `obj` serialized as YAML to `path`.

    Convenience wrapper around the tempfile + os.replace primitive + yaml.safe_dump.
    Caller-friendly for mission state, descriptors, and any YAML artifact requiring
    partial-read immunity.

    Raises:
        OSError: as for atomic_write_text.
        yaml.YAMLError: if `obj` is not YAML-serializable.
    """
    _atomic_write(
        path,
        lambda tmp: yaml.safe_dump(obj, tmp, default_flow_style=False, sort_keys=False),
    )


def atomic_write_json(path: Path, obj: Any) -> None:
    """Atomically write `obj` serialized as JSON to `path`.

    Convenience wrapper around the tempfile + os.replace primitive + json.dumps.
    Default serialization uses indent=2 + sort_keys=False (matches the most
    common existing call sites in mission-control). Caller-friendly for state
    files, signal files, and any JSON artifact requiring partial-read immunity.

    Raises:
        OSError: as for atomic_write_text (parent missing, disk full, permission).
        TypeError: if `obj` is not JSON-serializable.
    """
    _atomic_write(
        path,
        lambda tmp: tmp.write(json.dumps(obj, indent=2, sort_keys=False)),
    )


def atomic_write_yaml_roundtrip(path: Path, data: Any, yaml_rt: Any) -> None:
    """Atomically write `data` via a caller-supplied ruamel round-trip YAML instance.

    Preserves comments and formatting (round-trip), unlike `atomic_write_yaml`
    (PyYAML safe_dump, which strips comments). Routes the caller's `yaml_rt`
    (a `ruamel.yaml.YAML()` instance) through the shared `_atomic_write`
    primitive (tempfile + flush + fsync + os.replace + hardened except-cleanup),
    writing directly to the temp file handle.

    Raises:
        OSError: parent directory missing, disk full, permission denied, rename failure.
        ruamel.yaml.YAMLError: if `data` is not serializable by the round-trip dumper.
    """
    _atomic_write(path, lambda tmp: yaml_rt.dump(data, tmp))
