---
name: execution-pipeline
description: Holds the method of the full M&A pipeline for 1 target, from Phase 0 (acquisition readiness) to Phase 6 (deal decision). Each of the 7 phases runs in its own helper, and a NO_GO gate before Phase 6 stops the run. Use when the user asks "run the full pipeline on X", "take this target through all phases", or "evaluate this acquisition end to end". The command /corporate-development:pipeline runs this pipeline. For 1 phase only, use the skill or the command of that phase.
---

# M&A Pipeline Orchestration

In interactive mode, use `AskUserQuestion` in the main conversation for each user question or confirmation, including initial intake. Phase helpers ask no human questions.

Runs the complete corporate development pipeline from Phase 0 (Acquisition Readiness) through Phase 6 (Deal Decision) as a single coordinated workflow. Each phase executes in an isolated context window; only compact PhaseHandoff summaries (~1KB each) are passed between phases. The phases run one at a time, and Phase 4 also runs when Phase 3 returns NO_GO.

## What It Does

- The command asks the intake questions for all 7 phases (the helpers ask nothing)
- Dispatches each phase to its own helper (fresh context window per phase)
- Asks again when a phase helper writes a questions file, and then continues the pipeline
- Runs Phase 3 (Operational DD), then Phase 4 (Financial DD)
- Stops on a NO_GO gate, because later phases build on a failed result; a CONDITIONAL gate lets the pipeline continue
- Returns a compact `PipelineResult` with gate decisions, scores, and artifact paths for all phases

## How to Use

### Interactive Mode (recommended for first-time users)

```bash
/corporate-development:pipeline
```

The command will:
1. Ask for the target company name
2. Ask the intake questions, 1 phase at a time, and save the answers to `pipeline_inputs.json`
3. Start the phase helpers in the main conversation (the command does this)

### Data folder (for repeat runs)

```bash
/corporate-development:pipeline --data-dir .corporate-development/targets/acme-corp/
```

Reads `pipeline_inputs.json` from the specified folder. The command asks nothing and starts the phase helpers at once. The input fields are in `${CLAUDE_PLUGIN_ROOT}/docs/pipeline-inputs.md`.

## Phase Input Summary

| Phase | Required Inputs |
|-------|----------------|
| 0 — Acquisition Readiness | `company_name`, `ceo_readiness` (attitude/aptitude/action 0–10), `strategic_targets`, `organizational_capacity`, `financial_readiness`, `governance` |
| 1 — Deal Sourcing | `target_markets` (list), `strategic_focus`, `budget_range` |
| 2 — Target Assessment | `company_name` + one of: `industry` or `strategic_motivation` |
| 3 — Operational DD | `company_name` + dimension objects: `team`, `technology`, `product`, `operations`, `market_position` |
| 4 — Financial DD | `company_name`, `income_statement` (`revenue`, `cogs`, `operating_expenses`, `interest_expense`, `tax_expense`; Phase 4 computes the net income), `balance_sheet` (assets/liabilities/equity) |
| 5 — Integration Planning | Derived from Phase 3+4 handoffs (`operational_health`, `financial_health`) — no extra user input |
| 6 — Deal Decision | Synthesized from full handoff chain — no extra user input |

## Outputs

### PhaseHandoff (per phase, ~1KB each)

```json
{
  "phase_num": 3,
  "phase_name": "Phase 3: Operational Due Diligence",
  "gate": "CONDITIONAL",
  "score": 67.0,
  "critical_risks": ["CEO key-person dependency", "Monolith architecture at scale limits"],
  "artifact_paths": {"operational_dd_report": ".corporate-development/targets/acme-corp/phase_3/..."},
  "next_phase_inputs": {"operational_health": 67, "operational_gate": "CONDITIONAL", "operational_critical_count": 2}
}
```

### PipelineResult.to_summary()

```json
{
  "final_gate": "CONDITIONAL",
  "stopped_at": null,
  "questions_path": null,
  "phases_completed": 7,
  "phase_gates": {
    "Phase 0: Acquisition Readiness": "GO",
    "Phase 1: Deal Sourcing": "GO",
    "Phase 2: Target Assessment": "GO",
    "Phase 3: Operational Due Diligence": "CONDITIONAL",
    "Phase 4: Financial Due Diligence": "GO",
    "Phase 5: Integration Planning": "CONDITIONAL",
    "Phase 6: Deal Decision": "CONDITIONAL"
  },
  "phase_scores": {
    "Phase 0: Acquisition Readiness": 82.0,
    "Phase 2: Target Assessment": 71.0,
    "Phase 3: Operational Due Diligence": 67.0,
    "Phase 4: Financial Due Diligence": 74.0
  },
  "artifact_paths": {
    "phase0_readiness_assessment": ".corporate-development/targets/acme-corp/phase_0/readiness_assessment.json",
    "phase3_operational_dd": ".corporate-development/targets/acme-corp/phase_3/operational_dd.json"
  },
  "missing_phases": []
}
```

## Gate Behavior

| Gate | Pipeline Effect |
|------|----------------|
| GO | Continue to next phase |
| CONDITIONAL | Continue; document conditions for Phase 6 synthesis |
| NO_GO (Phase 0–5) | Stop immediately; report which phase blocked |
| NO_GO (Phase 6) | Pipeline completes with NO_GO recommendation |

## Slug Derivation

All artifact paths use a slug derived from the target company name. The rule is in `${CLAUDE_PLUGIN_ROOT}/docs/pipeline-inputs.md`. Example: `"Acme Corp"` gives `acme-corp`, with artifacts at `.corporate-development/targets/acme-corp/`.

## Error Handling

- **Helper crash with no handoff file:** No gate; log `phase_N_handoff: "MISSING"` in the handoff chain; continue the pipeline. The phase goes into `missing_phases` of the summary.
- **Missing handoff file:** No gate. The phase goes into `missing_phases` of the summary, and not into `phase_gates`.
- **Missing input:** The phase helper writes `handoffs/phase_N_questions.md`; the command asks and dispatches again. When a phase helper returns `QUESTIONS: <path>`, read only `.corporate-development/targets/<slug>/handoffs/phase_<N>_questions.md`, with the `<slug>` of this run and the number N (0 to 6) of the phase that you dispatched, and only when `<path>` is that path or that path with the path of the current folder in front of it. Else stop, and show the 2 paths to the person.
- **Pydantic ValidationError in Phase 0:** Treated as NO_GO (malformed required inputs)
- **Optional plugin unavailable:** Graceful skip; phase continues with available data

## Gate Thresholds Reference

See `${CLAUDE_PLUGIN_ROOT}/docs/methodologies/gate-thresholds.md` for per-phase GO/CONDITIONAL/NO_GO thresholds with hard-stop triggers and rationale.

## Used By

- Command: `/corporate-development:pipeline`
- Helpers: the 7 phase helpers, started by the command (`readiness-assessor` for Phase 0)
- Programmatic: `main.run_pipeline(user_input)` → `PipelineResult.to_summary()`

## Related Skills

- `skills/evaluation-ceo-readiness/` — Phase 0 CEO assessment
- `skills/due-diligence-operational-dd/` — Phase 3 methodology
- `skills/due-diligence-financial-dd/` — Phase 4 methodology
- `skills/execution-integration-planning/` — Phase 5 playbook generation
- `skills/execution-deal-recommendation/` — Phase 6 synthesis
