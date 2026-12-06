"""Non-blocking routing telemetry writer.

Writes structured events to .mission-NNN/routing-telemetry.jsonl.
Exceptions are caught and logged to stderr + telemetry-errors.log; never propagated.

F4 Event Catalog (ADR-025, I-M1) — model_tier dispatch telemetry
-----------------------------------------------------------------
These events are emitted by the orchestrator and wave-orchestrator during F4
per-DPO model tier dispatch. All events share the common fields: ``event``,
``ts`` (ISO-8601 UTC), and ``mission_dir``.

``dpo_dispatch_resolved``
    Fired once per DPO when the orchestrator resolves its ``model_tier`` from the
    DPO descriptor (or applies the "sonnet" fallback). Payload fields:
    - ``dpo_index`` (int): DPO identifier
    - ``model_tier`` (str): resolved tier — "haiku" | "sonnet" | "opus"
    - ``source`` (str): "descriptor" | "fallback"

``wave_dispatch_started``
    Fired when the orchestrator dispatches a wave of size ≥ 2 to wave-orchestrator.
    Payload fields:
    - ``wave_number`` (int): 1-based wave index
    - ``wave_dpos`` (list[int]): DPO IDs in the wave
    - ``wave_model_tiers`` (dict[str, str]): dpo_index → model_tier mapping

``child_dispatch_resolved``
    Fired inside wave-orchestrator once per child DPO, just before the Task call.
    Payload fields:
    - ``wave_number`` (int): parent wave index
    - ``dpo_index`` (int): child DPO identifier
    - ``model_tier`` (str): tier forwarded to this child's dpo-worker
    - ``source`` (str): "wave_model_tiers" | "fallback"

``dispatch_tier_fallback``
    Fired whenever the "sonnet" fallback is applied (missing ``model_tier`` in
    descriptor or missing ``wave_model_tiers`` from parent). Payload fields:
    - ``dpo_index`` (int): DPO that triggered the fallback
    - ``context`` (str): "orchestrator" | "wave_orchestrator"
    - ``reason`` (str): human-readable explanation

``adapter_tier_dispatch``
    Fired once per mission-adapter dispatch when the orchestrator derives the
    adapter's own tier via derive_adapter_tier (ADR-059). Payload fields:
    - ``dpo_index`` (int): DPO whose completion triggered this adapter dispatch
    - ``base`` (str): base tier before risk escalation — "sonnet" | "opus"
    - ``adapter_tier`` (str): final dispatched tier — "sonnet" | "opus"
    - ``escalated`` (bool): whether a risk signal escalated base -> opus
    - ``signals`` (list[str]): which of
      ["R1_incomplete", "R2_gate_block", "R3_risk_score"] fired
    - ``source`` (str): "derived" | "fallback"
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from time_utils import utc_now_iso


def _log_warning(mission_dir: Path, msg: str) -> None:
    try:
        sys.stderr.write(f"[routing_telemetry] {msg}\n")
    except Exception:
        pass
    try:
        err_log = mission_dir / "telemetry-errors.log"
        with open(err_log, "a") as f:
            f.write(f"{utc_now_iso()} {msg}\n")
    except Exception:
        pass


def emit(mission_dir: Path, event: str, **payload) -> None:
    """Write one JSONL event. Never raises."""
    try:
        mission_dir.mkdir(parents=True, exist_ok=True)
        record = {"event": event, "ts": utc_now_iso(), **payload}
        line = json.dumps(record, default=str, separators=(",", ":"))
        telemetry_file = mission_dir / "routing-telemetry.jsonl"
        with open(telemetry_file, "a") as f:
            f.write(line + "\n")
    except Exception as e:
        _log_warning(mission_dir, f"emit({event}) failed: {e}")
