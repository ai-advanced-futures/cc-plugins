"""
Progress reporting library for Mission Control agents.

This module provides a unified interface for agents to report execution progress,
enabling real-time visibility through progress logs and visual dashboards.

Usage:
    from lib.progress_reporter import init_progress, report_progress, complete_dpo

    # Initialize at mission start
    init_progress(
        mission_id="analyze-board-20260210",
        mission_goal="Analyze board presentation",
        total_dpos=3
    )

    # Report progress during execution
    report_progress(
        dpo_number=1,
        dpo_name="Document Discovery",
        step="1.1",
        action="Reading presentation file",
        percent_complete=10
    )

    # Complete DPO
    complete_dpo(dpo_number=1, duration_seconds=28, cost=0.03)
"""

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

import yaml
from time_utils import utc_now_iso

try:
    from .utils import format_duration
except ImportError:
    from utils import format_duration


class ProgressReporter:
    """
    Manages progress reporting for Mission Control execution.

    Creates and updates:
    - progress.md: Detailed append-only log for streaming (tail -f)
    - dashboard.txt: Live-updating visual dashboard (watch)
    """

    def __init__(self, mission_control_dir: str = ".mission-control"):
        """
        Initialize progress reporter.

        Args:
            mission_control_dir: Base directory for mission control files
        """
        self.mission_control_dir = Path(mission_control_dir)
        self.progress_file = self.mission_control_dir / "progress.md"
        self.dashboard_file = self.mission_control_dir / "dashboard.txt"
        self.state_file = self.mission_control_dir / "progress-state.yaml"

        self.state: Dict[str, Any] = {
            "mission_id": None,
            "mission_goal": None,
            "total_dpos": 0,
            "current_dpo": 0,
            "dpo_states": {},
            "started_at": None,
            "last_update": None
        }

    def init_progress(
        self,
        mission_id: str,
        mission_goal: str,
        total_dpos: int
    ) -> None:
        """
        Initialize progress tracking for a mission.

        Creates progress.md and dashboard.txt files.
        Initializes internal state tracking.

        Args:
            mission_id: Unique mission identifier
            mission_goal: User's stated goal
            total_dpos: Total number of DPOs in plan
        """
        # Ensure directory exists
        self.mission_control_dir.mkdir(parents=True, exist_ok=True)

        # Initialize state
        self.state = {
            "mission_id": mission_id,
            "mission_goal": mission_goal,
            "total_dpos": total_dpos,
            "current_dpo": 0,
            "dpo_states": {},
            "started_at": utc_now_iso(),
            "last_update": utc_now_iso()
        }

        # Save state
        self._save_state()

        # Initialize progress log
        with open(self.progress_file, "w") as f:
            f.write("# Mission Control Progress Log\n\n")
            f.write(f"**Mission:** {mission_goal}\n")
            f.write(f"**Mission ID:** {mission_id}\n")
            f.write(f"**Started:** {self.state['started_at']}\n")
            f.write(f"**Total DPOs:** {total_dpos}\n\n")
            f.write("---\n\n")

        # Initialize dashboard
        self._update_dashboard()

        self._log_to_progress(
            f"🚀 Mission initialized: {mission_goal}",
            details=f"Total DPOs: {total_dpos}"
        )

    def report_progress(
        self,
        dpo_number: int,
        dpo_name: str,
        step: str,
        action: str,
        chain_of_thought: Optional[str] = None,
        percent_complete: Optional[int] = None
    ) -> None:
        """
        Report progress during DPO execution.

        Appends to progress.md with timestamp.
        Updates dashboard.txt with current state.

        Args:
            dpo_number: Current DPO number (1-indexed)
            dpo_name: Human-readable DPO name
            step: Step identifier (e.g., "2.3")
            action: What is happening now (user-facing)
            chain_of_thought: Optional reasoning explanation
            percent_complete: Optional completion percentage
        """
        # Update state
        self.state["current_dpo"] = dpo_number
        self.state["last_update"] = utc_now_iso()

        if dpo_number not in self.state["dpo_states"]:
            self.state["dpo_states"][dpo_number] = {
                "name": dpo_name,
                "status": "in_progress",
                "current_step": step,
                "started_at": utc_now_iso()
            }

        dpo_state = self.state["dpo_states"][dpo_number]
        dpo_state["current_step"] = step
        dpo_state["current_action"] = action
        dpo_state["chain_of_thought"] = chain_of_thought
        dpo_state["percent_complete"] = percent_complete
        dpo_state["last_update"] = utc_now_iso()

        self._save_state()

        # Log to progress.md
        details = []
        if chain_of_thought:
            details.append(f"💭 {chain_of_thought}")
        if percent_complete is not None:
            details.append(f"Progress: {percent_complete}%")

        self._log_to_progress(
            f"DPO {dpo_number} - Step {step}: {action}",
            details="\n           ".join(details) if details else None
        )

        # Update dashboard
        self._update_dashboard()

    def heartbeat(self, message: Optional[str] = None) -> None:
        """
        Update dashboard timestamp to show liveness.

        Call this every 30-60 seconds during long operations.

        Args:
            message: Optional status message to display
        """
        self.state["last_update"] = utc_now_iso()
        self._save_state()

        if message:
            self._log_to_progress(f"💓 Heartbeat: {message}")

        self._update_dashboard()

    def complete_dpo(
        self,
        dpo_number: int,
        duration_seconds: int,
        cost: float
    ) -> None:
        """
        Mark DPO as complete and update tracking.

        Calculates variance from estimates.
        Refreshes dashboard summary section.

        Args:
            dpo_number: DPO that just completed
            duration_seconds: Actual duration
            cost: Actual cost in dollars
        """
        if dpo_number in self.state["dpo_states"]:
            dpo_state = self.state["dpo_states"][dpo_number]
            dpo_state["status"] = "completed"
            dpo_state["duration_seconds"] = duration_seconds
            dpo_state["cost"] = cost
            dpo_state["completed_at"] = utc_now_iso()

            self.state["last_update"] = utc_now_iso()
            self._save_state()

            # Log completion
            minutes = duration_seconds // 60
            seconds = duration_seconds % 60
            time_str = f"{minutes}m {seconds}s" if minutes > 0 else f"{seconds}s"

            self._log_to_progress(
                f"✅ DPO {dpo_number} Complete: {dpo_state['name']}",
                details=f"Duration: {time_str} | Cost: ${cost:.2f}"
            )

            # Update dashboard
            self._update_dashboard()

    def _log_to_progress(self, message: str, details: Optional[str] = None) -> None:
        """
        Append timestamped entry to progress.md.

        Args:
            message: Main message to log
            details: Optional additional details
        """
        timestamp = datetime.now(timezone.utc).strftime("%H:%M:%S")

        with open(self.progress_file, "a") as f:
            f.write(f"[{timestamp}] {message}\n")
            if details:
                f.write(f"           {details}\n")
            f.write("\n")

    def _update_dashboard(self) -> None:
        """
        Update dashboard.txt with current state.

        Renders visual dashboard with progress bars, statistics,
        current action, and chain of thought.
        """
        # Get current DPO state
        current_dpo_num = self.state.get("current_dpo", 0)
        current_dpo = self.state["dpo_states"].get(current_dpo_num)

        # Calculate elapsed time
        started_at_raw = datetime.fromisoformat(self.state["started_at"])
        if started_at_raw.tzinfo is None:
            started_at_raw = started_at_raw.replace(tzinfo=timezone.utc)
        elapsed = datetime.now(timezone.utc) - started_at_raw
        elapsed_str = format_duration(int(elapsed.total_seconds()), style="short")

        # Build dashboard
        lines = []
        lines.append("╔══════════════════════════════════════════════════════╗")
        lines.append("║  🎯 Mission Control                                  ║")
        lines.append(f"║  Mission: {self.state['mission_goal'][:44]:<44} ║")
        lines.append("╠══════════════════════════════════════════════════════╣")
        lines.append("║                                                      ║")

        if current_dpo:
            # Current DPO info
            dpo_name = current_dpo["name"][:30]
            lines.append(f"║  📍 DPO {current_dpo_num} of {self.state['total_dpos']}: {dpo_name:<30} ║")

            # Progress bar
            percent = current_dpo.get("percent_complete", 0) or 0
            filled = int(percent / 5)  # 20 chars max
            bar = "█" * filled + "░" * (20 - filled)
            lines.append(f"║  Progress: {bar} {percent:>3}%                 ║")
            lines.append("║                                                      ║")

            # Time and cost
            lines.append(f"║  ⏱️  Elapsed: {elapsed_str:<10}  │  Remaining: ~calculating ║")
            lines.append("║  💰 Cost: estimating │  Estimated: calculating      ║")
            lines.append("║                                                      ║")

            # Current action
            action = current_dpo.get("current_action", "Working...")
            lines.append("║  🤖 Agent: executing                                 ║")
            lines.append("║  📄 Current Action:                                  ║")
            lines.append(f"║     {action[:48]:<48} ║")

            # Chain of thought
            if current_dpo.get("chain_of_thought"):
                cot = current_dpo["chain_of_thought"]
                lines.append("║                                                      ║")
                lines.append("║  💭 Chain of Thought:                                ║")
                # Wrap long COT text
                for i in range(0, len(cot), 48):
                    chunk = cot[i:i+48]
                    lines.append(f"║     {chunk:<48} ║")
        else:
            lines.append("║  Initializing...                                     ║")

        lines.append("║                                                      ║")
        lines.append("╠══════════════════════════════════════════════════════╣")

        # DPO summary
        for dpo_num in range(1, self.state["total_dpos"] + 1):
            dpo = self.state["dpo_states"].get(dpo_num)
            if dpo:
                if dpo.get("status") == "completed":
                    duration = dpo.get("duration_seconds", 0)
                    duration_str = format_duration(duration, style="short")
                    symbol = "✓"
                    status = f"(completed {duration_str})"
                elif dpo_num == current_dpo_num:
                    symbol = "→"
                    status = "(in progress)"
                else:
                    symbol = "⋯"
                    status = "(pending)"

                name = dpo["name"][:25]
                line = f"  {symbol} DPO {dpo_num}: {name} {status}"
                lines.append(f"║  {line:<52} ║")
            else:
                lines.append(f"║  ⋯ DPO {dpo_num}: Pending                                   ║")

        lines.append("╚══════════════════════════════════════════════════════╝")
        lines.append("")
        lines.append(f"Last updated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S')}")
        lines.append("Watch live: watch -n 1 cat .mission-control/dashboard.txt")
        lines.append("View log: tail -f .mission-control/progress.md")

        # Write dashboard
        with open(self.dashboard_file, "w") as f:
            f.write("\n".join(lines))

    def _save_state(self) -> None:
        """Save current state to YAML file."""
        with open(self.state_file, "w") as f:
            yaml.dump(self.state, f, default_flow_style=False)

    def load_state(self) -> bool:
        """
        Load state from file if it exists.

        Returns:
            True if state was loaded, False if no state file exists
        """
        if self.state_file.exists():
            with open(self.state_file, "r") as f:
                self.state = yaml.safe_load(f)
            return True
        return False


