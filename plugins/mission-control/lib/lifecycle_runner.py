# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml", "ruamel.yaml"]
# ///
# lib/lifecycle_runner.py
"""DPO lifecycle control plane.

Python is the sole authority on what a DPO does next. lib/dpo_step.py calls
this module for every decision of the loop that the session runs; no prompt
reasons about the order of the stages.

CLI commands:
  next-action     --state <path> --mode interactive|automated|yolo [--yolo-safe]
  record-signal   --state <path> --stage <stage> --signal-path <path>
  record-checkpoint --state <path> --stage <stage> --answered-by <who>
                    --decision PROCEED|REJECT [--rationale <text>]
  init-state      --dpo-index <n> --dpo-descriptor <path>
                  --mission-dir <path> --output <path>

Always exits 0. Errors written to stderr; degraded result returned on stdout.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

if __name__ == "__main__":
    sys.dont_write_bytecode = True  # the imports write no cache file into the plugin folder

import descriptor_file
import schema_version as sv  # bare import — runner invoked as python3 lifecycle_runner.py
import yaml
from atomic_write import atomic_write_json, atomic_write_yaml_roundtrip
from dpo_path_resolver import (
    DPONotFoundError,
    MultipleDPOFoldersError,
    canonical_dpo_dir,
    resolve_dpo_dir,
)
from risk_policy import compute_risk_policy
from time_utils import utc_now_iso

# ─────────────────────────────────────────────────────────────
# RUNNER SELF-CHECK — Defence 2: path hardening
# ─────────────────────────────────────────────────────────────

ERROR_RUNNER_WRONG_PATH = 78  # EX_CONFIG


def _self_check() -> None:
    """Refuse to run if the runner's install path doesn't match $CLAUDE_PLUGIN_ROOT."""
    expected_root = os.environ.get("CLAUDE_PLUGIN_ROOT")
    if not expected_root:
        return

    expected = Path(expected_root).resolve()
    actual = Path(__file__).resolve().parent.parent

    actual_is_relative = actual.is_relative_to(expected) or expected == actual

    if not actual_is_relative:
        sys.stderr.write(
            f"mission-control lifecycle_runner.py: CLAUDE_PLUGIN_ROOT mismatch.\n"
            f"  Expected install path: {expected}\n"
            f"  Actual runner location: {actual}\n"
            f"Runner refuses to execute to avoid silent state fabrication. "
            f"Check your plugin install.\n"
        )
        sys.exit(ERROR_RUNNER_WRONG_PATH)


def verify_signature(state_path: Path) -> bool:
    """Return True if the state file's integrity_marker matches its content."""
    try:
        state = json.loads(state_path.read_text())
    except (OSError, json.JSONDecodeError):
        return False
    marker = state.get("integrity_marker")
    if not marker:
        return False
    return marker == sv.compute_integrity_marker(state)


# ─────────────────────────────────────────────────────────────
# CONSTANTS — Python controls the lifecycle, not the LLM
# ─────────────────────────────────────────────────────────────

# The fields of a DPO's entry in execution-state.yaml that a re-dispatch clears: its end, written by
# dpo_step._finish, and its revalidation stamp, written by plan_revalidation.record.
REDISPATCH_CLEARS = ("ended_at", "result", "reason", "revalidation")

LIFECYCLE_STAGES = [
    "brainstorm", "design", "spec", "plan", "simulate",
    "execute",
    "synthesis-discipline",                             # NEW v3.24.0 (ADR-046)
    "validate", "devils-advocate", "deliver", "feedback",
]
STAGE_INDEX: dict[str, int] = {s: i for i, s in enumerate(LIFECYCLE_STAGES)}

CHECKPOINT_STAGES = frozenset({"brainstorm", "spec", "simulate", "validate", "feedback"})

# Canonical answered_by values — used by record-checkpoint and clear-pending-checkpoint
# (lifecycle_router.py imports this set for its CLI choices=).
ANSWERED_BY_HUMAN = "human"
ANSWERED_BY_AGENT = "decision-agent"
ANSWERED_BY_VALUES = (ANSWERED_BY_HUMAN, ANSWERED_BY_AGENT)

# Valid loop-back edges and their maximum retry counts (Python constants — not in prompts)
LOOP_BACK_CAPS: dict[tuple[str, str], int] = {
    ("design", "brainstorm"): 2,
    ("spec", "design"): 2,
    ("plan", "spec"): 2,
    ("simulate", "plan"): 2,
    ("simulate", "spec"): 1,
    ("validate", "execute"): 2,
    ("validate", "plan"): 1,
    ("execute", "simulate"): 1,
    ("devils-advocate", "validate"): 1,
    ("devils-advocate", "execute"): 1,
    ("synthesis-discipline", "execute"): 2,             # NEW v3.24.0 (ADR-046)
}

# v3.24.0 — kill-switch default cap on mission-wide synthesis-discipline dispatch count.
# Overridable per mission via mission_config.yaml::synthesis_discipline_max_total_dispatches.
DEFAULT_SYNTHESIS_DISCIPLINE_MAX_TOTAL = 20


# ─────────────────────────────────────────────────────────────
# Pending-stage list (the auto synthesis-discipline stage)
# ─────────────────────────────────────────────────────────────

def _build_pending_stages(
    *,
    auto_synthesis_discipline_enabled: bool = False,   # NEW v3.24.0
    state_schema_version: str = "3.22.0",
) -> list[str]:
    """Build the pending_stages list, conditionally including the auto stage.

    synthesis-discipline has a dual gate (ADR-046):
      Gate 1: state_schema_version >= 3.24.0
      Gate 2: auto_synthesis_discipline_enabled

    The source also had an auto semantic-review stage; it is not in this
    port (ADR-066).
    """
    # Wave 1 simplify T2-2 fix: use module-level sv import; no local rebind.
    try:
        cur = sv._parse_semver(state_schema_version)
    except Exception:
        # Conservative: drop the auto stage on parse failure
        return [s for s in LIFECYCLE_STAGES if s != "synthesis-discipline"]

    sd_threshold = sv._parse_semver("3.24.0")

    out: list[str] = []
    for s in LIFECYCLE_STAGES:
        if s == "synthesis-discipline":
            if cur >= sd_threshold and auto_synthesis_discipline_enabled:
                out.append(s)
        else:
            out.append(s)
    return out


