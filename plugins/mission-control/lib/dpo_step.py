# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml", "ruamel.yaml", "jsonschema"]
# ///
"""The loop of one DPO, for the session (ADR-072).

Only the session starts agents. It calls `step` for a DPO, does what the answer says, and
calls `step` again. The lifecycle rules stay in lib/lifecycle_runner.py. This file records
what came back, runs the checks, and turns `next_action` into an answer for the session.

Command line (exit 0: an answer was printed; 1: refused, with `ERROR: ` lines on stderr and
nothing written; 2: usage):
  dpo_step.py begin  --mission-dir <dir> --plan <plan> --mode <interactive|automated|yolo>
  dpo_step.py step   --mission-dir <dir> --dpo <N> --mode <mode> [--yolo-safe]
                     [--returned <start_id>[=failed:<cause>]]...
                     [--answer <text> --answered-by <human|decision-agent> [--rationale <text>]]
                     [--reissue]
  dpo_step.py status --mission-dir <dir> [--wave <N,N,...>]

The answer of `step` is one JSON object of at most MAX_ANSWER_BYTES. Its `action`:
  start       start each item of `starts` with the Agent tool, in one message, prompt as it is
  ask         ask the person `question`, then call step with --answer (`dpo` names the DPO)
  wait        nothing: starts of this DPO, or too many starts of the mission, are out; or a start
              given out has no start event, and `notes` names the hook's switch and the ways out
  revalidate  run the plan revalidation first
  done        the DPO ended: `result` is complete, partial, rejected or escalated

Order of one step: an ended DPO answers done; then --answer and --returned are checked (any
error refuses the whole call) and applied; then --reissue; then the open checkpoint of another
DPO: in interactive mode `ask` it, in any other mode answer `wait`, because the checkpoint hook
refuses every start but decision-agent's while a checkpoint is open. A DPO whose own checkpoint is
open does not wait: its next start is its own decision-agent. This order differs from
the brief (it put the checkpoint ask first), so that evidence the session already has is kept.

A return needs evidence: the start event and the stop event that the hooks wrote for the
start_id in dpo-N/subagent-events.jsonl. `=failed:<cause>` needs none, and ends the stage
with REJECT. A failed start never gives PARTIAL. A second call with nothing new gives the same
answer and writes nothing. A start is given out once: only --reissue gives it out again.

Files of this script, in the DPO folder: starts.json (each start it gave out, and its own
record), stages/<stage>/context.json and context-<start_id>.json (what an agent reads),
stages/<stage>/responses.json (the answers to a stage agent's requests).
dpo-worker writes stages/<stage>/worker-result.json: a list of {"route", "status", ...}. An
entry with status "failed" is a failed start of its route. A new group of starts deletes the file.

The outputs record (design part 4.1). The first execute start of an attempt writes
`stages.execute.entered_at` in the lifecycle state. A named agent's prompt carries the
add-outputs line (or `record_outputs` of its context file). When execute would PROCEED, this
script adds the files it knows to `outputs` (the result file of each `block` run, the `files` of
worker-result.json, the record of a consumed workflow), then runs the I-17 gate. A block is a REJECT.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import shutil
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, cast

sys.path.insert(0, str(Path(__file__).resolve().parent))

if __name__ == "__main__":
    sys.dont_write_bytecode = True  # the imports write no cache file into the plugin folder

import completion_artifact  # noqa: E402
import descriptor_file  # noqa: E402
import dispatch_events  # noqa: E402
import dispatch_line  # noqa: E402
import handoff_contract_validator as hcv  # noqa: E402
import lifecycle_router  # noqa: E402
import lifecycle_runner as lr  # noqa: E402
import route_kind  # noqa: E402
import schema_version as sv  # noqa: E402
import workflow_staging  # noqa: E402
import yaml  # noqa: E402
from atomic_write import atomic_write_json  # noqa: E402
from dpo_path_resolver import DPOPathError, resolve_dpo_dir  # noqa: E402
from state_file_writer import locked_state_write  # noqa: E402
from synthesis_discipline_routing import MAX_OUTER_ITERATIONS  # noqa: E402,F401 - ADR-024's cap
from time_utils import utc_now_iso  # noqa: E402

STEP_SCHEMA = "mission-control-step/1"
STARTS_SCHEMA = "mission-control-starts/1"
REQUEST_SCHEMA = "mission-control-request/1"
RESPONSES_SCHEMA = "mission-control-responses/1"
STARTS_FILE = "starts.json"
WORKER_RESULT = "worker-result.json"

MAX_STARTS_PER_BATCH = 6
MAX_PROMPT_BYTES = 900
MAX_ANSWER_BYTES = 6000
MAX_OPEN_STARTS = 10
MAX_STAGE_REQUESTS = 3
MAX_REISSUES = 2
MAX_STATUS_BYTES = 300
_MAX_TEXT = 1500
_MAX_LOOP = 200

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
NAMESPACE = "mission-control:"
WORKER = hcv.NATIVE_ROUTE
DECISION_AGENT = "mission-control:decision-agent"
DISCOVERER = "mission-control:discoverer"
DOD_GENERATOR = "mission-control:dod-generator"
DISCOVERY = "discovery"

# The routes that a stage agent may ask the session to start, besides the DPO's own agents.
# synthesis-discipline-stage-agent hands the fact audit to this agent of another plugin.
STAGE_ALLOWED_STARTS: dict[str, tuple[str, ...]] = {
    "synthesis-discipline": ("grounded-synthesis:grounded-synthesis-orchestrator",),
}

# The stage that a failed outcome goes back to. `proceed` (outcome false, but the scorer gave
# PROCEED) goes back to execute, as a gap fill does.
RETRY_TARGET_MAP = {"gap_fill": "execute", "full_replan": "plan", "proceed": "execute"}
CHECKPOINT_OPTIONS = ("PROCEED", "REJECT")
COMPLETION_OPTIONS = ("Retry", "Skip", "Abort")
TEAM_NOTICE = "Team mode is off in this version. The session runs each wave in parallel."
FIXED_LINES = (
    "Write your files under {dpo_dir}. End with at most five lines that name the files you wrote.",
    "If you cannot start a subagent that you need, stop and answer CANNOT-START: <name>.",
)
RECORD_LINE = ('Record each file you wrote: uv run --quiet --directory "{plugin}" "{plugin}/lib/dpo_descriptor.py" add-outputs '
               '--mission-dir {mission} --dpo {n} --path <file>')
RECORD_POINTER = "Record each file you wrote with the command under record_outputs in the context file."
_RETURNED = re.compile(r"^([^=\s]+)(?:=failed:(.+))?$", re.DOTALL)


class StepError(Exception):
    """A refusal: the command prints `ERROR: <message>` and exits 1."""


# ─── small readers ──────────────────────────────────────────────────────


def _now() -> str:
    return utc_now_iso()


def _epoch(iso: str | None) -> float | None:
    """Seconds since the epoch. A stamp with no offset is UTC, as utc_now_iso writes it."""
    try:
        found = datetime.fromisoformat(str(iso))
    except (TypeError, ValueError):
        return None
    return (found if found.tzinfo else found.replace(tzinfo=timezone.utc)).timestamp()


def _read_json(path: Path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _exec_path(mission: Path) -> Path:
    return mission / "execution-state.yaml"


def _read_exec(mission: Path) -> dict:
    try:
        data = yaml.safe_load(_exec_path(mission).read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError):
        return {}
    return data if isinstance(data, dict) else {}


def _dpo_entry(state: dict, n: int) -> dict | None:
    """The entry of DPO n in `dpos` of execution-state.yaml: a mapping keyed by id, or an old list."""
    dpos = (state or {}).get("dpos")
    if isinstance(dpos, dict):
        entry = dpos.get(str(n), dpos.get(n))
        return entry if isinstance(entry, dict) else None
    for entry in dpos or []:
        if isinstance(entry, dict) and n in (entry.get("dpo_index"), entry.get("id")):
            return entry
    return None


def _entry_for_write(state: dict, n: int) -> dict:
    found = _dpo_entry(state, n)
    if found is not None:
        return found
    dpos = state.get("dpos")
    if isinstance(dpos, list):
        dpos.append({"dpo_index": n})
        return dpos[-1]
    if not isinstance(dpos, dict):
        state["dpos"] = dpos = {}
    dpos[str(n)] = {}
    return dpos[str(n)]


def _update_exec(mission: Path, n: int, values: dict, only_missing: bool = False) -> None:
    """Write fields of DPO n's entry in execution-state.yaml, when one of them changes."""
    entry = _dpo_entry(_read_exec(mission), n) or {}
    todo = {k: v for k, v in values.items() if (k not in entry if only_missing else entry.get(k) != v)}
    if not todo:
        return
    with locked_state_write(_exec_path(mission)) as state:
        target = _entry_for_write(state, n)
        for key, value in todo.items():
            if not (only_missing and key in target):
                target[key] = value


def _pending(state: dict) -> list:
    return [p for p in (state.get("pending_checkpoints") or []) if isinstance(p, dict)]


def _events(path: Path) -> list[dict]:
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError:
        return []
    found = []
    for raw in text.splitlines():
        try:
            event = json.loads(raw)
        except ValueError:
            continue
        if isinstance(event, dict):
            found.append(event)
    return found


