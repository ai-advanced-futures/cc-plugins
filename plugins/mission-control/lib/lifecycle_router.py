# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml", "ruamel.yaml"]
# ///
"""Adaptive lifecycle routing for mission-control DPOs.

Derives per-DPO lifecycle_mode and stage contract from descriptor fields.
See ADR-026 (Adaptive Lifecycle Routing).
"""
from __future__ import annotations

import copy
import hashlib
import json
import json as _json_rtr
import os
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Optional, cast

import yaml as _yaml
if __name__ == "__main__":
    sys.dont_write_bytecode = True  # the imports write no cache file into the plugin folder

from capability_map_loader import load_capability_map
from descriptor_file import DescriptorError
from descriptor_file import load as load_descriptor
from lifecycle_runner import ANSWERED_BY_VALUES, LIFECYCLE_STAGES
from risk_policy import risk_number
from state_file_writer import locked_append, locked_state_write
from time_utils import utc_now_iso

DIRECT = "direct"
DIRECT_WITH_DISCIPLINE = "direct_with_discipline"
ABBREVIATED = "abbreviated"
FULL = "full"

MODE_STRENGTH: dict[str, int] = {
    DIRECT: 0,
    DIRECT_WITH_DISCIPLINE: 1,
    ABBREVIATED: 2,
    FULL: 3,
}

_PRODUCTION_TYPES = {
    "build", "engineering", "development",
    "implementation", "delivery", "deploy",
}
_REGULATORY_TYPES = {"legal", "compliance", "regulatory"}
_REGULATORY_KEYWORDS = {"legal", "compliance", "regulatory"}
_DESIGN_TYPES = {"design", "architecture", "strategy", "ddd", "modeling"}
_RESEARCH_TYPES = {"research", "analysis", "synthesis", "cataloging"}


def _outcome_has_keyword(dpo: Any, keywords: set[str]) -> bool:
    outcome = str(getattr(dpo, "outcome", "") or "").lower()
    return any(kw in outcome for kw in keywords)


def derive_mode(dpo: Any) -> str:
    """Derive lifecycle_mode from DPO descriptor fields.

    Priority (first match wins):
    1. spec_quality == "low"                  -> full
    2. dpo_type in production set             -> full
    3. dpo_type in regulatory set OR outcome  -> full
    4. risk_score >= 0.7                      -> full
    5. dpo_type in design/architecture/etc.   -> abbreviated
    6. dpo_type in research + high spec + low risk -> direct_with_discipline
    7. default                                -> full (safe fallback)
    """
    spec_quality = getattr(dpo, "spec_quality", "medium")
    dpo_type = getattr(dpo, "dpo_type", "")
    risk_score = float(getattr(dpo, "risk_score", 0.5) or 0.5)

    if spec_quality == "low":
        return FULL
    if dpo_type in _PRODUCTION_TYPES:
        return FULL
    if dpo_type in _REGULATORY_TYPES or _outcome_has_keyword(dpo, _REGULATORY_KEYWORDS):
        return FULL
    if risk_score >= 0.7:
        return FULL
    if dpo_type in _DESIGN_TYPES:
        return ABBREVIATED
    if dpo_type in _RESEARCH_TYPES and spec_quality == "high" and risk_score < 0.3:
        return DIRECT_WITH_DISCIPLINE
    return FULL


def ratchet(a: str, b: str) -> str:
    """Return the stronger of two modes. Never downgrades."""
    return max(a, b, key=MODE_STRENGTH.__getitem__)


def resolve_stages(mode: str, planner_overrides: Optional[dict] = None) -> dict:
    """Expand mode -> default stage contract, apply planner overrides."""
    default = _DEFAULT_CONTRACTS[mode]
    contract = {
        "must": list(default["must"]),
        "should": list(default["should"]),
        "skip": list(default["skip"]),
        "rationale": {},
    }
    if planner_overrides:
        for key in ("must", "should", "skip"):
            if key in planner_overrides:
                contract[key] = list(planner_overrides[key])
        if "rationale" in planner_overrides:
            contract["rationale"] = dict(planner_overrides["rationale"])
    return contract


