"""Synthesizer compaction checkpoint — sidecar state + helpers.

Per ADR-054: mission-summary-partial.md is the rolling Markdown append target;
mission-summary-checkpoint.json is the JSON sidecar tracking processed-DPO
indices. Both are intermediates — deleted on Step 4 SUCCESS (sidecar FIRST,
partial SECOND for crash-safe semantics).

Concurrent dispatch out-of-scope (see ADR-054 §Out-of-scope) — synthesizer
is logically single-dispatch.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from atomic_write import (
    atomic_write_json,  # bare import — hook context puts lib/ on sys.path, not its parent
    atomic_write_text,
)
from time_utils import utc_now_iso_z

CHECKPOINT_SIDECAR_NAME = "mission-summary-checkpoint.json"
PARTIAL_MARKDOWN_NAME = "mission-summary-partial.md"
FINAL_MISSION_SUMMARY_NAME = "mission-summary.md"
SCHEMA_VERSION = "3.25.2"


@dataclass(frozen=True)
class CheckpointState:
    """Resume state for the synthesizer.

    Fields derived from the JSON sidecar shape; updated_at is ISO-8601 UTC
    with Z suffix.
    """
    last_completed_dpo_index: int
    completed_dpo_indices: tuple[int, ...]
    schema_version: str
    updated_at: str


def read_checkpoint(mission_dir: Path) -> Optional[CheckpointState]:
    """Read the sidecar checkpoint. Returns None for missing or malformed."""
    sidecar = mission_dir / CHECKPOINT_SIDECAR_NAME
    if not sidecar.exists():
        return None
    try:
        data = json.loads(sidecar.read_text())
    except (json.JSONDecodeError, OSError):
        return None
    try:
        return CheckpointState(
            last_completed_dpo_index=int(data["last_completed_dpo_index"]),
            completed_dpo_indices=tuple(int(i) for i in data["completed_dpo_indices"]),
            schema_version=str(data["schema_version"]),
            updated_at=str(data["updated_at"]),
        )
    except (KeyError, TypeError, ValueError):
        return None


def record_dpo_processed(
    mission_dir: Path, dpo_index: int, dpo_summary_md: str
) -> None:
    """Append the per-DPO digest to partial.md and atomically update the sidecar.

    Idempotent: re-recording an already-processed index is a no-op (does not
    duplicate the partial entry or the sidecar index).

    Args:
        mission_dir: Active mission directory.
        dpo_index: The DPO index just processed (0-based).
        dpo_summary_md: The Markdown digest to append (3-5 line distilled summary).
    """
    state = read_checkpoint(mission_dir)
    completed = list(state.completed_dpo_indices) if state else []

    if dpo_index in completed:
        return  # idempotent no-op

    # 1. Append to partial.md (creating if needed)
    partial = mission_dir / PARTIAL_MARKDOWN_NAME
    with open(partial, "a") as f:
        f.write(dpo_summary_md)
        if not dpo_summary_md.endswith("\n"):
            f.write("\n")

    # 2. Atomically update the sidecar
    completed.append(dpo_index)
    new_state = {
        "last_completed_dpo_index": max(completed),
        "completed_dpo_indices": completed,
        "schema_version": SCHEMA_VERSION,
        "updated_at": utc_now_iso_z(),
    }
    atomic_write_json(mission_dir / CHECKPOINT_SIDECAR_NAME, new_state)


def is_synthesis_in_progress(mission_dir: Path) -> bool:
    """True iff sidecar exists AND final mission-summary.md does NOT exist."""
    sidecar_exists = (mission_dir / CHECKPOINT_SIDECAR_NAME).exists()
    final_exists = (mission_dir / FINAL_MISSION_SUMMARY_NAME).exists()
    return sidecar_exists and not final_exists


def finalize_synthesis(
    mission_dir: Path, summary_text: Optional[str] = None
) -> None:
    """Finalize: optionally write mission-summary.md atomically, then delete intermediates.

    Deletion order: sidecar FIRST, partial SECOND (crash-safe — a stale partial
    without sidecar is silently overwritten on next run; a stale sidecar
    pointing at a missing partial would corrupt resume).

    Args:
        mission_dir: Active mission directory.
        summary_text: If provided, write atomically to mission-summary.md
            BEFORE deletions (Step 4 contract).
    """
    if summary_text is not None:
        atomic_write_text(mission_dir / FINAL_MISSION_SUMMARY_NAME, summary_text)

    # Delete sidecar FIRST (per ADR-054 §Deletion order)
    sidecar = mission_dir / CHECKPOINT_SIDECAR_NAME
    try:
        os.unlink(sidecar)
    except FileNotFoundError:
        pass

    # Then partial
    partial = mission_dir / PARTIAL_MARKDOWN_NAME
    try:
        os.unlink(partial)
    except FileNotFoundError:
        pass
