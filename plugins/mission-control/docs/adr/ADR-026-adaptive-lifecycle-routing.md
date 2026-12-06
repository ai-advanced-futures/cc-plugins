# ADR-026: Adaptive Lifecycle Routing

**Status:** Accepted
**Date:** 2026-04-15
**Deciders:** Luis F. Amadeo
**Plugin:** mission-control
**Version:** 3.13.0
**Spec:** `plugins/mission-control/docs/plans/2026-04-15-adaptive-dpo-routing-spec.md`
**Related:** ADR-021, ADR-022, ADR-023, ADR-025, ADR-027

---

## Context

The universal 10-stage DPO lifecycle (ADR-021) treats every DPO the same. Evidence from a v3.12 3-pass experiment (see spec §2.1) showed this produces three distinct failure modes:

1. All-or-nothing execution — DPOs that would benefit from brainstorm + simulate + devils-advocate skipped them entirely when the orchestrator shortcut kicked in.
2. Over-execution — trivial synthesis DPOs ran all 10 stages despite no analytical value in several.
3. Silent drift — LLM orchestrator read comprehensive prompts and decided "I'll just do this" bypassing the lifecycle entirely.

## Decision

Adopt adaptive lifecycle routing: each DPO carries an explicit MUST/SHOULD/SKIP stage contract derived from its `dpo_type`, `spec_quality`, and `risk_score`, with structural enforcement that makes the contract load-bearing rather than advisory.

### Taxonomy

Four `lifecycle_mode` values ordered weak → strong:

1. `direct` — trivial DPO (planner-declared only)
2. `direct_with_discipline` — synthesis/cataloging with discipline guardrails
3. `abbreviated` — design/architecture/DDD/strategy
4. `full` — build/engineering/delivery/legal/compliance, plus thin spec, plus high risk, plus unknown dpo_type (safe default)

### Router

Pure-Python `lib/lifecycle_router.py` with three entry points:
- `derive_mode(dpo)` — defaults from (dpo_type, spec_quality, risk_score)
- `resolve_stages(mode, overrides)` — mode → stage contract
- `ratchet(a, b)` — return stronger mode; never downgrades

Six-step contract resolution (spec §5.3 R2-C1):
1. expand mode → default contract
2. apply planner overrides
3. apply auditor ratchet (set union)
4. apply user overrides (source:"user" immutable by auditor)
5. evaluate SHOULD predicate
6. dependency cascade LAST; auto-promote-upstream preserves user MUST intent

### Enforcement

Four layered defenses (spec §5.7):
1. Path hardening — all agents use `$CLAUDE_PLUGIN_ROOT/lib/lifecycle_runner.py`
2. Runner self-check — refuses outside plugin root
3. Runner-signed state — `integrity_marker` (sha256 of canonicalized JSON excluding the marker field itself)
4. Layer A hook — rejects fabricated completion flags

> **Superseded in v3.14.0 by ADR-030:** Layer A hook scope widened from `PostToolUse:Write` on `completion_flags/*.done` to `PreToolUse:{Write,Edit,MultiEdit,Bash}` on all `.mission-NNN/dpo-N/*` writes. Dual-mode handler preserves v3.13.0 PostToolUse narrow quarantine semantics for legacy missions via `schema_version` gate. See ADR-030 for the expanded enforcement model and three additional invariants (I-5: dispatch plan resolution, I-6: no silent empty execute, ratchet safety in record-user-override).

### Visibility

Out-of-band statusline (`mission-status.json` + statusline script) provides zero-context-cost progress visibility. Per-field writer ownership with `fcntl.flock` prevents races between runner and orchestrator. POSIX-only in v1; Windows deferred to v2.

### Learning Loop

Routing telemetry (`routing-telemetry.jsonl`) records decisions non-blockingly. Cross-mission aggregator (`scripts/analyze-routing.py`) surfaces flags for human-applied derivation-table refinement. No automated policy updates in v1.

#### MEMORY.md as Project-Level Learning Layer

The cross-mission analyzer (`scripts/analyze-routing.py --suggest-memory`) outputs MEMORY.md-formatted entries for routing overrides backed by telemetry evidence. Users review and install selected entries into their project's MEMORY.md. On subsequent sessions, the planner reads these entries (injected automatically by Claude Code) before falling back to code-level `derive_mode()` defaults.

This creates a three-level learning architecture:
- **Code defaults** (universal, updated via PRs)
- **MEMORY.md entries** (per-project, updated per-session by user curation)
- **Model internalization** (global, updated via training cycles)

MEMORY.md entries are advisory (I-ML1): the planner may ignore an override if the DPO's nature has changed. Telemetry records when an override was applied vs. ignored.

Entry naming convention: `routing-override-<dpo_type>`, `model-tier-override-<dpo_type>`, `plugin-skills-<dpo_type>`, `known-remediation-patterns`.

Durability: MEMORY.md is a Claude Code harness feature, not a model feature. Entries written today will be loaded by future model versions without modification.

## Invariants

- **I-2 (mode monotonicity):** `lifecycle_mode` ratchets up only. Plan-auditor, mission-adapter, and eval-agent may escalate; none may downgrade. **Exception:** user downgrades with explicit confirmation and `weakens_contract: true` flag (R2-I2).
- **I-3 (version isolation):** Missions run under the semantics of the plugin version that created them. Legacy v3.12 missions continue unchanged until they complete.
- **I-ML1 (MEMORY.md advisory):** MEMORY.md routing overrides are advisory. The planner may ignore an override if the DPO's nature has changed. Override application and non-application are both recorded in telemetry.

## Consequences

### Positive

- DPOs run the right stages for their nature; time and quality both improve
- Structural enforcement prevents the Pass-1-style bypass documented in the retrospective
- Explicit stage contracts make DPOs auditable and reviewable
- Out-of-band statusline gives user live mission state without context-token cost
- Learning loop produces signal for future derivation-table refinement
- MEMORY.md layer closes the per-project learning loop without requiring model retraining

### Negative

- POSIX-only runtime (Windows deferred to v2)
- Per-mission file proliferation (`mission-status.json`, `routing-telemetry.jsonl` in each `.mission-NNN/`)
- Slightly more complex test matrix (version-tagged rollout testing)

## Follow-ups (v1.1 / v2)

- `/mission-control:upgrade` skill (v1.1) — migrate in-flight v3.12 missions
- `/mission-control:analyze-routing` skill (v1.1) — interactive wrapper for analyzer
- mission-adapter revises downstream DPO modes (v2)
- eval-agent escalates `lifecycle_mode` on retry (v2)
- Automated derivation-table policy updates (v2)
- Windows support (v2)
- Statusline heartbeat for long-running stages (v2 — noted as open question in spec §12.1)
