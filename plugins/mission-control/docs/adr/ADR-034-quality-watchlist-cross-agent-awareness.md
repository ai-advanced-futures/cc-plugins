# ADR-034: Quality Watchlist — Cross-Agent Epistemic Awareness Store

**Status:** Accepted
**Date:** 2026-04-27
**Authors:** LFA Engineering
**Context:** mission-control plugin — Design Handoff Optimizations (Gap 4)

---

## Context

Epistemic quality risks (anchoring bias, single-pass design, insufficient challenge) arise across
the mission lifecycle and are invisible to agents operating in later phases. No cross-phase
awareness store existed to accumulate these signals. Without it, second-pass opportunities
detected at planning time are silently dropped by the time synthesis runs.

The existing mission-control pattern (execution-state.yaml, COMPACT SNAPSHOT, plan-audit.yaml)
solves cross-phase awareness for other concerns via a shared file. This ADR applies the same
pattern to second-pass quality control.

---

## Decision

Introduce `{mission_dir}/quality-watchlist.yaml` as a persistent, mission-spanning file that
accumulates second-pass quality signals. Each contributing agent has explicit read/write
obligations in its prompt.

**File path:** `{mission_dir}/quality-watchlist.yaml` (canonical per ADR-008 update)

**Schema:**
```yaml
generated_by: mission-control
mission_id: <mission_id>
entries:
  - dpo_index: 2
    label: "DPO 2 — UX Concept Design"
    detected_by: plan-auditor        # discoverer | planner | plan-auditor | mission-adapter
    detected_at: planning            # discovery | planning | post_dpo_N
    signals:
      dpo_type: design
      prior_attempt_detected: true
      spec_quality: low
    second_pass_score: 0.80
    status: pending                  # pending | actioned | dismissed
    actioned_by: ~
    recommendation: "Archive prior concept, re-run from clean slate, compare and integrate"
```

**Agent obligations:**

| Agent | Read | Write |
|-------|------|-------|
| discoverer | — | Phase 0.5: write entries for design/arch/strategy DPOs with score ≥ 0.65 when prior attempts detected |
| planner | E7: read pending entries, auto-inject for score ≥ 0.85 | E7: write entries for unrecorded DPOs ≥ 0.65; mark actioned entries |
| plan-auditor | — | Check 8: write new entries for unrecorded candidates ≥ 0.65 |
| mission-adapter | Read pending entries, add advisory recommendations | Write entries when completed DPO shows poor quality signals |
| synthesizer | Step 1: read all entries | — |

**Absence handling:** Absent file = no entries. All readers treat absence as "nothing to act on,
proceed." Never fatal.

---

## Alternatives Rejected

- **New dedicated monitoring agent** — requires its own context, dispatch, and coordination
  overhead. A shared file costs zero dispatch tokens and is already the established pattern.
- **Gate-protocol.yaml enforcement** — gate system resolves capabilities at planning time;
  watchlist needs to grow during execution. Wrong abstraction.
- **Model-memory only** — agents are ephemeral; quality signals detected in one phase are
  invisible to agents in later phases without a file.

---

## Consequences

- New canonical file path in `.mission-NNN/` — registered in ADR-008.
- All readers must treat absent file as "no entries" (never fatal).
- `second_pass_scorer.py` exit code must always be 0 (advisory-only pattern).
- Cross-reference: ADR-035 (scoring model), ADR-037 (comparison-integration).