_DEFAULT_CONTRACTS: dict[str, dict[str, list[str]]] = {
    DIRECT: {
        "must": ["execute"],
        "should": [],
        "skip": ["brainstorm", "design", "spec", "plan", "simulate",
                 "validate", "devils-advocate", "deliver", "feedback"],
    },
    DIRECT_WITH_DISCIPLINE: {
        "must": ["execute", "validate", "devils-advocate"],
        "should": ["brainstorm", "simulate"],
        "skip": ["design", "spec", "plan", "deliver", "feedback"],
    },
    ABBREVIATED: {
        "must": ["brainstorm", "spec", "simulate", "execute", "validate", "devils-advocate"],
        "should": ["design", "plan", "deliver", "feedback"],
        "skip": [],
    },
    FULL: {
        "must": ["brainstorm", "design", "spec", "plan", "simulate",
                 "execute", "validate", "devils-advocate", "deliver", "feedback"],
        "should": [],
        "skip": [],
    },
}


# Stage dependency graph — upstream stages required by downstream (spec §5.3 I3).
_STAGE_DEPS: dict[str, list[str]] = {
    "design": [],
    "spec": [],
    "plan": ["spec"],
    "simulate": ["spec"],
    "execute": [],
    "validate": [],
    "devils-advocate": ["execute"],
    "deliver": ["validate"],
    "feedback": ["deliver"],
    "brainstorm": [],
}


def resolve_contract(
    dpo: Any,
    planner_overrides: Optional[dict] = None,
    auditor_ratchet_to: Optional[str] = None,
    user_overrides: Optional[dict] = None,
) -> dict:
    """Six-step contract resolution (spec §5.3 R2-C1)."""
    # Step 1: expand mode → default contract
    mode = derive_mode(dpo)
    source = "derived"

    # Step 2: planner overrides
    # Apply planner mode ratchet BEFORE stage expansion (I-2 fix: if planner
    # says "full" without explicit stage overrides, stages must expand from
    # the ratcheted mode, not the weaker derived mode).
    if planner_overrides:
        source = "planner"
        if "mode" in planner_overrides:
            planner_mode = planner_overrides["mode"]
            if MODE_STRENGTH.get(planner_mode, 0) >= MODE_STRENGTH[mode]:
                mode = planner_mode
    stages = resolve_stages(mode, planner_overrides)

    # Step 3: auditor ratchet (set union for stages.must)
    weakens_contract = False
    if auditor_ratchet_to and MODE_STRENGTH[auditor_ratchet_to] > MODE_STRENGTH[mode]:
        mode = auditor_ratchet_to
        auditor_default = resolve_stages(mode)
        stages["must"] = sorted(set(stages["must"]) | set(auditor_default["must"]))
        stages["skip"] = [s for s in stages["skip"] if s not in stages["must"]]
        source = "auditor"

    # Step 4: user overrides (immutable by auditor per R2-I2)
    if user_overrides and user_overrides.get("source") == "user":
        prev_mode = mode
        if "mode" in user_overrides:
            mode = user_overrides["mode"]
            if MODE_STRENGTH[mode] < MODE_STRENGTH[prev_mode]:
                weakens_contract = True
        if "stages" in user_overrides:
            stages = dict(user_overrides["stages"])
            stages.setdefault("must", [])
            stages.setdefault("should", [])
            stages.setdefault("skip", [])
            stages.setdefault("rationale", {})
        source = "user"

    # Step 5: SHOULD predicate — promote SHOULD → MUST if risk_score >= 0.5
    # NOTE: default risk_score is 0.5, so default-risk DPOs get all SHOULD stages
    # promoted to MUST. This is intentional — conservative default (err on the side
    # of running more stages). DPOs with explicit low-risk scores (< 0.5) keep
    # SHOULD stages as advisory.
    risk = float(getattr(dpo, "risk_score", 0.5) or 0.5)
    if risk >= 0.5:
        promoted = [s for s in stages.get("should", []) if s not in stages["must"]]
        stages["must"] = sorted(set(stages["must"]) | set(promoted))
        stages["should"] = [s for s in stages.get("should", []) if s not in promoted]

    # Step 6: dependency cascade (last)
    stages = _apply_dependency_cascade(stages, prefer_promote=(source == "user"))

    return {
        "mode": mode,
        "stages": stages,
        "source": source,
        "weakens_contract": weakens_contract,
    }


