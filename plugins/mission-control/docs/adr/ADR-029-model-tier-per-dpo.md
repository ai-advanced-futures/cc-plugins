# ADR-029: Model Tier Per DPO

**Superseded in part by:** ADR-072. The wave orchestrator is deleted; the session starts each agent at its tier. This record stays as written.
**Status:** Accepted
**Date:** 2026-04-15
**Deciders:** Luis F. Amadeo
**Plugin:** mission-control
**Version:** 3.13.0
**Related:** ADR-026, ADR-028, ADR-025

---

## Context

Prior to v3.13, the orchestrator dispatched every DPO to the same model tier (sonnet by default). This created two failure modes:

1. **Under-provisioning:** High-stakes architectural and compliance DPOs ran on a model tier insufficient for the judgment required; output quality suffered.
2. **Over-provisioning:** Trivial synthesis and cataloging DPOs ran on opus/sonnet when haiku would produce equivalent output at lower cost and latency.

The v3.13 adaptive lifecycle spec (§5.15, F4) introduces per-DPO model tier derivation, making model selection a first-class attribute of the DPO descriptor rather than an orchestrator-level constant.

---

## Decision

**Each DPO descriptor carries an explicit `model_tier` field derived from its `dpo_type`, `spec_quality`, and `risk_score`. The orchestrator resolves the final tier via `resolve_model_tier()` before dispatching to `dpo-worker`.**

### Three tiers

| Tier | Identifier | Strength |
|------|------------|----------|
| Fastest / cheapest | `haiku` | 0 |
| Balanced | `sonnet` | 1 |
| Most capable | `opus` | 2 |

Tiers are totally ordered by `MODEL_TIER_STRENGTH: dict[str, int] = {"haiku": 0, "sonnet": 1, "opus": 2}`. All ratchet operations use this ordering.

### `derive_model_tier()` — derivation rules

`derive_model_tier(dpo)` applies the following rules in priority order (first match wins):

| Priority | Condition | Result |
|----------|-----------|--------|
| 1 | `dpo_type` in production set (`deployment`, `release`, `cutover`) | `opus` |
| 2 | `dpo_type` in regulatory set OR outcome contains regulatory keyword | `opus` |
| 3 | `risk_score >= 0.7` | `opus` |
| 4 | `dpo_type` in `{architecture, ddd}` | `opus` |
| 5 | `dpo_type` in `{design, strategy, modeling}` | `sonnet` |
| 6 | `dpo_type` in `{synthesis, cataloging, analysis}` AND `spec_quality == "high"` AND `risk_score < 0.3` | `haiku` |
| 7 | (default safe fallback) | `opus` |

Unknown `dpo_type` values always fall through to the `opus` safe fallback (Rule 7). When this occurs, fallback telemetry is emitted to `telemetry-model-tier-fallback-<ts>.json` in the mission directory.

### `resolve_model_tier()` — 6-step resolution

`resolve_model_tier(dpo, planner_model_tier, auditor_ratchet_to, user_overrides, mission_dir)` resolves the final tier in six steps. Steps 5–6 are not applicable to model-tier (they apply only to stage contracts) and are marked N/A.

| Step | Operation | Rule |
|------|-----------|------|
| 1 | `derive_model_tier(dpo)` → base tier | See derivation rules above |
| 2 | Planner override | Ratchet only: `ratchet_model_tier(base, planner_model_tier)`. Planner downgrades are silently ignored. |
| 3 | Auditor ratchet | `ratchet_model_tier(current, auditor_ratchet_to)`. Never downgrades. |
| 4 | User override | Immutable: user tier sets final value regardless of direction. Downgrade sets `weakens_contract: true`. |
| 5 | SHOULD promotion | N/A for model-tier |
| 6 | Dependency cascade | N/A for model-tier |

Return value is a dict: `{"model_tier": str, "source": str, "weakens_contract": bool}`.

`source` records which step set the final tier: `"derived"`, `"planner"`, `"auditor"`, or `"user"`.

### Ratchet semantics

`ratchet_model_tier(a, b)` returns `max(a, b, key=MODEL_TIER_STRENGTH.__getitem__)`. The ratchet is monotone: it never returns a tier weaker than either input. This is the same ratchet mechanic as lifecycle mode monotonicity (ADR-026 I-2).

### MEMORY.md integration

The cross-mission analyzer (`scripts/analyze-routing.py --suggest-memory`) surfaces per-project `model-tier-override-<dpo_type>` entries for user installation into MEMORY.md. On subsequent sessions, the planner reads these entries and may pass them as `planner_model_tier` overrides.

MEMORY.md entries for model tier follow the naming convention established in ADR-026: `model-tier-override-<dpo_type>`. They are advisory (the planner may ignore them if the DPO's nature has changed); telemetry records both application and non-application.

Example entry:

```
model-tier-override-synthesis: haiku (confirmed low-risk by 12 telemetry observations)
```

---

## Invariant

- **I-M1 (ratchet-up only):** `model_tier` ratchets up only across planner and auditor steps. A planner or auditor may escalate to a stronger tier; neither may downgrade below the derived base. The only path to a weaker tier is explicit user override, which sets `weakens_contract: true` in the resolution result and is recorded in routing telemetry.

---

## Rejected Alternatives

**Single global model tier per mission:** Simpler orchestration. Rejected: leads to systematic over- or under-provisioning as DPO types are heterogeneous within a mission.

**Model tier declared only in agent files (not per-DPO):** Agent files already carry a `model:` field. Rejected: agent-level tier is a static default; per-DPO tier must be able to escalate above that default for high-risk work without modifying the agent file.

**Hardcode opus for all DPOs:** Maximally safe. Rejected: produces 3–5× cost and latency penalty on trivial synthesis DPOs with no quality benefit; incompatible with the haiku eligibility established in ADR-014.

**Allow auditor to downgrade:** Would let the auditor reduce cost for over-specified DPOs. Rejected: auditor's role is quality assurance; downgrading is out of scope and creates an adversarial dynamic with the planner.

---

## Consequences

### Positive

- Cost and latency scale with DPO complexity; trivial DPOs use haiku, high-stakes DPOs escalate to opus automatically
- `weakens_contract` flag makes user downgrades explicit and auditable
- Fallback telemetry surfaces unknown `dpo_type` values before they silently degrade quality
- MEMORY.md layer provides per-project tier calibration without requiring model retraining

### Negative

- Planner must now produce `model_tier` per DPO; planner prompt complexity increases slightly
- Unknown `dpo_type` values produce fallback telemetry files in the mission directory (minor file proliferation)
- User downgrade path requires explicit `weakens_contract: true` handling in consuming code

## Follow-ups

- **v3.14:** Expose `model_tier` in the mission status statusline (out-of-band visibility)
- **v3.14:** Add `model_tier` to the DPO descriptor JSON schema as a validated enum field
- **v1.1:** `/mission-control:analyze-routing` surfaces model-tier override suggestions interactively
- **Post-v3.13:** Tune haiku eligibility thresholds using telemetry from production missions

## Files Introduced / Modified

| File | Change |
|------|--------|
| `lib/lifecycle_router.py` | `MODEL_TIER_STRENGTH`, `derive_model_tier()`, `ratchet_model_tier()`, `resolve_model_tier()` |
| `lib/routing_telemetry.py` | F4 event catalog: `model_tier_dispatch`, `wave_model_tier_propagation`, `model_tier_fallback` |
| `tests/integration/test_model_tier_dispatch.py` | Integration tests for orchestrator + wave-orchestrator model-tier dispatch |
