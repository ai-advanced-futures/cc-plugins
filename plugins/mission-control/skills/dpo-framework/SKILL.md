---
name: mission-control:explain-dpo
description: Duration-Pathway-Outcome framework for breaking goals into manageable milestones
---

# DPO Framework

## Purpose

Break goals into Duration-Pathway-Outcome milestones because
overwhelming goals without clear structure lead to paralysis, scope creep, and abandoned projects.

## Overview

The Duration-Pathway-Outcome (DPO) framework is a goal decomposition methodology inspired by **Rich Diviney's "Masters of Uncertainty"** concept from his work with Navy SEALs. Rich Diviney, a retired Navy SEAL Commander, developed this approach for accomplishing complex missions in unpredictable environments.

The framework helps break complex goals into manageable milestones that enable focus, adaptation, and progress tracking - turning AI agents into thinkers that reason like Navy SEALs to relentlessly accomplish missions.

<dpo_philosophy>
Large goals feel impossible. DPOs make them achievable.
Clear time bounds create focus. Clear outcomes enable verification.
Pathways can adapt. Outcomes should not change without explicit decision.
Fewer DPOs with clear outcomes beat many DPOs with vague outcomes.
</dpo_philosophy>

## The Three Components

### Duration

**What it is:** A realistic time estimate for completing this milestone.

**Purpose:** Prevents over-committing and creates accountability.

**Guidelines:**
- Be realistic, not optimistic
- For developers: 1-4 hours per DPO is ideal
- Complex work: Break into multiple smaller DPOs
- Include buffer time for unexpected issues

**Examples:**
- "1 hour" - Quick analysis or simple implementation
- "2-3 hours" - Moderate complexity work
- "Half day" - Complex implementation or design
- "1 day" - Major architectural change; over 6 hours, so break it into smaller DPOs (see Red Flags)

### Pathway

**What it is:** The approach, actions, and methodology for achieving the outcome.

**Purpose:** Provides clear direction on HOW to accomplish the milestone.

**Guidelines:**
- Be specific about the approach
- Mention tools, methodologies, or patterns
- Describe the sequence of actions
- Include any constraints or requirements

**Examples:**
- "Deep analysis of auth module using code-explorer to map dependencies and coupling points"
- "Collaborative design session using Socratic method to explore DI patterns and select optimal approach"
- "Iterative TDD implementation - write test for one component, refactor, repeat until all components converted"
- "E2E testing with Playwright to verify integration, then doc updates to reflect new architecture"

### Outcome

**What it is:** Measurable success criteria that define "done" for this milestone.

**Purpose:** Enables verification and prevents scope creep.

**Guidelines:**
- Must be measurable or verifiable
- Should be specific, not vague
- Include quality criteria
- Answer: "How do we know we're done?"

**Examples:**
- "Clear understanding of coupling points, test coverage >80%, refactoring scope documented"
- "Architecture decision made, interfaces defined in code, design reviewed and approved"
- "DI-based auth module implemented, all existing tests passing, code coverage maintained"
- "Integration tests green, documentation updated, ready for team review"

## Why DPOs Work

### 1. Prevents Overwhelm

Large goals feel impossible. DPOs break them into achievable chunks.

**Example:**
- ❌ "Refactor entire authentication system" (overwhelming)
- ✅ "Analyze auth dependencies" → "Design DI pattern" → "Implement first component" (manageable)

### 2. Enables Adaptation

When uncertainty arises, you can adjust future DPOs without abandoning the goal.

**Example:**
After DPO 1 analysis, you discover:
- Original plan: 3 components to refactor
- Reality: 5 components with more coupling than expected
- Adaptation: Add DPO 2.5 to decouple before implementing DI

### 3. Tracks Progress

Clear outcomes enable you to measure progress objectively.

**Example:**
```yaml
DPO 1: ✅ Completed - Dependencies mapped
DPO 2: 🚧 In Progress - Design 60% done
DPO 3: ⏳ Pending - Blocked by DPO 2
DPO 4: ⏳ Pending
```

### 4. Maintains Focus

Each DPO focuses on ONE milestone, preventing context switching.

