# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6", "jsonschema>=4.17"]
# ///
"""MissionProgressWriter: write mission progress state for tmux status bar.

Writes ~/.config/tmux/mission_progress as a flat key=value file.
The file is consumed by show-mission-progress.sh every status-interval second.

Also provides write_ledger_dpo_entry() to append per-DPO entries to
MISSION-LEDGER.md, surfacing outer_loop_decision, skipped_stages, and
PARTIAL verdict badge.

And write_brain_proposals_line(), the one line of the contribution step in
mission-summary.md (ADR-068). synthesizer-agent writes the summary (ADR-015);
this function adds its own line, or replaces it, and keeps each other line.

usage: uv run --quiet --directory "<plugin root>" "<plugin root>/lib/mission_progress_writer.py" brain-proposals-line --mission-dir D

It prints {"file", "line"} as JSON. Exit 0 ok. Exit 1 for a data error, with
`ERROR: <file>:1 [<rule>] <message>` on stderr. Exit 2 for wrong arguments.
"""

import argparse
import json
import sys
from pathlib import Path

SUMMARY_NAME = "mission-summary.md"
BRAIN_PROPOSALS_PREFIX = "Brain proposals: "


class MissionProgressWriter:
    """Write and clear the tmux mission progress state file.

    File format (one key=value per line):
        plan_id=forge
        dpos_completed=3
        dpos_total=5
        wave=2
        status=executing
    """

    DEFAULT_PATH = Path.home() / ".config" / "tmux" / "mission_progress"

    def __init__(self, progress_file: Path | None = None):
        self.progress_file = Path(progress_file) if progress_file else self.DEFAULT_PATH

    def write(
        self,
        plan_id: str,
        completed: int,
        total: int,
        wave: int,
        status: str,
    ) -> None:
        """Atomically write current progress to the state file.

        Args:
            plan_id: Mission plan slug (e.g. "forge-api-refactor")
            completed: Number of DPOs completed so far
            total: Total number of DPOs in the mission
            wave: Current wave number (1-indexed)
            status: Execution status — "executing", "completed", or "aborted"
        """
        self.progress_file.parent.mkdir(parents=True, exist_ok=True)
        content = (
            f"plan_id={plan_id}\n"
            f"dpos_completed={completed}\n"
            f"dpos_total={total}\n"
            f"wave={wave}\n"
            f"status={status}\n"
        )
        # Atomic write via rename — avoids partial reads by the status bar script
        tmp = self.progress_file.with_suffix(".tmp")
        tmp.write_text(content)
        tmp.replace(self.progress_file)

    def clear(self) -> None:
        """Remove the progress file (called at mission completion or abort)."""
        self.progress_file.unlink(missing_ok=True)

    def write_ledger_dpo_entry(
        self,
        ledger_path: Path,
        dpo_index: int,
        dpo_name: str,
        decision: str,
        outer_loop_decision: str | None = None,
        skipped_stages: list | None = None,
    ) -> None:
        """Append a per-DPO entry block to MISSION-LEDGER.md.

        Surfaces outer_loop_decision, skipped_stages list, and a PARTIAL badge
        when decision == "PARTIAL". Creates the ledger file if it does not exist.

        Args:
            ledger_path: Path to MISSION-LEDGER.md
            dpo_index: Numeric DPO identifier
            dpo_name: Human-readable DPO name / pathway summary
            decision: Outer-loop verdict — e.g. "PASS", "PARTIAL", "FAIL"
            outer_loop_decision: Stage-signal decision from validate stage (may be None)
            skipped_stages: List of skipped stage dicts or stage-name strings (may be None)
        """
        partial_badge = " ⚠️ PARTIAL" if decision == "PARTIAL" else ""
        outer_str = outer_loop_decision or "none"

        if skipped_stages:
            stage_names = [
                s["stage"] if isinstance(s, dict) else str(s)
                for s in skipped_stages
            ]
            skipped_str = ", ".join(stage_names)
        else:
            skipped_str = "none"

        entry = (
            f"\n- DPO {dpo_index}: {dpo_name}\n"
            f"  - Decision: {decision}{partial_badge}\n"
            f"  - Outer-loop: {outer_str}\n"
            f"  - Skipped stages: {skipped_str}\n"
        )

        ledger_path.parent.mkdir(parents=True, exist_ok=True)
        with ledger_path.open("a") as f:
            f.write(entry)


# ---------------------------------------------------------------- the brain proposals line


def brain_proposals_line(pending: int) -> str:
    """The line of the contribution step: the count of pending proposals in the queue."""
    return f"{BRAIN_PROPOSALS_PREFIX}{pending} pending in brain-proposals.json"


def _brain_proposals():
    """lib/brain_proposals.py, which holds the one reader of the queue (read_queue)."""
    lib = str(Path(__file__).resolve().parent)
    if lib not in sys.path:
        sys.path.insert(0, lib)
    import brain_proposals

    return brain_proposals


class SummaryMissing(Exception):
    """mission-summary.md does not exist: synthesizer-agent writes it first."""


def write_brain_proposals_line(mission_dir) -> str:
    """Put the brain proposals line in <mission_dir>/mission-summary.md. Return the line.

    An earlier line of this step is replaced, so the file holds it once. Each other line stays
    as synthesizer-agent wrote it. Raise SummaryMissing when the summary does not exist, and
    the QueueError of brain_proposals when the queue cannot be read. Nothing is written then."""
    summary = Path(mission_dir) / SUMMARY_NAME
    if not summary.is_file():
        raise SummaryMissing(f"{summary} does not exist: synthesizer-agent writes mission-summary.md first")
    queue = _brain_proposals().read_queue(mission_dir)
    line = brain_proposals_line(sum(1 for p in queue.doc["proposals"] if p["status"] == "pending"))
    text = summary.read_text(encoding="utf-8")
    lines = text.splitlines()
    if any(old.startswith(BRAIN_PROPOSALS_PREFIX) for old in lines):
        new = "\n".join(line if old.startswith(BRAIN_PROPOSALS_PREFIX) else old for old in lines) + "\n"
    else:
        new = text + ("" if text.endswith("\n") or not text else "\n") + "\n" + line + "\n"
    from atomic_write import atomic_write_text

    atomic_write_text(summary, new)
    return line


def main(argv) -> int:
    parser = argparse.ArgumentParser(prog="mission_progress_writer.py",
                                     description="Put the brain proposals line in mission-summary.md.")
    parser.add_argument("operation", choices=["brain-proposals-line"])
    parser.add_argument("--mission-dir", required=True, help="the folder .mission-NNN")
    args = parser.parse_args(argv)  # exits 2 on wrong arguments
    if not Path(args.mission_dir).is_dir():
        parser.error(f"--mission-dir is not a folder: {args.mission_dir}")
    bp = _brain_proposals()
    try:
        line = write_brain_proposals_line(args.mission_dir)
    except SummaryMissing as error:
        print(f"ERROR: {Path(args.mission_dir) / SUMMARY_NAME}:1 [no-summary] {error}", file=sys.stderr)
        return 1
    except bp.QueueError as error:
        print(f"ERROR: {error.file or args.mission_dir}:1 [{error.rule}] {error}", file=sys.stderr)
        return 1
    except OSError as error:
        print(f"ERROR: {error.filename or args.mission_dir}:1 [write] {error.strerror or error}", file=sys.stderr)
        return 1
    print(json.dumps({"file": str(Path(args.mission_dir) / SUMMARY_NAME), "line": line}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.dont_write_bytecode = True  # the import writes no cache file into the plugin folder
    import caller_folder
    caller_folder.enter()
    sys.exit(main(sys.argv[1:]))
