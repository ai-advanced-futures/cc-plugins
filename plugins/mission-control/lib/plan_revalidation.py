# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml", "ruamel.yaml", "jsonschema"]
# ///
"""The plan revalidation after each wave (ADR-073, design part 10).

When the DPOs of a wave have ended, in any way, the rest of the plan is checked against the
mission's WHY, WHAT and WHEN before a DPO that has not begun may start. The judge is
mission-control:mission-adapter. This script prepares its input, records its verdict, applies
the change the verdict asks for, and guards the next start.

Command line (exit 0; 1 with `ERROR: ` lines on stderr and nothing written; 2: usage or an unknown caller folder):
  plan_revalidation.py guard          --mission-dir <dir> [--dpo <N>]
  plan_revalidation.py when           --mission-dir <dir> --plan <plan>
  plan_revalidation.py prepare        --mission-dir <dir> --plan <plan> --after-dpos <N,N> --mode <mode>
  plan_revalidation.py record         --mission-dir <dir> --plan <plan> --after-dpos <N,N> --mode <mode> [--answer <text>]
  plan_revalidation.py apply-gap-fill --mission-dir <dir> --plan <plan> --after-dpo <N> [--unmet-criteria <text>...]
  plan_revalidation.py prepare-replan --mission-dir <dir> --plan <plan>
  plan_revalidation.py check-replan   --mission-dir <dir> --plan <plan> --candidate <file>
  plan_revalidation.py apply-replan   --mission-dir <dir> --plan <plan> --candidate <file> --approved-by <human|rule>
  plan_revalidation.py drop-replan    --mission-dir <dir> --reason <text>
  plan_revalidation.py end-mission    --mission-dir <dir> --plan <plan> --reason <text>
  plan_revalidation.py line           --mission-dir <dir> --stage <stage> --agent <subagent_type>

The rules:
- An ended DPO owes a record until `record` writes `dpos.<N>.revalidation`. Only `record`
  writes that field. The DPOs of `revalidation.baseline` (ended before `begin`) owe none.
- `guard` holds a DPO that has not begun (no start event) while an ended DPO owes a record,
  or while a recorded change (gap fill, replan, end of the mission) has not been applied.
  `dpo_step.py step`, `next_wave.py next` and `write-heartbeat.sh` all read `guard`.
- `due` gives the DPOs to revalidate now: none while a DPO of the wave is still in flight.
- Every decision but PROCEED spends a counter that only goes up: `replans` at `record`,
  `gap_fill_dpos` at `apply-gap-fill`. So a mission cannot loop.
- WHEN is computed here (`when`), from the script's clock stamps. No model supplies a time.
- `line` gives the dispatch line of a start that the session makes outside a DPO (SESSION_STARTS),
  and records it in revalidation/starts.json, where write-heartbeat.sh looks for it. A
  `mission-end` line waits on `guard`, like the mission-end start.
"""
from __future__ import annotations

from typing import Any, cast

import argparse
import hashlib
import json
import os
import shutil
import sys
from datetime import date, datetime, time, timedelta, timezone
from enum import Enum
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

if __name__ == "__main__":
    sys.dont_write_bytecode = True  # the imports write no cache file into the plugin folder

import descriptor_file  # noqa: E402
import dispatch_events  # noqa: E402
import dispatch_line  # noqa: E402
import dpo_step  # noqa: E402
import lifecycle_router  # noqa: E402
import lifecycle_runner  # noqa: E402
import next_wave  # noqa: E402
import routing_telemetry  # noqa: E402
import yaml  # noqa: E402
from atomic_write import atomic_write_text  # noqa: E402
from dpo_path_resolver import DPOPathError, resolve_dpo_dir  # noqa: E402
from plan_entry import depends_on  # noqa: E402
from state_file_writer import locked_append, locked_state_write  # noqa: E402
from time_utils import utc_now_iso  # noqa: E402


class PlanDecision(str, Enum):
    """The verdict on the rest of the plan. Not `outer_loop_decision`, the verdict on one DPO."""
    PROCEED = "PROCEED"
    GAP_FILL = "GAP_FILL"
    REPLAN = "REPLAN"
    ABORT = "ABORT"


DECISIONS = tuple(d.value for d in PlanDecision)
AXES = ("WHY", "WHAT", "WHEN")
RECORD_SCHEMA = "mission-control-revalidation/1"
INPUT_SCHEMA = "mission-control-revalidation-input/1"
REPLAN_INPUT_SCHEMA = "mission-control-replan-input/1"
STARTS_SCHEMA = "mission-control-revalidation-starts/1"
RECORD_KEYS = ("schema", "after_dpos", "decision", "axes", "reason", "affected_dpos", "gaps", "findings")

MAX_INPUT_BYTES = 16000
MAX_REMAINING_LISTED = 40
MAX_SUMMARY_CHARS = 1200
MAX_LESSONS = 5
MAX_LESSON_CHARS = 300
MAX_REASON_CHARS = 300
MAX_FINDING_CHARS = 300
MAX_GAPS = 5
MAX_GAP_CHARS = 200
MAX_REPLANS = 3
MAX_AUTOMATED_REPLANS = 2
MAX_GAP_FILL_DPOS = 5
MAX_GAP_FILL_PER_DPO = 2
VELOCITY_MIN = 0.25
VELOCITY_MAX = 4.0
MAX_RECORD_BYTES = 1000
MAX_DIFF_BYTES = 1500
_FIELD_CHARS = 200
_NAME_CHARS = 80
_LAST_DECISIONS = 3

MODES = ("interactive", "automated", "yolo")
STAGE = "revalidation"
JUDGE = "mission-control:mission-adapter"
PLANNER = "mission-control:planner"
AUDITOR = "mission-control:plan-auditor"
STARTS_FILE = "starts.json"
LOG_FILE = "log.jsonl"
PRE_FLIGHT = "pre-flight.yaml"
NO_BUDGET_NOTE = "the mission records no time budget"
# The keys of plan-audit.yaml that count as failures, and the list a replan audit may add.
AUDIT_FAILURE_KEYS = ("failures", "required_capability_gaps", "tdd_violations")
# The keys of the Mission Summary DPO that a replan may change: its wait list names the new DPOs.
SUMMARY_FREE_KEYS = ("depends_on", "dependencies")
IN_FLIGHT = ("running", "owed", "waiting_answer")

NEXT = {"PROCEED": "next_wave", "GAP_FILL": "apply_gap_fill", "REPLAN": "replan", "ABORT": "end_mission"}
COMMAND = {"apply_gap_fill": "apply-gap-fill", "replan": "prepare-replan", "end_mission": "end-mission"}
ADD_GAP_FILL, GO_ON, ABORT_IT = "Add a gap-fill DPO", "Go on without it", "Abort the mission"
APPROVE, KEEP = "Approve the new plan", "Keep the current plan"
CONTINUE, PAST_TIME = "Continue anyway", "Go on past the time limit"
ANSWERS = {ADD_GAP_FILL: "GAP_FILL", GO_ON: "PROCEED", ABORT_IT: "ABORT", APPROVE: "REPLAN", KEEP: "PROCEED",
           CONTINUE: "PROCEED", PAST_TIME: "PROCEED"}
RUN = 'uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/lib/plan_revalidation.py"'


class RevalidationError(Exception):
    """A refusal: the command prints one `ERROR: ` line per line of the message and exits 1."""


# ─── small readers ──────────────────────────────────────────────────────


def _now() -> datetime:
    return datetime.fromisoformat(utc_now_iso())


def _number(value):
    return next_wave._number(value)


def _cut(text, limit: int) -> str:
    text = " ".join(str(text or "").split()) if limit <= _FIELD_CHARS else str(text or "")
    return text if len(text) <= limit else text[:limit - 3] + "..."


def _lines(items, count: int, chars: int) -> list[str]:
    return [_cut(x, chars) for x in list(items or [])[:count]]


def _state(mission: Path) -> dict:
    return dpo_step._read_exec(mission)


def _rev(state: dict) -> dict:
    found = (state or {}).get("revalidation")
    return found if isinstance(found, dict) else {}


