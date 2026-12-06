---
name: mission-control:recover
description: Diagnose mission drift and re-ground the current Claude Code session
agent: recover-agent
allowed-tools: Read(*), Write(*), Bash(*)
---

# /mission-control:recover

Diagnoses the current session state, computes drift confidence, and re-injects
grounding context to re-establish mission-control as the DPO leader.

## When to Use

- You suspect Claude is working outside the DPO framework
- The session has been running for a long time without explicit DPO progress
- Hooks appear to have been silent
- You want to confirm the session is grounded before continuing

## What It Does

1. Reads `execution-state.yaml` from the most recent `.mission-NNN/` directory
2. Computes drift confidence (HIGH / MEDIUM / LOW / NONE / UNKNOWN)
3. Prints a sitrep: current DPO, goal, progress, drift score
4. If drift detected: injects a full re-engagement block with Skill invocation
5. If clean: confirms the session is grounded

## Output

```
MISSION SITREP [14:32 UTC]
DPO: 3 | Progress: 2/6 (33%)
Goal: Build the authentication layer
Drift: NONE

Session is grounded. Continue with DPO-3.
```

## Note

This command does not replace `/mission-control:resume`. Resume is for sessions
that were paused. Recover is for detecting and fixing active drift.
