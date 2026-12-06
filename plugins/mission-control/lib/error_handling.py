"""
Error handling and recovery for Mission Control.

Provides error detection, classification, recovery strategies, and user-friendly
error messages for all failure scenarios.

Usage:
    from lib.error_handling import (
        MissionError,
        detect_stale_progress,
        handle_agent_failure,
        handle_interruption,
        recover_from_checkpoint_rejection
    )

    # Detect stale progress
    if detect_stale_progress():
        recovery_options = get_recovery_options("stale_progress")
        # Present options to user

    # Handle agent failure
    try:
        execute_agent()
    except Exception as e:
        handle_agent_failure(e, dpo_number=1)
"""

from datetime import datetime, timedelta, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import yaml


class ErrorType(Enum):
    """Types of errors that can occur."""
    AGENT_FAILURE = "agent_failure"
    AGENT_TIMEOUT = "agent_timeout"
    USER_INTERRUPTION = "user_interruption"
    CHECKPOINT_REJECTION = "checkpoint_rejection"
    PLAN_REJECTION = "plan_rejection"
    STALE_PROGRESS = "stale_progress"
    FILE_WRITE_ERROR = "file_write_error"
    STATE_CORRUPTION = "state_corruption"
    UNKNOWN = "unknown"


class RecoveryStrategy(Enum):
    """Recovery strategies for different error types."""
    RETRY = "retry"
    SKIP = "skip"
    ABORT = "abort"
    REVISE = "revise"
    RESUME = "resume"
    DEBUG = "debug"


class MissionError(Exception):
    """
    Base exception for mission-control errors.

    Attributes:
        error_type: Classification of error
        dpo_number: DPO that failed (if applicable)
        context: Additional error context
        recovery_strategies: Available recovery options
    """

    def __init__(
        self,
        message: str,
        error_type: ErrorType = ErrorType.UNKNOWN,
        dpo_number: Optional[int] = None,
        context: Optional[Dict[str, Any]] = None,
        recovery_strategies: Optional[List[RecoveryStrategy]] = None
    ):
        super().__init__(message)
        self.error_type = error_type
        self.dpo_number = dpo_number
        self.context = context or {}
        self.recovery_strategies = recovery_strategies or []


def _parse_timestamp(ts_str: str) -> datetime:
    """Parse ISO timestamp, always returning timezone-aware datetime."""
    dt = datetime.fromisoformat(ts_str)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


