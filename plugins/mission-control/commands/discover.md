---
name: mission-control:discover
description: Discover orchestration preferences and available plugins for achieving your goal
agent: discoverer
allowed-tools: Read(*), Glob(*), Grep(*), AskUserQuestion(*), Write(*), Skill(*), Task(*)
---

## Mode Detection

Check dispatch context for `automated: true` before proceeding.
- **Automated** (`automated: true`): Skip all `AskUserQuestion` calls. Use values from the dispatch context. Proceed through all steps without pausing for user input. Skip Steps 0, 1 (probing questions only), and 1.5.
- **Interactive** (default): Engage Socratic dialogue at checkpoints as described below.

## Execution Instructions

### Step 0: Assess Goal Clarity (internal — no output)

Read the goal from the conversation. Classify it as one of:

- **Specific**: names an exact artifact, module, endpoint, or behavior → skip to Step 1
- **Ambiguous**: vague verb without a target (e.g. "improve", "fix", "update" with no subject) → probe
- **Complex**: multiple unknowns, cross-cutting concerns, or strategic scope → probe

**If ambiguous or complex, and not in automated mode, you must call AskUserQuestion with 1-3 probing questions before generating any DPOs. In automated mode, skip probing questions and use the goal from the dispatch context.**

Synthesize questions specific to THIS goal — not generic ones. Focus on what's unknown:
1. **What exactly** needs to change (the specific target or artifact)
2. **What "done" looks like** (success criteria or acceptance conditions)
3. **Constraints** that shape DPO scope (timeframe, methodology, tech stack)

Use this format (adapt question, header, and options to the actual goal):

```json
{
  "questions": [
    {
      "question": "[Specific question about THIS goal — not generic]",
      "header": "Goal Scope",
      "multiSelect": false,
      "options": [
        {"label": "[Option A]", "description": "[What A means for DPO scoping]"},
        {"label": "[Option B]", "description": "[What B means for DPO scoping]"},
        {"label": "[Option C — I'll describe]", "description": "Let me clarify in my own words"}
      ]
    }
  ]
}
```

After receiving answers, incorporate them into the DPO plan. **Do not ask again, because the plan now holds the answers.**

---

### Step 0.5: Scan Installed Plugins (isolated subagent — no inline reads)

**Complete this step before any DPO is generated.**

Dispatch `Task(subagent_type="mission-control:discovery-scanner", ...)` passing the goal. The subagent scans the installed-plugin registry in its own context and returns a ranked `plugin:agent` shortlist (the candidate pool — it surfaces only installed agents). Do not read `installed_plugins.json` or any per-plugin `plugin.json` inline, because the subagent reads them in its own context to keep them out of this one.

**Assignment rule — STRICTLY ENFORCED:**
- The returned shortlist is the only pool you may draw from when assigning agents/plugins to DPOs.
- If no shortlist entry fits a DPO → assign `"direct execution (Claude)"` (`(native)`) as the fallback.
- Derive the `Plugins` column by splitting each `plugin:agent` ref on `:` and de-duplicating the plugin prefixes.

Await the result before Step 1.

---

### Step 1: Generate DPOs and display the plan

After clarification (if any) and plugin scan, create the DPO breakdown. **You must:**

**1. Display the DPO plan as a markdown table (not YAML). Use this exact 7-column format (see `skills/discover/SKILL.md` §"DPO Table Format" for column semantics and density guidance):**

```
## DPO Plan

| # | DPO | Objective | Duration | Agents | Plugins | Checkpoint |
|---|-----|-----------|----------|--------|---------|------------|
| 1 | Analyze Auth Module | Auth dependency map + coupling points + coverage documented | 1.5 hrs | `feature-dev:code-explorer` | feature-dev | No |
| 2 | Design DI Architecture | DI architecture decision documented; trade-offs validated against ≥2 frameworks | 3 hrs | `superpowers:brainstorm`<br>`+ value-ip:synthesizer`<br>`? architecture-assess:orchestrator` [if architectural conflicts] | superpowers, value-ip, architecture-assess | ⚠️ Review |
| 3 | Implement with TDD | Auth module passing all tests; coverage maintained | 3 hrs | `firework:run`<br>`+ superpowers:code-reviewer` | firework, superpowers | ⚠️ Review |
| 4 | Integration & Docs | E2E tests green; docs updated | 1 hr | `superpowers:code-reviewer`<br>`+ feature-dev:code-explorer` | superpowers, feature-dev | ⚠️ Review |

**Total:** 8.5 hours | **Est. Cost:** ~$2.10 | **Confidence:** 85%
```

