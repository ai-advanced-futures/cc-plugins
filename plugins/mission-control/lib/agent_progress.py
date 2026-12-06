"""
Agent progress reporting integration helpers.

Provides high-level wrappers and context managers for agents to easily
integrate progress reporting without manual state management.

Usage in agents:
    from lib.agent_progress import AgentProgress, with_dpo_tracking

    # Method 1: Context manager
    with AgentProgress("mission-001", "Analyze code", total_dpos=3) as progress:
        progress.start_dpo(1, "Code Analysis", estimated_seconds=120)
        progress.update("Reading files...", percent=10)
        # ... do work ...
        progress.complete_dpo(actual_seconds=115, cost=0.10)

    # Method 2: Decorator
    @with_dpo_tracking(dpo_number=1, dpo_name="Analysis")
    def analyze_code():
        # Agent implementation
        pass
"""

import time
from contextlib import contextmanager
from functools import wraps
from typing import Any, Callable, Optional

from progress_reporter import (
    complete_dpo,
    heartbeat,
    init_progress,
    report_progress,
)


class AgentProgress:
    """
    High-level progress tracking for agents.

    Manages progress reporting lifecycle for a mission, providing
    convenient methods for agents to report their progress.

    Example:
        >>> with AgentProgress("mission-001", "Analyze code", 3) as progress:
        ...     progress.start_dpo(1, "Analysis", 120)
        ...     progress.update("Reading files", percent=10)
        ...     progress.complete_dpo(115, 0.10)
    """

    def __init__(
        self,
        mission_id: str,
        mission_goal: str,
        total_dpos: int,
        auto_heartbeat: bool = True,
        heartbeat_interval: int = 30
    ):
        """
        Initialize agent progress tracker.

        Args:
            mission_id: Unique mission identifier
            mission_goal: User's stated goal
            total_dpos: Total number of DPOs in plan
            auto_heartbeat: Whether to send automatic heartbeats
            heartbeat_interval: Seconds between heartbeats
        """
        self.mission_id = mission_id
        self.mission_goal = mission_goal
        self.total_dpos = total_dpos
        self.auto_heartbeat = auto_heartbeat
        self.heartbeat_interval = heartbeat_interval

        self.current_dpo: Optional[int] = None
        self.current_dpo_name: Optional[str] = None
        self.dpo_start_time: Optional[float] = None
        self.last_heartbeat: Optional[float] = None

    def __enter__(self):
        """Context manager entry."""
        init_progress(self.mission_id, self.mission_goal, self.total_dpos)
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        # If we're in a DPO and it wasn't completed, complete it now
        if self.current_dpo is not None and self.dpo_start_time is not None:
            duration = int(time.time() - self.dpo_start_time)
            # Estimate cost based on duration (rough estimate)
            cost = duration / 60 * 0.05
            self.complete_dpo(duration, cost)

    def start_dpo(
        self,
        dpo_number: int,
        dpo_name: str,
        estimated_seconds: int,
        initial_action: str = "Starting..."
    ):
        """
        Start tracking a DPO.

        Args:
            dpo_number: DPO sequence number
            dpo_name: Human-readable DPO name
            estimated_seconds: Estimated duration
            initial_action: Initial action message
        """
        self.current_dpo = dpo_number
        self.current_dpo_name = dpo_name
        self.dpo_start_time = time.time()
        self.last_heartbeat = time.time()

        report_progress(
            dpo_number=dpo_number,
            dpo_name=dpo_name,
            step=f"{dpo_number}.0",
            action=initial_action,
            percent_complete=0
        )

    def update(
        self,
        action: str,
        step: Optional[str] = None,
        chain_of_thought: Optional[str] = None,
        percent: Optional[int] = None
    ):
        """
        Update progress during DPO execution.

        Args:
            action: Current action description
            step: Step identifier (auto-generated if not provided)
            chain_of_thought: Optional reasoning explanation
            percent: Optional completion percentage
        """
        if self.current_dpo is None:
            raise ValueError("No DPO started. Call start_dpo() first.")

        # Auto-generate step if not provided
        if step is None:
            step = f"{self.current_dpo}.{int(time.time() - self.dpo_start_time)}"

        report_progress(
            dpo_number=self.current_dpo,
            dpo_name=self.current_dpo_name,
            step=step,
            action=action,
            chain_of_thought=chain_of_thought,
            percent_complete=percent
        )

        # Check if heartbeat needed
        if self.auto_heartbeat and self.last_heartbeat is not None:
            elapsed = time.time() - self.last_heartbeat
            if elapsed >= self.heartbeat_interval:
                heartbeat(f"Still working on: {action}")
                self.last_heartbeat = time.time()

    def complete_dpo(self, actual_seconds: int, cost: float):
        """
        Mark current DPO as complete.

        Args:
            actual_seconds: Actual duration
            cost: Actual cost in dollars
        """
        if self.current_dpo is None:
            raise ValueError("No DPO started. Call start_dpo() first.")

        complete_dpo(
            dpo_number=self.current_dpo,
            duration_seconds=actual_seconds,
            cost=cost
        )

        # Reset current DPO tracking
        self.current_dpo = None
        self.current_dpo_name = None
        self.dpo_start_time = None
        self.last_heartbeat = None

    def heartbeat_if_needed(self, message: Optional[str] = None):
        """
        Send heartbeat if interval has elapsed.

        Args:
            message: Optional heartbeat message
        """
        if self.last_heartbeat is not None:
            elapsed = time.time() - self.last_heartbeat
            if elapsed >= self.heartbeat_interval:
                heartbeat(message)
                self.last_heartbeat = time.time()


