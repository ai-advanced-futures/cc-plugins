# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
# plugins/mission-control/lib/handoff_contract_validator.py
"""The contract with a dispatched plugin (ADR-067): what the dispatch passes, and when the plugin is done.

The plugin map (`lib/plugin_map.py`) says what each target plugin can do. This module:

- builds the `plugin-run` block of an automated dispatch of a command that writes a result file
  (`plugin_run_block`), and writes the answers file that the block names (`write_answers`);
- judges whether a dispatched run finished (`check_completion`).

Completion verdicts:
  PASS     — the result file of the run passes the checker of the plugin-result standard; for a plugin
             with a graph, the document that its save script prints for the run passes it. A run of
             the plugin `native` passes too. The answer gives `checked`, the number of block runs
             checked, and `not_checked`, the other runs of the attempt with their mode.
  NATIVE   — the DPO's descriptor names no route and carries the mark of a planned native DPO
             (`route_kind.is_native`), and the latest attempt holds its one native record. Exit 0.
  DEGRADED — no result file is part of the contract: the route writes none, or the plugin has no map
             entry. The agent's return ends the run, and `reason` is the one line that says so.
  FAIL     — the result file or the graph run is missing, is not unique, or fails the checker. `reason`
             names the plugin.

The checker is the byte copy of the standard's own file in `schemas/plugin-result/`.

Command line (exit 0 ok, 1 failed check, 2 usage error, including a DPO id that is not 3, dpo_3 or
dpo-3; a failure prints `ERROR: <reason>` on stderr):
  handoff_contract_validator.py --root <project root> dispatch --mission-dir <mission dir> --dpo <id>
      [--route R]... [--plugin-paths F]
                          prints {"plugin_runs": [<run record>, ...]} and records the attempt. Each
                          record has a `kind` (agent, skill or native); `tool_for` gives its tool. A route
                          with no one kind in the installed plugins (`lib/route_kind.py`) exits 1, and so
                          does a descriptor that names no route and has no native mark.
  handoff_contract_validator.py --root <project root> completion --mission-dir <mission dir> --dpo <id>
      [--plugin-paths F]  checks each block run of the latest attempt. It fails when the DPO has no
                          descriptor, no attempt, or an attempt with no run while its descriptor names
                          a route, and when its descriptor names no route and has no native mark.
  F, the discovery's list of plugin folders, defaults to <root>/.mission-tmp/plugin-paths.json.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Optional

try:
    from lib import descriptor_file, plugin_map, route_kind
    from lib.dpo_path_resolver import DPONotFoundError, resolve_dpo_dir
except ImportError:  # pragma: no cover - sibling-lib fallback when `lib/` is on sys.path directly
    import descriptor_file  # type: ignore[no-redef]
    import plugin_map  # type: ignore[no-redef]
    import route_kind  # type: ignore[no-redef]
    from dpo_path_resolver import DPONotFoundError, resolve_dpo_dir  # type: ignore[no-redef]

_CHECKER = Path(__file__).resolve().parent.parent / "schemas" / "plugin-result" / "plugin_result_check.py"


def _load_checker():
    spec = importlib.util.spec_from_file_location("mission_control_plugin_result_check", _CHECKER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


PLUGIN_RESULT = _load_checker()


def save_command(script: Path) -> list:
    """The command of a save script, with no arguments. uv starts in the plugin folder of the script, so it takes no
    Python of the project."""
    plugin = next((folder for folder in script.parents if (folder / ".claude-plugin" / "plugin.json").is_file()),
                  script.parent)
    return ["uv", "run", "--quiet", "--directory", str(plugin), str(script)]


class HandoffVerdict(str, Enum):
    PASS = "PASS"
    DEGRADED = "DEGRADED"
    FAIL = "FAIL"
    NATIVE = "NATIVE"


@dataclass
class HandoffContractResult:
    plugin_name: str
    verdict: HandoffVerdict
    reason: str = ""
    result_file: Optional[Path] = None
    problems: list[str] = field(default_factory=list)


def _fail(plugin: str, reason: str, problems=()) -> HandoffContractResult:
    return HandoffContractResult(plugin, HandoffVerdict.FAIL, f"{plugin}: {reason}", problems=list(problems))


def check_completion(
    plugin: str,
    command: str,
    run_id: str,
    root: Path,
    plugin_dir: Optional[Path] = None,
    case: Optional[str] = None,
    m: Optional[dict] = None,
    runner: Optional[list] = None,
) -> HandoffContractResult:
    """Whether the dispatched run `run_id` of `command` (a command name or a route) finished."""
    if plugin == "native":
        return HandoffContractResult(plugin, HandoffVerdict.PASS, "native DPO: no result file expected")
    m = plugin_map.load() if m is None else m
    if plugin_map.entry(m, plugin) is None:
        return HandoffContractResult(plugin, HandoffVerdict.DEGRADED, plugin_map.generic_note(plugin))
    canonical = plugin_map.command_of(m, command)
    if canonical is None or not plugin_map.writes_result(m, canonical):
        return HandoffContractResult(
            plugin, HandoffVerdict.DEGRADED,
            f"{command} of {plugin} writes no result file: the agent's return ends the run.",
        )
    if not case:
        return _fail(plugin, f"no case was given for run {run_id}: a dispatched run is checked against the "
                             f"case of its plugin-run block")
    graph = plugin_map.graph(m, plugin)
    if graph:
        return _check_graph_run(plugin, canonical, run_id, Path(root), plugin_dir, case, graph, runner)
    return _check_result_file(plugin, canonical, run_id, Path(root), case)


def _doc_problems(doc, command: str, run_id: str, case: str) -> list:
    problems = PLUGIN_RESULT.check_result(doc)
    if problems:
        return problems
    run = doc.get("run", {})
    if doc.get("command") != command:
        problems.append(f"command is {doc.get('command')!r}, expected {command!r}")
    if run.get("run_id") != run_id:
        problems.append(f"run.run_id is {run.get('run_id')!r}, expected {run_id!r}")
    if run.get("case") != case:
        problems.append(f"run.case is {run.get('case')!r}, expected {case!r}")
    return problems


def _inside(path: Path, root: Path) -> bool:
    """True when the resolved path stays in the resolved root (the business-case path rule)."""
    try:
        path.resolve().relative_to(root.resolve())
    except (OSError, ValueError):
        return False
    return True


def _is_this_run(path: Path, run_id: str, case: str):
    """The document of a glob match when its own `run.run_id` and `run.case` are this run's, else None.

    The glob `*-<run_id>.json` also matches the run `foo-<run_id>` (C14), so the name alone is not enough.
    A file that does not parse raises ValueError. The caller names it only when no file is this run's,
    because the name alone cannot tell this run's file from the file of a run `foo-<run_id>`.
    """
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValueError) as exc:
        raise ValueError(f"cannot read {path.name}: {exc}") from exc
    run = doc.get("run") if isinstance(doc, dict) else None
    if isinstance(run, dict) and run.get("run_id") == run_id and run.get("case") == case:
        return doc
    return None


def _check_result_file(plugin: str, command: str, run_id: str, root: Path, case: str) -> HandoffContractResult:
    folder = root / f".{plugin}" / "results"
    matches = sorted(folder.glob(f"*-{run_id}.json")) if folder.is_dir() else []
    found, unread = [], []
    for path in matches:
        try:
            doc = _is_this_run(path, run_id, case) if _inside(path, root) else None
        except ValueError as exc:
            unread.append(str(exc))
            continue
        if doc is not None:
            found.append((path, doc))
    where = f".{plugin}/results/"
    if not found and unread:
        return _fail(plugin, "; ".join(unread))
    if not found:
        return _fail(plugin, f"no result file {where}*-{run_id}.json for run {run_id} of case {case}")
    if len(found) > 1:
        return _fail(plugin, f"{len(found)} result files for run {run_id} in {where}: a run writes one")
    path, doc = found[0]
    problems = _doc_problems(doc, command, run_id, case) or PLUGIN_RESULT.check_result_file(path)
    if problems:
        return _fail(plugin, f"{path.name} fails the result-file check: {problems[0]}", problems)
    return HandoffContractResult(plugin, HandoffVerdict.PASS, f"{plugin}: {path.name} passes", result_file=path)


def _check_graph_run(plugin, command, run_id, root, plugin_dir, case, graph, runner) -> HandoffContractResult:
    if plugin_dir is None:
        return _fail(plugin, f"the run is in the {graph['name']} graph, and no plugin folder was given to "
                             f"find {graph['save_script']}")
    script, root = Path(os.path.abspath(Path(plugin_dir) / graph["save_script"])), os.path.abspath(root)
    start = [*runner, str(script)] if runner else save_command(script)
    args = [*start, "--root", root, "results", "--run-id", run_id]
    if case:
        args += ["--case", case]
    try:
        done = subprocess.run(args, capture_output=True, text=True, env=dict(os.environ, PWD=root))
    except OSError as exc:
        return _fail(plugin, f"{graph['save_script']} did not start ({exc})")
    if done.returncode != 0:
        lines = [line.strip() for line in done.stderr.splitlines() if line.strip()]
        first = next((line for line in lines if line.startswith("ERROR:")), lines[-1] if lines else "no error text")
        return _fail(plugin, f"the {graph['name']} graph gives no run {run_id}: {first}")
    try:
        doc = json.loads(done.stdout)
    except ValueError:
        return _fail(plugin, f"{graph['save_script']} results printed no JSON")
    problems = _doc_problems(doc, command, run_id, case)
    if problems:
        return _fail(plugin, f"the {graph['name']} graph run {run_id} fails the result check: {problems[0]}",
                     problems)
    return HandoffContractResult(plugin, HandoffVerdict.PASS, f"{plugin}: the {graph['name']} graph run passes")


def plugin_run_block(command: str, answers_path: str, case: str, run_id: str, inputs_from: list,
                     m: Optional[dict] = None) -> str:
    """The fenced `plugin-run` block of an automated dispatch. ValueError when the checker refuses it."""
    m = plugin_map.load() if m is None else m
    if not plugin_map.writes_result(m, command):
        raise ValueError(f"{command} writes no result file, so its dispatch takes no plugin-run block")
    block = {"command": command, "automated": True, "answers_path": answers_path, "case": case,
             "run_id": run_id, "inputs_from": list(inputs_from)}
    problems = PLUGIN_RESULT.check_invocation(block, plugin_map.result_commands(m))
    if problems:
        raise ValueError("; ".join(problems))
    return "```plugin-run\n" + json.dumps(block) + "\n```\n"


def write_answers(path: Path, command: str, answers: dict, plugin_dir: Optional[Path] = None) -> Path:
    """Write the answers file of one dispatch: one section, keyed by the command.

    Each input must be in the target's `questions/<command part>.json` when plugin_dir is given. An empty
    section is valid: each input then stays the plugin's default. ValueError when a check fails.
    """
    if plugin_dir is not None:
        questions = Path(plugin_dir) / "questions" / f"{PLUGIN_RESULT.command_part(command)}.json"
        listed = {q["input"] for q in json.loads(questions.read_text(encoding="utf-8"))["questions"]}
        unknown = sorted(set(answers) - listed)
        if unknown:
            raise ValueError(f"{command} has no question for {', '.join(unknown)}")
    doc = {command: answers}
    problems = PLUGIN_RESULT.check_answers(doc)
    if problems:
        raise ValueError("; ".join(problems))
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
    return path


FORWARDED = "plugin_runs"
RUN_FIELDS = ("route", "plugin", "command", "mode", "kind", "kind_source", "attempt", "run_id", "case",
              "answers_path", "plugin_run", "note")
NATIVE_ROUTE = "mission-control:dpo-worker"
# The kind of a run decides the tool, and only the kind: `mode` sets the prompt text and the completion check.
TOOLS = {"agent": ("session", "Agent"), "skill": (NATIVE_ROUTE, "Skill"), "native": ("session", "Agent")}
RUNS_FILE = "plugin-runs.json"
RUNS_SCHEMA = "mission-control-plugin-runs/1"
_DPO_ID = re.compile(r"(?:dpo[-_]?)?([0-9]+)", re.IGNORECASE)


def dpo_number(value) -> int:
    """The DPO number of `3`, `dpo_3`, `dpo-3` or `DPO-3`. ValueError for any other form."""
    match = _DPO_ID.fullmatch(str(value).strip())
    if not match:
        raise ValueError(f"not a DPO id: {value!r} (use 3, dpo_3 or dpo-3)")
    return int(match.group(1))


def _dpo_dir(mission_dir: Path, n: int) -> Path:
    try:
        return resolve_dpo_dir(mission_dir, n)
    except DPONotFoundError:
        return Path(mission_dir) / f"dpo-{n}"


def _case(root: Path, mission_dir: Path) -> str:
    """The case of a run: the mission folder relative to the root when it is inside it, else as given."""
    try:
        return (Path(root) / mission_dir).resolve().relative_to(Path(root).resolve()).as_posix()
    except ValueError:
        return Path(mission_dir).as_posix()


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def run_id_for(mission_dir: Path, n: int, command: str, attempt: int) -> str:
    """`<mission>-dpo<N>-<command part>-<attempt>`: unique per route and attempt, and rebuilt from the
    state file alone. It matches the run_id pattern of the standard (at most 64 characters)."""
    head = f"{_slug(Path(mission_dir).name) or 'mission'}-dpo{n}"
    tail = f"-{attempt}"
    part = _slug(PLUGIN_RESULT.command_part(command))[: 64 - len(head) - len(tail) - 1].strip("-")
    return f"{head}-{part}{tail}" if part else f"{head}{tail}"


def tool_for(kind: str) -> tuple[str, str]:
    """(who starts the run, the tool) of a run of `kind`. ValueError for any other value."""
    if kind not in TOOLS:
        raise ValueError(f"not a run kind: {kind!r} (use {', '.join(TOOLS)})")
    return TOOLS[kind]


def _descriptor(dpo_dir: Path) -> dict:
    """The DPO descriptor that `dpo_descriptor.py materialize` wrote. A missing or unreadable
    descriptor raises ValueError, which names the path (ADR-071)."""
    try:
        return descriptor_file.load(descriptor_file.descriptor_path(dpo_dir))
    except descriptor_file.DescriptorError as exc:
        raise ValueError(str(exc)) from exc


def _routes_from_descriptor(dpo_dir: Path) -> list:
    """The routes of `plugin_skills_to_invoke` in the DPO descriptor (`route_kind.routes`)."""
    return [route for route, _kind in route_kind.routes(_descriptor(dpo_dir))]


def _plugin_dirs(root: Path, plugin_paths: Optional[Path]) -> list:
    return route_kind.read_plugin_paths(plugin_paths or Path(root) / route_kind.PLUGIN_PATHS)


def _kinds(root: Path, dpo_dir: Path, routes: Optional[list], plugin_paths: Optional[Path]) -> list:
    """(route, kind, kind_source) of each route to dispatch. The routes are the descriptor's when
    `routes` is None. ValueError when a route has no one kind, or when the descriptor names no route
    and has no native mark. A planned native DPO gives one route, NATIVE_ROUTE, of kind `native`."""
    dirs = _plugin_dirs(root, plugin_paths)
    if routes is None:
        descriptor = _descriptor(dpo_dir)
        named = route_kind.routes(descriptor)
        if not named:
            if not route_kind.is_native(descriptor):
                raise ValueError(f"the DPO names no route: {descriptor_file.descriptor_path(dpo_dir)}")
            return [(NATIVE_ROUTE, "native", "plan")]
        problems = route_kind.check(descriptor, dirs)
        if problems:
            raise ValueError("; ".join(problems))
    else:
        named = [(route, None) for route in routes]
    found = []
    for route, declared in named:
        kind, source, problem = route_kind.kind_of(route, declared, dirs)
        if problem:
            raise ValueError(problem)
        found.append((route, kind, source))
    return found


def _read_runs(dpo_dir: Path) -> dict:
    path = dpo_dir / RUNS_FILE
    if not path.is_file():
        return {"schema": RUNS_SCHEMA, "attempts": 0, "runs": []}
    return json.loads(path.read_text(encoding="utf-8"))


def dispatch_runs(root: Path, mission_dir: Path, dpo, routes: Optional[list] = None,
                  m: Optional[dict] = None, plugin_paths: Optional[Path] = None) -> list:
    """Record one dispatch attempt of a DPO and give one run record per route (RUN_FIELDS).

    Each record has the route's `kind` and `kind_source`: "plan" when the plan sets it, "resolved" when
    `lib/route_kind.py` found it in the installed plugins. Nothing is recorded when a route has no one kind.

    Each call is a new attempt: the attempt number is kept in `<dpo dir>/plugin-runs.json`, so a retry gets
    new run_ids and the run_ids can be rebuilt from that file. Modes:
      block   — the command writes a result file and a coach runs it: a plugin-run block and an answers file
      person  — the map marks the command `coach_runs: false`: one line, no block, no dispatch
      return  — a mapped route that writes no result file: one line; the agent's return ends the run
      generic — the plugin has no map entry: one line; the agent's return ends the run
      native  — a planned native DPO: one record, NATIVE_ROUTE, and no plugin is due
    """
    m = plugin_map.load() if m is None else m
    root, mission_dir, n = Path(root), Path(mission_dir), dpo_number(dpo)
    dpo_dir = _dpo_dir(root / mission_dir, n)
    kinds = _kinds(root, dpo_dir, routes, plugin_paths)
    state = _read_runs(dpo_dir)
    attempt = int(state.get("attempts", 0)) + 1
    case = _case(root, mission_dir)
    answers_path = (dpo_dir / f"answers-{attempt}.json").resolve()
    runs: list = []
    sections: dict = {}
    for route, kind, kind_source in kinds:
        plugin = route.split(":", 1)[0]
        command = plugin_map.command_of(m, route)
        run = dict.fromkeys(RUN_FIELDS)
        run.update(route=route, plugin=plugin, command=command, attempt=attempt, kind=kind, kind_source=kind_source)
        if kind == "native":
            run.update(plugin="native", command=None, mode="native",
                       note="a planned native DPO: dpo-worker does its work, and no plugin is due.")
        elif plugin_map.entry(m, plugin) is None:
            run.update(mode="generic", note=plugin_map.generic_note(plugin))
        elif command is None or not plugin_map.writes_result(m, command):
            run.update(mode="return", note=f"{route} writes no result file: the agent's return ends the run.")
        elif not plugin_map.coach_runs(m, command):
            run.update(mode="person", note=plugin_map.person_note(command))
        else:
            run_id = run_id_for(mission_dir, n, command, attempt)
            run.update(mode="block", run_id=run_id, case=case, answers_path=str(answers_path),
                       route=plugin_map.commands(m)[command]["route"],
                       plugin_run=plugin_run_block(command, str(answers_path), case, run_id, [], m))
            sections[command] = {}
        runs.append(run)
    dpo_dir.mkdir(parents=True, exist_ok=True)
    if sections:
        # One answers file per attempt, one empty section per block command: each input stays the
        # plugin's default, and its result file marks it as one (ADR-067 decision 5).
        problems = PLUGIN_RESULT.check_answers(sections)
        if problems:
            raise ValueError("; ".join(problems))
        answers_path.write_text(json.dumps(sections, indent=2) + "\n", encoding="utf-8")
    state.update(schema=RUNS_SCHEMA, attempts=attempt, runs=list(state.get("runs", [])) + runs)
    (dpo_dir / RUNS_FILE).write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    return runs


def _plugin_dir(plugin: str, plugin_paths: Optional[Path]) -> Optional[Path]:
    """The install folder of a plugin, from the discovery's list of install paths."""
    if plugin_paths is None:
        return None
    return route_kind.plugin_folder(plugin, route_kind.read_plugin_paths(plugin_paths))