def _apply_dependency_cascade(stages: dict, prefer_promote: bool, depth: int = 0) -> dict:
    """Propagate dependencies. Bounded recursion: 2 hops.

    Collects all violations first, then applies changes (safe against iteration order).
    """
    if depth >= 2:
        return stages

    must = set(stages["must"])
    skip = set(stages["skip"])

    # Collect all violations before modifying
    to_promote: set[str] = set()   # upstream stages to add to must
    to_demote: set[str] = set()    # downstream stages to move to skip

    for stage in must:
        for upstream in _STAGE_DEPS.get(stage, []):
            if upstream in skip:
                if prefer_promote:
                    to_promote.add(upstream)
                else:
                    to_demote.add(stage)

    # Apply collected changes
    if not to_promote and not to_demote:
        return stages

    must = (must | to_promote) - to_demote
    skip = (skip - to_promote) | to_demote

    stages["must"] = sorted(must)
    stages["skip"] = sorted(skip)

    return _apply_dependency_cascade(stages, prefer_promote, depth + 1)


# ---------------------------------------------------------------------------
# Model-tier primitives (spec §5.15, F4)
# ---------------------------------------------------------------------------

HAIKU = "haiku"
SONNET = "sonnet"
OPUS = "opus"

MODEL_TIER_STRENGTH: dict[str, int] = {
    HAIKU: 0,
    SONNET: 1,
    OPUS: 2,
}

# DPO types eligible for HAIKU (well-specified, low-risk synthesis work)
_HAIKU_ELIGIBLE_TYPES = {"synthesis", "cataloging", "analysis"}

# DPO types that require SONNET (design/strategy work — judgment but not
# high-stakes architectural decisions)
_SONNET_TYPES = {"design", "strategy", "modeling"}

# DPO types that unconditionally require OPUS (architectural + DDD decisions)
_OPUS_DESIGN_TYPES = {"architecture", "ddd"}


def derive_model_tier(dpo: Any) -> str:
    """Derive the minimum model tier from DPO descriptor fields (spec §5.15).

    Priority (first match wins):
    1. dpo_type in production set              -> OPUS
    2. dpo_type in regulatory set              -> OPUS
    3. risk_score >= 0.7                       -> OPUS
    4. dpo_type in {architecture, ddd}         -> OPUS
    5. dpo_type in {design, strategy, modeling}-> SONNET
    6. dpo_type in HAIKU_ELIGIBLE + high spec + low risk -> HAIKU
    7. default                                 -> OPUS (safe fallback)
    """
    dpo_type = getattr(dpo, "dpo_type", "")
    spec_quality = getattr(dpo, "spec_quality", "medium")
    risk_score = float(getattr(dpo, "risk_score", 0.5) or 0.5)

    if dpo_type in _PRODUCTION_TYPES:
        return OPUS
    if dpo_type in _REGULATORY_TYPES or _outcome_has_keyword(dpo, _REGULATORY_KEYWORDS):
        return OPUS
    if risk_score >= 0.7:
        return OPUS
    if dpo_type in _OPUS_DESIGN_TYPES:
        return OPUS
    if dpo_type in _SONNET_TYPES:
        return SONNET
    if dpo_type in _HAIKU_ELIGIBLE_TYPES and spec_quality == "high" and risk_score < 0.3:
        return HAIKU
    return OPUS


def ratchet_model_tier(a: str, b: str) -> str:
    """Return the stronger of two model tiers. Never downgrades."""
    return max(a, b, key=MODEL_TIER_STRENGTH.__getitem__)


ADAPTER_TIER_FLOOR = "sonnet"
ADAPTER_RISK_ESCALATION_THRESHOLD = 0.5  # MUST be < ADR-029's 0.7 opus threshold (ADR-059)