def _events_file(mission: Path, n: int) -> Path:
    """The events file that the hooks write for DPO n (dispatch_events.events_path)."""
    return dispatch_events.events_path({"mission_dir": str(mission), "dpo": n, "stage": "execute"})


def _flag(folder: Path, n: int) -> Path:
    return folder / "completion_flags" / f"dpo{n}.done"


# ─── one DPO's context ──────────────────────────────────────────────────


@dataclass
class Ctx:
    mission: Path
    n: int
    mode: str
    yolo_safe: bool
    dpo_dir: Path
    book: dict
    saved: str
    _descriptor: dict | None = field(default=None, repr=False)

    @property
    def automated(self) -> bool:
        return self.mode != "interactive"

    @property
    def root(self) -> Path:
        return self.mission.parent

    @property
    def state_path(self) -> Path:
        return self.dpo_dir / "dpo-lifecycle-state.json"

    def stage_dir(self, stage: str) -> Path:
        return self.dpo_dir / "stages" / stage

    def state(self) -> dict:
        return lr.load_state(self.state_path)

    def save_state(self, state: dict) -> None:
        lr.save_state(state, self.state_path)

    def descriptor(self) -> dict:
        if self._descriptor is None:
            self._descriptor = descriptor_file.load_for_dpo(self.mission, self.n)
        return self._descriptor


def _new_book() -> dict:
    return {"schema": STARTS_SCHEMA, "starts": [], "group": None, "queue": [], "question": None,
            "rerun": None, "requests": {}, "lost": {}, "reissue_of": [], "groups": 0, "last_closed": None}


def _context(mission_dir, n: int, mode: str, yolo_safe: bool) -> Ctx:
    mission = Path(mission_dir).resolve()
    if not mission.is_dir():
        raise StepError(f"{mission} is not a mission folder")
    try:
        dpo_dir = resolve_dpo_dir(mission, n)
    except DPOPathError as exc:
        raise StepError(f"DPO {n}: {exc}; run Phase A for it first") from exc
    if not (dpo_dir / "dpo-lifecycle-state.json").is_file():
        raise StepError(f"DPO {n} has no lifecycle state in {dpo_dir}; run Phase A for it first")
    book = _new_book()
    on_disk = _read_json(dpo_dir / STARTS_FILE)
    if isinstance(on_disk, dict):
        book.update(on_disk)
    return Ctx(mission, n, mode, yolo_safe, dpo_dir, book, json.dumps(book, sort_keys=True))


def _save_book(ctx: Ctx) -> None:
    text = json.dumps(ctx.book, sort_keys=True)
    if text != ctx.saved:
        atomic_write_json(ctx.dpo_dir / STARTS_FILE, ctx.book)
        ctx.saved = text


def _open(ctx: Ctx) -> list[dict]:
    return [s for s in ctx.book["starts"] if s.get("returned_at") is None]


def _mission_open(ctx: Ctx) -> int:
    """The starts of the whole mission that were given out and have not come back."""
    count = len(_open(ctx))
    for path in ctx.mission.glob("dpo-*/" + STARTS_FILE):
        if path.parent.resolve() == ctx.dpo_dir.resolve():
            continue
        data = _read_json(path)
        if isinstance(data, dict):
            count += sum(1 for s in data.get("starts") or [] if s.get("returned_at") is None)
    return count


def _room(ctx: Ctx, need: int) -> bool:
    return _mission_open(ctx) + need <= MAX_OPEN_STARTS


def _model(ctx: Ctx) -> str:
    descriptor = ctx.descriptor()
    found = lifecycle_router.resolve_model_tier(
        lifecycle_router._descriptor_to_namespace(descriptor), planner_model_tier=descriptor.get("model_tier"))
    return found["model_tier"]


def _plugin_dirs(ctx: Ctx) -> list:
    return route_kind.read_plugin_paths(ctx.root / route_kind.PLUGIN_PATHS) + [PLUGIN_ROOT]


def _route_kind(ctx: Ctx, route: str) -> tuple[str | None, str | None]:
    """(kind, None) of a route to start, or (None, problem). An agent of this plugin is `stage`."""
    if route.startswith(NAMESPACE) and (PLUGIN_ROOT / "agents" / f"{route[len(NAMESPACE):]}.md").is_file():
        return "stage", None
    try:
        kind, _source, problem = route_kind.kind_of(route, None, _plugin_dirs(ctx))
    except ValueError as exc:
        return None, str(exc)
    return kind, problem


# ─── answers ────────────────────────────────────────────────────────────


def _answer(ctx: Ctx, action: str, stage=None, dpo=None, **keys) -> dict:
    out = {"schema": STEP_SCHEMA, "dpo": ctx.n if dpo is None else dpo, "stage": stage, "action": action}
    out.update({k: v for k, v in keys.items() if v not in (None, [], "")})
    return _bounded(out)


def _bounded(answer: dict) -> dict:
    """Trim notes and long text until the answer fits MAX_ANSWER_BYTES."""
    def size():
        return len(json.dumps(answer).encode())
    while size() > MAX_ANSWER_BYTES and answer.get("notes"):
        answer["notes"] = answer["notes"][:-1]
    for key in ("question", "reason"):
        if size() > MAX_ANSWER_BYTES and key in answer:
            if key == "question":
                answer["question"] = dict(answer["question"], text=answer["question"]["text"][:_MAX_TEXT])
            else:
                answer["reason"] = answer["reason"][:_MAX_TEXT]
    return answer


def _start_answer(ctx: Ctx, starts: list[dict]) -> dict:
    group = ctx.book.get("group") or {}
    items = [{k: s[k] for k in ("start_id", "kind", "subagent_type", "model", "prompt")} for s in starts]
    return _answer(ctx, "start", starts[0]["stage"], starts=items,
                   remaining_batches=len(ctx.book.get("queue") or []), notes=group.get("notes"))


def _wait(ctx: Ctx, stage, open_ids: list, notes: list | None = None) -> dict:
    return _answer(ctx, "wait", stage, open_starts=open_ids, notes=notes)


def _ask(ctx: Ctx, question: dict, dpo=None) -> dict:
    shown = {k: question.get(k) for k in ("id", "source", "text", "options", "context_files")}
    shown["text"] = str(shown["text"] or "")[:_MAX_TEXT]
    return _answer(ctx, "ask", question.get("stage"), dpo=dpo, question=shown)


def _checkpoint_options(stage: str) -> list:
    return [*CHECKPOINT_OPTIONS, "PARTIAL"] if stage == "validate" else list(CHECKPOINT_OPTIONS)


def _checkpoint_question(mission: Path, n: int, stage: str, text: str) -> dict:
    try:
        state = lr.load_state(resolve_dpo_dir(mission, n) / "dpo-lifecycle-state.json")
        files = lr._get_checkpoint_context_files(state, stage)
    except (DPOPathError, OSError, ValueError):
        files = []
    return {"id": f"d{n}-{stage}-checkpoint", "source": "checkpoint", "stage": stage, "dpo": n,
            "text": text, "options": _checkpoint_options(stage), "context_files": files}


# ─── giving out starts ──────────────────────────────────────────────────


def _stage_context(ctx: Ctx, stage: str, state: dict | None = None) -> dict:
    """What a stage agent reads: the runner's stage context and the mode of the run."""
    exec_state = _read_exec(ctx.mission)
    data = dict(lr._build_stage_context(state or ctx.state(), stage))
    data.update(stage=stage, dpo_dir=str(ctx.dpo_dir), automated=ctx.automated,
                permission_mode=exec_state.get("permission_mode"),
                destructive_op_policy=exec_state.get("destructive_op_policy"))
    responses = ctx.stage_dir(stage) / "responses.json"
    if responses.is_file():
        data["responses_path"] = str(responses)
    return data


def _body(spec: dict, path: Path, dpo_dir: Path, with_block: bool, record: str | None = None) -> str:
    if spec["kind"] == "stage":
        return spec.get("task", "Read {path} and do the stage it names. End with one line: RESULT: <path>.").format(
            path=path)
    lines = []
    if with_block and spec.get("plugin_run"):
        lines.append(spec["plugin_run"].rstrip("\n"))
    lines.append(f"Context file: {path}")
    if spec.get("plugin_run") and not with_block:
        lines.append("Your plugin-run block is in the context file, under plugin_run.")
    if record:
        lines.append(record)
    lines += [FIXED_LINES[0].format(dpo_dir=dpo_dir), FIXED_LINES[1]]
    return "\n".join(lines)


def _record_line(ctx: Ctx) -> str:
    """The add-outputs command for a named agent of the execute stage (design part 4.1)."""
    return RECORD_LINE.format(plugin=PLUGIN_ROOT, mission=shlex.quote(str(ctx.mission)), n=ctx.n)


def _issue_number(ctx: Ctx, stage: str) -> int:
    return 1 + max((s.get("issue", 0) for s in ctx.book["starts"] if s["stage"] == stage), default=0)