def completion_runs(root: Path, mission_dir: Path, dpo, plugin_paths: Optional[Path] = None,
                    m: Optional[dict] = None, runner: Optional[list] = None) -> list:
    """The completion check of each `block` run of the latest attempt of a DPO."""
    m = plugin_map.load() if m is None else m
    root, mission_dir, n = Path(root), Path(mission_dir), dpo_number(dpo)
    state = _read_runs(_dpo_dir(root / mission_dir, n))
    latest = [r for r in state.get("runs", []) if r.get("attempt") == state.get("attempts") and r.get("mode") == "block"]
    return [
        check_completion(r["plugin"], r["command"], r["run_id"], root, _plugin_dir(r["plugin"], plugin_paths),
                         r["case"], m, runner)
        for r in latest
    ]


def _dispatch(args) -> int:
    runs = dispatch_runs(Path(args.root), Path(args.mission_dir), args.dpo, args.route or None,
                         plugin_paths=args.plugin_paths)
    print(json.dumps({FORWARDED: runs}))
    return 0


def _no_runs_problem(root: Path, mission_dir: Path, dpo) -> Optional[str]:
    """Why the latest attempt of a DPO has no run, or None when it has one. A planned native DPO
    (`route_kind.is_native`) whose latest attempt holds its one native record gives "" (NATIVE).
    A descriptor that names no route and has no native mark is a problem. Zero runs is never a PASS."""
    n = dpo_number(dpo)
    dpo_dir = _dpo_dir(root / mission_dir, n)
    descriptor = _descriptor(dpo_dir)
    routes = route_kind.routes(descriptor)
    if not routes and not route_kind.is_native(descriptor):
        return f"the DPO names no route: {descriptor_file.descriptor_path(dpo_dir)}"
    state = _read_runs(dpo_dir)
    if not state.get("attempts"):
        return f"DPO {n} has no dispatch attempt in {dpo_dir / RUNS_FILE}; run `dispatch` first"
    latest = [r for r in state.get("runs", []) if r.get("attempt") == state.get("attempts")]
    if not routes:
        if [(r.get("kind"), r.get("mode")) for r in latest] == [("native", "native")]:
            return ""
        return f"the latest attempt of native DPO {n} does not hold its one native record; run `dispatch` again"
    if latest:
        return None
    return f"the latest attempt of DPO {n} has no run, but its descriptor names {len(routes)} route(s)"


