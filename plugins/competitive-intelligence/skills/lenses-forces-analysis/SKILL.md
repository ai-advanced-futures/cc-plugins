---
name: lenses-forces-analysis
description: Runs when the lens executor or the skill analyze needs the forces lens. It finds the switching dynamics (push, pull, anxiety, habit) between a competitor and the offering.
user-invocable: false
---

# Forces Analysis Lens

## Purpose

Understand what creates momentum for customers to switch solutions because switching dynamics determine competitive wins more than feature comparisons.

## Input Required

- `intelligence-data.json` - Competitive data
- `jtbd-analysis.json` - Performance gaps (cascading input)
- `competitive-ecosystem.json` - Competitor context

## The Four Forces Framework

Based on Bob Moesta's Forces of Progress:

```
                    SWITCHING
                        ↓
    ┌───────────────────────────────────────┐
    │                                       │
    │  PUSH ──────────→  ←─────── PULL     │
    │  (Pain with       (Attraction to     │
    │   current)         new solution)     │
    │                                       │
    │  HABIT ─────────→  ←─────── ANXIETY  │
    │  (Inertia with    (Fear of           │
    │   current)         change)           │
    │                                       │
    └───────────────────────────────────────┘
```

**Forces pushing toward switch:**
- Push: Pain with current solution
- Pull: Attraction to new solution

**Forces resisting switch:**
- Anxiety: Fear of change
- Habit: Comfort with current

## Process

### 1. Map Push Forces

Identify pain points with current solutions:
- What frustrates customers about incumbents?
- What job steps are underserved?
- What triggers active searching?

Link to JTBD gaps:
- Performance gap → Push force strength

### 2. Map Pull Forces

Identify attractions to competitors:
- What do they promise?
- What capabilities attract attention?
- What outcomes do they enable?

Link to JTBD strengths:
- Performance advantage → Pull force strength

### 3. Map Anxiety Forces

Identify switching concerns:
- Implementation complexity
- Learning curve
- Integration risks
- Cost of migration
- Vendor stability

### 4. Map Habit Forces

Identify inertia factors:
- Existing workflows depend on current tool
- Team familiarity
- Sunk cost in customization
- Organizational resistance to change

### 5. Calculate Force Balance

For each competitor relationship:
- Net switching pressure = (Push + Pull) - (Anxiety + Habit)
- Positive = likely to switch
- Negative = likely to stay

## Output Format

Write `forces-analysis.json` to `data_dir` with the Write tool. Its shape is the schema file `${CLAUDE_PLUGIN_ROOT}/schemas/forces-analysis.json`: read that file first. In each item of a competitor, write `competitor_id` and `competitor`.

No data: when no list of the schema gets an item from the data, write no `forces-analysis.json` and no summary file. Do not write a file with empty lists, because the ingest gives NO PAGE for a file with no item. End with the line `NO DATA: forces-analysis: <reason>`.

```json
{
  "competitors": [
    {
      "competitor_id": "comp-001",
      "competitor": "Competitor A",
      "forces": {
        "push": [
          "Buyers of Invoice Flow lack built-in payments"
        ],
        "pull": [
          "f-002: payments come with capture at no extra price"
        ],
        "anxiety": [
          "Fear of losing the ledger links after a move"
        ],
        "habit": [
          "The team already uses the Acme Rival approval screens"
        ]
      },
      "net_force": "moderate_switch"
    }
  ]
}
```

## Force Strength Scoring

| Score | Strength | Description |
|-------|----------|-------------|
| 1-2 | Low | Minor factor, easily overcome |
| 3-4 | Medium | Notable factor, influences some |
| 5-6 | High | Strong factor, influences many |
| 7-8 | Very High | Dominant factor, hard to overcome |

## Total Score Calculation

**total_score** for each force = SUM of individual factor strength scores

Strength to numeric value mapping:
- Low strength: 1
- Medium strength: 2
- High strength: 3
- Very High strength: 4

**net_switching_pressure** = (push.total_score + pull.total_score) - (anxiety.total_score + habit.total_score)

Positive net_switching_pressure (>2) = strong switch trigger
Negative net_switching_pressure (<-2) = strong retention
Near zero (-2 to +2) = balanced forces

## Philosophy

<switching_is_complex>
A switch needs a feature and an emotional force together.
Emotional forces matter as much as rational.
Habit and anxiety often win.
</switching_is_complex>

<link_to_jobs>
Push forces trace to job performance pain.
Pull forces trace to job performance promise.
Abstract forces without job context are weak.
</link_to_jobs>

## Cascading Outputs

This lens informs:
- **Synthesis:** Forces balance → Strategic implications
- **Recommendations:** Force manipulation opportunities

## Completion Protocol

After writing all output files:

**Write forces-summary.json** to `data_dir` (from dispatch context):
{
  "lens": "forces-analysis",
  "completed_at": "{ISO 8601 timestamp}",
  "competitors_analyzed": N,
  "headline": "Strongest pull: {top_pull_force}; highest anxiety: {top_anxiety_force}",
  "key_findings": [
    "Primary push force: {force} (intensity: {High|Medium|Low})",
    "Primary pull force: {force} (competitor: {name})",
    "Strongest habit barrier: {habit}",
    "Net switching pressure: {positive=toward switching|negative=against}"
  ],
  "confidence": "{HIGH|MEDIUM|LOW|SPECULATIVE}",
  "warnings": [],
  "data_file": "forces-analysis.json"
}

**Return to caller:** DONE: lens-forces