> **Density reminder.** Row 1 demonstrates the simple-engineering case (single primary). Rows 2–4 demonstrate the multi-role default for non-trivial DPOs (primary + 1–3 sequential + 0–1 conditional). Pick the pattern for each row instead of defaulting every row to single-primary — see `skills/discover/SKILL.md` §"Density guidance" for when each pattern applies.

Show DPOs in markdown tables only, not in YAML or code block format.

**Required DPOs:** See `skills/dpo-framework/SKILL.md` → "Mandatory DPO Rules". Every mission includes the DA debate DPO (second-to-last) and the mission-summary DPO (final).

---

**3. In interactive mode, call AskUserQuestion immediately after showing the DPO table, with no text between the table and the call. In automated mode, skip this AskUserQuestion and auto-approve the DPO plan, then proceed directly to Step 1.5 (skip) and Step 2.**

```json
{
  "questions": [{
    "question": "Does this DPO plan look right for your goal?",
    "header": "Plan Approval",
    "multiSelect": false,
    "options": [
      {
        "label": "Approve — proceed to /mission-control:plan",
        "description": "This DPO breakdown is correct. Create the detailed execution plan."
      },
      {
        "label": "Explain a DPO",
        "description": "Tell me more about what one of these DPOs actually does."
      },
      {
        "label": "Adjust DPOs",
        "description": "I want to change the number, order, or scope of DPOs."
      },
      {
        "label": "Abort",
        "description": "Stop here. I will re-run discovery with a different goal."
      }
    ]
  }]
}
```

