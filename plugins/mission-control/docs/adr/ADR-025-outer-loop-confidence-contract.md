# ADR-025: Outer-Loop Confidence Contract

**Superseded in part by:** ADR-072, for the rule that the worker picks the tool: the `kind` of each route picks it now. The confidence contract stands. This record stays as written.
**Status:** Accepted
**Date:** 2026-04-15
**Version:** v3.12.0

## Context

`confidence_scorer.from_stage_signals()` aggregates `stage_confidence` from simulate/execute/validate stage-signal files and decides PROCEED / GAP_FILL / FULL_REPLAN / ABORT for the outer loop. Before v3.12.0 no agent wrote `stage_confidence`, and eval-agent did not write `overall_pass` or `critical_failures` to the validate stage-signal. As a result, the weighted score permanently landed at 0.5 (GAP_FILL) and the ABORT branch was unreachable.

## Decision

Adopt a hybrid determinism+probabilism contract with three producers:

1. **Simulate (sim-agent):** `stage_confidence = simulation_confidence` (deterministic copy of existing heuristic). `decision` derived from a pinned mapping on `proceed_recommendation` + `simulation_confidence`.
2. **Execute (dpo-dispatcher):** `stage_confidence` computed deterministically from sub-action decisions via `(proceed*1 + partial*0.5 + reject*0) / N`, excluding shadow-agent from N. Plugin handoff vocabulary narrowed to `{PROCEED, PAUSE, REJECT}`; unknown/missing → REJECT.
3. **Validate (eval-agent + `lib/dod_severity.py`):** `stage_confidence` = eval-agent's LLM `confidence`. `overall_pass` and `critical_failures` computed by the helper, which merges eval-agent's intermediate signal with a deterministic critical-DoD severity override. The helper is the sole writer of validate `stage-signal.json`.

DoD criteria may carry an optional `severity: normal | critical` field. Only `critical` failures participate in the deterministic override.

## Consequences

- All four OuterLoopDecision paths are now reachable and unit-testable.
- ABORT can be triggered either by LLM judgment (`overall_pass=false`) or by the deterministic critical-DoD floor.
- `lib/confidence_scorer.py` requires no code change — consumer contract preserved.
- All new schema fields are optional; existing stage-signal files remain valid.
- eval-agent cannot bypass the deterministic override because it does not write `stage-signal.json` directly.

## References

- Design spec: `docs/specs/2026-04-15-outer-loop-confidence-design.md`
- Implementation plan: `docs/plans/2026-04-15-outer-loop-confidence-plan.md`
- Related: ADR-023 (universal 10-stage lifecycle), ADR-024 (six-layer feature absorption — DoD write path in §on-stage/spec)
- Semantic-review Tier 1 findings: T1-1, T1-2
