# ADR-030: Lifecycle Dispatch Enforcement & Transparency (v3.14.0)

**Superseded in part by:** ADR-072. The lifecycle agent and the wave orchestrator are deleted; the session starts every agent. This record stays as written.
**Status:** Accepted
**Date:** 2026-04-21
**Deciders:** Luis F. Amadeo
**Plugin:** mission-control
**Version:** 3.14.0
**Spec:** `docs/superpowers/specs/2026-04-21-mc-lifecycle-dispatch-enforcement-design.md`
**Related:** ADR-021, ADR-023, ADR-026, ADR-028, ADR-029

## Context

v3.13.0 (ADR-026) shipped adaptive lifecycle routing and structural enforcement (Layer A hook). Production use surfaced three gaps: the Layer A hook scope was too narrow (only completion-flag writes), DPO directory naming was inconsistent (`dpoN-slug/` vs `dpo-N/`), and the adaptive routing chose modes silently with no runtime user visibility.

The lumina session of 2026-04-20 demonstrated the result: an orchestrator wrote artifacts inline to `.mission-001/dpo1-preflight/` without ever dispatching `dpo-lifecycle-agent`, without a completion flag (so Layer A didn't fire), and without surfacing the decision to the user.

## Decision

Close the three gaps with ten coordinated sub-fixes:

- **Fix 1** — Widen the Layer A hook from `PostToolUse:Write/completion_flag` to `PreToolUse:{Write,Edit,MultiEdit,Bash}` gating all writes to `.mission-NNN/dpo-N/*` on presence of a signed `dpo-lifecycle-state.json`.
- **Fix 2** — Canonicalize DPO directory naming to `dpo-N/` throughout the plugin source; add a regression-fence test.
- **Fix 3a** — New `lifecycle_router.py explain-mode` subcommand returning the derived mode + fully resolved dispatch plan.
- **Fix 3b** — Per-DPO `AskUserQuestion` checkpoint with mode-dependent options.
- **Fix 3c** — Inline dispatch announcements (UX decoration).
- **Fix 3d** — `PreToolUse:Task` audit logging (extends `write-heartbeat.sh`) writing start events to `subagent-events.jsonl`. Stop events deferred to v3.15 (Claude Code hook payload limitation — GitHub issues #19170, #16424).
- **Fix 3e** — Extended `PreToolUse:Task` handler blocking `dpo-lifecycle-agent` dispatches without a recorded `lifecycle_mode`.
- **Fix 3f** — Dispatch-plan visibility: checkpoint renders providers, model tiers, plugin skills per stage.
- **Fix 3f-a** — `dpo-worker` writes skill-level audit events (invisible to PreToolUse:Task since Skill() ≠ Task()).
- **Fix 3f-b** — Wave checkpoint ordering: parent orchestrator records all wave DPO modes before dispatching `wave-orchestrator`; partial-checkpoint resume supported.
- **Fix 3f-c** — `fcntl.flock` on `execution-state.yaml` and `subagent-events.jsonl` writes.
- **Fix 3f-d** — Multi-stream dispatch topology captured in `dispatch_plan.execute.streams`.

## Invariants

- **I-5 (dispatch plan resolution):** `explain-mode` resolves every stage's provider via `capability-map.yaml`; unresolved stages → `degraded: true`.
- **I-6 (no silent empty execute):** execute with no plugin skills surfaces a warning.
- **Ratchet safety (ADR-026 I-2 extension):** `record-user-override` enforces `ratchet(derived, selected)` in Python; decision-agent cannot weaken the contract.

## Consequences

**Positive:**
- Enforcement gaps closed structurally (not prose).
- Users see per-DPO dispatch plan before execution; catches planning errors early.
- Audit trail is guaranteed via hooks, not agent cooperation.
- Wave concurrency is race-free (fcntl.flock on state and event log files).

**Negative:**
- Per-DPO `AskUserQuestion` adds one prompt per DPO for interactive missions (intentional visibility improvement).
- Hook fires on all Task dispatches in a session — no-ops for non-mission work, but adds overhead.

## Migration

`schema_version: "3.14.0"` in `execution-state.yaml` activates v3.14 hook semantics. Missions with older or missing `schema_version` continue under v3.13 hook behavior (no new gate). No data migration required.

## Amendment (2026-04-30): lifecycle_dispatch_verified guard in write-heartbeat.sh

The Fix 3e Python heredoc guard in `write-heartbeat.sh` is extended to check
`lifecycle_dispatch_verified` in addition to `lifecycle_mode`. When `lifecycle_dispatch_verified`
is explicitly `False`, the guard exits 2 (block). `None` or absent key = bootstrap state (allow).

This check is additive to the existing `lifecycle_mode` guard. No `hooks.json` change
is required — `PreToolUse:Task` already routes to `write-heartbeat.sh`. See ADR-041 for
the full decision record.

## Amendment (2026-05-18): Fix 2 partial supersession by ADR-045

Fix 2's "canonicalize DPO directory naming to `dpo-N/` throughout" decision is partly superseded by ADR-045. The canonical form is now `dpo-N(-slug)?/`. The regression-fence test (`test_dpo_directory_naming.py`) still enforces that **plugin-source** `.md` files use the canonical hyphen-before-digit pattern; user-project folders may include an optional slug suffix.

The hook regex moved to `lib/dpo_path_resolver.py` per ADR-045 invariant I-6 (all path consumers resolve via the resolver — no inline regex duplication).
