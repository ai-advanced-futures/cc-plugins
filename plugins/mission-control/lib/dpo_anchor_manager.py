# plugins/mission-control/lib/dpo_anchor_manager.py
"""DPO Anchor Manager for mission-control.

Writes and reads immutable per-DPO anchors to dpo-anchors.yaml.
Anchors freeze the objective and plugin at DPO dispatch time.
Once written, an anchor is never updated — it is the audit record.

Drift detection compares current scope keywords against the frozen
objective using keyword overlap. Severity tiers:
  NONE — no drift detected (or no anchor baseline)
  WARN — 20-40% of frozen keywords absent, or scope-change language
  HALT — >40% of frozen keywords absent
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Optional

import yaml


class DriftSeverity(str, Enum):
    NONE = "NONE"
    WARN = "WARN"
    HALT = "HALT"


@dataclass
class DPOAnchor:
    dpo_id: str
    objective: str
    plugin: str
    written_at: str  # ISO 8601


@dataclass
class DriftSignal:
    severity: DriftSeverity
    signals: list[str] = field(default_factory=list)
    dpo_id: str = ""


def write_anchor(anchor: DPOAnchor, anchors_path: Path) -> None:
    """Append anchor to dpo-anchors.yaml.

    Raises ValueError if dpo_id already anchored. Anchors are immutable —
    written once per DPO at dispatch time and never updated.
    Creates the file if it does not exist.
    """
    existing = _load_all(anchors_path)
    if any(a["dpo_id"] == anchor.dpo_id for a in existing):
        raise ValueError(
            f"DPO '{anchor.dpo_id}' is already anchored in {anchors_path}. "
            "Anchors are immutable — write once per DPO."
        )
    existing.append(
        {
            "dpo_id": anchor.dpo_id,
            "objective": anchor.objective,
            "plugin": anchor.plugin,
            "written_at": anchor.written_at,
        }
    )
    anchors_path.write_text(
        yaml.dump({"anchors": existing}, default_flow_style=False, allow_unicode=True)
    )


def read_anchor(dpo_id: str, anchors_path: Path) -> Optional[DPOAnchor]:
    """Return DPOAnchor for dpo_id, or None if not found."""
    for entry in _load_all(anchors_path):
        if entry["dpo_id"] == dpo_id:
            return DPOAnchor(**entry)
    return None


def compute_drift_signals(
    dpo_id: str,
    current_scope_keywords: list[str],
    anchors_path: Path,
) -> DriftSignal:
    """Compute drift severity by comparing current keywords against frozen objective.

    Returns DriftSignal(severity=DriftSeverity.NONE) if anchor not found (no baseline).

    Severity tiers:
      HALT — >40% of frozen objective keywords absent from current scope
      WARN — 20-40% of frozen keywords absent, OR scope-change language detected
      NONE — overlap is sufficient, no scope-change language

    Intentionally favors false positives: a spurious WARN is cheaper than a
    missed scope change. Users can dismiss a WARN; a HALT requires explicit action.
    """
    anchor = read_anchor(dpo_id, anchors_path)
    if anchor is None:
        return DriftSignal(severity=DriftSeverity.NONE, dpo_id=dpo_id)

    frozen_kws = _extract_keywords(anchor.objective)
    if not frozen_kws:
        return DriftSignal(severity=DriftSeverity.NONE, dpo_id=dpo_id)

    current_set = {k.lower() for k in current_scope_keywords}
    frozen_set = {k.lower() for k in frozen_kws}

    absent = frozen_set - current_set
    absent_ratio = len(absent) / len(frozen_set)

    if absent_ratio > 0.2:
        signals = [f"{len(absent)}/{len(frozen_set)} frozen keywords absent: {sorted(absent)}"]
        severity = DriftSeverity.HALT if absent_ratio > 0.4 else DriftSeverity.WARN
        return DriftSignal(severity=severity, signals=signals, dpo_id=dpo_id)

    # Check for scope-change language in current keywords
    scope_change_words = {"actually", "instead", "pivot", "scratch", "change", "different"}
    found = current_set & scope_change_words
    if found:
        return DriftSignal(
            severity=DriftSeverity.WARN,
            signals=[f"Scope-change language detected: {sorted(found)}"],
            dpo_id=dpo_id,
        )

    return DriftSignal(severity=DriftSeverity.NONE, dpo_id=dpo_id)


_STOPWORDS = {
    "with", "from", "that", "this", "have", "will", "been", "into", "each",
    "also", "more", "than", "then", "when", "where", "what", "which",
}


def _extract_keywords(text: str) -> list[str]:
    """Extract meaningful words (≥4 chars, not stopwords) from text."""
    words = re.findall(r"\b[a-zA-Z]{4,}\b", text)
    return [w.lower() for w in words if w.lower() not in _STOPWORDS]


def _load_all(anchors_path: Path) -> list[dict]:
    """Load all anchors from dpo-anchors.yaml. Returns [] if file absent or empty."""
    try:
        with open(anchors_path) as f:
            data = yaml.safe_load(f)
    except FileNotFoundError:
        return []
    if not data or "anchors" not in data:
        return []
    return data["anchors"]