class ErrorDetector:
    """
    Detects various error conditions in mission execution.

    Monitors progress files, state files, and heartbeats to detect
    failures, stale progress, and corrupted state.
    """

    def __init__(self, mission_control_dir: str = ".mission-control"):
        """
        Initialize error detector.

        Args:
            mission_control_dir: Base directory for mission control files
        """
        self.mission_control_dir = Path(mission_control_dir)

    def detect_stale_progress(
        self,
        stale_threshold_seconds: int = 120
    ) -> Tuple[bool, Optional[Dict[str, Any]]]:
        """
        Detect if progress has stalled.

        Args:
            stale_threshold_seconds: Seconds without update = stale

        Returns:
            Tuple of (is_stale, context_dict)

        Example:
            >>> detector = ErrorDetector()
            >>> is_stale, context = detector.detect_stale_progress()
            >>> if is_stale:
            ...     print(f"No updates for {context['minutes_stale']} minutes")
        """
        state_file = self.mission_control_dir / "progress-state.yaml"

        if not state_file.exists():
            return False, None

        try:
            with open(state_file, "r") as f:
                state = yaml.safe_load(f)

            last_update_str = state.get("last_update")
            if not last_update_str:
                return False, None

            last_update = _parse_timestamp(last_update_str)
            elapsed = datetime.now(timezone.utc) - last_update
            elapsed_seconds = elapsed.total_seconds()

            if elapsed_seconds > stale_threshold_seconds:
                return True, {
                    "last_update": last_update_str,
                    "elapsed_seconds": int(elapsed_seconds),
                    "minutes_stale": int(elapsed_seconds / 60),
                    "current_dpo": state.get("current_dpo"),
                    "mission_goal": state.get("mission_goal")
                }

            return False, None

        except Exception as e:
            # If we can't read state, something is wrong
            return False, {"error": str(e)}

    def detect_interrupted_session(self) -> Tuple[bool, Optional[Dict[str, Any]]]:
        """
        Detect if previous session was interrupted.

        Checks for incomplete missions based on heartbeat timestamps.

        Returns:
            Tuple of (was_interrupted, context_dict)
        """
        state_file = self.mission_control_dir / "progress-state.yaml"

        if not state_file.exists():
            return False, None

        try:
            with open(state_file, "r") as f:
                state = yaml.safe_load(f)

            # Check if there's an active mission
            current_dpo = state.get("current_dpo")
            if current_dpo is None or current_dpo == 0:
                return False, None

            # Check last update time
            last_update_str = state.get("last_update")
            if not last_update_str:
                return False, None

            last_update = _parse_timestamp(last_update_str)
            elapsed = datetime.now(timezone.utc) - last_update

            # If last update was > 30 minutes ago, likely interrupted
            if elapsed > timedelta(minutes=30):
                dpo_states = state.get("dpo_states", {})
                completed_dpos = sum(
                    1 for dpo in dpo_states.values()
                    if dpo.get("status") == "completed"
                )

                return True, {
                    "mission_id": state.get("mission_id"),
                    "mission_goal": state.get("mission_goal"),
                    "last_update": last_update_str,
                    "hours_ago": int(elapsed.total_seconds() / 3600),
                    "current_dpo": current_dpo,
                    "completed_dpos": completed_dpos,
                    "total_dpos": state.get("total_dpos")
                }

            return False, None

        except Exception:
            return False, None

    def detect_file_write_issues(self) -> Tuple[bool, Optional[Dict[str, Any]]]:
        """
        Detect if mission-control directory is not writable.

        Returns:
            Tuple of (has_issues, context_dict)
        """
        if not self.mission_control_dir.exists():
            try:
                self.mission_control_dir.mkdir(parents=True, exist_ok=True)
                return False, None
            except Exception as e:
                return True, {
                    "error": "Cannot create .mission-control directory",
                    "details": str(e),
                    "path": str(self.mission_control_dir)
                }

        # Try to write a test file
        test_file = self.mission_control_dir / ".write_test"
        try:
            test_file.write_text("test")
            test_file.unlink()
            return False, None
        except Exception as e:
            return True, {
                "error": "Directory not writable",
                "details": str(e),
                "path": str(self.mission_control_dir)
            }