def derive_adapter_tier(
    dpo_model_tier,
    *,
    dpo_incomplete,
    gate_blocked,
    dpo_risk_score,
) -> dict:
    """Return the mission-adapter's dispatch tier for the post-DPO assessment (ADR-059).

    base = ratchet(sonnet, dpo_model_tier); ratchet to opus on any signal
    (R1 dpo_incomplete / R2 gate_blocked / R3 dpo_risk_score > threshold, STRICT).
    Sonnet absolute floor. All-None inputs -> opus fallback.

    Returns a 5-key dict:
        {"adapter_tier": str, "base": str, "escalated": bool,
         "signals": list[str], "source": "derived" | "fallback"}
    """
    # Degenerate fallback: ALL inputs absent (corrupt / unreadable state) -> opus.
    if (
        dpo_model_tier is None
        and dpo_incomplete is None
        and gate_blocked is None
        and dpo_risk_score is None
    ):
        return {
            "adapter_tier": "opus",
            "base": "opus",
            "escalated": False,
            "signals": [],
            "source": "fallback",
        }

    # ratchet_model_tier RAISES KeyError on None/unknown — guard with a membership check.
    base = (
        ratchet_model_tier(ADAPTER_TIER_FLOOR, dpo_model_tier)
        if dpo_model_tier in MODEL_TIER_STRENGTH
        else ADAPTER_TIER_FLOOR
    )

    signals: list[str] = []
    if dpo_incomplete is True:
        signals.append("R1_incomplete")
    if gate_blocked is True:
        signals.append("R2_gate_block")
    if dpo_risk_score is not None and dpo_risk_score > ADAPTER_RISK_ESCALATION_THRESHOLD:
        signals.append("R3_risk_score")

    escalated = bool(signals)
    adapter_tier = ratchet_model_tier(base, "opus") if escalated else base
    return {
        "adapter_tier": adapter_tier,
        "base": base,
        "escalated": escalated,
        "signals": signals,
        "source": "derived",
    }


# All dpo_type values that are "known" for model-tier derivation purposes.
# Unknown types (future extensions) trigger fallback telemetry.
_KNOWN_TYPES_FOR_MODEL_TIER = (
    _PRODUCTION_TYPES
    | _REGULATORY_TYPES
    | _OPUS_DESIGN_TYPES
    | _SONNET_TYPES
    | _HAIKU_ELIGIBLE_TYPES
    | {"research"}  # research falls through to OPUS safe-fallback but is "known"
)


def _emit_model_tier_fallback_telemetry(
    dpo_type: str,
    fallback_tier: str,
    mission_dir: Optional[str],
) -> None:
    """Write a telemetry JSON file when an unknown dpo_type causes a fallback."""
    if mission_dir is None:
        return
    import json
    import time
    from pathlib import Path as _Path

    payload = {
        "event": "model_tier_fallback",
        "dpo_type": dpo_type,
        "fallback_tier": fallback_tier,
        "ts": time.time(),
    }
    path = _Path(mission_dir) / f"telemetry-model-tier-fallback-{int(cast(float, payload['ts']))}.json"
    path.write_text(json.dumps(payload))


def resolve_model_tier(
    dpo: Any,
    planner_model_tier: Optional[str] = None,
    auditor_ratchet_to: Optional[str] = None,
    user_overrides: Optional[dict] = None,
    mission_dir: Optional[str] = None,
) -> dict:
    """Four-step model-tier resolution (spec §5.15.1, F4, I-M1).

    Step 1: derive_model_tier(dpo) → base tier
    Step 2: planner override (ratchet only — downgrades silently ignored)
    Step 3: auditor ratchet (never downgrades)
    Step 4: user override (immutable — sets final tier; downgrade flags weakens_contract)

    Steps 5–6 (SHOULD promotion, dependency cascade) are not applicable to
    model-tier — they apply only to stage contracts.

    Emits fallback telemetry when dpo_type is unknown.
    """
    dpo_type = getattr(dpo, "dpo_type", "")

    # Step 1: derive base tier
    tier = derive_model_tier(dpo)
    source = "derived"

    # Emit fallback telemetry for unknown types
    if dpo_type not in _KNOWN_TYPES_FOR_MODEL_TIER:
        _emit_model_tier_fallback_telemetry(dpo_type, tier, mission_dir)

    # Step 2: planner override (ratchet-only)
    if planner_model_tier is not None:
        ratcheted = ratchet_model_tier(tier, planner_model_tier)
        if ratcheted != tier:
            tier = ratcheted
            source = "planner"

    # Step 3: auditor ratchet (never downgrades)
    if auditor_ratchet_to is not None:
        ratcheted = ratchet_model_tier(tier, auditor_ratchet_to)
        if ratcheted != tier:
            tier = ratcheted
            source = "auditor"

    # Step 4: user overrides (immutable per R2-I2)
    weakens_contract = False
    if user_overrides and user_overrides.get("source") == "user":
        user_tier = user_overrides.get("model_tier")
        if user_tier is not None:
            if MODEL_TIER_STRENGTH.get(user_tier, 0) < MODEL_TIER_STRENGTH.get(tier, 0):
                weakens_contract = True
            tier = user_tier
            source = "user"

    return {
        "model_tier": tier,
        "source": source,
        "weakens_contract": weakens_contract,
    }


