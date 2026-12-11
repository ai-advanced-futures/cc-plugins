# ADR-015: Mission Synthesizer Agent and Structured Synthesis Degradation

**Superseded in part by:** ADR-072. The wave orchestrator is deleted; the session starts the synthesizer. This record stays as written.
**Status:** Accepted
**Date:** 2026-03-23
**Authors:** LFA Engineering
**Context:** mission-control plugin, v3.x — Benchmark Run 1 remediation (R-2, R-3, R-4)

---

## Context

### Problem 1: Catastrophic synthesis failure (R-2)

Benchmark Run 1 scenario fic-002 (DERMS/energy GTM) scored L3 = 0.000 against a native baseline of
0.820. The L3 judge received no evaluable content: `track_a_scores: []` (empty list, not zeros).

The live_runner's extraction logic:
```python
if strategy_output.exists():
    strategy_text = strategy_output.read_text()
else:
    strategy_text = run_result.raw_output   # ← fallback
```

`mission-summary.md` was absent (most likely: 80-turn limit exhausted before the orchestrator
reached synthesis), so the benchmark fell back to `raw_output` — the full orchestration stdout
including tool call metadata, JSON fragments, and completion signals. The L3 judge correctly
identified this as unevaluable and returned empty scores.

The other 4 scenarios produced scoreable `mission-summary.md` content despite identical routing
failures (routing_precision = 0.000 all 5). fic-002 is uniquely affected because its DERMS/energy
domain complexity (CAISO, PJM, FERC 2222, CCAs, VPPs) is the most specialized in the corpus —
the highest likelihood of exhausting the turn budget before synthesis.

### Problem 2: Signal coverage gaps (R-3)

The orchestrator's inline synthesis has no mechanism to verify that all DPO outcomes were addressed
in the final summary. Signals can be silently dropped when the orchestrator's context window is
partially compacted before the synthesis step.

### Problem 3: Cross-DPO coherence failures (R-4)

ICPs, market sizing, and pricing assumptions from different DPOs can contradict each other. No agent
currently reconciles these contradictions before the final summary is written.

### Problem 4: Unsafe fallback to raw_output

`raw_output` is structurally unscoreable — it is orchestration metadata, not strategy content.
Falling back to it produces `track_a_scores: []` (complete scoring failure) rather than a low
but honest score. This masks the severity of synthesis failures in benchmark metrics.

---

## Decision 1: Introduce `synthesizer-agent` (End-of-Mission Synthesis)

**Decision:** Create a dedicated `synthesizer-agent` (sonnet) that runs AFTER all DPOs complete.
It reads the DPO summaries (1 para each, ≤ 200 chars), performs signal coverage and coherence
passes, and writes `mission-summary.md`.

This is distinct from all existing quality gate agents:
- `eval-agent` — per-DPO, evaluates whether ONE DPO achieved its outcome (backward-looking, local)
- `mission-adapter` — per-DPO, replans REMAINING DPOs (forward-looking, local)
- `wave-orchestrator` — writes a ≤ 200 char wave summary; never reads artifact content

No existing agent does cross-DPO synthesis or writes `mission-summary.md`. This fills a structural
gap.

### Workflow

1. Reads all `dpoN-summary.md` files (1 para each — safe context budget)
2. Reads `pre-flight.yaml` for WHY statement and completion criterion
3. Checks all `mission-assessment-actions.json` files for `goal_drift_warning: true` (produced by
   mission-adapter — consumes existing signal rather than re-deriving)
4. **Signal coverage pass (R-3):** maps DPO summaries against original DPO `outcome` fields.
   Any DPO outcome with no corresponding summary content is flagged as a signal gap.
5. **Coherence reconciliation (R-4):** scans for contradictions across summaries (conflicting ICPs,
   contradictory market sizing, incompatible pricing assumptions).
6. Writes `mission-summary.md` with:
   - Goal achieved statement (references completion criterion from pre-flight)
   - Per-DPO synthesis bullets
   - `⚠️ Goal Drift Warning` section (if any mission-adapter flagged drift)
   - `⚠️ Signal Gap Warning` section (if R-3 finds uncovered DPO outcomes)
   - Coherence reconciliation notes (if R-4 finds contradictions)
7. Emits `DONE: synthesizer-agent`

### Always write something

The synthesizer-agent MUST write to `mission-summary.md` even when all inputs are absent:

```markdown
## Mission Synthesis (Incomplete)
WHY: [from pre-flight.yaml or "unavailable"]
Completion Criterion: [from pre-flight.yaml or "unavailable"]

⚠️ DPO summaries unavailable — synthesis is incomplete.
```

This scores near-zero but produces `track_a_scores` with values, not an empty list. A low honest
score is preferable to a structural zero.

### Turn budget reservation

The orchestrator reserves the last 8 turns for synthesizer-agent dispatch. When
`remaining_turns ≤ 8`, all remaining advisory quality gates are skipped and synthesizer-agent is
dispatched immediately. If remaining turns are insufficient even for the dispatch, the orchestrator
writes the minimum viable synthesis stub directly before terminating.

---

## Decision 2: Structured Degradation Ladder (Replace raw_output Fallback)

**Decision:** The benchmark live_runner replaces the `raw_output` fallback with a structured
degradation ladder. `raw_output` is NEVER used as strategy text under any circumstance.