class RecoveryHandler:
    """
    Handles recovery from various error conditions.

    Provides user-friendly error messages and recovery options
    for different failure scenarios.
    """

    @staticmethod
    def format_agent_failure_message(
        error: Exception,
        dpo_number: int,
        dpo_name: str
    ) -> str:
        """
        Format user-friendly message for agent failure.

        Args:
            error: The exception that occurred
            dpo_number: DPO that failed
            dpo_name: Name of failed DPO

        Returns:
            Formatted error message
        """
        return f"""⚠️ Agent Error Detected

DPO {dpo_number} ({dpo_name}) encountered an issue:
{type(error).__name__}: {str(error)}

Current state preserved in:
.mission-control/state/{{plan-id}}/execution-state.yaml

Recovery options:
[🔄 Retry DPO {dpo_number}] - Attempt this DPO again
[⏭️ Skip to DPO {dpo_number + 1}] - Mark DPO {dpo_number} as deferred
[❌ Abort mission] - Stop and review manually
[🐛 Debug mode] - Show agent logs"""

    @staticmethod
    def format_interruption_message(
        completed_dpos: int,
        total_dpos: int,
        current_dpo: int,
        current_percent: Optional[int] = None
    ) -> str:
        """
        Format message for user interruption.

        Args:
            completed_dpos: Number of completed DPOs
            total_dpos: Total number of DPOs
            current_dpo: Currently executing DPO
            current_percent: Current completion percent

        Returns:
            Formatted message
        """
        progress_info = ""
        if current_percent is not None:
            progress_info = f" (interrupted at {current_percent}%)"

        newline = "\n"
        completed_list = "".join(f"✓ DPO {i+1}" + (newline if i < completed_dpos - 1 else "") for i in range(completed_dpos))
        pending_list = "".join(f"⋯ DPO {i}: Not started{newline}" for i in range(current_dpo + 1, total_dpos + 1))

        return f"""🛑 Execution interrupted by user

Progress saved. Completed:
{completed_list}
⋯ DPO {current_dpo}: In progress{progress_info}
{pending_list}
Resume anytime with:
/mission-control:execute --resume

Or review state:
cat .mission-control/RESUME.md"""

    @staticmethod
    def format_stale_progress_message(
        minutes_stale: int,
        current_dpo: int,
        last_action: Optional[str] = None
    ) -> str:
        """
        Format message for stale progress.

        Args:
            minutes_stale: Minutes since last update
            current_dpo: Current DPO number
            last_action: Last reported action

        Returns:
            Formatted message
        """
        last_action_info = f"\\nLast action: {last_action}" if last_action else ""

        return f"""⚠️ Agent appears stuck or crashed

Last activity: {minutes_stale} minutes ago
Current DPO: {current_dpo}{last_action_info}

Options:
[⏳ Wait 2 more minutes] - Agent may still be working
[🔄 Restart agent] - Kill and restart current DPO
[❌ Abort mission] - Stop and review"""

    @staticmethod
    def format_checkpoint_rejection_message(dpo_number: int, dpo_name: str) -> str:
        """
        Format message for checkpoint rejection.

        Args:
            dpo_number: DPO that was rejected
            dpo_name: Name of rejected DPO

        Returns:
            Formatted message
        """
        return f"""🔄 Revising DPO {dpo_number}: {dpo_name}

What would you like to adjust?

[🎯 Change approach] - Modify methodology
[📊 Add more detail] - Increase thoroughness
[⏭️ Skip this DPO] - Mark as deferred, move on
[✏️ Provide guidance] - Give specific instructions"""

    @staticmethod
    def format_file_write_error_message(error_details: str, path: str) -> str:
        """
        Format message for file write errors.

        Args:
            error_details: Error details
            path: Path that failed

        Returns:
            Formatted message
        """
        return f"""⚠️ Unable to write progress files

Permissions issue detected:
{path}

Error: {error_details}

Mission Control cannot operate without file tracking.

Fix: chmod +w {path}
Then retry: /mission-control:execute --resume"""


def handle_agent_failure(
    error: Exception,
    dpo_number: int,
    dpo_name: str,
    mission_control_dir: str = ".mission-control"
) -> Dict[str, Any]:
    """
    Handle agent failure with recovery options.

    Args:
        error: The exception that occurred
        dpo_number: DPO that failed
        dpo_name: Name of failed DPO
        mission_control_dir: Mission control directory

    Returns:
        Dict with error info and recovery options

    Example:
        >>> try:
        ...     execute_agent()
        ... except Exception as e:
        ...     result = handle_agent_failure(e, 1, "Discovery")
        ...     print(result["message"])
    """
    handler = RecoveryHandler()
    message = handler.format_agent_failure_message(error, dpo_number, dpo_name)

    return {
        "error_type": ErrorType.AGENT_FAILURE.value,
        "message": message,
        "dpo_number": dpo_number,
        "dpo_name": dpo_name,
        "error_details": str(error),
        "recovery_options": [
            {"label": f"Retry DPO {dpo_number}", "action": "retry"},
            {"label": f"Skip to DPO {dpo_number + 1}", "action": "skip"},
            {"label": "Abort mission", "action": "abort"},
            {"label": "Debug mode", "action": "debug"}
        ]
    }


