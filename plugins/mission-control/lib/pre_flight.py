# /// script
# requires-python = ">=3.9"
# dependencies = ["pyyaml"]
# ///
"""
Pre-flight analyzer for Mission Control.

Analyzes goals and presents approach options (quick vs structured) with estimates,
ensuring transparent decision-making before execution.

Usage:
    from lib.pre_flight import PreFlightAnalyzer, present_choice

    analyzer = PreFlightAnalyzer()
    analysis = analyzer.analyze_goal("Refactor authentication module")

    choice = present_choice(
        goal="Refactor authentication module",
        analysis=analysis
    )

    brains = check_brains(project_root)   # the `brains` item: ok, missing or wrong

Command line (the pre-flight agent runs it; it prints the `brains` item as JSON, exit 0):
    uv run --quiet --directory "<plugin root>" "<plugin root>/lib/pre_flight.py" brains --root <project root>
"""

import argparse
import json
import os
import shutil
import signal
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

import yaml
if __name__ == "__main__":
    sys.dont_write_bytecode = True  # the imports write no cache file into the plugin folder

from time_utils import utc_now_iso

try:
    from .category_keywords import COMPLEX_KEYWORDS, SIMPLE_KEYWORDS
except ImportError:
    from category_keywords import COMPLEX_KEYWORDS, SIMPLE_KEYWORDS

try:
    from .utils import format_duration
except ImportError:
    from utils import format_duration


# The `brains` item. It runs `scripts/brain_read.py status`, found from the folder of this
# module, and never blocks a mission.
READER = Path(__file__).resolve().parent.parent / "scripts" / "brain_read.py"
# `status` stops itself after 7 seconds. Pre-flight waits a bounded time longer, so uv or
# Python can start the script, and then stops the reader and every process it started.
READER_TIMEOUT = 15
READ_AFTER_KILL = 2  # seconds to read what the stopped reader wrote
# The status of the item for each cause the reader can give. `found: true` is `ok`. A
# registry that is not there is `missing`. Each other cause means the registry is there but a
# mission cannot use it, or the reader cannot tell: `wrong`. A cause not listed is `wrong` too.
BRAINS_STATUS_BY_CAUSE = {
    "no-registry": "missing",
    "no-graph": "wrong",
    "no-plugin": "wrong",
    "no-match": "wrong",
    "capped": "wrong",
    "unavailable": "wrong",
    "no-python": "wrong",
    "failed": "wrong",
}


def reader_command() -> Optional[list]:
    """The command that runs the reader: MISSION_CONTROL_PYTHON when set, else
    `uv run` in the plugin folder, else python3 (hooks-handlers/python-runner.bash).
    None when there is no Python."""
    python = os.environ.get("MISSION_CONTROL_PYTHON")
    if python:
        return [python, str(READER)]
    if shutil.which("uv"):
        return ["uv", "run", "--quiet", "--directory", str(READER.parent.parent), str(READER)]
    if shutil.which("python3"):
        return ["python3", str(READER)]
    return None


def _brains_item(status: str, cause: Optional[str], why: str, graphs: Optional[list] = None) -> Dict[str, Any]:
    # `line` is what pre-flight shows the person: the cause in brackets, left out when it is null.
    line = "Brains: %s%s. %s" % (status, " (%s)" % cause if cause else "", why)
    return {"item": "brains", "status": status, "cause": cause, "blocking": False, "graphs": graphs or [],
            "why": why, "line": line}


def _run_reader(command: list, root: str, timeout: float):
    """(stdout, stderr) of the reader of the project `root`, or raise OSError or subprocess.TimeoutExpired. On a
    timeout it kills the whole process group, so no child keeps the pipes open, and reads
    for at most READ_AFTER_KILL seconds more."""
    process = subprocess.Popen(command, cwd=str(READER.parent.parent), stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, text=True, start_new_session=True,
                               env=dict(os.environ, PWD=root))
    try:
        return process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except (AttributeError, OSError):
            process.kill()
        try:
            process.communicate(timeout=READ_AFTER_KILL)
        except subprocess.TimeoutExpired:
            pass  # a process that left the group holds a pipe; give up the rest of the output
        raise


