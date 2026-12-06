# ADR-046: Synthesis-Discipline Lifecycle Stage (v3.24.0)

**Status:** Accepted
**Date:** 2026-05-22
**Author:** Luis F. Amadeo
**Supersedes:** None
**Related:** ADR-044, not ported (semantic-review structural precedent), ADR-022 (Inner/outer loop), ADR-038 (Multi-agent DPO), ADR-041 (Lifecycle dispatch verified), ADR-045 (DPO canonical folder naming); ADR-007 of grounded-synthesis (mission-control integration)

> **Port note (ADR-066):** this port has no promotion step and no semantic-review stage. The stage runs consolidation and the fact-coverage audit only, after `execute`. The text below records the source design, which had three sub-disciplines and ran before the semantic-review stage.

---

## Context

The Agentic Pricing program PR #98 + sub-spec retros surfaced two distinct
quality-of-synthesis failure modes that semantic-review (v3.22.0) does NOT
catch:

1. **Fact-coverage gaps** — a DPO produces a synthesis artifact (brief, memo,
   strategy doc) whose claims are not all grounded in the declared mission
   sources. Semantic-review compares against prior closures but does NOT
   audit every claim against source documents.
2. **Canonical placement drift** — synthesis artifacts land in DPO working
   folders rather than at canonical destinations (`strategy/finance/`,
   `docs/specs/`). Without an explicit promotion step the harness ages
   out of date relative to actual outputs.

A third orthogonal need surfaced from mission retros:
3. **Consolidation** — multi-file partial drafts under a DPO folder (e.g.,
   `git-history-analysis.md` + `git-history-analysis-ari.md` +
   `git-history-analysis-crm.md`) need to be merged into a single source-of-truth
   artifact BEFORE either fact-coverage audit or promotion can run cleanly.

PR-1 (a harness plugin of the source repo, v0.3.0) and PR-2 (grounded-synthesis v0.3.0) delivered the
capability layers: a strategic-pack + promotion-map registry, and a
grounded-synthesis dispatch contract with output_dir_override. PR-3 (this PR)
consumes both via a new lifecycle stage that runs the three sub-disciplines
in sequence for synthesis-producing DPOs.

## Decision

Six linked architectural decisions, landed atomically in mission-control v3.24.0:

### 1. New `synthesis-discipline` lifecycle stage between `execute` and `semantic-review`

Mirrors ADR-044's structural pattern. A new entry in `LIFECYCLE_STAGES`, a new
`LOOP_BACK_CAPS[("synthesis-discipline", "execute")] = 2` edge sharing the
global `MAX_OUTER_ITERATIONS = 3` budget. A new agent
(`synthesis-discipline-stage-agent.md`) coordinates the 3 sub-disciplines.

### 2. Two-Classifier Model

mission-control now hosts TWO independent 5-signal classifiers:

- `substantive_creation` (v3.22.0) — gates semantic-review eligibility
- `synthesis_producing` (v3.24.0) — gates synthesis-discipline eligibility

Both classifiers can fire on the same DPO. Their gates are independent: a DPO
may run both, either, or neither stage. We deliberately did NOT merge them
into a single "quality-stage-eligibility" classifier because (a) the signals
they care about differ (substantive_creation looks at file growth + closures;
synthesis_producing looks at canonical paths + sources_required), and (b)
keeping them independent preserves per-mission opt-in granularity (a mission
can enable one auto stage without enabling the other).

### 3. Iteration-Suffixed Audit Folders

Per spec §3.6 retry-idempotency contract, synthesis-discipline writes to
`{dpo_dir}/synthesis-discipline/iter-N/` where N is the 1-based iteration
counter. Re-dispatches don't clobber prior iteration artifacts. The
dispatcher's `output_dir_override` always includes the iter-N suffix
(per ADR-045 I-7). This pattern enables post-hoc inspection of each retry's
gap-report and consolidated draft.

### 4. Cost Kill-Switch