def counters(state: dict) -> dict:
    """The counters of the mission, with their defaults. They only go up."""
    found = _rev(state).get("counters") or {}
    return {"replans": int(found.get("replans") or 0), "gap_fill_dpos": int(found.get("gap_fill_dpos") or 0),
            "gap_fill_by_dpo": {str(k): int(v) for k, v in (found.get("gap_fill_by_dpo") or {}).items()}}


def _live_counters(state: dict) -> dict:
    rev = state.setdefault("revalidation", {})
    rev["counters"] = counters(state)
    return rev["counters"]


def spend(state: dict, decided: dict) -> None:
    """Spend the counter of a recorded decision: a REPLAN spends one replan."""
    if decided["decision"] == "REPLAN":
        _live_counters(state)["replans"] += 1


def count_gap_fill(state: dict, source: int) -> None:
    """Spend one gap-fill DPO, for the mission and for its source DPO."""
    found = _live_counters(state)
    found["gap_fill_dpos"] += 1
    found["gap_fill_by_dpo"][str(source)] = found["gap_fill_by_dpo"].get(str(source), 0) + 1


def _ids_arg(value: str) -> list[int]:
    try:
        ids = sorted({int(v) for v in value.split(",") if v.strip()})
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"{value!r} is not a list of DPO ids") from exc
    if not ids:
        raise argparse.ArgumentTypeError("give at least one DPO id")
    return ids


def _ids_text(ids) -> str:
    return "-".join(str(n) for n in sorted(ids))


def _folder(mission: Path) -> Path:
    return mission / dispatch_events.REVALIDATION_DIR


def _record_path(mission: Path, after) -> Path:
    return _folder(mission) / f"after-{_ids_text(after)}.json"


def _input_path(mission: Path, after) -> Path:
    return _folder(mission) / f"after-{_ids_text(after)}-input.json"


