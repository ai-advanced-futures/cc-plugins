---
name: lenses-economic-value
description: Runs when the lens executor or the skill analyze needs the economic value lens. It measures the value that the offering and a competitor create, with the EVC framework.
user-invocable: false
---

# Economic Value Analysis Lens

## Purpose

Quantify the economic value each solution delivers because buyers ultimately choose based on value relative to price, not features.

## Input Required

- `intelligence-data.json` - Competitive data
- `jtbd-analysis.json` - Performance metrics (cascading input)
- `context-config.json` - Scope and customer context

## The Economic Value Framework

Based on McKinsey's Economic Value to Customer (EVC):

```
Total Value = Time Savings + Error Reduction + Revenue Impact + Risk Reduction
```

Each component:
- **Time Savings:** Hours saved × hourly cost
- **Error Reduction:** Errors avoided × cost per error
- **Revenue Impact:** Additional revenue × margin
- **Risk Reduction:** Risk probability reduction × cost if occurs

## Process

### 1. Time Savings Calculation

For each job step:
- Current time to complete (your product)
- Current time to complete (competitor)
- Time difference × frequency × hourly cost

```
Time Value = (Hours_Saved) × (Frequency/Month) × (Hourly_Cost)
```

### 2. Error Reduction Calculation

For each job step:
- Error rate with your product
- Error rate with competitor
- Difference × cost per error

```
Error Value = (Error_Rate_Reduction) × (Frequency) × (Cost_Per_Error)
```

### 3. Revenue Impact Calculation

Identify revenue-affecting outcomes:
- Faster time to market
- Higher conversion rates
- Better customer retention

```
Revenue Value = (Revenue_Increase) × (Margin) × (Probability_of_Achieving)
```

### 4. Risk Reduction Calculation

Identify risk mitigation:
- Compliance risk reduction
- Data loss prevention
- Business continuity

```
Risk Value = (Risk_Probability_Reduction) × (Cost_If_Risk_Occurs)
```

### 5. Value-to-Price Ratio

Compare total value to pricing:
- Your value / your price
- Competitor value / competitor price
- Ratio comparison

## Output Format

Write `value-analysis.json` to `data_dir` with the Write tool. Its shape is the schema file `${CLAUDE_PLUGIN_ROOT}/schemas/value-analysis.json`: read that file first. In each item of a competitor, write `competitor_id` and `competitor`.

No data: when no list of the schema gets an item from the data, write no `value-analysis.json` and no summary file. Do not write a file with empty lists, because the ingest gives NO PAGE for a file with no item. End with the line `NO DATA: economic-value: <reason>`.

```json
{
  "competitors": [
    {
      "competitor_id": "comp-001",
      "competitor": "Competitor A",
      "value_drivers": {
        "time_savings": {
          "hours_saved": 400,
          "value_per_hour": 45,
          "annual_value": 18000
        },
        "error_reduction": {
          "error_rate_reduction": 0.03,
          "cost_per_error": 35,
          "annual_value": 12600
        },
        "revenue_impact": {
          "revenue_increase": 5000,
          "annual_value": 5000
        }
      },
      "total_annual_value": 35600
    }
  ]
}
```

## Confidence Guidelines

Apply the standard confidence scale (HIGH/MEDIUM/LOW/SPECULATIVE, defined in confidence_scoring.py). Assign based on:

**High confidence:**
- Time savings verified with customers
- Error rates from actual usage data
- Pricing publicly available

**Medium confidence:**
- Time estimates from demos
- Error rates from reviews
- Pricing from sales intelligence

**Low confidence:**
- Time estimates from marketing
- Assumed error rates
- Estimated pricing

## Philosophy

<value_not_features>
Buyers care about outcomes, not capabilities.
Quantified value beats feature lists.
ROI is the ultimate comparison.
</value_not_features>

<conservative_estimates>
Under-promise on value calculations.
Start each assumption with the word "Assumption:".
Conservative estimates build credibility.
</conservative_estimates>

## Cascading Outputs

This lens informs:
- **Synthesis:** Value positioning recommendations
- **Recommendations:** Pricing strategy, value messaging

## Completion Protocol

After writing all output files:

**Write value-summary.json** to `data_dir` (from dispatch context):
{
  "lens": "economic-value",
  "completed_at": "{ISO 8601 timestamp}",
  "competitors_analyzed": N,
  "headline": "Best value/price ratio: {winner}; highest absolute EVC: {competitor}",
  "key_findings": [
    "Your EVC: ${amount} ({breakdown: time+error+revenue+risk})",
    "Best competitor EVC: ${amount} ({competitor})",
    "Your value/price ratio: {ratio} ({vs_competitors})",
    "TCO advantage: {you|competitor} by {amount} over {ANALYSIS_YEARS} years"
  ],
  "confidence": "{HIGH|MEDIUM|LOW|SPECULATIVE}",
  "warnings": [],
  "data_file": "value-analysis.json"
}

**Return to caller:** DONE: lens-economic-value
