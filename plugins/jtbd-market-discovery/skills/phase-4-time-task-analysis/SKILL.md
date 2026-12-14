---
name: phase-4-time-task-analysis
description: Phase 4 of JTBD discovery — quantify baseline effort (time, errors, costs) for each job step to establish the before/after comparison used in EVC calculation
---

# Phase 4: Effort Quantification (Time-Task Analysis)

**Goal:** Quantify baseline effort for each job step in dollar terms
**Duration:** 30-45 minutes
**Output:** Baseline costs → written to `.jtbd-market-discovery/{session}/p4.json`

## What We Measure

For each job step, quantify:
1. **Time spent** — the time of all people in 1 execution of the job, and the executions in 1 year
2. **Error rate** — the percent of executions with an error, and the cost of 1 error
3. **Opportunity cost** — value of work displaced

## Hourly Rate Guidelines

Use this table only for an estimate. A rate that the person gave wins.

| Segment | Typical Hourly Rate |
|---------|---------------------|
| B2C consumer | \$20-40/hr |
| SMB manager | \$50-100/hr |
| Enterprise executive | \$150-300/hr |
| Knowledge worker | \$75-150/hr |

## Dollar Value Calculation

```
labor_cost_per_execution = total_minutes / 60 × hourly_rate
error_cost_per_execution = error_rate_percent / 100 × cost_per_error
total_cost_per_execution = labor_cost_per_execution + error_cost_per_execution
annual_cost_per_customer = total_cost_per_execution × frequency.numeric
```

`total_minutes` is the time of all people of 1 execution, so it already counts each person of `people_involved`. `frequency.numeric` is the number of executions in 1 year. When the job has a risk cost of 1 execution, add it to `total_cost_per_execution` too.

## Output Schema (p4.json)

```json
{
  "job": "Get to destinations on time",
  "frequency": {"value": "daily", "numeric": 365, "confidence": "high", "source": "industry surveys"},
  "time_baseline": {
    "total_minutes": 45,
    "breakdown": {"UNDERSTAND": 5, "PLAN": 10, "EXECUTE": 25, "ASSESS": 5},
    "confidence": "medium",
    "source": "customer interviews"
  },
  "effort_baseline": {
    "people_involved": 1,
    "hourly_rate": 35,
    "hourly_rate_source": "estimate",
    "labor_cost_per_execution": 26.25,
    "confidence": "high"
  },
  "error_baseline": {
    "error_rate_percent": 15,
    "cost_per_error": 50,
    "cost_per_error_source": "estimate",
    "error_cost_per_execution": 7.50,
    "confidence": "medium",
    "source": "estimated from lateness frequency"
  },
  "total_cost_per_execution": 33.75,
  "annual_cost_per_customer": 12318.75,
  "high_impact_needs": []
}
```

## Why This Matters

Phase 4 output feeds Phase 7 (EVC Calculation) — baseline is current cost, EVC is how much your solution saves.
