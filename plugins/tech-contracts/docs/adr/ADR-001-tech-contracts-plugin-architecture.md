# ADR-001: tech-contracts Plugin — Architecture Decisions

> This ADR records decisions made in the source repository, before the port (ADR-004). Plan files it named were not ported.

**Status:** Accepted
**Date:** 2026-02-25 (updated 2026-02-28)
**Plugin:** tech-contracts v1.1.0

---

## Context

The source marketplace had tools for product strategy, engineering, financial intelligence, and business development — but no tool for the technology contracts that tie every business relationship together. Founders, CTOs, and deal leads regularly encounter SaaS agreements, consulting SOWs, AI-first contracts, and vendor MSAs where:

- Regulatory compliance requirements (GDPR, EU AI Act, SOC 2) are non-negotiable but rarely audited at review time
- Clause gaps are persona-dependent (consumer vs. seller vs. consultant prioritize very differently)
- IP ownership in consulting arrangements is frequently misunderstood or left ambiguous
- Negotiation positions require structured argumentation, not gut instinct

The gap: a tool that combines deterministic compliance checking, clause library matching, AI-driven analysis, and structured negotiation support — all persona-aware and jurisdiction-sensitive — in a single cohesive plugin.

---

## Decision Drivers

- **Amadeo Principle #1 — Evolutionary Architecture First:** Start with the minimum required for the JTBD; defer complexity until justified by usage
- **Amadeo Principle #12 — Agents Orchestrate Agents:** Multi-agent pipelines for parallel analysis (review + compliance simultaneously) are the right architectural pattern for this problem
- **Amadeo Principle #13 — Human-in-the-Loop:** The plugin proposes; humans decide. The regulatory-updater (v2) is explicitly human-in-the-loop. The redline output is advisory.
- **Amadeo Principle #17 — Economic Equation:** Python scripts for deterministic checking cost less (faster, cheaper, reliable) than asking Claude to keyword-match; LLM agents are reserved for tasks requiring reasoning
- **Fowler: Monolith First:** Start as a single coordinated pipeline before decomposing to parallel microagent deployments
- **Separation of Concerns:** Deterministic checks (keyword matching, regulation lookup) belong in Python; reasoning (gap interpretation, redline annotation) belongs in LLM agents

---

## Considered Options

### Option A: Pure skill-only plugin (no Python, no agents)

Implement entirely as SKILL.md files. Claude performs all clause matching, compliance checking, and redline generation through natural language reasoning alone.

**Pros:** Simplest to build; zero dependencies; easy web packaging
**Cons:** Keyword matching by LLM is inconsistent and expensive per token; compliance checking requires deterministic rule evaluation, not probabilistic reasoning; no structured data layer means no regression testing; results vary by model version

### Option B: Pure Python pipeline (scripts + orchestration, minimal LLM)

Implement clause validation, compliance checking, and redline generation entirely in Python. LLM only for final narrative synthesis.

**Pros:** Fully deterministic; fast; testable
**Cons:** Clause gap analysis requires legal reasoning that pure keyword-matching cannot provide; jurisdiction detection from unstructured contract text requires NLP; draft generation is purely a generative task; user-facing output (recommendations, citations, annotations) requires language generation

### Option C: Hybrid — deterministic Python for structured checks + LLM agents for reasoning (chosen)

Python scripts for all deterministic operations: jurisdiction mapping, keyword matching, compliance rule evaluation, diff generation. LLM agents for all reasoning operations: clause interpretation, gap analysis, draft generation, redline annotation, synthesized output.

---

## Decision Outcome

**Chosen: Option C — Hybrid.**

**Rationale:**

1. **Deterministic checks deserve deterministic code.** Whether GDPR applies to a US+EU contract is a lookup, not a reasoning problem. Whether "data processing agreement" appears in a contract is a string search. These belong in Python — they are fast, cheap, testable, and version-stable.

2. **Reasoning tasks deserve LLM agents.** Whether a missing SLA clause is HIGH priority for a consumer persona, how to annotate a redline with the right regulatory citation, how to draft an IP assignment clause for a consulting SOW — these require legal reasoning, contextual judgment, and natural language generation. Python cannot do this.

