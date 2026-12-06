---
name: mission-control:discover
description: Discover orchestration preferences and available plugins, then generate a DPO-structured mission plan
---

# /mission-control:discover

## Purpose

Translate a goal into a structured DPO mission plan with plugin assignments because ambiguous goals without clear milestones lead to scope creep and abandoned projects.

## Usage

```
/mission-control:discover
/mission-control:discover --discovery discovery-20260122.yaml   # Load specific file
```

## When to Use

- After `/mission-control:pre-flight` completes — pre-flight is required before discover
- When you need to map available plugins to specific DPO phases
- User wants a structured mission plan before execution

## Mode Detection

Check dispatch context for `automated: true` before proceeding.
- **Automated** (`automated: true`): Skip all `AskUserQuestion` calls. Use values from the dispatch context. Proceed through all steps without pausing for user input.
- **Interactive** (default): Engage Socratic dialogue at checkpoints as described in the workflow below.

**YOLO extension:** If `permission_mode: yolo`, skip steps 1 (goal-clarity probing questions), 3 (constraint question), and 8 (plan approval). Use goal from dispatch context (fallback: "achieve user's complex goal"). Default constraints: agile methodology, milestone_review control mode, balanced optimization. Auto-approve the generated DPO plan and proceed to step 9.

## Process Overview

0. **Goal framing check** — verify the goal is decision-gate, not activity-phrased; if activity-phrased, surface the issue and route back to pre-flight *(skip in automated/YOLO mode)*
1. **Assess goal clarity** — classify as Specific / Ambiguous / Complex; probe with 1–3 questions if needed *(skip probing questions in automated/YOLO mode)*
2. **Scan installed plugins (isolated subagent)** — dispatch `Task(subagent_type="mission-control:discovery-scanner", ...)` passing the goal. The subagent runs the registry scan in its own context and returns a ranked `plugin:agent` shortlist. Derive the `Agents` column from the shortlist refs; derive the `Plugins` column by splitting each ref on `:` and de-duplicating the plugin prefixes. Do not read the registry inline, because the subagent runs the scan in its own context to keep the registry out of yours. *(Same in interactive and automated mode.)*
3. **Probe for constraints** — ask ONE synthesized question: methodology, control mode, optimization target *(skip in automated/YOLO mode — use defaults)*
4. **Generate DPOs** — 3–6 milestones in a markdown table (see "DPO Table Format" section below for the canonical 7-column layout and density guidance).
5. **Sequential directory numbering** — assign `.mission-NNN/` (zero-padded 3-digit) before saving
6. **Mandatory DPOs** — second-to-last = Devil's Advocate Debate; final = Mission Summary (`mission-summary.md`)
7. **Save discovery** — write `discovery-{timestamp}.yaml` with full DPO plan, approach, constraints; if in automated mode, also write `automated: true` in the YAML so the planner has a durable file-based signal at step 1
8. **Request approval** — display plan as markdown table, call `AskUserQuestion` for plan approval *(skip in automated/YOLO mode — auto-approve)*
9. **On approval** — call `Skill("mission-control:plan")` *(if automated mode: call `Skill("mission-control:plan", args='automated=true')` — forward the flag in args so the planner subagent receives it in its fresh context; if interactive: call without args)*

## Step 0 — Goal Framing Check

**Activity-phrased goals are rejected before planning begins:**

| Signal | Example | Action |
|--------|---------|--------|
| Gerund lead ("Reviewing…", "Sending…") | "Reviewing contracts with Jason" | Surface issue → route to pre-flight |
| Task named as goal ("Complete the report") | "Complete the onboarding checklist" | Surface issue → route to pre-flight |
| No verifiable success state (ambiguous) | "Help me with Jason" | Classify as DECISION_GATE safe default — probe for success state in Step 1 |

**If goal passes framing check:** proceed to step 1.

**If goal is activity-phrased:** output exactly:

```
This goal describes an activity, not an outcome. Activities don't have a natural completion point — they just stop.

Goal received: "[their goal]"

To prevent mission drift, let's reframe this as a decision-gate goal. Call `/mission-control:pre-flight` to set a WHY statement and completion criterion before we plan.
```

