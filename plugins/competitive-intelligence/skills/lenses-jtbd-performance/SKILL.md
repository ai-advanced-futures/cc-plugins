---
name: lenses-jtbd-performance
description: Runs when the lens executor or the skill analyze needs the JTBD performance lens. It compares the speed and the accuracy of each job step across competitors.
user-invocable: false
---

# JTBD Performance Analysis Lens

## Purpose

Compare how well solutions help customers accomplish their jobs because performance gaps on specific job steps reveal actionable competitive advantages and vulnerabilities.

## Input Required

- `intelligence-data.json` - Competitive data gathered in Phase 3
- `competitive-ecosystem.json` - Competitor list and classifications
- `context-config.json` - Analysis scope and depth

## Process

### 1. Job Decomposition

Break down the customer job into 8-15 sequential steps using the 6 universal phases:

| Phase | Description | Example Steps |
|-------|-------------|---------------|
| Understand | Define what needs to happen | Define requirements, Identify constraints |
| Plan | Determine approach | Select approach, Allocate resources |
| Execute | Do the core work | Perform tasks, Monitor progress |
| Assess | Evaluate results | Verify quality, Measure outcomes |
| Revise | Make corrections | Fix issues, Adjust approach |
| Conclude | Finalize and communicate | Document results, Share findings |

### 2. Performance Scoring

For each job step, score each competitor (including your product) on two dimensions:

**Speed (1-5 scale):**
- 1: Very slow, multiple days/weeks
- 2: Slow, hours to complete
- 3: Moderate, reasonable time
- 4: Fast, minutes to complete
- 5: Instant/automated

**Accuracy (1-5 scale):**
- 1: Many errors, unreliable
- 2: Frequent errors, needs checking
- 3: Occasional errors, acceptable
- 4: Rare errors, reliable
- 5: Perfect, no errors

### 3. Gap Calculation

Calculate performance gaps:
- **Significant gap:** 2+ point difference
- **Moderate gap:** 1 point difference
- **Parity:** Same score

Identify:
- Where you lead (your score > competitor)
- Where they lead (competitor score > yours)
- Parity points (equal scores)

### 4. Feature Mapping

Map job steps to specific features/capabilities:
- Which features enable performance on each step?
- What's missing that causes gaps?
- What could close gaps?

## Output Format

Write `jtbd-analysis.json` to `data_dir` with the Write tool. Its shape is the schema file `${CLAUDE_PLUGIN_ROOT}/schemas/jtbd-analysis.json`: read that file first. In each item of a competitor, write `competitor_id` and `competitor`.

No data: when no list of the schema gets an item from the data, write no `jtbd-analysis.json` and no summary file. Do not write a file with empty lists, because the ingest gives NO PAGE for a file with no item. End with the line `NO DATA: jtbd-performance: <reason>`.

Own offering: `competitor_performance` holds only the competitors of the run. Do not put the own offering in it, because the ingest stops on an id that is not a competitor of the run. Write the own scores and the gaps to each competitor in `jtbd-summary.json`.

```json
{
  "job_statement": "Get each supplier invoice approved and paid correctly and on time",
  "job_steps": [
    {
      "step_number": 1,
      "step_name": "Capture the invoice",
      "needs": [
        "Read the invoice fields with few errors"
      ]
    }
  ],
  "competitor_performance": [
    {
      "competitor_id": "comp-001",
      "competitor": "Competitor A",
      "overall_score": 7.5,
      "step_scores": [
        {
          "step_number": 1,
          "score": 8.5,
          "gaps": [
            "f-001: a new capture feature, few reviews yet"
          ]
        }
      ]
    }
  ]
}
```

## Confidence Factors

Apply the standard confidence scale (HIGH/MEDIUM/LOW/SPECULATIVE, defined in confidence_scoring.py). Assign based on:

**High confidence when:**
- Direct product access and testing
- Multiple customer testimonials
- Win/loss data supports findings

**Medium confidence when:**
- Product demos or documentation
- Review site mentions
- Limited testing

**Low confidence when:**
- Marketing claims only
- No direct verification
- Outdated information

## Philosophy

<job_centric>
Job performance matters more than features.
Customers hire products to get jobs done.
Score the job outcome, not the feature list.
</job_centric>

<gap_significance>
Not all gaps matter equally.
2+ point gaps are actionable.
1 point gaps are noise without volume.
</gap_significance>

## Cascading Outputs

This lens informs:
- **Forces Analysis:** Performance gaps → Push/Pull forces
- **Economic Value:** Job step improvements → Value quantification
- **Technology Disruption:** Job step complexity → AI replaceability

## Completion Protocol

After writing all output files:

**Write jtbd-summary.json** to `data_dir` (from dispatch context):
{
  "lens": "jtbd-performance",
  "completed_at": "{ISO 8601 timestamp}",
  "competitors_analyzed": N,
  "headline": "{your_best_steps} lead — {top_competitor} leads step {worst_gap_step} (+{gap_points}pts)",
  "key_findings": [
    "Biggest gap: Step {N}, {competitor} (score {their} vs your {yours})",
    "Your strongest step: Step {N} (score {S}, leads all competitors)",
    "Steps you lead overall: {N} of {total} job steps ({percentage}%)",
    "AI disruption risk: Steps {list} ({high|medium|low} exposure)"
  ],
  "confidence": "{HIGH|MEDIUM|LOW|SPECULATIVE}",
  "warnings": ["{any sparse data warnings}"],
  "data_file": "jtbd-analysis.json"
}

**Return to caller:** DONE: lens-jtbd
