---
name: mission-control:cleanup
description: Scan repo for malformed mission-control state and archive stale/broken missions
agent: cleanup-agent
allowed-tools: Read(*), Write(*), Bash(*), AskUserQuestion(*)
---

Scan this repository for mission-control state that violates ADR-008 invariants (misplaced files, malformed DPO ordering, invalid status values, deprecated fields, activity-phrased directory names), then prompt the user before archiving anything.
