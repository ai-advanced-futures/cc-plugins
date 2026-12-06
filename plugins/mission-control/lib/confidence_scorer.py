# lib/confidence_scorer.py
"""Confidence scorer — aggregates quality gate outputs into a GateDecision."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path


class GateDecision(str, Enum):
    PROCEED = "PROCEED"
    RETRY = "RETRY"
    ESCALATE = "ESCALATE"
    ABORT = "ABORT"


@dataclass
class ConfidenceResult:
    overall_confidence: float
    decision: GateDecision
    sim_confidence: float
    shadow_confidence: float
    eval_confidence: float
    critical_failures: list[str] = field(default_factory=list)


def compute_confidence(
    sim_confidence: float,
    shadow_confidence: float,
    eval_confidence: float,
    critical_failures: list[str],
    overall_pass: bool,
) -> ConfidenceResult:
    overall = (sim_confidence * 0.35) + (shadow_confidence * 0.35) + (eval_confidence * 0.30)
    if critical_failures or not overall_pass:
        if overall >= 0.3:
            decision = GateDecision.ESCALATE
        else:
            decision = GateDecision.ABORT
    elif overall >= 0.7:
        decision = GateDecision.PROCEED
    elif overall >= 0.5:
        decision = GateDecision.RETRY
    elif overall >= 0.3:
        decision = GateDecision.ESCALATE
    else:
        decision = GateDecision.ABORT
    return ConfidenceResult(
        overall_confidence=overall,
        decision=decision,
        sim_confidence=sim_confidence,
        shadow_confidence=shadow_confidence,
        eval_confidence=eval_confidence,
        critical_failures=critical_failures,
    )


def aggregate_gate_outputs(sim_dir: str) -> ConfidenceResult:
    """Aggregate JSON gate outputs from a dpoN-sim/ directory."""
    p = Path(sim_dir)
    sim_data = json.loads((p / "failure_analysis.json").read_text()) if (p / "failure_analysis.json").exists() else {}
    shadow_data = json.loads((p / "test_results.json").read_text()) if (p / "test_results.json").exists() else {}
    eval_data = json.loads((p / "dod_eval.json").read_text()) if (p / "dod_eval.json").exists() else {}

    sim_conf = sim_data.get("simulation_confidence", 0.5)
    shadow_conf = shadow_data.get("shadow_confidence", 0.5)
    eval_conf = eval_data.get("confidence", 0.5)
    critical = shadow_data.get("critical_failures", [])
    # proceed_recommendation from sim-agent is captured in simulation_confidence;
    # overall_pass from eval-agent is the authoritative binary gate signal.
    overall_pass = eval_data.get("overall_pass", True)

    return compute_confidence(sim_conf, shadow_conf, eval_conf, critical, overall_pass)


# ── NEW: outer-loop confidence ──────────────────────────────────────────────

class OuterLoopDecision(str, Enum):
    """Outer-loop routing decision — distinct from GateDecision (inner gate)."""
    PROCEED = "PROCEED"
    GAP_FILL = "GAP_FILL"
    FULL_REPLAN = "FULL_REPLAN"
    ABORT = "ABORT"


class SynthesisDisciplineDecision(str, Enum):
    """Stage-signal decision for the v3.24.0 synthesis-discipline stage (ADR-046).

    Distinct from OuterLoopDecision — these are
    stage-signal values, not outer-loop routing values. The mapping to
    OuterLoopDecision happens inside from_stage_signals().
    """
    PROCEED = "PROCEED"
    LOOP_BACK = "LOOP_BACK"
    SKIP = "SKIP"
    MISSING = "MISSING"


@dataclass
class OuterLoopResult:
    overall_confidence: float
    outer_loop_decision: OuterLoopDecision
    critical_failures: list[str] = field(default_factory=list)
    # NEW v3.24.0 (ADR-046)
    synthesis_discipline_decision: SynthesisDisciplineDecision = SynthesisDisciplineDecision.MISSING
    synthesis_discipline_info: dict = field(default_factory=dict)  # target_stage, iteration, sub_step, etc.


def _read_json_safe(path: Path, default):
    try:
        return json.loads(path.read_text())
    except Exception:
        return default


def from_stage_signals(stages_dir: Path) -> OuterLoopResult:
    """Aggregate stage-signal.json files into an OuterLoopResult.

    Ordering contract (post-v3.24.0):
      Step 0   — I-17 ABORT short-circuit (ADR-048): if execute/stage-signal.json
                 has status=ABORT + reason=dpo_outputs_undeclared_or_missing, the
                 scorer short-circuits to ABORT before ANY other check.
                 synthesis-discipline cannot run until the DPO's
                 descriptor.outputs declaration is honest.
      Step 1   — read synthesis-discipline/stage-signal.json                  [v3.24.0]
      Step 2   — SD LOOP_BACK → GAP_FILL(target_stage=execute);                [v3.24.0]
                 SD MISSING with present-but-malformed signal → ABORT;
                 SD PROCEED/SKIP/signal-absent → fall through to Step 4
      Step 4   — weighted-average flow (simulate + execute + validate)        [pre-v3.22]
    """
    # ─── Step 0 (NEW v3.24.0 — I-17 honor-system gate per ADR-048) ────────
    # Wave 1 code-reviewer C-1 fix: read I-17 result from the SEPARATE
    # i17-gate.json file (not stage-signal.json — that's the executor's signal
    # and must not be clobbered by the gate writer).
    i17_signal = _read_json_safe(stages_dir / "execute/i17-gate.json", None)
    if (
        i17_signal is not None
        and i17_signal.get("status") == "ABORT"
        and i17_signal.get("reason") == "dpo_outputs_undeclared_or_missing"
    ):
        missing = i17_signal.get("missing_paths") or []
        return OuterLoopResult(
            overall_confidence=0.0,
            outer_loop_decision=OuterLoopDecision.ABORT,
            critical_failures=[
                f"I-17: dpo_outputs_undeclared_or_missing (missing: {len(missing)} paths)",
            ],
        )
    # Executor's stage-signal.json is read later in Step 4 for the
    # weighted-average flow (preserves the original v3.22.0 contract).
    execute_signal = _read_json_safe(stages_dir / "execute/stage-signal.json", None)

    # ─── Step 1 (NEW v3.24.0): read synthesis-discipline signal ───────────
    sd = _read_json_safe(stages_dir / "synthesis-discipline/stage-signal.json", None)
    if sd is None:
        sd_decision = SynthesisDisciplineDecision.MISSING
        sd_info: dict = {}
    else:
        sd_info = dict(sd)  # preserve full signal as info
        try:
            sd_decision = SynthesisDisciplineDecision(sd.get("decision", "MISSING"))
        except ValueError:
            sd_decision = SynthesisDisciplineDecision.MISSING

    # ─── Step 2 (NEW v3.24.0): LOOP_BACK / MISSING short-circuit ──────────
    if sd_decision == SynthesisDisciplineDecision.LOOP_BACK:
        target = sd_info.get("target_stage") or "execute"
        return OuterLoopResult(
            overall_confidence=0.0,
            outer_loop_decision=OuterLoopDecision.GAP_FILL,
            critical_failures=[],  # avoid validate-ABORT cascade — mirror v3.22.0 pattern
            synthesis_discipline_decision=sd_decision,
            synthesis_discipline_info={**sd_info, "target_stage": target},
        )
    if sd_decision == SynthesisDisciplineDecision.MISSING and sd is not None:
        # Signal file present but decision unparseable — infrastructure failure
        return OuterLoopResult(
            overall_confidence=0.0,
            outer_loop_decision=OuterLoopDecision.ABORT,
            critical_failures=["synthesis-discipline: malformed signal"],
            synthesis_discipline_decision=sd_decision,
            synthesis_discipline_info=sd_info,
        )
    # PROCEED, SKIP, or signal-file-absent (truly never ran) → fall through

    # ─── Step 4 (existing): weighted-average flow ─────────────────────────
    sim = _read_json_safe(stages_dir / "simulate/stage-signal.json", {})
    # execute_signal already loaded for Step 0; use it here too for stage_confidence.
    execu = execute_signal if isinstance(execute_signal, dict) else {}
    val = _read_json_safe(stages_dir / "validate/stage-signal.json", {})
    shadow_sig = _read_json_safe(stages_dir / "execute/shadow_signal.json", None)

    critical: list[str] = list(val.get("critical_failures", []))
    if shadow_sig:
        critical.extend(shadow_sig.get("critical_failures", []))

    weights = {"sim": 0.35, "exec": 0.35, "eval": 0.30}
    scores = {
        "sim": sim.get("stage_confidence", 0.5),
        "exec": execu.get("stage_confidence", 0.5),
        "eval": val.get("stage_confidence", 0.5),
    }
    if shadow_sig and shadow_sig.get("status") != "SKIP":
        scores["exec"] = (scores["exec"] + shadow_sig.get("shadow_confidence", 0.5)) / 2

    overall = sum(scores[k] * weights[k] for k in scores)

    if critical or not val.get("overall_pass", True):
        decision = OuterLoopDecision.ABORT
    elif overall >= 0.70:
        decision = OuterLoopDecision.PROCEED
    elif overall >= 0.50:
        decision = OuterLoopDecision.GAP_FILL
    elif overall >= 0.30:
        decision = OuterLoopDecision.FULL_REPLAN
    else:
        decision = OuterLoopDecision.ABORT

    return OuterLoopResult(
        overall_confidence=overall,
        outer_loop_decision=decision,
        critical_failures=critical,
        synthesis_discipline_decision=sd_decision,   # NEW v3.24.0
        synthesis_discipline_info=sd_info,           # NEW v3.24.0
    )
