# ADR-024: Six-Layer Feature Absorption into 10-Stage Lifecycle

**Superseded in part by:** ADR-073. The remediation append at the checkpoint is replaced by the check after each wave (ADR-072 moves every start to the session). This record stays as written.
**Status:** Proposed
**Date:** 2026-04-14
**Deciders:** Luis F. Amadeo
**Plugin:** mission-control
**Branch:** feat/mc-lifecycle-optimize
**Depends on:** ADR-023 (Universal DPO Lifecycle Enforcement)
**Related:** ADR-013 (DPO Quality Gates), ADR-020 (Brainstorm Gate), ADR-021 (DPO Lifecycle Pipeline)

---

## Context

ADR-023 deletes the inline 6-layer quality gate protocol in `orchestrator.md:47–186`. The 6-layer protocol has five capabilities that do not have a direct equivalent in the 10-stage lifecycle as currently implemented in `lifecycle_runner.py`:

| Capability | 6-Layer Source | 10-Stage Gap |
|---|---|---|
| **Shadow execution** | Layer 3 (`shadow-agent`) | No stage actually runs commands in an isolated worktree. `sim` is reasoning-only; `validate` runs post-execute on the real tree. |
| **Pre-execute DoD generation** | Layer 1 (`dod-generator`, risk≥0.3) | DoD is conceptually produced during `spec`/`plan`, but the explicit parallel-with-`sim` dispatch pattern isn't wired. |
| **PARTIAL verdict + remediation DPO** | Step 6a Completion Gate | `validate` stage signals are PROCEED/PARTIAL/FAIL, but PARTIAL does not auto-append a remediation DPO to the plan. |
| **Confidence scoring** | `confidence_scorer.py` → `GateDecision` | Outer loop uses a plain counter (`MAX_OUTER_ITERATIONS=3`). No numeric confidence drives retry/abort. |
| **Risk-gated stage skips** | `sim_agent_dispatcher.py` thresholds (`run_sim`, `run_shadow`, `run_eval`) | Only `yolo_safe` skips `simulate`. Other stages run unconditionally regardless of risk. |

Deleting the 6-layer protocol without absorbing these features is a regression. Absorbing them preserves capability while routing it through the universal lifecycle contract.

## Decision

Absorb the five features into `lifecycle_runner.py` + stage agents + state schema. No capability is lost; all re-home under the 10-stage lifecycle as additive behavior.

### A1. Shadow Execution → `execute` Stage Sub-Action

- **Where:** `dpo-dispatcher` (the default `execute` stage provider).
- **Mechanism:** When `dpo-dispatcher` is invoked for `execute`, it consults `state.risk_policy.run_shadow` (written at `init-state` time based on `risk_score`). If true, it dispatches `shadow-agent` as a background `Task` in a pre-created isolated worktree **before** launching the real executor. Shadow runs in parallel with real execution; `shadow_result.md` is consumed during `validate`.
- **Signal integration:** `shadow_result.md` status (PASS/WARN/FAIL) and `test_results.json.shadow_confidence` feed into the `validate` stage confidence score (see A4).
- **Worktree lifecycle:** dpo-dispatcher creates `.worktrees/shadow-dpo{N}-{uuid}` before dispatch, tears it down after the executor + shadow both complete.
- **Why sub-action, not 11th stage:** shadow is conditional (risk-gated, typical miss rate ~60-80% of DPOs). A dedicated stage forces every DPO through a skip-decision for every stage, bloating the state file. Sub-action within `execute` keeps the 10-stage name accurate.

### A2. Pre-Execute DoD → `spec` Stage Artifact

- **Where:** `dod-generator` agent.
- **Mechanism:** When the `spec` stage completes for a DPO where `state.risk_policy.generate_dod == true` (set when `risk_score ≥ 0.3`), `dpo-lifecycle-agent` dispatches `dod-generator` as a background `Task`. Output path: `{mission_dir}/dpo-{N}/stages/spec/definition_of_done.json`.
- **Consumption:** `validate` stage reads `definition_of_done.json` as part of its standard signal evaluation. No timing race — `spec` always completes before `validate`.
- **Why `spec` not `plan`:** DoD is a specification-level concern (what "done" means). Plan defines how to achieve it. DoD-before-plan mirrors test-first discipline.

### A3. PARTIAL Verdict + Remediation DPO → `validate` Checkpoint

- **Where:** `lifecycle_runner.py` checkpoint-resolution + `dpo-lifecycle-agent` post-checkpoint action.
- **Mechanism:**
  - `validate` checkpoint now accepts three user verdicts (up from two): `PROCEED`, `PARTIAL`, `REJECT`.
  - On `PARTIAL`: `dpo-lifecycle-agent` calls `lifecycle_runner.py append-remediation-dpo --state ... --unmet-criteria ...` which writes a new DPO entry to the plan YAML with:
    - `id`: next sequential integer
    - `name`: `"Remediation — DPO {N} unmet criteria"`
    - `source: remediation` (tag for mission-adapter)
    - `definition_of_done`: unmet criteria verbatim
    - `duration_estimate`: same as original (conservative)
  - Current DPO is still marked `complete` (PARTIAL implies partial success worth booking).
- **Automated/YOLO mode:** `decision-agent` receives `PROCEED | PARTIAL | REJECT` as answer options; no interactive change.

### A4. Hybrid Confidence Scoring → `validate` + Outer Loop

