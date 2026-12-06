---
name: mission-control:recover
description: Re-ground the session to the active mission — use when Claude has drifted off-mission or context was compacted
---

# /mission-control:recover

Re-reads mission state and emits a full SITREP to re-establish the DPO execution context.

## When to Use

- Claude seems to have forgotten the active mission or is working outside the DPO framework
- The session was compacted (context window limit hit) and the resume banner didn't fire
- You see the `UserPromptSubmit` hook injecting HIGH drift warnings
- A long session has drifted away from the original goal
- User says: "re-ground", "what's the mission status", "remind me where we are"

## What It Does

1. Finds the latest `.mission-NNN/` directory
2. Reads `execution-state.yaml` — goal, current DPO, progress, last step
3. Reads `.heartbeat` for last known activity timestamp
4. Computes drift confidence (HIGH / MEDIUM / LOW / NONE) from session anchors
5. Emits a structured SITREP and re-injects the execution context

## Automatic Triggers

The `UserPromptSubmit` hook (`mission-detect.sh`) calls `hook_mission_grounding.py` on every
user prompt during an active mission. When drift confidence is HIGH (session was compacted
without re-grounding), the hook injects context that directs Claude to invoke this command.

## Drift Confidence Levels

| Level | Cause | Action |
|-------|-------|--------|
| HIGH | `.session-started` newer than `.session-grounded` | Context compacted — full re-ground required |
| MEDIUM | `.heartbeat` stale (>30 min) | Session interrupted — verify DPO state |
| LOW | No `.session-grounded` file | The orchestrator might not have started the DPO |
| NONE | All signals healthy | Normal operation |

## If No Active Mission

Tells the user no active mission exists and suggests `/mission-control:start`.

## See Also

- `/mission-control:execute` — to resume execution after re-grounding
- `/mission-control:cleanup` — to archive broken or stale mission state