def _prompt(ctx: Ctx, stage: str, start_id: str, spec: dict) -> tuple[str, Path, dict | None]:
    """(prompt, context path, context) of one start. Writes nothing.

    A named agent of the execute stage gets the add-outputs line. When the prompt is too long,
    the plugin-run block moves to the context file first. The add-outputs line moves last, to
    `record_outputs`, and the prompt keeps RECORD_POINTER in its place: an agent that never
    records gets REJECT from the outputs gate."""
    path = Path(spec.get("context_path") or ctx.stage_dir(stage) / f"context-{start_id}.json")
    head = dispatch_line.render(str(ctx.mission), ctx.n, stage, start_id)
    record = _record_line(ctx) if spec["kind"] == "agent" and stage == "execute" else None
    with_block = True
    prompt = head + "\n" + _body(spec, path, ctx.dpo_dir, with_block, record)
    context = spec.get("context")
    if len(prompt.encode()) > MAX_PROMPT_BYTES and spec.get("plugin_run"):
        with_block = False
        prompt = head + "\n" + _body(spec, path, ctx.dpo_dir, with_block, record)
        context = dict(context or {}, plugin_run=spec["plugin_run"])
    if len(prompt.encode()) > MAX_PROMPT_BYTES and record:
        prompt = head + "\n" + _body(spec, path, ctx.dpo_dir, with_block, RECORD_POINTER)
        context = dict(context or {}, record_outputs=record)
    if len(prompt.encode()) > MAX_PROMPT_BYTES:
        raise StepError(f"the prompt of {start_id} is {len(prompt.encode())} bytes; at most {MAX_PROMPT_BYTES}")
    return prompt, path, context


def _start_answer_bytes(ctx: Ctx, stage: str, specs: list[dict]) -> int:
    """The size of the `start` answer for `specs`, without notes (they are trimmed first)."""
    issue, model = _issue_number(ctx, stage), _model(ctx)
    items = []
    for i, spec in enumerate(specs):
        start_id = f"d{ctx.n}-{stage}-{issue}-{chr(97 + i)}"
        items.append({"start_id": start_id, "kind": spec["kind"], "subagent_type": spec["subagent_type"],
                      "model": model, "prompt": _prompt(ctx, stage, start_id, spec)[0]})
    answer = {"schema": STEP_SCHEMA, "dpo": ctx.n, "stage": stage, "action": "start", "starts": items,
              "remaining_batches": len(ctx.book.get("queue") or []) + 1}
    return len(json.dumps(answer).encode())


def _issue(ctx: Ctx, stage: str, specs: list[dict], group: dict | None = None) -> dict:
    """Give out the starts of `specs` as one batch and record them in starts.json."""
    book = ctx.book
    if group is not None:
        (ctx.stage_dir(stage) / WORKER_RESULT).unlink(missing_ok=True)
        book["groups"] = int(book.get("groups") or 0) + 1
        book["group"] = dict(group, id=book["groups"], stage=stage)
    gid = book["group"]["id"]
    issue = _issue_number(ctx, stage)
    lost = list(book.get("reissue_of") or [])
    book["reissue_of"] = []
    model, now, made = _model(ctx), _now(), []
    for i, spec in enumerate(specs):
        start_id = f"d{ctx.n}-{stage}-{issue}-{chr(97 + i)}"
        prompt, path, context = _prompt(ctx, stage, start_id, spec)
        if context is not None:
            path.parent.mkdir(parents=True, exist_ok=True)
            atomic_write_json(path, context)
        made.append({"start_id": start_id, "stage": stage, "kind": spec["kind"],
                     "subagent_type": spec["subagent_type"], "route": spec.get("route") or spec["subagent_type"],
                     "issued_at": now, "returned_at": None, "result": None,
                     "reissue_of": lost[i] if i < len(lost) else (lost[0] if lost else None),
                     "group": gid, "issue": issue, "model": model, "prompt": prompt})
    book["starts"].extend(made)
    _save_book(ctx)
    _update_exec(ctx.mission, ctx.n, {"started_at": now}, only_missing=True)
    return _start_answer(ctx, made)


def _stage_spec(ctx: Ctx, stage: str, route: str, kind: str | None, context: dict) -> dict:
    """The start of a stage provider: an agent of this plugin, a named agent, or a skill."""
    if kind == "stage":
        return {"kind": "stage", "subagent_type": route, "context": context,
                "context_path": ctx.stage_dir(stage) / "context.json"}
    if kind == "skill":
        return {"kind": "skill", "subagent_type": WORKER, "route": route,
                "context": dict(context, role="skill", skills=[{"route": route, "kind": "skill"}])}
    return {"kind": "agent", "subagent_type": route, "route": route, "context": dict(context, role="agent")}


def _issue_stage(ctx: Ctx, stage: str, provider: str | None, state: dict | None = None):
    """Start the provider of a stage. None when the stage was ended instead (no provider)."""
    if not provider:
        return _reject_stage(ctx, stage, f"no provider resolved for stage {stage}")
    kind, problem = _route_kind(ctx, provider)
    if problem:
        return _reject_stage(ctx, stage, f"no provider resolved for stage {stage}: {problem}")
    if not _room(ctx, 1):
        return _cap_wait(ctx, stage)
    spec = _stage_spec(ctx, stage, provider, kind, _stage_context(ctx, stage, state))
    return _issue(ctx, stage, [spec], group={"role": "stage"})


def _cap_wait(ctx: Ctx, stage) -> dict:
    return _wait(ctx, stage, [], [f"the mission has {_mission_open(ctx)} starts out; at most {MAX_OPEN_STARTS}"])


# ─── the execute stage ──────────────────────────────────────────────────


def _moments(ctx: Ctx) -> dict:
    """The `moment` of each route of the descriptor, keyed by the route (route_kind.routes)."""
    items = {item.get("skill"): item.get("moment")
             for item in ctx.descriptor().get("plugin_skills_to_invoke") or [] if isinstance(item, dict)}
    return {route: items.get(route) for route, _kind in route_kind.routes(ctx.descriptor())}


def _batches(ctx: Ctx, runs: list) -> tuple[list, list]:
    """The batches of one dispatch attempt, and the notes for the person.

    `moment: post_stage` runs come after the rest. A batch holds at most MAX_STARTS_PER_BATCH
    starts. The skill runs of a batch share one worker start. A `person` run starts nothing."""
    moments = _moments(ctx)
    notes: list = []
    phases: tuple[list, list] = ([], [])
    for run in runs:
        if run.get("mode") == "person":
            notes.append(f"{run.get('route')}: {run.get('note')}")
            continue
        phases[1 if moments.get(run.get("route")) == "post_stage" else 0].append(run)
    batches = []
    for phase in phases:
        batch: list = []
        worker = None
        for run in phase:
            if run.get("kind") == "skill" and worker is not None:
                worker["runs"].append(run)
                continue
            if len(batch) == MAX_STARTS_PER_BATCH:
                batches.append(batch)
                batch, worker = [], None
            unit = {"kind": run.get("kind"), "runs": [run]}
            if run.get("kind") == "skill":
                worker = unit
            batch.append(unit)
        if batch:
            batches.append(batch)
    return batches, notes


def _unit_spec(ctx: Ctx, unit: dict, context: dict) -> dict:
    runs = unit["runs"]
    if unit["kind"] == "agent":
        run = runs[0]
        record = {k: v for k, v in run.items() if k != "plugin_run"}
        return {"kind": "agent", "subagent_type": run["route"], "route": run["route"],
                "plugin_run": run.get("plugin_run"), "context": dict(context, role="agent", run=record)}
    if unit["kind"] == "skill":
        skills = [{k: v for k, v in r.items() if k != "plugin_run"} for r in runs]
        return {"kind": "skill", "subagent_type": WORKER, "route": ", ".join(r["route"] for r in runs),
                "context": dict(context, role="skill", skills=skills)}
    return {"kind": "native", "subagent_type": WORKER, "route": WORKER, "context": dict(context, role="native")}


def _issue_batch(ctx: Ctx) -> dict:
    batch = ctx.book["queue"][0]
    if not _room(ctx, len(batch)):
        _save_book(ctx)
        return _cap_wait(ctx, "execute")
    context = _stage_context(ctx, "execute")
    specs = [_unit_spec(ctx, unit, context) for unit in batch]
    # Long prompts: six of them can pass MAX_ANSWER_BYTES. Move the last units to a batch of
    # their own, right after this one, until the answer fits. No unit is dropped.
    keep = len(specs)
    while keep > 1 and _start_answer_bytes(ctx, "execute", specs[:keep]) > MAX_ANSWER_BYTES:
        keep -= 1
    moved = [batch[keep:]] if keep < len(batch) else []
    ctx.book["queue"] = moved + ctx.book["queue"][1:]
    answer = _issue(ctx, "execute", specs[:keep])
    ctx.book["group"]["notes"] = []  # the notes go with the first batch only
    _save_book(ctx)
    return answer