def compute_dispatch_plan_hash(dispatch_plan: dict) -> str:
    """SHA-256 hash of canonicalized dispatch plan.

    Inserts execution_strategy='sequential' sentinel into execute block when absent
    so sequential vs multi-stream plans with identical skills produce different
    hashes (C-3 resolution per spec §3.3).
    """
    normalized = copy.deepcopy(dispatch_plan)
    if "execute" in normalized and "execution_strategy" not in normalized["execute"]:
        normalized["execute"]["execution_strategy"] = "sequential"
    canonical = json.dumps(normalized, sort_keys=True, separators=(",", ":"))
    return "sha256:" + hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def resolve_dispatch_plan(
    dpo_descriptor: dict,
    stages_to_run: list[str],
    execution_strategy_path: str | None,
    capability_map: dict[str, str],
) -> dict:
    """Resolve the fully-qualified dispatch plan for a DPO.

    Returns dict with:
      dispatch_plan: {stage: {provider, model_tier, resolved_from, ...}}
      degraded: bool
      dispatch_warnings: list[str]
    """
    warnings: list[str] = []
    degraded = False
    default_tier = dpo_descriptor.get("model_tier") or "sonnet"
    stage_tiers = dpo_descriptor.get("stage_model_tiers", {}) or {}
    plan: dict[str, dict] = {}

    for stage in stages_to_run:
        tier = stage_tiers.get(stage, default_tier)
        if stage == "execute":
            skills = dpo_descriptor.get("plugin_skills_to_invoke", []) or []
            skip = dpo_descriptor.get("plugin_skills_to_skip", []) or []
            entry = {
                "provider": "mission-control:dpo-worker",
                "model_tier": tier,
                "resolved_from": "ADR-028",
                "plugin_skills_to_invoke": list(skills),
                "plugin_skills_to_skip": list(skip),
            }
            if not skills and not skip:
                warnings.append(
                    "execute stage has no plugin skills declared — likely a planning bug (I-6)"
                )
            if execution_strategy_path:
                strat_path = Path(execution_strategy_path)
                if strat_path.exists():
                    try:
                        strat = _yaml.safe_load(strat_path.read_text()) or {}
                        streams = strat.get("streams")
                        if streams:
                            entry["execution_strategy"] = "multi-stream"
                            entry["streams"] = streams
                    except _yaml.YAMLError as exc:
                        warnings.append(
                            f"execution_strategy_path {execution_strategy_path} is malformed YAML ({exc}); falling back to sequential"
                        )
                        degraded = True
            plan[stage] = entry
        else:
            provider = capability_map.get(stage)
            if not provider:
                warnings.append(
                    f"stage '{stage}' has no provider in capability-map.yaml (I-5)"
                )
                degraded = True
                plan[stage] = {"provider": None, "model_tier": tier, "resolved_from": "unresolved"}
            else:
                plan[stage] = {
                    "provider": provider,
                    "model_tier": tier,
                    "resolved_from": "capability-map.yaml",
                }

    return {
        "dispatch_plan": plan,
        "degraded": degraded,
        "dispatch_warnings": warnings,
    }


# ─── CLI (v3.14.0) ──────────────────────────────────────────────

def _descriptor_to_namespace(desc: dict) -> SimpleNamespace:
    """Adapt a dict DPO descriptor to the attribute-style access derive_mode expects.

    Normalizes risk_score strings (low/medium/high) to numeric floats so the
    `float(getattr(...))` coercion in derive_mode doesn't raise.
    """
    ns = SimpleNamespace(**desc)
    raw_risk = desc.get("risk_score", 0.5)
    if isinstance(raw_risk, str):
        ns.risk_score = risk_number(raw_risk, 0.5)
    return ns


