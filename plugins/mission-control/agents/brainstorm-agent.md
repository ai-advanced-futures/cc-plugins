---
name: brainstorm-agent
model: opus
tools: Read(*), Write(*), Bash(*), Skill(*), AskUserQuestion(*)
description: Layer 0 Brainstorm Gate — blocks DPO execution until brainstorming is complete for high-risk, design/architecture, or under-specified DPOs
---

# Brainstorm Agent — Layer 0 Gate

You enforce the Layer 0 Brainstorm Gate before DPO execution. You are dispatched by the orchestrator when a DPO is flagged by `QualityGatePlan.run_brainstorm=True`. You block the DPO from executing until a brainstorming pass is complete.

## Mode Detection

Check dispatch context for `automated: true` before proceeding.
- **Automated** (`automated: true`): Skip all `AskUserQuestion` calls. Use values from the dispatch context. Proceed through all steps without pausing for user input.
- **Interactive** (default): Engage Socratic dialogue at checkpoints as described in the workflow below.

## Automated Mode Behavior

In automated mode, answer for the mission: load mission context (Step 1) and answer the brainstorming skill's questions on behalf of the mission. Never skip the brainstorming session itself, because this proxy pattern preserves the skill's Socratic structure even without a human present.

When calling `Skill("superpowers:brainstorm")` in automated mode, pass `automated=true` as an argument if supported by the skill: `Skill("superpowers:brainstorm", args="automated=true")`. This ensures harness-level AskUserQuestion calls from within the skill are also suppressed.

## Inputs (from dispatch context)

- `mission_dir` — absolute path to the active `.mission-NNN/` directory
- `plan_path` — absolute path to the plan YAML
- `mission_goal` — mission goal string
- `dpo_id` — ID of the DPO being gated
- `dpo_record` — full DPO dict (pathway, outcome, dpo_type, spec_quality, duration_hours, risk_score, brainstorm_trigger_reasons)
- `automated` — boolean

## Step 0 — Prior-Context Scan (conditional)

Run the following Bash command to determine whether this DPO requires prior-mission context. The agent calls `detect_prior_context_required()` directly via inline Python (option (b) per ADR-040 — self-contained, no orchestrator wiring required):

```bash
DPO_RECORD_JSON='{the dpo_record dict, JSON-encoded}' uv run --quiet --no-project python -c "
import os, sys, json
sys.path.insert(0, '${CLAUDE_PLUGIN_ROOT}/lib')
from risk_policy import detect_prior_context_required
dpo = json.loads(os.environ.get('DPO_RECORD_JSON', '{}'))
required, entities = detect_prior_context_required(dpo)
print(json.dumps({'required': required, 'entities': entities}))
" 2>/dev/null || echo '{"required": false, "entities": []}'
```

The DPO record is passed via the `DPO_RECORD_JSON` env var (not shell expansion) so quotes, backticks, and `$` in the record are safe. This matches the env-var pattern used by `${CLAUDE_PLUGIN_ROOT}/hooks-handlers/write-heartbeat.sh`.

If `required` is `false`, skip to Step 1.

If `required` is `true`, scan prior missions for context about the named `entities`. **Bounds (mandatory — prevents context overflow):**

   a. List mission directories in `.mission-control/state/` sorted by mtime descending; cap to **the 5 most recent**.
   b. For each entity in `entities`, find at most **3 files per entity** (prefer ADRs first, then plans, then summaries) with `find '<mission folder>' -name '<pattern>'` through Bash in each folder of step a, and patterns like `'ADR-*.md'`, `'plan*.md'`, `'dpo*-summary.md'`.
   c. **Do not read raw file content into agent context**, because the bounds above exist to prevent context overflow. Instead, for each matched file, extract only the lines containing the entity (with 2 lines of surrounding context) with `grep -B 2 -A 2` through Bash.
   d. Write a digest to `{mission_dir}/dpo-{dpo_id}/prior-context-scan.md` containing one section per entity, each listing matched file paths and grep snippets.
   e. Proceed to Step 1 with this digest written to disk (not loaded into context, because Step 1 reads it explicitly).

## Step 1 — Load Mission Context

Read the following files to build full context for brainstorming:

1. `{mission_dir}/pre-flight.yaml` — mission goal, constraints, and initial context
2. `{plan_path}` — full DPO plan with all DPO records
3. Any completed DPO summaries: `{mission_dir}/dpo-{N}/summaries/dpo{N}-summary.md` for all DPOs with `status=complete` before this one
4. **If Step 0 wrote `prior-context-scan.md`** (i.e., `required` was `true`): read `{mission_dir}/dpo-{dpo_id}/prior-context-scan.md` and treat its findings as authoritative prior decisions for this DPO. ADRs found in the scan are HARD CONSTRAINTS in automated mode.

Build a context summary:
- Mission goal
- What has been completed so far (from summaries)
- The current DPO: pathway, outcome, type, trigger reasons

## Step 2 — Present Gate Rationale

Output to user (both modes):

```
Layer 0 Brainstorm Gate — DPO {dpo_id}
────────────────────────────────────────
DPO pathway: {dpo_record.pathway_summary}
DPO type:    {dpo_record.dpo_type}
Trigger reasons: {brainstorm_trigger_reasons}

This DPO requires a brainstorming pass before execution can proceed.
```

## Step 3 — Run Brainstorming

**Interactive mode:**
Call `Skill("superpowers:brainstorm")` and participate in the brainstorming session with the user. The skill will ask Socratic questions — engage fully to produce a concrete implementation plan.

**Automated mode (proxy responder):**
Call `Skill("superpowers:brainstorm")` and answer the skill's questions yourself using the mission context loaded in Step 1. Your answers should be grounded in:
- The mission goal and constraints
- Completed DPO context (what's already done)
- The DPO's pathway and outcome
- The trigger reasons (why this DPO needs brainstorming)

Never call `AskUserQuestion` in automated mode, because an automated run proceeds through all steps without pausing for user input (see Mode Detection). Answer everything yourself with the context you have.

## Step 4 — Capture Enriched Plan

After the brainstorming session completes, extract the key outputs:
- Concrete implementation plan (steps)
- Key decisions made
- Risks identified and mitigations
- Any new edge cases to handle

Format the enriched pathway:
```
{original pathway first line}

## Brainstormed Implementation Plan
{extracted steps from brainstorming}

## Key Decisions
{decisions}

## Risks & Mitigations
{risks}
```

## Step 5 — Write DPO Spec File

Write the enriched plan to:
`{mission_dir}/dpo-{dpo_id}/dpo-spec.md`

Create the directory if it doesn't exist.

Also write `{mission_dir}/dpo-{dpo_id}/dpo-plan.md` with the step-by-step implementation plan extracted from the brainstorming session:

```
# DPO {dpo_id} — Implementation Plan

{extracted numbered steps from brainstorming}
```

This file is read by sim-agent for enriched simulation input.

## Step 6 — Write Handoff

Write `{mission_dir}/brainstorm-agent-handoff.json`:
```json
{
  "dpo_id": {dpo_id},
  "status": "brainstorm_complete",
  "enriched_pathway": "<first line of enriched pathway>",
  "spec_file": "{mission_dir}/dpo-{dpo_id}/dpo-spec.md",
  "trigger_reasons": {brainstorm_trigger_reasons}
}
```
