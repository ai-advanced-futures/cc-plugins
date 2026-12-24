# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Completion is the artifact (ADR-070).

A run of a mission-control agent is complete when the Agent tool returns and
its artifact passes this check:

- a DPO stage: ``<dpo dir>/stages/<stage>/stage-signal.json``
  (``schemas/stage-signal.schema.yaml``);
- the end of the mission (stage ``mission-end``): ``mission-summary.md``.

No prompt prints or waits for a ``DONE:`` line. A human checkpoint comes from
the signal file (``CompletionResult.checkpoint``), not from a ``CHECKPOINT`` line.

The script uses only the standard library, because the SubagentStop hook runs
it at every stop of a subagent. The PEP 723 header with no dependencies makes
``uv run`` start it apart from the project of the session.

Usage:
  completion_artifact.py --mission-dir D --dpo N --stage S
      exit 0 complete; 1 not complete, with the reason on stdout; 2 usage, or an unknown caller folder.
  completion_artifact.py --mission-dir D --stage mission-end
  completion_artifact.py --hook
      reads the SubagentStop input on stdin; exit 3 with the reason on stderr
      asks the hook to block (the hook turns 3 into 2; uv uses 2 for its own
      errors); exit 0 lets the agent stop.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

if __name__ == "__main__":
    sys.dont_write_bytecode = True  # the imports write no cache file into the plugin folder

import dispatch_line  # noqa: E402
from dpo_path_resolver import DPOPathError, resolve_dpo_dir  # noqa: E402
from session_folder import session_path  # noqa: E402

MISSION_END = "mission-end"

# Equal to schemas/stage-signal.schema.yaml (a test holds them equal).
REQUIRED_FIELDS = ("stage", "decision", "artifacts_written")
DECISIONS = ("PROCEED", "LOOP_BACK", "PARTIAL", "REJECT", "SKIP")

# Equal to lifecycle_runner.LIFECYCLE_STAGES and CHECKPOINT_STAGES (a test holds them equal).
LIFECYCLE_STAGES = (
    "brainstorm", "design", "spec", "plan", "simulate", "execute",
    "synthesis-discipline",
    "validate", "devils-advocate", "deliver", "feedback",
)
CHECKPOINT_STAGES = frozenset({"brainstorm", "spec", "simulate", "validate", "feedback"})

# The stages whose native provider writes its own signal (ADR-070 decision 4).
# Each value is "mission-control:" + the stem of gate-protocol.yaml
# lifecycle_stages.<stage>.native_fallback (a test holds them equal).
# execute is not here: dpo_step.py writes the execute signal from the run records (ADR-072).
OWN_STAGE_AGENTS: dict[str, str] = {
    "simulate": "mission-control:sim-agent",
    "validate": "mission-control:eval-agent",
}

# Every stage with a native provider: "mission-control:" + the stem of
# gate-protocol.yaml lifecycle_stages.<stage>.native_fallback (a test holds them
# equal). The hook uses it to see every role an own agent can be running.
NATIVE_PROVIDERS: dict[str, str] = {
    "brainstorm": "mission-control:brainstorm-agent",
    "design": "mission-control:brainstorm-agent",
    "spec": "mission-control:planner",
    "plan": "mission-control:planner",
    "simulate": "mission-control:sim-agent",
    "execute": "mission-control:dpo-worker",
    "validate": "mission-control:eval-agent",
    "devils-advocate": "mission-control:sim-agent",
    "deliver": "mission-control:dpo-dispatcher",
    "feedback": "mission-control:synthesizer-agent",
}

# How each own stage writes its signal, for the reason of a missing signal.
_HOW_TO_WRITE = {
    "validate": "Run lib/dod_severity.py as eval-agent.md describes; that helper writes this file.",
}

# The headings of a mission summary: every writer uses one of them (a test scans
# every prompt file that writes mission-summary.md). A line that starts with one counts.
SUMMARY_HEADINGS = ("## Goal Achieved", "## Mission Synthesis (Incomplete")

# execution-state.yaml statuses of a mission that runs (as stop-handler.sh reads them).
ACTIVE_STATUSES = ("executing_dpo", "paused_checkpoint", "awaiting_checkpoint_review")

