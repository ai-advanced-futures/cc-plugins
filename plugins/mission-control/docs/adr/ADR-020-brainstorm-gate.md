# ADR-020: Layer 0 Brainstorm Gate

**Status:** Accepted
**Date:** 2026-04-07
**Deciders:** Luis F. Amadeo
**Plugin:** mission-control v3.8.0

---

## Context

Mission-control DPOs were executing without validating that the DPO was sufficiently specified before work began. This created a category of avoidable failures distinct from execution failures (addressed by ADR-019):

### Failure Mode — Under-Specified DPOs Proceeding to Execution

The existing precondition check (Layer 1) verifies that prerequisites are met and context is grounded, but it does not evaluate whether the DPO itself is well-defined enough to execute confidently. In practice:

- **High-risk DPOs** (risk_score ≥ 0.5) carry significant consequence if executed against an ambiguous spec — mistakes are expensive to reverse
- **Design, architecture, and strategy DPOs** require upfront alignment on approach and constraints; executing without this alignment produces artifacts that must be discarded and re-done
- **Vague DPOs** (spec_quality=low, ambiguous spec + low/medium confidence score) generate executor hallucination — the plugin fills gaps with assumptions that do not match user intent
- No mechanism existed to enforce brainstorming for under-specified work; the orchestrator would dispatch execution regardless of spec quality

The Layer 1 precondition check runs simulation and evaluation agents, which consume significant context budget. Running Layer 1 on a vague spec wastes that budget and produces sim/eval outputs that reason about the wrong thing.

### Missing DPO Types

The 10-type DPO taxonomy (discovery, research, planning, design, architecture, development, testing, integration, deployment, review) included "design" and "architecture" as labels but the dispatch logic did not treat them as requiring extra scrutiny. These types consistently benefit from Socratic alignment before execution.

---

## Decision

### 1. Layer 0 Brainstorm Gate

Introduce a **Layer 0 Brainstorm Gate** that runs **before** Layer 1 (the precondition check). The gate is the first thing the orchestrator executes when it picks up a DPO.

**Gate trigger conditions (any one is sufficient):**

| Trigger | Code | Condition |
|---------|------|-----------|
| T1 | High risk | `risk_score ≥ 0.5` in the DPO spec |
| T2 | Design/architecture/strategy type | `dpo_type` in `{design, architecture, strategy}` |
| T3 | Python spec scorer insufficient | Automated spec quality scorer returns `insufficient` |
| T4 | Ambiguous spec + low confidence | Spec text is ambiguous AND haiku confidence score is `low` or `medium` |
| T5 | Explicit low quality flag | `spec_quality=low` set on the DPO |

**Gate flow:**

```
orchestrator picks up DPO N
  ↓
[NEW] Layer 0 Brainstorm Gate — evaluate trigger conditions
  ├── No trigger fires → proceed to Layer 1 (precondition check) as before
  │
  └── Any trigger fires →
        ├── Interactive mode:
        │     invoke Skill("superpowers:brainstorming")
        │     Socratic dialogue with user to surface assumptions,
        │     constraints, success criteria, and approach options
        │     → enrich DPO spec with brainstorm outputs
        │     → write enriched spec to dpo-{N}/dpo-spec.md
        │
        └── Automated mode (proxy responder pattern):
              dispatch brainstorm-agent
              → loads full mission context (goal, prior DPOs, plan)
              → brainstorm-agent answers brainstorming questions itself
                using loaded context (no user interaction)
              → enrich DPO spec with context-grounded outputs
              → write enriched spec to dpo-{N}/dpo-spec.md
  ↓
Orchestrator injects dpo-{N}/dpo-spec.md into executor dispatch context
  ↓
Layer 1 (precondition check) — runs against enriched spec
```

**Hard block in all modes:**

The brainstorm gate is a **hard block** — execution does not proceed until the gate resolves. There is no bypass path in interactive mode or automated mode. In automated mode, the proxy responder pattern ensures the gate resolves without human input while still enforcing the enrichment step.

### 2. Skill Reuse — superpowers:brainstorming

The gate uses `Skill("superpowers:brainstorming")` rather than a custom brainstorming implementation. Rationale: superpowers:brainstorming is battle-tested Socratic brainstorming with established question frameworks. Reusing it avoids duplicating brainstorming logic and benefits from any future improvements to the superpowers plugin.

### 3. Automated Mode — Proxy Responder Pattern

In automated mode, `brainstorm-agent` acts as a proxy responder: it loads the full mission context (mission goal, completed DPO summaries, current plan, DPO spec) and answers the brainstorming questions that a user would answer interactively. This is not a bypass — the enrichment step still runs and produces `dpo-spec.md`. The agent uses the mission context as the source of truth for answers, grounding the enrichment in what has already been decided.