def _compose_rationale(desc: dict, mode: str) -> str:
    return (
        f"dpo_type={desc.get('dpo_type', 'unknown')} + "
        f"spec_quality={desc.get('spec_quality', 'unknown')} + "
        f"risk_score={desc.get('risk_score', 'unknown')} -> {mode}"
    )


def _handle_explain_mode(args):
    try:
        desc = load_descriptor(args.dpo_descriptor)
    except DescriptorError as exc:
        raise SystemExit(f"ERROR: {exc}") from None
    mission_dir = Path(args.mission_dir)
    cap = load_capability_map(mission_dir / "capability-map.yaml")

    desc_ns = _descriptor_to_namespace(desc)
    mode = derive_mode(desc_ns)
    stage_contract = resolve_stages(mode, desc.get("stage_overrides"))
    stages_to_run = list(stage_contract.get("must", [])) + [
        s for s in stage_contract.get("should", [])
        if s not in stage_contract.get("must", [])
    ]
    all_stages = list(LIFECYCLE_STAGES)
    stages_to_skip = [s for s in all_stages if s not in stages_to_run]

    # Monotonic ratchet options — uses existing MODE_STRENGTH (no redefinition)
    mode_order = sorted(MODE_STRENGTH, key=MODE_STRENGTH.__getitem__)
    idx = mode_order.index(mode)
    ratchet_options = mode_order[idx + 1:]

    dispatch_info = resolve_dispatch_plan(
        desc,
        stages_to_run,
        desc.get("execution_strategy_path"),
        cap,
    )

    output = {
        "dpo_index": args.dpo_index,
        "derived_mode": mode,
        "stages_to_run": stages_to_run,
        "stages_to_skip": stages_to_skip,
        "rationale": _compose_rationale(desc, mode),
        "ratchet_options": ratchet_options,
        "applied_overrides": desc.get("applied_overrides", []),
        **dispatch_info,
    }
    print(_json_rtr.dumps(output))


def _handle_record_user_override(args):
    # Ratchet: selected mode must be >= derived baseline (uses existing ratchet() at line 74)
    effective_mode = ratchet(args.derived_mode, args.selected_mode)
    weakening_attempted = effective_mode != args.selected_mode

    esy = Path(args.mission_dir) / "execution-state.yaml"
    with locked_state_write(esy) as state:
        dpos = state.setdefault("dpos", {})
        entry = dpos.setdefault(str(args.dpo_index), {})
        entry["lifecycle_mode"] = effective_mode
        entry["lifecycle_mode_source"] = args.source
        entry["lifecycle_mode_rationale"] = args.rationale
        entry["lifecycle_mode_recorded_at"] = utc_now_iso()

    if weakening_attempted:
        telem = Path(args.mission_dir) / "routing-telemetry.jsonl"
        with locked_append(telem) as f:
            f.write(_json_rtr.dumps({
                "event": "ratchet_upgrade",
                "dpo_index": args.dpo_index,
                "source": args.source,
                "derived": args.derived_mode,
                "requested": args.selected_mode,
                "persisted": effective_mode,
            }) + "\n")

    print(_json_rtr.dumps({"ok": True, "persisted_mode": effective_mode, "upgraded": weakening_attempted}))


def _handle_record_dispatch_plan_hash(args):
    esy = Path(args.mission_dir) / "execution-state.yaml"
    with locked_state_write(esy) as state:
        dpos = state.setdefault("dpos", {})
        entry = dpos.setdefault(str(args.dpo_index), {})
        entry["dispatch_plan_hash"] = args.hash
        entry["dispatch_plan_source"] = args.source
    print(_json_rtr.dumps({"ok": True}))


def record_pending_checkpoint(mission_dir, dpo_index: int, stage: str, question: str) -> None:
    """Write the open checkpoint of a DPO to `pending_checkpoints` of execution-state.yaml.
    It replaces an earlier entry of the same DPO. lib/dpo_step.py calls it too."""
    exec_state_path = Path(mission_dir) / "execution-state.yaml"
    with locked_state_write(exec_state_path) as state:
        pending = state.get("pending_checkpoints") or []
        state["pending_checkpoints"] = [
            cp for cp in pending if cp.get("dpo_index") != dpo_index
        ] + [{
            "dpo_index": dpo_index,
            "stage": stage,
            "raised_at": utc_now_iso(),
            "checkpoint_question": question,
            "answered_by": None,
        }]