def with_dpo_tracking(
    dpo_number: int,
    dpo_name: str,
    estimated_seconds: int = 60
) -> Callable:
    """
    Decorator for automatic DPO progress tracking.

    Wraps a function to automatically report progress before/after execution.

    Args:
        dpo_number: DPO sequence number
        dpo_name: Human-readable DPO name
        estimated_seconds: Estimated duration

    Example:
        >>> @with_dpo_tracking(1, "Code Analysis", 120)
        ... def analyze_code():
        ...     # Agent implementation
        ...     return "analysis complete"
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs) -> Any:
            start_time = time.time()

            # Start DPO
            report_progress(
                dpo_number=dpo_number,
                dpo_name=dpo_name,
                step=f"{dpo_number}.0",
                action=f"Starting {dpo_name}",
                percent_complete=0
            )

            try:
                # Execute function
                result = func(*args, **kwargs)

                # Calculate duration and cost
                duration = int(time.time() - start_time)
                cost = duration / 60 * 0.05  # Rough estimate

                # Complete DPO
                complete_dpo(dpo_number, duration, cost)

                return result

            except Exception as e:
                # Report error but don't suppress exception
                duration = int(time.time() - start_time)
                report_progress(
                    dpo_number=dpo_number,
                    dpo_name=dpo_name,
                    step=f"{dpo_number}.error",
                    action=f"Error: {str(e)}",
                    percent_complete=None
                )
                raise

        return wrapper
    return decorator


@contextmanager
def dpo_context(
    dpo_number: int,
    dpo_name: str,
    estimated_seconds: int = 60
):
    """
    Context manager for DPO execution with automatic tracking.

    Args:
        dpo_number: DPO sequence number
        dpo_name: Human-readable DPO name
        estimated_seconds: Estimated duration

    Example:
        >>> with dpo_context(1, "Analysis", 120):
        ...     # Do work here
        ...     report_progress(1, "Analysis", "1.1", "Reading files", percent=50)
        ...     # Work continues
    """
    start_time = time.time()

    # Start DPO
    report_progress(
        dpo_number=dpo_number,
        dpo_name=dpo_name,
        step=f"{dpo_number}.0",
        action=f"Starting {dpo_name}",
        percent_complete=0
    )

    try:
        yield

        # Complete DPO on successful exit
        duration = int(time.time() - start_time)
        cost = duration / 60 * 0.05
        complete_dpo(dpo_number, duration, cost)

    except Exception as e:
        # Report error
        duration = int(time.time() - start_time)
        report_progress(
            dpo_number=dpo_number,
            dpo_name=dpo_name,
            step=f"{dpo_number}.error",
            action=f"Error: {str(e)}",
            percent_complete=None
        )
        raise


class ProgressReportingAgent:
    """
    Base class for agents with built-in progress reporting.

    Agents can inherit from this class to get automatic progress
    reporting capabilities.

    Example:
        >>> class DiscovererAgent(ProgressReportingAgent):
        ...     def execute(self, goal: str):
        ...         self.start_dpo(1, "Discovery", 60)
        ...         self.update("Analyzing goal...")
        ...         # Do work
        ...         self.complete_dpo(55, 0.05)
    """

    def __init__(self, mission_id: str, mission_goal: str, total_dpos: int):
        """
        Initialize agent with progress reporting.

        Args:
            mission_id: Unique mission identifier
            mission_goal: User's stated goal
            total_dpos: Total number of DPOs
        """
        self.mission_id = mission_id
        self.mission_goal = mission_goal
        self.total_dpos = total_dpos

        self.current_dpo: Optional[int] = None
        self.current_dpo_name: Optional[str] = None
        self.dpo_start_time: Optional[float] = None

        # Initialize progress tracking
        init_progress(mission_id, mission_goal, total_dpos)

    def start_dpo(self, dpo_number: int, dpo_name: str, estimated_seconds: int):
        """Start tracking a DPO."""
        self.current_dpo = dpo_number
        self.current_dpo_name = dpo_name
        self.dpo_start_time = time.time()

        report_progress(
            dpo_number=dpo_number,
            dpo_name=dpo_name,
            step=f"{dpo_number}.0",
            action="Starting...",
            percent_complete=0
        )

    def update(
        self,
        action: str,
        step: Optional[str] = None,
        chain_of_thought: Optional[str] = None,
        percent: Optional[int] = None
    ):
        """Update progress."""
        if self.current_dpo is None:
            raise ValueError("No DPO started")

        if step is None:
            step = f"{self.current_dpo}.{int(time.time() - self.dpo_start_time)}"

        report_progress(
            dpo_number=self.current_dpo,
            dpo_name=self.current_dpo_name,
            step=step,
            action=action,
            chain_of_thought=chain_of_thought,
            percent_complete=percent
        )

    def complete_dpo(self, actual_seconds: int, cost: float):
        """Complete current DPO."""
        if self.current_dpo is None:
            raise ValueError("No DPO started")

        complete_dpo(self.current_dpo, actual_seconds, cost)

        self.current_dpo = None
        self.current_dpo_name = None
        self.dpo_start_time = None

    def heartbeat(self, message: Optional[str] = None):
        """Send heartbeat update."""
        heartbeat(message)


# Agent directive template
AGENT_PROGRESS_DIRECTIVE = """
## Progress Reporting Requirements