**brainstorm-agent dispatch context:**
- Mission goal from `mission-brief.md`
- Completed DPO summaries from `dpo-*/summaries/`
- Current DPO spec from `execution-state.yaml`
- Trigger condition(s) that fired (for targeted question generation)

### 4. Enriched Pathway — dpo-spec.md

Brainstorm outputs are written to a deterministic path: `{mission_dir}/dpo-{N}/dpo-spec.md`.

The orchestrator reads this file and injects its contents into the executor dispatch context as `enriched_spec`. This ensures that:
- The executor (dispatched plugin) receives the enriched spec, not the original vague spec
- Layer 1 simulation runs against the enriched spec
- The enrichment is persisted on disk and survives session interruptions

### 5. DPO Taxonomy Extension — 12 Types

The DPO taxonomy is extended from 10 to 12 types by formalizing `design` and `architecture` as first-class types with T2 trigger behavior:

**New types added:**
- `design` — UI/UX design, product design, system design (output: design artifact or spec)
- `architecture` — architectural decisions, technology choices, system structure (output: ADR or architecture doc)

Both types fire T2 regardless of risk_score or spec_quality, because they structurally benefit from Socratic alignment.

---

## Consequences

### Positive

- **DPOs are better specified before execution** — the executor receives an enriched spec that reflects explicit alignment on approach, constraints, and success criteria
- **Higher confidence in DPO outcomes for complex/risky work** — T1/T2/T5 conditions correlate with the highest re-work rates; gating these reduces wasted execution
- **Layer 1 simulation is more accurate** — sim-agent and eval-agent reason about a specified problem, not a vague one
- **Automated mode maintains correctness** — proxy responder pattern enforces enrichment without blocking on human input; mission context serves as the knowledge source
- **superpowers:brainstorming is reused** — no new brainstorming logic to maintain; improvements to the skill benefit all gated DPOs automatically

### Negative / Trade-offs

- **Latency increase for gated DPOs** — brainstorm-agent dispatch adds latency (~haiku, ~3-5s in automated mode; interactive mode duration depends on user). Acceptable: the alternative is executing against a vague spec and incurring much higher re-work cost.
- **dpo-spec.md is a new artifact** — resume and validate must be aware of this file; orchestrator must inject it correctly
- **Taxonomy expansion to 12 types** — dispatch logic and any downstream type-based routing must be updated to recognize `design` and `architecture` as valid types
- **T3/T4 add a spec scoring dependency** — the Python spec scorer and haiku confidence scorer must be available; gate degrades gracefully to T5-only if scorer is unavailable

---

## Alternatives Considered

**A. Layer 1 gate (after precondition check)**
Rejected. Spec quality should be evaluated before simulation work begins. Running sim-agent and eval-agent against a vague spec wastes context budget and produces misleading outputs that could anchor the executor on incorrect assumptions.

**B. Soft warning (non-blocking)**
Rejected. User requirement was a hard block in all modes. A soft warning can be dismissed; a vague-spec DPO dispatched after a dismissed warning produces the same poor outcomes as no gate at all. The value of the gate is in the enforcement, not the notification.

**C. Static spec template (fill-in-the-blank)**
Rejected. A static template requires the user to know what questions to answer upfront. Socratic brainstorming adapts to the specific DPO — it surfaces the questions that matter for this type of work at this point in the mission. A template cannot do this.

**D. Gate only in interactive mode, skip in automated**
Rejected. Automated mode is used in benchmark and CI contexts where spec quality matters most (no human to catch hallucination). The proxy responder pattern makes automated-mode enforcement tractable without human input.

---

## Implementation Notes

- Gate evaluation runs at the start of the orchestrator's DPO execution loop, before any Layer 1 logic
- `brainstorm-agent` is a new agent at `agents/brainstorm-agent.md`; it must include the `## Mode Detection` block (it uses `AskUserQuestion` in interactive mode via the superpowers skill)
- `dpo-spec.md` path: `{mission_dir}/dpo-{N}/dpo-spec.md` (N is the DPO number, zero-padded to match existing convention)
- Orchestrator injects `enriched_spec: {contents of dpo-spec.md}` into executor dispatch context if the file exists
- Python spec scorer lives at `lib/spec_completeness.py`; returns `{score: float, quality: low|medium|high, confidence: low|medium|high}`
- Version bump: 3.7.0 → 3.8.0 (new agent, new gate, taxonomy change)

---

## Files to Create / Modify

| File | Change |
|------|--------|
| `agents/orchestrator.md` | Insert Layer 0 Brainstorm Gate before Layer 1 precondition check |
| `agents/brainstorm-agent.md` | New agent — proxy responder + superpowers:brainstorming invocation |
| `lib/spec_completeness.py` | New script — T3/T4 spec quality and confidence scoring |
| `.claude-plugin/plugin.json` | Version bump 3.7.0 → 3.8.0 |
| `docs/adr/ADR-020-*.md` | This document |
