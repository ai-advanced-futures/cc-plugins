# ADR-050 — I-17 Write-Tracker (PostToolUse + execute-EXIT cross-check)

**Status:** Accepted
**Date:** 2026-05-30
**Supersedes:** —
**Cross-links:** ADR-048 (I-17 honor-system gate — this ADR extends it), ADR-045 (DPO path resolver — the new hook uses `extract_dpo_n_from_path` + `resolve_dpo_dir`), ADR-049 (bilateral handoff lockstep, PR #120 — ADR-050 does NOT supersede; the renumber from 049→050 occurred because PR #120 took 049 first).

## Context

ADR-048 introduced the I-17 honor-system gate — at end of execute stage, the lifecycle_runner verifies that every path in `descriptor.outputs` is an absolute file that exists on disk. This catches "DPO declared but didn't write" failures.

The inverse failure mode — "DPO wrote but didn't declare" — is invisible to the honor-system check. A DPO can produce twelve files, declare three, and the gate passes. Subsequent stages (synthesis-discipline canonical placement, mission-summary) see only the three declared files; the other nine become orphans.

L-108 (Lumina mission-003 retrospective) identified this as RC5 — undeclared writes silently pollute the mission tree and bias downstream classification.

## Decision

Add a PostToolUse hook on `Write|Edit|MultiEdit` that records every write during execute stage to a JSONL log at `{dpo_dir}/stages/execute/i17-write-tracker.jsonl`. At execute-EXIT, the existing `_check_dpo_outputs_gate` function reads the JSONL log and cross-checks it against `descriptor.outputs`. Any recorded write that is neither in `outputs` nor matched by `outputs_allowlist` is an "undeclared write" — surfaced as a SECOND failure mode alongside the honor-system result.

**Key contracts:**

1. **PostToolUse cannot block** (Anthropic hook contract). The hook records-only; the BLOCK/WARN/PROCEED decision lives in `_check_dpo_outputs_gate` (Part 2 of v3.25.0 — ADR-051).
2. **`fcntl.flock` for atomicity.** Per PR #115 lesson: O_APPEND is not enough when many parallel writers append to the same file (concurrent appends can interleave bytes mid-line). The handler obtains LOCK_EX, writes one JSONL line, releases. 5-second timeout per spec line 213; on timeout, skip + warn (observability degradation rather than execution hang).
3. **`pathlib.PurePosixPath.match()` for outputs_allowlist** (PR #115 fnmatch-not-path-aware lesson). `*.tmp` matches NOTHING (no `/`); `**/*.tmp` matches at any depth. Documented in the helper docstring + asserted in `test_i17_write_tracker.py::test_allowlist_glob_passes`.
4. **Reason taxonomy is a finite set** — `WriteTrackerValidationResult.reason` is one of `{"", undeclared_writes, log_predates_stage_entry, malformed_log, missing_log, mission_predates_v3.25.0_hook}`. Doc-contract test (`TestReasonTaxonomyContract`) asserts every code path returns a value in this set.
5. **Case-(c) discriminator uses a SessionStart marker** (spec A-7). The handler `hooks-handlers/i17-session-start-marker.sh` writes `{mission_dir}/.mission-control/hook-registration-marker` on first v3.25.0 session per mission. Filesystem mtime is the SOLE authoritative field; any optional JSON body is diagnostic-only and NEVER parsed.

## Why a separate file from `i17-gate.json`

The existing `_write_dpo_outputs_abort_signal` writes to `stages/execute/i17-gate.json`. The tracker JSONL lives at `stages/execute/i17-write-tracker.jsonl` — a SEPARATE file because:
- The JSONL is append-only and grows during execute; `i17-gate.json` is overwritten on each gate evaluation.
- Tools that inspect the gate result (mission-summary, confidence_scorer) read JSON, not JSONL.
- Separating concerns lets future v3.25.x add other PostToolUse-recorded artifacts without bloating the gate-result file.

## Consequences

**Positive:**
- Closes RC5 — undeclared writes are now surfaced at execute-EXIT.
- Composable with ValidationGateStrength (ADR-051) — users can opt into WARN_ALWAYS for the tracker without affecting the honor-system check.
- Zero migration cost — default strength `BLOCK_ALWAYS` matches v3.24.0 behavior.

**Negative / risks:**
- One additional PostToolUse hook on Write|Edit|MultiEdit. Hot-path latency budget: bash short-circuit keeps non-mission writes <2ms; in-mission writes invoke Python via heredoc (≤30ms p99 per spec line 309). Pipeline-review benchmarks before push.
- `fcntl.flock` is advisory and platform-dependent — does not work on NFS or some Docker bind mounts. Skip + warn on lock timeout (no hang). Documented limitation; revisit if telemetry shows degraded environments.
- Per-execute-stage log reset (no rotation). Per-DPO scope means natural rotation; auto-rotate is YAGNI in v3.25.0.

## Alternatives considered

- **PreToolUse hook with deny capability.** Rejected — fabricated contract in the original v3.25.0 bundle (Tier 1 review blocker F-2). v3.25.1 will introduce the corrected PreToolUse universal back-stop once both the enum (this PR) and the precheck hook contract are verified against Anthropic's docs.
- **Per-write Python invocation (no bash short-circuit).** Rejected — would add ~30ms per Write/Edit; hot-path budget unacceptable.
- **In-process tracker (no JSONL, lifecycle_runner reads via shared memory).** Rejected — would require cross-process state shared with Claude Code's hook executor; not architecturally possible.

## Implementation references

- `plugins/mission-control/lib/i17_write_tracker.py` (validator + record_write)
- `plugins/mission-control/lib/i17_session_start_marker.py` (marker helper)
- `plugins/mission-control/hooks-handlers/i17-write-tracker.sh` (PostToolUse handler)
- `plugins/mission-control/hooks-handlers/i17-session-start-marker.sh` (SessionStart handler)
- `plugins/mission-control/lib/lifecycle_runner.py::_check_dpo_outputs_gate` (integration point)
- Spec: `docs/superpowers/specs/2026-05-30-mc-v3.25.0-validation-gates-design.md`
