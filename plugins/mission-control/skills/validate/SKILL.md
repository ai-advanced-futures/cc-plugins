---
name: mission-control:validate
description: DPO state reconciliation — detects and resolves GHOST/ORPHAN DPOs, reconciles execution-state.yaml before resuming
---

# mission-control:validate

Validates DPO completion state by cross-referencing `execution-state.yaml` against disk artifacts.
Resolves GHOST DPOs (state claims complete, no artifacts) and ORPHAN DPOs (artifacts exist, state says incomplete).

## When to Use
- User explicitly invokes `/mission-control:validate` at any time during a mission
- Automatically called by `mission-control:resume` before handing to execute (fast-path: no-op if all DPOs are CONSISTENT or PENDING)
- After a session interruption where the state may have diverged from disk

## Behavior
- Reads `execution-state.yaml` from the active `.mission-NNN/` directory
- Classifies each DPO as CONSISTENT, GHOST, ORPHAN, or PENDING
- Proposes state flips for GHOST and ORPHAN cases (user confirmation in interactive mode; `decision-agent` Resolver 3 in automated/YOLO mode)
- Writes reconciled `execution-state.yaml` and regenerates `MISSION-LEDGER.md`
- Dispatches `mission-adapter` to re-assess the remaining plan given confirmed completions
- Surfaces `mission-assessment.md` to user (or auto-applies in YOLO mode)
