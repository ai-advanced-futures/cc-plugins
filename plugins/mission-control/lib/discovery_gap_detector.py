"""Discovery-without-execute gap detector per spec §5.3.

Scans .mission-NNN/ directories under a repo root for missions where discovery
has completed (discovery-*.yaml present) but the orchestrator has not engaged
(execution-state.yaml absent). Returns annotated entries for the SessionStart
hook to surface as a reminder.
"""
from __future__ import annotations

import re
import time
from pathlib import Path
from typing import Any

MISSION_RE = re.compile(r"^\.mission-\d{3}$")
DEFAULT_BUDGET_SECONDS = 5.0


def scan_for_gaps(repo_root: str, budget_seconds: float = DEFAULT_BUDGET_SECONDS) -> list[dict[str, Any]]:
    """Return list of missions with discovery complete but no execution-state.yaml.

    Per spec §5.3:
    - Each entry: {'mission_dir': '.mission-NNN', 'discovery_yaml': 'discovery-*.yaml'}
    - Short-circuits when total wall-time exceeds budget_seconds; annotates the
      LAST entry returned with `truncated: True` so the caller can surface the
      truncation signal.
    """
    root = Path(repo_root)
    if not root.exists():
        return []
    start = time.monotonic()
    out: list[dict[str, Any]] = []
    for entry in sorted(root.iterdir()):
        if not entry.is_dir() or not MISSION_RE.match(entry.name):
            continue
        if time.monotonic() - start > budget_seconds:
            if out:
                out[-1]["truncated"] = True
            return out
        discoveries = sorted(entry.glob("discovery-*.yaml"))
        if not discoveries:
            continue
        if (entry / "execution-state.yaml").exists():
            continue
        item: dict[str, Any] = {
            "mission_dir": entry.name,
            "discovery_yaml": discoveries[-1].name,
        }
        out.append(item)
    return out
