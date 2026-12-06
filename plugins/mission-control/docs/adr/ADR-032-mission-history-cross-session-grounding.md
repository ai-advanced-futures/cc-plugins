# ADR-032: Mission History — Cross-Session Grounding via `.claude/mission-history.md`

**Status:** Accepted
**Date:** 2026-04-23
**Deciders:** Luis F. Amadeo
**Plugin:** mission-control
**Version:** 3.16.0
**Related:** ADR-008, ADR-012, ADR-014, ADR-031

## Context

In repos with multiple completed missions (13+ in production use), each new session
starts cold: Claude has no knowledge of what prior missions accomplished, what was
decided, or what work is already done. The SessionStart hook (ADR-014) injects the
*active* mission state, but provides no history of *completed* missions.

This causes two observable failure modes:

1. **Re-orientation overhead** — Claude reads multiple `.mission-NNN/MISSION-LEDGER.md`
   files to reconstruct history, consuming context budget before useful work begins.
2. **Context loss on new mission start** — When starting a new mission, Claude cannot
   distinguish "we've never done this before" from "we attempted this in Mission-007 and
   abandoned it for X reason."

The root CLAUDE.md is not an appropriate write target because: (a) it is the user's
file, not the plugin's; (b) it would grow unboundedly; (c) it is injected into every
session including those unrelated to missions.

## Decision

### New file: `.claude/mission-history.md`

A rolling log of mission summaries maintained in the user's repo. This file is
**plugin-managed**, not user-managed. Claude Code auto-loads `.claude/` directory
content as additional context for every session in that repo.

**Format:**

```markdown
# Mission History
<!-- managed by mission-control — do not edit manually -->

## mission-013 | 2026-04-22 | completed
Goal: Deliver M60 commercial narrative and EV delivery map
WHY: To equip Jason for the board so that the engagement survives the milestone review.

## mission-012 | 2026-04-15 | completed
Goal: Architecture synthesis and Week 6 brief
WHY: To give stakeholders a coherent technical picture so that the M60 decision is informed.

...
```

**Invariants:**
- Maximum `HISTORY_LIMIT = 10` entries in this file. Entries beyond 10 are appended to
  `.mission-control/history-archive.md` before removal from the active file.
- Each entry is bounded: goal ≤100 chars (sentence-boundary truncation), WHY ≤100 chars.
  Total per entry ≤300 chars including headers.
- Newest entry at top. Entries are prepended, not appended.
- The file is created on first mission start if it does not exist.
- The `.claude/` directory is created if it does not exist.

**Status lifecycle per entry:**

| Event | Status written |
|-------|---------------|
| Mission starts (pre-flight writes) | `active` |
| Mission completes (synthesizer-agent writes) | `completed` |
| Mission aborted (cleanup writes) | `aborted` |

### Session-start injection

`session-start.sh` is extended to read `.claude/mission-history.md` (if present) and
inject the last 5 entries (not 10) as additional context, separate from the active
mission state banner. This prevents history from crowding out the active mission block.

The new `lib/mission_history_writer.py` module handles all reads and writes; the shell
script calls it as a subprocess, consistent with ADR-014's `hook_session_recovery.py`
pattern.

### Write points

| Agent | When | Action |
|-------|------|--------|
| pre-flight agent | Mission N starts | `write_placeholder(repo_root, mission_id, goal, why, date)` |
| synthesizer-agent | Mission N completes | `update_status(repo_root, mission_id, "completed", date)` |
| cleanup-agent | Mission N aborted | `update_status(repo_root, mission_id, "aborted", date)` |

### Python module: `lib/mission_history_writer.py`

Exposes:
- `write_placeholder(repo_root, mission_id, goal, why, date) -> None`
- `update_status(repo_root, mission_id, new_status, date) -> None`
- `read_history(repo_root) -> list[dict]` — newest first
- `_archive_overflow(repo_root) -> None` — moves excess entries to archive

`__main__` block: `python3 mission_history_writer.py <repo_root> write-placeholder
<mission_id> <goal> <why> <date>` — for shell invocation from hook handlers.

## Key Invariants

- **Never overwrites user content:** The file has a `<!-- managed by mission-control -->`
  sentinel on line 2. The writer checks for this sentinel before any write. If absent,
  the write aborts with a warning to stderr and no file modification.
- **Write failure is non-fatal:** All write operations catch exceptions, log to stderr,
  and return without raising. A failed history write must not block mission start.
- **Idempotent placeholder:** Writing a placeholder for a mission_id that already has
  an entry is a no-op (returns without error).
- **Idempotent status update:** Updating status for an already-completed mission is a
  no-op.

## Consequences

**Positive:**
- New sessions in repos with mission history are immediately grounded — no `.mission-NNN`
  glob traversal needed.
- The 10-entry rolling window keeps file size bounded regardless of mission count.
- Archive file preserves full history for auditing without bloating active injection.

**Negative:**
- Adds a write call at two mission lifecycle events (start, complete).
- `.claude/mission-history.md` is a new untracked file in user repos — users should
  add `.claude/mission-history.md` to `.gitignore` if they don't want it committed.
  The plugin writes a `.gitignore` note in the file header.

## Deferred

- Mission-number auto-detection at write time (currently caller-provided).
- Structured YAML format for machine parsing (current format is markdown-first for
  human readability and Claude context injection).
- Semantic similarity check before write to detect duplicate goals across missions.
