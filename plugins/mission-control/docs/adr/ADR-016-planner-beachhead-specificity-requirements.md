# ADR-016: Planner Beachhead Specificity Requirements

**Status:** Accepted
**Date:** 2026-03-23
**Authors:** LFA Engineering
**Context:** mission-control plugin, v3.x — Benchmark Run 1 remediation (R-5)

---

## Context

Benchmark Run 1 Track A evaluation found a consistent pattern across market discovery DPOs:
beachhead segment definitions were generic rather than specific. L3 scoring rubric for ICP precision
(Track A principle: "ICP precision") penalizes segment descriptors that lack:

1. Named specialty (e.g., "interventional cardiologists" vs. "physicians")
2. Geography (e.g., "Southeast US" vs. "US market")
3. Practice size (e.g., "independent practices 2–10 physicians" vs. "small practices")
4. Buyer archetype (e.g., "practice manager with EMR budget authority" vs. "decision maker")

These are not stylistic preferences — they are evaluation criteria in the L3 rubric. Generic
beachhead definitions produce lower Track A scores on ICP precision regardless of the quality
of the surrounding analysis.

The planner currently generates DPO prompts without beachhead-specificity requirements. When
a DPO pathway involves market discovery, ICP definition, or segment targeting, the generated
prompt does not instruct the executing plugin or agent to produce specific segment definitions.

This is a planner-level gap: the specificity requirement should be injected at plan generation
time so it propagates into the DPO prompt, then into the plugin dispatch context, and finally
into the executing plugin's output.

---

## Decision: Inject Specificity Block into Market Discovery DPO Prompts

**Decision:** The planner detects DPOs whose `pathway`, `outcome`, or `context` contains
market discovery signals and injects a `SPECIFICITY REQUIRED` block into the DPO prompt.

### Detection signals

A DPO triggers specificity injection if its fields contain any of:
- `pathway`: `market-discovery`, `beachhead`, `icp`, `segment`, `customer-discovery`
- `outcome`: `identify segment`, `define ICP`, `size market`, `prioritize segment`
- `context`: `who is the customer`, `target market`, `buyer profile`

Detection is case-insensitive substring match. False positives (injecting the block on a DPO
that doesn't need it) are acceptable — the block is advisory instruction, not a hard constraint.

### Injected block

```
SPECIFICITY REQUIRED for market segment definitions:
- Named specialty or vertical (e.g., "interventional cardiologists", not "physicians")
- Geography scope (e.g., "Southeast US independent practices", not "US market")
- Practice/org size (e.g., "2–10 physician independent practices", not "small practices")
- Buyer archetype with budget authority (e.g., "office manager controlling EMR budget")
Generic segment descriptors without these four dimensions are not acceptable in this output.
```

This block is appended to the DPO `context` field, not the `outcome` field, so it informs
execution without changing the success criterion.

### Propagation path

```
planner.md (detection + injection)
  → dpo-plan.json (DPO context field contains specificity block)
    → dpo-dispatcher.md (passes full DPO descriptor to plugin)
      → plugin agent (receives specificity requirement in dispatch prompt)
        → plugin output (segment definitions at required specificity level)
          → synthesizer-agent (includes specific segment definitions in mission-summary.md)
```

---

## Rejected Alternatives

**Post-hoc specificity check in eval-agent:** eval-agent runs per-DPO and could check output
specificity. Rejected: fixes failure after it occurs rather than preventing it. The round-trip
cost (dispatch plugin → evaluate → re-dispatch for specificity) is expensive and not guaranteed
to converge in a turn-constrained environment.

**Specificity check in synthesizer-agent:** The synthesizer could flag generic beachhead definitions
during the coherence pass. Rejected: by synthesis time, the DPO is complete and cannot be re-run
without restarting the mission. Surfacing the issue in the summary is useful for reporting but
does not improve the score for that run.

**Hardcode specificity requirements in each plugin's agent prompt:** Each plugin (gtm,
jtbd-market-discovery) could include specificity requirements in its own system prompt. Rejected:
the planner's DPO context is the point of customization for mission-specific requirements. Plugin
prompts should express general capability, not mission-specific instructions.

**LLM-based detection of market discovery DPOs:** Use the planner LLM to classify each DPO and
decide whether to inject. Rejected: substring match is deterministic, transparent, and testable.
LLM-based detection adds non-determinism and cannot be unit-tested reliably.

---

## Consequences

**Positive:**
- ICP precision dimension of Track A rubric is directly addressed at plan generation time
- Specificity requirement propagates through the full dispatch chain without requiring changes
  to individual plugins
- Detection is testable: unit tests can verify injection logic against known DPO descriptors
- False positive rate (injecting when not needed) has no negative effect — the block is
  instructive, not constraining

**Negative:**
- DPO context fields grow slightly larger (≈ 80 tokens per injected block). At 4 DPOs per
  mission, this adds ≈ 320 tokens to `dpo-plan.json`. Within acceptable budget.
- Specificity injection cannot fix missions where the required specificity information does not
  exist in the scenario corpus — if the input scenario doesn't name a specialty or geography,
  the executing plugin will produce the most specific output it can from available context.

## Files Modified

| File | Change |
|---|---|
| `agents/planner.md` | Add market discovery signal detection and specificity block injection |
| `lib/specificity_injector.py` | New Python utility — substring detection + block injection, unit-testable |
| `schemas/dpo-descriptor.schema.yaml` | Document `specificity_injected: bool` field on DPO context |

## Related ADRs

- ADR-014: DPO dispatcher — passes DPO descriptor (including injected context) to plugin
- ADR-015: Mission synthesizer — coherence pass can flag specificity gaps if injection failed
  to propagate through an inline-generated DPO