def _check_dpo_outputs_gate(
    state: dict,
    current_stage: str | None,
    mode: str = "interactive",
) -> dict | None:
    """I-17 DPO-outputs gate (v3.24.0 honor-system + v3.25.0 write-tracker cross-check).

    v3.25.0 extension:
    - Combine honor-system result with write-tracker cross-check.
    - Route via decide_validation_gate_action (per-gate strength + automated_mode).
    - PROCEED → None (OK signal); WARN → None (warn signal); BLOCK → reject_dpo dict.

    Return contract preserved: dict|None. WARN is internal-only (signal file +
    None return); BLOCK returns the same reject_dpo dict shape as v3.24.0.

    Side effect: writes OK / WARN / ABORT signal to
    <dpo_dir>/stages/execute/i17-gate.json.

    R1A T1-A fix: `mode` is now an explicit parameter (default "interactive"
    for back-compat with existing unit tests). `automated` is computed from
    `mode` rather than read from state["dispatch_context"]["automated"]
    (which doesn't exist in lifecycle state — it's per-dispatch caller scope).
    Threaded through from next_action's own `mode` parameter.
    """
    if current_stage != "execute":
        return None
    mission_dir = state.get("mission_dir")
    dpo_index = state.get("dpo_index")
    if not mission_dir or dpo_index is None:
        return None
    mission_path = Path(mission_dir)
    try:
        dpo_dir = resolve_dpo_dir(mission_path, dpo_index)
    except (DPONotFoundError, MultipleDPOFoldersError):
        # R1A T2-A fix: also tolerate MultipleDPOFoldersError. An ADR-045 I-5
        # violation (multiple folders for the same DPO index) must NOT crash
        # next_action — the gate fails closed (no decision) and the caller's
        # normal flow continues. The violation itself is surfaced by other
        # ADR-045 enforcement paths (Op 3A canonical-suffix folder gates).
        return None

    # R1D T2-A fix: parse descriptor.yaml ONCE via _load_dpo_descriptor and
    # share the dict between the honor-system validator AND the tracker arm.
    # Previously descriptor.yaml was yaml.safe_load'd twice per gate
    # invocation — once inside _validate_dpo_outputs and once again here.
    descriptor, descriptor_err = _load_dpo_descriptor(dpo_dir)

    # v3.24.0 honor-system check.
    # If the descriptor is MALFORMED, defer to _validate_dpo_outputs's own
    # self-parsing path (passing descriptor=None) so it emits the canonical
    # "descriptor_malformed" reason with error_detail. The double yaml.safe_load
    # only occurs on the malformed path — the common case (parse succeeds) reuses
    # the parsed dict.
    # A missing descriptor fails the gate too (ADR-071): the self-parse names the path.
    if descriptor_err in ("malformed", "missing_file"):
        honor = _validate_dpo_outputs(state, mission_path, dpo_dir)  # legacy self-parse
        descriptor = {}  # for downstream tracker arm — no declared/allowlist
    else:
        honor = _validate_dpo_outputs(
            state, mission_path, dpo_dir, descriptor=descriptor or {},
        )

    # v3.25.0 write-tracker cross-check
    declared = (descriptor or {}).get("outputs") or []
    allowlist = (descriptor or {}).get("outputs_allowlist") or []

    # M-5 fix (Round 1): imports are deferred (function-local) on purpose.
    # `lifecycle_runner.py` is in DISPATCH_SENSITIVE_PATHS and is imported at
    # session-start by `enforce-lifecycle-state.sh` (PreToolUse). Module-level
    # imports here would force the new v3.25.0 modules to load on every Claude
    # Code session even when no mission is active — wasteful. Deferred imports
    # keep the v3.24.0 module-load cost intact.
    from i17_write_tracker import classify_log_state, validate_outputs_against_tracker
    tracker = validate_outputs_against_tracker(
        dpo_dir=str(dpo_dir),
        declared_outputs=declared,
        outputs_allowlist=allowlist,
    )

    # v3.25.1 — wire case-(a)/(b)/(c) discriminator via classify_log_state.
    # The marker file is at <mission_dir>/.mission-control/hook-registration-marker
    # (created by v3.25.0 ensure_marker_for_project). Read entered_at from
    # <dpo_dir>/dpo-lifecycle-state.json::stages.execute.entered_at.
    marker_path = mission_path / ".mission-control" / "hook-registration-marker"
    entered_at_iso: str | None = None
    lifecycle_state_path = dpo_dir / "dpo-lifecycle-state.json"
    if lifecycle_state_path.is_file():
        try:
            ls = json.loads(lifecycle_state_path.read_text(encoding="utf-8"))
            entered_at_iso = (
                ls.get("stages", {}).get("execute", {}).get("entered_at")
                if isinstance(ls, dict)
                else None
            )
        except (OSError, UnicodeError, json.JSONDecodeError):
            entered_at_iso = None

    # /simplify FIX 4 (E-IMPORTANT — caller redundancy): drop the `.exists()`
    # guard. After FIX 3, classify_log_state handles missing-marker via
    # FileNotFoundError → PRE_REGISTRATION, so this caller-side stat is
    # redundant. (marker_path=None is still a valid input — the discriminator
    # treats it as the "most conservative PRE_REGISTRATION" path.)
    classification = classify_log_state(
        dpo_dir=str(dpo_dir),
        entered_at_iso=entered_at_iso,
        marker_path=str(marker_path),
    )

    # v3.25.1 discriminator decision table (Components Theme 2 — 7 rows incl. INDETERMINATE):
    #  - LOG_PRESENT_BUT_STALE × undeclared_writes  → WARN-cap (force) with reason rewritten
    #  - LOG_ABSENT_POST_REGISTRATION × missing_log → tracker_ok=True silent + honor drives
    #  - LOG_ABSENT_PRE_REGISTRATION × missing_log + honor_fail → WARN-cap (force) "mission_predates"
    #  - LOG_PRESENT_AND_FRESH × any                → normal route (v3.25.0 behavior)
    #  - malformed_log × any                        → tracker_ok=True silent (R1C T1-1 preserved)
    #  - INDETERMINATE × any                        → re-routed as LOG_PRESENT_BUT_STALE per fail-safe
    discriminator_state = classification.state
    if discriminator_state == "INDETERMINATE":
        # Treat as STALE per spec line 215 fail-safe; re-route through STALE branch.
        discriminator_state = "LOG_PRESENT_BUT_STALE"

    # Default tracker_ok / undeclared per existing v3.25.0 behavior.
    tracker_ok = tracker.ok or tracker.reason in ("missing_log", "malformed_log")
    undeclared = (
        tracker.undeclared_paths
        if not tracker.ok and tracker.reason == "undeclared_writes"
        else []
    )

    # WARN-cap eligibility — set when discriminator says "we cannot prove a real
    # violation", forcing any downstream BLOCK to downgrade to WARN. tracker_ok
    # and undeclared are LEFT UNTOUCHED so the gate_result_ok still reflects the
    # raw failure, the BLOCK decision still fires, and the WARN-cap layer below
    # caps the action without losing the diagnostic context.
    warn_cap_reason: str | None = None
    if (
        discriminator_state == "LOG_PRESENT_BUT_STALE"
        and tracker.reason == "undeclared_writes"
    ):
        warn_cap_reason = "log_predates_stage_entry"
    elif (
        discriminator_state == "LOG_ABSENT_PRE_REGISTRATION"
        and tracker.reason == "missing_log"
        and not honor.ok
    ):
        warn_cap_reason = "mission_predates_v3.25.0_hook"

    gate_result_ok = honor.ok and tracker_ok

    # Resolve gate strength (default BLOCK_ALWAYS matches v3.24.0).
    # /simplify FIX 2 (E-IMPORTANT convergent across 3 reviewers): default reads
    # from _DEFAULT_GATE_STRENGTHS (single source of truth in
    # validation_gate_config) rather than hardcoding BLOCK_ALWAYS here.
    # Anti-regression test:
    # tests/unit/test_validation_gate_config.py::test_callers_actually_read_defaults_constant_not_hardcode.
    #
    # Dual-path imports mirror pretool_back_stop.py lines 26-32: the qualified
    # `lib.*` path keeps enum-class identity consistent with tests that import
    # via `from lib.validation_gate_router import ...`. Without it,
    # _DEFAULT_GATE_STRENGTHS's enum-class instance and
    # decide_validation_gate_action's `isinstance` check resolve to DIFFERENT
    # module objects → "got ValidationGateStrength" TypeError.
    try:
        from lib.validation_gate_config import (
            _DEFAULT_GATE_STRENGTHS,
            load_validation_gate_strengths,
        )
        from lib.validation_gate_router import (
            decide_validation_gate_action,
        )
    except ImportError:  # pragma: no cover - sibling-lib fallback
        from validation_gate_config import (  # type: ignore[no-redef]
            _DEFAULT_GATE_STRENGTHS,
            load_validation_gate_strengths,
        )
        from validation_gate_router import (  # type: ignore[no-redef]
            decide_validation_gate_action,
        )
    strengths = load_validation_gate_strengths(mission_path)
    strength = strengths.get(
        "i17_outputs_declaration",
        _DEFAULT_GATE_STRENGTHS["i17_outputs_declaration"],
    )

    # R1A T1-A fix: derive `automated` from the threaded `mode` parameter, NOT
    # from state["dispatch_context"] (which is per-dispatch caller scope, not
    # persisted in lifecycle state — the previous lookup always resolved to
    # False, making the BLOCK_INTERACTIVE / WARN_INTERACTIVE_BLOCK_YOLO
    # automated arms dead code).
    automated = mode in ("automated", "yolo")
    decision = decide_validation_gate_action(
        gate_result_ok=gate_result_ok,
        gate_strength=strength,
        automated_mode=automated,
    )

    # Build human-readable diagnostic combining honor + tracker context
    diagnostic_bits = [decision.diagnostic] if decision.diagnostic else []
    if not honor.ok:
        diagnostic_bits.append(f"honor-system={honor.reason}")
    if undeclared:
        diagnostic_bits.append(f"undeclared_writes={undeclared}")
    diagnostic = "; ".join(diagnostic_bits)

    # v3.25.1 WARN-cap layer (Theme 2 — applied in CALLER, NOT routing function purity).
    # Spec Components Theme 2 §"Critical implementation note" — preserves
    # decide_validation_gate_action's purity by capping the action at the caller.
    if warn_cap_reason is not None and decision.action == "BLOCK":
        from validation_gate_router import ValidationGateDecision
        decision = ValidationGateDecision(
            action="WARN",
            diagnostic=f"{decision.diagnostic} [WARN-cap: {warn_cap_reason}]",
        )
        diagnostic = decision.diagnostic  # refresh local for signal writer below

    if decision.action == "BLOCK":
        # C-2 fix from Round 1 simulation: use the new tracker-aware abort writer
        # so undeclared_paths are surfaced in the signal's failures list. The
        # v3.24.0 _write_dpo_outputs_abort_signal stays unchanged for back-compat
        # with its v3.24.0 callers (it only knows about honor-system failures).
        _write_dpo_outputs_combined_abort_signal(
            dpo_dir,
            honor_result=honor,
            undeclared_paths=undeclared,
            diagnostic=diagnostic,
        )
        return {
            "action": "reject_dpo",
            "reason": "dpo_outputs_undeclared_or_missing",
            "stage": "execute",
        }
    if decision.action == "WARN":
        _write_dpo_outputs_warn_signal(
            dpo_dir,
            honor_result=honor,
            undeclared_paths=undeclared,
            diagnostic=diagnostic,
        )
        return None
    # PROCEED
    _write_dpo_outputs_ok_signal(dpo_dir)
    return None


def _read_mission_config_flag(mission_dir, key: str) -> bool:
    """Wave 1 simplify T2-1 fix: shared helper for boolean flag reads from
    <mission_dir>/mission-config.yaml. Default False on absent file / absent
    key / null value / YAML error.
    """
    config_path = Path(mission_dir) / "mission-config.yaml"
    if not config_path.exists():
        return False
    try:
        data = yaml.safe_load(config_path.read_text()) or {}
    except Exception:
        return False
    return bool(data.get(key, False))


def _read_auto_synthesis_discipline_flag(mission_dir) -> bool:
    """Read auto_synthesis_discipline flag from <mission_dir>/mission-config.yaml."""
    return _read_mission_config_flag(mission_dir, "auto_synthesis_discipline")


def _migrate_state_to_3_24_0(state: dict) -> dict:
    """Add missing v3.24.0 keys to pre-3.24 state dicts. Called at next_action() top.

    Handles THREE pre-existing dicts that have a per-stage key shape:
      - loop_counts
      - stage_signal_paths
      - stage_artifact_paths
    For each, add a "synthesis-discipline" key with the appropriate empty-default
    (0 for loop_counts, None for the path dicts).

    Adds NEW top-level fields:
      - auto_synthesis_discipline_enabled (default False — pre-3.24 missions did not opt in)
      - synthesis_discipline_dispatch_count (default 0)

    Stdlib-only — no `packaging` dependency (per spec §8.5 R4 fix).
    Idempotent — on a v3.24.0+ state, returns it unchanged.

    Why the shim exists (defensive normalization, not strict KeyError prevention):
      1. Future direct-subscript readers (state["loop_counts"]["synthesis-discipline"])
         will raise KeyError against pre-3.24 state without this normalization.
      2. Iteration code (`for s in state["loop_counts"]:`) produces a different
         result on pre-3.24 state without this normalization.
      3. Integrity-marker recomputation hashes the full state shape — pre-3.24
         state read once then written back must compute consistent markers.

    Wave 1 simplify T1-2 fix: uses sv._parse_semver (module-level) rather than
    a local _semver_tuple helper that returned (0,0,0) on parse error vs.
    sv._parse_semver's strict raise. The divergence risk is now eliminated.
    """
    try:
        current = sv._parse_semver(state.get("schema_version", "0.0.0"))
    except (ValueError, IndexError, AttributeError):
        current = (0, 0, 0)
    if current < (3, 24, 0):
        # Per-stage dicts — add the synthesis-discipline key with stage-appropriate default
        if isinstance(state.get("loop_counts"), dict):
            state["loop_counts"].setdefault("synthesis-discipline", 0)
        if isinstance(state.get("stage_signal_paths"), dict):
            state["stage_signal_paths"].setdefault("synthesis-discipline", None)
        if isinstance(state.get("stage_artifact_paths"), dict):
            state["stage_artifact_paths"].setdefault("synthesis-discipline", None)
        # New top-level fields
        state.setdefault("auto_synthesis_discipline_enabled", False)
        state.setdefault("synthesis_discipline_dispatch_count", 0)
    return state


# ─────────────────────────────────────────────────────────────
# v3.24.0 — I-17 DPO-outputs observability gate (ADR-048)
# ─────────────────────────────────────────────────────────────


