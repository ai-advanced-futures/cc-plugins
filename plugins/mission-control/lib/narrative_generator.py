"""
Narrative DPO generator for Mission Control.

Transforms technical DPO plans (YAML) into user-friendly narrative storytelling
format with visual timelines and natural language descriptions.

Usage:
    from lib.narrative_generator import NarrativeGenerator

    generator = NarrativeGenerator()
    narrative = generator.generate_narrative(
        goal="Analyze board presentation",
        dpos=[...]
    )
"""

from typing import List

try:
    from .mission_state import DPO
except ImportError:
    from mission_state import DPO

try:
    from .utils import format_duration
except ImportError:
    from utils import format_duration


class NarrativeGenerator:
    """
    Generates narrative storytelling format from DPO plans.

    Transforms technical YAML plans into user-friendly markdown with:
    - Natural language descriptions
    - Visual timelines
    - Clear checkpoint questions
    - Human-readable durations and costs
    """

    def generate_narrative(
        self,
        goal: str,
        dpos: List[DPO],
        include_timeline: bool = True
    ) -> str:
        """
        Generate complete narrative from goal and DPOs.

        Args:
            goal: User's stated goal
            dpos: List of DPO objects
            include_timeline: Whether to include visual timeline

        Returns:
            Complete narrative markdown string

        Example:
            >>> generator = NarrativeGenerator()
            >>> dpos = [DPO(1, "Analysis", "Analyze code", [...], "analyzer", 60, 0.05)]
            >>> narrative = generator.generate_narrative("Refactor auth", dpos)
            >>> "📖 Your Mission Plan" in narrative
            True
        """
        # Build narrative sections
        sections = []

        # Header
        sections.append(self._generate_header(goal, len(dpos)))
        sections.append("")

        # Each DPO
        for i, dpo in enumerate(dpos):
            sections.append(self._generate_dpo_section(dpo, is_last=(i == len(dpos) - 1)))
            sections.append("")

        # Summary
        sections.append(self._generate_summary(dpos))

        # Timeline
        if include_timeline:
            sections.append("")
            sections.append(self._generate_timeline(dpos))

        return "\n".join(sections)

    def _generate_header(self, goal: str, dpo_count: int) -> str:
        """Generate narrative header."""
        phase_word = "phase" if dpo_count == 1 else "phases"
        return f"📖 Your Mission Plan: {goal}\n\nHere's how we'll accomplish your goal in {dpo_count} {phase_word}:"

    def _generate_dpo_section(self, dpo: DPO, is_last: bool = False) -> str:
        """
        Generate narrative section for a single DPO.

        Args:
            dpo: DPO object
            is_last: Whether this is the last DPO

        Returns:
            Formatted DPO section
        """
        lines = []

        # Separator
        lines.append("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
        lines.append("")

        # Header with icon
        icon = "✅" if is_last else "🔹"
        duration_str = format_duration(dpo.duration_seconds or 0, style="long")
        lines.append(f"{icon} DPO {dpo.id}: {dpo.name} ({duration_str})")
        lines.append("")

        # Description (outcome field from unified DPO)
        lines.append(dpo.outcome)
        lines.append("")

        # Deliverable (unified DPO stores a single string; render as one-item list)
        if dpo.deliverable:
            lines.append("**You'll receive:**")
            lines.append(f"- {dpo.deliverable}")
            lines.append("")

        # Technical details
        cost_str = self._format_cost(dpo.cost_dollars or 0.0)
        lines.append(f"**Plugin:** {dpo.assigned_plugin or 'unassigned'}")
        lines.append(f"**Duration:** ~{duration_str} | **Cost:** ~{cost_str}")
        lines.append("")

        # Checkpoint
        if not is_last:
            if dpo.checkpoint_question:
                lines.append(f"👉 **Checkpoint**: {dpo.checkpoint_question}")
            else:
                lines.append("👉 **Checkpoint**: Confirm step is complete before proceeding")
        else:
            lines.append("✅ **Completion**: Full report delivered")

        lines.append("")
        lines.append("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")

        return "\n".join(lines)

    def _generate_summary(self, dpos: List[DPO]) -> str:
        """Generate summary statistics."""
        total_duration = sum((dpo.duration_seconds or 0) for dpo in dpos)
        total_cost = sum((dpo.cost_dollars or 0.0) for dpo in dpos)
        checkpoint_count = len(dpos) - 1  # All but last have checkpoints

        duration_str = format_duration(total_duration, style="long")
        cost_str = self._format_cost(total_cost)

        lines = []
        lines.append("📊 **Total Estimated**")
        lines.append(f"⏱️ Duration: ~{duration_str}")
        lines.append(f"💰 Cost: ~{cost_str}")
        lines.append(f"🎯 Checkpoints: {checkpoint_count} milestone reviews")

        return "\n".join(lines)

    def _generate_timeline(self, dpos: List[DPO]) -> str:
        """
        Generate visual ASCII timeline.

        Args:
            dpos: List of DPO objects

        Returns:
            ASCII timeline string

        Example:
            Timeline: [■■■■░░░░░░░░░░] Start → 30s → 1m 30s → 2m → Done
                      └─DPO1─┘└───DPO2────┘└─DPO3─┘
                            ⚠️           ⚠️
                         Check 1      Check 2
        """
        # Calculate cumulative times
        cumulative_times = []
        current = 0
        for dpo in dpos:
            current += (dpo.duration_seconds or 0)
            cumulative_times.append(current)

        # Generate timeline bar
        bar_width = 14  # Total progress bar width
        timeline_bar = "░" * bar_width

        # Generate time labels
        time_labels = ["Start"]
        for seconds in cumulative_times:
            time_labels.append(self._format_time_short(seconds))
        time_labels.append("Done")

        # Generate DPO segments
        dpo_segments = []
        for i, dpo in enumerate(dpos):
            segment = f"└─DPO{dpo.id}─┘"
            dpo_segments.append(segment)

        # Generate checkpoint markers
        checkpoint_line = " " * 5  # Indent
        for i in range(len(dpos) - 1):  # All but last
            # Position checkpoint marker
            pos = sum(len(seg) for seg in dpo_segments[:i+1])
            checkpoint_line += " " * (pos - len(checkpoint_line)) + "⚠️      "

        checkpoint_labels = " " * 3
        for i in range(len(dpos) - 1):
            pos = sum(len(seg) for seg in dpo_segments[:i+1])
            label = f"Check {i+1}"
            checkpoint_labels += " " * (pos - len(checkpoint_labels)) + label + "  "

        # Assemble timeline
        lines = []
        lines.append(f"Timeline: [{timeline_bar}] {' → '.join(time_labels)}")
        lines.append(f"          {''.join(dpo_segments)}")
        if len(dpos) > 1:
            lines.append(f"        {checkpoint_line}")
            lines.append(f"     {checkpoint_labels}")

        return "\n".join(lines)

    def _format_time_short(self, seconds: int) -> str:
        """
        Format time in short format for timeline.

        Args:
            seconds: Time in seconds

        Returns:
            Formatted string (e.g., "30s", "1m 30s", "2m")
        """
        if seconds < 60:
            return f"{seconds}s"

        minutes = seconds // 60
        remaining_secs = seconds % 60

        if remaining_secs == 0:
            return f"{minutes}m"
        else:
            return f"{minutes}m {remaining_secs}s"

    def _format_cost(self, dollars: float) -> str:
        """Format cost in human-readable format."""
        return f"${dollars:.2f}"


def render_timeline_only(dpos: List[DPO]) -> str:
    """
    Render just the timeline without full narrative.

    Args:
        dpos: List of DPO objects

    Returns:
        ASCII timeline string

    Example:
        >>> dpos = [DPO(1, "DPO 1", "desc", [], "plugin", 30, 0.05),
        ...         DPO(2, "DPO 2", "desc", [], "plugin", 90, 0.05)]
        >>> timeline = render_timeline_only(dpos)
        >>> "Timeline:" in timeline
        True
    """
    generator = NarrativeGenerator()
    return generator._generate_timeline(dpos)


def format_checkpoint_questions(dpos: List[DPO]) -> List[str]:
    """
    Extract checkpoint questions from DPOs.

    Args:
        dpos: List of DPO objects

    Returns:
        List of checkpoint questions

    Example:
        >>> dpos = [DPO(1, "DPO 1", "desc", [], "plugin", 30, 0.05, "Question 1?"),
        ...         DPO(2, "DPO 2", "desc", [], "plugin", 60, 0.05, "Question 2?")]
        >>> questions = format_checkpoint_questions(dpos)
        >>> len(questions)
        2
    """
    return [dpo.checkpoint_question for dpo in dpos if dpo.checkpoint_question]


def estimate_total_duration(dpos: List[DPO]) -> int:
    """
    Calculate total estimated duration.

    Args:
        dpos: List of DPO objects

    Returns:
        Total duration in seconds
    """
    return sum((dpo.duration_seconds or 0) for dpo in dpos)


def estimate_total_cost(dpos: List[DPO]) -> float:
    """
    Calculate total estimated cost.

    Args:
        dpos: List of DPO objects

    Returns:
        Total cost in dollars
    """
    return sum((dpo.cost_dollars or 0.0) for dpo in dpos)