3. **Model specialization is architecturally correct.** The Amadeo Principles (Principle #9: Compose Skills into Agents) call for matching model capability to task complexity. intake-agent uses haiku (fast, cheap, structured extraction); draft-agent uses opus (most complex reasoning: contract generation); all analysis agents use sonnet (mid-complexity reasoning at scale).

4. **Regression testing requires a testable layer.** A pure-LLM plugin cannot be unit tested. The Python script layer (clause_validator, compliance_checker, jurisdiction_mapper, redline_generator) provides a deterministic, pytest-testable foundation. 100 tests pass at v1.1.0.

5. **Simplicity Gate verdict on Option B:** Full Python implementation would require building NLP pipelines (jurisdiction detection, clause segmentation) that are expensive, brittle, and replicating what Claude does natively. Disproportionate cost for the JTBD.

### Consequences

**Becomes easier:**
- Regression testing of compliance rules (pytest suite, deterministic)
- Adding new regulations (add a markdown file to `compliance/`, tests validate structure)
- Adding new contract types (add a markdown file to `clause-library/`)
- Compliance file freshness checking (scripts read structured markdown; v2 regulatory-updater can update these files)
- Model upgrades (swap agent model without touching scripts)

**Becomes harder:**
- Semantic compliance checking (keyword matching produces false positives/negatives — mitigated by word-boundary matching in v1.0.0; v2 Pinecone vector search is the planned upgrade path)
- Horizontal scaling of the negotiate pipeline (N×thinktank:debate is sequential in the orchestrator; true parallelism requires platform support)

---

## Simplicity Gate Verdict

Applied `thinktank:debate` to the question: *"Is this architecture as simple as it has to be for the problem being solved?"*

**Deliberately NOT built in v1.0.0:**
- Vector search (Pinecone) for semantic compliance matching — keyword matching is sufficient for a first version; Pinecone added when false-negative rate is empirically observed above threshold
- Regulatory-updater agent (automated compliance file refresh) — documented in a design note (not ported); advisory freshness check (web search) is sufficient for v1
- Per-regulation parallel agents — compliance-agent currently checks all regulations in one pass; parallelization adds infrastructure without proportional accuracy gain at current scale
- Webhook/scheduled compliance freshness check — CI cron documented for v2; advisory flag in compliance-agent output is sufficient for v1

**Verdict: Architecture is appropriately simple for v1.0.0.**

---

## v1.1.0 Architecture Decision — File-Based Inter-Agent Handoff

**Date:** 2026-02-28
**Status:** Accepted

### Context

The v1.0.x orchestrator accumulated all inter-agent outputs as inline in-context markdown blocks. A full review pipeline grew the orchestrator's context to 15,000–50,000+ tokens before the synthesizer ran. Two failure modes observed:

1. **Compaction loss** — Claude Code auto-compacts at ~80–90% context capacity. If compaction fires mid-pipeline, GapAnalysis or ComplianceReport blocks are silently dropped before the synthesizer runs.
2. **Mission-control flooding** — When tech-contracts is dispatched as a mission-control team member, the full 4-layer output floods the parent orchestrator's context budget.

### Decision

Adopt the file-based inter-agent handoff pattern established by `architect` plugin:

- Orchestrator creates `.tech-contracts-tmp/{session_id}/` (8-char UUID) before dispatching any agent
- Each worker agent writes its primary output to a named file (`{output_dir}/{slug}.md`) and returns only `DONE: {slug}` as Task result
- Synthesizer reads from files via Read tool; inline context contains only session metadata and DONE signals
- Synthesizer always writes `{output_dir}/final-report.md` (compaction-safe)
- When `light_mode=true` is passed in the orchestrator's Task prompt (mission-control integration), synthesizer returns a compact `TC_SUMMARY` block (~200 tokens) instead of full pipeline output

### Consequences

**Becomes easier:**
- Pipeline runs safely with long contracts (no compaction risk mid-pipeline)
- mission-control can use tech-contracts as a team member without flooding its context
- Session files persist as audit trail even after Claude Code compaction
- Synthesizer can be re-run independently by pointing at an existing `output_dir`

**Becomes harder:**
- Agent instructions are more complex (each must know its output file slug)
- Debugging requires reading from `.tech-contracts-tmp/` directory

**Estimated context reduction:** ~70% in orchestrator context (8,000–40,000 inline tokens → ~300 coordination tokens).

### Design document

Full design rationale: a design note (not ported)

---

## Evolution Roadmap

| Trigger | Evolution |
|---|---|
| Compliance false-negative rate observed > 10% | Add Pinecone vector search layer alongside keyword matching |
| Regulations file is > 6 months stale | Ship v2 regulatory-updater agent (design note, not ported) |
| >5 contract types added to clause library | Parallelize per-contract-type agent to reduce latency |
| Negotiate workflow used > 10 clauses routinely | Build batch debate coordinator to manage >5 parallel debate instances |
| New AI regulation enacted in major jurisdiction | Add compliance file + update `jurisdiction_mapper.py` trigger |
| Pipeline latency > 60s on review workflow | Add TeamCreate isolation for review + compliance parallel stages (v1.2) |
| Negotiate mode > 10 clauses routinely | Add TeamCreate isolation for thinktank:debate batch dispatch (v1.2) |