- **Where:** `lifecycle_runner.py` and `confidence_scorer.py`.
- **Stage decisions (PROCEED/PARTIAL/FAIL signals)** remain the primary flow-control mechanism. No change to the main loop.
- **Outer-loop decisions** consult a numeric confidence score:
  1. During `validate` stage, `confidence_scorer.py` reads:
     - `simulate/stage-signal.json` (sim_confidence)
     - `execute/stage-signal.json` (exec_confidence, includes `shadow_confidence` if shadow ran)
     - `validate/stage-signal.json` (eval_confidence)
     - `dod_eval.json` (DoD pass/fail)
  2. Aggregates into `overall_confidence` (0.0–1.0) using existing weights (sim 35% / exec 35% / eval 30%).
  3. Writes `{mission_dir}/dpo-{N}/overall_confidence.json`.
- **Outer-loop thresholds (from existing `confidence_scorer.py`):**
  - `≥ 0.70` → outer loop exits PROCEED (lifecycle complete)
  - `≥ 0.50` → outer loop iterates via `gap_fill` (re-enter at `execute`)
  - `≥ 0.30` → outer loop iterates via `full_replan` (re-enter at `plan`)
  - `< 0.30` → outer loop aborts (mark DPO rejected)
- **MAX_OUTER_ITERATIONS=3 remains the hard cap.** Confidence refines *which* retry strategy to use and *when* to abort early.
- **Why hybrid:** Signals are simple, interpretable, and fast to read. Confidence is continuous and gives the outer loop a smarter stopping criterion than "retry 3 times." Using both avoids rewriting the main loop while giving outer-loop decisions more information.

### A5. Risk-Gated Stage Skips → `risk_policy` in Lifecycle State

- **Where:** `lifecycle_runner.py init-state` + `next-action`.
- **Mechanism:**
  - At `init-state`, read `dpo.risk_score` from the DPO descriptor and compute `risk_policy` dict:
    ```json
    {
      "run_simulate": true,              // skip only if yolo_safe AND risk_score < 0.3
      "run_shadow": false,               // true when risk_score >= 0.5
      "generate_dod": false,             // true when risk_score >= 0.3
      "run_devils_advocate": true        // always true (non-negotiable per ADR-022)
    }
    ```
  - Store `risk_policy` in `dpo-lifecycle-state.json` under top-level `risk_policy` key.
  - `next-action` consults `risk_policy` when deciding whether to skip a stage (returns `skip_stage` action instead of `dispatch_stage`).
- **Skip thresholds** (ported from `sim_agent_dispatcher.py`):
  - `run_simulate`: skip if `risk_score < 0.3` AND `yolo_safe == true` AND stage is `simulate`
  - `run_shadow`: run if `risk_score >= 0.5` (within `execute` stage sub-action)
  - `generate_dod`: run if `risk_score >= 0.3`
- **New lifecycle action:** `skip_stage` — `dpo-lifecycle-agent` writes a SKIP stage-signal with `rationale: "risk_policy: {reason}"` and loops back to `next-action`.

## Consequences

### Positive

- Zero capability regression vs. 6-layer protocol. Everything that worked before still works.
- Features are now invoked through one path (lifecycle stages) instead of two (inline gate vs. wave path). Test surface consolidates.
- `dpo-lifecycle-state.json` becomes the single source of truth for per-DPO policy decisions. Debuggable, inspectable, resumable.
- The hybrid signal+confidence model is more expressive than either approach alone.

### Negative

- `lifecycle_runner.py` grows. New code paths: `risk_policy` computation, `skip_stage` action, `append-remediation-dpo` subcommand. Estimated +200 LOC.
- `dpo-lifecycle-state.json` schema grows (new `risk_policy` field; new stage-signal SKIP decision variant).
- Shadow execution worktree management moves from orchestrator to `dpo-dispatcher`. `dpo-dispatcher` must create/destroy `.worktrees/shadow-dpo{N}-{uuid}`.
- PARTIAL verdict requires plan YAML mutation from inside `lifecycle_runner.py` — lifecycle was previously state-only. Mitigated by isolating mutation in one function with schema validation.

### Neutral

- Mission-scope features (`mission-adapter`, `drift-detector`) stay at orchestrator level. No migration required for those.
- `dod-generator` agent unchanged; only its dispatch location moves (orchestrator Layer 1 → `dpo-lifecycle-agent` after `spec`).
- `shadow-agent` unchanged; only its dispatch location moves (orchestrator Layer 3 → `dpo-dispatcher` within `execute`).

## Rejected Alternatives

**B. Drop shadow execution entirely.** It's the only gate that catches "command would actually fail" before the real executor runs. Telemetry from recent missions shows it's triggered on ~30% of DPOs and prevents real failures ~10% of those activations. Retention has clear ROI. Rejected.

**C. Keep confidence scorer at orchestrator layer.** Would require orchestrator to read per-stage signal files — violates the thin-coordinator contract (ADR-021 I-3). Rejected.

**D. Make PARTIAL a top-level lifecycle action instead of a checkpoint verdict.** `validate` is already the completion-check checkpoint; introducing a new top-level action duplicates its purpose and fragments the outcome vocabulary. Rejected.

**E. Use confidence score for stage decisions (not just outer loop).** Forces every stage to emit a numeric score. Most stages naturally produce discrete signals (did brainstorm happen, was spec approved, did execute succeed). Numeric scores are noise for those. Rejected in favor of hybrid.

## References

- ADR-021 — DPO Lifecycle Pipeline
- ADR-022 — DPO Inner/Outer Loop and DPO Concept Restoration
- ADR-023 — Universal DPO Lifecycle Enforcement (this ADR depends on it)
- `plugins/mission-control/agents/shadow-agent.md` (existing; relocation only)
- `plugins/mission-control/agents/dod-generator.md` (existing; relocation only)
- `plugins/mission-control/lib/confidence_scorer.py` (existing; integration target)
- `plugins/mission-control/lib/sim_agent_dispatcher.py` (risk thresholds to port)
- `plugins/mission-control/lib/lifecycle_runner.py` (primary modification target)