**Example:**
While implementing DPO 3 (TDD implementation):
- ❌ Don't also update docs, because that is the milestone of DPO 4
- ❌ Don't also refactor unrelated code, because that is scope creep
- ✅ Focus solely on DI implementation with tests

## Creating Effective DPOs

### Rule 1: One Clear Objective Per DPO

Each DPO should accomplish ONE thing well.

**Bad DPO:**
```yaml
duration: "4 hours"
pathway: "Analyze, design, and implement DI for auth"
outcome: "Auth module refactored"
```
Problem: Too many objectives, impossible to track progress.

**Good DPOs:**
```yaml
DPO 1:
  duration: "1 hour"
  pathway: "Analyze current auth dependencies"
  outcome: "Dependency map created"

DPO 2:
  duration: "2 hours"
  pathway: "Design DI pattern"
  outcome: "Architecture decision made"

DPO 3:
  duration: "3 hours"
  pathway: "Implement DI with TDD"
  outcome: "DI implemented, tests passing"
```

### Rule 2: Outcomes Must Be Verifiable

You should be able to objectively determine if the outcome was achieved.

**Vague Outcomes (Bad):**
- "Better code structure"
- "Improved authentication"
- "Good design"

**Verifiable Outcomes (Good):**
- "Dependency graph with <5 coupling points per component"
- "Auth module passing all 47 existing tests + 12 new DI tests"
- "Architecture document reviewed and approved by 2 engineers"

### Rule 3: Durations Should Be Realistic

Include time for problems, debugging, and learning in each estimate.

**General Guidelines:**
- Analysis DPO: 0.5 - 2 hours
- Design DPO: 1 - 3 hours
- Implementation DPO: 2 - 4 hours
- Testing/Integration DPO: 1 - 2 hours

**Red Flags:**
- DPO > 6 hours → Break it down further
- DPO < 30 minutes → Might not need to be a separate DPO
- All DPOs same duration → Likely not realistic

### Rule 4: Pathways Should Specify Method

Say how to do it, as well as what to do.

**Vague Pathway:**
"Refactor auth module"

**Specific Pathway:**
"Use TDD to refactor auth module: (1) Write interface tests, (2) Create DI container, (3) Refactor one component at a time, (4) Verify all original tests pass"

### Rule 5: Sequence Matters

DPOs should build on each other logically.

**Good Sequence:**
1. Analyze → Understand current state
2. Design → Plan the change
3. Implement → Make the change
4. Verify → Ensure quality

