# ADR-052 — PreToolUse Universal Back-Stop Hook

**Status:** Accepted (v3.25.1)
**Date:** 2026-05-31
**Authors:** Luis F. Amadeo
**Successor of:** ADR-051 (validation-gate strength enum — second consumer)

## Context

Lumina mission-003 retrospective L-108 identified RC4 ("direct-dispatch passivity"): when a user invokes a watched plugin subagent OUTSIDE the current DPO's planned `agents:` block, the v3.25.0 honor-system + write-tracker gates do not fire because they only evaluate at execute-stage exit — the off-plan subagent has already completed by then. The bundled v3.25.0 spec proposed a Part 3 PreToolUse hook to close this gap but used a FABRICATED contract (`{"action": "allow|deny"}`) — splitting the release was the path that let v3.25.1 draft against Anthropic's actual documented contract.

## Decision

Register a NEW PreToolUse:Task hook (`hooks-handlers/pretool-back-stop.sh`) that:
1. Reads the stdin JSON envelope per Anthropic's documented shape (`session_id`, `cwd`, `hook_event_name`, `tool_name`, `tool_input`).
2. Resolves the active mission via `cwd` glob (`.mission-*`) + active-mission-YAML resolution (single-active-mission scope in v3.25.1).
3. Reads `user_preferences.control_mode` from the per-mission YAML for mode detection.
4. Calls the pure routing function `lib/pretool_back_stop.py::should_back_stop_dispatch()` with `tool_input.subagent_type`, the DPO `agents:` block, gate strengths from `mission-config.yaml::validation_gates`, the `_DEFAULT_WATCHED_SUBAGENT_PREFIXES` constant, and the normalized mode.
5. Emits structured JSON: `permissionDecision: "allow"` + `additionalContext` for WARN, `permissionDecision: "deny"` + `permissionDecisionReason` for DENY, empty stdout for PROCEED.

Reuses the v3.25.0 `ValidationGateStrength` enum + `decide_validation_gate_action` pure routing — same primitive, second consumer.

## Mode-detection design (R1-T1-A trap closure)

The back-stop reads `user_preferences.control_mode` from the per-mission YAML written by `PersistenceManager.save_mission_state` (persistence.py:77-101). This is the authoritative persisted field; the schema-canonical enum is `[full_control, milestone_review, yolo_mode]` (mission-state.schema.yaml:29).

Normalization: case-insensitive prefix match. `yolo*` → mode=`yolo` (automated arm). `control*` / `full*` / `milestone*` → mode=`interactive`. Defensive prefix-match also tolerates the short forms (`yolo`, `control`, `milestone`) that may leak from failure_handler normalizer OUTPUT or user-level `config.json`.

EXPLICITLY NOT used:
- `execution-state.yaml::control_mode` — that field is per-failure-record (nested under `plugin_failures_schema.items.properties` at lines 174-177), NOT mission-level.
- `next_action()`'s `mode` parameter — that's per-CLI caller scope, NOT persisted.
- `mission_rigor` — that's per-DPO rigor with values `{minimal, standard, high}`.

The mode parameter to `should_back_stop_dispatch` is typed `Literal["interactive", "yolo"]` — `"automated"` is dead code if used.

## §asymmetry-rationale — Theme 1 fail-open vs Theme 2/3 fail-safe

The Theme 2/3 governing principle is "fail-safe to v3.24.0 behavior — no error path returns PROCEED." Theme 1 (back-stop hook) EXPLICITLY DEVIATES — every back-stop hook failure returns PROCEED. The asymmetry:

- Theme 2's write-tracker WARN/BLOCK is honor-bypass-detection — false NEGATIVES matter (silently weakening enforcement is the cost).
- Theme 1's back-stop DENY is preventing valid work — false POSITIVES matter MORE (silently breaking the user's session is the cost).

The deviation is documented in spec §Error handling and is the authoritative resolution of the apparent contradiction.

## Truth table

| ValidationGateStrength | Interactive arm | Automated arm (mode == 'yolo') |
|---|---|---|
| BLOCK_ALWAYS | BLOCK → DENY | BLOCK → DENY |
| BLOCK_INTERACTIVE | BLOCK → DENY | WARN → WARN |
| WARN_INTERACTIVE_BLOCK_YOLO (default) | WARN → WARN | BLOCK → DENY |
| WARN_ALWAYS | WARN → WARN | WARN → WARN |
| OFF | PROCEED → PROCEED | PROCEED → PROCEED |

For `gate_result_ok=True` (planned dispatch — subagent IN DPO agents block), every strength returns PROCEED unconditionally (symmetric pass-path contract from ADR-051).

## Ad-hoc allowlist (always-PROCEED)

`{"Explore", "general-purpose", "claude"}` — these are sanctioned ad-hoc helpers and never gated.

## Watched subagent prefixes

33 entries (regenerated from installed plugins at brainstorm time 2026-05-31) covering all current domain plugins. Excludes orchestration plugins (`mission-control`, `plan-execution`). Per-mission override deferred to v3.25.2.

## Consequences

**Positive:**
- Closes L-108 RC4 — off-plan dispatches now visible (WARN) and blockable (DENY in yolo).
- Reuses v3.25.0 primitives — minimal new code surface.
- Anthropic-documented contract (Context7-verified) — no fabricated shapes.

**Negative:**
- Default `WARN_INTERACTIVE_BLOCK_YOLO` is opinionated — users may need to relax via `validation_gates: {direct_dispatch_back_stop: off}`.
- Single-active-mission scope is a v3.25.1 limitation (multi-mission deferred to v3.25.2).
