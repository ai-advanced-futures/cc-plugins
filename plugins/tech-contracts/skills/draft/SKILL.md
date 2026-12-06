---
name: tech-contracts:draft
description: Draft a new technology contract from scratch or improve an existing template — uses the clause library as a checklist and cites every clause to its governing framework.
---

# tech-contracts:draft

Use this skill to generate a complete, framework-grounded contract. Two modes:

## Fresh Draft (New Contract)

> "Draft a SaaS agreement for my product."

The draft-agent (opus) will ask you:
1. Contracting parties and locations
2. Contract term and renewal terms
3. Payment structure
4. Governing law and jurisdiction
5. Special business terms

Then generates a complete contract with every clause cited to its governing framework.

## Template Improvement

> "Improve this contract template I received from a customer."

Paste or attach the existing template. The pipeline will:
1. Run gap analysis on the template (review-agent)
2. Draft an improved version addressing all gaps (draft-agent)
3. Run compliance check on the improved draft — not the original (compliance-agent)
4. Generate an annotated redline showing every change (redline-agent)

## Pipeline

**Fresh:**
```
intake-agent → draft-agent (opus) → compliance-agent [SYNC] → synthesizer-agent
```

**Template:**
```
intake-agent → review-agent → draft-agent → compliance-agent [SYNC] → redline-agent → synthesizer-agent
```

Note: In the template pipeline, compliance-agent runs **after** draft-agent completes so it checks the improved draft, not the original template.