**Bad Sequence:**
1. Implement → (Can't implement without design)
2. Design → (Too late)
3. Analyze → (Should have been first)

## DPO Patterns for Common Goals

### Pattern: Refactoring

```yaml
DPO 1: Analysis
  duration: "1-2 hours"
  pathway: "Deep code analysis to understand current architecture"
  outcome: "Architecture diagram, coupling points identified, test coverage assessed"

DPO 2: Design
  duration: "1-3 hours"
  pathway: "Design target architecture with stakeholder input"
  outcome: "Target architecture documented and approved"

DPO 3: Implementation
  duration: "3-6 hours"
  pathway: "Iterative refactoring with continuous testing"
  outcome: "Refactored code with all tests passing"

DPO 4: Verification
  duration: "1-2 hours"
  pathway: "Integration testing and performance validation"
  outcome: "Performance benchmarks met, integration tests green"
```

### Pattern: New Feature

```yaml
DPO 1: Requirements
  duration: "1-2 hours"
  pathway: "Gather requirements and define acceptance criteria"
  outcome: "User stories written, edge cases identified"

DPO 2: Design
  duration: "2-3 hours"
  pathway: "API design and data model definition"
  outcome: "API contracts defined, data model reviewed"

DPO 3: Implementation
  duration: "4-6 hours"
  pathway: "TDD implementation of core functionality"
  outcome: "Core feature working with unit tests"

DPO 4: Integration
  duration: "2-3 hours"
  pathway: "E2E testing and documentation"
  outcome: "E2E tests passing, docs updated"
```

### Pattern: Bug Fix

```yaml
DPO 1: Reproduce
  duration: "0.5-1 hour"
  pathway: "Create minimal reproduction case"
  outcome: "Test that reproduces bug consistently"

DPO 2: Root Cause
  duration: "1-2 hours"
  pathway: "Debug and trace to root cause"
  outcome: "Root cause identified and documented"

DPO 3: Fix
  duration: "1-3 hours"
  pathway: "Implement fix with regression tests"
  outcome: "Bug fixed, tests passing, no regressions"

DPO 4: Verification
  duration: "0.5-1 hour"
  pathway: "Manual testing and edge case validation"
  outcome: "Bug verified fixed in all scenarios"
```

## Adapting DPOs During Execution

DPOs are not set in stone. Adapt as you learn.

### When to Adjust DPOs

**After completing a DPO, ask:**
1. Did we learn something that changes future DPOs?
2. Is the remaining work more or less complex than expected?
3. Do we need to add, remove, or reorder DPOs?

### Common Adaptations

**Add a DPO:**
```yaml
Original Plan:
  DPO 1: Analyze
  DPO 2: Implement  # Too big!

Adapted Plan:
  DPO 1: Analyze
  DPO 2: Design      # Added after analysis revealed complexity
  DPO 3: Implement Phase 1
  DPO 4: Implement Phase 2
```

**Split a DPO:**
```yaml
Original:
  DPO 3: Implement entire refactor (5 hours)

Split:
  DPO 3a: Implement auth service (2 hours)
  DPO 3b: Implement auth middleware (2 hours)
  DPO 3c: Implement auth utils (1 hour)
```

**Skip a DPO:**
```yaml
Original:
  DPO 2: Design new architecture

After DPO 1 analysis:
  "Existing architecture is sound, just needs decoupling"
  → Skip DPO 2, proceed to refactoring
```

## Integration with Mission Control

### Discovery Phase

During `/mission-control:discover`, the discoverer agent:

1. **Analyzes Goal Complexity**
   - Simple: 2-3 DPOs
   - Moderate: 3-5 DPOs
   - Complex: 4-6 DPOs

2. **Creates Initial DPO Sequence**
   - Based on goal type (refactor, feature, bug fix)
   - Aligned with user's methodology (TDD, DDD, etc.)
   - Optimized for user's preference (speed, cost, quality)

3. **Maps Plugins to DPOs**
   - Each DPO gets appropriate plugin assignments
   - Control checkpoints added at milestone reviews
   - Cost and time estimated per DPO

### Execution Phase

During `/mission-control:execute` (future):

1. **Execute One DPO at a Time**
   - Focus on current DPO only
   - Invoke assigned plugins
   - Verify outcome achieved

2. **Checkpoint at Milestones**
   - Review progress
   - Decide: continue, adapt, or stop

3. **Adapt as Needed**
   - Add/remove/split DPOs based on learnings
   - Re-estimate remaining work
   - Adjust plugin assignments

## Best Practices

### ✅ Do

- Create 2-6 DPOs for most goals (sweet spot)
- Make outcomes measurable and specific
- Include buffer time in durations
- Sequence logically (analyze → design → implement → verify)
- Adapt DPOs as you learn
- Focus on ONE DPO at a time during execution (sequential mode — parallel dispatch is reserved for wave-orchestrator only)
- Use wave orchestration when DPOs can run in parallel — wave-orchestrator handles waves with ≥2 concurrent DPOs via `Task` with `run_in_background: true`

### ❌ Don't

- Create >10 DPOs (too granular, overwhelming)
- Use vague outcomes ("better code", "improved design")
- Be optimistic with durations (add buffer)
- Skip the design DPO for complex work
- Treat DPOs as unchangeable (update a DPO when what you learn changes its outcome, duration or pathway)

## Examples from Real Goals

### Example 1: "Refactor authentication with DI"

```yaml
DPO 1: Analyze Auth Dependencies (1 hour)
  pathway: "Use feature-dev:code-explorer to map all auth dependencies, coupling points, and test coverage"
  outcome: "Architecture diagram created, 8 coupling points identified, test coverage 72%"

DPO 2: Design DI Pattern (2 hours)
  pathway: "Socratic brainstorming session to evaluate 3 DI patterns (constructor, setter, interface injection)"
  outcome: "Constructor injection selected, interfaces defined, team reviewed and approved"

DPO 3: Implement DI with TDD (3 hours)
  pathway: "Use firework:run for autonomous TDD - refactor AuthService first, then AuthMiddleware, then AuthUtils"
  outcome: "All 3 components using DI, 72 tests passing (72 original + 0 new), 85% coverage"

DPO 4: Integration & Docs (1 hour)
  pathway: "Run E2E test suite, update architecture docs, add DI usage examples to README"
  outcome: "47 E2E tests passing, docs updated with DI patterns, ready for PR"

Total: 7 hours, $1.88
```

### Example 2: "Add user permissions feature"

```yaml
DPO 1: Requirements Gathering (1.5 hours)
  pathway: "Interview stakeholders using superpowers:brainstorm to define roles, permissions, and edge cases"
  outcome: "5 user roles defined, 12 permissions mapped, 8 edge cases documented"

DPO 2: API Design (2 hours)
  pathway: "Design RESTful API endpoints, request/response schemas, and database schema"
  outcome: "6 API endpoints designed, OpenAPI spec created, schema migration ready"

DPO 3: Database & Models (2 hours)
  pathway: "TDD implementation of User, Role, Permission models with associations"
  outcome: "3 models implemented, 24 unit tests passing, migrations tested"

DPO 4: API Implementation (3 hours)
  pathway: "TDD implementation of 6 endpoints with authorization middleware"
  outcome: "6 endpoints working, 36 integration tests passing, auth middleware tested"

DPO 5: E2E Testing (2 hours)
  pathway: "Playwright E2E tests covering happy paths and permission denials"
  outcome: "12 E2E tests passing, all edge cases covered"

DPO 6: Documentation (1 hour)
  pathway: "Update API docs, add permission examples, write migration guide"
  outcome: "API docs complete, 5 usage examples added, migration guide reviewed"

Total: 11.5 hours, $3.20
```

## Mandatory DPO Rules (Non-Negotiable for All Missions)

**Rule 1 — Devil's Advocate Debate DPO (second-to-last)**
Every mission must include a Devil's Advocate Debate DPO as the second-to-last DPO. Assign `thinktank:debate` if installed, otherwise "direct execution (Claude) — adversarial self-review". Purpose: adversarial peer review of all prior DPO outputs before the final deliverable. This DPO is the only checkpoint that cannot be skipped in any orchestration style including YOLO.

**Rule 2 — Mission Summary DPO (final)**
The final DPO of every mission must produce `mission-summary.md` documenting: goal, DPO outcomes, artifacts, metrics, key decisions, and next steps. This file is written to `.mission-NNN/mission-summary.md`. No exceptions.

<!-- §orient-start -->
## ORIENT Protocol (Mandatory for All Mission Control Agents)

Before taking any action, every mission-control agent must:

1. **O — Observe**: Read `.mission-control/` state files silently. Note: active mission, current DPO, last checkpoint answer, any deferral flags.
2. **R — Read context**: Review the conversation for the user's actual goal (not placeholders).
3. **I — Identify constraints**: Note the user's control mode, methodology, and optimization preference from discovery YAML.
4. **E — Enumerate options**: List what actions are available given the current state.
5. **N — Navigate to next step**: Determine the single next action that advances the mission.
6. **T — Take action**: Execute that action. Produce output, not a narration of setup steps.

**Skeptical Mindset:** Three agents define a variant for their role (see the `## Skeptical Mindset` section of `orchestrator.md` and `planner.md`, and the `<skeptical_mindset>` block of `discoverer.md`). The canonical orchestrator variant: After ORIENT, question whether the planned action is the minimum necessary. Prefer smaller, verifiable steps.
<!-- §orient-end -->

## Further Reading

- **[The Attributes](https://www.richdiviney.com/)** by Rich Diviney - The source of the DPO methodology and "Masters of Uncertainty" concept
- **Getting Things Done** by David Allen - Similar milestone concepts for personal productivity
- **Agile Sprint Planning** - Similar decomposition for software teams

---

The DPO framework transforms overwhelming goals into achievable milestones, one focused step at a time.

*Inspired by Rich Diviney's Navy SEAL methodology - turning AI agents into relentless mission accomplishers.*