def _completion(args) -> int:
    plugin_paths = args.plugin_paths or Path(args.root) / ".mission-tmp" / "plugin-paths.json"
    problem = _no_runs_problem(Path(args.root), Path(args.mission_dir), args.dpo)
    if problem == "":
        print(json.dumps({"verdict": HandoffVerdict.NATIVE.value, "runs": [],
                          "reason": "a planned native DPO: no plugin ran, and none was due"}))
        return 0
    if problem:
        print(json.dumps({"verdict": "FAIL", "runs": [], "reason": problem}))
        sys.stderr.write(f"ERROR: {problem}\n")
        return 1
    results = completion_runs(Path(args.root), Path(args.mission_dir), args.dpo, plugin_paths)
    failed = [r for r in results if r.verdict == HandoffVerdict.FAIL]
    state = _read_runs(_dpo_dir(Path(args.root) / Path(args.mission_dir), dpo_number(args.dpo)))
    others = [{"route": r.get("route"), "mode": r.get("mode")} for r in state.get("runs", [])
              if r.get("attempt") == state.get("attempts") and r.get("mode") != "block"]
    print(json.dumps({"verdict": "FAIL" if failed else "PASS",
                      "runs": [{"plugin": r.plugin_name, "verdict": r.verdict.value, "reason": r.reason,
                                "result_file": str(r.result_file) if r.result_file else None} for r in results],
                      "checked": len(results), "not_checked": others}))
    for r in failed:
        sys.stderr.write(f"ERROR: {r.reason}\n")
    return 1 if failed else 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="The contract with a dispatched plugin (ADR-067)")
    parser.add_argument("--root", required=True, help="the project root")
    sub = parser.add_subparsers(dest="op", required=True)
    d = sub.add_parser("dispatch", help="record a dispatch attempt and print its plugin_runs")
    d.add_argument("--mission-dir", required=True, help="the mission folder, for example .mission-001")
    d.add_argument("--dpo", required=True, help="3, dpo_3 or dpo-3")
    d.add_argument("--route", action="append", help="a route to dispatch; default: the DPO descriptor's skills")
    d.add_argument("--plugin-paths", type=Path, help="default: <root>/.mission-tmp/plugin-paths.json")
    c = sub.add_parser("completion", help="check the result of each block run of the latest attempt")
    c.add_argument("--mission-dir", required=True)
    c.add_argument("--dpo", required=True, help="3, dpo_3 or dpo-3")
    c.add_argument("--plugin-paths", type=Path, help="default: <root>/.mission-tmp/plugin-paths.json")
    try:
        args = parser.parse_args(argv)
        dpo_number(args.dpo)
    except SystemExit as exc:
        return 2 if exc.code else 0
    except ValueError as exc:
        sys.stderr.write(f"ERROR: {exc}\n")
        return 2
    try:
        return _dispatch(args) if args.op == "dispatch" else _completion(args)
    except ValueError as exc:
        sys.stderr.write(f"ERROR: {exc}\n")
        return 1


if __name__ == "__main__":
    sys.exit(main())