@dataclass
class _DPOOutputsValidationResult:
    """Honor-system validation result for I-17 DPO outputs gate (ADR-048)."""
    ok: bool
    # Reason taxonomy (one of):
    #   ""                      — ok=True
    #   "empty"                 — outputs is [] or None (M-3)
    #   "descriptor_missing"    — the DPO folder has no descriptor.yaml (ADR-071)
    #   "missing_field"         — descriptor.yaml has no `outputs` key
    #   "descriptor_malformed"  — descriptor.yaml is not parseable YAML (M-1)
    #   "missing_path"          — at least one listed path does not exist as a file
    #   "not_a_file"            — a listed path is a directory (I-3 — outputs are files)
    #   "relative_path"         — a listed path is not absolute (I-4)
    #   "empty_string_path"     — a listed path is empty or whitespace-only (M-2)
    reason: str = ""
    outputs_declared: list = field(default_factory=list)
    missing_paths: list = field(default_factory=list)
    offending_path: str = ""  # set for relative_path / not_a_file / empty_string_path
    error_detail: str = ""  # set for descriptor_malformed (yaml.YAMLError message)


def _load_dpo_descriptor(dpo_dir: Path) -> tuple[dict | None, str | None]:
    """Parse {dpo_dir}/descriptor.yaml once. Returns (descriptor_or_None, error_reason).

    R1D T2-A helper: extracted so _check_dpo_outputs_gate can yaml.safe_load
    descriptor.yaml exactly ONCE and pass the parsed dict to both the
    honor-system validator AND the tracker arm — closing a double-parse
    inefficiency that ran on every next_action call during execute.

    error_reason is one of: None (success), "missing_file", "malformed".
    """
    descriptor_path = descriptor_file.descriptor_path(dpo_dir)
    if not descriptor_path.is_file():
        return None, "missing_file"
    try:
        return yaml.safe_load(descriptor_path.read_text()) or {}, None
    except yaml.YAMLError:
        return None, "malformed"


def _validate_dpo_outputs(
    state: dict, mission_dir: Path, dpo_dir: Path,
    descriptor: dict | None = None,
) -> _DPOOutputsValidationResult:
    """I-17: validate that descriptor.yaml::outputs is non-empty AND every listed
    path is an absolute file path that exists on disk.

    Honor-system, location-indifferent (ADR-048). The gate does NOT cross-check
    folder contents against the declaration — it asserts only that the DPO
    declared something AND the declarations are honest. Outputs are FILES, not
    directories (I-3): a directory tree must be declared as its constituent
    leaf files. Paths MUST be absolute (I-4): relative paths are rejected to
    prevent CWD-dependent non-determinism in mission-control's path resolution.

    Returns a _DPOOutputsValidationResult; the caller (next_action) decides
    which signal to write. This keeps the validator a pure read-side helper
    (easy to test in isolation) and concentrates the on-disk write decision
    in one place.

    R1D T2-A: callers may pre-parse the descriptor via _load_dpo_descriptor()
    and pass it in to avoid double-parsing. When `descriptor` is None (the
    legacy back-compat path for direct callers), this function parses it
    itself — preserving the original signature contract for tests that
    call _validate_dpo_outputs directly without going through the gate.
    """
    descriptor_path = descriptor_file.descriptor_path(dpo_dir)
    if descriptor is None:
        if not descriptor_path.is_file():
            return _DPOOutputsValidationResult(
                ok=False, reason="descriptor_missing", offending_path=str(descriptor_path),
            )
        # M-1: distinguish YAML parse error from missing-field
        try:
            descriptor = yaml.safe_load(descriptor_path.read_text()) or {}
        except yaml.YAMLError as e:
            return _DPOOutputsValidationResult(
                ok=False, reason="descriptor_malformed", error_detail=str(e),
            )

    if "outputs" not in descriptor:
        return _DPOOutputsValidationResult(ok=False, reason="missing_field")

    # M-3: outputs: null treated as empty
    outputs = descriptor.get("outputs") or []
    if not outputs:
        return _DPOOutputsValidationResult(
            ok=False, reason="empty", outputs_declared=outputs,
        )

    # Wave 1 simplify T1-1 fix: single pass validates each path's shape +
    # directory + existence in the documented precedence order. Previously did
    # 3 walks + 3N Path() constructions; now 1 walk + N Path() constructions.
    # Precedence: empty_string → relative_path → not_a_file → missing_path
    # (matches the per-test inventory in test_dpo_outputs_gate.py).
    missing: list[str] = []
    for p in outputs:
        if not isinstance(p, str) or not p.strip():
            return _DPOOutputsValidationResult(
                ok=False, reason="empty_string_path",
                outputs_declared=outputs, offending_path=repr(p),
            )
        path_obj = Path(p)
        if not path_obj.is_absolute():
            return _DPOOutputsValidationResult(
                ok=False, reason="relative_path",
                outputs_declared=outputs, offending_path=p,
            )
        if path_obj.is_dir():
            return _DPOOutputsValidationResult(
                ok=False, reason="not_a_file",
                outputs_declared=outputs, offending_path=p,
            )
        if not path_obj.is_file():
            missing.append(p)
    if missing:
        return _DPOOutputsValidationResult(
            ok=False, reason="missing_path",
            outputs_declared=outputs, missing_paths=missing,
        )
    return _DPOOutputsValidationResult(ok=True, outputs_declared=outputs)


def _write_dpo_outputs_abort_signal(
    dpo_dir: Path, result: _DPOOutputsValidationResult,
) -> None:
    """On I-17 gate failure, write ABORT signal at stages/execute/i17-gate.json.

    Wave 1 code-reviewer C-1 fix: writes to a SEPARATE file from the executor's
    stage-signal.json. The executor's signal (decision/stage_confidence/
    artifacts_written/target_stage) must be preserved — confidence_scorer's
    weighted-average flow reads stage_confidence from stage-signal.json and
    would otherwise fall back to 0.5, poisoning the score.

    Overwrites any prior i17-gate.json at the same path — the latest gate
    result is authoritative.

    v3.25.0 note: Retained for `test_dpo_outputs_gate.py` v3.24.0 contract
    test — do not delete without first migrating callers. v3.25.0 production
    path uses `_write_dpo_outputs_combined_abort_signal` instead so the
    tracker's `undeclared_paths` surface in the signal's `failures` list
    (Round 2 M-NEW-1 fix).
    """
    signal_dir = dpo_dir / "stages" / "execute"
    signal_dir.mkdir(parents=True, exist_ok=True)
    atomic_write_json(signal_dir / "i17-gate.json", {
        "status": "ABORT",
        "reason": "dpo_outputs_undeclared_or_missing",
        "invariant": "I-17",
        "detected_at": utc_now_iso(),
        "outputs_declared": result.outputs_declared,
        "missing_paths": result.missing_paths,
        "guidance": (
            "DPO completed execute but descriptor.outputs is empty or contains paths that "
            "don't exist on disk. Re-dispatch with explicit instructions to update "
            "descriptor.yaml::outputs for every file produced."
        ),
    })


def _write_dpo_outputs_ok_signal(dpo_dir: Path) -> None:
    """I-2 retry path — on a successful gate evaluation, overwrite any prior ABORT
    at stages/execute/i17-gate.json with a status='OK' signal so the gate result
    reflects the latest evaluation, not a stale prior failure.

    Wave 1 code-reviewer C-1 fix: writes to the separate i17-gate.json file,
    NOT stage-signal.json — preserving the executor's signal.

    Without this, a DPO that fixes its descriptor.outputs declaration after an
    ABORT would still appear blocked on the next iteration because the prior
    ABORT signal would linger on disk and confidence_scorer would re-honor it.
    """
    signal_dir = dpo_dir / "stages" / "execute"
    signal_dir.mkdir(parents=True, exist_ok=True)
    atomic_write_json(signal_dir / "i17-gate.json", {
        "status": "OK",
        "invariant": "I-17",
        "detected_at": utc_now_iso(),
    })


# ─────────────────────────────────────────────────────────────
# v3.25.0 — I-17 tracker-aware WARN + combined ABORT signal writers
# (ADR-050 / ADR-051 — write-tracker + per-gate strength)
# ─────────────────────────────────────────────────────────────


def _format_gate_failures(
    *,
    honor_result: "_DPOOutputsValidationResult",
    undeclared_paths: list[str],
) -> list[str]:
    """Build the `failures` list shared by WARN and ABORT signals.

    Enumerates BOTH the honor-system failure (if any) AND every tracker
    undeclared write. Used by _write_dpo_outputs_warn_signal and
    _write_dpo_outputs_combined_abort_signal so both signal kinds carry the
    same diagnostic vocabulary.
    """
    failures: list[str] = []
    if not honor_result.ok:
        failures.append(
            f"honor-system: reason={honor_result.reason}, "
            f"missing={honor_result.missing_paths}, "
            f"offending={honor_result.offending_path}"
        )
    for u in undeclared_paths:
        failures.append(f"undeclared-write: {u}")
    return failures


def _write_dpo_outputs_warn_signal(
    dpo_dir: Path,
    *,
    honor_result: "_DPOOutputsValidationResult",
    undeclared_paths: list[str],
    diagnostic: str,
) -> None:
    """v3.25.0: WARN path. Persists a warn signal at stages/execute/i17-gate.json
    for mission-summary consumption while letting the DPO PROCEED.

    Distinguished from OK/ABORT only by the `status` field. failures[] enumerates
    BOTH the honor-system failure (if any) AND the tracker undeclared_paths.
    """
    signal_dir = dpo_dir / "stages" / "execute"
    signal_dir.mkdir(parents=True, exist_ok=True)
    atomic_write_json(signal_dir / "i17-gate.json", {
        "status": "WARN",
        "invariant": "I-17",
        "detected_at": utc_now_iso(),
        "diagnostic": diagnostic,
        "failures": _format_gate_failures(
            honor_result=honor_result, undeclared_paths=undeclared_paths,
        ),
    })


def _write_dpo_outputs_combined_abort_signal(
    dpo_dir: Path,
    *,
    honor_result: "_DPOOutputsValidationResult",
    undeclared_paths: list[str],
    diagnostic: str,
) -> None:
    """v3.25.0: BLOCK path with tracker awareness. Like the v3.24.0
    `_write_dpo_outputs_abort_signal` but also enumerates tracker
    undeclared_paths in the failures list (C-2 fix from Round 1 simulation).

    Preserves the v3.24.0 ABORT-signal shape EXCEPT the `failures` field is the
    new authoritative enumeration; v3.24.0's `missing_paths` field is kept for
    back-compat but reflects only the honor-system result.
    """
    signal_dir = dpo_dir / "stages" / "execute"
    signal_dir.mkdir(parents=True, exist_ok=True)
    atomic_write_json(signal_dir / "i17-gate.json", {
        "status": "ABORT",
        "reason": "dpo_outputs_undeclared_or_missing",
        "invariant": "I-17",
        "detected_at": utc_now_iso(),
        "outputs_declared": honor_result.outputs_declared,
        "missing_paths": honor_result.missing_paths,
        "diagnostic": diagnostic,
        "failures": _format_gate_failures(
            honor_result=honor_result, undeclared_paths=undeclared_paths,
        ),
        "guidance": (
            "DPO completed execute but its outputs are either undeclared or "
            "missing on disk. Re-dispatch with explicit instructions to update "
            "descriptor.yaml::outputs for every file produced. A transient write "
            "that should not be tracked needs a glob in outputs_allowlist of the "
            "DPO's plan entry, which the plan owns. After that plan edit, run "
            "materialize --dpo N again before the re-dispatch, so descriptor.yaml has it."
        ),
    })


