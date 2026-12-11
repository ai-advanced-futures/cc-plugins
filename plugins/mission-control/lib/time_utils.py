"""UTC ISO-8601 timestamp helpers for mission-control.

Two helpers preserve the two wire formats currently in use across lib/:
- utc_now_iso(): bare ISO-8601 with "+00:00" offset suffix (18 modules; ~45 call sites, approximate)
- utc_now_iso_z(): strict ISO-8601 with "Z" suffix (3 modules)

21 modules total across both helpers (utc_now_iso: 18 modules; utc_now_iso_z: 3 modules).
Site counts are approximate (~) and are not a tested invariant — module counts are.

Both forms are valid ISO 8601. The split exists to preserve existing
persisted-state file formats — canonicalizing would risk breaking
consumers that parse with format-specific patterns.

Z-suffix sites (3 total):
- hook_pre_compact.py (compacted_at field)
- hook_checkpoint_writer.py (last_updated field)
- synthesizer_checkpoint.py (updated_at field)
"""
from __future__ import annotations

from datetime import datetime, timezone


def utc_now_iso() -> str:
    """Return current UTC time as ISO-8601 with `+00:00` offset suffix.

    Example: `2026-05-31T19:57:14.123456+00:00`.

    Used by: mission_state, mission_status, pre_flight,
    lifecycle_runner, lifecycle_router, agent_task_tracker, discovery_state_machine,
    i17_session_start_marker, remediation_register, routing_telemetry,
    wave_manager, progress_reporter, workflow_staging, mission_to_graph, dispatch_events,
    dpo_step, plan_revalidation, completion_artifact (18 modules; ~45 sites,
    approximate).
    """
    return datetime.now(timezone.utc).isoformat()


def utc_now_iso_z() -> str:
    """Return current UTC time as ISO-8601 with `Z` suffix (strict ISO 8601).

    Example: `2026-05-31T19:57:14.123456Z`.

    Used by 3 modules: hook_pre_compact (compacted_at field), hook_checkpoint_writer
    (last_updated field), synthesizer_checkpoint (updated_at field).
    """
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
