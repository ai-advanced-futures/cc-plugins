# plugins/mission-control/lib/i17_write_tracker.py
"""I-17 write-tracker — closes the inverse honor-system gap from ADR-048.

Two public functions:
- record_write(dpo_dir, tool, target_path): JSONL-append a single write event.
  Uses fcntl.flock for parallel-append atomicity (PR #115 lesson).
- validate_outputs_against_tracker(*, dpo_dir, declared_outputs, outputs_allowlist):
  Pure read-side validator. Returns WriteTrackerValidationResult.

Reason taxonomy on WriteTrackerValidationResult.reason (finite set, doc-contract
asserted in tests/unit/test_doc_contracts.py — DO NOT REMOVE any of these
literal string mentions; test_module_docstring_lists_canonical_reason_set
greps this docstring for each reason value. Removing a reason value here
silently breaks the doc-contract test).

CURRENT reasons (returned by v3.25.0 code paths — covered by
test_all_code_paths_return_documented_reason):
  ""                              — ok=True
  "undeclared_writes"             — tracker found writes neither declared nor allowlisted
  "malformed_log"                 — JSONL parsing crash recovered from (file-level)
  "missing_log"                   — no log file present (and not the case-(c) scenario)

PROMOTED reasons (added by v3.25.0; PROMOTED to live code paths by v3.25.1
via the case-(a)/(b)/(c) discriminator wired in
lifecycle_runner._check_dpo_outputs_gate via classify_log_state()):
  "log_predates_stage_entry"      — promoted by v3.25.1 — case (a) — log mtime <= entered_at(execute)
  "mission_predates_v3.25.0_hook" — promoted by v3.25.1 — case (c) — marker mtime <= entered_at
                                    AND log absent (honor downgraded to WARN)

outputs_allowlist semantics: glob patterns matched against absolute paths using
pathlib.PurePosixPath.match() (path-aware — `/` is significant; `*.tmp` matches
nothing; use `**/*.tmp` for "any depth"). Per PR #115 fnmatch-not-path-aware
lesson. Relative entries are resolved against dpo_dir before matching.

See ADR-050 for design rationale.
"""
from __future__ import annotations

import fcntl
import json
import logging
import time
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

logger = logging.getLogger(__name__)

_FLOCK_TIMEOUT_SECONDS = 5.0
_FLOCK_RETRY_INTERVAL_SECONDS = 0.05  # 50ms between non-blocking retries

# Semantic-review Scanner A T2.2 fix: SINGLE source of truth for the JSONL
# filename so tests/unit/test_i17_write_tracker.py can import it instead of
# re-declaring "i17-write-tracker.jsonl" literally.
LOG_FILENAME = "i17-write-tracker.jsonl"

# The files of the loop itself, as globs relative to the DPO folder (ADR-072). The scripts and
# the hooks write them, and the stage agents write under stages/. They are never a DPO's output,
# so validate_outputs_against_tracker does not count a write that matches one. `**` matches any
# depth (fnmatch: `*` also matches `/`).
LOOP_FILES = (
    "stages/**", "subagent-events.jsonl", "starts.json", "plugin-runs.json", "telemetry/**",
    "completion_flags/**", "summaries/**", "descriptor.yaml", ".descriptor.yaml.lock",
    "dpo-lifecycle-state.json", "rejected.json", "escalated.json", "discovery-context.json",
)


def is_loop_file(target: str, dpo_dir: Path) -> bool:
    """True when `target` is a file of the loop in `dpo_dir` (LOOP_FILES)."""
    import fnmatch  # noqa: PLC0415
    import os  # noqa: PLC0415

    # The gate's DPO folder comes from the state's mission_dir, the target from the hook: the two
    # can differ by a symlink (macOS /var and /private/var), so try the real paths too.
    for a, b in ((target, str(dpo_dir)), (os.path.realpath(target), os.path.realpath(dpo_dir))):
        rel = os.path.relpath(os.path.normpath(a), os.path.normpath(b))
        if rel == ".." or rel.startswith(".." + os.sep):
            continue
        rel = PurePosixPath(*Path(rel).parts).as_posix()
        return any(fnmatch.fnmatchcase(rel, pattern) for pattern in LOOP_FILES)
    return False


def same_file_key(path: str) -> frozenset:
    """The spellings of one file that the outputs check compares: the normalized absolute path
    and the real path (symlinks resolved). Two paths name the same file when their keys meet.
    Used on both sides of the check, for a tracked write and for a declared output."""
    import os  # noqa: PLC0415

    plain = os.path.normpath(os.path.abspath(path))
    return frozenset((plain, os.path.realpath(plain)))