DISCOVERY_TTL_MINUTES = 30

CHECKPOINT_QUESTIONS: dict[str, str] = {
    "brainstorm": (
        "Brainstorm complete. Review brainstorm.md — does the approach look correct? "
        "Respond PROCEED to continue to design, or REJECT to abort this DPO."
    ),
    "spec": (
        "Spec complete. Review spec.md — is the spec complete and actionable? "
        "Respond PROCEED to continue to planning, or REJECT to abort."
    ),
    "simulate": (
        "Simulation complete. Review simulation.md and execution_strategy.json — "
        "does the execution strategy look sound? "
        "Respond PROCEED to execute, or REJECT to abort."
    ),
    "validate": (
        "Validation complete. Review validation.json — does the output meet "
        "the definition of done? Respond PROCEED to deliver, or REJECT to abort."
    ),
    "feedback": (
        "Feedback complete. Review dpo-feedback.json — is this DPO complete "
        "and ready to mark done? Respond PROCEED to complete, or REJECT to abort."
    ),
}

# Files the decision-agent should read per checkpoint (by state field key)
_CHECKPOINT_ARTIFACT_KEYS: dict[str, list[str]] = {
    "brainstorm": ["brainstorm"],
    "spec":       ["brainstorm", "design", "spec"],
    "simulate":   ["spec", "plan", "simulate"],
    "validate":   ["plan", "validate"],
    "feedback":   ["feedback"],
}


# ─────────────────────────────────────────────────────────────
# PUBLIC API
# ─────────────────────────────────────────────────────────────

def init_state(
    dpo_index: int,
    dpo_descriptor_path: str,
    mission_dir: str,
    yolo_safe: bool = False,
    backfill_from_legacy: bool = False,
    schema_version: str | None = None,
) -> dict:
    """Create initial lifecycle state dict for a new DPO."""
    mission_path = Path(mission_dir)
    cap_candidate = mission_path / "capability-map.yaml"
    cap_path = str(cap_candidate) if cap_candidate.exists() else None

    disc_files = sorted(mission_path.glob("discovery-*.yaml"))
    disc_path = str(disc_files[-1]) if disc_files else None

    # The descriptor that dpo_descriptor.py materialize wrote. A missing file raises
    # DescriptorError (ADR-071): a default here gave every DPO the full risk policy.
    dpo_desc = descriptor_file.load(dpo_descriptor_path)

    now = utc_now_iso()
    auto_sd_enabled = _read_auto_synthesis_discipline_flag(mission_dir)   # NEW v3.24.0
    pending_stages = _build_pending_stages(
        auto_synthesis_discipline_enabled=auto_sd_enabled,                # NEW v3.24.0
        state_schema_version=schema_version or "0.0.0",
    )
    state = {
        "dpo_index": dpo_index,
        "mission_dir": mission_dir,
        "dpo_descriptor_path": dpo_descriptor_path,
        "capability_map_path": cap_path,
        "discovery_yaml_path": disc_path,
        "current_stage": None,
        "completed_stages": [],
        "pending_stages": pending_stages,
        "auto_synthesis_discipline_enabled": auto_sd_enabled,             # NEW v3.24.0
        "synthesis_discipline_dispatch_count": 0,                         # NEW v3.24.0 — kill-switch counter
        "loop_counts": {s: 0 for s in LIFECYCLE_STAGES},
        "loop_back_history": [],
        "stage_artifact_paths": {s: None for s in LIFECYCLE_STAGES},
        "stage_signal_paths": {s: None for s in LIFECYCLE_STAGES},
        "checkpoints_answered": [],
        "outer_loop_iterations": 0,
        "duration_elapsed_hours": None,
        "pathway_context_history": [],
        "escalation_record": None,
        "interrupted": False,
        "created_at": now,
        "updated_at": now,
        "risk_policy": compute_risk_policy(dpo_desc, yolo_safe=yolo_safe),
        "skipped_stages": [],
        "migrated_from_legacy": False,
    }

    if backfill_from_legacy:
        state["migrated_from_legacy"] = True
        legacy_stages = ("brainstorm", "design", "spec", "plan", "simulate", "execute")
        for s in legacy_stages:
            state["completed_stages"].append(s)
            state["skipped_stages"].append({
                "stage": s,
                "skipped_at": now,
                "rationale": "pre-ADR-023 legacy execution",
            })
        state["current_stage"] = "validate"

    if schema_version and sv.is_adaptive_routing_version(schema_version):
        state["schema_version"] = schema_version
        state["runner_version"] = sv.CURRENT_SCHEMA_VERSION
        state["runner_pid_at_init"] = os.getpid()
        state["init_timestamp"] = utc_now_iso()
        state["transitions"] = []

    return state


def load_state(state_path: Path) -> dict:
    """Load DPO lifecycle state from disk + normalize via v3.24.0 migration shim.

    Wave 1 code-reviewer H-1 fix: the shim was previously dead code. Applying
    it on every load ensures pre-3.24 state files get synthesis-discipline
    keys + new top-level fields BEFORE any downstream consumer (direct-subscript
    reader, iteration code, integrity-marker recompute) sees the state.
    """
    state = json.loads(state_path.read_text())
    return _migrate_state_to_3_24_0(state)


def save_state(state: dict, state_path: Path) -> None:
    """Atomic write — no partial-state corruption under interruption."""
    if sv.is_adaptive_routing_version(state.get("schema_version")):
        state["integrity_marker"] = sv.compute_integrity_marker(state)
    atomic_write_json(state_path, state)


def init_signed_state(
    mission_dir: Path,
    dpo_index: int,
    dpo_descriptor_path: str,
    schema_version: str | None = None,
    slug: str | None = None,
) -> Path:
    """Engagement-boundary wrapper around init_state + save_state.

    Creates the canonical-suffix DPO folder if slug is provided (else canonical
    dpo-N/), runs init_state to compute the state dict (passing schema_version
    so integrity_marker computation engages), writes the signed state file via
    save_state.

    schema_version must be set for the produced state file to carry an
    integrity_marker (the enforce-lifecycle-state.sh hook calls verify_signature
    on every subsequent write — a state file without integrity_marker is treated
    as tampered).

    Returns the state file path.
    """
    dpo_dir = canonical_dpo_dir(Path(mission_dir), dpo_index, slug)
    dpo_dir.mkdir(parents=True, exist_ok=True)
    state_path = dpo_dir / "dpo-lifecycle-state.json"
    state = init_state(
        dpo_index,
        dpo_descriptor_path,
        str(mission_dir),
        schema_version=schema_version,
    )
    save_state(state, state_path)  # raises on disk-write failure
    return state_path


