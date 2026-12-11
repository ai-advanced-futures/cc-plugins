# ADR-041: lifecycle_dispatch_verified Enforcement via write-heartbeat.sh

**Superseded in part by:** ADR-072. The lifecycle agent is deleted; `lifecycle_dispatch_verified` stays, and is kept across the outer-loop reset. This record stays as written.
**Status:** Accepted
**Date:** 2026-04-30

## Context

Re-entry dispatch of `dpo-lifecycle-agent` (e.g., when the user asks to redo a DPO,
or after an outer-loop reset) bypassed the Phase A mode-review checkpoint, dispatching
directly into Phase B. This allowed DPOs to execute without a fresh mode confirmation
after a reset, and silently fell out of compliance with ADR-026 (adaptive lifecycle
routing) which requires mode confirmation before every Phase B dispatch.

## Decision

Each DPO entry in `execution-state.yaml["dpos"][str(dpo_index)]` gains a
`lifecycle_dispatch_verified: bool` field with this semantics:
- **Absent or `None`** → bootstrap state, allow dispatch.
- **`True`** → Phase A complete, allow dispatch.
- **Explicitly `False`** → block dispatch (re-dispatch protocol must run first).

The orchestrator sets it to `True` via `lifecycle_router.py mark-lifecycle-dispatched`
(new subcommand) after Phase A completes and before Phase B dispatch. The `lifecycle_runner.py
reset-to-stage --clear-lifecycle-verified` flag (new) sets it to `False` cross-file
when an outer-loop reset is invoked.

The Fix 3e Python heredoc guard in `write-heartbeat.sh` is extended to check
`lifecycle_dispatch_verified` AFTER the existing `lifecycle_mode` check. If explicitly
`False`, the guard exits 2 (block). The check is additive: the existing `lifecycle_mode`
check still fires first.

The re-dispatch protocol in `agents/orchestrator.md` documents the 4-step sequence
(reset → Phase A → mark-lifecycle-dispatched → Phase B) required for any retry of
an already-dispatched DPO.

No `hooks.json` change is needed: `PreToolUse:Task` already routes to `write-heartbeat.sh`.

## Consequences

- Re-dispatches always go through Phase A (no direct execution path).
- Backward compatible: missions on schema versions < 3.19 (no `lifecycle_dispatch_verified`
  field) are not blocked — bootstrap state allows dispatch.
- All DPO dispatch enforcement remains co-located in `write-heartbeat.sh` Fix 3e
  (alongside the existing `lifecycle_mode` guard) — single point of contact for
  changes.
- Schema version bump to 3.19.0 documents the new dispatch-sensitive field.
