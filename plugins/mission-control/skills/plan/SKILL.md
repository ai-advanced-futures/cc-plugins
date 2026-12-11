---
name: mission-control:plan
description: Create a detailed execution plan from discovery recommendations with step-by-step instructions, verification criteria, and cost tracking
---

# /mission-control:plan

## Purpose

Transform discovery DPOs into a detailed, executable plan with step-by-step instructions because high-level milestones without concrete steps lead to inconsistent execution.

## Usage

```
/mission-control:plan
/mission-control:plan --discovery discovery-20260122-182530.yaml   # specific file
/mission-control:plan --approach recommended                       # explicit approach
/mission-control:plan --approach yolo                              # YOLO mode
/mission-control:plan --approach parallel                          # parallel waves
/mission-control:plan --name refactor-auth-phase1                  # custom plan name
/mission-control:plan --dry-run                                    # preview, don't save
```

## When to Use

- After `/mission-control:discover` generates and approves a DPO plan
- When you need step-by-step instructions for each DPO
- Before `/mission-control:execute`
- Resuming a mission that needs a new plan based on updated discovery

## Mode Detection

Check dispatch context for `automated: true` before proceeding. Also check the skill invocation args — if args contain `automated=true`, treat as automated mode (args take precedence).
- **Automated**: Skip all `AskUserQuestion` calls. Auto-approve plan. After writing plan files, immediately call `Skill("mission-control:execute", args='automated=true')` — do not output "Run /mission-control:execute", because no second user turn is available.
- **Interactive** (default): After displaying the plan summary and receiving approval, wait for the user to run `/mission-control:execute`.

## Process Overview

1. **Load discovery** — read `.mission-NNN/discovery-{timestamp}.yaml` (most recent or specified)
2. **Select approach** — confirm recommended / yolo / parallel via `AskUserQuestion` if not specified
3. **Expand each DPO** — break into 3–8 actionable steps with exact commands, tools, and verification
4. **Define verification** — per-step success criteria (what to check, expected output)
5. **Set checkpoints** — human review gates at milestone transitions
6. **Map dependencies** — `depends_on` graph for parallel DPO detection
7. **Track costs** — time and USD estimate per step, rolled up per DPO
8. **Write plan** — `plan-{id}.yaml` (machine-readable) + `plan-{id}.md` (human-readable)
9. **Display plan summary** — show as table; call `AskUserQuestion` for approval *(skip in automated mode — auto-approve)*
10. **On approval — re-check automated flag NOW before routing**
    Before choosing the path below, re-check: re-read the discovery YAML and check for `automated: true`. Also check the skill invocation args for `automated=true`. Do not rely on the Mode Detection block at the top, because it was read before 600s of plan generation and may no longer be in the attention window.
    - **Automated** (discovery.yaml has `automated: true` OR args contain `automated=true`): call `Skill("mission-control:execute", args='automated=true')` immediately — do not output "Run /mission-control:execute", because no second user turn is available.
    - **Interactive** (default): ready for `/mission-control:execute` (user runs the command after reviewing the plan)

## Plan Approaches

| Approach    | Description                                      |
|-------------|--------------------------------------------------|
| Recommended | Sequential, quality-gated, checkpoint at each DPO|
| YOLO        | Autonomous, minimal checkpoints, fastest         |
| Parallel    | Wave orchestration for independent DPOs (≥2)     |

## v3.0 Enhancements

- **YOLO propagation** — `YoloConfig` (`permission_mode`, `destructive_op_policy`) written to plan YAML and propagated to all DPO dispatches
- **Wave detection** — `next_wave.py next` gives each wave in execute, and the session runs the DPOs of a wave in parallel
- **Synthesizer gate** — plans with `risk_score ≥ 0.3` dispatch synthesizer agent to write `definition_of_done.json` before execution begins

## Output Artifacts

- `.mission-NNN/plan-{id}.yaml` — machine-readable plan with steps, verification, dependencies, YOLO config
- `.mission-NNN/plan-{id}.md` — human-readable narrative plan

## Routing Summary (v3.13+)

**Skip this section if the mission has ≤3 DPOs** (plan is short enough to review inline).

After authoring the DPO list and before the approval prompt, render a routing summary table:

```
Routing summary for N DPOs:

#  DPO                                    Mode                      Must-stages (K)
1  <dpo.outcome (first 40 chars)>         <lifecycle_mode>          <len(stages.must)>
2  ...
```

Then present AskUserQuestion with two options:

- **Approve** — persist the plan as authored
- **Override** — prompt for overrides via free-text grammar

### Override Grammar

Free-text, one per line, case-insensitive:

```
<dpo_index> -> <mode>
```

where `<mode>` ∈ `{direct, direct_with_discipline, abbreviated, full}`. Lines starting with `#` are comments.

Example:
```
3 -> full
5 -> abbreviated
# DPO 7 stays as planner derived
```

### Parse-Failure Behavior (R2-I2)

If the free-text override is malformed:

1. Re-prompt the user once with a reminder of the grammar.
2. If the second attempt also fails to parse, fall back to the structured radio-button selections the user made (not "no overrides").
3. Emit telemetry event `free_text_override_discarded_structured_retained`.
4. If no structured selections exist either, proceed with the auditor/planner-proposed contract.

### User Downgrade Confirmation (R2-I2)

If the user override DOWNGRADES from a ratcheted mode (e.g., `full → abbreviated`), display a confirmation prompt verbatim:

> "This override weakens the lifecycle contract for DPO <index>. Continue? (y/N)"

Only apply the downgrade on explicit `y`. Set `weakens_contract: true` and `source: "user"` in the override record. Emit telemetry event `mode_user_downgrade`.

### Persistence

Persist each override into `.mission-NNN/execution-state.yaml` under `dpo_overrides`:

```yaml
dpo_overrides:
  - dpo_index: 3
    mode: full
    source: user
    at: "2026-04-15T11:00:00Z"
    weakens_contract: false
  - dpo_index: 5
    mode: abbreviated
    source: user
    at: "2026-04-15T11:00:00Z"
    weakens_contract: true
```

## Transition

- **Interactive:** Completes → `/mission-control:execute` (user runs manually after plan approval)
- **Automated:** Completes → `Skill("mission-control:execute")` (called directly — no user turn)

## Philosophy

<plan_as_contract>
Plans are contracts between discovery and execution.
Every step must be independently verifiable.
Cost estimates set expectations before spending begins.
</plan_as_contract>
