---
name: marketing-gtm-funnel
description: Designs the acquisition funnel. It defines each AARRR stage and its metric, the MQL, SQL and SAL, and the choice between a product-led (PLG) and a sales-led (SLG) motion. Use when the user asks "design our funnel", "define an MQL" or "PLG or sales-led". For the handoff SLAs and the revenue math between marketing and sales use marketing-unified-funnel. To find the bottleneck of a live funnel use frameworks-aarrr-metrics. Only a coach plugin uses marketing-funnel-runner.
---

# GTM Funnel Design

## Purpose

Design the full customer acquisition funnel with clear stage definitions, measurable metrics, and a motion choice (PLG vs SLG). A funnel without stage definitions is not a funnel — it's hope.

## Stage Definitions

### AARRR Stage Metrics

| Stage | Definition | Key Metric | Aha Moment |
|---|---|---|---|
| Acquisition | User discovers product | Unique visitors, Signups | First touch |
| Activation | User gets first value | % activated in 24h | [Define for your product] |
| Retention | User returns | WAU/MAU ratio, D7/D30 retention | Habitual use formed |
| Referral | User invites others | Viral coefficient k | Delight exceeded expectation |
| Revenue | User pays | Conversion %, MRR | Value proven before payment |

### MQL Definition
Marketing Qualified Lead: a contact who has demonstrated intent signals strong enough to be worth sales attention.

Standard signals: downloaded gated content + visited pricing page + email opened 3x in 30 days. Define for your specific motion.

### SQL Definition
Sales Qualified Lead: MQL that sales has reviewed and confirmed matches ICP criteria.

### SAL Definition
Sales Accepted Lead: SQL that has responded to outreach and accepted a meeting.

## Motion Choice: PLG vs SLG

| Signal | PLG | SLG |
|---|---|---|
| ACV < $5K | ✓ | |
| Self-serve possible | ✓ | |
| ACV > $25K | | ✓ |
| Requires procurement | | ✓ |
| Both | Hybrid: PLG-assisted SLG | |

## Output
`funnel-metrics.json` with current metrics, targets, and motion choice.