YOU MUST report progress during execution using the progress reporting system.

### Integration Pattern

Import and use the AgentProgress context manager:

```python
from lib.agent_progress import AgentProgress

with AgentProgress(mission_id, mission_goal, total_dpos) as progress:
    # Start DPO
    progress.start_dpo(1, "DPO Name", estimated_seconds=120)

    # Report progress during execution
    progress.update(
        action="Reading files...",
        step="1.1",
        chain_of_thought="Analyzing directory structure",
        percent=25
    )

    # Continue work with updates every 10-30 seconds
    progress.update("Analyzing code patterns...", percent=50)

    # Complete DPO
    progress.complete_dpo(actual_seconds=115, cost=0.10)
```

### Reporting Guidelines

1. **Start each DPO** with `start_dpo()` - provides estimated duration
2. **Update frequently** (every 10-30 seconds) with `update()`
3. **Include chain-of-thought** when doing complex reasoning
4. **Use percent_complete** to show progress (0-100)
5. **Complete DPO** with actual metrics when done
6. **Heartbeats** are automatic (every 30 seconds)

### Example Actions

Good action messages are:
- "Reading presentation file (slide 1/12)"
- "Analyzing financial projections for evidence strength"
- "Mapping dependency graph (15 files discovered)"
- "Evaluating test coverage (72% baseline)"

Bad action messages:
- "Working..." (too vague)
- "Step 2" (use the action parameter for this)
- Just repeating the DPO name

### Chain of Thought

Include reasoning when making decisions:
- "Evaluating approach: TDD would provide better coverage here"
- "Cross-referencing with earlier slides to verify consistency"
- "Identifying coupling points to determine refactoring scope"

### Error Handling

If an error occurs, report it before raising:

```python
try:
    # Work
    pass
except Exception as e:
    progress.update(f"Error encountered: {str(e)}", percent=None)
    raise
```
"""
