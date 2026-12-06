# ADR-054: Synthesizer-Agent Compaction Checkpoint

**Status:** Accepted
**Date:** 2026-05-31
**Authors:** mission-control v3.25.2

## Context

The synthesizer-agent runs once at end-of-mission and reads all per-DPO summaries
plus mission-level metadata. On long missions (12+ DPOs), cumulative input can
exceed the Opus context budget; a compaction event mid-synthesis discards
in-progress work with no resume path. This ADR introduces a hybrid Markdown +
JSON sidecar checkpoint that survives compaction.

## Decision

Introduce a hybrid Markdown + JSON sidecar checkpoint pattern:

1. **`mission-summary-partial.md`** — rolling Markdown append. The synthesizer
   appends a per-DPO digest section (`## DPO {idx} — {pathway-short}` plus 3-5
   distilled lines) into this file via `lib/synthesizer_checkpoint.py::record_dpo_processed`.
   Human-readable; survives compaction because it's on disk.
2. **`mission-summary-checkpoint.json`** — single-line JSON sidecar atomically
   rewritten after each partial append. Tracks `last_completed_dpo_index`,
   `completed_dpo_indices`, `schema_version`, `updated_at`.
3. **PreCompact hook integration** — `_build_synthesis_resume_hint` reads the
   sidecar and emits a ⚠-prefixed block in the additionalContext when synthesis
   is in progress.
4. **Step 4 finalization** — atomic `mission-summary.md` write via
   `atomic_write_text` BEFORE deletions; deletion order sidecar FIRST partial
   SECOND for crash-safe semantics.

Both atomic file operations use the new `lib/atomic_write.py` shared helper
(ADR-055).

## Deletion Order

Step 4 deletes intermediates in this order on SUCCESS:

1. `mission-summary-checkpoint.json` (sidecar) FIRST.
2. `mission-summary-partial.md` SECOND.

Rationale: a stale sidecar pointing at a missing partial would corrupt resume
(Step 0 would believe DPOs 0..N already processed but Step 2 would mis-index
against a vanished partial). A stale partial without sidecar is silently
overwritten on next run (per the Error-handling row "Treat as no checkpoint;
synthesizer starts fresh, overwriting partial"). The order makes a
mid-finalization crash a wasted-work case (re-digest all DPOs on next run)
rather than a silent-corruption case.

## Consequences

**Positive:**
- Long missions (12+ DPOs) survive compaction events without losing synthesis progress.
- Per-DPO loop in Step 2 keeps context bounded per iteration; total cost per resume
  scales as O(partial.md digest size + per-DPO summary file size), not O(all DPO summaries).
- Failure attribution (v3.17.0 Step 3b) preserved across resume — watchlist re-read
  from mission-level file (`quality-watchlist.yaml`), not reconstructed from partial.md.

**Negative:**
- One additional intermediate file per long mission (cleaned up on success).
- `agents/synthesizer-agent.md` is in `DISPATCH_SENSITIVE_PATHS`; the Step 0 +
  Step 2 + Step 4 changes plus the FULL NORMALIZE step renumber require the
  schema_version bump to 3.25.2.

## Out-of-Scope

**Concurrent synthesizer dispatch is NOT supported.** Synthesizer is logically
single-dispatch. The resume hint in §PreCompact hook integration assumes the
prior dispatch is complete (not running). The doc-contract test
`test_synthesizer_not_parallel_dispatched` enforces this by asserting the
orchestrator does NOT dispatch synthesizer with `run_in_background=True`.

If concurrent dispatch ever becomes a requirement (e.g., multi-mission
synthesis on the same checkpoint dir), `lib/synthesizer_checkpoint.py` would
need `fcntl.flock` on the sidecar across the read-modify-atomic_write cycle.
That work is out of scope for v3.25.2.

## Alternatives Considered

- **Pure Markdown rolling append** (no sidecar) — rejected. Hard to detect
  "where did we leave off" without scanning the Markdown; brittle to formatting
  drift.
- **Pure structured (single YAML/JSON with embedded summaries)** — rejected.
  `mission-summary.md` is what users + downstream tools consume; carrying it
  inside a YAML envelope adds packaging tax for no benefit.
- **Per-DPO file per DPO** — rejected. Cleanup complexity + directory listing
  inflation.
- **fcntl.flock on partial.md + sidecar** for concurrent-dispatch safety —
  rejected for v3.25.2 (out-of-scope per §Out-of-Scope).

## References

- ADR-046 (synthesis-discipline lifecycle stage — Step 1b coexists)
- ADR-031 (PreCompact hook mission-state injection — base for resume hint)
- ADR-015 (synthesizer-agent existence and contract)
- ADR-055 (shared atomic-write helper module — write primitive)
- v3.25.2 spec §T1, §T0