def check_brains(root, timeout: float = READER_TIMEOUT) -> Dict[str, Any]:
    """The pre-flight item `brains`: whether the project has brains a mission can read.

    Returns {"item": "brains", "status": "ok" | "missing" | "wrong", "cause": ..., "blocking": False,
    "graphs": [...], "why": "..."}. `graphs` lists the registered graphs when the status is
    ok. `line` is the one line pre-flight shows. `cause` is None when ok, else the reader's cause, `no-python` when no Python can run
    the reader, or `no-answer` when the reader gave no answer. The item never blocks: a mission plans with no brains when they are missing or wrong.
    """
    command = reader_command()
    if command is None:
        return _brains_item("wrong", "no-python", "Mission-control cannot read the brains: uv and python3 are not on PATH. "
                                     "Install uv.")
    root = os.path.abspath(root)  # the reader starts in the plugin folder
    try:
        out, err = _run_reader(command + ["status", "--root", root], root, timeout)
    except subprocess.TimeoutExpired:
        return _brains_item("wrong", "no-answer", "Mission-control cannot read the brains: the reader gave no answer "
                                     "in %s seconds." % timeout)
    except OSError as error:
        return _brains_item("wrong", "no-answer", "Mission-control cannot run the brain reader: %s." % error)
    try:
        answer = json.loads(out)
        found = answer["found"]
    except (ValueError, TypeError, KeyError):
        text = next((line.strip() for line in (out + "\n" + err).splitlines() if line.strip()), "no output")
        return _brains_item("wrong", "no-answer", "The brain reader gave no answer: %s" % text[:200])
    if found is True:
        graphs = [g for g in answer.get("graphs") or [] if isinstance(g, str)]
        return _brains_item("ok", None, "The project registers %d graphs: %s." % (len(graphs), ", ".join(graphs)), graphs)
    cause = answer.get("cause")
    status = BRAINS_STATUS_BY_CAUSE.get(cause, "wrong")
    return _brains_item(status, str(cause) if cause else "no-answer",
                        str(answer.get("why") or "The brain reader gave no reason."))


class PreFlightAnalyzer:
    """
    Analyzes goals and estimates execution paths.

    Provides complexity estimation and duration/cost estimates
    for both quick (single-agent) and structured (DPO) paths.
    """

    def analyze_goal(self, goal: str) -> Dict[str, Any]:
        """
        Analyze goal and return estimates for both paths.

        Args:
            goal: User's stated goal

        Returns:
            Dict with complexity estimate and path estimates

        Example:
            >>> analyzer = PreFlightAnalyzer()
            >>> analysis = analyzer.analyze_goal("Refactor auth module")
            >>> analysis["complexity"]
            'complex'
            >>> analysis["quick_path"]["duration_seconds"]
            45
        """
        # Estimate complexity
        word_count = len(goal.split())
        complexity = self._estimate_complexity(goal, word_count)

        # Estimate paths
        quick = self._estimate_quick_path()
        structured = self._estimate_structured_path(complexity)

        return {
            "complexity": complexity,
            "quick_path": quick,
            "structured_path": structured
        }

    def _estimate_complexity(self, goal: str, word_count: int) -> str:
        """
        Estimate goal complexity using heuristics.

        Args:
            goal: User's stated goal
            word_count: Number of words in goal

        Returns:
            Complexity level: "simple", "moderate", or "complex"
        """
        goal_lower = goal.lower()

        # Check for complexity indicators
        has_complex_keywords = any(kw in goal_lower for kw in COMPLEX_KEYWORDS)
        has_simple_keywords = any(kw in goal_lower for kw in SIMPLE_KEYWORDS)

        # Keyword-based classification takes precedence
        if has_complex_keywords and not has_simple_keywords:
            return "complex"
        elif has_simple_keywords and not has_complex_keywords:
            return "simple"

        # Word count heuristics
        if word_count < 5:
            # Very short goals are usually simple
            return "simple"
        elif word_count > 20:
            # Very long goals are usually complex
            return "complex"

        # Default to moderate
        return "moderate"

    def _estimate_quick_path(self) -> Dict[str, Any]:
        """
        Estimate quick path execution (single-agent).

        Returns:
            Dict with duration, cost, agents, checkpoints, confidence
        """
        return {
            "duration_seconds": 45,
            "cost_dollars": 0.05,
            "agents": ["discoverer"],
            "checkpoints": 0,
            "confidence": "high",
            "description": "Fast, single-agent analysis"
        }

    def _estimate_structured_path(self, complexity: str) -> Dict[str, Any]:
        """
        Estimate structured path execution (DPO-based).

        Args:
            complexity: Goal complexity ("simple", "moderate", "complex")

        Returns:
            Dict with duration, cost, agents, checkpoints, confidence
        """
        duration_map = {
            "simple": 120,    # 2 minutes
            "moderate": 180,  # 3 minutes
            "complex": 300    # 5 minutes
        }

        duration = duration_map.get(complexity, 180)
        checkpoints = 2 if complexity != "complex" else 3

        return {
            "duration_seconds": duration,
            "cost_dollars": round(duration / 60 * 0.05, 2),
            "agents": ["discoverer", "planner", "orchestrator"],
            "checkpoints": checkpoints,
            "confidence": "high",
            "description": "Multi-phase with milestone reviews"
        }

    def save_choice(
        self,
        mission_id: str,
        goal: str,
        analysis: Dict[str, Any],
        choice: str,
        mission_control_dir: str = ".mission-control",
        why_statement: Optional[str] = None,
        completion_criterion: Optional[str] = None,
    ) -> None:
        """
        Save pre-flight choice to YAML file.

        Args:
            mission_id: Unique mission identifier
            goal: User's stated goal
            analysis: Analysis results from analyze_goal()
            choice: User's choice ("quick" or "structured")
            mission_control_dir: Directory for mission control files
            why_statement: Validated Simon Sinek WHY statement
            completion_criterion: Validated SMART completion criterion

        Example:
            >>> analyzer = PreFlightAnalyzer()
            >>> analysis = analyzer.analyze_goal("Refactor auth")
            >>> analyzer.save_choice(
            ...     mission_id="mission-001",
            ...     goal="Refactor auth",
            ...     analysis=analysis,
            ...     choice="structured",
            ...     why_statement="To protect the codebase so that the team can ship faster.",
            ...     completion_criterion="All auth tests pass and the PR is merged."
            ... )
        """
        mc_dir = Path(mission_control_dir)
        mc_dir.mkdir(parents=True, exist_ok=True)

        pre_flight_data = {
            "mission_id": mission_id,
            "mission_goal": goal,
            "analysis_timestamp": utc_now_iso(),
            "complexity": analysis["complexity"],
            "why_statement": why_statement,
            "completion_criterion": completion_criterion,
            "estimates": {
                "quick_path": analysis["quick_path"],
                "structured_path": analysis["structured_path"]
            },
            "user_choice": choice,
            "chosen_at": utc_now_iso()
        }

        with open(mc_dir / "pre-flight.yaml", "w") as f:
            yaml.dump(pre_flight_data, f, default_flow_style=False)

    def load_choice(
        self,
        mission_control_dir: str = ".mission-control"
    ) -> Optional[Dict[str, Any]]:
        """
        Load pre-flight choice from file if it exists.

        Args:
            mission_control_dir: Directory for mission control files

        Returns:
            Pre-flight data dict or None if no file exists
        """
        pre_flight_file = Path(mission_control_dir) / "pre-flight.yaml"

        if not pre_flight_file.exists():
            return None

        with open(pre_flight_file, "r") as f:
            return yaml.safe_load(f)