def next_action(
    state: dict,
    mode: str = "interactive",
    yolo_safe: bool = False,
) -> dict:
    """Return the next action of the DPO, for lib/dpo_step.py.

    Returns one of:
      {"action": "dispatch_discovery"}
      {"action": "dispatch_stage", "stage": str, "context": dict}
      {"action": "raise_checkpoint", "stage": str, "checkpoint_question": str,
       "context_files": list[str]}
      {"action": "dispatch_decision_agent", "stage": str, "checkpoint_question": str,
       "context_files": list[str]}
      {"action": "complete_dpo"}
      {"action": "reject_dpo", "reason": str}
    """
    # Wave 1 code-reviewer H-1 fix: apply v3.24.0 migration shim FIRST so pre-3.24
    # state files in-flight at upgrade time don't KeyError on direct-subscript
    # reads of loop_counts["synthesis-discipline"] etc. Idempotent on 3.24+ state.
    _migrate_state_to_3_24_0(state)

    # Step 0: Terminal-state short-circuit must precede the discovery-freshness
    # gate — a TTL expiring during a long-running execute on the final DPO must
    # not silently route back to dispatch_discovery (mission-001 DPO 5 regression).
    if _is_terminal_state(state):
        return {"action": "complete_dpo"}

    # Step 1: Discovery freshness gate
    if not _is_discovery_fresh(state):
        return {"action": "dispatch_discovery"}

    current_stage: str | None = state.get("current_stage")
    policy: dict = state.get("risk_policy", {})

    # Step 1a: Risk policy — skip simulate if run_simulate=False
    if current_stage == "simulate" and policy.get("run_simulate", True) is False:
        return {
            "action": "skip_stage",
            "stage": "simulate",
            "rationale": "risk_policy: run_simulate=false",
        }

    # Step 1c: Adaptive stages contract — skip stages listed in stages.skip
    skip_stages = _load_skip_stages(state)
    if skip_stages and current_stage in skip_stages:
        return {
            "action": "skip_stage",
            "stage": current_stage,
            "rationale": "stages.skip",
        }

    # Step 1b: Risk policy — dispatch dod-generator in parallel with plan when
    # transitioning out of spec with a fresh PROCEED and generate_dod=True.
    if current_stage == "spec" and policy.get("generate_dod") is True:
        answered = state.get("checkpoints_answered", [])
        last_spec_cp = next(
            (cp for cp in reversed(answered)
             if (cp.get("checkpoint") or cp.get("stage")) == "spec"
             and cp.get("decision") == "PROCEED"),
            None,
        )
        if last_spec_cp is not None:
            # Only fire when the spec signal is already recorded (stage has a signal)
            if state.get("stage_signal_paths", {}).get("spec"):
                return {
                    "action": "dispatch_parallel_stage",
                    "primary": "plan",
                    "parallel": ["dod-generator"],
                }

    checkpoints_answered = {
        cp.get("checkpoint") or cp.get("stage")
        for cp in state.get("checkpoints_answered", [])
    }
    loop_counts: dict[str, int] = dict(state.get("loop_counts", {}))

    # Step 2: No active stage — either not started or fully completed
    if current_stage is None:
        if _is_terminal_state(state):
            return {"action": "complete_dpo"}
        # Not started yet — dispatch first stage, or skip it when the contract skips it
        if skip_stages and "brainstorm" in skip_stages:
            return {"action": "skip_stage", "stage": "brainstorm", "rationale": "stages.skip"}
        return {
            "action": "dispatch_stage",
            "stage": "brainstorm",
            "context": _build_stage_context(state, "brainstorm"),
        }

    # Step 3: Load signal for current stage
    signal = _load_current_signal(state, current_stage)

    if signal is None:
        # Stage has not completed — dispatch it
        return {
            "action": "dispatch_stage",
            "stage": current_stage,
            "context": _build_stage_context(state, current_stage),
        }

    decision = signal.get("decision", "PROCEED")

    # Step 4: Handle REJECT
    if decision == "REJECT":
        return {
            "action": "reject_dpo",
            "reason": signal.get("reason", f"{current_stage} stage rejected DPO"),
        }

    # Step 5: Handle LOOP_BACK
    if decision == "LOOP_BACK":
        target = signal.get("target_stage")
        if not target:
            return {"action": "reject_dpo", "reason": "LOOP_BACK signal missing target_stage"}
        key = (current_stage, target)
        if key not in LOOP_BACK_CAPS:
            return {
                "action": "reject_dpo",
                "reason": f"Invalid loop-back edge: {current_stage} → {target}",
            }
        current_count = loop_counts.get(target, 0)
        cap = LOOP_BACK_CAPS[key]
        if current_count >= cap:
            return {
                "action": "reject_dpo",
                "reason": (
                    f"Loop-back cap exceeded for {current_stage} → {target} "
                    f"(max {cap}, current {current_count})"
                ),
            }
        return {
            "action": "dispatch_stage",
            "stage": target,
            "context": _build_stage_context(state, target),
        }

    # Step 6a: Check for existing REJECT checkpoint answer
    last_cp_for_stage = next(
        (cp for cp in reversed(state.get("checkpoints_answered", []))
         if (cp.get("checkpoint") or cp.get("stage")) == current_stage),
        None,
    )
    if last_cp_for_stage and last_cp_for_stage.get("decision") == "REJECT":
        return {
            "action": "reject_dpo",
            "reason": (
                last_cp_for_stage.get("rationale")
                or f"{current_stage} checkpoint rejected by "
                   f"{last_cp_for_stage.get('answered_by', 'unknown')}"
            ),
        }

    # Step 6: PROCEED — check if checkpoint required
    if current_stage in CHECKPOINT_STAGES and current_stage not in checkpoints_answered:
        # YOLO + yolo_safe suppresses simulate checkpoint only
        if current_stage == "simulate" and mode == "yolo" and yolo_safe:
            pass  # fall through to next-stage dispatch
        else:
            question = CHECKPOINT_QUESTIONS.get(
                current_stage, f"Review {current_stage} output. Proceed?"
            )
            context_files = _get_checkpoint_context_files(state, current_stage)
            if mode == "interactive":
                return {
                    "action": "raise_checkpoint",
                    "stage": current_stage,
                    "checkpoint_question": question,
                    "context_files": context_files,
                }
            else:  # automated or yolo
                return {
                    "action": "dispatch_decision_agent",
                    "stage": current_stage,
                    "checkpoint_question": question,
                    "context_files": context_files,
                }

    # Step 6b: I-17 DPO-outputs observability gate (ADR-048, v3.24.0).
    # Wave 1 simplify T2-3 fix: extracted into _check_dpo_outputs_gate so the
    # main next_action body stays under 200 lines AND the gate is independently
    # testable without synthetic next_action setup.
    # R1A T1-A fix: thread `mode` so WARN_INTERACTIVE_BLOCK_YOLO / BLOCK_INTERACTIVE
    # can actually distinguish automated vs interactive callers.
    rejection = _check_dpo_outputs_gate(state, current_stage, mode=mode)
    if rejection is not None:
        return rejection

    # Step 7: Advance to next stage
    next_s = _get_next_stage(current_stage, state)
    if next_s is None:
        return {"action": "complete_dpo"}

    return {
        "action": "dispatch_stage",
        "stage": next_s,
        "context": _build_stage_context(state, next_s),
    }


def record_stage_signal(state: dict, stage: str, signal_path: str) -> dict:
    """Record a completed stage signal. Returns updated state (does not save)."""
    state = _deep_copy(state)

    try:
        signal = json.loads(Path(signal_path).read_text())
    except Exception as e:
        print(f"[lifecycle_runner] WARNING: could not read signal {signal_path}: {e}",
              file=sys.stderr)
        signal = {}

    # Record signal path
    if "stage_signal_paths" not in state:
        state["stage_signal_paths"] = {s: None for s in LIFECYCLE_STAGES}
    state["stage_signal_paths"][stage] = signal_path

    # Record last artifact written
    artifacts = signal.get("artifacts_written", [])
    if artifacts:
        if "stage_artifact_paths" not in state:
            state["stage_artifact_paths"] = {s: None for s in LIFECYCLE_STAGES}
        state["stage_artifact_paths"][stage] = artifacts[-1]

    decision = signal.get("decision", "PROCEED")

    if decision == "LOOP_BACK":
        target = signal.get("target_stage", "")
        # C6: Validate the loop-back edge BEFORE mutating state.
        # If invalid, leave state unchanged — next_action will return reject_dpo.
        if not target or (stage, target) not in LOOP_BACK_CAPS:
            return state  # no mutation — let next_action see the invalid signal and reject

        if "loop_counts" not in state:
            state["loop_counts"] = {s: 0 for s in LIFECYCLE_STAGES}
        state["loop_counts"][target] = state["loop_counts"].get(target, 0) + 1
        if "loop_back_history" not in state:
            state["loop_back_history"] = []
        state["loop_back_history"].append({
            "from": stage,
            "to": target,
            "reason": signal.get("reason", ""),
            "iteration": state["loop_counts"][target],
        })
        # C2: Clear stale signal and artifact for the target stage so the retry
        # re-executes the stage instead of short-circuiting on the old PROCEED signal.
        if "stage_signal_paths" not in state:
            state["stage_signal_paths"] = {s: None for s in LIFECYCLE_STAGES}
        state["stage_signal_paths"][target] = None
        if "stage_artifact_paths" not in state:
            state["stage_artifact_paths"] = {s: None for s in LIFECYCLE_STAGES}
        state["stage_artifact_paths"][target] = None
        # Remove from completed_stages so next_action doesn't skip re-execution
        state["completed_stages"] = [s for s in state.get("completed_stages", [])
                                      if s != target]
        state["current_stage"] = target
    else:
        # Add to completed_stages
        completed = list(state.get("completed_stages", []))
        if stage not in completed:
            completed.append(stage)
        state["completed_stages"] = completed

        if decision == "SKIP":
            # A skipped stage has no checkpoint: go on to the next stage.
            state["current_stage"] = _get_next_stage(stage, state)
        elif decision == "PROCEED":
            # C1: For checkpoint stages, keep current_stage pointing at this stage
            # so next_action can raise the checkpoint on the next call.
            # Only advance once the checkpoint is answered (via record_checkpoint +
            # the next_action call that sees the checkpoint is answered).
            if stage in CHECKPOINT_STAGES:
                state["current_stage"] = stage  # stay here until checkpoint answered
            else:
                next_s = _get_next_stage(stage, state)
                state["current_stage"] = next_s  # None signals DPO complete

    state["updated_at"] = utc_now_iso()
    return state


def record_checkpoint(
    state: dict,
    stage: str,
    answered_by: str,
    decision: str,
    rationale: str = "",
) -> dict:
    """Record a checkpoint answer. Returns updated state (does not save).

    C1 companion: After a checkpoint stage's PROCEED signal, record_stage_signal
    keeps current_stage at the checkpoint stage. This function, once called with
    PROCEED, advances current_stage to the next stage so the lifecycle loop
    continues without needing another next_action → stage dispatch cycle.
    """
    state = _deep_copy(state)
    if "checkpoints_answered" not in state:
        state["checkpoints_answered"] = []
    state["checkpoints_answered"].append({
        "checkpoint": stage,
        "answered_by": answered_by,
        "decision": decision,
        "rationale": rationale,
        "timestamp": utc_now_iso(),
    })
    # Advance current_stage past the checkpoint stage now that it is answered.
    # Only advance if current_stage is still at this checkpoint stage (i.e., it
    # hasn't been moved by a loop-back in between).
    if decision == "PROCEED" and state.get("current_stage") == stage:
        next_s = _get_next_stage(stage, state)
        state["current_stage"] = next_s  # None → feedback complete → next_action → complete_dpo
        # Auto-write completion flag when the final-stage (feedback) checkpoint
        # is answered PROCEED. Side effect prevents the "lead forgot to write
        # dpoN.done" invariant violation surfaced on mission-001.
        if stage == "feedback":
            _write_completion_flag(state)
    if decision == "PARTIAL" and stage == "validate":
        stages_to_skip = ["devils-advocate", "deliver", "feedback"]
        now = utc_now_iso()
        if "skipped_stages" not in state:
            state["skipped_stages"] = []
        for s in stages_to_skip:
            state["skipped_stages"].append({
                "stage": s,
                "skipped_at": now,
                "rationale": "partial completion — deferred to remediation DPO",
            })
        mission_dir = Path(state.get("mission_dir", "."))
        dpo_index = state.get("dpo_index", 0)
        # Merge into the validate signal, so outcome_gaps stay for the remediation DPO.
        merged = dict(_read_stage_signal(mission_dir, dpo_index, "validate")
                      or _load_current_signal(state, "validate") or {})
        merged.update({"decision": "PARTIAL", "partial": True})
        _write_stage_signal(mission_dir, dpo_index, "validate", merged)
        # The skipped stages count as done, so next_action reaches complete_dpo.
        completed = list(state.get("completed_stages", []))
        for s in ["validate", *stages_to_skip]:
            if s not in completed:
                completed.append(s)
        state["completed_stages"] = completed
        state["current_stage"] = None
    state["updated_at"] = utc_now_iso()
    return state


def reset_to_stage(state: dict, target_stage: str) -> dict:
    """Reset lifecycle state for an outer loop iteration.

    Clears current_stage, completed_stages, signal/artifact paths for the target
    stage and all later stages, clears affected loop_back_history entries, and
    increments outer_loop_iterations.

    This is the Python API used by agent code. It and the CLI reset-to-stage subcommand share
    _clear_from_stage; the CLI adds --outer-loop-iteration and --history-json.

    Returns updated state (does not save).
    """
    if target_stage not in LIFECYCLE_STAGES:
        raise ValueError(f"Invalid target stage: {target_stage!r} not in LIFECYCLE_STAGES")

    state = _deep_copy(state)
    _clear_from_stage(state, target_stage)

    # Increment outer loop iteration counter (initialize if missing)
    state.setdefault("outer_loop_iterations", 0)
    state["outer_loop_iterations"] += 1

    state["updated_at"] = utc_now_iso()
    return state


# ─────────────────────────────────────────────────────────────
# PRIVATE HELPERS
# ─────────────────────────────────────────────────────────────

