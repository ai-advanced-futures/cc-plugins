---
name: mission-control:cleanup
description: Scan repo for malformed mission-control state and archive stale/broken missions
---

# /mission-control:cleanup

Scans the repository for mission-control state that violates ADR-008 invariants, presents a
health report, and archives stale or broken missions with user confirmation.

## When to Use

- Unexpected `.mission-control/` directories or stale state files are cluttering the repo
- Hook banners appear for missions that seem to be missing
- Session-start shows a resume banner for a mission you already completed
- You want a clean slate before starting a new mission
- CI is failing due to leftover mission state

## What It Scans (10 ADR-008 Conditions)

1. Missing `MISSION-LEDGER.md`
2. Invalid status value in `execution-state.yaml` (not in `EXECUTING|COMPLETE|PAUSED|FAILED`)
3. Broken DPO ordering (gaps in sequential numbering)
4. Misplaced state files (outside `.mission-NNN/` canonical path)
5. Deprecated pre-flight fields in `execution-state.yaml`
6. Activity-phrased directory names (e.g., `.mission-writing-the-docs/` instead of outcome-named)
7. Orphaned `.heartbeat` files with no matching `execution-state.yaml`
8. Stale `.mission-interrupted` markers older than 7 days
9. Missions with status `EXECUTING` but heartbeat stale >24 hours
10. Empty or zero-byte `execution-state.yaml`

## Behavior

1. Scans all `.mission-NNN/` directories in the current working directory
2. Presents a health report listing each violation with severity (critical/warning/info)
3. **Archives, after explicit user confirmation**: it copies each mission or file to `.mission-archive/` and then removes the original, so the work stays recoverable
4. Reports the archive paths so work is always recoverable

## Safety

This command is safe to run at any time. It will not modify any active mission state
without your explicit confirmation. When in doubt, run it — it's read-only until you approve.

## See Also

- `/mission-control:recover` — to re-ground a drifted session without archiving
- `/mission-control:start` — to begin a fresh mission after cleanup
