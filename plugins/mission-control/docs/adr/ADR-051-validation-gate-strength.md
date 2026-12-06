# ADR-051 — ValidationGateStrength enum + decide_validation_gate_action

**Status:** Accepted
**Date:** 2026-05-30
**Supersedes:** —
**Cross-links:** ADR-050 (I-17 write-tracker — first consumer of this routing function), spec `docs/superpowers/specs/2026-05-30-mc-v3.25.0-validation-gates-design.md`.

## Context

Today, `_check_dpo_outputs_gate` reads `dispatch_context.automated` and either fails-hard (interactive) or fails-hard (automated) — the v3.24.0 honor-system gate ignores the boolean for the I-17 check. As mission-control adds more validation gates (synthesis-discipline classification, semantic-review thresholds, future RC4 back-stop), one-size-fits-all blocking is wrong.

L-108 RC6 identifies the failure mode: "validation gates can only block-always or warn-always; no nuance between interactive vs YOLO/automated modes."

## Decision

Introduce a typed primitive `ValidationGateStrength` (five values) + a pure routing function `decide_validation_gate_action(gate_result_ok, gate_strength, automated_mode) → ValidationGateDecision(action, diagnostic)`.

**The five strengths and their truth table (gate_result_ok=False; ok=True symmetrically returns PROCEED):**

| Python enum                    | YAML value                     | Interactive | Automated | Use case |
|--------------------------------|--------------------------------|-------------|-----------|----------|
| `BLOCK_ALWAYS`                 | `block-always`                 | BLOCK       | BLOCK     | Hard failure regardless of mode (default for I-17; default for any safety-critical gate) |
| `BLOCK_INTERACTIVE`            | `block-interactive`            | BLOCK       | WARN      | "Block when a human can fix it; warn in automation" (e.g., interactive review steps) |
| `WARN_INTERACTIVE_BLOCK_YOLO`  | `warn-interactive-block-yolo`  | WARN        | BLOCK     | "Trust the human to see and judge; reject automated runs that can't" (default for future RC4 back-stop) |
| `WARN_ALWAYS`                  | `warn-always`                  | WARN        | WARN      | Telemetry-only — gather data without blocking |
| `OFF`                          | `off`                          | PROCEED     | PROCEED   | Gate disabled — explicit user opt-out |

**Pass-path symmetry.** When `gate_result_ok=True`, every strength returns `PROCEED` with empty diagnostic. No strength-asymmetric behavior on the pass path — the routing function is monotonic in `gate_result_ok`.

**Routing is a pure function.** No I/O, no side effects. `_check_dpo_outputs_gate` (and future gate consumers) call it AFTER collecting `gate_result_ok` and BEFORE writing signals. This keeps the routing trivially testable (`test_validation_gate_router.py` covers the full truth table) and makes the same primitive trivially reusable by v3.25.1+ gates.

## Why a separate module from `lib/synthesis_discipline_routing.py`

`synthesis_discipline_routing.decide_synthesis_discipline_route` is a 4-value enum with different semantics (PROCEED/LOOP_BACK/SKIP/MISSING). The two routings share the structural pattern (pure function returning a decision dataclass) but the value sets, the inputs, and the consumers are different. Coupling them in one module would force one to evolve in lockstep with the other, which is anti-pattern.

## Config + schema

Mission-config opt-in at `.mission-NNN/mission-config.yaml::validation_gates`:

```yaml
validation_gates:
  i17_outputs_declaration: warn-always  # opt out of blocking for I-17
```

`schemas/mission-config.schema.yaml` validates the strength values via a locked enum. Doc-contract test (`TestValidationGateEnumLockstep`) asserts the YAML enum and the Python enum match exactly — drift in either side fails the test.

**Unknown gate names silent-skip with INFO log** (spec A-5 + Flow C4). v3.25.1 will register additional gate names; v3.25.0 readers must tolerate them without crashing. The INFO log surfaces typos today while keeping forward-compat for the v3.25.1 expansion.

## Consequences

**Positive:**
- Closes L-108 RC6 — per-gate granularity replaces mission-wide on/off.
- Forward-compat — `additionalProperties: true` on `validation_gates` reserves room for v3.25.1's `gated_paths` sub-block.
- Backward-compat — default `BLOCK_ALWAYS` matches v3.24.0 behavior; missing mission-config → defaults apply.

**Negative / risks:**
- Five-strength matrix could grow if users request more nuance (e.g., "warn first then block on second offense"). Accepted tradeoff — start with the documented five; widen only on real telemetry.
- Coordination cost — every new gate must declare a default strength + register itself in `REGISTERED_GATE_NAMES`. Documented in `lib/validation_gate_config.py`.

## Alternatives considered

- **Boolean per gate (`gate_X_enabled: true/false`).** Rejected — collapses to the 2-of-5 cases that BLOCK_ALWAYS and OFF cover; loses the interactive/automated distinction L-108 RC6 calls out.
- **Per-gate Python callable in config.** Rejected — turns config into a code surface (security + simplicity hit).
- **String DSL (`"block-when:not(automated)"`).** Rejected — parsing overhead + worse error messages than the enum.

## Implementation references

- `plugins/mission-control/lib/validation_gate_router.py` (enum + routing)
- `plugins/mission-control/lib/validation_gate_config.py` (loader)
- `plugins/mission-control/schemas/mission-config.schema.yaml` (locked enum)
- `plugins/mission-control/tests/unit/test_validation_gate_router.py` (16-row truth table)
- `plugins/mission-control/tests/unit/test_validation_gate_config.py` (7 loader cases)
- `plugins/mission-control/tests/unit/test_doc_contracts.py::TestValidationGateEnumLockstep`
- Spec: `docs/superpowers/specs/2026-05-30-mc-v3.25.0-validation-gates-design.md`
