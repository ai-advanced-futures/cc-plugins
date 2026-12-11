---
name: mission-control:plan
description: Create detailed execution plan from discovery recommendations
agent: planner
allowed-tools: Read(*), Write(*), AskUserQuestion(*), Skill(*)
---

## Mode Detection

Check dispatch context for `automated: true` before proceeding. Also check skill invocation args — if args contain `automated=true`, treat as automated mode (args take precedence).
- **Automated** (`automated: true`): Skip all `AskUserQuestion` calls. Auto-select "Recommended" approach. After writing plan files, re-read the discovery YAML and check for `automated: true`, then immediately call `Skill("mission-control:execute", args='automated=true')` — do not output "Run /mission-control:execute", because no second user turn is available.
- **Interactive** (default): Engage the user for approach selection and plan review as described below.

# /mission-control:plan

Creates a detailed, executable plan from discovery recommendations. Transforms high-level DPO strategies into step-by-step instructions with verification criteria, checkpoints, and cost tracking.

## Usage

```bash
# Plan from most recent discovery
/mission-control:plan

# Plan from specific discovery file
/mission-control:plan --discovery discovery-20260122-182530.yaml

# Plan with specific approach
/mission-control:plan --approach recommended
/mission-control:plan --approach yolo
/mission-control:plan --approach parallel

# Plan with custom name
/mission-control:plan --name refactor-auth-phase1

# Dry run (show plan outline, don't save)
/mission-control:plan --dry-run
```

## What This Command Does

The `/mission-control:plan` command takes discovery results and creates a comprehensive execution plan:

1. **Loads Discovery Results**: Reads the recommended strategy from `/mission-control:discover`
2. **Selects Approach**: User chooses which orchestration approach to plan for
3. **Expands DPOs**: Breaks each DPO into 3-8 actionable steps
4. **Defines Verification**: Specifies how to verify each step and DPO outcome
5. **Sets Checkpoints**: Creates review points at milestones
6. **Maps Dependencies**: Shows what depends on what
7. **Tracks Costs**: Breaks down time and cost estimates by step
8. **Generates Plan**: Creates both human-readable (Markdown) and machine-readable (YAML) plans

## Planning Process

### Step 1: Load Discovery

The planner reads your most recent `/mission-control:discover` output or asks which discovery to use.

**What it loads:**
- Your goal description
- User preferences (control mode, methodology, optimization)
- Recommended orchestration strategy
- DPO breakdown with plugin assignments
- Alternative approaches with trade-offs

### Step 2: Select Approach

You choose which approach from discovery to plan for:

**Available Approaches:**
- **Recommended** ✅ - The balanced approach suggested by discovery
- **YOLO Mode** - Fully autonomous execution
- **Parallel Worktrees** - Parallel execution in isolated branches
- **Ultra Control** - Maximum human oversight

**Example:**
```yaml
Available Approaches:

1. Recommended (Milestone Review)
   - Duration: 7 hours → 8.4 hours (with buffer)
   - Cost: $1.88 → $2.44 (with buffer)
   - Control: Review at each DPO
   - Quality: High

2. YOLO Mode
   - Duration: 2-4 hours
   - Cost: $3.50
   - Control: None (fully autonomous)
   - Quality: Medium-High

3. Parallel Worktrees
   - Duration: 1-2 hours (parallel execution)
   - Cost: $2.50
   - Control: Review at milestones
   - Quality: High
```

### Step 3: Expand Each DPO

For each DPO in the selected approach, the planner creates detailed steps.

**Example DPO Expansion:**

