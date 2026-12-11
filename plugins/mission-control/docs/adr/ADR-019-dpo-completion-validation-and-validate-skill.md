# ADR-019: DPO Completion Validation — Completion Gate, Resolver 3, and validate Skill

**Superseded in part by:** ADR-073. The drift detector is deleted; the judge after each wave checks the mission against its goal. This record stays as written.
**Status:** Accepted
**Date:** 2026-04-02
**Deciders:** Luis F. Amadeo
**Plugin:** mission-control v3.7.0

---

## Context

Two related failure modes were observed during live mission-control sessions and benchmark runs:

### Failure Mode 1 — False DPO Completion

The orchestrator marks a DPO complete when the dispatched plugin emits `DONE: <plugin-name>`. This signal means the plugin finished executing — it does not mean the DPO's Definition of Done (DoD) was actually achieved. In practice:

- Plugins may complete with partial output (context limit hit, tool failure, scope narrowed mid-run)
- The DoD check in the orchestrator is internal self-reasoning, not a verified gate
- In YOLO/automated mode there is no human in the loop to catch partial completions
- Once `.done` is written and `execution-state.yaml` is updated, the DPO is treated as complete by all downstream agents (mission-adapter, synthesizer-agent, resume)

This means mission-adapter's replanning is built on a false premise: it reasons about "what we learned from DPO N" using a summary that may describe incomplete work as done.

### Failure Mode 2 — No Mid-Mission State Reconciliation

When a session is interrupted mid-DPO and the user runs `mission-control:resume`, the orchestrator trusts `execution-state.yaml` completely. There is no reconciliation pass that checks:

- Whether DPOs marked complete have actual artifacts on disk (summary, handoff file, `.done` flag)
- Whether DPOs marked incomplete were actually partially completed (artifacts exist but state not updated)
- Whether the remaining plan is still valid given what actually completed

The only workaround was manual surgery on `execution-state.yaml` — a process Claude Code correctly described as the only available path, but which is error-prone and invisible to the orchestrator's reasoning.

### Existing Assets Not Leveraged

Two agents already exist that together can solve both failure modes:

1. **`decision-agent`** — YOLO mode question resolver; already reads DoD, DPO summaries, and mission goal from disk; already implements PROCEED/BLOCKED/SKIP semantics (Resolver 1: plan adaptation, Resolver 2: plugin failure)
2. **`mission-adapter`** — adaptive DPO replanning; already runs after each DPO; already reasons about goal alignment and remaining plan validity

Neither is currently called in the completion path (between plugin DONE signal and `.done` flag write) or in the resume path.

---

## Decision

### 1. DPO Completion Confirmation Gate

Insert a completion gate in the orchestrator **after** the plugin emits `DONE` and **before** writing the `.done` flag and `execution-state.yaml`.

**Gate sequence:**

```
plugin emits DONE: <plugin-name>
  ↓
[NEW] Completion Gate
  ├── Interactive mode:
  │     AskUserQuestion:
  │       "DPO N — [name] completed. [2-sentence summary of what was produced.]
  │        Does this meet the DPO's Definition of Done?
  │        Options: [Complete] [Needs rework] [Partial — mark done, add remediation DPO]"
  │
  └── YOLO / automated mode:
        dispatch decision-agent as Resolver 3 (DPO Completion Check)
        → reads DoD, dpo-summary.md, eval_memo.md from disk
        → emits PROCEED: complete / PARTIAL / BLOCKED: not-done
  ↓
PROCEED: complete  → write .done flag → mission-adapter → checkpoint
PARTIAL            → write .done flag + append remediation DPO to plan → mission-adapter → checkpoint
BLOCKED: not-done  → do NOT write .done → surface to user → halt or retry
```

**Invariants:**
- `.done` flag and `execution-state.yaml` DPO status MUST NOT be written before the completion gate resolves
- `mission-adapter` runs AFTER the gate resolves (not after the raw DONE signal) — replanning is grounded in confirmed outcomes
- In automated mode, `decision-agent` BLOCKED on a completion check halts execution and requires human input — it cannot be auto-continued

### 2. decision-agent Resolver 3 — DPO Completion Check

Extend `decision-agent` with a third resolver invoked when `resolver_type: dpo_completion_check` is passed in dispatch context.

