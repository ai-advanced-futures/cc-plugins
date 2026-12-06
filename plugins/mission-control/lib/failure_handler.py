"""Plugin failure handling with control mode awareness.

This module implements different failure strategies based on control mode:
- YOLO: Automatically try first fallback, ask user if none available
- Control: Always ask user (pauses execution for confirmation)
- Milestone: Auto-fallback + notify at next checkpoint

All failure handling is logged to mission state for audit trail.
"""

from dataclasses import dataclass
from typing import Any, Dict, List, Optional

# Action constants to avoid magic strings
ACTION_TRY_FALLBACK = "try_fallback"
ACTION_ASK_USER = "ask_user"
ACTION_NOTIFY_CHECKPOINT = "notify_checkpoint"


@dataclass
class FailureResolution:
    """Result of handling a plugin failure.

    Attributes:
        action: What action to take ("try_fallback", "ask_user", "notify_checkpoint")
        fallback_plugin: Plugin ID to try next (if action is try_fallback)
        logged_event: Event data to log to mission state
    """
    action: str
    fallback_plugin: Optional[str]
    logged_event: Dict[str, Any]


class FailureHandler:
    """Handles plugin failures based on control mode.

    Provides different strategies for different control modes:
    - YOLO: Auto-fallback with first alternative
    - Control: Always ask user (pauses execution)
    - Milestone: Auto-fallback + notify at checkpoint
    """

    def _normalize_control_mode(self, mode: str) -> str:
        """Normalize control_mode to lowercase simple token.

        Accepts all three formats:
        - Schema format: 'yolo_mode', 'full_control', 'milestone_review'
        - Legacy uppercase: 'YOLO', 'Control', 'Milestone'
        - Simple lowercase: 'yolo', 'control', 'milestone'

        Returns: 'yolo', 'control', or 'milestone'
        """
        mode_lower = mode.lower()
        mapping = {
            "yolo_mode": "yolo",
            "full_control": "control",
            "milestone_review": "milestone",
            "yolo": "yolo",
            "control": "control",
            "milestone": "milestone",
        }
        return mapping.get(mode_lower, "control")  # default to most restrictive

    def handle_failure(
        self,
        plugin_id: str,
        error_message: str,
        fallback_plugins: List[str],
        control_mode: str
    ) -> FailureResolution:
        """Handle a plugin failure according to control mode.

        Args:
            plugin_id: ID of the plugin that failed
            error_message: Error message from the failed plugin
            fallback_plugins: List of fallback plugin IDs (in priority order)
            control_mode: Current control mode. Accepts schema format
                ("yolo_mode", "full_control", "milestone_review"), legacy
                uppercase ("YOLO", "Control", "Milestone"), or simple
                lowercase ("yolo", "control", "milestone").

        Returns:
            FailureResolution with action to take and event to log
        """
        control_mode = self._normalize_control_mode(control_mode)
        if control_mode == "yolo":
            return self._handle_yolo_mode(plugin_id, error_message, fallback_plugins)
        elif control_mode == "control":
            return self._handle_control_mode(plugin_id, error_message, fallback_plugins)
        elif control_mode == "milestone":
            return self._handle_milestone_mode(plugin_id, error_message, fallback_plugins)
        # _normalize_control_mode() guarantees one of the three values above

    def _handle_yolo_mode(
        self,
        plugin_id: str,
        error_message: str,
        fallback_plugins: List[str]
    ) -> FailureResolution:
        """Handle failure in YOLO mode.

        YOLO mode automatically tries the first fallback plugin if available.
        If no fallbacks exist, it asks the user.

        Args:
            plugin_id: ID of the plugin that failed
            error_message: Error message from the failed plugin
            fallback_plugins: List of fallback plugin IDs

        Returns:
            FailureResolution with appropriate action
        """
        has_fallback = len(fallback_plugins) > 0

        if has_fallback:
            return FailureResolution(
                action=ACTION_TRY_FALLBACK,
                fallback_plugin=fallback_plugins[0],
                logged_event={
                    "control_mode": "YOLO",
                    "plugin_id": plugin_id,
                    "error": error_message,
                    "had_fallback": True,
                    "fallback_used": fallback_plugins[0]
                }
            )
        else:
            return FailureResolution(
                action=ACTION_ASK_USER,
                fallback_plugin=None,
                logged_event={
                    "control_mode": "YOLO",
                    "plugin_id": plugin_id,
                    "error": error_message,
                    "had_fallback": False
                }
            )

    def _handle_control_mode(
        self,
        plugin_id: str,
        error_message: str,
        fallback_plugins: List[str]
    ) -> FailureResolution:
        """Handle failure in Control mode.

        Control mode always asks the user before taking any action,
        regardless of whether fallbacks are available.

        Args:
            plugin_id: ID of the plugin that failed
            error_message: Error message from the failed plugin
            fallback_plugins: List of fallback plugin IDs

        Returns:
            FailureResolution with ask_user action
        """
        has_fallback = len(fallback_plugins) > 0

        return FailureResolution(
            action=ACTION_ASK_USER,
            fallback_plugin=None,
            logged_event={
                "control_mode": "Control",
                "plugin_id": plugin_id,
                "error": error_message,
                "had_fallback": has_fallback
            }
        )

    def _handle_milestone_mode(
        self,
        plugin_id: str,
        error_message: str,
        fallback_plugins: List[str]
    ) -> FailureResolution:
        """Handle failure in Milestone mode.

        Milestone mode behaves like YOLO (auto-fallback if available),
        but uses notify_checkpoint action to alert user at next checkpoint.

        Args:
            plugin_id: ID of the plugin that failed
            error_message: Error message from the failed plugin
            fallback_plugins: List of fallback plugin IDs

        Returns:
            FailureResolution with appropriate action
        """
        has_fallback = len(fallback_plugins) > 0

        if has_fallback:
            return FailureResolution(
                action=ACTION_NOTIFY_CHECKPOINT,
                fallback_plugin=fallback_plugins[0],
                logged_event={
                    "control_mode": "Milestone",
                    "plugin_id": plugin_id,
                    "error": error_message,
                    "had_fallback": True,
                    "fallback_used": fallback_plugins[0]
                }
            )
        else:
            return FailureResolution(
                action=ACTION_ASK_USER,
                fallback_plugin=None,
                logged_event={
                    "control_mode": "Milestone",
                    "plugin_id": plugin_id,
                    "error": error_message,
                    "had_fallback": False
                }
            )
