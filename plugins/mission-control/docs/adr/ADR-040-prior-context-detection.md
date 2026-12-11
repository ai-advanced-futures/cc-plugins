# ADR-040: 4-Signal Prior-Context Detection for Classification/Assessment DPOs

**Superseded in part by:** ADR-072. The lifecycle agent is deleted; the session starts every agent. This record stays as written.
**Status:** Accepted
**Date:** 2026-04-30

## Context

Classification DPOs (assessing existing repos, making REUSE/REFACTOR/REWRITE decisions)
were making preliminary judgments before pulling prior mission ADRs, producing incorrect
classifications that required manual correction and rework. The standard brainstorm
gate didn't fire because risk_score for these DPOs is often low — the work itself is
not risky, but its correctness depends entirely on prior context that isn't loaded.

## Decision

Introduce a 4-signal detection function `detect_prior_context_required()` in
`risk_policy.py`. When triggered, set `prior_context_required=True` in the risk_policy
dict and force `run_brainstorm=True` in `QualityGatePlan.plan()` (trigger T6).

Signals:
- **Signal 1**: Assessment verbs in pathway/outcome/description text (`assess`, `classify`,
  `evaluate`, `audit`, etc.) plus a strong-disposition subset (`retire`, `reuse`, `rewrite`,
  `migrate`, etc.) that triggers alone.
- **Signal 2**: Assessment noun phrases in the same text (`architecture decision`, `ADR`,
  `classification matrix`, etc.).
- **Signal 3**: Prior-mission or ADR paths in `required_inputs`
  (`.mission-NNN/`, `ADR`, `docs/adr/`).
- **Signal 4a**: Outcome deliverable type phrases in outcome/pathway text
  (`classification`, `decision`, `assessment`, `recommendation`, `migration`, etc.).
- **Signal 4b**: `dpo_type` in `{"design", "architecture", "strategy"}`.

Combination rules (any one triggers):
- Signal 1 + Signal 4 (4a or 4b)
- Signal 3 alone
- Signal 1 + Signal 2
- Strong-disposition Signal 1 alone
- Signal 4b alone (dpo_type field is authoritative)
- Two or more signals from any combination

Pure-implementation suppression (`build`, `implement`, `create`, etc.) without Signal 1,
Signal 3, or Signal 4b prevents false positives.

The brainstorm-agent's Step 0 is self-contained: the agent calls
`detect_prior_context_required()` directly via an inline Bash Python command rather
than reading from `dispatch_context.risk_policy` (option (b) — avoids invasive
orchestrator wiring).

## Future Work

For DPOs that do not trigger brainstorm-agent (e.g., `direct` mode), the prior-context
scan does not fire in this implementation. A future task should wire
`prior_context_required` detection into `dpo-lifecycle-agent`'s pre-dispatch check for
non-brainstorm DPOs.

## Consequences

- Classification DPOs always get a prior-context scan pass, even at low risk_score.
- Pure implementation DPOs are not affected (suppression rule).
- `compute_risk_policy()` now returns 6 keys (adds `prior_context_required` and
  `prior_context_entities`). All callers that assert exact dict equality must be updated.
- Entity extraction near signal verbs harvests both capitalized and lowercase
  multi-segment identifiers (e.g., `heddle`, `agentic-sdlc`) for downstream prior-mission
  search; a stopword filter excludes the signal verb itself.
