---
name: lenses-strategic-positioning
description: Runs when the lens executor or the skill analyze needs the strategic positioning lens. It finds the business model, the moats and the weak points of a competitor.
user-invocable: false
---

# Strategic Positioning Analysis Lens

## Purpose

Understand how competitors position in the market and identify their sustainable advantages and vulnerabilities because strategic context determines long-term competitive dynamics.

## Input Required

- `intelligence-data.json` - Competitive data
- `competitive-ecosystem.json` - Competitor classifications

## Framework Components

### 1. Business Model Analysis

**Revenue Model:**
- Subscription (monthly/annual)
- Usage-based
- Transaction-based
- Freemium + premium
- Enterprise licensing

**Pricing Strategy:**
- Premium positioning
- Value positioning
- Low-cost leader
- Penetration pricing

**Go-to-Market:**
- Sales-led (enterprise)
- Product-led (self-serve)
- Partner-led (channel)
- Hybrid

### 2. Target Market Analysis

**Ideal Customer Profile:**
- Company size (SMB/Mid-Market/Enterprise)
- Industry focus
- Use case focus
- Geographic focus

**Segment Strategy:**
- Horizontal (cross-industry)
- Vertical (industry-specific)
- Niche (specific use case)

### 3. Competitive Moats Assessment

Based on Hamilton Helmer's 7 Powers:

| Moat Type | Description | Durability |
|-----------|-------------|------------|
| Network Effects | Value increases with users | Very High |
| Switching Costs | Cost/pain of leaving | High |
| Scale Economies | Cost advantages at scale | High |
| Brand | Recognition and trust | Medium |
| Cornered Resource | Exclusive access | Medium |
| Counter-Positioning | Incumbent can't copy | Medium |
| Process Power | Embedded capabilities | Low-Medium |

For each competitor, assess:
- Which moats do they have?
- How strong is each moat?
- Are moats growing or eroding?

### 4. Strategic Vulnerabilities

Identify weaknesses:
- **Dependency risks:** Single customer, platform, technology
- **Execution gaps:** Slow innovation, poor support
- **Market risks:** Segment shifts, disruption exposure
- **Financial risks:** Funding, profitability
- **Organizational:** Leadership, culture, talent

## Process

### 1. Analyze Each Competitor

For each Tier 1-2 competitor:
- Document business model
- Map target market
- Assess moats (score 1-5 each)
- Identify vulnerabilities
- Determine strategic intent

### 2. Comparative Positioning

Create positioning map:
- X-axis: Target market breadth
- Y-axis: Solution depth
- Plot all competitors

### 3. Strategic Implications

For each competitor:
- What is their theory of winning?
- Where are they investing?
- What might they do next?
- How might they respond to you?

## Output Format

Write `strategic-analysis.json` to `data_dir` with the Write tool. Its shape is the schema file `${CLAUDE_PLUGIN_ROOT}/schemas/strategic-analysis.json`: read that file first. In each item of a competitor, write `competitor_id` and `competitor`.

No data: when no list of the schema gets an item from the data, write no `strategic-analysis.json` and no summary file. Do not write a file with empty lists, because the ingest gives NO PAGE for a file with no item. End with the line `NO DATA: strategic-positioning: <reason>`.

```json
{
  "competitors": [
    {
      "competitor_id": "comp-001",
      "competitor": "Competitor A",
      "business_model": "Per-seat subscription with a usage fee for payments",
      "positioning": "An all-in-one payables suite for mid-size finance teams",
      "moats": [
        {
          "type": "switching_costs",
          "strength": "strong",
          "description": "Payment and ledger links make a move costly (f-002)"
        }
      ],
      "vulnerabilities": [
        "A long roll out time"
      ]
    }
  ]
}
```

## Philosophy

<moats_are_real>
Not all advantages are moats.
True moats compound over time.
Claimed moats need evidence.
</moats_are_real>

<vulnerabilities_are_opportunities>
Every competitor has weaknesses.
Execution gaps are exploitable.
Strategic misalignment creates openings.
</vulnerabilities_are_opportunities>

## Cascading Outputs

This lens informs:
- **Synthesis:** Strategic opportunities and threats
- **Recommendations:** Competitive positioning strategy

## Completion Protocol

After writing all output files:

**Write strategic-summary.json** to `data_dir` (from dispatch context):
{
  "lens": "strategic-positioning",
  "completed_at": "{ISO 8601 timestamp}",
  "competitors_analyzed": N,
  "headline": "Strongest moat: {competitor} ({moat_type}); biggest vulnerability: {competitor} ({reason})",
  "key_findings": [
    "Your positioning: {descriptor}",
    "Strongest competitor moat: {competitor} — {moat_type} (depth: {High|Medium|Low})",
    "Most vulnerable competitor: {competitor} — {reason}",
    "Best expansion opportunity: {segment|geography}"
  ],
  "confidence": "{HIGH|MEDIUM|LOW|SPECULATIVE}",
  "warnings": [],
  "data_file": "strategic-analysis.json"
}

**Return to caller:** DONE: lens-strategic
