# lib/quality_gate_output_writer.py
"""Validates structured JSON outputs from quality gate agents before aggregation."""
from __future__ import annotations


class QualityGateOutputError(ValueError):
    pass


def _check_range(value: float, field: str) -> None:
    if not (0.0 <= value <= 1.0):
        raise QualityGateOutputError(f"Field '{field}' must be in range 0.0-1.0, got {value}")


def _require(data: dict, *fields: str) -> None:
    for f in fields:
        if f not in data:
            raise QualityGateOutputError(f"Required field '{f}' missing from output")


def validate_failure_analysis(data: dict) -> bool:
    """Validate failure_analysis.json from sim-agent (Layer 2)."""
    _require(data, "dpo_id", "risk_score", "simulation_confidence", "proceed_recommendation")
    _check_range(data["simulation_confidence"], "simulation_confidence")
    _check_range(data["risk_score"], "risk_score")
    return True


def validate_dod_eval(data: dict) -> bool:
    """Validate dod_eval.json from eval-agent (Layer 5b)."""
    _require(data, "dpo_id", "overall_pass", "confidence")
    _check_range(data["confidence"], "confidence")
    return True


def validate_test_results(data: dict) -> bool:
    """Validate test_results.json from shadow-agent (Layer 3)."""
    _require(data, "dpo_id", "shadow_confidence")
    _check_range(data["shadow_confidence"], "shadow_confidence")
    if "tests_run" in data and "tests_passed" in data:
        if data["tests_passed"] > data["tests_run"]:
            raise QualityGateOutputError(
                f"tests_passed ({data['tests_passed']}) > tests_run ({data['tests_run']})"
            )
    return True
