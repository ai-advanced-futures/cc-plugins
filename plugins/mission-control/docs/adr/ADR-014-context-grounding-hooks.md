# ADR-014: In-Flight Context Grounding via Hook Injection

**Status:** Accepted
**Date:** 2026-03-25
**Deciders:** LFA

## Context

During long Claude Code sessions, Claude drifts from the mission-control orchestrator
and works on tasks directly. The root cause: `mission-detect.sh` (UserPromptSubmit)
silently exited for `executing_dpo` status (added in v3.5.0 to "avoid noise").
This removed all grounding context from every Task call during active DPO execution.

Additionally, `write-heartbeat.sh` used a legacy path (`.mission-control/state`) that
never matched modern missions (`.mission-NNN/`), so the heartbeat liveness system
has never worked.

## Decision

1. **Fix the silent exit (BF-2):** Replace with dynamic grounding block injection via
   `hook_mission_grounding.py`. Content changes per call (DPO#, timestamp) to prevent
   habituation.

2. **Fix the heartbeat path (BF-1):** Update `write-heartbeat.sh` to use `.mission-NNN/`
   glob matching. Add Tier 2 check-in cadence (every 3rd Task call).

3. **Add session anchors (HE-2):** `session-start.sh` writes `.session-started`;
   orchestrator writes `.session-grounded`. Mismatch → HIGH drift confidence.

4. **Extract logic to testable module (LM-1):** `hook_mission_grounding.py` follows the
   `hook_session_recovery.py` pattern — pure Python, testable, called as subprocess.

## Consequences

- Three-tier sitrep model: Silent (Tier 1, PostToolUse), Check-in (Tier 2, PreToolUse/3rd),
  Alert (Tier 3, UserPromptSubmit + drift detected)
- All hook failures remain fail-open (hooks never block Claude Code)
- Dynamic content prevents habituation to repeated static grounding text
