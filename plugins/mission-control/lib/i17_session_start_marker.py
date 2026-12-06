# plugins/mission-control/lib/i17_session_start_marker.py
"""SessionStart marker-writer for I-17 write-tracker (spec A-7).

Creates {mission_dir}/.mission-control/hook-registration-marker as a sentinel
whose filesystem mtime IS the v3.25.0 hook-registration timestamp. The
Error-handling case (c) discriminator reads this mtime to decide whether
absent JSONL logs are expected-because-pre-upgrade vs unexpectedly-missing.

The marker's optional JSON body is FOR HUMAN DIAGNOSTICS ONLY and is NEVER
parsed by any code path (spec Components table marker row).

Idempotent: re-invocation on an existing marker is a no-op that preserves
the original mtime (load-bearing for case-(c) discriminator semantics).
"""
from __future__ import annotations

import json
import logging
import re
from pathlib import Path

from time_utils import utc_now_iso

logger = logging.getLogger(__name__)


def ensure_marker_for_project(*, claude_project_dir: str) -> str | None:
    """Resolve the active mission_dir from CLAUDE_PROJECT_DIR and ensure the
    marker file exists.

    Returns the marker path on success (created OR pre-existing), or None if:
      - no .mission-NNN/ directory was found under claude_project_dir, OR
      - marker creation failed with a non-FileExistsError OSError
        (PermissionError, ENOSPC, EROFS, NFS race fallback). Callers depend
        on the None return to distinguish "marker exists" from "creation
        failed" — this is load-bearing for v3.25.1 case-(c) discriminator
        semantics (mtime semantics depend on the marker actually existing).

    Resolution rule (spec line 55): glob `{claude_project_dir}/.mission-<digits>`,
    pick the most-recent directory by mtime.
    """
    project_root = Path(claude_project_dir)
    if not project_root.is_dir():
        return None

    mission_candidates = [
        p for p in project_root.iterdir()
        if p.is_dir() and re.fullmatch(r"\.mission-\d+", p.name)
    ]
    if not mission_candidates:
        return None

    mission_dir = max(mission_candidates, key=lambda p: p.stat().st_mtime)

    # R1C T2-3 fix: atomic O_CREAT|O_EXCL via `open(marker, 'x')` closes the
    # TOCTOU race in the previous check-then-act pattern. Two concurrent
    # sessions could both pass the `.exists()` check and both call
    # `write_text(...)`, clobbering the original mtime that case-(c)
    # discriminator semantics depend on. With 'x' mode, only the FIRST writer
    # succeeds; subsequent writers raise FileExistsError and we no-op
    # (preserving the original mtime per spec line 55).
    #
    # R2A T2 + R2C T2-2 fix: wrap mkdir + open in `except OSError` (broader
    # than FileExistsError) so PermissionError / ENOSPC / EROFS / NFS race
    # fallback log+return-None instead of either raising up or silently
    # masking failure as success. The previous code returned str(marker)
    # unconditionally on the fall-through path — even when no file got
    # written — making callers unable to distinguish "marker exists" from
    # "I failed to create it".
    try:
        marker_dir = mission_dir / ".mission-control"
        marker_dir.mkdir(parents=True, exist_ok=True)
        marker = marker_dir / "hook-registration-marker"
        try:
            with open(str(marker), "x", encoding="utf-8") as f:
                f.write(json.dumps({
                    "registered_at": utc_now_iso(),
                }) + "\n")
        except FileExistsError:
            # Another session won the race — preserve original mtime per spec.
            pass
    except OSError as e:
        logger.warning(
            "i17 marker creation failed for mission %s: %s — v3.25.1 case-(c) "
            "discriminator will see absent marker until this is resolved",
            mission_dir, e,
        )
        return None
    return str(marker)