**Inputs read from disk:**
- `{mission_dir}/dpo{N}-sim/eval_memo.md` — eval-agent's quality assessment
- `{mission_dir}/dpo{N}/summaries/dpo{N}-summary.md` — plugin's self-reported summary
- DoD criteria from `{plan_path}` (current DPO's `definition_of_done` block)
- Mission goal from dispatch context

**Decision logic:**
- If all DoD criteria have evidence in the summary and eval_memo: emit `PROCEED: complete`
- If DoD criteria partially met (≥50% with clear evidence): emit `PARTIAL — [unmet criteria list]`
- If DoD criteria not met or evidence absent: emit `BLOCKED: not-done — [missing criteria list]`

**Output:**
```
RESOLVER: dpo_completion_check
DPO: {N}
Verdict: PROCEED: complete | PARTIAL | BLOCKED: not-done
DoD coverage: {N}/{total} criteria met
Evidence: [1-2 sentences citing specific artifacts]
Unmet: [list of unmet DoD criteria, if any]
DONE: decision-agent
```

**Safety rails (unchanged from existing resolvers):**
- Never auto-continue a BLOCKED verdict
- PARTIAL always appends a remediation DPO — never silently drops unmet criteria

### 3. mission-control:validate Skill

A new skill `mission-control:validate` that performs a full DPO state reconciliation pass. Callable:
- Explicitly by the user at any time
- Automatically by `mission-control:resume` before handing to execute

**Flow:**

```
validate
  ↓
1. Read execution-state.yaml — enumerate all DPOs and their claimed status
2. For each DPO:
   a. Check artifact existence:
      - completion_flags/dpoN.done
      - dpo{N}/summaries/dpo{N}-summary.md
      - plugin handoff file (if known)
   b. Classify:
      CONSISTENT  — status=complete AND artifacts exist
      GHOST       — status=complete BUT no artifacts (state claims done, disk disagrees)
      ORPHAN      — status=incomplete BUT artifacts exist (disk done, state not updated)
      PENDING     — status=incomplete AND no artifacts (normal incomplete)
3. Report classification to user
4. For GHOST DPOs:
   Interactive: "DPO N is marked complete but no artifacts found. Mark incomplete? [Yes/No]"
   YOLO/automated: dispatch decision-agent Resolver 3 — if BLOCKED, flip to incomplete
5. For ORPHAN DPOs:
   Interactive: "DPO N has artifacts but is marked incomplete. Mark complete? [Yes/No]"
   YOLO/automated: dispatch decision-agent Resolver 3 — if PROCEED, flip to complete
6. Write reconciled execution-state.yaml
7. dispatch mission-adapter with reconciled state
   → re-assess remaining plan given confirmed completions
8. Surface mission-assessment.md to user (or auto-apply in YOLO)
9. Hand to execute (resume from clean state)
```

**Artifact existence check is disk-based only** — no agent reasoning required for the classification step. Agent reasoning (decision-agent / user) is only invoked for GHOST and ORPHAN cases where a status flip is proposed.

### 4. resume hooks into validate

`mission-control:resume` gains a pre-execute validation pass:

```
resume
  ↓
  [NEW] validate (fast-path: skip if no GHOST/ORPHAN DPOs detected)
  ↓
  execute (from reconciled state)
```

Fast-path: if all DPOs are CONSISTENT or PENDING, validate exits immediately with no user interaction. Only GHOST/ORPHAN cases trigger the reconciliation flow.

---

## Consequences

### Positive

- **No more false completions** — `.done` flag is a verified signal, not a raw DONE forwarding
- **mission-adapter replanning is accurate** — it reasons about confirmed outcomes, not plugin exit signals
- **Resume is safe** — state is reconciled before any DPO executes, preventing re-runs of completed work and skips of incomplete work
- **Automated/benchmark mode is correct** — decision-agent Resolver 3 evaluates completion without human input, with the same BLOCKED safety rails as Resolvers 1 and 2
- **decision-agent is the single autonomous resolver** — no new agent needed; Resolver 3 extends the existing pattern

### Negative / Trade-offs

- **Latency added per DPO** — the completion gate adds one decision-agent dispatch (~haiku, ~2s) per DPO in YOLO mode. Acceptable: the existing sim-agent and eval-agent already add comparable latency.
- **validate on resume adds latency** — fast-path mitigates this for clean missions; only GHOST/ORPHAN missions pay the full cost
- **DoD quality matters more** — if a DPO's DoD is vague, Resolver 3 may emit PARTIAL frequently. This is a feature (it surfaces bad DoDs) but increases checkpoint interruptions until DoDs improve.

---

## Alternatives Considered

**A. Trust eval-agent output instead of adding a new gate**
eval-agent already runs post-DPO and evaluates quality. We considered routing its output directly to the completion decision. Rejected: eval-agent runs in background (AP-10) and may not complete before the `.done` flag write. Making it blocking violates AP-10. The completion gate runs sequentially by design.

**B. Add a new `completion-checker` agent**
A dedicated agent for DPO completion checking was considered. Rejected: decision-agent already has the exact capability pattern (disk reads + PROCEED/BLOCKED semantics + YOLO-safe). Adding a new agent for a third resolver is scope creep. Resolver 3 is additive.

**C. Validate only on explicit invocation, not on resume**
Rejected: the primary failure mode (interrupted session + corrupted state) occurs exactly when resume is called. Automatic validation on resume is the correct default; the fast-path makes it zero-cost for clean missions.

---

## Implementation Notes

- `decision-agent` Resolver 3 dispatch uses `resolver_type: dpo_completion_check` in context
- `validate` skill is a new file at `plugins/mission-control/skills/validate/SKILL.md`
- A `validate-agent` is needed to execute the reconciliation logic (read-only classification + decision-agent dispatch + execution-state.yaml write)
- `resume` skill updated to call validate before execute
- Orchestrator completion gate inserted at the existing "After DPO executor completes" point (line ~1760 in orchestrator.md), between eval-agent/drift-detector dispatch and mission-adapter dispatch
- Version bump: 3.6.2 → 3.7.0 (new skill, new resolver, behavior change in execution loop)

---

## Files to Create / Modify

| File | Change |
|------|--------|
| `agents/decision-agent.md` | Add Resolver 3 — DPO Completion Check |
| `agents/orchestrator.md` | Insert completion gate after plugin DONE, before `.done` write |
| `agents/validate-agent.md` | New agent — disk-based DPO state reconciliation |
| `skills/validate/SKILL.md` | New skill — entry point for validate flow |
| `commands/validate.md` | New command — `/mission-control:validate` |
| `skills/resume/SKILL.md` | Add validate pre-pass before execute handoff |
| `.claude-plugin/plugin.json` | Version bump 3.6.2 → 3.7.0 |
| `docs/adr/ADR-019-*.md` | This document |