def handle_interruption(
    completed_dpos: int,
    total_dpos: int,
    current_dpo: int,
    current_percent: Optional[int] = None
) -> Dict[str, Any]:
    """
    Handle user interruption (Ctrl+C).

    Args:
        completed_dpos: Number of completed DPOs
        total_dpos: Total DPOs
        current_dpo: Current DPO number
        current_percent: Current completion percent

    Returns:
        Dict with interruption info

    Example:
        >>> result = handle_interruption(1, 3, 2, 40)
        >>> print(result["message"])
    """
    handler = RecoveryHandler()
    message = handler.format_interruption_message(
        completed_dpos, total_dpos, current_dpo, current_percent
    )

    return {
        "error_type": ErrorType.USER_INTERRUPTION.value,
        "message": message,
        "completed_dpos": completed_dpos,
        "total_dpos": total_dpos,
        "current_dpo": current_dpo,
        "can_resume": True
    }


def handle_stale_progress(
    minutes_stale: int,
    current_dpo: int,
    last_action: Optional[str] = None
) -> Dict[str, Any]:
    """
    Handle stale progress detection.

    Args:
        minutes_stale: Minutes since last update
        current_dpo: Current DPO
        last_action: Last reported action

    Returns:
        Dict with stale progress info

    Example:
        >>> result = handle_stale_progress(5, 2, "Analyzing files")
        >>> print(result["message"])
    """
    handler = RecoveryHandler()
    message = handler.format_stale_progress_message(
        minutes_stale, current_dpo, last_action
    )

    return {
        "error_type": ErrorType.STALE_PROGRESS.value,
        "message": message,
        "minutes_stale": minutes_stale,
        "current_dpo": current_dpo,
        "recovery_options": [
            {"label": "Wait 2 more minutes", "action": "wait"},
            {"label": "Restart agent", "action": "restart"},
            {"label": "Abort mission", "action": "abort"}
        ]
    }


def detect_and_offer_recovery(
    mission_control_dir: str = ".mission-control"
) -> Optional[Dict[str, Any]]:
    """
    Detect errors and offer recovery options.

    Runs all error detectors and returns first detected issue.

    Args:
        mission_control_dir: Mission control directory

    Returns:
        Dict with error info or None if no errors

    Example:
        >>> recovery = detect_and_offer_recovery()
        >>> if recovery:
        ...     print(recovery["message"])
        ...     # Present recovery options to user
    """
    detector = ErrorDetector(mission_control_dir)

    # Check for interrupted session
    is_interrupted, context = detector.detect_interrupted_session()
    if is_interrupted:
        return {
            "error_type": ErrorType.USER_INTERRUPTION.value,
            "message": f"""🔍 Detected interrupted mission from previous session

Mission: {context['mission_goal']}
Last activity: {context['hours_ago']} hours ago
Progress: {context['completed_dpos']}/{context['total_dpos']} DPOs completed

Quick summary: .mission-control/RESUME.md
Full state: .mission-control/state/{{plan-id}}/execution-state.yaml

Would you like to resume this mission?
[▶️ Resume from checkpoint] [🆕 Start fresh] [📖 Review state first]""",
            "context": context,
            "can_resume": True
        }

    # Check for stale progress
    is_stale, context = detector.detect_stale_progress()
    if is_stale:
        return handle_stale_progress(
            context["minutes_stale"],
            context["current_dpo"]
        )

    # Check for file write issues
    has_issues, context = detector.detect_file_write_issues()
    if has_issues:
        handler = RecoveryHandler()
        return {
            "error_type": ErrorType.FILE_WRITE_ERROR.value,
            "message": handler.format_file_write_error_message(
                context["details"],
                context["path"]
            ),
            "context": context
        }

    return None
