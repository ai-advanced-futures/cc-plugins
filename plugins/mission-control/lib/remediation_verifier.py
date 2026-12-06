"""Verify devils-advocate remediations were applied (ADR-027).

Accepts two equivalent input shapes:

- Current-pass shape (from devils-advocate output):
    {"finding_id": "F1", "target_artifact": "...", "verification": {...}}

- Accumulated-register shape (from remediation_register.read_register + caller patch):
    {"finding_id": "R-1-01", "rule_id": "R-1-01", "target_artifact": "...", "verification": {...}}

In both cases the identifier is resolved via ``entry.get("finding_id") or entry.get("rule_id")``.
Superseded rules are already filtered by read_register() before this function is called.
"""
from __future__ import annotations

import json
import re
from pathlib import Path


def verify_remediations(remediation_plan: list[dict]) -> dict:
    """Check each remediation's verification assertion against its target artifact.

    Accepts both current-pass records (``finding_id`` key) and accumulated-register
    records (``rule_id`` key). The identifier falls back from ``finding_id`` to
    ``rule_id`` so callers can pass read_register() output directly (after injecting
    ``finding_id`` or alongside it).

    Returns: {"all_verified": bool, "failures": [finding_id, ...], "detail": [...]}
    """
    failures = []
    detail = []

    for entry in remediation_plan:
        fid = entry.get("finding_id") or entry.get("rule_id")
        target = Path(entry.get("target_artifact", ""))
        v = entry.get("verification", {})
        vtype = v.get("type")

        if not target.exists():
            failures.append(fid)
            detail.append({"finding_id": fid, "ok": False, "reason": "target missing"})
            continue

        try:
            content = target.read_text()
        except Exception as e:
            failures.append(fid)
            detail.append({"finding_id": fid, "ok": False, "reason": f"read error: {e}"})
            continue

        ok = False
        reason = ""
        if vtype == "artifact_contains":
            pat = v.get("pattern", "")
            ok = bool(re.search(pat, content)) if pat else False
            reason = "pattern not found" if not ok else ""
        elif vtype == "artifact_not_contains":
            pat = v.get("pattern", "")
            ok = not bool(re.search(pat, content)) if pat else True
            reason = "forbidden pattern present" if not ok else ""
        elif vtype == "field_equals":
            try:
                data = json.loads(content)
                path = v.get("field", "").split(".")
                actual = data
                for k in path:
                    actual = actual[k]
                ok = actual == v.get("value")
                reason = f"expected {v.get('value')!r}, got {actual!r}" if not ok else ""
            except (json.JSONDecodeError, KeyError, TypeError) as e:
                ok = False
                reason = f"field lookup failed: {e}"
        elif vtype == "diff_applied":
            ok = bool(content)
            reason = "empty artifact" if not ok else ""
        else:
            ok = False
            reason = f"unknown verification type: {vtype}"

        if not ok:
            failures.append(fid)
        detail.append({"finding_id": fid, "ok": ok, "reason": reason})

    return {"all_verified": not failures, "failures": failures, "detail": detail}


# ---------------------------------------------------------------------------
# Plugin skill invocation verifier (ADR-027 extension, I-P1)
# ---------------------------------------------------------------------------

# Priority tiers:
#   1 — critical  : must be invoked or explicitly skipped → failure if missing
#   2 — specialized : must be invoked or explicitly skipped → failure if missing
#   3 — tool      : should be invoked → warning if missing, not failure
#   4 — optional  : may be omitted without comment → no warning
#   5 — legacy    : ignored / auto-converted → warning if missing (not failure)

_CRITICAL_PRIORITIES = {1, 2}   # fail if missing and not in skip list
_WARNING_PRIORITIES = {3, 5}    # warn if missing, but still pass


def verify_plugin_skill_invocations(
    descriptor: dict,
    execution: dict,
) -> dict:
    """Tiered I-P1 verification of plugin skill invocations.

    Args:
        descriptor: DPO descriptor with ``plugin_skills_to_invoke`` and
            ``plugin_skills_to_skip`` lists.
        execution: Execution record with ``invoked_skills`` list and optional
            ``auto_converted`` mapping (original → converted skill name).

    Returns:
        ``{"outcome": "pass"|"fail", "failures": [...], "warnings": [...]}``
    """
    invoke_entries: list[dict] = descriptor.get("plugin_skills_to_invoke", [])
    skip_entries: list[dict] = descriptor.get("plugin_skills_to_skip", [])
    invoked: set[str] = set(execution.get("invoked_skills", []))
    auto_converted: dict[str, str] = execution.get("auto_converted", {})

    # Build skip set from explicit skip list
    skip_set: set[str] = {e["skill"] for e in skip_entries}

    failures: list[str] = []
    warnings: list[str] = []

    for entry in invoke_entries:
        skill: str = entry["skill"]
        priority: int = entry.get("priority", 3)

        # Determine if the skill was satisfied
        directly_invoked = skill in invoked
        auto_conv_invoked = skill in auto_converted and auto_converted[skill] in invoked
        explicitly_skipped = skill in skip_set

        if directly_invoked:
            # Happy path — nothing to report
            continue

        if auto_conv_invoked:
            # Auto-converted: warn regardless of priority (telemetry)
            warnings.append(
                f"{skill}: auto-converted to {auto_converted[skill]}"
            )
            continue

        if explicitly_skipped:
            # Explicit skip overrides all priority tiers
            continue

        # Skill was neither invoked nor skipped
        if priority in _CRITICAL_PRIORITIES:
            failures.append(skill)
        elif priority in _WARNING_PRIORITIES:
            warnings.append(f"{skill}: expected but not invoked (priority {priority})")
        # priority 4 — optional, no action

    outcome = "fail" if failures else "pass"
    return {"outcome": outcome, "failures": failures, "warnings": warnings}
