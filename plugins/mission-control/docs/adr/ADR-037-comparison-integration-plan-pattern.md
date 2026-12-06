# ADR-037: Comparison-Integration Plan Pattern Enforcement

**Status:** Accepted
**Date:** 2026-04-27
**Authors:** LFA Engineering
**Context:** mission-control plugin — Design Handoff Optimizations (Gap 1)

---

## Context

When a mission plan included a step to compare a new concept against prior work, no structural
rule required a follow-up integration step. Comparison findings were never merged into the
primary output document — "analysis without synthesis." This creates floating comparison
artifacts that add complexity without delivering value.

---

## Decision

Enforce the comparison→integration pairing requirement via:
1. **Prose rule** in `planner.md` E6 — model-time awareness during plan generation
2. **Python validator** `plan_pattern_validator.py` called from `plan-auditor.md` Check 7

Both layers are advisory only. The validator always exits 0 and never blocks execution.

**Comparison signal keywords:**
`compare, comparison, diff against, vs attempt, vs prior, carry-forward,
archive-before-reading, against archived, check against prior`

**Integration signal keywords:**
`integrate, merge carry-forward, incorporate, apply carry-forward, update primary,
close the loop, single source of truth, fold into`

A violation occurs when a step matches a comparison signal but no downstream step
(in same DPO or later DPOs) matches an integration signal.

---

## Alternatives Rejected

- **Gate-protocol.yaml enforcement** — gates check capability availability, not plan structural
  patterns. Wrong layer.
- **Prose-only rule in planner.md** — model attention fluctuates; a floating comparison
  artifact could slip through even with a prose rule. Python validator provides
  non-forgettable enforcement.
- **Blocking violation** — not every comparison step needs an integration step (e.g., a diff
  report produced for human review). Blocking creates false positives on valid plans.

---

## Consequences

- `plan_pattern_validator.py` exit code always 0.
- plan-auditor Check 7 follows the same advisory pattern as Check 6 (TDD).
- `comparison_integration_violations` added to `plan-audit.yaml` top-level fields.
- Cross-reference: ADR-035 (second-pass standard step sequence includes a required
  comparison-integration step).