def format_cost(dollars: float) -> str:
    """
    Format cost in human-readable format.

    Args:
        dollars: Cost in dollars

    Returns:
        Formatted string (e.g., "~$0.05", "~$0.15")

    Example:
        >>> format_cost(0.05)
        '~$0.05'
        >>> format_cost(0.153)
        '~$0.15'
    """
    return f"~${dollars:.2f}"


def render_choice_card(goal: str, analysis: Dict[str, Any]) -> str:
    """
    Render visual choice card for user presentation.

    Args:
        goal: User's stated goal
        analysis: Analysis results from PreFlightAnalyzer.analyze_goal()

    Returns:
        Formatted choice card string

    Example:
        >>> analysis = {
        ...     "quick_path": {
        ...         "duration_seconds": 45,
        ...         "cost_dollars": 0.05,
        ...         "description": "Fast, single-agent"
        ...     },
        ...     "structured_path": {
        ...         "duration_seconds": 180,
        ...         "cost_dollars": 0.15,
        ...         "checkpoints": 2,
        ...         "description": "Multi-phase"
        ...     }
        ... }
        >>> card = render_choice_card("Analyze presentation", analysis)
        >>> "Quick Execution" in card
        True
    """
    quick = analysis["quick_path"]
    structured = analysis["structured_path"]

    # Format values
    quick_duration = format_duration(quick["duration_seconds"], style="banded")
    quick_cost = format_cost(quick["cost_dollars"])
    structured_duration = format_duration(structured["duration_seconds"], style="banded")
    structured_cost = format_cost(structured["cost_dollars"])
    structured_checkpoints = structured["checkpoints"]

    card = f"""🎯 Mission: {goal}

I've analyzed your goal and can execute it two ways:

┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ ⚡ Quick Execution                         ┃
┣━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┫
┃ Duration:    {quick_duration:<27} ┃
┃ Cost:        {quick_cost:<27} ┃
┃ Approach:    Single-agent analysis        ┃
┃ Checkpoints: None (runs to completion)    ┃
┃                                           ┃
┃ Best for: Simple analysis, quick insights ┃
┗━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┛

┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ 🎯 Structured DPO Execution                ┃
┣━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┫
┃ Duration:    {structured_duration:<27} ┃
┃ Cost:        {structured_cost:<27} ┃
┃ Approach:    Multi-phase with planning    ┃
┃ Checkpoints: {structured_checkpoints} milestone reviews{' ' * (19 - len(str(structured_checkpoints)))}┃
┃                                           ┃
┃ Best for: Complex goals, thorough work    ┃
┗━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┛

Which approach would you like?"""

    return card