```
Level 1 — mission-summary.md          (synthesizer-agent output — ideal)
Level 2 — concat dpoN-summary.md      (all 1-para dispatcher summaries — structured, scoreable)
Level 3 — WHY + completion criterion  (pre-flight.yaml extraction — minimal viable, scoreable)
Level 4 — SCORE_EMPTY                 (explicit zero — no content passed to L3 judge)
```

Each level is structured strategy content. The L3 judge can evaluate Levels 1–3 and assign honest
scores. Level 4 yields `track_a_scores: []` (judge receives nothing), which is the correct behavior
for a complete infrastructure failure — not a masked failure scored as zero via garbage input.

### Fallback selection logic (live_runner.py)

```python
strategy_text, fallback_level, fallback_reason = "", 4, "all_sources_absent"

if strategy_output exists and len > 0:
    strategy_text = strategy_output.read_text()
    fallback_level, fallback_reason = 1, "mission_summary_md"
elif any dpoN-summary.md files exist:
    strategy_text = "\n\n".join(summaries)
    fallback_level, fallback_reason = 2, "dpo_summaries_concat"
elif pre-flight.yaml exists:
    strategy_text = extract_why_and_criterion(pre_flight_yaml)
    fallback_level, fallback_reason = 3, "preflight_yaml_only"
# else: fallback_level=4, strategy_text="" → judge receives nothing → honest zero

write_json("content-provenance.json", {
    "fallback_level": fallback_level,
    "fallback_reason": fallback_reason,
    "strategy_text_bytes": len(strategy_text)
})
```

---

## Rejected Alternatives

**Bolt synthesis onto orchestrator with stronger prompting:** Rejected — same failure mode as R-1.
Under 80-turn pressure the orchestrator either skips synthesis or produces partial content.
Structural separation is the only reliable fix.

**Fallback to mission-adapter outputs:** `mission-assessment.md` files contain replanning analysis,
not strategy content. They would score poorly and conflate assessment quality with strategy quality.
Rejected: not strategy-equivalent content.

**raw_output as final fallback:** Definitively rejected. Benchmark Run 1 fic-002 is the proof case.
`raw_output` produces `track_a_scores: []` — a structural scoring failure that masks the true L3
score. A Level 4 `SCORE_EMPTY` is more honest and analytically useful.

**eval-agent as synthesizer:** eval-agent evaluates per-DPO goal achievement and outputs
`eval_memo.md` (max 200 words, structured as PASS/PARTIAL/FAIL assessments). Its output format and
content type are not strategy content — it cannot satisfy the L3 judge's evaluation rubric.

---

## Consequences

**Positive:**
- fic-002 class failures produce honest low scores (Level 2 or 3) rather than structural zeros
- Signal gaps and coherence issues are surfaced explicitly in `mission-summary.md` rather than
  silently dropped
- `mission-adapter`'s goal drift detection is consumed by synthesizer rather than re-derived,
  avoiding duplication
- Turn budget reservation prevents the most common cause of synthesis failure (F1.1)
- `content-provenance.json` makes every run's scoring basis auditable

**Negative:**
- synthesizer-agent dispatch after all DPOs adds wall-clock time to every mission (estimated
  1–3 turns for typical missions)
- Turn budget reservation means some advisory quality gates are skipped on turn-constrained runs.
  Advisory gates (ADR-013) are already non-blocking; this does not affect correctness.
- Level 2 and Level 3 fallbacks produce honest but low scores, which may make aggregate benchmark
  metrics appear worse than Level 1 scores. This is intentional — surfacing real quality degradation.

## Files Introduced / Modified

| File | Change |
|---|---|
| `agents/synthesizer-agent.md` | New agent — sonnet, tools: Read, Write |
| `agents/orchestrator.md` | Add synthesizer-agent dispatch after last DPO; add turn budget reservation |
| `tests/benchmark/live_runner.py` | Replace raw_output fallback with structured degradation ladder |
| `tests/benchmark/traces/` | `content-provenance.json` added per run |

## Related ADRs

- ADR-001: Thin orchestrator contract — synthesizer-agent completes the contract by owning synthesis
- ADR-004: StrategyBench architecture — L3 evaluation framework; this ADR ensures the judge
  receives scoreable content
- ADR-014: DPO dispatcher — writes dpoN-summary.md consumed by synthesizer-agent
- ADR-017: Benchmark audit trail — content-provenance.json is part of the failure classification schema

### Extensions (v3.17+, ADR-034/036)

Three extensions to the synthesizer workflow were added in the design handoff optimizations:

- **Step 1 extended:** Read `{mission_dir}/quality-watchlist.yaml` alongside existing inputs.
  Note any entries with `status: pending` — these are second-pass opportunities flagged but
  never actioned.
- **Step 3b added:** Failure Attribution Pass — classifies DPO failures into 4 attribution
  categories: `spec_gap | agent_error | validation_miss | customer_misunderstanding`. Unactioned
  pending watchlist entries (score ≥ 0.65) are classified as `validation_miss`.
- **Steps 4/5 extended:** Append `## Open Validation Questions` and
  `## Unactioned Second-Pass Opportunities` to `mission-summary.md`. Write
  `{mission_dir}/validation-needed.yaml` with derived questions and 14-day review window.

Cross-references: ADR-036 (validation loop), ADR-034 (quality watchlist).
