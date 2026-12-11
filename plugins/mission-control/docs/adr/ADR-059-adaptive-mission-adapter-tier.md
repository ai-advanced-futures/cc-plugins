# ADR-059: Adaptive Model Tier for the Mission-Adapter Dispatch

**Superseded in part by:** ADR-073. The tier stays; the actions file goes, and the judge writes one revalidation record after each wave. This record stays as written.
**Status:** Accepted
**Date:** 2026-06-06
**Plugin:** mission-control (v3.27.0)
**Related:** ADR-029 (per-DPO model tier), ADR-025/ADR-026 (routing/ratchet)

## Context

The orchestrator dispatches the `mission-adapter` agent after every DPO completes
(orchestrator.md §"After Each DPO: Mission Adaptation") on a hard-coded `opus` tier. The
mission-adapter performs goal-alignment reasoning, structural-change detection, and goal
re-validation on the remaining plan. For clean low-risk DPOs the remaining plan is
overwhelmingly likely to still be aligned, so running opus there over-provisions. A v3.25.x
pipeline-review flagged this as the single un-adapted high-cost dispatch in the mission loop
and estimated a ~60–80% cost reduction on that line item if the tier scaled with the risk of
the just-completed DPO. ADR-029 (v3.13.0) already ships the reusable machinery for DPO
workers: `MODEL_TIER_STRENGTH`, `ratchet_model_tier`, and the dispatch-time `model=<tier>`
override channel (orchestrator.md F4 block).

## Decision

The orchestrator derives the mission-adapter's own dispatch tier via a new pure function
`derive_adapter_tier(dpo_model_tier, *, dpo_incomplete, gate_blocked, dpo_risk_score)` in
`lib/lifecycle_router.py`:

- `base = ratchet_model_tier(ADAPTER_TIER_FLOOR, dpo_model_tier)` where `ADAPTER_TIER_FLOOR
  = "sonnet"` — an absolute sonnet floor (a membership guard handles absent/unknown tiers,
  since `ratchet_model_tier` raises `KeyError` on a non-tier argument).
- The tier ratchets to `opus` on ANY risk signal: **R1** `dpo_incomplete` (a non-`PROCEED`
  `outer_loop_decision` OR a `PARTIAL`-verdict remediation-append — both mean the remaining
  plan changed), **R2** `gate_blocked`, **R3** `dpo_risk_score > ADAPTER_RISK_ESCALATION_THRESHOLD`
  (`0.5`, STRICT).
- All-None inputs (corrupt/unreadable state) → `opus` with `source: "fallback"`.
- **Return shape:** `derive_adapter_tier` returns a dict with five keys —
  `adapter_tier` (the resolved tier string), `base` (the sonnet-floor base before escalation),
  `escalated` (bool — whether any R1/R2/R3 signal fired), `signals` (the list of fired signal
  names), and `source` (`"derived"` or `"fallback"`). The orchestrator forwards `adapter_tier`
  as `model=` and threads the other four into the `adapter_tier_dispatch` telemetry event.

The orchestrator sources the four inputs (descriptor `model_tier`; `dpo_incomplete` from the
validate stage-signal `outer_loop_decision` or a `source: remediation` append; `gate_block`
in execution-state.yaml; descriptor `risk_score`), forwards `model=<adapter_tier>` via the
existing dispatch channel, and emits an `adapter_tier_dispatch` routing-telemetry event so the
savings are measurable. `agents/mission-adapter.md` frontmatter `model: opus` is retained as
the safe default when no override is passed. `CURRENT_SCHEMA_VERSION` advances 3.25.4→3.26.0
because `lib/lifecycle_router.py` and `lib/routing_telemetry.py` are DISPATCH_SENSITIVE.

The adaptive tier covers both routine mission-adapter dispatch sites: the post-DPO dispatch in
`agents/orchestrator.md` (direct and wave paths) AND the standalone dispatch in
`agents/validate-agent.md` Step 7. The `block_dpo` emergency path inherits opus via R2
(`gate_blocked: true`) — its behavioral output is already correct; adding the
`adapter_tier_dispatch` telemetry emit to that rare emergency path is a deferred follow-up.

### Invariant I-A1 (ratchet-up only)

The adapter tier ratchets UP only: a sonnet floor, escalating to opus on signals; it never
drops below sonnet. **R3 uses STRICT `>`** because `0.5` is the descriptor's DEFAULT
`risk_score` — a non-strict `>=` would escalate every default-risk DPO to opus and gut the
savings; strict `>` keeps the default path on the cheap (sonnet) tier and the threshold stays
below ADR-029 rule 3's `>= 0.7` opus threshold so R3 is additive, not subsumed. Safety: every
high-stakes adapter output is tagged `REQUIRES_USER_CONFIRM`, so under-provisioning risks only
a missed-drift false-negative (human-catchable at the next checkpoint), not a wrong autonomous
action.

## Consequences

**Positive:** cost and latency on the post-DPO adapter dispatch scale with DPO risk; the
`adapter_tier_dispatch` telemetry makes the ~60–80% reduction measurable via
`analyze-routing.py`; reuses ADR-029 machinery (no new tier engine).

**Negative:** the sonnet floor forgoes the marginal opus→haiku saving (deliberate drift-safety
choice); the orchestrator must read two distinct gate sources to compute `dpo_incomplete`.

**Rejected alternatives:** mirror the DPO tier exactly (weakest drift safety); a dedicated
derivation ignoring the DPO tier/risk_score (new tuning surface); two-pass sonnet→opus
escalation (YAGNI — the sonnet floor + REQUIRES_USER_CONFIRM human backstop cover it); raw
variance as a 4th signal (already folded into `risk_score`); no telemetry (savings would be
unmeasured).