def _clear_from_stage(state: dict, target_stage: str) -> None:
    """Clear the target stage and every later stage, in place. The one rule of reset_to_stage
    and of the CLI reset-to-stage (OL-5): completed_stages, pending_stages (kept stages first,
    then the cleared ones in lifecycle order), the signal and artifact paths, loop_counts and
    loop_back_history of the cleared stages; current_stage becomes the target."""
    stages_to_clear = set(LIFECYCLE_STAGES[STAGE_INDEX[target_stage]:])
    # current_stage is the target (semantic review T2-2: None made next_action dispatch brainstorm).
    state["current_stage"] = target_stage
    state["completed_stages"] = [s for s in state.get("completed_stages", []) if s not in stages_to_clear]
    if "pending_stages" in state:
        preserved = [s for s in state["pending_stages"] if s not in stages_to_clear]
        state["pending_stages"] = preserved + [s for s in LIFECYCLE_STAGES if s in stages_to_clear]
    for key in ("stage_signal_paths", "stage_artifact_paths"):
        paths = state.setdefault(key, {s: None for s in LIFECYCLE_STAGES})
        for s in stages_to_clear:
            paths[s] = None
    if "loop_counts" in state:
        for s in stages_to_clear:
            state["loop_counts"][s] = 0
    if "loop_back_history" in state:
        state["loop_back_history"] = [e for e in state["loop_back_history"] if e.get("from") not in stages_to_clear]


def _is_terminal_state(state: dict) -> bool:
    """True when every lifecycle stage is complete and no stage is active."""
    if state.get("current_stage") is not None:
        return False
    needed = set(LIFECYCLE_STAGES) - _passed_stages(state)
    return needed.issubset(set(state.get("completed_stages", [])))


def _write_completion_flag(state: dict) -> None:
    """Write the canonical DPO completion flag as a lifecycle side effect.

    Path: {mission_dir}/dpo-{dpo_index}(-slug)?/completion_flags/dpo{dpo_index}.done

    Writing this on the feedback-stage PROCEED signal (rather than relying on
    the lead agent to remember) closes an invariant-violation footgun flagged
    by the mission-001 retrospective. No-op on missing mission_dir/dpo_index
    so unit-test state fixtures don't need to stub a filesystem.

    Uses resolve_dpo_dir (ADR-045 I-6) so the flag lands in the canonical slug
    directory rather than a freshly-created bare dpo-N/ path.
    """
    mission_dir = state.get("mission_dir")
    dpo_index = state.get("dpo_index")
    if not mission_dir or dpo_index is None:
        return
    try:
        flag_dir = resolve_dpo_dir(Path(mission_dir), dpo_index) / "completion_flags"
    except DPONotFoundError:
        # DPO folder has not been initialised yet — nothing to flag.
        return
    try:
        flag_dir.mkdir(parents=True, exist_ok=True)
        (flag_dir / f"dpo{dpo_index}.done").touch()
    except OSError as e:
        print(
            f"[lifecycle_runner] WARNING: could not write completion flag at "
            f"{flag_dir}: {e}",
            file=sys.stderr,
        )


def _is_discovery_fresh(state: dict) -> bool:
    cap_path = state.get("capability_map_path")
    disc_path = state.get("discovery_yaml_path")
    if not cap_path or not disc_path:
        return False
    if not Path(cap_path).exists() or not Path(disc_path).exists():
        return False
    disc_mtime = Path(disc_path).stat().st_mtime
    age = datetime.now(timezone.utc) - datetime.fromtimestamp(disc_mtime, tz=timezone.utc)
    return age < timedelta(minutes=DISCOVERY_TTL_MINUTES)


def _load_current_signal(state: dict, stage: str) -> dict | None:
    signal_path = state.get("stage_signal_paths", {}).get(stage)
    if not signal_path:
        return None
    p = Path(signal_path)
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text())
    except Exception:
        return None


def _passed_stages(state: dict | None) -> set[str]:
    """Stages that this DPO does not run at all: synthesis-discipline, when the mission did not
    opt in (auto_synthesis_discipline_enabled is False). A state without the key keeps all."""
    if state is not None and state.get("auto_synthesis_discipline_enabled") is False:
        return {"synthesis-discipline"}
    return set()


def _get_next_stage(current: str, state: dict | None = None) -> str | None:
    idx = STAGE_INDEX.get(current)
    if idx is None:
        return None
    passed = _passed_stages(state)
    for stage in LIFECYCLE_STAGES[idx + 1:]:
        if stage not in passed:
            return stage
    return None


def _descriptor_path_of(state: dict) -> str | None:
    """The descriptor a stage reads: `<dpo folder>/descriptor.yaml` when the folder resolves
    (ADR-071), so a resumed state that stored an old name still points at the written file."""
    mission_dir, dpo_index = state.get("mission_dir"), state.get("dpo_index")
    if mission_dir and dpo_index is not None:
        try:
            return str(descriptor_file.descriptor_path(resolve_dpo_dir(Path(mission_dir), dpo_index)))
        except (DPONotFoundError, MultipleDPOFoldersError):
            pass
    return state.get("dpo_descriptor_path")


def _build_stage_context(state: dict, stage: str) -> dict:
    completed = state.get("completed_stages", [])
    prior = {
        s: state.get("stage_artifact_paths", {}).get(s)
        for s in completed
        if state.get("stage_artifact_paths", {}).get(s)
    }
    history = state.get("loop_back_history", [])
    ctx: dict = {
        "dpo_descriptor": _descriptor_path_of(state),
        "mission_dir": state.get("mission_dir"),
        "dpo_index": state.get("dpo_index"),
        "capability_map": state.get("capability_map_path"),
        "discovery_yaml": state.get("discovery_yaml_path"),  # M3: both paths injected
        "prior_artifacts": prior,
        "loop_back_context": history[-1] if history else None,
        "provider": _resolve_stage_provider(state, stage),  # C5: Python resolves provider
    }
    # C4: inject execution_strategy_path for execute stage so dpo-dispatcher
    # can activate multi-stream dispatch without any special-casing in the agent.
    if stage == "execute":
        plan_artifact = state.get("stage_artifact_paths", {}).get("plan")
        if plan_artifact:
            strategy_path = str(Path(plan_artifact).parent / "execution_strategy.json")
            ctx["execution_strategy_path"] = strategy_path
    return ctx


def _resolve_stage_provider(state: dict, stage: str) -> str | None:
    """Resolve the plugin:agent provider for a lifecycle stage.

    Resolution order (mirrors ADR-013 four-tier):
    1. capability-map.yaml primary entry for the stage token
    2. gate-protocol.yaml lifecycle_stages.{stage}.native_fallback

    Returns a fully-qualified "plugin:agent" string, or None if unresolvable.
    The session starts this exact string, through dpo_step.py; no prompt derives it.
    A native primary is written in the map as `agents/<stem>.md`; it is
    returned as `mission-control:<stem>`, the name the Agent tool takes.
    """
    cap_path = state.get("capability_map_path")
    if cap_path:
        try:
            import yaml  # noqa: PLC0415 — intentional lazy import
            cap_map = yaml.safe_load(Path(cap_path).read_text()) or {}
            entry = cap_map.get(stage, {})
            primary = entry.get("primary") or {}
            skill = primary.get("skill") or primary.get("agent")
            if skill:
                native = re.fullmatch(r"(?:.*/)?agents/([^/]+)\.md", skill)
                return f"mission-control:{native.group(1)}" if native else skill
        except Exception:
            pass

    # Fallback: read gate-protocol.yaml lifecycle_stages section
    try:
        gate_path = Path(__file__).parent.parent / "gate-protocol.yaml"
        import yaml  # noqa: PLC0415
        gp = yaml.safe_load(gate_path.read_text()) or {}
        fallback = (gp.get("lifecycle_stages") or {}).get(stage, {}).get("native_fallback")
        if fallback:
            return f"mission-control:{Path(fallback).stem}"
    except Exception:
        pass

    return None


def _get_checkpoint_context_files(state: dict, stage: str) -> list[str]:
    files: list[str] = []
    desc = _descriptor_path_of(state)
    if desc:
        files.append(desc)
    for key in _CHECKPOINT_ARTIFACT_KEYS.get(stage, []):
        p = state.get("stage_artifact_paths", {}).get(key)
        if p:
            files.append(p)
    return files


def _deep_copy(obj: dict) -> dict:
    return json.loads(json.dumps(obj))


def _plan_id(dpo: dict):
    """A plan entry's id as a number. An all-digit string is one, as `dpo_descriptor.py` reads it."""
    value = dpo.get("id")
    return int(value) if isinstance(value, str) and value.isdigit() else value


def _find_dpo(dpos: list, dpo_id: int) -> dict:
    for d in dpos:
        if _plan_id(d) == dpo_id:
            return d
    raise KeyError(f"DPO {dpo_id} not found")


def _next_dpo_id(dpos: list) -> int:
    return max((i for i in (_plan_id(d) for d in dpos) if isinstance(i, int)), default=0) + 1


