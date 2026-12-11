# ADR-039: Pending Checkpoints Post-Compaction Recovery

**Superseded in part by:** ADR-072. The lifecycle agent is deleted; `dpo_step.py` asks each open checkpoint through the session. This record stays as written.
**Status:** Accepted
**Date:** 2026-04-30

## Context

When a context compaction occurred mid-checkpoint, the resumed context had no signal
that a checkpoint had been raised but not answered. The `dpo-lifecycle-agent` would
silently advance past the stage, skipping the checkpoint entirely. Observed in a live
mission session — the user lost the open `validate` checkpoint and the DPO was marked
PROCEED without the planned PARTIAL remediation step.

## Decision

Introduce a `pending_checkpoints` list in `execution-state.yaml`. The `dpo-lifecycle-agent`
writes a checkpoint entry via `lifecycle_router.py record-pending-checkpoint` before every
`raise_checkpoint` or `dispatch_decision_agent` call, and clears it via
`clear-pending-checkpoint` after the response is received.

The PreCompact hook (`hook_pre_compact.py`) injects a `⚠ UNANSWERED CHECKPOINTS` WARNING
block into the COMPACT SNAPSHOT when `pending_checkpoints` is non-empty. The
`.pre-compact-snapshot.yaml` also includes `pending_checkpoints` for `mission-control:resume`.
The `skills/execute/SKILL.md` pre-advancement guard reads `pending_checkpoints` and surfaces
any open entries before dispatching the next DPO.

## Consequences

- Checkpoints are durable across compaction events.
- The `execution-state.yaml` is the single authoritative source for open checkpoints.
- No checkpoint can be silently skipped: the WARNING block and pre-advancement guard
  both prevent advancement with an unanswered checkpoint.
- New mission-wide YAML field requires a `schema_version` bump (3.19.0).
