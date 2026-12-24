---
name: mission-control:pre-flight
description: Mission readiness gate — active mission scan + WHY/SMART hard block before opening any new mission
model: opus
---

# /mission-control:pre-flight

## Purpose

Prevent mission drift at the source: verify a real decision-gate goal and clear success criteria before any mission plan is created, because activity-phrased goals produce activity-tracking rather than outcome-achievement.

## Usage

```
/mission-control:pre-flight
/mission-control
```

Pre-flight is the **mandatory entry point** for all mission-control workflows. It runs on **opus** because goal framing and WHY validation require high-quality reasoning, not speed.

## When to Use

- Starting any new mission or goal
- User says "I want to…", "Help me…", "Let's build…", "My goal is…"
- Before any `/mission-control:discover` invocation

## Mode Detection

Check dispatch context for `automated: true` before proceeding.
- **Automated** (`automated: true`): Skip all `AskUserQuestion` calls. Use values from the dispatch context. Proceed through all steps without pausing for user input.
- **Interactive** (default): Engage Socratic dialogue at checkpoints as described in the workflow below.

**YOLO extension:** If `permission_mode: yolo`, skip steps 2 (active mission gate) and 4 (WHY/SMART hard block). Use WHY and completion criterion from dispatch context if provided; otherwise set both to `"automated — yolo mode"`. Proceed directly to step 5.

## Process Overview

1. **Read prior history** — `.mission-control/pre-flight.yaml` (silent, no output)
2. **Active mission gate** — list the `.mission-[0-9][0-9][0-9]/` folders with `find . -maxdepth 1 -type d -name '.mission-[0-9][0-9][0-9]'` through Bash; check each found directory's `execution-state.yaml` top-level `status` field.
   - **All missions complete** (`completed` or `aborted`): proceed silently to Step 3 — do not ask about existing missions, because none is active and so there is nothing to decide. Log: `"All prior missions complete. Starting pre-flight for new mission."` (no AskUserQuestion).
   - **An active mission exists** (`executing_dpo` or `paused_checkpoint`): ask: add DPO to existing OR new standalone mission? Surface-and-exit if DPO chosen. *(skip entire gate in automated/YOLO mode)*
   - **No missions found**: proceed silently to Step 3.
3. **Assess goal framing** — classify as decision-gate vs activity-phrased (silent, no output)
4. **WHY + SMART hard block** — ask for both in one question; validate; inline coaching if either fails (max 2 rounds); hard block until both pass *(skip in automated/YOLO mode)*
5. **Save state** — write `.mission-control/pre-flight.yaml` with goal, WHY, completion criterion, timestamp; also write per-mission copy to `.mission-NNN/pre-flight.yaml`
6. **Write context artifacts** — run `uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/lib/mission_history_writer.py" write-placeholder` and `uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/lib/mission_claude_md_writer.py" write` (non-fatal; see agent spec), then run `uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/lib/pre_flight.py" brains --root <repo_root>`, where `<repo_root>` is the current working directory, and show its `line` (never blocks)
7. **Route** — In automated mode: call `Skill("mission-control:discover", args='automated=true')` — forward the flag so the discoverer subagent receives it in its fresh context. In interactive mode: call `Skill("mission-control:discover")` — always Structured DPO

## WHY Statement Format (Sinek)

```
To [contribution to others] so that [lasting impact].
```

**Valid:** "To protect IP and working conditions so that the engagement can proceed without legal risk."

**Rejected:**
- No "so that" → structural failure
- "so that the work is done" → circular (restates activity as impact)
- Either clause < 3 meaningful words → too vague
- Focus on personal gain → not a WHY

## Completion Criterion Rules

**Valid:** "Both parties have signed the ICA and the kickoff is scheduled."

**Rejected:**
- Fewer than 5 words
- Vague phrases: "everything is done", "all done", "work is complete", "tasks are finished"
- Starts with a gerund: "Reviewing…", "Sending…", "Creating…"

## Inline Coaching Sub-flow

When validation fails, pre-flight coaches inline — **no separate agent or skill is needed**:

1. **Round 1**: Draft a candidate from the user's goal + conversation context. Confirm or refine.
2. **Round 2 (Socratic fallback)**: Ask one targeted question ("Who benefits most?"), synthesize into candidate, confirm.

Both WHY and completion criterion must pass before routing to discover.

## Output Artifacts

- `.mission-control/pre-flight.yaml` — goal, WHY statement, completion criterion, complexity, chosen approach, timestamp

## Transition

Routes to → `Skill("mission-control:discover", args='automated=true')` in automated mode; `Skill("mission-control:discover")` in interactive mode (always Structured DPO)

## Philosophy

<mission_clarity_first>
A mission that starts with an activity-phrased goal will track activities, not achieve outcomes.
The WHY statement and completion criterion are the immune system of the mission.
Pre-flight is the only moment where drift can be stopped before it starts.
</mission_clarity_first>
