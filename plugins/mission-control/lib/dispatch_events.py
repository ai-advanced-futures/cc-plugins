# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
"""Start and stop events of each agent start, and the layer rule (ADR-072).

The only writer of a `start` event and of a `stop` event.

- record_start: the PostToolUse hook (record-subagent-start.sh) gives it each start that
  launched. PreToolUse is too early: the host runs those hooks in parallel, so a start that one
  of them refuses would still get an event. A prompt with a dispatch line gives a `start` event
  in the events file of the line's DPO. A prompt with no line is not a start of a mission: nothing.
- record_stop: the SubagentStop hook (record-subagent-stop.sh) gives it each stop. A transcript
  with a dispatch line gives a `stop` event with the same `start_id`. No line: nothing.
- out_starts: the starts that have no stop yet.
- line_rule: while a mission of the session is active, each start of an agent of
  MISSION_AGENTS carries a dispatch line of that mission. A line of no DPO names a start of
  revalidation/starts.json, for the same stage and agent.
- layer_rule: only the session starts agents. A start from inside an agent of this plugin is
  refused while a mission is active. `dpo-worker` may start an agent of another plugin, because
  a skill that it runs may need one.

Apart from state_file_writer (locked_append), this file uses only the standard library.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import dispatch_line  # noqa: E402
from session_folder import session_path  # noqa: E402
from state_file_writer import locked_append  # noqa: E402
from time_utils import utc_now_iso  # noqa: E402

EVENTS_FILE = dispatch_line.EVENTS_FILE
NAMESPACE = "mission-control:"
START_TOOLS = ("Agent", "Task")
WORKER = "dpo-worker"
REVALIDATION_DIR = dispatch_line.REVALIDATION_DIR
# The switches of the two hooks that write the events (hooks/hooks.json). A message that waits on
# an event names the switch, so a person can see that the hook is off (Review Focus 2).
START_SWITCH = "CC_PLUGINS_MISSION_CONTROL_RECORD_SUBAGENT_START_ENABLED"
STOP_SWITCH = "CC_PLUGINS_MISSION_CONTROL_RECORD_SUBAGENT_STOP_ENABLED"

# The agents of this plugin that a mission start can carry: the agents of a SESSION_STARTS stage,
# of the revalidation, and of a DPO route (dpo_step, gate-protocol.yaml, a capability map). The
# line rule applies only to them. tests/unit/test_line_rule_scope.py holds this set against those
# sources, and holds the two sets against the files in agents/.
MISSION_AGENTS = frozenset({
    "brain-contribution-agent", "brainstorm-agent", "decision-agent", "devils-advocate-agent",
    "discoverer", "dod-generator", "dpo-dispatcher", "dpo-worker", "eval-agent", "mission-adapter",
    "plan-auditor", "planner", "shadow-agent", "sim-agent", "synthesis-discipline-stage-agent",
    "synthesizer-agent", "validate-agent",
})
# The other agents of this plugin, with the reason. No mission start carries them, so a start of
# one needs no dispatch line, even while a mission runs.
OUTSIDE_A_MISSION = {
    "discovery-scanner": "/mission-control:discover starts it to scan the installed plugins",
    "agentic-pricing-engagement-agent": "its skill starts it for a pricing engagement",
    "orchestrator": "the session reads it; no one starts it",
    "pre-flight": "its command or skill runs before a mission",
    "cleanup-agent": "its command, /mission-control:cleanup, starts it",
    "recover-agent": "its command, /mission-control:recover, starts it",
}

# The parent -> child pairs that layer_rule lets start during a mission (MC ADR-072 decision 11,
# PLAN-STORY-1054 R3). The pricing route and the discover route start 1 child each, and that child
# is in OUTSIDE_A_MISSION and starts no agent (tests/unit/test_layer_rule_pairs.py holds this).
ALLOWED_CHILDREN = frozenset({
    ("dpo-worker", "agentic-pricing-engagement-agent"),
    ("discoverer", "discovery-scanner"),
})


def events_path(line: dict, cwd=None) -> Path:
    """The events file of a dispatch line (dispatch_line.events_file)."""
    return dispatch_line.events_file(line, cwd)


def _append(path: Path, event: dict) -> None:
    with locked_append(path) as f:
        f.write(json.dumps(event) + "\n")


def record_start(payload: dict) -> dict | None:
    """Write the start event of one PostToolUse input; return it, or None when nothing was written.

    A prompt with no dispatch line is not a start of a mission, so it writes nothing."""
    tool_input = _g1 if isinstance(_g1 := payload.get("tool_input"), dict) else {}
    line = dispatch_line.parse(tool_input.get("prompt") or "")
    if not line:
        return None
    event = {"ts": utc_now_iso(), "event": "start", "start_id": line["start_id"],
             "subagent": tool_input.get("subagent_type", ""), "stage": line["stage"],
             "dispatched_by": payload.get("agent_type") or "session"}
    try:
        _append(events_path(line, payload.get("cwd")), event)
    except (OSError, TimeoutError):
        return None
    return event


def record_stop(payload: dict) -> dict | None:
    """Write the stop event of one SubagentStop input whose transcript holds a dispatch line."""
    line = dispatch_line.parse_transcript(payload.get("agent_transcript_path"))
    if not line:
        return None
    event = {"ts": utc_now_iso(), "event": "stop", "start_id": line["start_id"],
             "agent_id": payload.get("agent_id", ""), "agent_type": payload.get("agent_type", "")}
    try:
        _append(events_path(line, payload.get("cwd")), event)
    except (OSError, TimeoutError):
        return None
    return event


def out_starts(events_path) -> list[dict]:
    """The start events with no stop event of the same start_id, in file order.

    The join does not depend on line order: a stop written before its start still closes it.
    """
    try:
        text = Path(events_path).read_text(encoding="utf-8")
    except OSError:
        return []
    events = []
    for raw in text.splitlines():
        try:
            event = json.loads(raw)
        except ValueError:
            continue
        if isinstance(event, dict) and event.get("start_id"):
            events.append(event)
    stopped = {e["start_id"] for e in events if e.get("event") == "stop"}
    return [e for e in events if e.get("event") == "start" and e["start_id"] not in stopped]


def own_agent_name(agent_type, plugin_root) -> str | None:
    """The bare name when agent_type, with or without "mission-control:", is a file in agents/."""
    if not isinstance(agent_type, str):
        return None
    name = agent_type[len(NAMESPACE):] if agent_type.startswith(NAMESPACE) else agent_type
    if not name or ":" in name or "/" in name:
        return None
    return name if (Path(plugin_root) / "agents" / f"{name}.md").is_file() else None


LINE_COMMANDS = ("Get the line from the command that gives the start, and pass its prompt as it is: "
                 "dpo_step.py step for a stage of a DPO; plan_revalidation.py prepare or prepare-replan for "
                 "the revalidation; plan_revalidation.py line --stage <phase-a|mission-end|reconcile|plan-audit> "
                 "for a start of the session.")
_DISPATCH_MODEL = re.compile(r"""^dispatch_model:\s*["']?session["']?\s*$""", re.M)


_DISPATCH_SESSION = re.compile(r"""^dispatch_session_id:\s*["']?([^"'\s#]+)["']?\s*$""", re.M)


def owner_session(mission) -> str | None:
    """The dispatch_session_id that dpo_step.py begin wrote in the mission, or None."""
    try:
        text = (Path(mission) / "execution-state.yaml").read_text(encoding="utf-8")
    except OSError:
        return None
    match = _DISPATCH_SESSION.search(text)
    return match.group(1) if match else None


def in_bound(mission, session_id) -> bool:
    """True when the guards of the mission hold a start of session_id (PLAN-STORY-1054 R1).
    A mission with no owner session, or an input with no session id, is in the bound."""
    owner = owner_session(mission)
    if not owner or not isinstance(session_id, str) or not session_id:
        return True
    return owner == session_id


def session_mission(cwd, session_id=None) -> Path | None:
    """The active mission in cwd when the session dispatches it (dpo_step.py begin wrote
    `dispatch_model: session`) and session_id is its owner session (in_bound); else None."""
    from completion_artifact import find_active_mission  # noqa: PLC0415 - standard library only

    mission = find_active_mission(session_path(cwd))
    try:
        text = (mission / "execution-state.yaml").read_text(encoding="utf-8") if mission else ""
    except OSError:
        return None
    if not _DISPATCH_MODEL.search(text):
        return None
    return mission if in_bound(mission, session_id) else None


def _same(a: Path, b: Path) -> bool:
    try:
        return a.resolve() == b.resolve()
    except OSError:
        return False


def line_rule(payload: dict, mission: Path | None) -> tuple[bool, str]:
    """(allow, message) for one PreToolUse input. `mission` is session_mission(cwd)."""
    if payload.get("tool_name") not in START_TOOLS or mission is None:
        return True, ""
    tool_input = _g2 if isinstance(_g2 := payload.get("tool_input"), dict) else {}
    agent = tool_input.get("subagent_type")
    if not isinstance(agent, str) or not agent.startswith(NAMESPACE) or agent[len(NAMESPACE):] not in MISSION_AGENTS:
        return True, ""
    line = dispatch_line.parse(_g3 if isinstance(_g3 := tool_input.get("prompt"), str) else "")
    if line is None:
        return False, (f"BLOCKED: a start of {agent} in mission {mission.name} needs a dispatch line as the "
                       f"first line of its prompt (ADR-072). {LINE_COMMANDS}")
    line_mission = session_path(payload.get("cwd"), line["mission_dir"])
    if not _same(line_mission, mission):
        return False, (f"BLOCKED: the dispatch line of this start names {line['mission_dir']}, which is not the "
                       f"active mission {mission}. {LINE_COMMANDS}")
    if line["dpo"] is None or line["stage"] in dispatch_line.STAGES_WITHOUT_A_DPO:
        try:
            book = json.loads((mission / REVALIDATION_DIR / "starts.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            book = {}
        starts = book.get("starts") if isinstance(book, dict) else None
        if not any(isinstance(s, dict) and s.get("start_id") == line["start_id"] and s.get("stage") == line["stage"]
                   and s.get("subagent_type") == agent for s in starts or []):
            return False, (f"BLOCKED: no command gave the start {line['start_id']} of stage {line['stage']} to "
                           f"{agent}: it is not in revalidation/starts.json. {LINE_COMMANDS}")
    return True, ""


def layer_rule(payload: dict, plugin_root, mission_active: bool) -> tuple[bool, str]:
    """(allow, message) for one PreToolUse input. Only the session starts agents."""
    if payload.get("tool_name") not in START_TOOLS:
        return True, ""
    if not mission_active:
        return True, ""
    # Only a subagent input has agent_id. A session started with --agent also has agent_type
    # (hooks reference), and its starts are starts of the session.
    agent_type = payload.get("agent_type")
    if not agent_type or not payload.get("agent_id"):
        return True, ""
    parent = own_agent_name(agent_type, plugin_root)
    if parent is None:
        return True, ""
    tool_input = _g4 if isinstance(_g4 := payload.get("tool_input"), dict) else {}
    subagent_type = tool_input.get("subagent_type", "")
    if (parent, own_agent_name(subagent_type, plugin_root)) in ALLOWED_CHILDREN:
        return True, ""
    if parent == WORKER:
        if own_agent_name(subagent_type, plugin_root) is None:
            return True, ""
        # dpo-worker has no request section: a failed route is its way out (agents/dpo-worker.md).
        return False, (f"BLOCKED: only the session starts agents (ADR-072). {agent_type} may start an agent of "
                       f"another plugin, not {subagent_type}. Write the route as failed in worker-result.json, "
                       f"and go on.")
    return False, (f"BLOCKED: only the session starts agents (ADR-072). {agent_type} tried to start "
                   f"{subagent_type}. Write a request file and stop.")