A mission-wide counter `synthesis_discipline_dispatch_count` (incremented by
the stage agent BEFORE each grounded-synthesis Task dispatch via the state-router
CLI) is compared against `synthesis_discipline_max_total_dispatches` (default
`DEFAULT_SYNTHESIS_DISCIPLINE_MAX_TOTAL = 20`, overridable per mission via
`mission-config.yaml`). At/above cap, the stage agent emits
`decision: SKIP, reason: kill-switch` and does NOT dispatch.

Why mission-wide, not per-DPO? Runaway cost across many synthesis-producing
DPOs is the actual failure mode we're guarding against. A per-DPO cap (say
2 dispatches per DPO) would still allow 20 DPOs × 2 = 40 dispatches in a
typical multi-DPO mission. The mission-wide cap is the right unit.

### 5. Pure Routing Function

`lib/synthesis_discipline_routing.decide_synthesis_discipline_route` is a
pure Python function (no I/O, no LLM judgment) consuming the 3 sub-discipline
results + iteration count and returning a 4-value decision enum
(PROCEED/LOOP_BACK/SKIP/MISSING). The `automated_mode` kwarg (default False)
toggles interactive vs. non-interactive handling of the promotion-conflict
case — in interactive mode the routing returns LOOP_BACK so the stage agent
runs `AskUserQuestion`; in automated mode the routing PROCEEDS with a
`still_unplaced` marker.

Aligns with CLAUDE.md Layer 1 invariant: math/validation → Python scripts,
judgment/narrative → agents. The stage agent's coordination prose is the
narrative; the routing function's decision tree is the validation.

### 6. Dual-Gate Independence from ADR-044

The synthesis-discipline gate uses threshold `3.24.0` for Gate 1
(`auto_synthesis_discipline_enabled`). The semantic-review gate's threshold
**stays at `3.22.0`** for back-compat. The two gates are independent —
a v3.22.x or v3.23.x mission that opted into the semantic-review flag
continues to schedule semantic-review without any opt-in to synthesis-discipline.

## Consequences

**Positive:**
- Fact-coverage gaps now surface as `LOOP_BACK → execute` outer-loop signals
  that trigger re-dispatch with explicit gap context, just like Tier-1
  semantic-review findings do.
- Canonical placement drift is detected at stage-time and either auto-applied
  (when harness rules match) or surfaced as `still_unplaced_artifacts` in
  the mission summary for explicit user action.
- Consolidation triggers a LOOP_BACK to execute so the executor merges drafts
  before downstream audits — preventing the "20-file SoT" failure mode.

**Negative:**
- Adds 6 new gate-decision paths to the outer loop. State migration shim
  (`_migrate_state_to_3_24_0`) handles pre-3.24 state files by adding the
  synthesis-discipline key to 3 pre-existing per-stage dicts AND adding 2 new
  top-level fields.
- The semantic-review gate threshold MUST stay at `3.22.0` (not raised to
  `3.24.0`) — any raising of that threshold would break in-flight 3.22.x /
  3.23.x missions that opted into the semantic-review flag.
- Cross-plugin coupling: synthesis-discipline depends on grounded-synthesis
  (Task dispatch), pinned by the Task 23a fixture. The source also called a
  harness plugin for promotion (ADR-047, not ported).

## Alternatives Considered

- **Single combined "synthesis-quality-stage"**: rejected because consolidation
  + fact-coverage + promotion are 3 independent sub-disciplines with distinct
  failure modes. Forcing them into a single stage signal would hide which
  sub-step needs the LOOP_BACK.
- **LLM-based routing**: rejected per Layer 1 invariant — decision trees with
  finite enum outputs are math/validation, not narrative judgment.
- **Per-DPO cost cap** (instead of mission-wide kill-switch): rejected because
  the actual runaway cost failure mode is across many DPOs, not within one DPO.

## References

- ADR-044, not ported (semantic-review structural precedent)
- ADR-045 (DPO canonical folder naming — iter-N suffix convention)
- spec §3.5 (routing function contract)
- spec §3.6 (iteration-suffixed audit folders)
- spec §3.8 (B.4 heuristic placement decision)
- spec §8.5 (state migration shim — stdlib-only, no `packaging` dep)
- ADR-047, not ported (cross-plugin Bash invocation contract)
- ADR-048 (I-17 DPO-outputs declaration invariant)
