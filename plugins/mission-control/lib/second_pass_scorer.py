# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Second-pass probability scorer for DPO epistemic quality control.

Computes an additive probability score (0.0-1.0) indicating whether a DPO
would benefit from a second independent attempt. Thresholds:
  0.85+ -> auto_inject (planner only; advisory elsewhere)
  0.65+ -> advisory
  <0.65 -> none

Exit code is 0 — advisory only, never blocks execution. It is 1 only for an unknown caller folder.

Input: DPO descriptor JSON with fields:
  dpo_index (int), dpo_type (str), spec_quality (str: high|medium|low),
  prior_attempt_detected (bool), risk_score (float), downstream_dependency_count (int),
  gate_sequence (list[str]), plugin_skills_to_invoke (list[str])
"""
from __future__ import annotations

import json
import sys

_DESIGN_TYPES = {"design", "architecture", "strategy", "analysis"}

_THRESHOLD_AUTO_INJECT = 0.85
_THRESHOLD_ADVISORY = 0.65


def score_dpo(descriptor: dict) -> dict:
    """Score a DPO descriptor for second-pass benefit.

    Returns: {dpo_index, score, threshold_breached, signals_detected, mitigators, recommendation}
    """
    signals_detected: list[str] = []
    mitigators: list[str] = []
    delta = 0.0

    dpo_type = descriptor.get("dpo_type", "")
    spec_quality = descriptor.get("spec_quality", "medium")
    gate_sequence = descriptor.get("gate_sequence", [])
    plugin_skills = descriptor.get("plugin_skills_to_invoke", [])

    # --- Additive signals ---
    if dpo_type in _DESIGN_TYPES:
        signals_detected.append("design_type")
        delta += 0.30

    if descriptor.get("prior_attempt_detected", False):
        signals_detected.append("prior_attempt")
        delta += 0.30

    if spec_quality == "low":
        signals_detected.append("low_spec_quality")
        delta += 0.20

    if descriptor.get("risk_score", 0.0) >= 0.7:
        signals_detected.append("high_risk")
        delta += 0.20

    if descriptor.get("downstream_dependency_count", 0) >= 3:
        signals_detected.append("feeds_downstream")
        delta += 0.15

    # Adversarial gate check — suppress no_adversarial_gate bonus if either is present
    has_adversarial = (
        "devils-advocate" in gate_sequence
        or any("thinktank" in s for s in plugin_skills)
    )
    if not has_adversarial:
        signals_detected.append("no_adversarial_gate")
        delta += 0.10

    # --- Mitigating signals ---
    if any("thinktank:debate" in s for s in plugin_skills):
        mitigators.append("thinktank_debate")
        delta -= 0.20

    if "devils-advocate" in gate_sequence:
        mitigators.append("devils_advocate")
        delta -= 0.15

    if spec_quality == "high":
        mitigators.append("high_spec_quality")
        delta -= 0.10

    score = max(0.0, min(1.0, delta))

    if score >= _THRESHOLD_AUTO_INJECT:
        threshold_breached = "auto_inject"
    elif score >= _THRESHOLD_ADVISORY:
        threshold_breached = "advisory"
    else:
        threshold_breached = "none"

    if threshold_breached == "none":
        recommendation = "No second-pass action recommended"
    elif threshold_breached == "auto_inject":
        recommendation = "Archive prior attempt, re-run from clean slate, compare and integrate"
    else:
        recommendation = "Consider archive->re-run->compare->integrate pattern for this DPO"

    return {
        "dpo_index": descriptor.get("dpo_index", 0),
        "score": round(score, 4),
        "threshold_breached": threshold_breached,
        "signals_detected": signals_detected,
        "mitigators": mitigators,
        "recommendation": recommendation,
    }


def main() -> None:
    if len(sys.argv) < 2:
        print(json.dumps({"error": "Usage: second_pass_scorer.py '<dpo_descriptor_json>'"}))
        sys.exit(0)

    try:
        descriptor = json.loads(sys.argv[1])
    except json.JSONDecodeError as e:
        print(json.dumps({"error": f"Invalid JSON: {e}"}))
        sys.exit(0)

    result = score_dpo(descriptor)
    print(json.dumps(result, indent=2))
    sys.exit(0)


if __name__ == "__main__":
    sys.dont_write_bytecode = True  # the import writes no cache file into the plugin folder
    import caller_folder
    caller_folder.enter()
    main()