def _execute(ctx: Ctx):
    """dispatch_stage execute: a workflow result of ADR-062 first, else a new dispatch attempt."""
    mission = str(ctx.mission)
    try:
        staged = workflow_staging.read_stage_decision(mission, ctx.n, "execute")
    except (OSError, ValueError, KeyError) as exc:
        return _reject_stage(ctx, "execute", f"cannot read the workflow record of execute: {exc}")
    if workflow_staging.should_consume(staged):
        workflow_staging.finalize_decision(mission, dpo_index=ctx.n, stage="execute", strategy="workflow",
                                           consumed_at=_now())
        result = Path(workflow_staging.STAGING_PATH_TEMPLATE.format(mission_dir=mission, dpo_index=ctx.n,
                                                                     stage="execute"))
        return _proceed_execute(ctx, {"stage": "execute", "decision": "PROCEED", "artifacts_written": [],
                                      "source": "workflow"}, [str(result)])
    if not _room(ctx, 1):
        return _cap_wait(ctx, "execute")
    try:
        runs = hcv.dispatch_runs(ctx.root, ctx.mission, ctx.n)
    except ValueError as exc:
        return _reject_stage(ctx, "execute", str(exc))
    batches, notes = _batches(ctx, runs)
    if batches:  # the first execute start of this attempt: the I-17 gate reads writes after it
        state = ctx.state()
        stages = _g1 if isinstance(_g1 := state.get("stages"), dict) else {}
        state["stages"] = dict(stages, execute=dict(stages.get("execute") or {}, entered_at=_now()))
        ctx.save_state(state)
    (ctx.stage_dir("execute") / WORKER_RESULT).unlink(missing_ok=True)
    ctx.book["groups"] = int(ctx.book.get("groups") or 0) + 1
    ctx.book["group"] = {"id": ctx.book["groups"], "stage": "execute", "role": "execute",
                         "attempt": runs[0].get("attempt") if runs else None, "notes": notes}
    ctx.book["queue"] = batches
    _save_book(ctx)
    return _issue_batch(ctx) if batches else None


def _close_execute(ctx: Ctx, group: dict):
    try:
        problem = hcv._no_runs_problem(ctx.root, ctx.mission, ctx.n)
    except ValueError as exc:
        problem = str(exc)
    files, verdict, errors = [], None, []
    if problem == "":
        verdict = hcv.HandoffVerdict.NATIVE.value
    elif problem:
        errors = [problem]
    else:
        results = hcv.completion_runs(ctx.root, ctx.mission, ctx.n, plugin_paths=ctx.root / route_kind.PLUGIN_PATHS)
        errors = [r.reason for r in results if r.verdict == hcv.HandoffVerdict.FAIL]
        files = [str(r.result_file) for r in results if r.result_file]
        verdict = hcv.HandoffVerdict.PASS.value
    if not errors:
        return _proceed_execute(ctx, {"stage": "execute", "decision": "PROCEED", "artifacts_written": files,
                                      "verdict": verdict}, files + _worker_files(ctx))
    if ctx.automated:
        return _reject_stage(ctx, "execute", "; ".join(errors))
    ctx.book["question"] = {
        "id": f"d{ctx.n}-execute-completion-{group.get('attempt')}", "source": "completion", "stage": "execute",
        "text": "The check of the plugin results failed: " + "; ".join(errors),
        "options": list(COMPLETION_OPTIONS), "context_files": [str(ctx.dpo_dir / hcv.RUNS_FILE)],
        "errors": errors}
    _save_book(ctx)
    return _ask(ctx, ctx.book["question"])


def _worker_files(ctx: Ctx) -> list[str]:
    """The files that dpo-worker names under `files` of its entries in worker-result.json.

    A relative name is read from the project folder, where the worker runs, and made absolute
    as `dpo_descriptor.add_outputs` makes a path absolute."""
    data = _read_json(ctx.stage_dir("execute") / WORKER_RESULT)
    entries = [e for e in (data if isinstance(data, list) else []) if isinstance(e, dict)]
    named = [f for e in entries if isinstance(e.get("files"), list) for f in e["files"] if isinstance(f, str)]
    return [str((ctx.root / Path(f).expanduser()).absolute()) for f in named]


def _proceed_execute(ctx: Ctx, payload: dict, files: list):
    """Record the files this script knows as outputs, then run the I-17 outputs gate.

    Design part 4.1. The runner's own gate never sees the execute stage on this path: the stage
    has no checkpoint, so recording its signal moves `current_stage` on. So the gate runs here,
    once per PROCEED of execute. A block ends the stage with REJECT."""
    found = [f for f in dict.fromkeys(files) if Path(f).is_absolute() and Path(f).is_file()]
    if found:
        import dpo_descriptor  # noqa: PLC0415 - only this step writes outputs; it needs no jsonschema here

        dpo_descriptor.add_outputs(ctx.mission, ctx.n, found)
        ctx._descriptor = None
    rejection = lr._check_dpo_outputs_gate(ctx.state(), "execute", mode=ctx.mode)
    if rejection is not None:
        return _reject_stage(ctx, "execute", (
            f"the outputs gate (I-17) refused the DPO: {rejection.get('reason')}. Each file that a route "
            f"wrote must be recorded with dpo_descriptor.py add-outputs; see "
            f"{ctx.stage_dir('execute') / 'i17-gate.json'}"))
    return _record(ctx, "execute", payload)


# ─── signals, ends ──────────────────────────────────────────────────────


def _record(ctx: Ctx, stage: str, payload: dict | None = None):
    """Write the signal of a stage when a payload is given, then record it. None: go on."""
    path = ctx.stage_dir(stage) / "stage-signal.json"
    if payload is not None:
        path.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_json(path, payload)
    ctx.save_state(lr.record_stage_signal(ctx.state(), stage, str(path)))
    if payload is None or payload.get("decision") != "REJECT":
        ctx.book["lost"][stage] = 0
    _save_book(ctx)
    return None


def _reject_stage(ctx: Ctx, stage: str, reason: str):
    """End a stage with decision REJECT, so the runner ends the DPO with `reason`."""
    if stage not in lr.LIFECYCLE_STAGES or ctx.state().get("current_stage") != stage:
        return _finish(ctx, "rejected", reason)
    return _record(ctx, stage, {"stage": stage, "decision": "REJECT", "artifacts_written": [], "reason": reason})


def _finish(ctx: Ctx, result: str, reason: str, record: dict | None = None) -> dict:
    """End the DPO: the record file, the completion flag, the stamps. Answer `done`."""
    if result == "rejected":
        atomic_write_json(ctx.dpo_dir / "rejected.json", {"reason": reason, "rejected_at": _now()})
    elif result == "escalated":
        atomic_write_json(ctx.dpo_dir / "escalated.json", record)
    lr._write_completion_flag({"mission_dir": str(ctx.mission), "dpo_index": ctx.n})
    if any(p.get("dpo_index") == ctx.n for p in _pending(_read_exec(ctx.mission))):
        lifecycle_router.clear_pending_checkpoint(ctx.mission, ctx.n)
    ctx.book.update(group=None, queue=[], question=None, rerun=None)
    _save_book(ctx)
    _update_exec(ctx.mission, ctx.n, {"ended_at": _now(), "result": result, "reason": reason}, only_missing=True)
    return _done(ctx, {"result": result, "reason": reason})


def _done(ctx: Ctx, end: dict) -> dict:
    return _answer(ctx, "done", ctx.state().get("current_stage"), result=end["result"], reason=end.get("reason"))


def _ended(ctx: Ctx) -> dict | None:
    entry = _dpo_entry(_read_exec(ctx.mission), ctx.n) or {}
    if entry.get("ended_at") and entry.get("result"):
        return {"result": entry["result"], "reason": entry.get("reason") or ""}
    if _flag(ctx.dpo_dir, ctx.n).is_file() and not _open(ctx):
        for name, result in (("rejected.json", "rejected"), ("escalated.json", "escalated")):
            data = _read_json(ctx.dpo_dir / name)
            if data is not None:
                return {"result": result, "reason": (data or {}).get("reason", "")}
        return {"result": "complete", "reason": ""}
    return None


# ─── the outer loop (ADR-024) ───────────────────────────────────────────


def _complete(ctx: Ctx):
    state = ctx.state()
    stages = ctx.dpo_dir / "stages"
    signal_path = stages / "validate" / "stage-signal.json"
    signal = _read_json(signal_path) if state.get("stage_signal_paths", {}).get("validate") else None
    if not isinstance(signal, dict) or signal.get("decision") == "SKIP":
        return _finish(ctx, "complete", "")
    lr.on_validate_complete(ctx.state_path, stages)
    signal = _read_json(signal_path) or {}
    answers = [c for c in state.get("checkpoints_answered") or []
               if (c.get("checkpoint") or c.get("stage")) == "validate"]
    if answers and answers[-1].get("decision") == "PARTIAL":
        return _finish(ctx, "partial", "the validate checkpoint accepted a partial result")
    gaps = signal.get("outcome_gaps") or []
    decision = signal.get("outer_loop_decision")
    iterations = int(state.get("outer_loop_iterations") or 0)
    if decision == "ABORT":
        return _escalate(ctx, f"the confidence scorer gave ABORT: {signal.get('critical_failures') or []}",
                         iterations, gaps)
    if signal.get("outcome_achieved") is True:
        return _finish(ctx, "complete", "")
    if iterations >= MAX_OUTER_ITERATIONS:
        return _escalate(ctx, "Outer loop iteration cap exhausted without achieving DPO outcome",
                         MAX_OUTER_ITERATIONS, gaps)
    key = decision.lower() if decision else signal.get("retry_strategy")
    target = RETRY_TARGET_MAP.get(key or "", "execute")
    history = {"outer_loop_iteration": iterations, "pathway": ctx.descriptor().get("pathway"),
               "retry_strategy": signal.get("retry_strategy"), "outcome_gaps": gaps,
               "failure_summary": "; ".join(gaps) if gaps else "outcome not achieved"}
    for shadow in sorted((ctx.root / ".worktrees").glob(f"shadow-dpo{ctx.n}-*")):
        if shadow.is_dir():
            shutil.rmtree(shadow, ignore_errors=True)
    signal_path.unlink(missing_ok=True)
    # The runner writes the flag at the feedback answer, before this gate. The DPO runs again.
    _flag(ctx.dpo_dir, ctx.n).unlink(missing_ok=True)
    state = lr.reset_to_stage(state, target)
    state.setdefault("pathway_context_history", []).append(history)
    ctx.save_state(state)
    return None