def clear_pending_checkpoint(mission_dir, dpo_index: int) -> None:
    """Remove the open checkpoint of a DPO from execution-state.yaml."""
    exec_state_path = Path(mission_dir) / "execution-state.yaml"
    with locked_state_write(exec_state_path) as state:
        pending = state.get("pending_checkpoints") or []
        state["pending_checkpoints"] = [
            cp for cp in pending if cp.get("dpo_index") != dpo_index
        ]


def _handle_record_pending_checkpoint(args) -> None:
    record_pending_checkpoint(args.mission_dir, args.dpo_index, args.stage, args.checkpoint_question)
    print(_json_rtr.dumps({"ok": True}))


def _handle_clear_pending_checkpoint(args) -> None:
    # args.answered_by is validated here but written by lifecycle_runner.py
    # record-checkpoint — this handler only removes the open entry.
    clear_pending_checkpoint(args.mission_dir, args.dpo_index)
    print(_json_rtr.dumps({"ok": True}))


def _handle_mark_lifecycle_dispatched(args) -> None:
    exec_state_path = Path(args.mission_dir) / "execution-state.yaml"
    with locked_state_write(exec_state_path) as state:
        dpos = state.setdefault("dpos", {})
        entry = dpos.setdefault(str(args.dpo_index), {})
        entry["lifecycle_dispatch_verified"] = True
    print(_json_rtr.dumps({"ok": True}))


def _handle_record_counter_increment(args) -> None:
    """v3.24.0 — atomically increment a named integer field in a per-DPO state JSON file.

    Wave 1 code-reviewer H-2 / pipeline-review CRITICAL fix: the synthesis-discipline
    stage agent calls this to bump synthesis_discipline_dispatch_count BEFORE each
    grounded-synthesis Task dispatch. Without this subcommand the kill-switch
    counter never increments and the cost cap is permanently unenforceable.

    Wave 2 hardening:
      - Uses _json_rtr (file-wide convention) — no local _json alias.
      - fcntl.flock advisory exclusive lock around the read-modify-write so
        concurrent CLI invocations on the same state file don't lose updates.
      - tempfile.mkstemp for unique tmp file path so concurrent writers don't
        collide on a static `.tmp` suffix.
      - Narrow except (ImportError) for the optional schema_version recompute;
        all other exceptions surface (no silent swallowing of real bugs).

    Read JSON state → increment field → recompute integrity_marker (if applicable)
    → atomic rename. Operates on the file at --state path (typically the per-DPO
    dpo-lifecycle-state.json).
    """
    import fcntl
    import tempfile
    state_path = Path(args.state)
    if not state_path.is_file():
        raise SystemExit(f"state file not found: {state_path}")

    # Hold exclusive lock across the full read-modify-write so concurrent
    # CLI invocations on the same file see each other's increments.
    with open(state_path, "r+") as lock_f:
        fcntl.flock(lock_f.fileno(), fcntl.LOCK_EX)
        try:
            lock_f.seek(0)
            raw = lock_f.read()
            state = _json_rtr.loads(raw)
            current = state.get(args.field, 0)
            if not isinstance(current, int):
                raise SystemExit(
                    f"field {args.field!r} is not an integer (got {type(current).__name__})"
                )
            state[args.field] = current + 1

            # Recompute integrity marker if the state has signature fields (post v3.13.0)
            try:
                import schema_version as sv_mod
            except ImportError:
                pass  # schema_version optional in test contexts
            else:
                if sv_mod.is_adaptive_routing_version(state.get("schema_version")):
                    state["integrity_marker"] = sv_mod.compute_integrity_marker(state)

            # Atomic write via unique tempfile + rename
            tmp_fd, tmp_name = tempfile.mkstemp(
                dir=state_path.parent, prefix=state_path.name + ".", suffix=".tmp",
            )
            try:
                with os.fdopen(tmp_fd, "w") as tmp_f:
                    tmp_f.write(_json_rtr.dumps(state, indent=2))
                os.replace(tmp_name, state_path)
            except Exception:
                Path(tmp_name).unlink(missing_ok=True)
                raise
        finally:
            fcntl.flock(lock_f.fileno(), fcntl.LOCK_UN)

    print(_json_rtr.dumps({"ok": True, "field": args.field, "value": state[args.field]}))


