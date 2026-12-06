# ADR-033: Per-Mission CLAUDE.md — Immutable Header + Pointer Links

**Status:** Accepted
**Date:** 2026-04-23
**Deciders:** Luis F. Amadeo
**Plugin:** mission-control
**Version:** 3.16.0
**Related:** ADR-008 (extends §2 Optional Files), ADR-031, ADR-032

## Context

Claude Code automatically loads `CLAUDE.md` files found in subdirectories when
sessions are started inside those directories. Currently `.mission-NNN/` directories
have `MISSION-LEDGER.md` (human-readable status) and `execution-state.yaml`
(machine state), but no file optimized for Claude's context injection.

When a user opens a Claude Code session pointed at `.mission-NNN/` — or when an
agent scans that directory — it must read `MISSION-LEDGER.md` and `execution-state.yaml`
separately to reconstruct goal, WHY, status, and DPO pointers. These are two file reads
that could be reduced to zero reads if the information were pre-assembled in `CLAUDE.md`.

The risk with a CLAUDE.md that embeds mutable state (DPO progress, current status) is
that it becomes stale immediately after any DPO completes. This ADR solves the staleness
problem by separating what is written into two categories:

- **Immutable data** (goal, WHY, completion criterion, mission ID, created date) —
  written once at mission creation, never updated.
- **Pointer links** (execution-state.yaml, DPO completion flags, mission-summary.md) —
  referenced by path, never copied. Always authoritative because they point to the files
  that own the data.

## Decision

### New file: `.mission-NNN/CLAUDE.md`

Written by the pre-flight agent at mission creation. Updated (status field only) by
the synthesizer-agent at mission completion.

**Format:**

```markdown
# Mission NNN — [Short goal title, ≤60 chars]
<!-- managed by mission-control — status field updated at completion -->

Status: active

## Mission Definition (immutable)
Goal: [full goal, one sentence]
WHY: [WHY statement]
Completion criterion: [criterion]
Created: [ISO date]

## Source of truth (read these files — do not copy their content here)
- Execution state:  .mission-NNN/execution-state.yaml
- DPO progress:     .mission-NNN/dpo-*/completion_flags/
- Full synthesis:   .mission-NNN/mission-summary.md  [written at completion]
- Pre-flight detail: .mission-NNN/pre-flight.yaml
```

**Key design choices:**

1. **`Status:` on its own line** — The synthesizer-agent updates exactly this line using
   a targeted regex replacement. The rest of the file is never rewritten.
2. **Pointer links section** — Paths are relative to repo root (not to the mission dir)
   so they remain valid regardless of where a session is opened from.
3. **`[written at completion]` annotation** — Signals to Claude that `mission-summary.md`
   may not exist yet and avoids a read attempt that would fail.
4. **Short title in heading** — Derived from the first ≤60 chars of the goal up to the
   first clause boundary (comma, semicolon, or dash). Not a new field — derived at write
   time.

### Write points

| Agent | When | Action |
|-------|------|--------|
| pre-flight agent | Mission starts | Write full file, `Status: active` |
| synthesizer-agent | Mission completes | Targeted `Status: active` → `Status: completed` |
| cleanup-agent | Mission aborted | Targeted `Status: active` → `Status: aborted` |

### Python module: `lib/mission_claude_md_writer.py`

Exposes:
- `write_mission_claude_md(mission_dir, mission_id, goal, why, criterion, date) -> None`
- `update_status(mission_dir, new_status) -> None`
- `derive_short_title(goal: str, max_len: int = 60) -> str`

`__main__` block: `python3 mission_claude_md_writer.py <mission_dir> write
<mission_id> <goal> <why> <criterion> <date>` — for shell invocation.

### Extends ADR-008 §2 Optional Files

The `.mission-NNN/CLAUDE.md` file is added to the Optional Files table in ADR-008 §2:

| File | Written by | Description |
|------|------------|-------------|
| `CLAUDE.md` | pre-flight agent | Immutable mission header + mutable `Status:` line + pointer links. Auto-loaded by Claude Code for sessions inside this directory. |

**ADR-008 §5 — Malformed State extension:** A `.mission-NNN/CLAUDE.md` that is present
but missing the `<!-- managed by mission-control -->` sentinel is treated as user-created
(not malformed) — the plugin does not overwrite it.

## Key Invariants

- **Write once, targeted update:** The full file is written exactly once (at mission
  start). Subsequent writes touch only the `Status:` line.
- **No stale embedded data:** DPO counts, completion flags, and plan IDs are never
  written inline — only pointed to.
- **Sentinel guard:** The writer checks for `<!-- managed by mission-control -->` before
  any targeted update. If absent, the update is skipped with a stderr warning.
- **Write failure is non-fatal:** Exceptions are caught and logged; mission execution
  is never blocked by a CLAUDE.md write failure.
- **Idempotent:** Writing for a mission_id whose CLAUDE.md already exists (e.g., a
  re-run of pre-flight) re-writes the file without error.

## Consequences

**Positive:**
- Sessions opened inside `.mission-NNN/` are immediately grounded in goal and WHY with
  zero additional file reads.
- Pointer links guide Claude to the right files without embedding staleable data.
- The `Status:` line gives Claude an at-a-glance state without parsing YAML.

**Negative:**
- Adds one new file to every mission directory — small overhead.
- The targeted `Status:` update requires a regex pattern (`^Status: .*`) — fragile if
  the file is manually edited to move the Status line. The sentinel guard mitigates this.

## Deferred

- Auto-loading `.mission-NNN/CLAUDE.md` via a SessionStart hook when the session is
  at repo root (currently only loaded automatically when session is inside the dir).
- Including the latest DPO headline (e.g., "Currently executing DPO 3: X") — deferred
  because this would require a non-trivial update mechanism, conflicting with the
  "targeted update only" invariant.