def _escalate(ctx: Ctx, reason: str, iterations: int, gaps: list) -> dict:
    return _finish(ctx, "escalated", reason, {
        "reason": reason, "outer_loop_iterations_exhausted": iterations,
        "final_outcome_gaps": gaps, "escalated_at": _now()})


# ─── checkpoints and requests ───────────────────────────────────────────


def _apply_checkpoint(ctx: Ctx, stage: str, decision: str, by: str, rationale: str = "") -> None:
    ctx.save_state(lr.record_checkpoint(ctx.state(), stage, by, decision, rationale))
    if any(p.get("dpo_index") == ctx.n for p in _pending(_read_exec(ctx.mission))):
        lifecycle_router.clear_pending_checkpoint(ctx.mission, ctx.n)


def _record_pending(ctx: Ctx, stage: str, question: str) -> None:
    if not any(p.get("dpo_index") == ctx.n and p.get("stage") == stage for p in _pending(_read_exec(ctx.mission))):
        lifecycle_router.record_pending_checkpoint(ctx.mission, ctx.n, stage, question)


def _decision_start(ctx: Ctx, stage: str, question: dict, answer_path: Path, role: str, extra: dict) -> dict:
    """Start decision-agent on a question. It writes {"decision", "rationale"} to answer_path."""
    answer_path.unlink(missing_ok=True)
    context = {"role": "decision", "question": question["text"], "options": question.get("options") or [],
               "context_files": question.get("context_files") or [], "answer_path": str(answer_path),
               "answer_form": {"decision": "one of the options, or ESCALATE", "rationale": "..."},
               "mission_dir": str(ctx.mission), "dpo_index": ctx.n, "stage": stage, "automated": True,
               "dpo_descriptor": str(descriptor_file.existing_file(ctx.dpo_dir)
                                     or descriptor_file.descriptor_path(ctx.dpo_dir))}
    spec = {"kind": "stage", "subagent_type": DECISION_AGENT, "context": context,
            "context_path": ctx.stage_dir(stage) / f"{role}-context.json",
            "task": "Read {path} and answer the question it holds. Write your answer to the file it names. "
                    "End with one line: RESULT: <path>."}
    return _issue(ctx, stage, [spec], group=dict(extra, role=role, answer_path=str(answer_path)))


def _request_problem(data, ctx: Ctx, stage: str) -> str | None:
    if not isinstance(data, dict) or data.get("schema") != REQUEST_SCHEMA:
        return f"schema is not {REQUEST_SCHEMA}"
    if data.get("kind") == "question":
        if not isinstance(data.get("question"), str) or not data["question"].strip():
            return "a question request needs `question`"
        for key in ("options", "context_files"):
            value = data.get(key, [])
            if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
                return f"`{key}` must be a list of strings"
        return None
    if data.get("kind") == "start":
        route = data.get("route")
        if not isinstance(route, str) or ":" not in route or not isinstance(data.get("input_path"), str):
            return "a start request needs `route` (plugin:name) and `input_path`"
        allowed = set(descriptor_file.agent_refs(ctx.descriptor())) | set(STAGE_ALLOWED_STARTS.get(stage, ()))
        if route not in allowed:
            return f"stage {stage} asked to start {route}, which is not an agent of the DPO and not allowed for the stage"
        return None
    return "`kind` must be question or start"


def _request(ctx: Ctx, stage: str):
    """The stage agent left request.json and no signal: ask, or start what it asks for."""
    folder = ctx.stage_dir(stage)
    data = _read_json(folder / "request.json")
    state = ctx.state()
    key = f"{stage}#{state.get('outer_loop_iterations', 0)}.{(state.get('loop_counts') or {}).get(stage, 0)}"
    count = int(ctx.book["requests"].get(key, 0)) + 1
    ctx.book["requests"][key] = count
    (folder / "request.json").replace(folder / f"request-{count}.json")
    _save_book(ctx)
    if count > MAX_STAGE_REQUESTS:
        return _reject_stage(ctx, stage, f"too many requests in stage {stage}")
    problem = _request_problem(data, ctx, stage)
    if problem:
        return _reject_stage(ctx, stage, f"the request of stage {stage} is not valid: {problem}")
    if data["kind"] == "question":
        question = {"id": f"d{ctx.n}-{stage}-request-{count}", "source": "request", "stage": stage,
                    "text": data["question"], "options": data.get("options") or [],
                    "context_files": data.get("context_files") or [], "request": count}
        if not ctx.automated:
            ctx.book["question"] = question
            _save_book(ctx)
            return _ask(ctx, question)
        if not _room(ctx, 1):
            ctx.book["pending_request"] = question
            _save_book(ctx)
            return _cap_wait(ctx, stage)
        return _decision_start(ctx, stage, question, folder / f"request-answer-{count}.json", "request-decision",
                               {"question": question})
    kind, problem = _route_kind(ctx, data["route"])
    if problem:
        return _reject_stage(ctx, stage, f"cannot start {data['route']}: {problem}")
    context = dict(_stage_context(ctx, stage), role="request", input_path=data["input_path"])
    spec = _stage_spec(ctx, stage, data["route"], kind, context)
    if spec["kind"] == "stage":
        spec.pop("context_path")
    return _issue(ctx, stage, [spec], group={"role": "request-start", "request": count, "route": data["route"]})


def _respond(ctx: Ctx, stage: str, response: dict) -> None:
    path = ctx.stage_dir(stage) / "responses.json"
    data = _read_json(path)
    if not isinstance(data, dict):
        data = {"schema": RESPONSES_SCHEMA, "responses": []}
    data["responses"].append(dict(response, at=_now()))
    atomic_write_json(path, data)
    ctx.book["rerun"] = stage
    _save_book(ctx)


# ─── closing a group of starts ──────────────────────────────────────────


def _worker_failures(ctx: Ctx, stage: str, starts: list) -> list[tuple[str, str]]:
    """(route, cause) for each skill route of `starts` that worker-result.json marks `failed` or
    does not name. A missing file names no route. This is a partial guard: it does not read the
    skill_invoke_start events (design part 4)."""
    routes = [r.strip() for s in starts if s.get("kind") == "skill" for r in s["route"].split(",")]
    data = _read_json(ctx.stage_dir(stage) / WORKER_RESULT) if routes else None
    entries = [e for e in (data if isinstance(data, list) else []) if isinstance(e, dict)]
    failures = []
    for route in routes:
        own = [e for e in entries if e.get("route") == route]
        bad = [e for e in own if e.get("status") != "ran"]
        if not own:
            failures.append((route, "the worker wrote no entry for it"))
        elif bad:
            failures.append((route, str(bad[0].get("cause") or "the worker gave no cause")))
    return failures


def _close(ctx: Ctx, group: dict):
    starts = [s for s in ctx.book["starts"] if s.get("group") == group["id"]]
    ctx.book.update(group=None, queue=[], last_closed=group["role"])
    _save_book(ctx)
    stage, role = group["stage"], group["role"]
    failed = [s for s in starts if str(s.get("result") or "").startswith("failed:")]
    if failed:
        return _reject_stage(ctx, stage, f"cannot start {failed[0]['route']}: {failed[0]['result'][7:]}")
    worker_failed = _worker_failures(ctx, stage, starts)
    if worker_failed:
        return _reject_stage(ctx, stage, "cannot start {}: {}".format(*worker_failed[0]))
    if role == "execute":
        return _close_execute(ctx, group)
    if role == "stage":
        return _close_stage(ctx, stage, starts)
    if role in ("decision", "request-decision"):
        data = _read_json(Path(group["answer_path"]))
        decision = data.get("decision") if isinstance(data, dict) else None
        rationale = str((data or {}).get("rationale") or "") if isinstance(data, dict) else ""
        if role == "request-decision":
            if not isinstance(decision, str) or not decision.strip():
                return _reject_stage(ctx, stage, "decision-agent wrote no answer")
            _respond(ctx, stage, {**{k: group["question"][k] for k in ("request", "text")}, "kind": "question",
                                  "answer": decision, "answered_by": lr.ANSWERED_BY_AGENT, "rationale": rationale})
            return None
        if decision == "ESCALATE":
            ctx.book["question"] = _checkpoint_question(ctx.mission, ctx.n, stage, group["question"])
            _save_book(ctx)
            return _ask(ctx, ctx.book["question"])
        if decision in _checkpoint_options(stage):
            _apply_checkpoint(ctx, stage, cast(str, decision), lr.ANSWERED_BY_AGENT, rationale)
        else:
            _apply_checkpoint(ctx, stage, "REJECT", lr.ANSWERED_BY_AGENT, "decision-agent wrote no answer")
        return None
    if role == "request-start":
        _respond(ctx, stage, {"request": group["request"], "kind": "start", "route": group["route"],
                              "start_id": starts[0]["start_id"], "result": "returned"})
        return None
    return None  # discovery: next_action reads the discovery again