def append_remediation_dpo(plan: Path, after_dpo: int, unmet_criteria: list, mission_dir=None) -> int:
    """Append a remediation DPO to plan YAML + execution-state YAML. Return its id.

    The new entry names the DPO it repairs in `remediates` and takes that DPO's other
    `depends_on`. It does not depend on the DPO it repairs: `lib/next_wave.py` lets it run when
    that DPO ended badly, and lets it decide for the DPOs that depend on that DPO.

    The execution state is `<mission_dir>/execution-state.yaml` (default: the plan's folder).
    Its `dpos` is the mapping that lifecycle_router.py writes, keyed by the id as a string;
    an old list is appended to. Several sessions or commands can append at once, so the
    whole change (read the plan, choose the id, write the plan, write the state) holds
    `_acquire_remediation_lock`, and the state is written under `locked_state_write`, the lock
    its sibling writers hold. On crash between the two writes, leaves a .remediation-pending
    marker in the mission folder so a recovery path can complete the mutation.
    """
    import ruamel.yaml  # noqa: PLC0415
    from plan_entry import depends_on  # noqa: PLC0415
    from state_file_writer import locked_state_write  # noqa: PLC0415
    plan = Path(plan)
    mission_dir_path = Path(mission_dir) if mission_dir else plan.parent
    exec_state_path = mission_dir_path / "execution-state.yaml"
    yaml_rt = ruamel.yaml.YAML()
    yaml_rt.preserve_quotes = True

    fd = _acquire_remediation_lock(mission_dir_path)
    if fd is None:
        raise TimeoutError(f"another append holds {mission_dir_path / '.remediation-pending.lock'}")
    try:
        with plan.open("r") as f:
            plan_data = yaml_rt.load(f)

        source_dpo = _find_dpo(plan_data["dpos"], after_dpo)
        new_id = _next_dpo_id(plan_data["dpos"])

        entry = {
            "id": new_id,
            "name": f"Remediation — DPO {after_dpo} unmet criteria",
            "pathway": source_dpo.get("pathway", ""),
            "outcome": f"Resolve unmet criteria from DPO {after_dpo}",
            "definition_of_done": list(unmet_criteria),
            "duration_estimate": source_dpo.get("duration_estimate", "1h"),
            "risk_score": source_dpo.get("risk_score", 0.5),
            # It does not wait on the DPO it repairs, which can have ended badly (lib/next_wave.py).
            "depends_on": [d for d in depends_on(source_dpo)[0] if d != after_dpo],
            "remediates": after_dpo,
            "source": "remediation",
        }
        if source_dpo.get("dpo_type") is not None:
            entry["dpo_type"] = source_dpo["dpo_type"]

        plan_data["dpos"].append(entry)
        atomic_write_yaml_roundtrip(plan, plan_data, yaml_rt)

        try:
            if not exec_state_path.is_file():
                raise FileNotFoundError(f"no execution state at {exec_state_path}")
            with locked_state_write(exec_state_path) as exec_data:
                dpos = exec_data.get("dpos")
                if isinstance(dpos, list):
                    dpos.append({"id": new_id, "status": "pending", "source": "remediation"})
                else:
                    if dpos is None:
                        exec_data["dpos"] = dpos = {}
                    dpos[str(new_id)] = {"status": "pending", "source": "remediation"}
                progress = exec_data.get("progress")
                if isinstance(progress, dict) and "dpos_total" in progress:
                    progress["dpos_total"] += 1
        except Exception:
            (mission_dir_path / ".remediation-pending").write_text(json.dumps(entry))
            raise
        return new_id
    finally:
        # The lock file stays: unlinking it would let a waiter lock a removed file while a
        # newcomer locks a new one.
        os.close(fd)


def _acquire_remediation_lock(mission_dir: Path, timeout_s: int = 30) -> int | None:
    """Acquire exclusive advisory lock on .remediation-pending.lock.

    Returns file descriptor (int) on success. Returns None on Windows
    when lock is held by another process (O_EXCL fallback).

    On POSIX the lock is a `flock`, which the kernel drops when its holder ends, so a lock
    that this call gets has no other holder. The caller closes the fd and keeps the file:
    unlinking it would let a waiter lock a removed file while a newcomer locks a new one.
    """
    import time
    lock_path = mission_dir / ".remediation-pending.lock"
    stale_threshold_s = 600

    if sys.platform == "win32":
        try:
            fd = os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_RDWR)
            return fd
        except FileExistsError:
            mtime = lock_path.stat().st_mtime if lock_path.exists() else 0
            if time.time() - mtime > stale_threshold_s:
                print(f"[lifecycle_runner] WARN: stale lock {lock_path} (>{stale_threshold_s}s), overriding",
                      file=sys.stderr)
                lock_path.unlink(missing_ok=True)
                return os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_RDWR)
            return None

    import fcntl
    fd = os.open(str(lock_path), os.O_CREAT | os.O_RDWR)
    deadline = time.time() + timeout_s
    while True:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return fd
        except (BlockingIOError, OSError):
            if time.time() > deadline:
                os.close(fd)
                raise TimeoutError(f"Could not acquire {lock_path} within {timeout_s}s")
            time.sleep(0.5)


