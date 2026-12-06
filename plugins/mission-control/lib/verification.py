# lib/verification.py
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional

from dpo_path_resolver import resolve_dpo_dir
from mission_state import DPO


@dataclass
class VerificationResult:
    """Result of DPO verification."""
    passed: bool
    method: str  # "command_output", "metrics_based", "manual", "hybrid", "not_configured"
    quality: str  # "automated", "manual", "hybrid"
    failure_reason: Optional[str] = None
    metrics_results: Optional[Dict[str, Any]] = None

    def to_dict(self) -> dict:
        """Convert to JSON-serializable dict."""
        result: dict = {
            "passed": self.passed,
            "method": self.method,
            "quality": self.quality,
        }
        if self.failure_reason is not None:
            result["failure_reason"] = self.failure_reason
        if self.metrics_results is not None:
            result["metrics_results"] = self.metrics_results
        return result


class VerificationExecutor:
    """Executes DPO verification with graceful degradation."""

    def verify(self, dpo: DPO, plugins: Optional[Dict[str, Any]] = None) -> VerificationResult:
        """
        Verify DPO outcome using specified verification method.

        Args:
            dpo: DPO to verify
            plugins: Dict of available plugins (for metrics-based verification)

        Returns:
            VerificationResult
        """
        if dpo.verification is None:
            return VerificationResult(
                passed=True,
                method="not_configured",
                quality="automated",
            )

        verification = dpo.verification
        method = verification.get("method")

        if method == "metrics_based":
            return self._verify_metrics_based(dpo, verification, plugins or {})
        elif method == "manual":
            return self._verify_manual(dpo, verification)
        elif method == "hybrid":
            return self._verify_hybrid(dpo, verification, plugins or {})
        elif method == "command_output":
            return self._verify_command_output(dpo, verification)
        else:
            raise ValueError(f"Unknown verification method: {method}")

    def _verify_metrics_based(
        self,
        dpo: DPO,
        verification: Dict[str, Any],
        plugins: Dict[str, Any]
    ) -> VerificationResult:
        """Verify using metrics from analytics plugin."""

        # Validate configuration
        if "metrics_source" not in verification:
            raise ValueError("metrics_based verification requires 'metrics_source' field")
        if "metrics_criteria" not in verification:
            raise ValueError("metrics_based verification requires 'metrics_criteria' field")

        source = verification["metrics_source"]
        criteria = verification["metrics_criteria"]

        if not criteria:
            raise ValueError("metrics_criteria cannot be empty")

        # Validate each criterion
        for i, criterion in enumerate(criteria):
            if "metric" not in criterion:
                raise ValueError(f"Criterion {i} missing 'metric' field")
            if "threshold" not in criterion:
                raise ValueError(f"Criterion {i} missing 'threshold' field")

        # Check if plugin available
        if source not in plugins:
            # Graceful degradation: fall back to manual
            print(f"Warning: Plugin '{source}' not available. Falling back to manual verification.")
            return self._verify_manual(dpo, {
                "manual_question": f"Confirm metrics criteria met: {criteria}",
                "manual_guidance": f"Check your {source} dashboard manually"
            })

        plugin = plugins[source]

        # Query metrics from plugin
        metrics_names = [criterion["metric"] for criterion in criteria]
        metrics_results = plugin.query_metrics(metrics_names)

        # Evaluate criteria
        for criterion in criteria:
            metric_name = criterion["metric"]
            threshold = criterion["threshold"]
            actual_value = metrics_results.get(metric_name)

            # Check if metric value is missing
            if actual_value is None:
                return VerificationResult(
                    passed=False,
                    method="metrics_based",
                    quality="automated",
                    failure_reason=f"{metric_name} not found in metrics results",
                    metrics_results=metrics_results
                )

            # Validate and coerce metric value to float
            try:
                actual_value = float(actual_value)
            except (TypeError, ValueError):
                return VerificationResult(
                    passed=False,
                    method="metrics_based",
                    quality="automated",
                    failure_reason=f"{metric_name} has invalid type: {type(actual_value).__name__} (expected numeric)",
                    metrics_results=metrics_results
                )

            try:
                if not self._meets_threshold(actual_value, threshold):
                    return VerificationResult(
                        passed=False,
                        method="metrics_based",
                        quality="automated",
                        failure_reason=f"{metric_name} = {actual_value} does not meet {threshold}",
                        metrics_results=metrics_results
                    )
            except ValueError as e:
                return VerificationResult(
                    passed=False,
                    method="metrics_based",
                    quality="automated",
                    failure_reason=f"Configuration error: {e}",
                    metrics_results=metrics_results
                )

        return VerificationResult(
            passed=True,
            method="metrics_based",
            quality="automated",
            metrics_results=metrics_results
        )

    def _meets_threshold(self, actual_value: float, threshold: str) -> bool:
        """Evaluate if actual value meets threshold.

        Supported threshold formats:
        - "> 100" - Greater than
        - ">= 100" - Greater than or equal
        - "< 50" - Less than
        - "<= 50" - Less than or equal
        - Decimals supported: "> 12.5"
        - Negative numbers supported: "> -100"
        - Whitespace flexible: ">100", "> 100", ">  100" all valid

        NOT supported:
        - Scientific notation (e.g., "> 1e9") - use decimal instead
        - Percentages (e.g., "> 1%") - use decimal (e.g., "> 0.01")

        Args:
            actual_value: The metric value to evaluate (must be numeric)
            threshold: Threshold string (e.g., "> 100")

        Returns:
            True if threshold met, False otherwise

        Raises:
            ValueError: If threshold format is invalid or contains unsupported notation
        """
        # Reject percentage thresholds (not supported yet)
        if '%' in threshold:
            raise ValueError("Percentage thresholds not supported. Use decimal (e.g., '> 0.01' instead of '> 1%')")

        # Reject scientific notation (would be silently misinterpreted)
        if 'e' in threshold.lower():
            raise ValueError(f"Scientific notation not supported. Use decimal notation instead of '{threshold}'")

        import re
        match = re.match(r'([><]=?)\s*(-?\d+(?:\.\d+)?)', threshold)
        if not match:
            raise ValueError(f"Invalid threshold format: '{threshold}'. Expected format: '> 100', '<= 50.5', etc.")

        operator, target = match.groups()
        target = float(target)

        if operator == ">":
            return actual_value > target
        elif operator == ">=":
            return actual_value >= target
        elif operator == "<":
            return actual_value < target
        elif operator == "<=":
            return actual_value <= target

        return False

    def _verify_manual(self, dpo: DPO, verification: Dict[str, Any]) -> VerificationResult:
        """Verify using manual user confirmation (stub for now)."""
        # In real implementation, this would ask user via AskUserQuestion tool
        # For testing, we'll return a placeholder
        return VerificationResult(
            passed=True,  # Assume user confirms
            method="manual",
            quality="manual"
        )

    def _verify_hybrid(self, dpo: DPO, verification: Dict[str, Any], plugins: Dict[str, Any]) -> VerificationResult:
        """Verify using hybrid automated + manual checks (stub for now)."""
        return VerificationResult(
            passed=True,
            method="hybrid",
            quality="hybrid"
        )

    def _verify_command_output(self, dpo: DPO, verification: Dict[str, Any]) -> VerificationResult:
        """Verify using command output (existing SDLC method, stub for now)."""
        return VerificationResult(
            passed=True,
            method="command_output",
            quality="automated"
        )

    def run_and_write(
        self,
        dpo: "DPO",
        mission_dir: Path,
        plugins: Optional[Dict[str, Any]] = None,
    ) -> VerificationResult:
        """Run verification and write result to dpo-{N}/stages/execute/verification_result.json.

        Per ADR-023 the canonical per-DPO stage artifact path is
        `{mission_dir}/dpo-{N}/stages/{stage}/`. verification_result.json is an
        execute-stage artifact consumed by the validate-stage eval-agent, so it
        is written under `stages/execute/`.

        Args:
            dpo: DPO to verify
            mission_dir: Absolute path to .mission-NNN/ directory
            plugins: Dict of available plugins (for metrics-based verification)

        Returns:
            VerificationResult (also written to filesystem)
        """
        result = self.verify(dpo, plugins)
        execute_dir = resolve_dpo_dir(mission_dir, dpo.id) / "stages" / "execute"
        execute_dir.mkdir(parents=True, exist_ok=True)
        (execute_dir / "verification_result.json").write_text(
            json.dumps(result.to_dict(), indent=2)
        )
        return result