def _close_stage(ctx: Ctx, stage: str, starts: list):
    folder = ctx.stage_dir(stage)
    signal = folder / "stage-signal.json"
    if (folder / "request.json").is_file() and not signal.is_file():
        return _request(ctx, stage)
    if stage in completion_artifact.OWN_STAGE_AGENTS:
        result = completion_artifact.check_completion(ctx.mission, ctx.n, stage,
                                                      not_before=_epoch(starts[0]["issued_at"]))
        if not result.ok:
            return _reject_stage(ctx, stage, result.reason)
        return _record(ctx, stage)
    if not signal.is_file():
        return _record(ctx, stage, {"stage": stage, "decision": "PROCEED", "artifacts_written": []})
    return _record(ctx, stage)


# ─── the runner's next action ───────────────────────────────────────────


def _on_action(ctx: Ctx, action: dict):
    """Map one next_action to an answer. None: the state moved on, ask the runner again."""
    kind = action.get("action")
    state = ctx.state()
    if kind == "dispatch_discovery":
        if ctx.book.get("last_closed") == DISCOVERY:
            return _finish(ctx, "rejected", "the discovery is not fresh after discoverer ran")
        if not _room(ctx, 1):
            return _cap_wait(ctx, DISCOVERY)
        context = {"role": "discovery", "automated": True, "mission_dir": str(ctx.mission), "dpo_index": ctx.n,
                   "capability_map": state.get("capability_map_path"), "discovery_yaml": state.get("discovery_yaml_path")}
        spec = {"kind": "stage", "subagent_type": DISCOVERER, "context": context,
                "context_path": ctx.dpo_dir / "discovery-context.json",
                "task": "Read {path} and refresh the discovery it names. End with one line: RESULT: <path>."}
        return _issue(ctx, DISCOVERY, [spec], group={"role": DISCOVERY})
    if kind == "dispatch_stage":
        stage = action["stage"]
        if stage == "execute":
            return _execute(ctx)
        return _issue_stage(ctx, stage, (action.get("context") or {}).get("provider"), state)
    if kind == "dispatch_parallel_stage":
        stage = action.get("primary", "plan")
        provider = lr._resolve_stage_provider(state, stage)
        if not provider:
            return _reject_stage(ctx, stage, f"no provider resolved for stage {stage}")
        provider_kind, problem = _route_kind(ctx, provider)
        if problem:
            return _reject_stage(ctx, stage, f"no provider resolved for stage {stage}: {problem}")
        if not _room(ctx, 2):
            return _cap_wait(ctx, stage)
        context = _stage_context(ctx, stage, state)
        dod = {"kind": "stage", "subagent_type": DOD_GENERATOR,
               "context": dict(context, role="dod", output_path=str(ctx.stage_dir("spec") / "definition_of_done.json"))}
        return _issue(ctx, stage, [_stage_spec(ctx, stage, provider, provider_kind, context), dod],
                      group={"role": "stage"})
    if kind == "skip_stage":
        stage = action["stage"]
        return _record(ctx, stage, {"stage": stage, "decision": "SKIP", "artifacts_written": [],
                                    "stage_confidence": 1.0, "rationale": action.get("rationale", "")})
    if kind == "raise_checkpoint":
        _record_pending(ctx, action["stage"], action["checkpoint_question"])
        question = _checkpoint_question(ctx.mission, ctx.n, action["stage"], action["checkpoint_question"])
        return _ask(ctx, question)
    if kind == "dispatch_decision_agent":
        stage = action["stage"]
        if not _room(ctx, 1):
            return _cap_wait(ctx, stage)
        _record_pending(ctx, stage, action["checkpoint_question"])
        question = _checkpoint_question(ctx.mission, ctx.n, stage, action["checkpoint_question"])
        question["context_files"] = action.get("context_files") or question["context_files"]
        return _decision_start(ctx, stage, question, ctx.stage_dir(stage) / "checkpoint-answer.json", "decision",
                               {"question": action["checkpoint_question"]})
    if kind == "reject_dpo":
        return _finish(ctx, "rejected", action.get("reason") or "the runner rejected the DPO")
    if kind == "complete_dpo":
        return _complete(ctx)
    raise StepError(f"the runner gave an action this script does not know: {kind!r}")


def _advance(ctx: Ctx) -> dict:
    for _ in range(_MAX_LOOP):
        book = ctx.book
        if book.get("question"):
            return _ask(ctx, book["question"])
        opened = _open(ctx)
        if opened:
            launched = {e.get("start_id") for e in _events(_events_file(ctx.mission, ctx.n))
                        if e.get("event") == "start"}
            not_launched = [s["start_id"] for s in opened if s["start_id"] not in launched]
            if not_launched:
                # Never give a start out twice: an agent that did start, with its event lost, would run
                # again. Only --reissue gives it out again (final review I1).
                return _wait(ctx, opened[0]["stage"], [s["start_id"] for s in opened], [_no_event_note(not_launched)])
            events = _events(_events_file(ctx.mission, ctx.n))
            notes = [f"{s['start_id']} has stopped; call step with --returned {s['start_id']}"
                     for s in opened if _start_ended(ctx.mission, ctx.n, s, events)]
            return _wait(ctx, opened[0]["stage"], [s["start_id"] for s in opened], notes)
        if book.get("pending_request"):
            question = book.pop("pending_request")
            folder = ctx.stage_dir(question["stage"])
            if not _room(ctx, 1):
                book["pending_request"] = question
                return _cap_wait(ctx, question["stage"])
            answer = _decision_start(ctx, question["stage"], question,
                                     folder / f"request-answer-{question['request']}.json", "request-decision",
                                     {"question": question})
            return answer
        if book.get("rerun"):
            stage = book["rerun"]
            state = ctx.state()
            answer = _issue_stage(ctx, stage, lr._resolve_stage_provider(state, stage), state)
            if answer is not None and answer["action"] == "wait":
                return answer
            book["rerun"] = None
            _save_book(ctx)
            if answer is not None:
                return answer
            continue
        group = book.get("group")
        if group:
            if book.get("queue"):
                return _issue_batch(ctx)
            answer = _close(ctx, group)
        else:
            answer = _on_action(ctx, lr.next_action(ctx.state(), ctx.mode, ctx.yolo_safe))
        if answer is not None:
            return answer
    raise StepError(f"DPO {ctx.n}: the loop did not settle after {_MAX_LOOP} actions")


# ─── step: answers and returns ──────────────────────────────────────────


def _revalidation_due(mission_dir, dpo) -> list[int]:
    """The DPOs that hold DPO `dpo` back until the plan revalidation ran (plan_revalidation.guard).
    Empty when the guard lets the DPO go: it has begun, or no ended DPO owes a record."""
    import plan_revalidation  # noqa: PLC0415 - it imports this module

    allowed, _message = plan_revalidation.guard(mission_dir, dpo)
    return [] if allowed else plan_revalidation.held_by(mission_dir)


def _own_question(ctx: Ctx, exec_state: dict) -> dict | None:
    if ctx.book.get("question"):
        return ctx.book["question"]
    if not ctx.automated:
        for entry in _pending(exec_state):
            if entry.get("dpo_index") == ctx.n:
                return _checkpoint_question(ctx.mission, ctx.n, entry.get("stage"), entry.get("checkpoint_question"))
    return None


def _answer_problem(question: dict | None, ctx: Ctx, answer: str) -> str | None:
    if question is None:
        return f"DPO {ctx.n} has no open question"
    options = question.get("options") or []
    if question["source"] in ("checkpoint", "completion"):
        if not any(answer.strip().lower() == o.lower() for o in options):
            return f"the answer to {question['id']} must be one of {', '.join(options)}"
    elif not answer.strip():
        return f"the answer to {question['id']} is empty"
    return None


def _apply_answer(ctx: Ctx, question: dict, answer: str, by: str, rationale: str):
    source, stage = question["source"], cast(str, question.get("stage"))
    chosen = next((o for o in question.get("options") or [] if o.lower() == answer.strip().lower()), answer.strip())
    ctx.book["question"] = None
    _save_book(ctx)
    if source == "checkpoint":
        _apply_checkpoint(ctx, stage, chosen, by, rationale)
    elif source == "request":
        _respond(ctx, stage, {"request": question.get("request"), "kind": "question", "text": question["text"],
                              "answer": chosen, "answered_by": by, "rationale": rationale})
    elif chosen == "Skip":
        return _proceed_execute(ctx, {"stage": "execute", "decision": "PROCEED", "artifacts_written": [],
                                      "skipped_errors": question.get("errors") or []}, _worker_files(ctx))
    elif chosen == "Abort":
        return _reject_stage(ctx, "execute", "; ".join(question.get("errors") or []) or "aborted by the person")
    return None