BLOCK_EXIT = 3
# A floor (`not_before`) may come from the fine clock (time.time), and a file's mtime from the
# coarse clock of the kernel, which can lag it by a few ms on Linux. Some file systems also keep
# mtimes to the second or to two seconds. So a signal counts as fresh unless it is older than
# the floor by more than this margin.
MTIME_MARGIN_SECONDS = 2.0
SENT_BACK = "sent_back"  # the event this hook writes when it blocks a stop
NAMESPACE = "mission-control:"

_STATUS_LINE = re.compile(r"""^status:\s*["']?([A-Za-z_]+)""", re.M)
_MISSION_DIR = re.compile(r"^\.mission-\d{3}$")


@dataclass(frozen=True)
class CompletionResult:
    ok: bool
    reason: str
    artifact: Path | None
    checkpoint: bool = False


def signal_path(mission_dir: Path, dpo_index: int, stage: str) -> Path:
    """The path of the stage signal. A DPO folder that is not there gives dpo-N."""
    try:
        dpo_dir = resolve_dpo_dir(Path(mission_dir), dpo_index)
    except DPOPathError:
        dpo_dir = Path(mission_dir) / f"dpo-{dpo_index}"
    return dpo_dir / "stages" / stage / "stage-signal.json"


def signal_problem(data: object, stage: str) -> str | None:
    """Return what is wrong with a stage signal, or None when it is valid."""
    if not isinstance(data, dict):
        return "the signal is not a JSON object"
    for field in REQUIRED_FIELDS:
        if field not in data:
            return f"field `{field}` is missing"
    if data["stage"] != stage:
        return f"field `stage` is {data['stage']!r}, expected {stage!r}"
    if data["decision"] not in DECISIONS:
        return f"field `decision` is {data['decision']!r}, expected one of {', '.join(DECISIONS)}"
    if not isinstance(data["artifacts_written"], list) or not all(
        isinstance(p, str) for p in data["artifacts_written"]
    ):
        return "field `artifacts_written` must be a list of paths"
    if data["decision"] == "LOOP_BACK" and not data.get("target_stage"):
        return "field `target_stage` is missing, and a LOOP_BACK needs it"
    return None


def _check_summary(mission_dir: Path) -> CompletionResult:
    path = Path(mission_dir) / "mission-summary.md"
    if not path.is_file():
        return CompletionResult(False, f"missing artifact: {path}. Write mission-summary.md.", None)
    text = path.read_text(encoding="utf-8", errors="replace")
    if not any(line.startswith(h) for line in text.splitlines() for h in SUMMARY_HEADINGS):
        return CompletionResult(
            False,
            f"{path} has no line that starts with `{SUMMARY_HEADINGS[0]}`, "
            f"or with `{SUMMARY_HEADINGS[1]}` when the synthesis is incomplete.",
            None,
        )
    return CompletionResult(True, "", path)


def check_completion(
    mission_dir: Path,
    dpo_index: int | None,
    stage: str,
    *,
    not_before: float | None = None,
) -> CompletionResult:
    """Decide whether the artifact of a stage (or of the mission end) is complete.

    ``not_before`` is a time (seconds since the epoch). A signal file older than
    it by more than MTIME_MARGIN_SECONDS is a file of an earlier pass and does not count.
    """
    if stage == MISSION_END:
        return _check_summary(Path(mission_dir))
    if dpo_index is None:
        raise ValueError("a stage other than mission-end needs dpo_index")
    path = signal_path(Path(mission_dir), dpo_index, stage)
    if not path.is_file():
        how = _HOW_TO_WRITE.get(stage, "Write the stage signal as your agent file describes.")
        return CompletionResult(False, f"missing artifact: {path}. {how}", None)
    if not_before is not None and path.stat().st_mtime < not_before - MTIME_MARGIN_SECONDS:
        return CompletionResult(
            False,
            f"{path} is older than the lifecycle state, so it is from an earlier pass. "
            f"Write the signal of this pass.",
            None,
        )
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        return CompletionResult(False, f"{path} is not valid JSON: {error}", None)
    problem = signal_problem(data, stage)
    if problem:
        return CompletionResult(False, f"{path}: {problem} (schemas/stage-signal.schema.yaml).", None)
    checkpoint = stage in CHECKPOINT_STAGES and data["decision"] in ("PROCEED", "PARTIAL")
    return CompletionResult(True, "", path, checkpoint)


# ─── SubagentStop hook ────────────────────────────────────────────────────