@dataclass(frozen=True)
class WriteTrackerValidationResult:
    """Result of cross-checking JSONL log against descriptor.outputs.

    reason values are members of the documented finite set above.
    undeclared_paths is the absolute-path list of writes that are neither in
    declared_outputs nor matched by outputs_allowlist.
    tracker_path is the absolute path to the JSONL log file (diagnostic chaining).
    """
    ok: bool
    reason: str = ""
    undeclared_paths: list[str] = field(default_factory=list)
    tracker_path: str = ""


def _log_path(dpo_dir: Path) -> Path:
    return dpo_dir / "stages" / "execute" / LOG_FILENAME


def record_write(*, dpo_dir: str, tool: str, target_path: str) -> None:
    """Append a single write event to the JSONL log. Idempotent under fcntl.flock.

    The Bash wrapper invokes this from PostToolUse; it must be fast and never raise.
    Catches and logs any unexpected exception; on failure, returns silently
    (observability-only — PostToolUse cannot block per Anthropic contract).
    """
    try:
        log = _log_path(Path(dpo_dir))
        log.parent.mkdir(parents=True, exist_ok=True)
        # Open append+create; obtain exclusive lock (non-blocking with timeout);
        # write one JSONL line; release.
        # R1C T1-2 fix: previous code used blocking fcntl.flock(LOCK_EX). On
        # NFS / Docker bind mounts under contention, that can hang the
        # PostToolUse hook — which Anthropic's contract forbids. Use
        # LOCK_EX|LOCK_NB in a bounded retry loop instead.
        with open(log, "a", encoding="utf-8") as f:
            deadline = time.monotonic() + _FLOCK_TIMEOUT_SECONDS
            locked = False
            while time.monotonic() < deadline:
                try:
                    fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                    locked = True
                    break
                except BlockingIOError:
                    # R2C T2-1 fix: clamp the retry sleep to remaining time so
                    # the loop never overshoots the deadline by up to a full
                    # RETRY_INTERVAL. Without the clamp, a BlockingIOError at
                    # deadline-minus-epsilon would sleep the FULL interval and
                    # exit ~RETRY_INTERVAL past _FLOCK_TIMEOUT_SECONDS,
                    # violating the PostToolUse latency contract.
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        break
                    time.sleep(min(_FLOCK_RETRY_INTERVAL_SECONDS, remaining))
            if not locked:
                logger.warning(
                    "i17 record_write timed out waiting for flock on %s after %ss — skipping",
                    log,
                    _FLOCK_TIMEOUT_SECONDS,
                )
                return
            try:
                entry = {"target_path": target_path, "tool": tool}
                f.write(json.dumps(entry) + "\n")
                f.flush()
            finally:
                try:
                    fcntl.flock(f.fileno(), fcntl.LOCK_UN)
                except OSError:
                    pass
    except Exception as e:  # noqa: BLE001 — observability-only path
        logger.warning("i17 record_write failed for %s: %s", target_path, e)


def _path_matches_allowlist(target: str, allowlist: list[str], dpo_dir: Path) -> bool:
    """pathlib.PurePosixPath.match semantics — path-aware glob.

    Per spec Components table line 53. Relative entries are resolved against
    dpo_dir before matching. Universal patterns (starting with `**`) are
    treated as "match anywhere" — NOT prefixed with dpo_dir — because the
    user intent of `**/*.tmp` is "any .tmp at any depth, anywhere" not
    "any .tmp under this DPO folder".

    Retroactive-TDD fix from T7 execution: try the pattern as-is FIRST
    (handles absolute patterns and universal `**` patterns). If no match
    AND the pattern is relative AND doesn't start with `**`, ALSO try the
    dpo_dir-prefixed version (handles per-DPO relative patterns like
    `scratch/*`).
    """
    target_pp = PurePosixPath(target)
    for pattern in allowlist:
        if not pattern:
            continue
        # Try the pattern as-is first (handles absolute + universal patterns)
        try:
            if target_pp.match(pattern):
                return True
        except ValueError:
            # Malformed glob pattern — skip silently (spec line 215 convention)
            continue
        # If pattern is relative AND doesn't start with `**`, also try resolved
        # against dpo_dir for per-DPO relative semantics
        pp = PurePosixPath(pattern)
        if not pp.is_absolute() and not pattern.startswith("**"):
            prefixed = str(PurePosixPath(dpo_dir) / pattern)
            try:
                if target_pp.match(prefixed):
                    return True
            except ValueError:
                continue
    return False


