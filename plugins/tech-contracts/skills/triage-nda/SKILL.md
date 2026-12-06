---
name: tech-contracts:triage-nda
description: Fast-lane NDA screening — classify incoming NDAs as GREEN/YELLOW/RED in seconds without running the full review pipeline. Enriched with tech-contracts framework citations (GDPR, CCPA cross-border triggers, jurisdiction mapper).
---

# /tech-contracts:triage-nda

Rapid NDA screening. Classify for routing: `sign now` / `route to counsel` / `do not sign`.

## When to Use

- Incoming NDAs that need quick routing decisions before a meeting or deadline
- High-volume NDA queues (procurement, partnerships, sales)
- Pre-screening before deciding whether full `/tech-contracts:review` is warranted

## When NOT to Use

- NDAs embedded inside MSAs or other commercial agreements → use `/tech-contracts:review`
- NDAs for M&A transactions → use `corporate-development` pipeline
- When you need a full redline proposal → use `/tech-contracts:review`

## Invocation

```
/tech-contracts:triage-nda
```

Paste or attach the NDA, or provide a file path.

## Pipeline

```
intake-agent (NDA mode)
  |
nda-triage-agent (13-criterion screen + playbook delta if loaded)
  |
synthesizer-agent (triage report)
```

Total agents: 3. Typical runtime: ~60 seconds (vs. 3–5 minutes for full review).

## Output

```
NDA Triage Report
=================
Classification: GREEN | YELLOW | RED
Routing: sign / route to counsel / do not sign

Screening Results (13 criteria)
Issues Found (with suggested fixes for YELLOW/RED items)
Playbook Delta (if org playbook is loaded)
Recommendation + Next Steps
```

## Enrichments Over Generic NDA Review

| Capability | Generic review | tech-contracts:triage-nda |
|---|---|---|
| Cross-border GDPR/CCPA triggers | Manual | Auto-detected from jurisdiction mapper |
| Jurisdiction classification | None | Exclusive/non-exclusive/asymmetric via HCCH typing |
| Org playbook integration | None | Two-tier playbook delta if `.tech-contracts/playbook.md` exists |
| Framework citations | None | ABA SaaS, GDPR Art. 28, CCPA § 1798.100 where applicable |

## Setting Up Your Playbook

To configure your org's standard NDA positions, run:

```
/tech-contracts:setup-playbook
```

This creates `.tech-contracts/playbook.md` and optionally `.tech-contracts/playbook-nda.md` with your standard positions, acceptable ranges, and escalation triggers.
