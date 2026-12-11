# ADR-031: PreCompact Hook — Mission State Preservation (v3.15.0)

**Superseded in part by:** ADR-072. The lifecycle agent is deleted; the session starts every agent. This record stays as written.
**Status:** Accepted
**Date:** 2026-04-22
**Deciders:** Luis F. Amadeo
**Plugin:** mission-control
**Version:** 3.15.0
**Spec:** `docs/superpowers/specs/2026-04-22-mc-precompact-hook-design.md`
**Related:** ADR-021, ADR-026, ADR-030

## Context

Claude Code's context compaction discards conversation history beyond the rolling window.
After compaction, Claude has no intrinsic knowledge of the active mission goal, current DPO,
or progress — causing agents to misidentify state, re-read files unnecessarily, or restart
work. ADR-030 explicitly deferred this to v3.15.

Mission-control already has three on-disk recovery sources (`execution-state.yaml`,
`CHECKPOINT.yaml`, `MISSION-LEDGER.md`) that survive compaction. What does not survive is
Claude's in-context knowledge of them. The `SessionStart` hook re-injects state on session
restart, but not on mid-session compaction.

## Decision

Add a `PreCompact` hook handler that:

1. **Injects `additionalContext`** into the compacted context summary — a structured
   `COMPACT SNAPSHOT` block giving Claude the mission goal, status, DPO position, and
   resume instructions immediately after compaction.

2. **Writes `.pre-compact-snapshot.yaml`** to the active mission directory as a
   belt-and-suspenders disk record of when compaction occurred and what the mission state
   was at that moment.

3. **Is a no-op** for terminal missions (`completed`, `aborted`) and non-mission sessions
   — zero overhead on the common case.

## Key Invariants

- **Never blocks compaction:** handler always exits 0, regardless of errors.
- **Write failure is non-fatal:** snapshot write failures are logged to stderr; context
  injection proceeds regardless.
- **Non-terminal statuses align with schema:** `executing_dpo`, `paused_checkpoint`,
  `awaiting_checkpoint_review` — the three resumable statuses in
  `schemas/execution-state.schema.yaml`. Defined by exhaustive case statement in the bash
  handler; `NON_TERMINAL_STATUSES` frozenset in Python (not a string-contains check).
  `planning` and `plan_validating` are not valid schema statuses and are not handled.
- **Inspect path derived from filesystem, not plan_id:** `additionalContext` uses
  `Path(execution_state_path).parent.name` for the inspect line, not `plan_id`. These are
  different values — `plan_id` is a free-form identifier; the mission directory name is
  always `.mission-NNN`.
- **Goal summarized, not truncated:** `_summarize_goal()` uses sentence-boundary extraction
  to fit the goal into ≤500 chars while preserving semantic content.
- **Mission selection uses iterate-and-check:** the handler loops `ls -dt .mission-[0-9]*/`
  and breaks on the first non-terminal mission. `head -1` (mtime-first assumption) is
  explicitly avoided.
- **No `shopt -s nullglob` on outer loop:** nullglob affects bash glob expansion — when used
  before `ls -dt ...glob...`, an unmatched glob expands to nothing, causing ls to list CWD
  itself and producing false positives. The `2>/dev/null` suppression is sufficient.

## Consequences

**Positive:**
- Long missions survive context compaction without agent disorientation.
- `.pre-compact-snapshot.yaml` provides a new recovery signal for v3.16
  session-start integration (see §9.1 of the spec).
- Zero impact on non-mission sessions.

**Negative:**
- Adds one Python subprocess call on every compaction (lightweight — YAML read only).
- `.pre-compact-snapshot.yaml` accumulates in `.mission-NNN/` directories (small, benign).

## Deferred

- Session-start 4-source recovery (reading `.pre-compact-snapshot.yaml` as Recovery
  Source 4) — deferred to v3.16. Requires timestamp comparison audit and its own spec.
- Timestamp precision / Claude Code native event timestamps — tracked in spec §9.1.
- Integration test coverage for the bare-`python3` fallback branch (when both venv and `uv`
  are absent) — inherited from the stop-handler.sh pattern; known limitation.

## Amendment (2026-04-30): pending_checkpoints field

The COMPACT SNAPSHOT now includes a `⚠ UNANSWERED CHECKPOINTS` block when
`execution-state.yaml` contains a non-empty `pending_checkpoints` list.

The `pending_checkpoints` list is written by `dpo-lifecycle-agent` via
`lifecycle_router.py record-pending-checkpoint` before every `raise_checkpoint` or
`dispatch_decision_agent` action, and cleared via `clear-pending-checkpoint` after
the checkpoint is answered. This makes `execution-state.yaml` the single authoritative
source for open checkpoints, ensuring the post-compact resumed context cannot silently
skip a pending checkpoint.

The `.pre-compact-snapshot.yaml` also includes `pending_checkpoints` for `mission-control:resume`.
See ADR-039 for the full decision record.
