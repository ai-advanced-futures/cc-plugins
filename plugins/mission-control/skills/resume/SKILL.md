---
name: mission-control:resume
description: Resume an active mission — use when user wants to continue an in-progress mission
---

# Resume Mission

Resumes an active mission from its last checkpoint. Use this skill when:
- The user says "resume mission", "continue mission", "pick up where we left off"
- A session was interrupted and the user wants to continue

## When to Use
- Active `.mission-NNN/` directory exists with non-completed status
- User explicitly invokes `/mission-control:resume`

## Behavior
- Reads `execution-state.yaml` from the latest mission directory
- Presents mission status summary
- Automatically runs `mission-control:validate` before resuming (fast-path: no-op if all DPOs are CONSISTENT or PENDING — checks both `.done` flag and summary file existence)
- Delegates to `mission-control:execute`. Execute runs `dpo_step.py begin`, then `next_wave.py next`, then `step --reissue` for each DPO under `running` or `owed`. A start that was out when the session stopped is given again as a new attempt.

## If No Active Mission
Guides user to `/mission-control:start` to begin a new mission.

## Exhaustion-Path UX (ADR-027, §5.11)

When resuming a mission whose last DPO has `outcome_achieved: false` AND `failure_reason: "remediations_unverified"`:

1. Read the failed verifications from the DPO's validate stage-signal.
2. Render each failed finding with its verification type and pattern.
3. Present AskUserQuestion with three actions:

   **Action 1: Retry with stronger lifecycle_mode**
   - Ratchet the DPO's mode to the next-stronger value (respecting I-2 monotonicity; user downgrade exception does not apply here)
   - Reset the DPO lifecycle state to `devils-advocate`
   - Re-dispatch the DPO: follow the **Re-dispatch Protocol** of `${CLAUDE_PLUGIN_ROOT}/agents/orchestrator.md`. Its Phase A writes the descriptor with `dpo_descriptor.py materialize` before the dispatch.

   **Action 2: Accept residual risk**
   - Display the verbatim confirmation:
     > "Accepting residual risk weakens the lifecycle contract for DPO <index>. Mission outcome may be compromised. Continue? (y/N)"
   - On `y`: set `dpo_overrides[N].weakens_contract = true`, mark DPO `outcome_achieved: true` with `residual_risk_accepted: true`, persist to execution-state, proceed to next DPO
   - Emit telemetry event `dpo_residual_risk_accepted`

   **Action 3: Abort DPO**
   - Mark the DPO `aborted: true`
   - Halt mission; offer to re-plan from the aborted DPO

This is the single resume-time UX surface for exhaustion handling. No silent acceptance.
