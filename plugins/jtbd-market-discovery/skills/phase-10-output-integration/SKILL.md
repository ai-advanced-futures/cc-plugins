---
name: phase-10-output-integration
description: Phase 10 of JTBD discovery — assemble final output from all phase files, rank opportunities by composite score, and generate executive summary + structured JSON
---

# Phase 10: Output Integration

**Goal:** Assemble all phase outputs into ranked opportunities + executive summary
**Duration:** 15-20 minutes
**Output:** `.jtbd-market-discovery/{session}/final-output.json` + executive summary

## Composite Scoring

`Composite = (ODI Score × 0.4) + (Financial Score × 0.35) + (Segment Score × 0.25)`

Where:
- **ODI Score** — from p6.json `opportunity_score` (normalize: `opportunity_score / 20 × 100`)
- **Financial Score** — from p7.json: `this_need_total_evc / max(all_needs_total_evc) × 100`
- **Segment Score** — from p8.json `percentage` × confidence weight: `high`=1.0, `medium`=0.5, `low`=0.25 → `percentage × weight × 100`

With no segment size (each segment `size_percent` is `null` or missing, or no segment), the score has no segment part: `segment_score` is `null`, `segment_basis` is `unknown`, and `Composite = (ODI Score × 0.4 + Financial Score × 0.35) / 0.75`.

## Output Schema (final-output.json)

```json
{
  "job_statement": "Ensure adequate team coverage during absences",
  "top_opportunities": [
    {
      "rank": 1,
      "need": "Prevent coverage gaps from forming during critical periods",
      "opportunity_score": 16.2,
      "evc_monthly": 1530,
      "wtp_validated": 75,
      "segment": "Crisis Avoiders (43%)",
      "composite_score": 87
    }
  ],
  "segments": [],
  "recommendations": []
}
```

## Downstream Integration

After Phase 10, the discover skill offers:
- `/product:explore` — turn the top opportunity into product requirements
- `/gtm` — build GTM strategy around validated opportunity
- `/pricing:price` — compute RIGHT_PRICE from EVC data