def validate_outputs_against_tracker(
    *,
    dpo_dir: str,
    declared_outputs: list[str],
    outputs_allowlist: list[str],
) -> WriteTrackerValidationResult:
    """Pure validator: read JSONL log → cross-check against declared_outputs.

    Behaviour per spec Components table line 53:
    - Missing log → reason="missing_log", ok=False (case-(c) handling lives in
      lifecycle_runner, not here — this function only reports what it sees).
    - Empty log + no declared outputs → ok=True (no writes, nothing to check).
    - Each recorded write that is neither in declared_outputs nor matched by
      outputs_allowlist → contributes to undeclared_paths.
    - Malformed JSONL lines → skipped silently (file-level crash-recovery).
    - Non-list outputs_allowlist → log warning, treat as empty.
    """
    dpo_path = Path(dpo_dir)
    log = _log_path(dpo_path)

    # Normalize outputs_allowlist (spec line 215: non-list → log warning, treat as empty).
    # I-7 fix: None is the documented "no allowlist" signal (descriptor field
    # absent or explicitly null) — accept it silently, only warn on TRULY
    # malformed values (str, int, dict, etc.).
    if outputs_allowlist is None:
        outputs_allowlist = []
    elif not isinstance(outputs_allowlist, list):
        logger.warning(
            "outputs_allowlist must be a list, got %s — treating as empty",
            type(outputs_allowlist).__name__,
        )
        outputs_allowlist = []

    if not log.is_file():
        # Caller (lifecycle_runner) decides whether this is case (b) or case (c)
        # via the marker-mtime discriminator. The function reports the raw fact.
        return WriteTrackerValidationResult(
            ok=False,
            reason="missing_log",
            tracker_path=str(log),
        )

    declared_keys = set().union(*(same_file_key(p) for p in declared_outputs or [] if isinstance(p, str)))
    undeclared: list[str] = []

    try:
        for line in log.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                # Skip malformed line per spec crash-recovery convention
                continue
            target = entry.get("target_path")
            if not isinstance(target, str):
                continue
            if same_file_key(target) & declared_keys or is_loop_file(target, dpo_path):
                continue
            if _path_matches_allowlist(target, outputs_allowlist, dpo_path):
                continue
            undeclared.append(target)
    except (OSError, UnicodeError) as e:
        # R2A T1 fix: UnicodeDecodeError (subclass of ValueError/UnicodeError,
        # NOT of OSError) on `log.read_text(encoding="utf-8")` was crashing
        # this function and defeating the Round 1 T1-1 gate-level tolerance
        # for malformed_log. Widen to (OSError, UnicodeError) so non-UTF-8
        # bytes / partial writes return reason="malformed_log" instead of
        # propagating up through _check_dpo_outputs_gate → next_action → CLI.
        logger.warning("i17 read of %s failed: %s", log, e)
        return WriteTrackerValidationResult(
            ok=False,
            reason="malformed_log",
            tracker_path=str(log),
        )

    if undeclared:
        return WriteTrackerValidationResult(
            ok=False,
            reason="undeclared_writes",
            undeclared_paths=undeclared,
            tracker_path=str(log),
        )
    return WriteTrackerValidationResult(
        ok=True,
        reason="",
        undeclared_paths=[],
        tracker_path=str(log),
    )


# ─────────────────────────────────────────────────────────────
# v3.25.1 — classify_log_state discriminator
# (consumed by lifecycle_runner._check_dpo_outputs_gate per ADR-053)
# ─────────────────────────────────────────────────────────────


from datetime import datetime, timezone  # noqa: E402  (grouped with v3.25.1 additions)
from typing import Literal  # noqa: E402


@dataclass(frozen=True)
class LogStateClassification:
    """Result of classifying the i17 write-tracker JSONL log state for a DPO.

    state values:
      LOG_PRESENT_AND_FRESH       — log mtime > entered_at (normal happy path)
      LOG_PRESENT_BUT_STALE       — log mtime <= entered_at (case a — pre-stage log)
      LOG_ABSENT_POST_REGISTRATION — no log, marker_mtime > entered_at (case b — tracker should have logged)
      LOG_ABSENT_PRE_REGISTRATION  — no log, marker absent OR marker_mtime <= entered_at (case c — pre-v3.25.0 mission)
      INDETERMINATE                — entered_at_iso None OR malformed (fail-safe → caller treats as LOG_PRESENT_BUT_STALE)

    comparison_basis: short diagnostic string explaining which branch fired
    (for ADR-053 telemetry + future debuggability).
    """
    state: Literal[
        "LOG_PRESENT_AND_FRESH",
        "LOG_PRESENT_BUT_STALE",
        "LOG_ABSENT_POST_REGISTRATION",
        "LOG_ABSENT_PRE_REGISTRATION",
        "INDETERMINATE",
    ]
    comparison_basis: str