def _read_json(path: Path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_text(path, json.dumps(data, separators=(",", ":")) + "\n")


def _load_yaml(path: Path, what: str) -> dict:
    try:
        data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise RevalidationError(f"cannot read the {what} {path}: {' '.join(str(exc).split())}") from exc
    if not isinstance(data, dict) or not isinstance(data.get("dpos"), list):
        raise RevalidationError(f"the {what} {path} has no `dpos` list")
    return data


def _plan_ids(plan: dict) -> list:
    return [_number(d.get("id")) for d in plan.get("dpos") or [] if isinstance(d, dict)]


def _pre_flight(mission: Path, required: bool = True) -> dict:
    """<mission_dir>/pre-flight.yaml, else .mission-control/pre-flight.yaml of the project."""
    paths = (mission / PRE_FLIGHT, mission.parent / ".mission-control" / PRE_FLIGHT)
    for path in paths:
        if path.is_file():
            try:
                data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
            except (OSError, yaml.YAMLError) as exc:
                raise RevalidationError(f"cannot read {path}: {' '.join(str(exc).split())}") from exc
            return data if isinstance(data, dict) else {}
    if required:
        raise RevalidationError(f"no pre-flight file: neither {paths[0]} nor {paths[1]} exists; run pre-flight")
    return {}


def _events(mission: Path, n: int) -> list[dict]:
    return dpo_step._events(dpo_step._events_file(mission, n))


def _has_start(mission: Path, n: int) -> bool:
    """Begun (design 10.4): the hook has written at least one start event for the DPO."""
    return any(e.get("event") == "start" for e in _events(mission, n))


def _phases(mission: Path) -> dict[int, str]:
    """The phase of each DPO that the state or a folder names (dpo_step.status, the one rule)."""
    return {line["dpo"]: line["state"] for line in dpo_step.status(mission)}


def _cancelled(state: dict, n: int) -> bool:
    return (dpo_step._dpo_entry(state, n) or {}).get("status") == "cancelled"


# ─── the guard ──────────────────────────────────────────────────────────


ENDING = "the mission is ending (revalidation.ended is set): no record is owed"


def _ending(state: dict) -> bool:
    """True after end-mission wrote revalidation.ended."""
    return isinstance(_rev(state).get("ended"), dict)


def _refuse_when_ending(state: dict) -> None:
    if _ending(state):
        raise RevalidationError(ENDING)


def owed(mission_dir, state: dict | None = None, phases: dict | None = None) -> list[int]:
    """The ended DPOs outside revalidation.baseline that have no dpos.<N>.revalidation.

    After end-mission, no DPO owes a record (MC ADR-073 decision 13, PLAN-STORY-1054 R2): a DPO
    that was in flight at the ABORT ends through dpo_step.py, and the mission ends."""
    mission = Path(mission_dir)
    state = _state(mission) if state is None else state
    if _ending(state):
        return []
    phases = _phases(mission) if phases is None else phases
    rev = _rev(state)
    baseline = set(rev.get("baseline") or [])
    return sorted(n for n, phase in phases.items() if phase == "ended" and n not in baseline
                  and not (dpo_step._dpo_entry(state, n) or {}).get("revalidation"))


def held_by(mission_dir, state: dict | None = None) -> list[int]:
    """The DPOs that hold a new start: those that owe a record, and those of a change not applied."""
    state = _state(Path(mission_dir)) if state is None else state
    pending = _rev(state).get("pending") or {}
    return sorted(set(owed(mission_dir, state)) | set(pending.get("after_dpos") or []))


def in_flight(mission_dir, state: dict | None = None, phases: dict | None = None) -> list[int]:
    """The DPOs in flight (design 10.4): a start event, and not yet ended. A DPO that Phase A
    marked but no one started is not in flight. due, guard and prepare all use this one rule."""
    mission = Path(mission_dir)
    state = _state(mission) if state is None else state
    phases = _phases(mission) if phases is None else phases
    return sorted(n for n, p in phases.items()
                  if p in IN_FLIGHT and not _cancelled(state, n) and _has_start(mission, n))


def due(mission_dir) -> list[int]:
    """The DPOs to revalidate now. Empty while a DPO is in flight: the wave is not over."""
    mission = Path(mission_dir)
    state = _state(mission)
    phases = _phases(mission)
    if in_flight(mission, state, phases):
        return []
    pending = _rev(state).get("pending") or {}
    return sorted(set(owed(mission, state, phases)) | set(pending.get("after_dpos") or []))


def guard(mission_dir, dpo: int | None) -> tuple[bool, str]:
    """(True, "") or (False, message). A DPO that has begun goes on: that is its wave finishing.
    `dpo` None is a mission-end start."""
    mission = Path(mission_dir)
    state = _state(mission)
    phases = _phases(mission)
    ended = owed(mission, state, phases)
    pending = _rev(state).get("pending") or {}
    if not ended and not pending:
        return True, ""
    if dpo is not None and _has_start(mission, dpo):
        return True, ""
    what = f"a start of DPO {dpo}" if dpo is not None else "the mission-end start"
    if pending:
        ids = ",".join(map(str, pending.get("after_dpos") or []))
        command = COMMAND.get(cast(str, pending.get("next")), pending.get("next"))
        return False, (f"BLOCKED: {what} waits. The revalidation after DPO {ids} decided {pending.get('decision')}, "
                       f"and the change is not applied. Run first: {RUN} {command} --mission-dir {mission} ...")
    flight = in_flight(mission, state, phases)
    ids = ",".join(map(str, ended))
    then = (f"When DPO {', '.join(map(str, flight))} has ended, run" if flight else "Run")
    return False, (f"BLOCKED: {what} waits. DPO {ids} ended, and the rest of the plan was not checked against "
                   f"the mission's WHY, WHAT and WHEN. {then}: {RUN} prepare --mission-dir {mission} --plan <plan> "
                   f"--after-dpos <the ids that next_wave.py next lists under revalidate> --mode <mode>; start the "
                   f"judge it prints; then run record.")


# ─── WHEN ───────────────────────────────────────────────────────────────


def _time(value) -> datetime | None:
    try:
        found = value if isinstance(value, datetime) else datetime.fromisoformat(str(value))
    except (TypeError, ValueError):
        return None
    return found.replace(tzinfo=timezone.utc) if found.tzinfo is None else found


def _deadline(value) -> datetime | None:
    """The `deadline` of pre-flight.yaml: an ISO 8601 date (the end of that day, UTC) or date-time."""
    if value is None:
        return None
    problem = (f"pre-flight.yaml `deadline` is {value!r}: write an ISO 8601 date or date-time, "
               f"for example 2026-12-31 or 2026-12-31T17:00:00+00:00")
    if isinstance(value, datetime):
        found = value
    elif isinstance(value, date):
        found = datetime.combine(value, time(23, 59, 59), tzinfo=timezone.utc)
    elif isinstance(value, str):
        text = value.strip()
        try:
            found = (datetime.combine(date.fromisoformat(text), time(23, 59, 59), tzinfo=timezone.utc)
                     if len(text) == 10 else datetime.fromisoformat(text))
        except ValueError as exc:
            raise RevalidationError(problem) from exc
    else:
        raise RevalidationError(problem)
    found = found.replace(tzinfo=timezone.utc) if found.tzinfo is None else found
    return found.astimezone(timezone.utc)


def _hours_of(entry: dict) -> float:
    for key in ("duration_with_buffer", "duration_hours"):
        value = entry.get(key)
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            return float(value)
    return 0.0


def _state_entries(state: dict) -> dict:
    dpos = (state or {}).get("dpos")
    items = dpos.items() if isinstance(dpos, dict) else [(d.get("dpo_index") or d.get("id"), d)
                                                         for d in dpos or [] if isinstance(d, dict)]
    return {_number(k): v for k, v in items if isinstance(v, dict) and isinstance(_number(k), int)}


def when(state: dict, plan: dict, pre_flight: dict, now: datetime) -> dict:
    """The WHEN of the mission, computed from the script's clock stamps. No model supplies a time."""
    entries = _state_entries(state)
    planned = {_number(d.get("id")): d for d in (plan or {}).get("dpos") or [] if isinstance(d, dict)}
    baseline = set(_rev(state).get("baseline") or [])
    active = done_hours = done_estimate = 0.0
    ended = set(baseline)
    for n, entry in entries.items():
        if entry.get("status") == "cancelled":
            ended.add(n)
        start = _time(entry.get("started_at"))
        stop = _time(entry.get("ended_at"))
        if stop is not None or entry.get("result"):
            ended.add(n)
        if start is None:
            continue
        span = max(0.0, ((stop or now) - start).total_seconds() / 3600)
        active += span
        if stop is not None and n in planned:
            done_hours += span
            done_estimate += _hours_of(planned[n])
    velocity = min(VELOCITY_MAX, max(VELOCITY_MIN, done_hours / done_estimate)) if done_estimate > 0 else 1.0
    remaining = sum(_hours_of(d) for n, d in planned.items() if n not in ended)
    projected = active + velocity * remaining
    budget = ((state or {}).get("when") or {}).get("budget_hours")
    budget = float(budget) if isinstance(budget, (int, float)) and not isinstance(budget, bool) else None
    deadline = _deadline((pre_flight or {}).get("deadline"))
    if ((budget is not None and active > budget) or (deadline is not None and now > deadline)
            or (deadline is not None and now + timedelta(hours=projected - active) > deadline)):
        verdict = "over"
    elif budget is not None and projected > budget:
        verdict = "at_risk"
    else:
        verdict = "ok"
    clock = (state or {}).get("clock") or {}
    out = {"budget_hours": budget, "active_hours": round(active, 4), "velocity": round(velocity, 4),
           "projected_hours": round(projected, 4), "deadline": deadline.isoformat() if deadline else None,
           "verdict": verdict, "started_at": clock.get("started_at"), "clock_source": clock.get("source")}
    if budget is None and deadline is None:
        out["note"] = NO_BUDGET_NOTE
    return out


# ─── what the DPOs left ─────────────────────────────────────────────────


def _dpo_dir(mission: Path, n: int) -> Path | None:
    try:
        return resolve_dpo_dir(mission, n)
    except DPOPathError:
        return None


def _facts(mission: Path, n: int, state: dict) -> dict:
    """The end of DPO n: its result, its reason, and the validate signal."""
    folder = _dpo_dir(mission, n)
    entry = dpo_step._dpo_entry(state, n) or {}
    signal = (_read_json(folder / "stages" / "validate" / "stage-signal.json") if folder else None) or {}
    result, reason, record = entry.get("result"), entry.get("reason") or "", {}
    for name, end in (("rejected.json", "rejected"), ("escalated.json", "escalated")):
        found = _read_json(folder / name) if folder else None
        if isinstance(found, dict):
            result, record = result or end, found
            reason = found.get("reason") or reason
    gaps = list(signal.get("outcome_gaps") or record.get("final_outcome_gaps") or [])
    return {"result": result or "complete", "reason": reason, "outcome_achieved": signal.get("outcome_achieved"),
            "outcome_gaps": gaps, "outer_loop_decision": signal.get("outer_loop_decision"),
            "lessons": signal.get("lessons") or []}


def unmet_of(facts: dict, n: int) -> list[str]:
    """The criteria DPO n did not meet. Empty for a DPO that ended well with its outcome."""
    gaps = facts["outcome_gaps"]
    if facts["result"] == "rejected":
        found = gaps or [f"DPO {n} was rejected: {facts['reason']}"]
    elif facts["result"] == "escalated":
        found = gaps or [f"DPO {n} was escalated: {facts['reason']}"]
    elif facts["result"] == "partial":
        found = gaps or ["the validate checkpoint accepted a partial result"]
    elif facts["outcome_achieved"] is False:
        found = gaps or ["the outcome was not achieved"]
    else:
        found = []
    return _lines(found, MAX_GAPS, MAX_GAP_CHARS)


def _summary_path(mission: Path, n: int) -> Path | None:
    folder = _dpo_dir(mission, n)
    return folder / "summaries" / f"dpo{n}-summary.md" if folder else None


def _summary_text(n: int, plan_entry: dict, facts: dict) -> str:
    lines = [f"# DPO {n} summary", "", f"Name: {plan_entry.get('name') or plan_entry.get('title') or ''}",
             f"Result: {facts['result']}"]
    if facts["reason"]:
        lines.append(f"Reason: {facts['reason']}")
    lines += [f"Outcome: {plan_entry.get('outcome') or ''}", f"Outcome achieved: {facts['outcome_achieved']}"]
    if facts["outcome_gaps"]:
        lines += ["Gaps:", *[f"- {g}" for g in facts["outcome_gaps"]]]
    return "\n".join(lines) + "\n"


def write_missing_summaries(mission: Path, plan: dict, after, state: dict) -> list[Path]:
    """Write dpo-N/summaries/dpoN-summary.md for each DPO of `after` that has none."""
    planned = {_number(d.get("id")): d for d in plan["dpos"] if isinstance(d, dict)}
    written = []
    for n in after:
        path = _summary_path(mission, n)
        if path is None or path.is_file():
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_text(path, _summary_text(n, planned.get(n) or {}, _facts(mission, n, state)))
        written.append(path)
    return written


# ─── the judge's input ──────────────────────────────────────────────────


def _record_form(after) -> dict:
    return {"schema": RECORD_SCHEMA, "after_dpos": list(after), "decision": " | ".join(DECISIONS),
            "axes": "a subset of WHY, WHAT, WHEN; empty only for PROCEED",
            "reason": f"at most {MAX_REASON_CHARS} characters",
            "affected_dpos": "the ids of remaining DPOs that the decision touches",
            "findings": f"WHY, WHAT, WHEN: what you found on each, one line of at most {MAX_FINDING_CHARS} characters",
            "gaps": f"GAP_FILL only: 1 to {MAX_GAPS} lines of at most {MAX_GAP_CHARS} characters"}


def _remaining_item(d: dict, summary, flight: set) -> dict:
    n = _number(d.get("id"))
    item = {"id": n, "name": _cut(d.get("name") or d.get("title"), _NAME_CHARS),
            "pathway": _cut(d.get("pathway"), _FIELD_CHARS), "outcome": _cut(d.get("outcome"), _FIELD_CHARS),
            "depends_on": depends_on(d)[0], "hours": _hours_of(d), "running": n in flight}
    if n == summary:
        item["mission_summary"] = True
    return item


def _last_decisions(mission: Path) -> list[dict]:
    path = _folder(mission) / LOG_FILE
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    found = []
    for raw in lines:
        try:
            item = json.loads(raw)
        except ValueError:
            continue
        if isinstance(item, dict) and item.get("event") == "record":
            found.append({"after_dpos": item.get("after_dpos"), "decision": item.get("decision"),
                          "reason": _cut(item.get("reason"), _FIELD_CHARS)})
    return found[-_LAST_DECISIONS:]


def _size(data) -> int:
    return len((json.dumps(data, separators=(",", ":")) + "\n").encode())


def build_input(mission_dir: Path, plan_path: Path, after_dpos: list[int], now: datetime) -> dict:
    """The judge's input file, at most MAX_INPUT_BYTES. Writes nothing."""
    mission = Path(mission_dir)
    plan = _load_yaml(plan_path, "plan")
    pre = _pre_flight(mission)
    state = _state(mission)
    try:
        dpos, ended, ended_well, running, owed_, run_anyway = next_wave.read_mission(Path(plan_path), mission)
    except ValueError as exc:
        raise RevalidationError(str(exc)) from exc
    waves = next_wave.next_wave(dpos, ended, ended_well, running=running, owed=owed_, run_anyway=run_anyway)
    summary = next_wave.find_summary(dpos)[0]
    planned = {_number(d.get("id")): d for d in dpos}
    flight = set(running) | set(owed_)
    remaining = [_remaining_item(d, summary, flight) for d in dpos if _number(d.get("id")) not in ended]
    ended_items = []
    for n in after_dpos:
        facts = _facts(mission, n, state)
        path = _summary_path(mission, n)
        text = path.read_text(encoding="utf-8") if path is not None and path.is_file() else \
            _summary_text(n, planned.get(n) or {}, facts)
        ended_items.append({
            "id": n, "name": _cut((planned.get(n) or {}).get("name"), _NAME_CHARS), "result": facts["result"],
            "reason": _cut(facts["reason"], MAX_REASON_CHARS), "outcome_achieved": facts["outcome_achieved"],
            "outcome_gaps": _lines(facts["outcome_gaps"], MAX_GAPS, MAX_GAP_CHARS),
            "outer_loop_decision": facts["outer_loop_decision"], "unmet": unmet_of(facts, n),
            "summary": _cut(text, MAX_SUMMARY_CHARS),
            "lessons": _lines(facts["lessons"], MAX_LESSONS, MAX_LESSON_CHARS)})
    listed = remaining[:MAX_REMAINING_LISTED]
    data = {"schema": INPUT_SCHEMA, "after_dpos": list(after_dpos), "computed_at": now.isoformat(),
            "record_path": str(_record_path(mission, after_dpos)), "record_form": _record_form(after_dpos),
            "why": {"why_statement": pre.get("why_statement")},
            "what": {"mission_goal": pre.get("mission_goal"), "completion_criterion": pre.get("completion_criterion"),
                     "plan_goal": plan.get("goal")},
            "when": when(state, plan, pre, now), "ended": ended_items,
            "remaining_total": len(remaining), "remaining": listed,
            "remaining_not_listed": [d["id"] for d in remaining[len(listed):]],
            "blocked": waves["blocked"], "summary_dpo": summary, "last_decisions": _last_decisions(mission)}
    while _size(data) > MAX_INPUT_BYTES and data["remaining"]:
        data["remaining_not_listed"].insert(0, data["remaining"].pop()["id"])
    for item in data["ended"]:  # still too large: a wave of many DPOs; shorten their texts
        while _size(data) > MAX_INPUT_BYTES and (item["lessons"] or len(item["summary"]) > 200):
            if item["lessons"]:
                item["lessons"].pop()
            else:
                item["summary"] = _cut(item["summary"], len(item["summary"]) // 2)
    return data


# ─── the record and the decision ────────────────────────────────────────


def validate_record(record: dict, remaining_ids: set[int]) -> list[str]:
    """The problems of the judge's record, one line each, each naming its field."""
    if not isinstance(record, dict):
        return ["`schema`: the record is not a JSON object"]
    problems = [f"`{k}`: not a field of the record; the fields are {', '.join(RECORD_KEYS)}"
                for k in record if k not in RECORD_KEYS]
    if record.get("schema") != RECORD_SCHEMA:
        problems.append(f"`schema` must be {RECORD_SCHEMA}")
    decision = record.get("decision")
    if decision not in DECISIONS:
        problems.append(f"`decision` is {decision!r}; it must be one of {', '.join(DECISIONS)}")
    axes = record.get("axes")
    if not isinstance(axes, list) or not all(a in AXES for a in axes):
        problems.append(f"`axes` must be a list drawn from {', '.join(AXES)}")
    elif decision in DECISIONS and decision != "PROCEED" and not axes:
        problems.append(f"`axes` is empty; a {decision} must name the axis it serves: WHY, WHAT or WHEN")
    reason = record.get("reason")
    if not isinstance(reason, str) or not reason.strip():
        problems.append("`reason` must be a sentence")
    elif len(reason) > MAX_REASON_CHARS:
        problems.append(f"`reason` has {len(reason)} characters; at most {MAX_REASON_CHARS}")
    affected = record.get("affected_dpos", [])
    if not isinstance(affected, list) or not all(isinstance(n, int) and not isinstance(n, bool) for n in affected):
        problems.append("`affected_dpos` must be a list of DPO ids")
    else:
        for n in affected:
            if n not in remaining_ids:
                problems.append(f"`affected_dpos` holds DPO {n}, which is not a remaining DPO")
    findings = record.get("findings")
    if not isinstance(findings, dict):
        problems.append(f"`findings` must give one line for each axis: {', '.join(AXES)}")
    else:
        for axis in AXES:
            line = findings.get(axis)
            if not isinstance(line, str) or not line.strip():
                problems.append(f"`findings`: no line for {axis}; each record checks the plan on WHY, WHAT and WHEN")
            elif len(line) > MAX_FINDING_CHARS or "\n" in line.strip():
                problems.append(f"`findings`: the {axis} line must be one line of at most {MAX_FINDING_CHARS} characters")
        problems.extend(f"`findings`: {k!r} is not an axis; the axes are {', '.join(AXES)}"
                        for k in findings if k not in AXES)
    gaps = record.get("gaps", [])
    if not isinstance(gaps, list) or not all(isinstance(g, str) and g.strip() for g in gaps):
        problems.append("`gaps` must be a list of lines")
    elif decision == "GAP_FILL" and not gaps:
        problems.append("`gaps` is empty; a GAP_FILL needs at least one gap")
    elif len(gaps) > MAX_GAPS or any(len(g) > MAX_GAP_CHARS for g in gaps):
        problems.append(f"`gaps` holds at most {MAX_GAPS} lines of at most {MAX_GAP_CHARS} characters")
    return problems


def _gap_source(after, unmet) -> int:
    return next((n for n in after if unmet.get(n)), after[0])


def _ask(after, text: str, options) -> dict:
    return {"id": f"revalidation-after-{_ids_text(after)}", "text": _cut(text, 600), "options": list(options)}


def _gap_fill_room(found: dict, source: int) -> bool:
    return (found["gap_fill_dpos"] < MAX_GAP_FILL_DPOS
            and found["gap_fill_by_dpo"].get(str(source), 0) < MAX_GAP_FILL_PER_DPO)


def decide(record: dict, when_: dict, state: dict, mode: str, unmet: dict[int, list[str]],
           answer=None) -> dict:
    """The record after the floors and the caps, with `next` and `ask`. `answer` is the person's
    choice, or a list of choices in the order of the asks that the same inputs give. A person's
    choice is final, but a later floor can still ask: a PROCEED past the time asks the WHEN question."""
    after = list(record.get("after_dpos") or [])
    out = {"after_dpos": after, "decision": record["decision"], "axes": list(record.get("axes") or []),
           "reason": record.get("reason") or "", "affected_dpos": list(record.get("affected_dpos") or []),
           "gaps": list(record.get("gaps") or []), "decided_by": "judge", "next": None, "ask": None}
    answers = [answer] if isinstance(answer, str) else list(answer or [])
    found = counters(state)
    person = mode != "automated"
    over = when_.get("verdict") == "over"
    short = {n: unmet[n] for n in after if unmet.get(n)}
    source = _gap_source(after, unmet) if after else None
    gaps_of_short = _lines([g for n in after for g in short.get(n, [])], MAX_GAPS, MAX_GAP_CHARS)

    def take(text: str, options) -> bool:
        """True when an answer settles this ask; False leaves the ask open for the person."""
        ask = _ask(after, text, options)
        if not answers:
            out["ask"] = ask
            return False
        given = answers.pop(0)
        chosen = next((o for o in ask["options"] if o.lower() == str(given).strip().lower()), None)
        if chosen is None:
            raise RevalidationError(f"the answer {given!r} must be one of: {', '.join(ask['options'])}")
        out.update(decision=ANSWERS[chosen], decided_by="human")
        if out["decision"] == "GAP_FILL":
            out["gaps"] = gaps_of_short or out["gaps"]
        return True

    def past_time() -> bool:
        """4. Past the time: a PROCEED goes on only with the WHEN question answered."""
        if not (over and out["decision"] == "PROCEED"):
            return True
        if out["decided_by"] == "judge" and "WHEN" not in out["axes"]:
            raise RevalidationError(f"the WHEN verdict is over, and the record gives PROCEED with `axes` "
                                    f"{out['axes']}: a PROCEED past the time needs WHEN in `axes` and a reason")
        if person and not take(f"The mission is past its time ({_when_text(when_)}). The plan goes on: "
                               f"{out['reason']}", [PAST_TIME, ABORT_IT]):
            return False
        if out["decision"] == "PROCEED":
            out["when_overrun"] = True
        return True

    def settled() -> bool:
        # 1. A DPO with unmet criteria does not get a plain PROCEED.
        if short and out["decision"] == "PROCEED":
            if person:
                options = ([ADD_GAP_FILL] if _gap_fill_room(found, cast(int, source)) else []) + [GO_ON, ABORT_IT]
                if not take(f"DPO {', '.join(map(str, short))} ended with unmet criteria: "
                            f"{'; '.join(gaps_of_short)}. The judge says the plan can go on: {out['reason']}",
                            options):
                    return False
            else:
                out.update(decision="GAP_FILL", gaps=gaps_of_short, decided_by="rule")
                if "WHAT" not in out["axes"]:
                    out["axes"].append("WHAT")
        # 2. Past the gap-fill caps, a gap fill becomes a replan.
        if out["decision"] == "GAP_FILL" and source is not None and not _gap_fill_room(found, source):
            out.update(decision="REPLAN", escalated_from="GAP_FILL", decided_by="rule")
        # 3. A replan: a person approves it; automated mode stops at its cap.
        if out["decision"] == "REPLAN":
            if person:
                options = ([APPROVE] if found["replans"] < MAX_REPLANS else []) + [KEEP, ABORT_IT]
                if not take(f"The judge asks for a new plan: {out['reason']} "
                            f"Replans so far: {found['replans']} of {MAX_REPLANS}.", options):
                    return False
            elif found["replans"] >= MAX_AUTOMATED_REPLANS:
                out.update(decision="ABORT", reason="replan cap reached", decided_by="rule")
        if not past_time():
            return False
        # 5. An end of the mission that a person did not choose: a person confirms it.
        if out["decision"] == "ABORT" and person and out["decided_by"] != "human":
            if not take(f"The judge asks to end the mission: {out['reason']}", [ABORT_IT, CONTINUE]):
                return False
            return past_time()
        return True

    if settled() and answers:
        raise RevalidationError(f"`--answer` {answers[0]!r} was given, but the record asks no further question")
    out["next"] = None if out["ask"] else NEXT[out["decision"]]
    if out["next"] == "apply_gap_fill":
        out["gap_fill_after"] = source
    return out


def _when_text(when_: dict) -> str:
    return (f"{when_.get('active_hours')} active hours, budget {when_.get('budget_hours')}, "
            f"deadline {when_.get('deadline')}")


def _bounded(out: dict, limit: int) -> dict:
    def size():
        return len(json.dumps(out).encode())
    if size() > limit and len(out.get("affected_dpos") or []) > 3:
        out["affected_total"] = len(out["affected_dpos"])
        while size() > limit and len(out["affected_dpos"]) > 3:
            out["affected_dpos"].pop()
    if size() > limit:
        out["reason"] = _cut(out["reason"], 120)
    if size() > limit and out.get("ask"):
        out["ask"]["text"] = _cut(out["ask"]["text"], 200)
    return out


def _printed(decided: dict, when_: dict) -> dict:
    out = {k: decided.get(k) for k in ("decision", "next", "axes", "reason", "affected_dpos", "ask")}
    out["affected_dpos"] = list(out["affected_dpos"] or [])
    out["when"] = {k: when_.get(k) for k in ("verdict", "active_hours", "budget_hours", "deadline")}
    for key in ("gap_fill_after", "escalated_from", "when_overrun"):
        if key in decided:
            out[key] = decided[key]
    return _bounded(out, MAX_RECORD_BYTES)


def _log(mission: Path, event: dict) -> None:
    path = _folder(mission) / LOG_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    with locked_append(path) as f:
        f.write(json.dumps(dict(event, at=utc_now_iso())) + "\n")


# ─── commands ───────────────────────────────────────────────────────────


def _starts(mission: Path) -> dict:
    found = _read_json(_folder(mission) / STARTS_FILE)
    return found if isinstance(found, dict) else {"schema": STARTS_SCHEMA, "starts": []}


def _give_start(mission: Path, start_id: str, subagent: str, model: str, body: str, **more) -> dict:
    """One start of the revalidation, recorded in revalidation/starts.json (the shape of dpo_step)."""
    prompt = dispatch_line.render(str(mission), None, STAGE, start_id) + "\n" + body
    book = _starts(mission)
    book["starts"].append({"start_id": start_id, "stage": STAGE, "kind": "stage", "subagent_type": subagent,
                           "model": model, "issued_at": utc_now_iso(), "prompt": prompt, **more})
    _write_json(_folder(mission) / STARTS_FILE, book)
    return {"start_id": start_id, "kind": "stage", "subagent_type": subagent, "model": model, "prompt": prompt}


# The starts the session makes outside a DPO and outside the revalidation: the stage of the line,
# and the agents it may start (ADR-072).
SESSION_STARTS = {
    "phase-a": ("mission-control:decision-agent",),
    "mission-end": ("mission-control:synthesizer-agent", "mission-control:brain-contribution-agent"),
    "reconcile": ("mission-control:validate-agent", "mission-control:decision-agent"),
    "plan-audit": (AUDITOR,),
}


def session_line(mission: Path, stage: str, agent: str) -> dict:
    """A new dispatch line for a start of the session, recorded in revalidation/starts.json."""
    if agent not in SESSION_STARTS[stage]:
        raise RevalidationError(f"stage {stage} starts {' or '.join(SESSION_STARTS[stage])}, not {agent}")
    if stage == "mission-end":
        allowed, message = guard(mission, None)
        if not allowed:
            raise RevalidationError(message)
    book = _starts(mission)
    count = 1 + sum(1 for s in book["starts"] if s.get("stage") == stage and s.get("subagent_type") == agent)
    start_id = f"{stage}-{agent.split(':', 1)[1]}-{count}"
    line = dispatch_line.render(str(mission), None, stage, start_id)
    book["starts"].append({"start_id": start_id, "stage": stage, "kind": "session", "subagent_type": agent,
                           "issued_at": utc_now_iso(), "line": line})
    _write_json(_folder(mission) / STARTS_FILE, book)
    return {"line": line, "start_id": start_id}


def _adapter_tier(mission: Path, after, state: dict, incomplete: bool) -> dict:
    """The judge's tier (ADR-059), from the strongest tier and the highest risk of the ended DPOs:
    the whole result of `derive_adapter_tier`."""
    tiers, risks = [], []
    for n in after:
        try:
            descriptor = descriptor_file.load_for_dpo(mission, n)
        except Exception:  # noqa: BLE001 - an unreadable descriptor gives no signal
            descriptor = {}
        tiers.append(descriptor.get("model_tier"))
        risk = descriptor.get("risk_score")
        if isinstance(risk, (int, float)) and not isinstance(risk, bool):
            risks.append(float(risk))
    known = [t for t in tiers if t in lifecycle_router.MODEL_TIER_STRENGTH]
    tier = max(known, key=lifecycle_router.MODEL_TIER_STRENGTH.get) if known else None
    blocked = any("gate_block" in (dpo_step._dpo_entry(state, n) or {}) for n in after)
    return lifecycle_router.derive_adapter_tier(tier, dpo_incomplete=incomplete, gate_blocked=blocked,
                                                dpo_risk_score=max(risks) if risks else 0.5)


def _pending_problem(state: dict) -> str | None:
    pending = _rev(state).get("pending")
    if not pending:
        return None
    command = COMMAND.get(pending.get("next"), pending.get("next"))
    return (f"the revalidation after DPO {','.join(map(str, pending.get('after_dpos') or []))} decided "
            f"{pending.get('decision')}; run its next step first: plan_revalidation.py {command}")


def _why_and_what(pre: dict) -> None:
    """The judge checks the plan against the WHY and the WHAT; without them it has nothing to check."""
    def given(key):
        return isinstance(pre.get(key), str) and pre[key].strip()
    if not given("why_statement"):
        raise RevalidationError("the pre-flight has no `why_statement` (the WHY); the judge cannot check the plan "
                                "against it. Add it to pre-flight.yaml")
    if not (given("mission_goal") or given("completion_criterion")):
        raise RevalidationError("the pre-flight has neither `mission_goal` nor `completion_criterion` (the WHAT); "
                                "the judge cannot check the plan against it. Add one to pre-flight.yaml")


def prepare(mission: Path, plan_path: Path, after: list[int], mode: str) -> dict:
    state = _state(mission)
    _refuse_when_ending(state)
    problem = _pending_problem(state)
    if problem:
        raise RevalidationError(problem)
    phases = _phases(mission)
    for n in after:
        if phases.get(n) != "ended":
            raise RevalidationError(f"DPO {n} has not ended; revalidate when the wave has ended")
    flight = in_flight(mission, state, phases)
    if flight:
        raise RevalidationError(f"DPO {', '.join(map(str, flight))} of the wave has started and has not ended; "
                                f"revalidate when the wave has ended")
    if all((dpo_step._dpo_entry(state, n) or {}).get("revalidation") for n in after):
        raise RevalidationError(f"DPO {','.join(map(str, after))} already has a revalidation record")
    plan = _load_yaml(plan_path, "plan")
    _why_and_what(_pre_flight(mission))
    write_missing_summaries(mission, plan, after, state)
    data = build_input(mission, plan_path, after, _now())
    input_path, record_path = _input_path(mission, after), _record_path(mission, after)
    _write_json(input_path, data)
    count = 1 + sum(1 for s in _starts(mission)["starts"] if s.get("after_dpos") == after)
    incomplete = any(item["unmet"] for item in data["ended"])
    body = (f"Read {input_path}. It holds the mission's WHY, WHAT and WHEN, the DPOs that ended, and the rest "
            f"of the plan. Judge whether the rest of the plan still reaches the mission. Write your record to "
            f"{record_path}, in the form of `record_form`. End with one line: RESULT: {record_path}")
    tier = _adapter_tier(mission, after, state, incomplete)
    start = _give_start(mission, f"revalidation-after-{_ids_text(after)}-{count}", JUDGE, tier["adapter_tier"],
                        body, role="judge", after_dpos=after, mode=mode)
    routing_telemetry.emit(mission, "adapter_tier_dispatch", dpo_index=max(after), after_dpos=after,
                           **{k: tier[k] for k in ("base", "adapter_tier", "escalated", "signals", "source")})
    return {"input_path": str(input_path), "record_path": str(record_path), "start": start}


def _judge_evidence(mission: Path, after: list[int]) -> dict:
    """The judge start for `after`, with its start and stop events (the evidence rule of dpo_step)."""
    starts = [s for s in _starts(mission)["starts"] if s.get("role") == "judge" and s.get("after_dpos") == after]
    if not starts:
        raise RevalidationError(f"no judge start for DPO {','.join(map(str, after))}; run prepare first")
    start = starts[-1]
    events = dpo_step._events(_folder(mission) / dispatch_events.EVENTS_FILE)
    sid = start["start_id"]
    if not any(e.get("event") == "start" and e.get("start_id") == sid for e in events):
        raise RevalidationError(f"no start was recorded for {JUDGE} ({sid}); is the record-subagent-start hook on?")
    if not any(e.get("event") == "stop" and e.get("start_id") == sid for e in events):
        raise RevalidationError(f"{JUDGE} has not stopped ({sid}); wait for its completion notice")
    return start


def record(mission: Path, plan_path: Path, after: list[int], mode: str, answer=None) -> dict:
    state = _state(mission)
    _refuse_when_ending(state)
    if all((dpo_step._dpo_entry(state, n) or {}).get("revalidation") for n in after):
        raise RevalidationError(f"DPO {','.join(map(str, after))} already has a revalidation record")
    _judge_evidence(mission, after)
    path = _record_path(mission, after)
    data = _read_json(path)
    if data is None:
        raise RevalidationError(f"`schema`: no record at {path}, or it is not JSON")
    plan = _load_yaml(plan_path, "plan")
    phases = _phases(mission)
    remaining = {n for n in _plan_ids(plan) if phases.get(n) != "ended" and not _cancelled(state, n)}
    problems = validate_record(data, remaining)
    if isinstance(data, dict) and sorted(data.get("after_dpos") or []) != after:
        problems.append(f"`after_dpos` is {data.get('after_dpos')}; the record must be for {after}")
    if problems:
        raise RevalidationError("\n".join(problems))
    when_ = when(state, plan, _pre_flight(mission), _now())
    unmet = {n: unmet_of(_facts(mission, n, state), n) for n in after}
    decided = decide(dict(data, after_dpos=after), when_, state, mode, unmet, answer)
    printed = _printed(decided, when_)
    if decided["ask"]:
        return printed
    stamp = {"decision": decided["decision"], "recorded_at": utc_now_iso(), "record_path": str(path),
             "decided_by": decided["decided_by"], "findings": {a: data["findings"][a].strip() for a in AXES}}
    if decided.get("when_overrun"):
        stamp["when_overrun"] = True
    with locked_state_write(mission / "execution-state.yaml") as live:
        for n in after:
            dpo_step._entry_for_write(live, n)["revalidation"] = dict(stamp)
        spend(live, decided)
        rev = live.setdefault("revalidation", {})
        if decided["next"] == "next_wave":
            rev.pop("pending", None)
        else:
            rev["pending"] = {"decision": decided["decision"], "next": decided["next"], "after_dpos": after, "mode": mode,
                              "gaps": decided["gaps"], "gap_fill_after": decided.get("gap_fill_after"),
                              "since": stamp["recorded_at"]}
    _log(mission, {"event": "record", "after_dpos": after, "decision": decided["decision"],
                   "decided_by": decided["decided_by"], "axes": decided["axes"], "reason": decided["reason"],
                   "next": decided["next"], "when_verdict": when_["verdict"],
                   **{k: decided[k] for k in ("escalated_from", "when_overrun") if k in decided}})
    return printed


def apply_gap_fill(mission: Path, plan_path: Path, after_dpo: int, unmet_criteria: list | None) -> dict:
    state = _state(mission)
    pending = _rev(state).get("pending") or {}
    from_record = pending.get("next") == "apply_gap_fill" and pending.get("gap_fill_after") == after_dpo
    gaps = _lines(unmet_criteria or (pending.get("gaps") if from_record else None), MAX_GAPS, MAX_GAP_CHARS)
    if not gaps:
        raise RevalidationError(f"no gaps for DPO {after_dpo}: the revalidation did not decide GAP_FILL for it; "
                                f"give --unmet-criteria")
    found = counters(state)
    if found["gap_fill_dpos"] >= MAX_GAP_FILL_DPOS:
        raise RevalidationError(f"the mission has {found['gap_fill_dpos']} gap-fill DPOs; at most "
                                f"{MAX_GAP_FILL_DPOS}. A replan is the next step")
    per = found["gap_fill_by_dpo"].get(str(after_dpo), 0)
    if per >= MAX_GAP_FILL_PER_DPO:
        raise RevalidationError(f"DPO {after_dpo} has {per} gap-fill DPOs; at most {MAX_GAP_FILL_PER_DPO} "
                                f"for one DPO. A replan is the next step")
    try:
        new = lifecycle_runner.append_remediation_dpo(Path(plan_path), after_dpo, gaps, mission)
    except (KeyError, ValueError, TimeoutError, OSError) as exc:
        raise RevalidationError(f"cannot append the gap-fill DPO: {exc}") from exc
    with locked_state_write(mission / "execution-state.yaml") as live:
        count_gap_fill(live, after_dpo)
        if from_record:
            live.setdefault("revalidation", {}).pop("pending", None)
    _log(mission, {"event": "gap_fill", "after_dpo": after_dpo, "new_dpo": new, "gaps": gaps,
                   "from": "record" if from_record and not unmet_criteria else "unmet-criteria"})
    return {"new_dpos": [new]}


def frozen_ids(mission_dir, dpos: list) -> set:
    """The DPOs a replan may not change: ended, begun, remediation, and the Mission Summary DPO."""
    mission = Path(mission_dir)
    summary = next_wave.find_summary(dpos)[0]
    phases = _phases(mission)
    found = set()
    for d in dpos:
        n = _number(d.get("id"))
        if (n == summary or d.get("source") == "remediation" or phases.get(n) == "ended"
                or _has_start(mission, n)):
            found.add(n)
    return found


def _require_replan(state: dict) -> dict:
    pending = _rev(state).get("pending") or {}
    if pending.get("next") != "replan":
        raise RevalidationError("no replan was decided: record a REPLAN first")
    return pending


def _candidate_paths(plan_path: Path, k: int) -> tuple[Path, Path]:
    candidate = plan_path.parent / f"{plan_path.stem}.candidate-{k}.yaml"
    return candidate, candidate.with_suffix(".audit.yaml")


def _agent_model(name: str) -> str:
    path = Path(__file__).resolve().parent.parent / "agents" / f"{name.split(':', 1)[1]}.md"
    try:
        text = path.read_text(encoding="utf-8")
        head = yaml.safe_load(text.split("---", 2)[1]) or {}
    except (OSError, IndexError, yaml.YAMLError):
        return "sonnet"
    return str(head.get("model") or "sonnet")


def prepare_replan(mission: Path, plan_path: Path) -> dict:
    state = _state(mission)
    pending = _require_replan(state)
    plan = _load_yaml(plan_path, "plan")
    k = max(1, counters(state)["replans"])
    candidate, audit = _candidate_paths(plan_path, k)
    frozen = sorted(frozen_ids(mission, plan["dpos"]))
    phases = _phases(mission)
    remaining = [d for d in plan["dpos"] if phases.get(_number(d.get("id"))) != "ended"]
    after = pending.get("after_dpos") or []
    data = {"schema": REPLAN_INPUT_SCHEMA, "live_plan": str(plan_path), "goal": plan.get("goal"),
            "record": _read_json(_record_path(mission, after)), "decision": pending.get("decision"),
            "remaining": [_remaining_item(d, None, set()) for d in remaining], "frozen_ids": frozen,
            "candidate_path": str(candidate), "audit_path": str(audit),
            "rules": ["Copy the live plan; change only the DPOs that are not in frozen_ids.",
                      "Keep each DPO of frozen_ids as it is. The Mission Summary DPO may change only depends_on.",
                      "Keep the goal. Each id appears once; each depends_on names a DPO of the plan."]}
    input_path = _folder(mission) / f"replan-{k}-input.json"
    _write_json(input_path, data)
    planner = _give_start(mission, f"replan-{k}-planner", PLANNER, _agent_model(PLANNER),
                          f"Read {input_path}. Write a new plan to {candidate}, under its rules. Ask no question. "
                          f"End with one line: RESULT: {candidate}", role="planner", replan=k)
    auditor = _give_start(mission, f"replan-{k}-auditor", AUDITOR, _agent_model(AUDITOR),
                          f"Audit the plan at {candidate}. Write the audit to {audit}. "
                          f"End with one line: RESULT: {audit}", role="auditor", replan=k)
    return {"input_path": str(input_path), "candidate_path": str(candidate), "audit_path": str(audit),
            "starts": [planner, auditor]}


def check_replan(live: dict, candidate: dict, frozen_ids: set[int]) -> tuple[list[str], dict]:
    """(problems, {"added", "removed", "changed"}) of a candidate plan against the live plan."""
    problems: list[str] = []
    live_dpos = [d for d in live.get("dpos") or [] if isinstance(d, dict)]
    cand_dpos = [d for d in (candidate or {}).get("dpos") or [] if isinstance(d, dict)]
    live_by = {_number(d.get("id")): d for d in live_dpos}
    cand_by: dict = {}
    for d in cand_dpos:
        n = _number(d.get("id"))
        if n in cand_by:
            line = f"DPO id {n} appears twice"
            if line not in problems:
                problems.append(line)
            continue
        cand_by[n] = d
    summary = next_wave.find_summary(live_dpos)[0]

    def view(n, d):
        return {k: v for k, v in d.items() if not (n == summary and k in SUMMARY_FREE_KEYS)}

    for n in sorted(frozen_ids):
        if n not in live_by:
            continue
        if n not in cand_by:
            problems.append(f"DPO {n} is frozen and missing")
        elif view(n, cand_by[n]) != view(n, live_by[n]):
            problems.append(f"DPO {n} is frozen and changed")
    for n, d in cand_by.items():
        try:
            ids = depends_on(d)[0]
        except ValueError as exc:
            problems.append(str(exc))
            continue
        problems += [f"DPO {n} depends on {x}, which is not in the plan" for x in ids if x not in cand_by]
    if (candidate or {}).get("goal") != live.get("goal"):
        problems.append("the goal changed")
    if next_wave.find_summary(cand_dpos)[0] is None:
        problems.append("the candidate has no Mission Summary DPO")
    diff = {"added": sorted(set(cand_by) - set(live_by)), "removed": sorted(set(live_by) - set(cand_by)),
            "changed": sorted(n for n in set(cand_by) & set(live_by) if cand_by[n] != live_by[n])}
    return problems, diff


def _bounded_diff(diff: dict) -> dict:
    out: dict[str, Any] = {k: list(v) for k, v in diff.items()}
    out.update({f"{k}_total": len(v) for k, v in diff.items()})
    out["not_shown"] = {}
    while len(json.dumps(out).encode()) > MAX_DIFF_BYTES:
        key = max(("added", "removed", "changed"), key=lambda k: len(out[k]))
        out[key].pop()
        out["not_shown"][key] = out[f"{key}_total"] - len(out[key])
    return out


def _candidate_bytes(path: Path) -> bytes:
    try:
        return Path(path).read_bytes()
    except OSError as exc:
        raise RevalidationError(f"cannot read the candidate {path}: {' '.join(str(exc).split())}") from exc


def _check(mission: Path, plan_path: Path, candidate_path: Path, data: bytes | None = None) -> tuple[dict, dict, list, dict]:
    """`data`: the candidate's bytes, when the caller has read them; else the file is read here."""
    live = _load_yaml(plan_path, "plan")
    data = _candidate_bytes(candidate_path) if data is None else data
    try:
        candidate = yaml.safe_load(data.decode("utf-8"))
    except (UnicodeDecodeError, yaml.YAMLError) as exc:
        raise RevalidationError(f"cannot read the candidate {candidate_path}: {' '.join(str(exc).split())}") from exc
    if not isinstance(candidate, dict):
        raise RevalidationError(f"the candidate {candidate_path} is not a plan")
    problems, diff = check_replan(live, candidate, frozen_ids(mission, live["dpos"]))
    return live, candidate, problems, diff


def check_replan_command(mission: Path, plan_path: Path, candidate_path: Path) -> tuple[dict, list]:
    """check-replan: the diff and the problems. A clean check of the decided replan stores the
    candidate's hash, so apply-replan applies exactly the file the person saw."""
    data = _candidate_bytes(candidate_path)
    digest = hashlib.sha256(data).hexdigest()
    _live, _cand, problems, diff = _check(mission, plan_path, candidate_path, data)
    if not problems:
        with locked_state_write(mission / "execution-state.yaml") as live:
            pending = live.setdefault("revalidation", {}).get("pending")
            if isinstance(pending, dict) and pending.get("next") == "replan":
                pending["checked_candidate"] = {"path": str(Path(candidate_path).resolve()), "sha256": digest}
    return diff, problems


def _audit_failures(audit: Path) -> int | None:
    try:
        data = yaml.safe_load(audit.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError):
        return None
    if not isinstance(data, dict):
        return None
    return sum(len(data.get(k) or []) for k in AUDIT_FAILURE_KEYS)


def apply_replan(mission: Path, plan_path: Path, candidate_path: Path, approved_by: str) -> dict:
    state = _state(mission)
    pending = _require_replan(state)
    if approved_by == "rule" and pending.get("mode") != "automated":
        raise RevalidationError(f"`--approved-by rule` needs automated mode; the revalidation ran in "
                                f"{pending.get('mode')} mode, so a person approves the new plan: --approved-by human")
    data = _candidate_bytes(candidate_path)  # read once: the hash and the plan come from these bytes
    _live, _candidate, problems, diff = _check(mission, plan_path, candidate_path, data)
    if problems:
        raise RevalidationError("\n".join(problems))
    checked = pending.get("checked_candidate") or {}
    if checked.get("path") != str(Path(candidate_path).resolve()):
        raise RevalidationError(f"run check-replan on {candidate_path} first; apply-replan applies only a "
                                f"candidate that check-replan passed")
    if hashlib.sha256(data).hexdigest() != checked.get("sha256"):
        raise RevalidationError(f"the candidate {candidate_path} changed since check-replan; run check-replan again")
    audit = Path(candidate_path).with_suffix(".audit.yaml")
    failures = _audit_failures(audit)
    if failures is None:
        raise RevalidationError(f"no audit at {audit}: start plan-auditor on the candidate first")
    if failures:
        raise RevalidationError(f"the audit {audit} has {failures} failure{'s' if failures != 1 else ''}; "
                                f"the candidate is not applied")
    reason = (_read_json(_record_path(mission, pending.get("after_dpos") or [])) or {}).get("reason") or "replan"
    fd = lifecycle_runner._acquire_remediation_lock(mission)
    if fd is None:
        raise RevalidationError(f"another command holds {mission / '.remediation-pending.lock'}")
    try:
        k = 1
        while Path(f"{plan_path}.superseded-{k}").exists():
            k += 1
        superseded = Path(f"{plan_path}.superseded-{k}")
        shutil.copy2(plan_path, superseded)
        atomic_write_text(Path(plan_path), data.decode("utf-8"))
        with locked_state_write(mission / "execution-state.yaml") as live:
            for n in diff["removed"]:
                entry = dpo_step._entry_for_write(live, n)
                entry.update(status="cancelled", cancel_reason=_cut(f"removed by replan {k}: {reason}", 300))
                entry.pop("lifecycle_dispatch_verified", None)
            for n in diff["added"] + diff["changed"]:
                entry = dpo_step._dpo_entry(live, n)
                if entry is not None:
                    entry.pop("lifecycle_mode", None)
                    entry.pop("lifecycle_dispatch_verified", None)
            live.setdefault("revalidation", {}).pop("pending", None)
    finally:
        os.close(fd)
    _log(mission, {"event": "replan", "k": k, "approved_by": approved_by, "superseded": str(superseded), **diff})
    return {**diff, "cancelled": list(diff["removed"]), "superseded": str(superseded)}


def drop_replan(mission: Path, reason: str) -> dict:
    """Keep the live plan: the candidate failed its checks, or the person kept the plan."""
    pending = _require_replan(_state(mission))
    with locked_state_write(mission / "execution-state.yaml") as live:
        live.setdefault("revalidation", {}).pop("pending", None)
    _log(mission, {"event": "replan_dropped", "after_dpos": pending.get("after_dpos"), "reason": reason})
    return {"ok": True, "kept": "the live plan"}


def end_mission(mission: Path, plan_path: Path, reason: str) -> dict:
    plan = _load_yaml(plan_path, "plan")
    summary = next_wave.find_summary(plan["dpos"])[0]
    state = _state(mission)
    phases = _phases(mission)
    cancelled = [n for n in _plan_ids(plan) if n != summary and phases.get(n) != "ended"
                 and not _has_start(mission, n) and not _cancelled(state, n)]
    with locked_state_write(mission / "execution-state.yaml") as live:
        for n in cancelled:
            entry = dpo_step._entry_for_write(live, n)
            entry.update(status="cancelled", cancel_reason=_cut(reason, 300))
            entry.pop("lifecycle_dispatch_verified", None)
        # The status stays active: the hooks guard the Mission Summary DPO that runs next.
        # stop-handler.sh writes `aborted` when the summary passes (ADR-073).
        rev = live.setdefault("revalidation", {})
        rev.pop("pending", None)
        rev["ended"] = {"reason": _cut(reason, 300), "at": utc_now_iso(), "summary_dpo": summary}
    _log(mission, {"event": "end_mission", "reason": reason, "cancelled": cancelled, "summary_dpo": summary})
    return {"summary_dpo": summary, "cancelled": cancelled}


# ─── command line ───────────────────────────────────────────────────────


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="plan_revalidation", description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="op", required=True)

    def command(name, plan=True):
        found = sub.add_parser(name)
        found.add_argument("--mission-dir", required=True, type=Path)
        if plan:
            found.add_argument("--plan", required=True, type=Path)
        return found

    command("guard", plan=False).add_argument("--dpo", type=int)
    command("when")
    for name in ("prepare", "record"):
        found = command(name)
        found.add_argument("--after-dpos", required=True, type=_ids_arg)
        found.add_argument("--mode", required=True, choices=MODES)
        if name == "record":
            found.add_argument("--answer", action="append",
                               help="the person's choice; give it again for each later question, in order")
    gap = command("apply-gap-fill")
    gap.add_argument("--after-dpo", required=True, type=int)
    gap.add_argument("--unmet-criteria", nargs="+")
    command("prepare-replan")
    command("check-replan").add_argument("--candidate", required=True, type=Path)
    apply = command("apply-replan")
    apply.add_argument("--candidate", required=True, type=Path)
    apply.add_argument("--approved-by", required=True, choices=("human", "rule"))
    command("drop-replan", plan=False).add_argument("--reason", required=True)
    command("end-mission").add_argument("--reason", required=True)
    session = command("line", plan=False)
    session.add_argument("--stage", required=True, choices=tuple(SESSION_STARTS))
    session.add_argument("--agent", required=True)
    return parser


def main(argv=None) -> int:
    try:
        args = _parser().parse_args(argv)
    except SystemExit as exc:
        return 2 if exc.code else 0
    mission = args.mission_dir.resolve()
    try:
        if not mission.is_dir():
            raise RevalidationError(f"{mission} is not a mission folder")
        if args.op == "guard":
            allowed, message = guard(mission, args.dpo)
            out = {"allowed": allowed, "message": message}
        elif args.op == "when":
            out = when(_state(mission), _load_yaml(args.plan, "plan"), _pre_flight(mission, required=False), _now())
        elif args.op == "prepare":
            out = prepare(mission, args.plan, args.after_dpos, args.mode)
        elif args.op == "record":
            out = record(mission, args.plan, args.after_dpos, args.mode, args.answer)
        elif args.op == "apply-gap-fill":
            out = apply_gap_fill(mission, args.plan, args.after_dpo, args.unmet_criteria)
        elif args.op == "prepare-replan":
            out = prepare_replan(mission, args.plan)
        elif args.op == "check-replan":
            diff, problems = check_replan_command(mission, args.plan, args.candidate)
            print(json.dumps(_bounded_diff(diff)))
            if problems:
                raise RevalidationError("\n".join(problems))
            return 0
        elif args.op == "apply-replan":
            out = apply_replan(mission, args.plan, args.candidate, args.approved_by)
        elif args.op == "drop-replan":
            out = drop_replan(mission, args.reason)
        elif args.op == "line":
            out = session_line(mission, args.stage, args.agent)
        else:
            out = end_mission(mission, args.plan, args.reason)
    except RevalidationError as exc:
        for line in str(exc).splitlines():
            sys.stderr.write(f"ERROR: {' '.join(line.split())}\n")
        return 1
    print(json.dumps(out))
    return 0


if __name__ == "__main__":
    import caller_folder
    caller_folder.enter(2)
    sys.exit(main())