Then stop. Do not generate DPOs for an activity-phrased goal, because it would produce an activity-tracking plan (see Goal Framing Gate below).

## DPO Table Format

| # | DPO | Objective | Duration | Agents | Plugins | Checkpoint |
|---|-----|-----------|----------|--------|---------|------------|
| 1 | ... | ...       | 1–2 hrs  | ...    | ...     | ...        |

**Agents column** — every DPO must complete the full primary → sequential → conditional analysis:
- Primary (required, exactly one): `plugin-name:agent-name` — the principal executor
- Sequential (default for non-trivial DPOs, 0–4 entries): `+ plugin-name:agent-name` — augments, validates, or challenges primary output, in sequence
- Conditional (situational, 0–2 entries): `? plugin-name:agent-name [if <condition>]` — fires on specific trigger
- Skills use the same colon format: `plugin-name:skill-name`
- No installed match: `(native)` — direct Claude execution

**Density guidance — match agent density to DPO complexity:**
- **Single-primary** is appropriate only for focused engineering DPOs with one tool sufficient (e.g., "explore one module", "run one migration", "reproduce a bug"). Sequential/conditional are empty.
- **Multi-role is the standard** for strategy, design, multi-criteria validation, and security-sensitive DPOs. These typically warrant 2–4 sequential agents (different framework lenses, validation passes, or augmentation steps) and 0–2 conditional agents (fallback paths, escalation triggers).
- If you find yourself defaulting to single-primary for a non-trivial DPO, you are likely under-leveraging installed plugins. Re-examine the discovery-scanner shortlist for augmenters.

**Plugins column** — comma-separated installed plugin names involved in this DPO, e.g. `thinktank, value-ip`

**Example rows — match the canonical pattern:**

Simple engineering DPO (single-primary is appropriate):
| 1 | Map auth dependencies | Dependency graph + coupling points + coverage documented | 1.5 hrs | `feature-dev:code-explorer` | feature-dev | — |

Strategy / design DPO (multi-role is the standard):
| 2 | MCP Topology Decision | Topology selected; trade-offs validated against ≥2 frameworks | 3 hrs | `data-strategy:platform-auditor`<br>`+ value-ip:synthesizer`<br>`? architecture-assess:orchestrator` [if topology conflicts] | data-strategy, value-ip, architecture-assess | ⚠️ Review |

## Mandatory DPO Rules

**Rule 1 — Devil's Advocate DPO (second-to-last)**: Adversarial peer review using `thinktank:debate` if installed, otherwise direct Claude adversarial self-review. Cannot be skipped.

**Rule 2 — Mission Summary DPO (final)**: Produces `mission-summary.md` in `.mission-NNN/`. No exceptions.

## Output Artifacts

- `.mission-NNN/discovery-{timestamp}.yaml` — full DPO plan, plugin assignments, approach, constraints

## Transition

Completes → `/mission-control:plan` (on approval)

### Execution Handoff Gate (v3.23.0+)

After saving discovery artifacts, the discoverer agent asks whether to run
`/mission-control:execute` now (deterministic gate; replaces v3.22.0's prose
"run execute next" reminder). On "Yes", the agent invokes the execute skill
directly; on "later", a `pending-execute.flag` breadcrumb is written for the
SessionStart hook to surface in subsequent sessions.

## Philosophy

### Plugin Determinism

Only assign plugins that are actually installed.
The discovery-scanner subagent reads the registry; only assign agents/plugins it surfaced. Never assume a plugin exists, because deterministic plugin assignment prevents phantom dependencies.

### Mandatory Review

Devil's Advocate DPO is the immune system of the mission.
Never skip it, not even in YOLO mode, because it catches wrong assumptions before they become artifacts.

### Goal Framing Gate

A discovery that starts with an activity-phrased goal will produce an activity-tracking plan.
Step 0 exists because pre-flight can be bypassed — the framing check is the last line of defense.
