# lib/product_checkpoints.py
import re
from dataclasses import dataclass
from enum import Enum
from typing import Any, Dict, Optional

from mission_state import DPO


class PivotDecision(Enum):
    """Pivot decision options."""
    CONTINUE = "continue"
    PIVOT = "pivot"
    PERSEVERE = "persevere"
    ABORT = "abort"

class LaunchDecision(Enum):
    """Launch readiness decision options."""
    LAUNCH_NOW = "launch_now"
    DELAY_LAUNCH = "delay_launch"
    EXTEND_BETA = "extend_beta"

@dataclass
class CheckpointResult:
    """Result of checkpoint handling."""
    checkpoint_type: str  # "pivot_decision", "launch_readiness"
    decision: Any  # PivotDecision or LaunchDecision
    reasoning: Optional[str] = None
    action: Optional[str] = None

class CheckpointHandler:
    """Handles product-specific checkpoints with control-mode awareness."""

    def __init__(self, control_mode: str = "control"):
        """
        Initialize checkpoint handler.

        Args:
            control_mode: "control", "yolo", or "milestone"

        Note:
            Control-mode differentiation will be implemented in a future phase.
            Currently all modes use interactive decision-making with user prompts.
            Future: control=always ask, yolo=auto-proceed, milestone=notify
        """
        self.control_mode = control_mode

    def should_trigger_pivot_checkpoint(self, dpo: DPO, context: Dict[str, Any]) -> bool:
        """
        Determine if pivot checkpoint should be triggered.

        Triggered when:
        - Validation DPO outcome not met
        - Actual results significantly below target
        """
        if "validation" not in dpo.pathway.lower():
            return False

        # Parse target and actual from context
        target_str = context.get("target", "")
        actual_str = context.get("actual", "")

        # Simple heuristic: if actual is mentioned as low, trigger
        if "signups" in target_str.lower() and "signups" in actual_str.lower():
            # Extract numbers (simple regex)
            target_match = re.search(r'(\d+)', target_str)
            actual_match = re.search(r'(\d+)', actual_str)

            if target_match and actual_match:
                target = int(target_match.group(1))
                actual = int(actual_match.group(1))

                # Trigger if actual < 50% of target
                if actual < (target * 0.5):
                    return True

        return False

    def handle_pivot_checkpoint(
        self,
        dpo: DPO,
        context: Dict[str, Any]
    ) -> CheckpointResult:
        """
        Handle pivot decision checkpoint.

        Args:
            dpo: Validation DPO
            context: Validation results context

        Returns:
            CheckpointResult with user's pivot decision
        """
        # In real implementation, this would use AskUserQuestion tool
        # For now, use mock function (injected in tests)
        decision = ask_user_decision(
            checkpoint_type="pivot",
            context=context,
            control_mode=self.control_mode
        )

        # Determine action based on decision
        action = None
        if decision == PivotDecision.PIVOT:
            action = "Re-plan from DPO 1 with new concept"
        elif decision == PivotDecision.PERSEVERE:
            action = "Modify next DPO with learnings"
        elif decision == PivotDecision.ABORT:
            action = "Abort mission"
        elif decision == PivotDecision.CONTINUE:
            action = "Continue to next DPO"

        return CheckpointResult(
            checkpoint_type="pivot_decision",
            decision=decision,
            action=action
        )

    def handle_launch_readiness_checkpoint(
        self,
        dpo: DPO,
        checklist: list[Dict[str, Any]]
    ) -> CheckpointResult:
        """
        Handle launch readiness checkpoint.

        Args:
            dpo: Launch preparation DPO
            checklist: List of checks with results

        Returns:
            CheckpointResult with launch decision
        """
        # Check if all items passed
        all_passed = all(check["passed"] for check in checklist)

        if all_passed:
            return CheckpointResult(
                checkpoint_type="launch_readiness",
                decision=LaunchDecision.LAUNCH_NOW,
                reasoning="All checks passed"
            )

        # Find failed checks
        failed_checks = [check["check"] for check in checklist if not check["passed"]]

        # In real implementation, would ask user: delay vs extend beta
        # For now, default to delay
        return CheckpointResult(
            checkpoint_type="launch_readiness",
            decision=LaunchDecision.DELAY_LAUNCH,
            reasoning=f"Failed checks: {', '.join(failed_checks)}",
            action="Address blocking issues before launch"
        )

def ask_user_decision(checkpoint_type: str, context: Dict, control_mode: str):
    """
    Ask user for checkpoint decision (stub).

    In real implementation, this would use AskUserQuestion tool.
    For testing, this is mocked.
    """
    # Stub implementation
    return PivotDecision.CONTINUE
