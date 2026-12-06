"""Discovery phase state machine for mission lifecycle management.

This module provides a deterministic state machine specifically for managing the
discovery phase of mission lifecycle through Phase 0 Foundation enhancements.
It validates transitions and tracks history.

Note: This is separate from execution state validation (state_validator.py).
This state machine focuses on discovery phase states (DISCOVERING, DISCOVERED, etc.),
while execution state tracking handles task-level execution states.
"""

from typing import Dict, List

from time_utils import utc_now_iso

# All possible mission states
STATES = [
    "INITIATED",
    "DISCOVERING",
    "DISCOVERED",
    "READY",
    "EXECUTING",
    "CHECKPOINT",
    "REASSESSING",
    "COMPLETED",
    "CANCELLED",
    "FAILED",
]


# Valid transitions map: state -> list of allowed next states
VALID_TRANSITIONS = {
    "INITIATED": ["DISCOVERING", "CANCELLED"],
    "DISCOVERING": ["DISCOVERED", "FAILED", "CANCELLED"],
    "DISCOVERED": ["READY", "REASSESSING", "CANCELLED"],
    "READY": ["EXECUTING", "REASSESSING", "CANCELLED"],
    "EXECUTING": ["CHECKPOINT", "COMPLETED", "FAILED", "CANCELLED"],
    "CHECKPOINT": ["REASSESSING", "EXECUTING", "COMPLETED", "CANCELLED"],
    "REASSESSING": ["READY", "DISCOVERING", "FAILED", "CANCELLED"],
    "COMPLETED": [],  # Terminal state
    "CANCELLED": [],  # Terminal state
    "FAILED": ["REASSESSING", "CANCELLED"],  # Can retry through reassessment
}


class InvalidStateTransition(Exception):
    """Raised when attempting an invalid state transition."""

    def __init__(self, from_state: str, to_state: str):
        self.from_state = from_state
        self.to_state = to_state
        super().__init__(
            f"Invalid transition from '{from_state}' to '{to_state}'. "
            f"Allowed transitions from '{from_state}': "
            f"{VALID_TRANSITIONS.get(from_state, [])}"
        )


class DiscoveryStateMachine:
    """Discovery phase state machine for managing mission lifecycle.

    Validates state transitions according to VALID_TRANSITIONS map and
    maintains a complete history of all state changes with timestamps.

    This state machine handles discovery phase lifecycle states and is
    separate from execution state validation.
    """

    def __init__(self, initial_state: str = "INITIATED"):
        """Initialize state machine.

        Args:
            initial_state: Starting state (default: INITIATED)

        Raises:
            ValueError: If initial_state is not a valid state
        """
        if initial_state not in STATES:
            raise ValueError(
                f"Invalid initial state '{initial_state}'. Valid states: {STATES}"
            )

        self.current_state = initial_state
        self.history: List[Dict[str, str]] = [
            {
                "from_state": None,
                "to_state": initial_state,
                "timestamp": utc_now_iso(),
            }
        ]

    def can_transition_to(self, state: str) -> bool:
        """Check if transition to given state is valid.

        Args:
            state: Target state to check

        Returns:
            True if transition is allowed, False otherwise
        """
        if state not in STATES:
            return False
        return state in VALID_TRANSITIONS.get(self.current_state, [])

    def transition_to(self, new_state: str) -> None:
        """Transition to a new state.

        Args:
            new_state: Target state to transition to

        Raises:
            InvalidStateTransition: If the transition is not allowed
        """
        if not self.can_transition_to(new_state):
            raise InvalidStateTransition(self.current_state, new_state)

        # Record transition in history
        self.history.append(
            {
                "from_state": self.current_state,
                "to_state": new_state,
                "timestamp": utc_now_iso(),
            }
        )

        # Update current state
        self.current_state = new_state

    def get_history(self) -> List[Dict[str, str]]:
        """Get complete transition history.

        Returns:
            List of transition records with from_state, to_state, and timestamp
        """
        return self.history.copy()

    def is_terminal(self) -> bool:
        """Check if current state is terminal (no valid transitions).

        Returns:
            True if in a terminal state (COMPLETED, CANCELLED)
        """
        return len(VALID_TRANSITIONS.get(self.current_state, [])) == 0