# Global instance
_reporter: Optional[ProgressReporter] = None


def _get_reporter() -> ProgressReporter:
    """Get or create global reporter instance."""
    global _reporter
    if _reporter is None:
        _reporter = ProgressReporter()
        _reporter.load_state()
    return _reporter


# Public API functions

def init_progress(
    mission_id: str,
    mission_goal: str,
    total_dpos: int
) -> None:
    """
    Initialize progress tracking for a mission.

    Creates progress.md and dashboard.txt files.
    Initializes execution state tracking.

    Args:
        mission_id: Unique mission identifier
        mission_goal: User's stated goal
        total_dpos: Total number of DPOs in plan

    Example:
        >>> init_progress(
        ...     mission_id="analyze-board-20260210",
        ...     mission_goal="Analyze board presentation",
        ...     total_dpos=3
        ... )
    """
    reporter = _get_reporter()
    reporter.init_progress(mission_id, mission_goal, total_dpos)


def report_progress(
    dpo_number: int,
    dpo_name: str,
    step: str,
    action: str,
    chain_of_thought: Optional[str] = None,
    percent_complete: Optional[int] = None
) -> None:
    """
    Report progress during DPO execution.

    Appends to progress.md with timestamp.
    Updates dashboard.txt with current state.

    Args:
        dpo_number: Current DPO number (1-indexed)
        dpo_name: Human-readable DPO name
        step: Step identifier (e.g., "2.3")
        action: What is happening now (user-facing)
        chain_of_thought: Optional reasoning explanation
        percent_complete: Optional completion percentage

    Example:
        >>> report_progress(
        ...     dpo_number=2,
        ...     dpo_name="Strategic Analysis",
        ...     step="2.3",
        ...     action="Analyzing slide 8/12: Financial projections",
        ...     chain_of_thought="Evaluating evidence strength for revenue claims",
        ...     percent_complete=60
        ... )
    """
    reporter = _get_reporter()
    reporter.report_progress(
        dpo_number,
        dpo_name,
        step,
        action,
        chain_of_thought,
        percent_complete
    )


def heartbeat(message: Optional[str] = None) -> None:
    """
    Update dashboard timestamp to show liveness.

    Call this every 30-60 seconds during long operations.

    Args:
        message: Optional status message to display

    Example:
        >>> heartbeat("Still analyzing slide 8/12...")
    """
    reporter = _get_reporter()
    reporter.heartbeat(message)


def complete_dpo(
    dpo_number: int,
    duration_seconds: int,
    cost: float
) -> None:
    """
    Mark DPO as complete and update tracking.

    Calculates variance from estimates.
    Refreshes dashboard summary section.

    Args:
        dpo_number: DPO that just completed
        duration_seconds: Actual duration
        cost: Actual cost in dollars

    Example:
        >>> complete_dpo(dpo_number=1, duration_seconds=28, cost=0.03)
    """
    reporter = _get_reporter()
    reporter.complete_dpo(dpo_number, duration_seconds, cost)