def _read_stage_signal(mission_dir: Path, dpo_index: int, stage: str) -> dict | None:
    """The stage-signal.json of a DPO's stage folder, or None when it is missing or not JSON."""
    try:
        path = resolve_dpo_dir(Path(mission_dir), dpo_index) / "stages" / stage / "stage-signal.json"
        data = json.loads(path.read_text())
    except (DPONotFoundError, MultipleDPOFoldersError, OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _write_stage_signal(mission_dir: Path, dpo_index: int, stage: str, payload: dict) -> None:
    """Atomically write a stage-signal.json for the given DPO and stage.

    No-op if the DPO folder has not been initialised yet (matches
    _write_completion_flag contract — unit-test state fixtures don't need to
    stub the filesystem).
    """
    try:
        path = resolve_dpo_dir(Path(mission_dir), dpo_index) / "stages" / stage / "stage-signal.json"
    except DPONotFoundError:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_json(path, payload)


def on_validate_complete(state_path: Path, stages_dir: Path) -> None:
    """Called by lib/dpo_step.py after the validate stage-signal is recorded.

    Reads simulate/execute/validate stage-signals via confidence_scorer,
    appends overall_confidence + outer_loop_decision + critical_failures
    to validate/stage-signal.json atomically.

    Caller: dpo_step.py, after record-signal of the validate stage, before next-action.
    """
    from confidence_scorer import from_stage_signals
    result = from_stage_signals(stages_dir)
    val_sig_path = stages_dir / "validate" / "stage-signal.json"
    sig = json.loads(val_sig_path.read_text())
    sig["overall_confidence"] = result.overall_confidence
    sig["outer_loop_decision"] = result.outer_loop_decision.value
    sig["critical_failures"] = result.critical_failures
    atomic_write_json(val_sig_path, sig)


# ─────────────────────────────────────────────────────────────
# CLI
# ─────────────────────────────────────────────────────────────

def main() -> None:
    # --- Handle --self-check BEFORE argparse ---
    if len(sys.argv) > 1 and sys.argv[1] == "--self-check":
        _self_check()
        sys.exit(0)

    # Every other invocation also runs self-check silently
    _self_check()

    parser = argparse.ArgumentParser(
        description="DPO lifecycle control plane — determines the next action of a DPO"
    )
    sub = parser.add_subparsers(dest="command")

    p_next = sub.add_parser("next-action", help="Get the next action of a DPO")
    p_next.add_argument("--state", required=True, help="Path to dpo-lifecycle-state.json")
    p_next.add_argument("--mode", default="interactive",
                        choices=["interactive", "automated", "yolo"])
    p_next.add_argument("--yolo-safe", action="store_true")

    p_sig = sub.add_parser("record-signal", help="Record completed stage signal")
    p_sig.add_argument("--state", required=True)
    p_sig.add_argument("--stage", required=True, choices=LIFECYCLE_STAGES)
    p_sig.add_argument("--signal-path", required=True, help="Path to stage-signal.json")

    p_ckpt = sub.add_parser("record-checkpoint", help="Record checkpoint answer")
    p_ckpt.add_argument("--state", required=True)
    p_ckpt.add_argument("--stage", required=True, choices=list(CHECKPOINT_STAGES))
    p_ckpt.add_argument("--answered-by", required=True, choices=list(ANSWERED_BY_VALUES))
    p_ckpt.add_argument("--decision", required=True, choices=["PROCEED", "PARTIAL", "REJECT"])
    p_ckpt.add_argument("--rationale", default="")

    p_init = sub.add_parser("init-state", help="Create initial lifecycle state file")
    p_init.add_argument("--dpo-index", type=int, required=True)
    p_init.add_argument("--dpo-descriptor", required=True)
    p_init.add_argument("--mission-dir", required=True)
    # --state is the canonical flag (matches every other subcommand).
    # --output retained as a hidden alias for backward compatibility with
    # pre-v3.11.1 callers. Exactly one must be provided.
    p_init.add_argument("--state", help="Path to write the new lifecycle state file")
    p_init.add_argument("--output", help=argparse.SUPPRESS)
    p_init.add_argument("--yolo-safe", action="store_true")
    p_init.add_argument("--backfill-from-legacy", action="store_true")

    p_rem = sub.add_parser("append-remediation-dpo",
                           help="Append a remediation DPO after a given DPO index")
    p_rem.add_argument("--plan", required=True, type=Path,
                       help="Path to the plan YAML file")
    p_rem.add_argument("--mission-dir", type=Path, default=None,
                       help="The mission folder, which holds execution-state.yaml (default: the plan's folder)")
    p_rem.add_argument("--after-dpo", required=True, type=int,
                       help="ID of the DPO to append the remediation after")
    p_rem.add_argument("--unmet-criteria", required=True, nargs="+",
                       help="One or more unmet criteria strings")

    p_reset = sub.add_parser("reset-to-stage", help="Atomically reset lifecycle to a target stage (outer loop)")
    p_reset.add_argument("--state", required=True, help="Path to dpo-lifecycle-state.json")
    p_reset.add_argument("--target-stage", required=True, choices=LIFECYCLE_STAGES,
                         help="Stage to reset to (clears this and all subsequent stages)")
    p_reset.add_argument("--outer-loop-iteration", type=int, default=None)
    p_reset.add_argument("--history-json", default=None,
                         help="JSON string of a pathway_context_history entry to append before reset")
    p_reset.add_argument("--execution-state", default=None,
                         help="Path to execution-state.yaml (required with --clear-lifecycle-verified)")
    p_reset.add_argument("--clear-lifecycle-verified", action="store_true", default=False,
                         help="Set lifecycle_dispatch_verified=false for this DPO in execution-state.yaml")

    p_ovc = sub.add_parser(
        "on-validate-complete",
        help="Enrich validate stage-signal with outer-loop confidence decision",
    )
    p_ovc.add_argument("--state", required=True, help="Path to dpo-lifecycle-state.json")
    p_ovc.add_argument("--stages-dir", required=True,
                       help="Path to {mission_dir}/dpo-{N}/stages/ directory")

    p_verify = sub.add_parser("verify-state-signature", help="Verify integrity_marker on state file")
    p_verify.add_argument("--state", required=True)

    args = parser.parse_args()

    if args.command == "next-action":
        state_path = Path(args.state)
        if not state_path.exists():
            print(json.dumps({"action": "dispatch_discovery",
                               "error": f"state not found: {args.state}"}))
            return
        state = load_state(state_path)
        result = next_action(state, mode=args.mode, yolo_safe=args.yolo_safe)
        print(json.dumps(result, indent=2))

    elif args.command == "record-signal":
        state_path = Path(args.state)
        state = load_state(state_path)
        updated = record_stage_signal(state, args.stage, args.signal_path)
        save_state(updated, state_path)
        print(json.dumps({"ok": True}))

    elif args.command == "record-checkpoint":
        state_path = Path(args.state)
        state = load_state(state_path)
        updated = record_checkpoint(
            state, args.stage,
            getattr(args, "answered_by"),
            args.decision,
            args.rationale,
        )
        save_state(updated, state_path)
        print(json.dumps({"ok": True}))

    elif args.command == "verify-state-signature":
        state_path = Path(args.state)
        if not state_path.exists():
            print(json.dumps({"valid": False, "reason": "state file does not exist"}))
            sys.exit(0)
        try:
            valid = verify_signature(state_path)
            print(json.dumps({"valid": valid}))
        except Exception as e:
            print(json.dumps({"valid": False, "reason": str(e)}))

    elif args.command == "init-state":
        # Accept either --state (canonical, matches other subcommands) or --output
        # (legacy alias). Require exactly one, fail loud if both or neither.
        target = args.state or args.output
        if target is None:
            print(json.dumps({
                "ok": False,
                "error": "init-state requires --state (or legacy --output)",
            }))
            sys.exit(2)
        if args.state and args.output and args.state != args.output:
            print(json.dumps({
                "ok": False,
                "error": "init-state: pass --state or --output, not both",
            }))
            sys.exit(2)
        output_path = Path(target)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        import yaml
        mission_path = Path(args.mission_dir)
        exec_state_path = mission_path / "execution-state.yaml"
        schema_ver = None
        if exec_state_path.exists():
            try:
                with open(exec_state_path) as f:
                    exec_state = yaml.safe_load(f) or {}
                schema_ver = exec_state.get("schema_version")
            except Exception:
                pass
        try:
            state = init_state(
                args.dpo_index,
                args.dpo_descriptor,
                args.mission_dir,
                yolo_safe=args.yolo_safe,
                backfill_from_legacy=args.backfill_from_legacy,
                schema_version=schema_ver,
            )
        except descriptor_file.DescriptorError as exc:
            sys.stderr.write(f"ERROR: {exc}\n")
            sys.exit(1)
        save_state(state, output_path)
        print(json.dumps({"ok": True, "state_path": str(output_path)}))

    elif args.command == "append-remediation-dpo":
        try:
            new_id = append_remediation_dpo(args.plan, args.after_dpo, args.unmet_criteria, args.mission_dir)
        except (TimeoutError, ValueError) as e:
            print(f"ERROR: {' '.join(str(e).split())}", file=sys.stderr)
            sys.exit(1)
        print(json.dumps({"ok": True, "new_id": new_id}))

    elif args.command == "reset-to-stage":
        state_path = Path(args.state)
        state = load_state(state_path)
        target = args.target_stage

        if args.history_json:
            entry = json.loads(args.history_json)
            state.setdefault("pathway_context_history", []).append(entry)

        _clear_from_stage(state, target)
        if args.outer_loop_iteration is not None:
            state["outer_loop_iterations"] = args.outer_loop_iteration
        state["updated_at"] = utc_now_iso()

        save_state(state, state_path)

        if args.clear_lifecycle_verified:
            if not args.execution_state:
                print(json.dumps({
                    "ok": False,
                    "error": "reset-to-stage: --execution-state required when --clear-lifecycle-verified is set",
                }))
                sys.exit(2)
            from state_file_writer import locked_state_write  # noqa: PLC0415
            # Read dpo_index from the already-loaded lifecycle state
            dpo_idx = state.get("dpo_index")
            exec_state_path = Path(args.execution_state)
            if exec_state_path.exists() and dpo_idx is not None:
                with locked_state_write(exec_state_path) as exec_state:
                    dpos = exec_state.get("dpos") or {}
                    if isinstance(dpos, dict):
                        entry = dpos.get(str(dpo_idx), dpos.get(dpo_idx))
                    else:  # an old list of entries
                        entry = next((d for d in dpos if isinstance(d, dict)
                                      and dpo_idx in (d.get("dpo_index"), d.get("id"))), None)
                    if isinstance(entry, dict):
                        entry["lifecycle_dispatch_verified"] = False
                        # A re-dispatch runs an ended DPO again (orchestrator.md, Re-dispatch Protocol):
                        # drop its end, so dpo_step does not answer `done`, and its revalidation stamp,
                        # so it owes a new record when it ends again (ADR-072, ADR-073).
                        for key in REDISPATCH_CLEARS:
                            entry.pop(key, None)
                    exec_state["dpos"] = dpos
                flag = state_path.parent / "completion_flags" / f"dpo{dpo_idx}.done"
                flag.unlink(missing_ok=True)

        print(json.dumps({"ok": True, "reset_to": target}))

    elif args.command == "on-validate-complete":
        on_validate_complete(Path(args.state), Path(args.stages_dir))
        print(json.dumps({"ok": True}))

    else:
        parser.print_help()
        sys.exit(1)


_LEGACY_10_STAGE_SEQUENCE = [
    "brainstorm", "design", "spec", "plan", "simulate",
    "execute", "validate", "devils-advocate", "deliver", "feedback",
]


def plan_stage_sequence(mission_dir: Path, dpo_id: int) -> list[str]:
    """Return the ordered list of stages to execute for a DPO.

    Static planning-time expansion. Dispatches on schema_version:
      - >= 3.13.0: honors DPO's stages.must + should (adaptive)
      - < 3.13.0 or missing: returns canonical 10-stage sequence (legacy)
    """
    import yaml as _yaml  # noqa: PLC0415 — intentional lazy import

    state_file = mission_dir / "execution-state.yaml"
    if not state_file.exists():
        return list(_LEGACY_10_STAGE_SEQUENCE)

    try:
        state = _yaml.safe_load(state_file.read_text()) or {}
    except Exception:
        return list(_LEGACY_10_STAGE_SEQUENCE)

    version = state.get("schema_version")

    if not sv.is_adaptive_routing_version(version):
        return list(_LEGACY_10_STAGE_SEQUENCE)

    stages = _dpo_stage_contract(state, dpo_id)
    if stages is None:
        return list(_LEGACY_10_STAGE_SEQUENCE)
    must = list(stages.get("must", []))
    should = list(stages.get("should", []))
    ordered = [s for s in _LEGACY_10_STAGE_SEQUENCE if s in must or s in should]
    return ordered


def _dpo_stage_contract(exec_state: dict, dpo_id) -> dict | None:
    """The stage contract (must, should, skip) of one DPO of execution-state.yaml.

    `dpos` is a list with `dpo_index` (older states) or a mapping keyed by the DPO id (live
    states). The contract is the entry's `stages`, else the default of its `lifecycle_mode`.
    None when the DPO or a contract is not found."""
    dpos = exec_state.get("dpos")
    if isinstance(dpos, dict):
        dpo = dpos.get(str(dpo_id), dpos.get(dpo_id))
    else:
        dpo = next((d for d in dpos or [] if isinstance(d, dict) and d.get("dpo_index") == dpo_id), None)
    if not isinstance(dpo, dict):
        return None
    if isinstance(dpo.get("stages"), dict):
        return dpo["stages"]
    mode = dpo.get("lifecycle_mode")
    if not mode:
        return None
    from lifecycle_router import resolve_stages  # noqa: PLC0415 - the router imports this module
    try:
        return resolve_stages(mode)
    except KeyError:
        return None


def _load_skip_stages(state: dict) -> set[str] | None:
    """Load stages.skip from execution-state.yaml for adaptive missions.

    Returns None for legacy states or on any error (callers treat None as
    'no skip enforcement'). Returns a set of stage names to skip otherwise.
    """
    if not sv.is_adaptive_routing_version(state.get("schema_version")):
        return None

    mission_dir = state.get("mission_dir")
    dpo_index = state.get("dpo_index")
    if not mission_dir or dpo_index is None:
        return None

    import yaml as _yaml  # noqa: PLC0415

    state_file = Path(mission_dir) / "execution-state.yaml"
    try:
        exec_state = _yaml.safe_load(state_file.read_text()) or {}
    except Exception:
        return None

    stages = _dpo_stage_contract(exec_state, dpo_index)
    if stages is None:
        return None
    skip = stages.get("skip")
    if skip is None:
        return None
    return set(skip)


if __name__ == "__main__":
    import caller_folder
    caller_folder.enter()
    main()


# --- F3: Input coverage gate placement (spec §5.13) -------------------------

# Per-mode gate placement. Lives here (not in lifecycle_router) because the
# runner is the only caller and this avoids widening the router's surface.
_INPUT_COVERAGE_GATE_STAGE_BY_MODE = {
    "direct": "execute",
    "direct_with_discipline": "execute",
    "abbreviated": "spec",
    "full": "spec",
}


def _load_execution_state(mission_dir):
    """Local helper — read execution-state.yaml or return {}. Does not mutate
    any runner helper so the legacy branch is untouched."""
    import yaml  # noqa: PLC0415
    p = Path(mission_dir) / "execution-state.yaml"
    if not p.exists():
        return {}
    try:
        return yaml.safe_load(p.read_text()) or {}
    except Exception:
        return {}


def _get_dpo(state, dpo_id):
    for d in state.get("dpos", []) or []:
        if d.get("dpo_index") == dpo_id:
            return d
    return None


def input_coverage_gate_stage(mission_dir, dpo_id):
    """Return the stage name that the input-coverage gate guards for this DPO,
    or None if the gate is inactive (legacy mission or no required_inputs).

    Per §5.13 table (F3):
        direct / direct_with_discipline → before `execute`
        abbreviated / full              → before `spec`
    """
    state = _load_execution_state(mission_dir)
    # Legacy missions: no gate (schema_version < 3.13.0).
    version = state.get("schema_version", "")
    if not sv.is_adaptive_routing_version(version):
        return None
    dpo = _get_dpo(state, dpo_id)
    if not dpo:
        return None
    if not dpo.get("required_inputs"):
        return None
    mode = dpo.get("lifecycle_mode", "full")
    return _INPUT_COVERAGE_GATE_STAGE_BY_MODE.get(mode, "spec")


def compute_input_coverage_retry(mission_dir, dpo_id, trace,
                                  artifact_content):
    """Run the input-coverage verifier. On failure, return a gap_fill retry
    descriptor targeting the gated stage. On success, return None.

    Emits `input_coverage_missing` / `input_coverage_ok` telemetry.
    """
    gated = input_coverage_gate_stage(mission_dir, dpo_id)
    if gated is None:
        return None
    state = _load_execution_state(mission_dir)
    dpo = _get_dpo(state, dpo_id) or {}
    required = dpo.get("required_inputs") or []
    if not required:
        return None
    from input_coverage_verifier import verify_coverage  # noqa: PLC0415
    result = verify_coverage(required, trace or [], artifact_content or "")
    try:
        import routing_telemetry as rt  # noqa: PLC0415
        if result["all_covered"]:
            rt.emit(Path(mission_dir), event="input_coverage_ok",
                    dpo_id=dpo_id, gated_stage=gated)
        else:
            rt.emit(Path(mission_dir), event="input_coverage_missing",
                    dpo_id=dpo_id, gated_stage=gated,
                    missing=result["missing"])
    except Exception:
        pass  # telemetry is non-blocking
    if result["all_covered"]:
        return None
    return {
        "retry_strategy": "gap_fill",
        "target_stage": gated,
        "missing": result["missing"],
        "coverage_detail": result["coverage_detail"],
    }