def _parse_entered_at(entered_at_iso: str | None) -> datetime | None:
    """Parse ISO-8601 entered_at, attaching UTC if tz-naive.

    Per v3.25.0 spec line 219: naive ISO-8601 MUST be treated as UTC (else
    .timestamp() silently applies the local-machine TZ offset and produces
    wrong comparisons across host TZs).

    Returns None on ValueError (caller treats as INDETERMINATE).
    """
    if entered_at_iso is None:
        return None
    try:
        dt = datetime.fromisoformat(entered_at_iso)
    except (ValueError, TypeError):
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def classify_log_state(
    *,
    dpo_dir: str,
    entered_at_iso: str | None,
    marker_path: str | None,
) -> LogStateClassification:
    """Pure discriminator function — no side effects.

    Reads filesystem mtimes only; never modifies state. All mtime comparisons
    use `<=` (mtime granularity safety per v3.25.0 spec line 219).

    See ADR-053 for the decision table; see spec Components Theme 2 for the
    integration in lifecycle_runner._check_dpo_outputs_gate.
    """
    entered_at_dt = _parse_entered_at(entered_at_iso)
    if entered_at_dt is None:
        return LogStateClassification(
            state="INDETERMINATE",
            comparison_basis=f"entered_at_iso={entered_at_iso!r} could not be parsed",
        )
    # Per v3.25.0 spec line 219: comparisons honor 1-second filesystem mtime
    # granularity (ext4/HFS+/APFS via stat(2)). Truncate both sides to integer
    # seconds so a write occurring in the same wall-clock second as stage
    # entry registers as `mtime == entered_at` (conservatively STALE), not
    # as a few-microsecond "barely after" FRESH classification driven by
    # float-precision noise in time.time() reads.
    entered_at_ts = int(entered_at_dt.timestamp())

    # /simplify FIX 3 (E-IMPORTANT efficiency I3 — TOCTOU collapse): replace
    # is_file()/exists() + stat() (2 syscalls) with single stat() and handle
    # absence via FileNotFoundError. Eliminates the small TOCTOU window where
    # the file could disappear between the existence check and the stat.
    log = _log_path(Path(dpo_dir))
    log_present = True
    try:
        log_mtime = int(log.stat().st_mtime)
    except FileNotFoundError:
        log_present = False
    except OSError as e:
        logger.warning("i17 classify_log_state: stat(log) failed: %s — treating as INDETERMINATE", e)
        return LogStateClassification(
            state="INDETERMINATE",
            comparison_basis=f"stat({log}) failed: {e}",
        )
    if log_present:
        if log_mtime <= entered_at_ts:
            return LogStateClassification(
                state="LOG_PRESENT_BUT_STALE",
                comparison_basis=f"log_mtime={log_mtime} <= entered_at={entered_at_ts}",
            )
        return LogStateClassification(
            state="LOG_PRESENT_AND_FRESH",
            comparison_basis=f"log_mtime={log_mtime} > entered_at={entered_at_ts}",
        )

    # Log absent — discriminate via marker mtime.
    if marker_path is None:
        return LogStateClassification(
            state="LOG_ABSENT_PRE_REGISTRATION",
            comparison_basis="marker_path=None (most conservative — assumes upgrade-in-progress)",
        )
    # /simplify FIX 3 — same TOCTOU collapse for the marker branch.
    marker = Path(marker_path)
    try:
        marker_mtime = int(marker.stat().st_mtime)
    except FileNotFoundError:
        return LogStateClassification(
            state="LOG_ABSENT_PRE_REGISTRATION",
            comparison_basis=f"marker {marker} absent",
        )
    except OSError as e:
        logger.warning("i17 classify_log_state: stat(marker) failed: %s — treating as PRE_REGISTRATION", e)
        return LogStateClassification(
            state="LOG_ABSENT_PRE_REGISTRATION",
            comparison_basis=f"stat({marker}) failed: {e}",
        )
    if marker_mtime <= entered_at_ts:
        return LogStateClassification(
            state="LOG_ABSENT_PRE_REGISTRATION",
            comparison_basis=f"marker_mtime={marker_mtime} <= entered_at={entered_at_ts}",
        )
    return LogStateClassification(
        state="LOG_ABSENT_POST_REGISTRATION",
        comparison_basis=f"marker_mtime={marker_mtime} > entered_at={entered_at_ts}",
    )
