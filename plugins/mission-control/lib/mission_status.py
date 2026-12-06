# plugins/mission-control/lib/mission_status.py
"""Per-mission status writer with per-field ownership and flock-safe concurrent writes.

Platform constraint: POSIX only (fcntl.flock). Windows support deferred to v2
per spec §5.8 R3-I2.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from time_utils import utc_now_iso

try:
    import fcntl
except ImportError as exc:  # pragma: no cover — Windows / non-POSIX
    raise RuntimeError(
        "mission-control v3.13 requires POSIX (fcntl unavailable on this platform). "
        "Windows support is deferred to v2. See spec §5.8 R3-I2."
    ) from exc


# Field ownership (spec §5.8 R2-I3a)
_RUNNER_FIELDS = {
    "current_dpo", "current_stage", "stage_index", "stages_total",
    "lifecycle_mode", "overall_confidence", "last_transition_at", "elapsed_s",
}
_ORCHESTRATOR_FIELDS = {
    "mission_id", "mission_name", "total_dpos", "mission_status",
    "budget_estimate_s", "refusal_reason",
}
_SHARED_FIELDS = {"last_decision"}  # last-write-wins


# [inferred] I7 — mirrors the non-blocking logger in routing_telemetry.py.
# Duplicated locally rather than extracted into a shared _nonblocking.py module
# to keep the v1 surface minimal (two small modules, zero new deps).
def _log_warning(mission_dir: Path, msg: str) -> None:
    try:
        sys.stderr.write(f"[mission_status] {msg}\n")
    except Exception:
        pass
    try:
        err_log = mission_dir / "mission-status-errors.log"
        with open(err_log, "a") as f:
            f.write(f"{utc_now_iso()} {msg}\n")
    except Exception:
        pass  # last-resort silent


def write_status(mission_dir: Path, writer_role: str, fields: dict) -> None:
    """Merge `fields` into mission-status.json under the caller's writer_role.

    Only fields owned by writer_role (or shared) are applied; others are ignored.
    Uses fcntl.LOCK_EX for concurrent-writer safety.

    Non-blocking per spec §5.8 R2-I3 (I7 finding): I/O / JSON errors are logged
    to stderr + mission-status-errors.log but NOT re-raised. The caller (runner
    or orchestrator) continues even if the status file cannot be updated. The
    ValueError for unknown writer_role is the one exception (programming error,
    must surface loudly).
    """
    if writer_role == "runner":
        allowed = _RUNNER_FIELDS | _SHARED_FIELDS
    elif writer_role == "orchestrator":
        allowed = _ORCHESTRATOR_FIELDS | _SHARED_FIELDS
    else:
        # Programming error — re-raise so callers catch it in tests.
        raise ValueError(f"unknown writer_role: {writer_role!r} "
                         "(must be 'runner' or 'orchestrator')")

    try:
        _write_status_unsafe(mission_dir, allowed, fields)
    except Exception as e:
        _log_warning(mission_dir, f"write_status({writer_role}) failed: {e}")


def _write_status_unsafe(mission_dir: Path, allowed: set, fields: dict) -> None:
    """Read-modify-write mission-status.json under flock. May raise I/O errors."""
    path = mission_dir / "mission-status.json"
    mission_dir.mkdir(parents=True, exist_ok=True)

    # Open for read-modify-write with exclusive lock
    with open(path, "a+") as f:
        fcntl.flock(f.fileno(), fcntl.LOCK_EX)
        f.seek(0)
        content = f.read()
        if content.strip():
            try:
                existing = json.loads(content)
            except json.JSONDecodeError:
                existing = {}
        else:
            existing = {}

        # Apply only allowed fields
        for k, v in fields.items():
            if k in allowed:
                existing[k] = v

        # Truncate and rewrite
        f.seek(0)
        f.truncate()
        f.write(json.dumps(existing, indent=2, sort_keys=True))
        # flock auto-released on close