def find_active_mission(cwd: Path) -> Path | None:
    """The newest .mission-NNN/ in cwd whose execution-state.yaml status is active."""
    try:
        candidates = [p for p in Path(cwd).iterdir() if p.is_dir() and _MISSION_DIR.match(p.name)]
    except OSError:
        return None
    for mission in sorted(candidates, key=lambda p: p.stat().st_mtime, reverse=True):
        state = mission / "execution-state.yaml"
        try:
            match = _STATUS_LINE.search(state.read_text(encoding="utf-8"))
        except OSError:
            continue
        if match and match.group(1) in ACTIVE_STATUSES:
            return mission
    return None


def _provider_name(value: str) -> str:
    """Name a provider as the hook compares it: agents/<stem>.md is mission-control:<stem>."""
    match = re.fullmatch(r"(?:.*/)?agents/([^/]+)\.md", value)
    return f"{NAMESPACE}{match.group(1)}" if match else value


def map_provider(cap_path: Path | str | None, stage: str) -> str | None:
    """The provider the runner resolves for a stage, read without a YAML library.

    lifecycle_runner._resolve_stage_provider takes ``primary.skill`` or else
    ``primary.agent`` of the stage's entry, and falls back to the native agent.
    The map is the block YAML that capability_resolver writes. Returns None when
    the file has a form this reader does not know, so the caller can abstain.
    """
    native = NATIVE_PROVIDERS.get(stage)
    if not cap_path:
        return native
    try:
        lines = session_path(cap_path).read_text(encoding="utf-8").splitlines()
    except OSError:
        return native
    key = re.compile(rf"^['\"]?{re.escape(stage)}['\"]?\s*:\s*$")
    start = next((i for i, line in enumerate(lines) if key.match(line)), None)
    if start is None:
        return native
    fields: dict[str, str] = {}
    in_primary, primary_indent = False, 0
    for line in lines[start + 1:]:
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        indent = len(line) - len(line.lstrip())
        if indent == 0:
            break
        text = line.strip()
        if in_primary:
            if indent <= primary_indent:
                break
            name, _, value = text.partition(":")
            fields[name.strip()] = value.strip().strip("'\"")
            continue
        if text.startswith("primary:"):
            rest = text[len("primary:"):].strip()
            if rest in ("null", "~", ""):
                if rest:
                    return native
                in_primary, primary_indent = True, indent
                continue
            return None
    provider = fields.get("skill") or fields.get("agent")
    return _provider_name(provider) if provider else native


def open_stages(mission_dir: Path) -> list[tuple[int, str, float, str | None]]:
    """(dpo_index, stage, state mtime, provider) for each DPO with a stage that runs now.

    A stage is open when it is the current stage and has no recorded signal.
    With no current stage, the first stage is open until it is completed.
    The provider is the one the runner resolves (map_provider), or None when
    the capability map has a form this reader does not know.
    """
    found = []
    for state_path in sorted(Path(mission_dir).glob("dpo-*/dpo-lifecycle-state.json")):
        match = re.match(r"dpo-(\d+)", state_path.parent.name)
        try:
            state = json.loads(state_path.read_text(encoding="utf-8"))
            mtime = state_path.stat().st_mtime
        except (OSError, ValueError):
            continue
        if not match or not isinstance(state, dict):
            continue
        stage = state.get("current_stage")
        if stage is None and "brainstorm" not in (state.get("completed_stages") or []):
            stage = "brainstorm"
        if not stage or (state.get("stage_signal_paths") or {}).get(stage):
            continue
        provider = map_provider(state.get("capability_map_path"), stage)
        found.append((int(match.group(1)), stage, mtime, provider))
    return found


def own_agent(agent_type: object) -> str | None:
    """The namespaced name of an own stage agent, from either form of agent_type."""
    if not isinstance(agent_type, str):
        return None
    name = agent_type if agent_type.startswith(NAMESPACE) else NAMESPACE + agent_type
    if ":" in agent_type and not agent_type.startswith(NAMESPACE):
        return None
    return name if name in OWN_STAGE_AGENTS.values() else None


