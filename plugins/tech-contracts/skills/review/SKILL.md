---
name: tech-contracts:review
description: Review an existing technology contract — assess clause gaps, red flags, compliance exposure, and get persona-specific recommendations with a layered exec summary + gap analysis + redline output.
---

# tech-contracts:review

Use this skill to assess an existing contract. You will receive:

1. **Executive Summary** — RED/YELLOW/GREEN risk rating, top 3 critical findings, next steps
2. **Full Gap Analysis** — clause-by-clause assessment ranked by your persona priority
3. **Compliance Matrix** — per-regulation MEETS/FAILS/PARTIAL results with citations and deadlines
4. **Recommended Redline** — proposed additions and removals with framework citations (advisory — based on gap analysis, not a finalized revised draft)

## How to Start

Invoke the orchestrator with `workflow = review`:

> "Please review this contract for me."

Then provide:
- Your **persona**: consumer (receiving the service), seller (delivering the service), or consultant
- The **contract text** (paste it or provide a file path)
- The **contract type** if not obvious (SaaS, PaaS, Licensed, AI-first, Consulting)

The intake-agent will guide you through any missing context.

## What Gets Checked

- **Clause coverage** — every clause in the library for your contract type, ranked by persona priority
- **Compliance** — GDPR, CCPA, UK GDPR, EU AI Act, NIST AI RMF, ISO 42001, SOC 2, HIPAA (conditional)
- **Red flags** — problematic clauses present in your contract (e.g., "work made for hire" in software consulting)
- **Jurisdiction exposure** — which regulations apply based on party locations

## Pipeline

```
intake-agent (haiku)
  ↓
parallel: review-agent + compliance-agent  [SYNC A]
  ↓
parallel: redline-agent + synthesizer-agent (exec-summary mode)  [SYNC B]
  ↓
synthesizer-agent (full-assembly mode)
```
Note: The synthesizer runs twice. First pass (exec-summary mode) produces an immediate Layer 1 preview
for the user while redline completes. Second pass (full-assembly mode) produces the complete 4-layer output.
