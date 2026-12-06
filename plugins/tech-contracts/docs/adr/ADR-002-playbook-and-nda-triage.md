# ADR-002: Org Playbook Integration and NDA Fast-Lane Triage

**Status:** Accepted
**Date:** 2026-03-09
**Author:** Luis F. Amadeo

---

## Context

tech-contracts v2.0.0 grounds its analysis in published industry frameworks (ABA SaaS Agreements Standard, EU MCC-AI, GDPR, CCPA, etc.). This provides objective, framework-backed assessments but has two gaps:

1. **No org-specific standard positions.** Every organization has negotiation preferences that differ from published framework defaults — a company might require 2× ARR liability caps as a matter of policy even though the ABA standard is silent on cap amounts. Without a playbook mechanism, tech-contracts cannot surface these org-specific deviations.

2. **NDAs run through an over-engineered pipeline.** NDAs are the highest-volume contract type in most organizations (partnerships, sales, hiring, vendor onboarding). The full 7-agent review pipeline (intake + review + compliance + redline + synthesizer) is designed for complex commercial agreements. Running it on a simple bilateral NDA wastes time and produces a 4-layer output where only a routing recommendation was needed.

The Anthropic knowledge-worker marketplace introduced a `legal` plugin with two relevant capabilities: a playbook-driven review pattern (using `legal.local.md`) and a dedicated `/triage-nda` command. Rather than adopting those as-is, this ADR documents the decision to selectively integrate the *patterns* while discarding the generic implementation in favor of tech-contracts' existing framework depth.

---

## Decision

### 1. Two-Tier Organizational Playbook

Implement a two-tier playbook file convention:

- **Org-level:** `.tech-contracts/playbook.md` — positions applying to all contract types
- **Type-level:** `.tech-contracts/playbook-{contract_type}.md` — per-type overrides

**Merge strategy:** Type-level wins on collision with org-level for the same `clause_id`.

**Integration pattern:** Option B (augment, not override). The framework analysis runs first (unchanged). The playbook runs as a second pass, producing a `## Playbook Delta` section appended to the GapAnalysis output. Both layers are surfaced separately — the user sees (a) what published frameworks require, and (b) where their org's standard positions differ.

**Why Option B over Option A (override):** Organizations cannot assume their playbook is complete. An org may have positions on liability cap and IP ownership but say nothing about DPA requirements. Option A would silently skip framework checks for uncovered clauses. Option B is additive — the framework always runs, the playbook only adds delta findings. This is safer and more informative.

**Python module:** `scripts/playbook_loader.py` — deterministic file detection, parsing (regex-based), and two-tier merging. Fully pytest-tested per project standards. The review-agent uses the loaded playbook for semantic comparison (LLM-appropriate); the loader itself does no semantic work.

**Lookup order per clause:** type-level playbook → org-level playbook → framework default (no playbook entry = framework result only).

### 2. NDA Fast-Lane Triage

Add `/tech-contracts:triage-nda` — a 3-agent pipeline (intake → nda-triage-agent → synthesizer) that runs in ~60 seconds vs. 3–5 minutes for a full review.

**Trigger:** intake-agent detects strong NDA signals (keywords: "non-disclosure agreement", "NDA", "confidentiality agreement") combined with ABSENCE of commercial terms ("service level", "subscription fee", "statement of work"). Sets `workflow_override = "triage-nda"` in IntakeResult.

**Agent:** `nda-triage-agent` (haiku tier — fast, not deep). Screens 13 criteria producing GREEN / YELLOW / RED classification with routing recommendation. Includes playbook delta pass if a playbook is loaded.

**Why haiku for nda-triage-agent:** NDA triage is a classification task against fixed criteria — no deep legal reasoning required. Haiku provides adequate accuracy for 13-criterion screening at 3–5× lower cost and latency than sonnet. The full review pipeline escalates to sonnet/opus for deeper analysis.

**Enrichment over the legal plugin's `/triage-nda`:** Tech-contracts enriches the triage with jurisdiction mapper (auto-trigger GDPR criterion 13 for EU/UK/California parties) and framework citations (GDPR Art. 28, CCPA § 1798.100 for cross-border NDAs). The legal plugin's version is jurisdiction-agnostic.

---

## Rejected Alternatives

### Full adoption of legal plugin's `/review-contract`

The legal plugin's review workflow is generic — it works from a configurable playbook but has no technology-specific clause libraries, no compliance regulation matrix, no deterministic Python validators, and no persona-specific prioritization. tech-contracts is already more sophisticated. Full adoption would replace a better system with a weaker one.

### Single-tier playbook (org-level only)

A single org-level playbook would miss a real pattern: sophisticated legal teams maintain separate standard positions for SaaS vendor vs. customer contracts, or tighter AI-first positions driven by EU AI Act obligations. The two-tier model captures this without requiring complex configuration.

### Playbook as source-of-truth (Option A — override)

Option A (playbook replaces framework positions) would make the plugin dependent on playbook completeness. An incomplete playbook would silently miss framework requirements. Option B (playbook augments) is safe-by-default: the framework always runs, the playbook only adds.

### NDA triage via full review pipeline with early exit

Alternative: run the full review pipeline but have the synthesizer detect NDA and produce a triage report instead of full output. Rejected because it still runs 7 agents (unnecessary compute) and the review-agent's clause library has no NDA clauses (it would produce a meaningless gap analysis before the synthesizer discards it).

---

## Consequences

**Positive:**
- Enterprise-ready: orgs can now encode their legal policy into the plugin
- NDA volume handled efficiently without touching the full pipeline
- Framework analysis is unchanged and backward-compatible — playbook is purely additive
- All new Python code follows project's TDD standard (pytest)
- `nda-triage-agent` introduces a haiku-tier agent — cheapest in the pipeline

**Negative / Trade-offs:**
- Playbook setup requires manual file creation (or running `/tech-contracts:setup-playbook`). Organizations with no playbook file see no behavior change — playbook delta is silently skipped.
- The `nda-triage-agent` haiku tier may miss nuanced NDA issues that a sonnet-tier review would catch. The triage output explicitly states this limitation and recommends `/tech-contracts:review` for complex or high-stakes NDAs.
- Two new files per contract type (playbook + overlay) add configuration surface area. Mitigated by the setup command.

---

## Implementation Notes

- `scripts/playbook_loader.py` must be the only entry point for playbook file I/O — agents do not read playbook files directly.
- Playbook entries that reference unknown `clause_id` values are silently preserved (the playbook may define org-specific clauses not in the standard library).
- The `.tech-contracts/` directory is gitignored by default to prevent playbook files (which may contain sensitive negotiation positions) from being committed to source control. Teams that want to version-control their playbooks should explicitly add exceptions.