def _dispatch(args):
    if args.command == "explain-mode":
        _handle_explain_mode(args)
    elif args.command == "record-user-override":
        _handle_record_user_override(args)
    elif args.command == "record-dispatch-plan-hash":
        _handle_record_dispatch_plan_hash(args)
    elif args.command == "record-pending-checkpoint":
        _handle_record_pending_checkpoint(args)
    elif args.command == "clear-pending-checkpoint":
        _handle_clear_pending_checkpoint(args)
    elif args.command == "mark-lifecycle-dispatched":
        _handle_mark_lifecycle_dispatched(args)
    elif args.command == "record-counter-increment":
        _handle_record_counter_increment(args)
    else:
        raise SystemExit(f"unknown subcommand: {args.command}")


def main():
    import argparse
    parser = argparse.ArgumentParser(prog="lifecycle_router")
    sub = parser.add_subparsers(dest="command", required=True)

    p_explain = sub.add_parser("explain-mode", help="Explain derived lifecycle mode + dispatch plan for a DPO")
    p_explain.add_argument("--dpo-descriptor", required=True)
    p_explain.add_argument("--mission-dir", required=True)
    p_explain.add_argument("--dpo-index", required=True, type=int)

    p_rec = sub.add_parser("record-user-override", help="Record lifecycle mode selection (ratchet-safe)")
    p_rec.add_argument("--mission-dir", required=True)
    p_rec.add_argument("--dpo-index", required=True, type=int)
    p_rec.add_argument("--derived-mode", required=True)
    p_rec.add_argument("--selected-mode", required=True)
    p_rec.add_argument("--source", required=True, choices=["user", "decision-agent", "planner", "memory"])
    p_rec.add_argument("--rationale", default="")

    p_hash = sub.add_parser("record-dispatch-plan-hash", help="Record dispatch plan hash for drift detection")
    p_hash.add_argument("--mission-dir", required=True)
    p_hash.add_argument("--dpo-index", required=True, type=int)
    p_hash.add_argument("--hash", required=True)
    p_hash.add_argument("--source", required=True)

    p_rpc = sub.add_parser("record-pending-checkpoint",
                           help="Write a pending checkpoint entry to execution-state.yaml")
    p_rpc.add_argument("--mission-dir", required=True,
                       help="Path to mission directory (execution-state.yaml is derived as mission_dir/execution-state.yaml)")
    p_rpc.add_argument("--dpo-index", type=int, required=True)
    p_rpc.add_argument("--stage", required=True, choices=LIFECYCLE_STAGES)
    p_rpc.add_argument("--checkpoint-question", required=True)

    p_cpc = sub.add_parser("clear-pending-checkpoint",
                           help="Remove a pending checkpoint entry from execution-state.yaml")
    p_cpc.add_argument("--mission-dir", required=True,
                       help="Path to mission directory (execution-state.yaml is derived as mission_dir/execution-state.yaml)")
    p_cpc.add_argument("--dpo-index", type=int, required=True)
    p_cpc.add_argument("--answered-by", required=True,
                       choices=list(ANSWERED_BY_VALUES))

    p_mld = sub.add_parser("mark-lifecycle-dispatched",
                           help="Set lifecycle_dispatch_verified=true in execution-state.yaml")
    p_mld.add_argument("--mission-dir", required=True,
                       help="Path to mission directory (contains execution-state.yaml)")
    p_mld.add_argument("--dpo-index", type=int, required=True)

    # v3.24.0: atomic counter increment on per-DPO state — used by synthesis-discipline
    # stage agent to bump synthesis_discipline_dispatch_count BEFORE each dispatch.
    p_rci = sub.add_parser("record-counter-increment",
                           help="Atomically increment an integer field in a per-DPO state JSON file")
    p_rci.add_argument("--state", required=True,
                       help="Path to per-DPO state JSON (e.g. dpo-lifecycle-state.json)")
    p_rci.add_argument("--field", required=True,
                       help="Name of integer field to increment (e.g. synthesis_discipline_dispatch_count)")

    args = parser.parse_args()
    _dispatch(args)


if __name__ == "__main__":
    import caller_folder
    caller_folder.enter()
    main()
