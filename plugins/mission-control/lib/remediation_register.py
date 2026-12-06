# plugins/mission-control/lib/remediation_register.py
"""Per-DPO cumulative register of binding remediations (F1 / spec §5.11.1).

Artifact: .mission-NNN/dpo-N/ACCUMULATED-REMEDIATIONS.jsonl
Append-only. Supersession appends a new record; prior records remain on disk
for auditability but are filtered out of the active set by read_register().

Rule IDs have format R-<source_pass>-<ordinal> (e.g., R-2-03).
Ordinal resets per source_pass.
"""
from __future__ import annotations

import json
from pathlib import Path

from dpo_path_resolver import resolve_dpo_dir
from time_utils import utc_now_iso

_REGISTER_FILENAME = "ACCUMULATED-REMEDIATIONS.jsonl"


def _register_path(mission_dir: Path, dpo_id: int) -> Path:
    """Return the path to the per-DPO remediation register file.

    Uses resolve_dpo_dir (ADR-045 I-6) so the register lands in the canonical
    slug-suffixed directory (e.g., dpo-3-foo/) rather than a bare dpo-3/ path.
    Raises DPONotFoundError if no matching dpo-N(-slug)?/ folder exists.
    """
    return resolve_dpo_dir(mission_dir, dpo_id) / _REGISTER_FILENAME


def _iter_all_records(path: Path):
    if not path.exists():
        return []
    lines = path.read_text().splitlines()
    out = []
    for line in lines:
        line = line.strip()
        if not line:
            continue
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            # Skip corrupt line; do not fail the read.
            continue
    return out


def _effective_status(records: list[dict]) -> dict[str, str]:
    """Replay records to compute each rule's effective status.

    A later record with status=superseded for a given rule_id supersedes the
    earlier active record. Every rule_id's latest record wins.
    """
    status_by_rule: dict[str, str] = {}
    for rec in records:
        rid = rec.get("rule_id")
        if not rid:
            continue
        status_by_rule[rid] = rec.get("status", "active")
    return status_by_rule


def read_register(mission_dir: Path, dpo_id: int) -> list[dict]:
    """Read active (non-superseded) rules for the DPO.

    Returns the original rule record for every rule_id whose effective
    status is 'active'. Supersession records themselves are not returned.
    """
    path = _register_path(mission_dir, dpo_id)
    records = _iter_all_records(path)
    status = _effective_status(records)
    # First occurrence of each rule_id holds the canonical rule body.
    seen: dict[str, dict] = {}
    for rec in records:
        rid = rec.get("rule_id")
        if not rid or rid in seen:
            continue
        # Only keep rule-body records (not supersession markers).
        if rec.get("supersedes") is not None:
            continue
        seen[rid] = rec
    active = []
    for rid, rec in seen.items():
        if status.get(rid, "active") == "active":
            rec_out = dict(rec)
            rec_out["status"] = "active"
            active.append(rec_out)
    return active


def _next_rule_id(records: list[dict], source_pass: int) -> str:
    used_ordinals = []
    prefix = f"R-{source_pass}-"
    for rec in records:
        rid = rec.get("rule_id", "")
        if rid.startswith(prefix):
            tail = rid[len(prefix):]
            try:
                used_ordinals.append(int(tail))
            except ValueError:
                continue
    next_ord = (max(used_ordinals) + 1) if used_ordinals else 1
    return f"R-{source_pass}-{next_ord:02d}"


def append_rule(mission_dir: Path, dpo_id: int, rule: dict) -> str:
    """Append a new rule record; return the assigned rule_id.

    Enforces rule_id format R-<source_pass>-<ordinal>.
    """
    if "source_pass" not in rule:
        raise ValueError("rule must include source_pass")
    path = _register_path(mission_dir, dpo_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    records = _iter_all_records(path)
    rule_id = _next_rule_id(records, rule["source_pass"])
    out = dict(rule)
    out["rule_id"] = rule_id
    out.setdefault("status", "active")
    out.setdefault("at", utc_now_iso())
    with open(path, "a") as f:
        f.write(json.dumps(out, separators=(",", ":")) + "\n")
    return rule_id


def is_duplicate(existing: list[dict], candidate: dict) -> bool:
    """Return True if an ACTIVE rule in `existing` matches candidate's
    (target_artifact, verification.type, verification.pattern|field+value).

    Superseded rules are ignored (per F1 dedup protocol).
    """
    c_target = candidate.get("target_artifact")
    c_v = candidate.get("verification", {}) or {}
    c_type = c_v.get("type")
    c_pat = c_v.get("pattern")
    c_field = c_v.get("field")
    c_value = c_v.get("value")
    for rec in existing:
        if rec.get("status", "active") != "active":
            continue
        if rec.get("target_artifact") != c_target:
            continue
        rv = rec.get("verification", {}) or {}
        if rv.get("type") != c_type:
            continue
        if c_type in ("artifact_contains", "artifact_not_contains"):
            if rv.get("pattern") == c_pat:
                return True
        elif c_type == "field_equals":
            if rv.get("field") == c_field and rv.get("value") == c_value:
                return True
        elif c_type == "diff_applied":
            if rv.get("diff_hash") == (c_v.get("diff_hash")):
                return True
    return False


def mark_superseded(mission_dir: Path, dpo_id: int, rule_id: str,
                    superseded_by: str, rationale: str) -> None:
    """Append a supersession record flipping `rule_id` to status=superseded.

    Append-only invariant preserved: the original record stays in the file;
    a new record announces the status flip with a rationale.
    """
    if not rationale:
        raise ValueError("supersession requires a rationale")
    path = _register_path(mission_dir, dpo_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "rule_id": rule_id,
        "status": "superseded",
        "supersedes": [],  # this record is NOT itself superseding; it announces the flip
        "superseded_by": superseded_by,
        "rationale": rationale,
        "at": utc_now_iso(),
    }
    with open(path, "a") as f:
        f.write(json.dumps(record, separators=(",", ":")) + "\n")