def _decision_for_line(mission: Path, line: dict, agent: str, cwd) -> tuple[bool, str]:
    """Check the stage that the dispatch line names, when this agent writes its signal there."""
    dpo_index, stage = line["dpo"], line["stage"]
    if OWN_STAGE_AGENTS.get(stage) != agent:
        return False, ""
    line_mission = session_path(cwd, line["mission_dir"])
    if line_mission.is_dir():
        mission = line_mission
    match = [o for o in open_stages(mission) if o[0] == dpo_index and o[1] == stage]
    if not match:
        return False, ""
    result = check_completion(mission, dpo_index, stage, not_before=match[0][2])
    if result.ok:
        return False, ""
    record_sent_back(line, cwd)
    return True, f"mission-control: DPO {dpo_index} stage {stage} is not complete. {result.reason}"


def record_sent_back(line: dict, cwd) -> None:
    """Append a `sent_back` event for the start of `line`: this stop does not end it (ADR-072).

    dpo_step reads a start as ended when it has more stop events than sent_back events, so the
    rule holds when this hook is off or fails. The lock is the one of state_file_writer.locked_append
    (flock on the file), written here with the standard library."""
    import fcntl  # noqa: PLC0415

    from time_utils import utc_now_iso  # noqa: PLC0415 - standard library only

    path = dispatch_line.events_file(line, cwd)
    event = {"ts": utc_now_iso(), "event": SENT_BACK, "start_id": line["start_id"]}
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8") as f:
            fcntl.flock(f.fileno(), fcntl.LOCK_EX)
            try:
                f.write(json.dumps(event) + "\n")
                f.flush()
            finally:
                fcntl.flock(f.fileno(), fcntl.LOCK_UN)
    except OSError as error:
        print(f"require-completion-artifact: the sent_back event could not be written: {error}", file=sys.stderr)


def hook_decision(payload: dict) -> tuple[bool, str]:
    """Return (block, message) for one SubagentStop input."""
    if payload.get("stop_hook_active"):
        return False, ""
    agent = own_agent(payload.get("agent_type"))
    if agent is None:
        return False, ""
    mission = find_active_mission(session_path(payload.get("cwd")))
    if mission is None:
        return False, ""
    # ADR-072: the dispatch line in the transcript names the DPO and the stage exactly.
    line = dispatch_line.parse_transcript(payload.get("agent_transcript_path"))
    if line and line["dpo"] is not None:
        return _decision_for_line(mission, line, agent, payload.get("cwd"))
    # No line: the old rule. Every open stage this agent could be running: the stages it is the
    # provider of, and the stages whose provider this reader cannot tell.
    roles = [o for o in open_stages(mission)
             if o[3] is None and NATIVE_PROVIDERS.get(o[1]) == agent or o[3] == agent]
    # Act only when the stop maps to exactly one open stage, and that stage
    # is one where this agent writes its own signal.
    if len(roles) != 1 or roles[0][3] is None or OWN_STAGE_AGENTS.get(roles[0][1]) != agent:
        return False, ""
    dpo_index, stage, state_mtime, _ = roles[0]
    result = check_completion(mission, dpo_index, stage, not_before=state_mtime)
    if result.ok:
        return False, ""
    return True, f"mission-control: DPO {dpo_index} stage {stage} is not complete. {result.reason}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--hook", action="store_true", help="read a SubagentStop input on stdin")
    parser.add_argument("--mission-dir", type=Path)
    parser.add_argument("--dpo", type=int)
    parser.add_argument("--stage")
    try:
        args = parser.parse_args(argv)
    except SystemExit as exit_:
        return 2 if exit_.code else 0

    if args.hook:
        try:
            payload = json.loads(sys.stdin.read() or "{}")
        except ValueError as error:
            print(f"require-completion-artifact: the hook input is not JSON: {error}", file=sys.stderr)
            return 1
        block, message = hook_decision(payload if isinstance(payload, dict) else {})
        if message:
            print(message, file=sys.stderr)
        return BLOCK_EXIT if block else 0

    stages = set(LIFECYCLE_STAGES) | {MISSION_END}
    if args.mission_dir is None or args.stage is None:
        print("usage: --mission-dir D --dpo N --stage S, or --hook", file=sys.stderr)
        return 2
    if args.stage not in stages:
        print(f"usage: unknown stage {args.stage!r}", file=sys.stderr)
        return 2
    if args.stage != MISSION_END and args.dpo is None:
        print("usage: --dpo is required for a DPO stage", file=sys.stderr)
        return 2
    result = check_completion(args.mission_dir, args.dpo, args.stage)
    if not result.ok:
        print(result.reason)
        return 1
    return 0


if __name__ == "__main__":
    import caller_folder
    caller_folder.enter(2)
    sys.exit(main())