**If user approves:** Proceed to Step 1.5.
**If user selects "Explain a DPO":** Ask "Which DPO number would you like me to explain?" (1-indexed, matching the # column). Provide a plain-language description of that DPO's name, objective, assigned plugin, and expected output artifact. After explaining, re-surface the plan approval AskUserQuestion with the header "Plan Approval (continued)" and the same 4 options.
**If user adjusts:** Ask what they want to change, regenerate the DPO table, call AskUserQuestion again.
**If user aborts:** Stop execution and summarize what was discovered.

---

### Step 1.5: Orchestration Style Selection

*Run after DPO plan approval. **Skip entirely in automated mode** — default to `orchestration_style: sequential`. Always run this step in interactive mode — every plan needs an execution style.*

> **Offer every option:** Include all four options below regardless of your own dependency analysis or assessment of which DPOs can run in parallel, because dependency analysis for parallel execution happens at execution time (`execute.md` Step 1.5) — not here. Even if all DPOs appear sequential to you, the user must still be offered all Parallel options and can decide.

Count the DPOs in the approved plan. If total DPOs ≥ 2, ask how the user wants to execute:

**Call AskUserQuestion now with exactly these four options:**

```json
{
  "questions": [{
    "question": "How would you like to execute these DPOs?",
    "header": "Execution Style",
    "multiSelect": false,
    "options": [
      {
        "label": "Sequential — Milestone Reviews (Recommended)",
        "description": "Execute DPOs one at a time. Review checkpoint after each DPO. Best balance of control and speed."
      },
      {
        "label": "Parallel — Agent Teams",
        "description": "Spawn specialist Claude teammates for independent DPOs simultaneously. Fastest for parallel-eligible plans. Requires agent teams feature."
      },
      {
        "label": "Parallel — Git Worktrees",
        "description": "Run independent DPOs in isolated git worktrees. Safe parallelization with no file conflicts — ideal for code-heavy missions."
      },
      {
        "label": "YOLO — Fully Autonomous",
        "description": "Execute all DPOs without checkpoints. Fastest path, least control. Best for well-defined goals. NOTE: The mandatory Devil's Advocate Debate DPO (second-to-last) still requires ONE user interaction for adversarial peer review — this cannot be skipped even in YOLO mode. All other checkpoints are suppressed."
      }
    ]
  }]
}
```

Store the user's choice as `orchestration_style`:
- "Sequential — Milestone Reviews" → `sequential`
- "Parallel — Agent Teams" → `team` (proceed to Step 1.6)
- "Parallel — Git Worktrees" → `worktrees`
- "YOLO — Fully Autonomous" → `yolo`

If total DPOs = 1, skip this question and default to `orchestration_style: sequential`.

---

### Step 1.6: Agent Teams Availability Check

*Run only when user selects "Parallel — Agent Teams" in Step 1.5.*

**Check if the agent teams feature is enabled:**

Read both `~/.claude/settings.json` and `.claude/settings.json` (project-level if present). Look for:
```json
{ "env": { "CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS": "1" } }
```

**If agent teams IS enabled:** Confirm to user: "Agent Teams enabled — parallel DPOs will run as specialist teammates." Set `orchestration_style: team`. Proceed to Step 2.

**If agent teams is not enabled:** Show the onboarding guide below, then ask:

```json
{
  "questions": [{
    "question": "Agent Teams requires a settings update. How would you like to proceed?",
    "header": "Agent Teams Setup",
    "multiSelect": false,
    "options": [
      {
        "label": "Enable it — I'll update settings.json now",
        "description": "Add CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1 to your settings and use Parallel mode."
      },
      {
        "label": "Continue with Sequential instead",
        "description": "Use Sequential + Milestone Reviews for this mission. You can enable Agent Teams later."
      }
    ]
  }]
}
```

If user chooses to enable: Update `~/.claude/settings.json` to add `"CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS": "1"` under `env`. Confirm: "Agent Teams enabled. Set `orchestration_style: team`."

If user chooses Sequential: Set `orchestration_style: sequential`.

**Agent Teams Onboarding Guide:**
```
🚀 Agent Teams — Parallel Execution

Agent Teams lets Mission Control spawn specialist teammates — one per DPO —
to execute independent DPOs simultaneously.

To enable, add this to ~/.claude/settings.json:
{
  "env": {
    "CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS": "1"
  }
}

Or restart Claude Code after updating settings.json.

Note: Teammates inherit the lead's session permission mode. For smooth
parallel execution, run in acceptEdits mode before starting.
```

---

### Step 2: Save Discovery Results

After orchestration style is confirmed (or defaulting to `sequential` in automated mode), save the discovery to the assigned mission directory:

**Assign mission directory (required before writing YAML):**

First, read `.mission-control/pre-flight.yaml` and check for a `reuse_mission_directory` field. If present, use that value as `mission_directory` and **skip the directory scan entirely** — the existing mission directory must be preserved when re-validating. Do not create a new sequential directory, because the re-validated mission keeps the directory it already has.

If `reuse_mission_directory` is absent, scan the **repository root** for existing `.mission-NNN/` directories (pattern: `.mission-001`, `.mission-002`, etc.).
The scan must run from the git root — use `git rev-parse --show-toplevel` to find it; fall back to CWD if not in a git repo:
```bash
REPO_ROOT=$(git rev-parse --show-toplevel 2>/dev/null || pwd)
ls -d "$REPO_ROOT"/.mission-[0-9][0-9][0-9] 2>/dev/null | sort
```
Count the matches and set `mission_directory` to the **next sequential number** (zero-padded 3-digit).
- If `.mission-001` and `.mission-002` exist → assign `.mission-003`
- If no `.mission-NNN/` dirs exist → assign `.mission-001`
- Never use semantic names like `.gtm/`, `.re-evaluation/`, or the goal slug as a directory name, because the hooks and scripts look for mission files only under `.mission-NNN/`.

**Copy pre-flight state into the mission directory (required):**

Read `.mission-control/pre-flight.yaml` and write its contents verbatim to `{mission_directory}/pre-flight.yaml`. This creates the per-mission pre-flight snapshot so that mission-adapter, synthesizer-agent, and orchestrator read the WHY/SMART data scoped to THIS mission — not from the shared global file (which may be overwritten by a subsequent sub-mission's pre-flight). If `.mission-control/pre-flight.yaml` does not exist, skip this step silently.

**Write `{mission_directory}/discovery-{YYYYMMDD-HHmmss}.yaml`** (e.g., `.mission-001/discovery-20260122-182530.yaml`):

> **Automated mode:** The `automated` field must be `true` when `automated: true` is in the dispatch context. This durable file-based signal is required so the planner can chain to execute. Write the actual value for the current mode instead of copying the `false` example below literally.

> **Schema source of truth:** ADR-038 §"Discovery YAML schema" defines the canonical `agents:` block (primary / sequential / conditional). Populate that block from the **discovery-scanner shortlist returned in Step 0.5** (the only candidate pool — per ADR-060) by applying the assignment rule in Step 0.5, not from inline registry reads. Density rule lives in `skills/discover/SKILL.md` §"Density guidance". The example below is illustrative only — consult those two files for field-level requirements.

```yaml
goal: "[user's goal]"
created_at: "[ISO 8601 timestamp]"
automated: true   # REQUIRED true if automated mode; false if interactive
orchestration_style: "[sequential|team|worktrees|yolo]"
mission_directory: ".mission-001"  # Auto-assigned sequential number — NEVER use semantic names
dpos:
  # Example 1 — focused engineering DPO (single-primary is appropriate)
  - id: 1
    name: "Map auth module dependencies"
    objective: "Dependency graph produced; coupling points and test coverage documented"
    duration_hours: 1.5
    agents:
      primary:
        - ref: "feature-dev:code-explorer"
          plugin: "feature-dev"
          type: "agent"
          rationale: "Primary executor — code archaeology and dependency mapping"
      sequential: []
      conditional: []
    plugins_involved: ["feature-dev"]
    agent_count: 1
    plugin_count: 1
    primary_fallback: "direct execution (Claude)"
    checkpoint: false

  # Example 2 — strategy / design DPO (multi-role is the default for non-trivial DPOs)
  # See ADR-038 §"Discovery YAML schema" for the full multi-role example with sequential and conditional entries.
  # ... continue with remaining DPOs (mandatory: second-to-last = Devil's Advocate, last = Mission Summary)

plugins_scanned: [N]   # integer count from the discovery-scanner ## Scan summary line
total_dpos: [N]
estimated_duration_hours: [total]
estimated_cost_usd: [total]
confidence_pct: [N]
```

> **Field rename downstream:** Conditional entries use `condition:` here. The planner reads this and writes `trigger:` in `plugin_skills_to_invoke` per ADR-038 §"Field rename" — keep `condition:` in the discovery YAML, because the rename is the planner's step.

Do not narrate this write, because it is silent bookkeeping.

**Then immediately invoke the plan skill:**
- **Automated mode**: `Skill("mission-control:plan", args='automated=true')` — do not output "Run /mission-control:plan", because no second user turn is available.
- **Interactive mode**: `Skill("mission-control:plan")`

---

# /mission-control:discover

Discovers your orchestration preferences and scans installed plugins to recommend the best approach for achieving your goal.

## Usage

```bash
# Basic usage - agent will ask questions to understand your goal and preferences
/mission-control:discover "Refactor authentication module with dependency injection"

# With preferences specified
/mission-control:discover "Add user permissions" --control milestone --methodology TDD --optimize balanced

# Compare different approaches
/mission-control:discover "Fix bug in payment processing" --compare

# Dry run (discovery only, don't save)
/mission-control:discover "Implement caching layer" --dry-run
```

## What This Command Does

The `/mission-control:discover` command is your starting point for any goal. It:

1. **Understands Your Goal**: Asks clarifying questions to understand what you want to accomplish
2. **Discovers Your Preferences**: Learns how you like to work (control level, methodology, optimization)
3. **Scans Available Plugins**: Analyzes installed plugins and their orchestration capabilities
4. **Recommends Strategy**: Suggests the best plugins and orchestration approach with DPO breakdown
5. **Shows Alternatives**: Presents alternative approaches with cost/speed/quality trade-offs

## The Discovery Process

### Step 1: Goal Clarification

If your goal needs clarification, the agent will ask questions like:

- "What does 'refactor authentication' mean - modularize code, add new patterns, or improve security?"
- "Are there existing tests, or will tests need to be written?"
- "What's your target timeframe - hours, days, or weeks?"

### Step 2: Preference Discovery

The agent will ask about your preferences:

**Control Mode:**
- **Full Control**: Review every step (slower, maximum control)
- **Milestone Review**: Review at checkpoints (balanced) ✅ Recommended
- **YOLO Mode**: Run autonomously (fastest, less control)

**Methodology:**
- **Suggest for me**: Let mission-control recommend based on goal ✅ Recommended
- **Test-Driven Development (TDD)**: Write tests first
- **Domain-Driven Design (DDD)**: Focus on domain models
- **Behavior-Driven Development (BDD)**: Specify through examples

**Optimization:**
- **Balanced**: Good mix of speed, cost, quality ✅ Recommended
- **Speed**: Complete quickly (may cost more)
- **Cost**: Minimize token usage (may take longer)
- **Quality**: Maximum quality with reviews (slower, higher cost)

### Step 3: Plugin Discovery

The agent scans:

- **Installed plugins** in your Claude Code instance
- **Plugin capabilities**: What each plugin can do
- **Orchestration patterns**: How plugins can be coordinated
- **Available plugins**: Plugins not yet installed that could help

### Step 4: DPO Breakdown

Using the Navy SEALs Duration-Pathway-Outcome framework, your goal is broken into manageable milestones:

**Example DPO Breakdown for "Refactor auth module with DI":**

```yaml
DPO 1: Analyze Current Structure (1 hour)
  Pathway: Deep analysis of auth module dependencies
  Outcome: Understanding of coupling points and test coverage
  Plugin: feature-dev:code-explorer

DPO 2: Design DI Architecture (2 hours)
  Pathway: Collaborative design with Socratic method
  Outcome: Architecture decision and interface definitions
  Plugin: superpowers:brainstorm
  Checkpoint: Milestone Review ⚠️

DPO 3: Implement with TDD (3 hours)
  Pathway: Autonomous implementation with tests
  Outcome: DI-based auth module with passing tests
  Plugin: firework:run
  Checkpoint: Milestone Review ⚠️

DPO 4: Integration Testing (1 hour)
  Pathway: E2E tests and documentation
  Outcome: All tests green, docs updated
  Plugin: superpowers:code-reviewer
  Checkpoint: Milestone Review ⚠️
```

### Step 5: Recommendation

You receive:

- **Recommended orchestration strategy** with plugin-to-DPO mapping
- **Cost estimate**: Token usage and dollar cost
- **Time estimate**: Expected duration
- **Quality assessment**: Expected outcome quality
- **Alternative approaches**: YOLO mode, parallel worktrees, ultra-control
- **Cost/Speed/Quality matrix**: Trade-offs visualized

## Output

Discovery results are saved to:

- `.mission-NNN/discovery-{timestamp}.yaml` - Machine-readable format (per-mission directory; `NNN` is the zero-padded sequential mission number)
- `.mission-NNN/discovery-{timestamp}.md` - Human-readable report (same per-mission directory)

## Example Output

```markdown
# Mission Control - Discovery Results

## Your Goal
"Refactor authentication module with dependency injection"

## Your Preferences
- Control Mode: Milestone Review
- Methodology: TDD
- Optimization: Balanced

## Recommended Orchestration Strategy

**Primary Pattern:** Sequential DPOs with Milestone Reviews

### DPO Breakdown

**DPO 1: Analyze Auth Module** (1 hour)
- Pathway: Deep codebase analysis of auth dependencies
- Outcome: Understanding of coupling, test coverage, refactoring scope
- Plugin: feature-dev:code-explorer (full control)
- Reason: Best for deep architecture analysis
- Estimated: 50K tokens, $0.25

**DPO 2: Design DI Architecture** (2 hours)
- Pathway: Collaborative design with Socratic questioning
- Outcome: Architecture decision made, interfaces defined
- Plugin: superpowers:brainstorm (full control)
- Reason: Socratic method ensures sound design decisions
- Checkpoint: ⚠️ Milestone Review
- Estimated: 75K tokens, $0.38

**DPO 3: Implement with TDD** (3 hours)
- Pathway: Autonomous TDD implementation with QA review
- Outcome: DI-based auth module, all tests passing
- Plugin: firework:run (milestone review)
- Reason: Autonomous TDD with built-in quality gates
- Checkpoint: ⚠️ Milestone Review
- Estimated: 200K tokens, $1.00

**DPO 4: Integration & Documentation** (1 hour)
- Pathway: E2E tests and doc updates
- Outcome: Tests green, docs updated, ready for production
- Plugin: superpowers:code-reviewer (milestone review)
- Reason: Final quality gate before merge
- Checkpoint: ⚠️ Milestone Review
- Estimated: 50K tokens, $0.25

### Total Estimate
- Duration: 7 hours
- Cost: $1.88
- Quality: High
- Confidence: 85%

## Alternative Approaches

### 🚀 YOLO Mode (Fastest)
**Strategy:** Fully autonomous with ralph-loop

**Pros:**
- No interruptions, runs to completion
- Fastest path to done
- Good for well-defined goals

**Cons:**
- Less control over decisions
- Higher cost if it goes off track
- Requires bypassPermissions mode

**Estimate:** $3.50, 2-4 hours, Medium-High quality

### 🌳 Parallel Worktrees (Scalable)
**Strategy:** Parallel implementation in isolated branches

**Pros:**
- DPOs 1-2 can run in parallel with DPO 3-4
- Safe isolation in separate branches
- Faster overall execution

**Cons:**
- More complex git management
- Requires merging branches afterward
- Higher upfront cost

**Estimate:** $2.50, 1-2 hours (parallel), High quality

### 🎯 Ultra Control (Maximum Learning)
**Strategy:** Review every decision with full control

**Pros:**
- Maximum control and learning
- Lower risk of wrong implementation
- Best for learning new patterns

**Cons:**
- Slower due to many checkpoints
- Requires more time from you
- Higher time investment

**Estimate:** $1.20, 5-6 hours, Very High quality

## Cost vs Speed vs Quality Matrix

| Approach          | Cost   | Time     | Quality    | Control      |
|-------------------|--------|----------|------------|--------------|
| Recommended       | $1.88  | 2-3 hrs  | High       | Milestone    |
| YOLO Mode         | $3.50  | 1-2 hrs  | Med-High   | None         |
| Parallel Worktree | $2.50  | 1-2 hrs  | High       | Milestone    |
| Ultra Control     | $1.20  | 5-6 hrs  | Very High  | Full         |

## Plugins Discovered

### Installed (4 plugins matched)
- **superpowers**: brainstorming, TDD, code review, plan execution
- **firework**: TDD workflows, autonomous implementation, QA
- **feature-dev**: code exploration, architecture analysis
- **git**: worktree management for parallel development

### Available Not Installed (1 plugin)
- **playwright**: E2E testing and browser automation
  - Would help: Integration testing in DPO 4
  - Source: Claude Code marketplace

## Next Steps

1. ✅ Review this orchestration plan
2. Adjust preferences if needed: `/mission-control:discover [goal] --control [mode]`
3. Proceed with `/mission-control:plan` to create detailed execution plan (v0.2)
4. Execute with `/mission-control:execute` (v0.3)

---

**Mission Control** - Your intelligent mission commander
```

## Command Options

### `--control <mode>`

Override control mode preference without interactive prompt.

```bash
/mission-control:discover "refactor auth" --control yolo
/mission-control:discover "add feature" --control milestone
/mission-control:discover "fix bug" --control full
```

### `--methodology <method>`

Override methodology preference.

```bash
/mission-control:discover "refactor auth" --methodology TDD
/mission-control:discover "add API" --methodology DDD
/mission-control:discover "add tests" --methodology BDD
```

### `--optimize <goal>`

Override optimization preference.

```bash
/mission-control:discover "urgent hotfix" --optimize speed
/mission-control:discover "exploratory work" --optimize cost
/mission-control:discover "production feature" --optimize quality
/mission-control:discover "regular feature" --optimize balanced
```

### `--compare`

Show all alternatives side-by-side for comparison.

```bash
/mission-control:discover "refactor module" --compare
```

### `--dry-run`

Discovery only; results are not saved.

```bash
/mission-control:discover "experiment with approach" --dry-run
```

## When to Use This Command

**Always use `/mission-control:discover` before starting a goal when:**

- You have a complex multi-step goal
- You're unsure which plugins to use
- You want to compare different approaches
- You want to optimize for cost, speed, or quality
- You're new to Claude Code plugins
- You want to understand orchestration trade-offs

**Skip `/mission-control:discover` when:**

- You know exactly which plugin to use
- The task is simple and single-step
- You're already mid-workflow with a specific approach
- You just want to explore code (not make changes)

## Integration with Future Commands

Discovery results feed into:

- `/mission-control:plan` (v0.2) - Creates detailed execution plan from discovery
- `/mission-control:execute` (v0.3) - Executes the orchestrated plan
- `/mission-control:monitor` (v0.4) - Tracks progress against DPOs

## Tips for Best Results

1. **Be specific about your goal**: "Refactor auth with DI" better than "improve code"
2. **Mention constraints**: "Refactor auth in 2 hours" helps with time-based optimization
3. **State methodology if you have one**: Saves time in discovery
4. **Compare approaches**: Use `--compare` to see all options
5. **Save discoveries**: Reference `.mission-NNN/discovery-*.yaml` files later (per-mission directories — see `## Output` above)

## Philosophy

Mission Control believes in:

- **Transparency**: You should understand why plugins were chosen
- **Choice**: You decide the approach, we provide options
- **Learning**: Discovery helps you understand orchestration patterns
- **Efficiency**: Optimize based on your priorities (cost/speed/quality)
- **Adaptation**: Re-discover if your goals or constraints change

---

**Need help?** Run `/mission-control:discover "help me understand how to use Mission Control"`