def _stops(events: list, start_id: str) -> int:
    return sum(1 for e in events if e.get("event") == "stop" and e.get("start_id") == start_id)


def _start_ended(mission: Path, n: int, start: dict, events: list) -> bool:
    """True when the start has ended: the one rule of step, --reissue, the wait notes and status.

    SubagentStop hooks run in parallel: a sim-agent or eval-agent that require-completion-artifact
    sends back has a stop event all the same, and goes on. The hook writes a `sent_back` event when
    it blocks. So a start has ended when it has more stops than sent_back events. With the hook off,
    or failing, one stop ends it, and the completion check of the stage decides (design part 6)."""
    sent_back = sum(1 for e in events if e.get("event") == completion_artifact.SENT_BACK
                    and e.get("start_id") == start["start_id"])
    return _stops(events, start["start_id"]) > sent_back


def _no_event_note(ids: list) -> str:
    return (f"No start event for {', '.join(ids)}. If you started it, check that {dispatch_events.START_SWITCH} "
            f"is not 0. When it cannot run, call step with --returned {ids[0]}=failed:<cause>. To give it out "
            f"again, call step with --reissue.")


def _returned_problem(ctx: Ctx, events: list, start: dict | None, start_id: str, failed) -> str | None:
    if start is None:
        return f"{start_id} is not an open start of DPO {ctx.n}"
    if failed is not None:
        return None
    route = start["route"]
    if not any(e.get("event") == "start" and e.get("start_id") == start_id
               and e.get("subagent") == start["subagent_type"] for e in events):
        return (f"no start was recorded for {route} ({start_id}); is the record-subagent-start hook on? "
                f"Its switch is {dispatch_events.START_SWITCH}")
    if not _start_ended(ctx.mission, ctx.n, start, events):
        return (f"{route} has not stopped ({start_id}); wait for its completion notice. The stop event comes "
                f"from the record-subagent-stop hook; its switch is {dispatch_events.STOP_SWITCH}")
    return None


def _mark(start: dict, result: str) -> None:
    start["returned_at"] = _now()
    start["result"] = result


def _reissue(ctx: Ctx, events: list):
    """Each open start with no stop event is lost; one that ended is applied as returned. A start
    that the completion hook sent back (one stop, no valid signal) is still out: it stays open."""
    lost = []
    for start in _open(ctx):
        if _start_ended(ctx.mission, ctx.n, start, events):
            _mark(start, "returned")
        elif not _stops(events, start["start_id"]):
            _mark(start, "lost")
            lost.append(start)
    if not lost:
        _save_book(ctx)
        return None
    stage = lost[0]["stage"]
    count = int(ctx.book["lost"].get(stage, 0)) + 1
    ctx.book["lost"][stage] = count
    ctx.book.update(group=None, queue=[], reissue_of=[s["start_id"] for s in lost])
    _save_book(ctx)
    if count > MAX_REISSUES:
        return _reject_stage(ctx, stage, f"the start of {lost[0]['route']} was lost {count} times")
    return None


def step_dpo(mission_dir, n: int, mode: str, yolo_safe: bool = False, returned=(), answer: str | None = None,
         answered_by: str | None = None, rationale: str = "", reissue: bool = False) -> dict:
    """One step of DPO n. Raise StepError for a refusal, before anything is written."""
    ctx = _context(mission_dir, n, mode, yolo_safe)
    end = _ended(ctx)
    if end:
        return _done(ctx, end)
    due = _revalidation_due(ctx.mission, n)
    if due:
        return _answer(ctx, "revalidate", dpos=due)
    exec_state = _read_exec(ctx.mission)
    events = _events(_events_file(ctx.mission, n))
    # Check everything before writing anything.
    errors, by_id = [], {s["start_id"]: s for s in _open(ctx)}
    question = _own_question(ctx, exec_state) if answer is not None else None
    if answer is not None:
        problem = _answer_problem(question, ctx, answer)
        if problem:
            errors.append(problem)
    for start_id, failed in returned:
        problem = _returned_problem(ctx, events, by_id.get(start_id), start_id, failed)
        if problem:
            errors.append(problem)
    if errors:
        raise StepError("\n".join(errors))
    for start_id, failed in returned:
        _mark(by_id[start_id], f"failed:{failed}" if failed is not None else "returned")
    if returned:
        _save_book(ctx)
    result = None
    if answer is not None:
        result = _apply_answer(ctx, cast(dict, question), answer, cast(str, answered_by), rationale)
    if result is None and reissue:
        result = _reissue(ctx, events)
    if result is not None:
        return result
    # An open checkpoint comes first: the hook refuses every start but decision-agent's while one
    # is open, in any mode (lifecycle_checkpoint_guard.py). Interactive: ask it. Other modes: the
    # decision-agent of the other DPO answers it, and this DPO waits, unless its own checkpoint is
    # open: then its next start is its own decision-agent, which the hook lets through. Without
    # that, two DPOs with open checkpoints and no decision-agent out would wait on each other.
    pending = _pending(_read_exec(ctx.mission))
    own = [p for p in pending if p.get("dpo_index") == n]
    others = sorted((p for p in pending if p.get("dpo_index") != n), key=lambda p: p.get("dpo_index") or 0)
    if not ctx.automated and not ctx.book.get("question"):
        first = (own or others or [None])[0]
        if first is not None:
            m = first.get("dpo_index")
            return _ask(ctx, _checkpoint_question(ctx.mission, m, first.get("stage"),
                                                  first.get("checkpoint_question")), dpo=m)
    elif ctx.automated and others and not own:
        m, at = others[0].get("dpo_index"), others[0].get("stage")
        return _wait(ctx, ctx.state().get("current_stage"), [s["start_id"] for s in _open(ctx)],
                     [f"DPO {m} has an open checkpoint at {at}; no start but decision-agent's can begin "
                      f"until it is answered. Call step for DPO {m}, then for this DPO again."])
    return _advance(ctx)


# ─── evidence of where a DPO is (shared with next_wave.py) ──────────────


def dpo_phase(mission_dir, n: int, exec_state: dict | None = None) -> str:
    """not_begun, running, owed, waiting_answer or ended, from the evidence on disk.

    ended: the completion flag. Begun: the state's lifecycle_dispatch_verified, or a start event.
    running: a start event with no stop event (dispatch_events.out_starts) that step did not
    close, or an open start that has not ended by _start_ended (sent back). waiting_answer: a
    pending checkpoint of the DPO, or a question of this script. owed: begun, and none of these.
    next_wave.py reads waiting_answer as running."""
    mission = Path(mission_dir)
    exec_state = _read_exec(mission) if exec_state is None else exec_state
    try:
        folder = resolve_dpo_dir(mission, n)
    except DPOPathError:
        folder = None
    if folder is not None and _flag(folder, n).is_file():
        return "ended"
    events_file = _events_file(mission, n)
    events = _events(events_file)
    out = dispatch_events.out_starts(events_file)
    started = bool(out) or any(e.get("event") == "start" for e in events)
    entry = _dpo_entry(exec_state, n) or {}
    if not (entry.get("lifecycle_dispatch_verified") is True or started):
        return "not_begun"
    book = _read_json(folder / STARTS_FILE) if folder is not None else None
    starts = (book or {}).get("starts") or [] if isinstance(book, dict) else []
    closed = {s.get("start_id") for s in starts if s.get("returned_at") is not None}
    launched = {e.get("start_id") for e in events if e.get("event") == "start"}
    # A start event with no stop, unless step closed it (lost); or an open start that has a stop
    # but did not end (the completion hook sent it back).
    held = [s for s in starts if s.get("returned_at") is None and s.get("start_id") in launched
            and not _start_ended(mission, n, s, events)]
    if held or any(e["start_id"] not in closed for e in out):
        return "running"
    if any(p.get("dpo_index") == n for p in _pending(exec_state)) or (isinstance(book, dict) and book.get("question")):
        return "waiting_answer"
    return "owed"