def render_comparison_table(analysis: Dict[str, Any]) -> str:
    """
    Render detailed comparison table for "Tell me more" option.

    Args:
        analysis: Analysis results from PreFlightAnalyzer.analyze_goal()

    Returns:
        Formatted comparison table string
    """
    quick = analysis["quick_path"]
    structured = analysis["structured_path"]

    # Format values
    quick_duration = format_duration(quick["duration_seconds"], style="banded")
    structured_duration = format_duration(structured["duration_seconds"], style="banded")
    quick_cost = format_cost(quick["cost_dollars"])
    structured_cost = format_cost(structured["cost_dollars"])

    table = f"""📊 Detailed Approach Comparison

┌─────────────┬────────────────┬─────────────────────┐
│ Criteria    │ Quick          │ Structured DPO      │
├─────────────┼────────────────┼─────────────────────┤
│ Duration    │ {quick_duration:<14} │ {structured_duration:<19} │
│ Cost        │ {quick_cost:<14} │ {structured_cost:<19} │
│ Phases      │ 1              │ 3 (with checkpoints)│
│ Depth       │ Basic insights │ Deep analysis       │
│ Artifacts   │ 1 summary doc  │ Multiple reports    │
│ User review │ End only       │ At each checkpoint  │
│ Plugins     │ 1 agent        │ 3+ coordinated      │
└─────────────┴────────────────┴─────────────────────┘

Quick Execution Flow:
  Start → Discoverer Agent → Single Report → Done

Structured DPO Flow:
  Start → Discovery → Plan Review →
  DPO 1 → Checkpoint → DPO 2 → Checkpoint →
  DPO 3 → Final Report → Done

Which approach would you like?"""

    return table


def present_choice(
    goal: str,
    analysis: Dict[str, Any],
    show_comparison: bool = False
) -> Dict[str, Any]:
    """
    Present choice to user and return their selection.

    This function should be called from the command context where
    AskUserQuestion tool is available.

    Args:
        goal: User's stated goal
        analysis: Analysis results from PreFlightAnalyzer.analyze_goal()
        show_comparison: If True, show comparison table first

    Returns:
        Dict with choice details

    Note:
        This function expects to be called in a context where
        AskUserQuestion tool is available. In tests or standalone
        usage, mock the user interaction.
    """
    # Render choice card or comparison
    if show_comparison:
        presentation = render_comparison_table(analysis)
    else:
        presentation = render_choice_card(goal, analysis)

    # Return presentation and choice options
    # Actual AskUserQuestion invocation happens in command
    return {
        "presentation": presentation,
        "options": {
            "quick": "Quick Execution",
            "structured": "Structured DPO (Recommended)",
            "tell_me_more": "Tell me more"
        }
    }


def generate_mission_id() -> str:
    """
    Generate unique mission ID.

    Returns:
        Mission ID string (e.g., "mission-20260210-163045-a3f2")

    Example:
        >>> mission_id = generate_mission_id()
        >>> mission_id.startswith("mission-")
        True
    """
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    unique_suffix = str(uuid.uuid4())[:4]
    return f"mission-{timestamp}-{unique_suffix}"


def _main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="pre_flight.py", description="Print a pre-flight item as JSON.")
    parser.add_argument("item", choices=["brains"])
    parser.add_argument("--root", required=True, help="the project root, the folder that holds .mission-NNN/")
    args = parser.parse_args(argv)
    print(json.dumps(check_brains(args.root), indent=2, ensure_ascii=False))
    return 0  # the item never blocks, so its command never fails a caller


if __name__ == "__main__":
    import caller_folder
    caller_folder.enter()
    sys.exit(_main())
