---
name: tech-contracts:negotiate
description: Prepare negotiation positions on disputed contract clauses — uses thinktank:debate to argue both consumer and seller positions, then delivers clause-by-clause verdicts with walk-away points.
---

# tech-contracts:negotiate

Use this skill in two scenarios:

1. **Counterparty returned redlines** — The other party has sent back a marked-up contract and you need to decide what to accept, push back on, or walk away from.
2. **Proactive risk negotiation** — You have reviewed a contract and want negotiation positions on the clauses that carry the most risk (red flags + compliance failures) before signing.

In both cases, the orchestrator identifies the clauses to debate: red-flag findings from gap analysis + FAILS from the compliance report, deduplicated. For counterparty-redline scenarios, provide the redlined contract as input — the review pipeline will surface the relevant clauses automatically.

## How to Start

> "The customer sent back redlines on our MSA. Help me prepare negotiation positions."

Provide:
- Your **persona** (consumer or seller — determines which side you argue for)
- The **contract with redlines** (original + their proposed changes, or just the redlined version)

## What Happens

1. **Gap + compliance analysis** — identify which disputed clauses create real risk vs. which are minor
2. **Orchestrator identifies disputed clauses** — red-flag findings from gap analysis + FAILS from compliance report, deduplicated
3. **thinktank:debate per disputed clause** — one debate instance per clause, arguing both positions in parallel (batched in groups of 5 for large contracts)
4. **Negotiation positions** — for each clause: recommended position, acceptable middle ground, walk-away point

## Pipeline

```
intake-agent
  ↓
parallel: review-agent + compliance-agent  [SYNC A]
  ↓
[ORCHESTRATOR] Identify disputed clauses (red flags + compliance FAILS, deduplicated)
  ↓
parallel: thinktank:debate per clause  [SYNC B — all debates complete]
  ↓
synthesizer-agent (Layer 5: negotiate positions)
```

## Note on thinktank:debate

The `thinktank:debate` plugin is invoked once per disputed clause. For contracts with more than 5 disputed clauses, debates are processed in batches of 5 to prevent context overload. The synthesizer collects all verdicts before producing the final negotiation guide.