def status_line(mission_dir, n: int, exec_state: dict | None = None) -> dict:
    mission = Path(mission_dir).resolve()
    exec_state = _read_exec(mission) if exec_state is None else exec_state
    phase = dpo_phase(mission, n, exec_state)
    try:
        folder = resolve_dpo_dir(mission, n)
    except DPOPathError:
        folder = None
    stage, opened, unlaunched = None, [], False
    if folder is not None:
        state = _read_json(folder / "dpo-lifecycle-state.json") or {}
        stage = state.get("current_stage")
        events = {e.get("start_id"): e for e in _events(_events_file(mission, n)) if e.get("event") == "start"}
        now = datetime.now(timezone.utc).timestamp()
        for start in (_read_json(folder / STARTS_FILE) or {}).get("starts") or []:
            if start.get("returned_at") is None:
                unlaunched = unlaunched or start["start_id"] not in events
                since = _epoch((events.get(start["start_id"]) or {}).get("ts") or start.get("issued_at")) or now
                opened.append({"start_id": start["start_id"], "route": str(start.get("route"))[:48],
                               "out_minutes": int((now - since) // 60)})
    entry = _dpo_entry(exec_state, n) or {}
    line: dict[str, Any] = {"dpo": n, "stage": stage, "state": phase, "open_starts": opened,
                            "result": entry.get("result")}
    if opened:  # what ends a start, so a person can see a hook that is off (Review Focus 2)
        # H1 (PLAN-STORY-1054): the host writes no stop event for an agent that a person stops, so a
        # start can stay open. The note names the way out.
        line["note"] = (f"no start event: is {dispatch_events.START_SWITCH} on?" if unlaunched else
                        f"{dispatch_events.STOP_SWITCH}; else --returned <start_id>=failed:<cause>")
    total = len(opened)
    while len(json.dumps(line).encode()) > MAX_STATUS_BYTES and line["open_starts"]:
        line["open_starts"] = line["open_starts"][:-1]
        line["open_total"] = total
    return line


def status(mission_dir, wave=None) -> list[dict]:
    mission = Path(mission_dir).resolve()
    exec_state = _read_exec(mission)
    if wave:
        ids = list(wave)
    else:
        dpos = exec_state.get("dpos")
        keys = dpos.keys() if isinstance(dpos, dict) else [d.get("dpo_index") or d.get("id")
                                                             for d in dpos or [] if isinstance(d, dict)]
        found = {int(str(k)) for k in keys if str(k).isdigit()}
        found |= {int(m.group(1)) for p in mission.glob("dpo-*") if (m := re.match(r"dpo-(\d+)", p.name))}
        ids = sorted(found)
    return [status_line(mission, n, exec_state) for n in ids]


# ─── begin ──────────────────────────────────────────────────────────────


def _completed_ids(state: dict) -> list[int]:
    dpos = state.get("dpos")
    items = dpos.items() if isinstance(dpos, dict) else [(d.get("dpo_index") or d.get("id"), d)
                                                         for d in dpos or [] if isinstance(d, dict)]
    return sorted(int(str(k)) for k, v in items if isinstance(v, dict) and v.get("status") == "completed"
                  and str(k).isdigit())


def _flagged_ids(mission: Path) -> list[int]:
    found = set()
    for flag in mission.glob("dpo-*/completion_flags/dpo*.done"):
        match = re.fullmatch(r"dpo(\d+)\.done", flag.name)
        if match:
            found.add(int(match.group(1)))
    return sorted(found)


def _first_state(plan_data: dict, workflow: bool) -> dict:
    """The first execution-state.yaml of a mission, from its plan. The scripts own the file (I4)."""
    now = _now()
    dpos = _g2 if isinstance(_g2 := plan_data.get("dpos"), list) else []
    ids = [d.get("id") for d in dpos if isinstance(d, dict)]
    first = next((n for n in ids if isinstance(n, int) and not isinstance(n, bool)), 1)
    return {"plan_id": str(plan_data.get("plan_id") or ""), "status": "executing_dpo", "started_at": now,
            "last_updated": now, "current_dpo": first, "current_step": None,
            "mission": {"goal": str(plan_data.get("goal") or ""), "started_at": now, "ledger_version": 1},
            "progress": {"dpos_completed": 0, "dpos_total": len(dpos), "steps_completed": 0, "steps_total": 0},
            "workflow_delegation_opt_in": workflow}


def begin(mission_dir, plan, workflow: bool = False) -> dict:
    """Mark the mission for session dispatch, and write the first state when there is none.
    Safe to call twice: a second call writes nothing, except a new `dispatch_session_id` when
    another session calls it (that session takes the mission back, PLAN-STORY-1054 R1)."""
    mission = Path(mission_dir).resolve()
    try:
        plan_data = yaml.safe_load(Path(plan).read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError) as exc:
        raise StepError(f"cannot read the plan {plan}: {' '.join(str(exc).split())}") from exc
    if not isinstance(plan_data, dict):
        raise StepError(f"the plan {plan} is not a mapping")
    if not _exec_path(mission).is_file():
        with locked_state_write(_exec_path(mission)) as live:
            if not live:
                live.update(_first_state(plan_data, workflow))
    hours = (plan_data.get("metadata") or {}).get("estimated_duration_hours")
    state = _read_exec(mission)
    flags = []
    for n in _completed_ids(state):
        try:
            folder = resolve_dpo_dir(mission, n)
        except DPOPathError:
            folder = mission / f"dpo-{n}"
        if not _flag(folder, n).is_file():
            _flag(folder, n).parent.mkdir(parents=True, exist_ok=True)
            _flag(folder, n).touch()
            flags.append(n)
    baseline = _flagged_ids(mission)
    started = state.get("started_at")
    clock = ({"started_at": str(started), "source": "state"} if _epoch(started) is not None
             else {"started_at": _now(), "source": "script"})
    changes: dict[str, Any] = {"dispatch_model": "session"} if state.get("dispatch_model") != "session" else {}
    if not state.get("schema_version"):
        changes["schema_version"] = sv.CURRENT_SCHEMA_VERSION
    if not isinstance(state.get("clock"), dict):
        changes["clock"] = clock
    if "budget_hours" not in (state.get("when") or {}):
        changes["when"] = dict(state.get("when") or {}, budget_hours=hours)
    if workflow and state.get("workflow_delegation_opt_in") is not True:
        changes["workflow_delegation_opt_in"] = True
    if "baseline" not in (state.get("revalidation") or {}):
        changes["revalidation"] = dict(state.get("revalidation") or {}, baseline=baseline)
    # The owner session (PLAN-STORY-1054 R1): the guards hold only the starts of this session.
    # Each call writes the current id, so /mission-control:resume takes the mission back.
    session_id = os.environ.get("CLAUDE_CODE_SESSION_ID", "").strip()
    if session_id:
        if state.get("dispatch_session_id") != session_id:
            changes["dispatch_session_id"] = session_id
    else:
        print("dpo_step begin: CLAUDE_CODE_SESSION_ID is not set, so no dispatch_session_id is written; "
              "the guards of this mission hold the starts of each session.", file=sys.stderr)
    if changes:
        with locked_state_write(_exec_path(mission)) as live:
            live.update(changes)
        state = _read_exec(mission)
    return {"ok": True, "dispatch_model": "session",
            "baseline": list((state.get("revalidation") or {}).get("baseline") or []),
            "flags_written": flags, "notice": TEAM_NOTICE if state.get("team_mode") is True else None}


# ─── command line ───────────────────────────────────────────────────────


def _returned_arg(value: str):
    match = _RETURNED.fullmatch(value.strip())
    if not match:
        raise argparse.ArgumentTypeError(f"{value!r} is not <start_id> or <start_id>=failed:<cause>")
    return match.group(1), match.group(2)


def _wave_arg(value: str) -> list[int]:
    try:
        return [int(v) for v in value.split(",") if v.strip()]
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"{value!r} is not a list of DPO ids") from exc


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="dpo_step", description="The loop of one DPO, for the session.")
    sub = parser.add_subparsers(dest="op", required=True)
    modes = ("interactive", "automated", "yolo")
    b = sub.add_parser("begin")
    b.add_argument("--mission-dir", required=True)
    b.add_argument("--plan", required=True)
    b.add_argument("--mode", required=True, choices=modes)
    b.add_argument("--workflow-delegation", action="store_true")
    s = sub.add_parser("step")
    s.add_argument("--mission-dir", required=True)
    s.add_argument("--dpo", required=True, type=int)
    s.add_argument("--mode", required=True, choices=modes)
    s.add_argument("--yolo-safe", action="store_true")
    s.add_argument("--returned", action="append", type=_returned_arg, default=[])
    s.add_argument("--answer")
    s.add_argument("--answered-by", choices=lr.ANSWERED_BY_VALUES)
    s.add_argument("--rationale", default="")
    s.add_argument("--reissue", action="store_true")
    t = sub.add_parser("status")
    t.add_argument("--mission-dir", required=True)
    t.add_argument("--wave", type=_wave_arg)
    return parser


def main(argv=None) -> int:
    parser = _parser()
    try:
        args = parser.parse_args(argv)
        if args.op == "step" and (args.answer is None) != (args.answered_by is None):
            parser.error("--answer and --answered-by go together")
    except SystemExit as exc:
        return 2 if exc.code else 0
    try:
        if args.op == "begin":
            print(json.dumps(begin(args.mission_dir, args.plan, args.workflow_delegation)))
        elif args.op == "status":
            for line in status(args.mission_dir, args.wave):
                print(json.dumps(line))
        else:
            print(json.dumps(step_dpo(args.mission_dir, args.dpo, args.mode, args.yolo_safe, args.returned,
                                  args.answer, args.answered_by, args.rationale, args.reissue)))
    except (StepError, descriptor_file.DescriptorError) as exc:
        for text in str(exc).splitlines():
            sys.stderr.write(f"ERROR: {' '.join(text.split())}\n")
        return 1
    return 0


if __name__ == "__main__":
    import caller_folder
    caller_folder.enter()
    sys.exit(main())