```markdown
## DPO 2: Design DI Architecture (2 hours → 2.4 hours with buffer)

**Plugin:** superpowers:brainstorm
**Cost:** $0.38

### Steps

#### Step 2.1: Review Analysis Findings (10 min)
- **Action:** Read architecture diagram and coupling points from DPO 1
- **Verification:** Understanding confirmed, ready to proceed
- **Cost:** $0

#### Step 2.2: Research DI Patterns (20 min)
- **Action:** Review constructor injection, setter injection, interface injection
- **Verification:** 3 patterns documented with pros/cons
- **Cost:** $0

#### Step 2.3: Brainstorm DI Pattern (30 min, $0.25)
- **Action:** Run `/superpowers:brainstorm "Design DI pattern for auth module"`
- **Inputs:** Architecture diagram, coupling points, pattern research
- **Verification:** Pattern selected with justification
- **Cost:** $0.25

#### Step 2.4: Define Interfaces (30 min, $0.13)
- **Action:** Create IAuthService, IAuthMiddleware, IAuthUtils interfaces
- **Command:** Use code generation to create TypeScript interfaces
- **Verification:** 3 interface files created with proper exports
- **Cost:** $0.13

#### Step 2.5: Design Container Structure (20 min)
- **Action:** Design DI container configuration
- **Verification:** Container structure documented
- **Cost:** $0

#### Step 2.6: Review Design (10 min)
- **Action:** Present design for stakeholder approval
- **Verification:** Design approved and documented
- **Cost:** $0

### Checkpoint: Milestone Review
**Review Time:** 10 minutes

**Questions:**
- Is the DI pattern appropriate?
- Are interfaces complete?
- Is container structure sound?
- Ready to proceed with implementation?

**Artifacts to Review:**
- `di_pattern_selection.md`
- `src/auth/interfaces/*.ts`
- `container_structure.md`

**Decisions:**
- ✅ Continue → Proceed to DPO 3 (Implementation)
- 🔄 Revise → Adjust design
- 🔀 Pivot → Try different pattern
- ⛔ Abort → Stop execution

### Outcome Verification
- [ ] DI pattern selected and justified
- [ ] 3 interfaces defined in code
- [ ] Container structure documented
- [ ] Design reviewed and approved
```

### Step 4: Define Verification

For every step and DPO, the planner specifies how to verify completion.

**Verification Methods:**

1. **File Exists and Contains**
   ```yaml
   verification:
     method: "file_exists_and_contains"
     files:
       - path: "src/auth/interfaces/IAuthService.ts"
         contains: "interface IAuthService"
       - path: "src/auth/interfaces/IAuthMiddleware.ts"
         contains: "interface IAuthMiddleware"
   ```

2. **Command Output**
   ```yaml
   verification:
     method: "command_output"
     command: "npm test src/auth"
     success_criteria: "All tests passing"
     regex: "\\d+ passing"
   ```

3. **Artifact Created**
   ```yaml
   verification:
     method: "artifact_created"
     artifacts:
       - "architecture_diagram.md"
       - "coupling_points.md"
     location: ".mission-control/artifacts/"
   ```

4. **Manual Confirmation**
   ```yaml
   verification:
     method: "manual"
     question: "Have you reviewed and approved the design?"
     required: true
   ```

### Step 5: Set Checkpoints

The planner defines when to pause for review based on control mode.

**Checkpoint Types:**

- **Milestone Review** - After each DPO (recommended)
- **Decision Point** - When multiple paths exist
- **Quality Gate** - Before critical/risky operations
- **Cost Gate** - Before expensive operations

**Example Checkpoint:**
```yaml
Checkpoint: After DPO 2 (Design Complete)
  Type: milestone_review
  Duration: 15 minutes

  Review Questions:
    - Is the DI pattern appropriate for this codebase?
    - Are the interfaces complete and correct?
    - Is the container structure sound?

  Artifacts:
    - di_pattern_selection.md
    - src/auth/interfaces/*.ts
    - container_structure.md

  Decisions:
    - Continue: Proceed to implementation
    - Revise: Adjust design
    - Pivot: Try different approach
    - Abort: Stop execution

  Quality Gates:
    - All interfaces defined: REQUIRED
    - Pattern selection justified: REQUIRED
    - Stakeholder approval: REQUIRED
```

### Step 6: Map Dependencies

The planner shows what depends on what and identifies parallelization opportunities.

**Dependency Graph:**

The `depends_on` field in each DPO lists IDs of DPOs that must complete first. DPOs with `depends_on: []` are independent and can run in parallel, in one wave (see `/mission-control:execute`).

```yaml
DPO 1: Analyze Auth Module
  depends_on: []
  outputs: [architecture_diagram, coupling_points, test_coverage]

DPO 2: Design DI Architecture
  depends_on: [1]
  outputs: [interface_definitions, container_structure]

DPO 3: Implement with TDD
  depends_on: [2]
  outputs: [refactored_code, unit_tests]

DPO 4: Integration Testing
  depends_on: [3]
  outputs: [integration_tests, documentation]
```

**Parallelization Opportunities:**
```yaml
Parallel Execution:
  - DPO 1 Step 1 (Review code) || DPO 2 Step 2 (Research patterns)
    Reason: No dependencies, both are research
    Time Savings: 20 minutes

  - DPO 3 Steps 4-6 (Refactor components)
    Can run in parallel worktrees:
      - Worktree 1: AuthService
      - Worktree 2: AuthMiddleware
      - Worktree 3: AuthUtils
    Time Savings: 2 hours (3 hrs → 1 hr)
```

### Step 7: Generate Plan Files

The planner creates two files:

1. **Machine-Readable** (`.mission-control/plans/{goal-slug}-plan.yaml`)
   - Structured data for Phase 3 orchestrator
   - Plugin invocations with exact commands
   - Verification criteria
   - Rollback strategies

2. **Human-Readable** (`.mission-control/plans/{goal-slug}-plan.md`)
   - Markdown document for manual execution
   - Step-by-step instructions
   - Checkboxes to track progress
   - Cost and time summaries

> **Required:** The plan YAML must include `mission_directory: ".mission-NNN"` read from the discovery YAML (e.g. `.mission-001`). This field is how `/mission-control:execute` knows where to write DPO outputs and the handoff file. Create `.mission-control/plans/` if it does not exist.

### Step 8: Show the assumptions

The planner cannot ask the person. For each open question it takes the default, and it
records the question and the default in the plan YAML's `assumptions` list. After the plan
is written, show that list to the person, one line for each question and its default. In
automated mode, write the list in your output and go on.

### Step 9: Route to Execute (Automated Mode Only)

**BEFORE choosing the path below, re-read the discovery YAML and check for `automated: true`. Also check skill invocation args for `automated=true`. Do not rely solely on the Mode Detection block at the top, because it was read before potentially long plan generation and may no longer be in the attention window.**

- **Automated** (discovery YAML has `automated: true` OR args contain `automated=true`): Call `Skill("mission-control:execute", args='automated=true')` immediately — do not output "Run /mission-control:execute", because no second user turn is available.
- **Interactive** (default): Display the plan summary and next-step instructions for the user.

## Output

After planning, you'll receive:

````markdown
✅ Plan Created Successfully!

**Plan ID:** refactor-auth-di-20260122-183045
**Goal:** Refactor authentication module with dependency injection
**Approach:** Recommended (Milestone Review)

**Summary:**
- 4 DPOs
- 24 steps
- 4 checkpoints
- 8.4 hours estimated (includes 20% buffer)
- $2.44 estimated (includes 30% buffer)
- 85% confidence

**Files Created:**
- `.mission-control/plans/refactor-auth-di-20260122-183045-plan.yaml`
- `.mission-control/plans/refactor-auth-di-20260122-183045-plan.md`

**Next Steps:**

1. **Review the Plan:**
   ```bash
   cat .mission-control/plans/refactor-auth-di-20260122-183045-plan.md
   ```

2. **Execute Manually:**
   Follow the step-by-step instructions in the markdown file.
   Check off items as you complete them.

3. **Execute with Orchestration (Phase 3):**
   ```bash
   /mission-control:execute --plan refactor-auth-di-20260122-183045
   ```

4. **Modify the Plan:**
   Edit the YAML file if you need to adjust steps, costs, or checkpoints.
````

## Plan Structure

### Machine-Readable Plan (YAML)

> **Mission Directory Rule:** Every plan must include `mission_directory` read from the discovery YAML (e.g. `.mission-003`). DPO outputs and working directories must use `.mission-NNN/dpo-N/` paths (canonical per ADR-030). Do not use semantic directory names like `.gtm/`, `.re-evaluation/`, or a goal-derived slug, because the hooks and scripts look for mission files only under `.mission-NNN/`.

```yaml
plan_id: "refactor-auth-di-20260122-183045"
goal: "Refactor authentication module with dependency injection"
created_at: "2026-01-22T18:30:45Z"
approach: "recommended"
mission_directory: ".mission-003"  # From discovery YAML — zero-padded sequential number

metadata:
  total_dpos: 4
  total_steps: 24
  total_checkpoints: 4
  estimated_duration_hours: 8.4
  estimated_cost_usd: 2.44
  confidence: 85

dpos:
  - id: 1
    name: "Analyze Auth Module"
    depends_on: []
    plugin: "feature-dev:code-explorer"
    outputs: ["architecture_diagram", "coupling_points", "test_coverage"]
    steps:
      - id: "1.1"
        name: "Identify auth entry points"
        command: "grep -r 'auth' src/ --include='*.ts'"
        verification:
          method: "output_contains"
          criteria: "At least 5 files found"
      # ... more steps
    checkpoint:
      type: "milestone_review"
      questions: [...]
      artifacts: [...]
```

### Human-Readable Plan (Markdown)

````markdown
# Execution Plan: Refactor Auth Module with DI

## DPO 1: Analyze Auth Module (1.2 hours, $0.25)

### Steps

#### 1.1 Identify Auth Entry Points (15 min)
**Action:** Find all authentication-related files
**Command:**
```bash
grep -r 'auth' src/ --include='*.ts'
```
**Verification:**
- [ ] At least 5 auth-related files found
- [ ] Files list saved to auth_files.txt

[Continue for all steps...]

### Checkpoint: Milestone Review
[Review questions, artifacts, decisions...]

## Cost & Time Summary
[Table showing all DPOs with costs...]
````

## Command Options

### `--discovery <file>`
Specify which discovery file to use for planning.

```bash
/mission-control:plan --discovery discovery-20260122-182530.yaml
```

### `--approach <approach>`
Override approach selection without prompting.

```bash
/mission-control:plan --approach recommended
/mission-control:plan --approach yolo
/mission-control:plan --approach parallel
```

### `--name <plan-name>`
Give the plan a custom name (slug will be generated).

```bash
/mission-control:plan --name refactor-auth-phase1
# Creates: refactor-auth-phase1-20260122-183045
```

### `--dry-run`
Show plan outline without saving files.

```bash
/mission-control:plan --dry-run
```

### `--verbose`
Show detailed planning process and reasoning.

```bash
/mission-control:plan --verbose
```

## When to Use This Command

**Use `/mission-control:plan` after:**
- Running `/mission-control:discover` and reviewing recommendations
- Selecting an orchestration approach
- Before starting manual or automated execution

**Skip `/mission-control:plan` if:**
- You want to execute immediately (use `/mission-control:execute` which will plan automatically)
- The discovery output is enough to act on without detailed steps
- You're experimenting and want to iterate quickly

## Integration with Other Commands

**From `/mission-control:discover`:**
- Reads discovery recommendations
- Uses selected approach
- Inherits user preferences

**To `/mission-control:execute` (Phase 3):**
- Provides machine-readable plan
- Specifies verification criteria
- Defines checkpoint behavior
- Tracks costs and progress

## Tips for Best Results

1. **Review discovery first** - Understand the recommended approach before planning
2. **Choose the right approach** - Match control level to your comfort and time constraints
3. **Review the plan** - Read the generated markdown before executing
4. **Adjust if needed** - Edit the YAML plan if you want to modify steps or costs
5. **Track progress** - Check off items in the markdown as you complete them
6. **Save plans** - Plans are versioned and can be reused or referenced later

## Plan Versioning

Plans are saved with timestamps and can be referenced later:

```bash
# List all plans
ls .mission-control/plans/

# View plan
cat .mission-control/plans/refactor-auth-di-20260122-183045-plan.md

# Execute plan
/mission-control:execute --plan refactor-auth-di-20260122-183045

# Compare plans
diff .mission-001/plan-v1.yaml .mission-001/plan-v2.yaml
```

## Philosophy

Mission Control believes in:

- **Transparency**: Every step is clear and verifiable
- **Adaptability**: Plans can be adjusted during execution
- **Accountability**: Costs and time are tracked accurately
- **Reviewability**: Plans are human-readable for team review
- **Executability**: Plans work for both manual and automated execution

---

**Ready to plan?** Run `/mission-control:plan` after your discovery session!
