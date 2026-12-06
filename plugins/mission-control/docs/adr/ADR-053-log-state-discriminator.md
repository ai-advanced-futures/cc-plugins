# ADR-053 — Log-State Discriminator (Case-(a)/(b)/(c) Wiring)

**Status:** Accepted (v3.25.1)
**Date:** 2026-05-31
**Authors:** Luis F. Amadeo
**Successor of:** ADR-050 (i17 write-tracker)

## Context

v3.25.0 shipped the I-17 write-tracker (ADR-050) + `ValidationGateStrength` enum (ADR-051) + a SessionStart handler (`i17-session-start-marker.sh`) that creates `.mission-control/hook-registration-marker`. v3.25.0 reserved two reason strings in `lib/i17_write_tracker.py`'s docstring (`log_predates_stage_entry`, `mission_predates_v3.25.0_hook`) marked `# v3.25.1 — reserved, not yet returned`. v3.25.0's `_check_dpo_outputs_gate` contained a SCOPE-DEFERRAL block conservatively collapsing the three log-absent branches (a, b, c) into "missing_log → tracker silent; honor drives."

v3.25.1 wires the discriminator.

## Decision

Add a NEW pure function `classify_log_state(*, dpo_dir, entered_at_iso, marker_path) -> LogStateClassification` to `lib/i17_write_tracker.py`. The function classifies the tracker log into one of 5 states:

- `LOG_PRESENT_AND_FRESH` — log mtime > entered_at (normal happy path)
- `LOG_PRESENT_BUT_STALE` — log mtime <= entered_at (case a)
- `LOG_ABSENT_POST_REGISTRATION` — no log, marker_mtime > entered_at (case b — tracker should have logged)
- `LOG_ABSENT_PRE_REGISTRATION` — no log, marker absent OR marker_mtime <= entered_at (case c — pre-v3.25.0 mission)
- `INDETERMINATE` — entered_at_iso None OR malformed ISO-8601 (also covers ValueError on `datetime.fromisoformat()`)

## Marker mtime semantics (load-bearing)

The marker file (`.mission-control/hook-registration-marker`) is created by `i17_session_start_marker.ensure_marker_for_project()` via `O_CREAT|O_EXCL` (v3.25.0 R1C T2-3 fix — atomic create-or-no-op preserves the original mtime). The marker is a sentinel; its optional JSON body is FOR HUMAN DIAGNOSTICS ONLY and is NEVER parsed. Only `os.stat(marker).st_mtime` is read.

If marker is absent → most conservative classification (`LOG_ABSENT_PRE_REGISTRATION`) — assumes upgrade-in-progress.

Manual touch of the marker is operator error — the marker is NOT user-editable.

## Decision table (consumed by `_check_dpo_outputs_gate`)

| `tracker.reason` | `classify_log_state(...)` | `tracker_ok` | `honor_ok` impact | Net gate path |
|---|---|---|---|---|
| `""` (ok) | `LOG_PRESENT_AND_FRESH` | True | unchanged | normal route |
| `undeclared_writes` | `LOG_PRESENT_AND_FRESH` | False | unchanged | normal route |
| `undeclared_writes` | `LOG_PRESENT_BUT_STALE` (case a) | True (reason rewritten to `log_predates_stage_entry`) | unchanged | force WARN |
| `missing_log` | `LOG_ABSENT_POST_REGISTRATION` (case b) | True (silent) | unchanged | route on honor only |
| `missing_log` | `LOG_ABSENT_PRE_REGISTRATION` (case c) | True (silent) | DOWNGRADE: honor BLOCK → WARN reason=`mission_predates_v3.25.0_hook` | route on honor with WARN cap |
| `malformed_log` | any | True (silent — R1C T1-1 preserved) | unchanged | route on honor only |
| any | `INDETERMINATE` | re-routed as `LOG_PRESENT_BUT_STALE` per fail-safe | re-routed per `LOG_PRESENT_BUT_STALE` row | per `LOG_PRESENT_BUT_STALE` row |

## WARN-cap layer (purity preservation)

The cap is applied IN THE CALLER (`_check_dpo_outputs_gate`), NOT inside `decide_validation_gate_action`. The routing function stays pure (no I/O, no special cases); the cap is a caller-side override when the discriminator says "we can't prove a real violation, only suspicion." The cap fires ONLY when:
- LOG_PRESENT_BUT_STALE AND tracker.reason was rewritten to `log_predates_stage_entry`, OR
- LOG_ABSENT_PRE_REGISTRATION AND honor_ok == False.

For gate_result_ok=True (honor AND tracker both pass), the cap does NOT fire — a stale log on a clean stage does not spuriously downgrade to WARN.

## Datetime parsing contract

`datetime.fromisoformat()` with UTC fallback for tz-naive ISO-8601 (per v3.25.0 spec line 219). Without the fallback, `.timestamp()` silently applies the local-machine TZ offset and produces wrong comparisons across host TZs.

## Consequences

**Positive:**
- Both reserved reasons (`log_predates_stage_entry`, `mission_predates_v3.25.0_hook`) are now returned by production code paths — promoted from reserved-but-unused to live.
- Missions that started under v3.25.0 (marker present) get accurate case-(b)/(c) discrimination.
- Pre-v3.25.0 missions (marker absent) get conservative fail-open WARN instead of spurious BLOCK.

**Negative:**
- One additional filesystem stat per gate check (marker mtime read). Acceptable — gate check fires once per execute-stage exit, not per Write.
