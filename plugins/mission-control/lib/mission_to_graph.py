# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6", "jsonschema>=4.17"]
# ///
"""A finished mission saves itself to the `mission` graph (ADR-069).

`plan_graph_writes` reads the files of a `.mission-NNN` folder and plans one page for each fact:
the Mission page, the Run page, a Dpo page for each DPO, and the Decision, Lesson and Outcome
pages of the run. Each plan item has the proposal shape of the queue (ADR-068), with
`graph: "mission"`, and one more key, `page`, that `apply` reads.

`apply` writes the pages through `scripts/mission_graph.py new|set|link`, the only writer of the
graph. The Mission page is made once for each mission: `resolve` finds it by `mission_id`. Each run
adds one Run page, found again by its `run_id`. A Dpo page is found again by its mission and its
`dpo_index`, and a rerun adds its run to the `run` list. Each page that `apply` writes is a
`draft`. This module never runs verify-run: a person accepts a run later, in a session of their own.

The command line decides the mode from `--automated`. Only the value `false` writes pages. Any
other value, or no value, adds the pages to `brain-proposals.json` and writes no graph file.

usage: uv run --quiet --directory "<plugin root>" "<plugin root>/lib/mission_to_graph.py" --mission-dir D --root R --automated true|false

It prints one JSON object: `mode`, `written` (the pages, relative to R), `queued` (the new
proposals), `run` (the ID of the Run page, or null) and `line` (one line for the person).
Exit 0 ok. Exit 1 for a data error, with `ERROR: <file>:1 [<rule>] <message>` on stderr.
Exit 2 for wrong arguments.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

try:
    import fcntl
except ImportError:  # no flock on this system: the checks run with no lock
    fcntl = None

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

import yaml  # noqa: E402

import brain_proposals as bp  # noqa: E402
import mission_history_writer  # noqa: E402
from mission_directory import ID_FILE, IdError, MissionDirectory  # noqa: E402
import remediation_register  # noqa: E402
from time_utils import utc_now_iso  # noqa: E402

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
GRAPH_SCRIPT = PLUGIN_ROOT / "scripts" / "mission_graph.py"
PYTHON_VAR = "MISSION_CONTROL_PYTHON"
GRAPH = "mission"
TYPE_ORDER = ("Mission", "Run", "Dpo", "Decision", "Lesson", "Outcome")
SUMMARY_MAX = 200  # the description of a page: one line
TITLE_MAX = 100
FIELD_MAX = 500  # a text field such as goal or pathway: one line
CALL_TIMEOUT = 120  # seconds for one call of mission_graph.py
TELEMETRY = "routing-telemetry.jsonl"
FINISHED = ("completed", "aborted")  # the end states of execution-state.yaml
NO_IDENTITY = ("Mission graph: no mission page was saved, because the id file %s %s. Delete the file, then save "
               "again: the save writes a new id.")
MISSION_NAME = re.compile(r"\.mission-\d+")  # a mission folder is `.mission-` and digits only
NOT_SET_UP = ("Mission graph: not set up, so no page was written. Run `/mission-control:setup` to set it up.")


class MissionError(Exception):
    """A mission folder that cannot be saved. `rule` is one word; `file` is the file at fault."""

    def __init__(self, message, rule, file):
        Exception.__init__(self, message)
        self.rule = rule
        self.file = file


class NoIdentity(MissionError):
    """The id file of the folder cannot be written or holds no id of this folder. The save skips the
    mission pages."""


class GraphError(Exception):
    """A call of mission_graph.py that failed. `not_found` is true for a key with no page."""

    def __init__(self, message, code=None, not_found=False):
        Exception.__init__(self, message)
        self.code = code
        self.not_found = not_found


class _TextTimeLoader(yaml.SafeLoader):
    """A SafeLoader that keeps a time as the text of the file: a time field of a page is a string."""


_TextTimeLoader.yaml_implicit_resolvers = {
    first: [(tag, regexp) for tag, regexp in resolvers if tag != "tag:yaml.org,2002:timestamp"]
    for first, resolvers in yaml.SafeLoader.yaml_implicit_resolvers.items()
}


# ---------------------------------------------------------------- read the mission folder


def read_yaml(path: Path, required=False) -> dict:
    if not path.is_file():
        if required:
            raise MissionError("the mission has no %s, so its run is not known" % path.name, "no-run", path)
        return {}
    try:
        data = yaml.load(path.read_text(encoding="utf-8"), Loader=_TextTimeLoader)
    except (OSError, yaml.YAMLError) as error:
        raise MissionError("cannot read %s: %s" % (path.name, error), "read", path)
    return data if isinstance(data, dict) else {}


def telemetry(mission_dir: Path) -> list:
    """The events of routing-telemetry.jsonl. A line that is not a JSON object is skipped."""
    path = mission_dir / TELEMETRY
    events = []
    for line in path.read_text(encoding="utf-8").splitlines() if path.is_file() else []:
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if isinstance(event, dict):
            events.append(event)
    return events


class Text:
    """One-line text for a page: the project root becomes relative, then the scrub of the queue
    (bp.one_line) replaces secrets, home paths and email addresses."""

    def __init__(self, root: Path):
        self.roots = sorted({str(root), os.path.realpath(root)}, key=len, reverse=True)

    def __call__(self, value, limit=SUMMARY_MAX) -> str:
        if value is None:
            return ""
        text = str(value)
        for root in self.roots:
            text = text.replace(root + os.sep, "").replace(root, ".")
        return bp.one_line(text, limit)

    def output(self, raw):
        """The path of an output relative to the root, or None for an output outside the root."""
        if not isinstance(raw, str) or not raw.strip() or raw.strip().startswith("~"):
            return None
        raw = raw.strip()
        for root in self.roots:
            path = os.path.normpath(raw if os.path.isabs(raw) else os.path.join(root, raw))
            if path.startswith(root.rstrip(os.sep) + os.sep):
                return Path(os.path.relpath(path, root)).as_posix()
        return None


def _int(value):
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 1 else None


def _proposal_id(*parts) -> str:
    return "p-" + hashlib.sha256("\n".join([GRAPH, *map(str, parts)]).encode("utf-8")).hexdigest()[:12]


def mission_key(mission_dir: Path) -> str:
    """The `mission_id` of the graph: the id file of the folder, such as `mission-001-20261205T143015Z`.
    The prompts make the folder, so the first code that needs the id makes the file (exclusive
    create); then the id stays for the life of the folder. A rerun keeps it. A new mission in a reused
    folder name gets a new one, because the archive command moves the folder with its file."""
    try:
        return MissionDirectory.ensure_id(mission_dir)
    except IdError as error:
        raise NoIdentity(str(error), "no-identity", mission_dir / ID_FILE)


def _check_folder(mission_dir: Path, root: Path, state_file: Path) -> None:
    """Refuse a folder that is not a mission folder inside the root, or that has no execution state."""
    if not MISSION_NAME.fullmatch(mission_dir.name):
        raise MissionError("%s is not a mission folder: its name is not .mission- and digits" % mission_dir.name,
                           "mission-dir", mission_dir)
    inside = False
    for base in {str(root), os.path.realpath(root)}:
        for path in {str(mission_dir), os.path.realpath(mission_dir)}:
            inside = inside or path.startswith(base.rstrip(os.sep) + os.sep)
    if not inside:
        raise MissionError("the mission folder is not inside the project root", "mission-dir", mission_dir)
    if not state_file.is_file():
        raise MissionError("the mission has no %s, so its run is not known" % state_file.name, "no-run", state_file)


def plan_graph_writes(mission_dir, root=None, notes=None) -> list:
    """The pages of a finished mission, as proposals for the `mission` graph. It writes no page. It writes
    one file only when it is missing: the id file of the mission folder (mission_key).

    `root` is the project root, by default the folder that holds the mission. When `notes` is a list,
    it gets one WARN line for each DPO folder with no readable descriptor."""
    mission_dir = Path(os.path.abspath(mission_dir))
    root = Path(os.path.abspath(root if root is not None else mission_dir.parent))
    text = Text(root)
    folder_id = mission_dir.name.lstrip(".")  # the name in the history line
    state_file = mission_dir / "execution-state.yaml"
    _check_folder(mission_dir, root, state_file)  # before the id file is written: a wrong folder gets none
    mission_id = mission_key(mission_dir)
    state = read_yaml(state_file, required=True)
    goals = _g1 if isinstance(_g1 := state.get("mission"), dict) else {}
    started = state.get("started_at") or goals.get("started_at")
    if not started:
        raise MissionError("execution-state.yaml has no started_at, so the run is not known", "no-run", state_file)
    started = _time(started, "started_at", state_file)
    run_id = "%s@%s" % (mission_id, started)
    pre_file = mission_dir / "pre-flight.yaml"
    pre = read_yaml(pre_file)
    history_file = root / ".claude" / "mission-history.md"
    history: dict = next((e for e in mission_history_writer.read_history(root) if e["mission_id"] == folder_id), {})
    criterion = text(pre.get("completion_criterion"), FIELD_MAX)
    # A finished execution state is the later fact: the history line can stay `active`.
    finished = state.get("status") if state.get("status") in FINISHED else None
    if finished is None and isinstance(state.get("revalidation"), dict) and state["revalidation"].get("ended"):
        finished = "aborted"  # end-mission ran; the status follows when the summary passes (ADR-073)
    status = finished or history.get("status") or state.get("status") or "unknown"
    plan = []
    repeats: dict = {}  # (type, title key) -> how often it came

    def add(type_name, find, title, description, fields, refs, source_dpo, evidence):
        fields = {key: value for key, value in fields.items() if value not in (None, "", [])}
        if find[0] == "title":
            # One key per page: a second entry with the same key, such as a second `revise` at one
            # checkpoint, gets " (2)", in file order, so each save gives the same keys.
            key = (type_name, find[1])
            repeats[key] = repeats.get(key, 0) + 1
            if repeats[key] > 1:
                mark = "%s (%d)" % (find[1], repeats[key])
                title = mark + title[len(find[1]):] if title.startswith(find[1]) else "%s (%d)" % (title, repeats[key])
                find = ("title", mark)
        part = find[1] if type_name in ("Mission", "Run") else "%s\n%s" % (run_id, find[1])
        plan.append({
            "id": _proposal_id(type_name, mission_id, part), "graph": GRAPH, "action": "new", "type": type_name,
            "title": text(title, TITLE_MAX), "description": text(description) or title,
            "source_dpo": source_dpo, "evidence": [str(p) for p in evidence if Path(p).is_file()],
            "status": "pending", "decided_by": None,
            "page": {"find": list(find), "fields": fields, "refs": refs},
        })

    goal = text(pre.get("mission_goal") or goals.get("goal") or history.get("goal"), FIELD_MAX) \
        or "The goal is not recorded in the mission folder."
    add("Mission", ("mission_id", mission_id), "%s: %s" % (mission_id, goal), goal,
        {"mission_id": mission_id, "goal": goal, "criterion": criterion,
         "why": text(pre.get("why_statement") or history.get("why"), FIELD_MAX)},
        {}, None, [pre_file, state_file, history_file])

    progress = _g2 if isinstance(_g2 := state.get("progress"), dict) else {}
    done, total = progress.get("dpos_completed"), progress.get("dpos_total")
    counted = ", with %s of %s DPOs done" % (done, total) if done is not None and total is not None else ""
    add("Run", ("run_id", run_id), "Run of %s started %s" % (mission_id, started),
        "The run ended with the status %s%s." % (status, counted),
        {"run_id": run_id, "started_at": started,
         "finished_at": _time(state.get("last_updated") or utc_now_iso(), "last_updated", state_file),
         "plugin_version": json.loads((PLUGIN_ROOT / ".claude-plugin" / "plugin.json").read_text("utf-8"))["version"]},
        {"mission": "mission"}, None, [state_file])

    outcomes = {}  # dpo index -> the outcome text of its descriptor
    folders = bp._dpo_folders(mission_dir)
    numbers = [number for number, _folder in folders]
    for number, folder in folders:
        if numbers.count(number) > 1:
            names = ", ".join(f.name for n, f in folders if n == number)
            raise MissionError("DPO %d has more than one folder (%s); rename or remove one" % (number, names),
                               "dpo-folders", folder)
    for number, folder in folders:
        descriptor_file, descriptor, problem = bp.read_descriptor(folder, _TextTimeLoader)
        if problem:
            if notes is not None:
                notes.append("WARN: %s:1 [descriptor] DPO %d: %s, so it has no Dpo page"
                             % (os.path.relpath(folder, root), number, problem))
            continue
        outcome = text(descriptor.get("outcome"), FIELD_MAX)
        outcomes[number] = outcome
        outputs = []
        for raw in descriptor.get("outputs") or [] if isinstance(descriptor.get("outputs"), list) else []:
            rel = text.output(raw)
            if rel and rel not in outputs and bp.scrub(rel) == rel:  # a path that holds a secret is left out
                outputs.append(rel)
        plugins = descriptor.get("plugins_involved") or []  # the plugins of the agents block (ADR-038)
        duration = descriptor.get("duration_hours")
        name = folder.name.split("-", 2)[2].replace("-", " ") if folder.name.count("-") >= 2 else outcome
        add("Dpo", ("dpo_index", number), "%s, DPO %d: %s" % (mission_id, number, name or "work item"),
            outcome or text(descriptor.get("pathway")) or "DPO %d of %s." % (number, mission_id),
            {"dpo_index": number, "pathway": text(descriptor.get("pathway"), FIELD_MAX), "outcome": outcome,
             "duration": float(duration) if isinstance(duration, (int, float)) and not isinstance(duration, bool)
             else None,
             "plugins": [text(p, TITLE_MAX) for p in plugins if isinstance(p, str) and text(p, TITLE_MAX)]
             if isinstance(plugins, list) else [],
             "outputs": outputs},
            {"mission": "mission", "run": "run"}, number, [descriptor_file])

    for answer in state.get("checkpoint_answers") or [] if isinstance(state.get("checkpoint_answers"), list) else []:
        if not isinstance(answer, dict) or not answer.get("answer"):
            continue
        dpo = _int(answer.get("dpo_id"))
        title = "DPO %s checkpoint: %s" % (dpo or "?", text(answer["answer"], 40))
        add("Decision", ("title", title), title,
            "At the checkpoint of DPO %s, the run chose %s." % (dpo or "?", text(answer["answer"], 40)),
            {"why": text(answer.get("notes"), FIELD_MAX)}, _refs(dpo), dpo, [state_file])

    for number, folder in folders:
        for rule in remediation_register.read_register(mission_dir, number):
            rid = text(rule.get("rule_id"), 20)
            what = text(rule.get("remediation_description")) or "a remediation with no description"
            add("Lesson", ("title", "%s of DPO %d" % (rid, number)), "%s of DPO %d: %s" % (rid, number, what), what,
                {"lesson_source": "remediation"}, _refs(number), number,
                [folder / "ACCUMULATED-REMEDIATIONS.jsonl"])

    telemetry_file = mission_dir / TELEMETRY
    met = {}
    for event in telemetry(mission_dir):
        dpo = _int(event.get("dpo_index", event.get("dpo_id")))
        name = event.get("event")
        if name == "dpo_outcome" and dpo is not None:
            met[dpo] = bool(event.get("outcome_achieved"))
        lesson = _routing_lesson(name, event, dpo, text)
        if lesson is None:
            continue
        add("Lesson", ("title", lesson[0]), lesson[0], lesson[1], {"lesson_source": "routing_telemetry"}, _refs(dpo), dpo,
            [telemetry_file])

    for dpo, achieved in sorted(met.items()):
        what = "met its outcome" if achieved else "did not meet its outcome"
        add("Outcome", ("title", "Outcome of DPO %d" % dpo), "Outcome of DPO %d" % dpo,
            "DPO %d %s%s" % (dpo, what, ": " + outcomes[dpo] if outcomes.get(dpo) else "."),
            {"criterion": criterion, "met": achieved}, dict(_refs(dpo), mission="mission"), dpo, [telemetry_file])
    if criterion:
        title = "Outcome of the run of %s" % mission_id
        add("Outcome", ("title", title), title,
            "The run ended with the status %s. A person decides whether it meets the criterion." % status,
            {"criterion": criterion}, {"mission": "mission", "run": "run"}, None, [pre_file, history_file])
    return plan


def _time(value, key: str, file: Path) -> str:
    """The text of a time of execution-state.yaml. A value that is not an ISO 8601 time is refused, and the
    error does not repeat it: it reaches a page name and a page field, and it may hold anything."""
    value = str(value).strip()
    try:
        datetime.fromisoformat(value)
    except ValueError:
        raise MissionError("%s in execution-state.yaml is not a time such as 2026-12-05T09:00:00Z, so the run "
                           "is not known" % key, "time", file)
    return value


def _refs(dpo) -> dict:
    refs = {"run": "run"}
    if dpo is not None:
        refs["dpo"] = dpo
    return refs


def _routing_lesson(name, event, dpo, text):
    """(title, description) of a finding of the routing telemetry, or None for an event that is no finding."""
    which = "DPO %s" % (dpo if dpo is not None else "?")
    if name == "mode_auditor_ratchet":
        reason = text(event.get("reason"), 120)
        return ("%s: the plan auditor raised the mode" % which,
                "The plan auditor raised %s from %s to %s%s." % (which, text(event.get("from"), 30) or "?",
                                                                 text(event.get("to"), 30) or "?",
                                                                 ": " + reason if reason else ""))
    if name == "dpo_outcome" and event.get("outcome_achieved") is False:
        return ("%s: the outcome was not met" % which, "%s did not meet its outcome." % which)
    if name == "dispatch_tier_fallback":
        reason = text(event.get("reason"), 120)
        return ("%s: the model tier fell back" % which,
                "%s ran on the fallback model tier%s." % (which, ": " + reason if reason else ""))
    return None


# ---------------------------------------------------------------- write the graph


class Graph:
    """Runs scripts/mission_graph.py. The python comes from the one interpreter order of
    scripts/brain_read.py, with the variable MISSION_CONTROL_PYTHON."""

    def __init__(self, root: Path):
        self.root = Path(os.path.abspath(root))  # the scripts run from other folders
        self.roots = sorted({str(self.root), os.path.realpath(self.root)}, key=len, reverse=True)

    def command(self, *args) -> list:
        try:
            start = bp.brain_read().interpreter(PYTHON_VAR, GRAPH_SCRIPT)
        except bp.brain_read().Failure as failure:
            raise GraphError(failure.why)
        return start + ["--root", str(self.root), *map(str, args)]

    def run(self, *args):
        """Run one operation. Return the CompletedProcess, whatever its exit code."""
        try:
            return subprocess.run(self.command(*args), capture_output=True, text=True, timeout=CALL_TIMEOUT,
                                  env=dict(os.environ, PWD=str(self.root)))
        except subprocess.TimeoutExpired:
            raise GraphError("mission_graph.py %s did not answer in time" % args[0])
        except OSError as error:
            raise GraphError("mission_graph.py %s cannot be run: %s" % (args[0], error.strerror or error))

    def relative(self, text: str) -> str:
        """`text` with the project root removed from each path, so a finding names a path in the project."""
        for root in self.roots:
            text = text.replace(root + os.sep, "").replace(root, ".")
        return text

    def call(self, *args) -> str:
        """Run one operation. Return its stdout. The error names the operation and the exit code, and
        its first line of stderr with the root removed: stderr can hold absolute paths."""
        done = self.run(*args)
        if done.returncode == 0:
            return done.stdout
        cause = bp.brain_read().first_line(done.stderr or done.stdout)
        for root in self.roots:
            cause = cause.replace(root, "<root>")
        raise GraphError("mission_graph.py %s failed with exit %d: %s" % (args[0], done.returncode,
                                                                          bp.one_line(cause, 200)),
                         done.returncode, done.returncode == 1 and "no page has" in done.stderr)

    def resolve(self, key):
        """The bundle path of the page of `key`, or None when no page has it."""
        try:
            return self.call("resolve", key).strip()
        except GraphError as error:
            if error.not_found:
                return None
            raise

    def pages(self, type_name, run=None) -> list:
        return json.loads(self.call("pages", type_name, *(["--run", run] if run else [])))


def _ref(path: str) -> str:
    """The link form of a page path: /<type folder>/<ID>.md."""
    return "/" + "/".join(Path(path).parts[-2:])


def _pairs(fields: dict) -> list:
    """KEY=VALUE arguments. A JSON value is YAML, so a text, a number, a list and a bool keep their type."""
    return ["%s=%s" % (key, json.dumps(value, ensure_ascii=False)) for key, value in fields.items()]


def apply(proposals, root, counts=None) -> list:
    """Write the planned pages through mission_graph.py. Return the paths made or changed, relative to the root.

    Mission first, then Run, then Dpo, then the rest, so each link names a page that exists. A page found
    again is written only when the plan changes it, and then it is `draft`: a person accepts it again. Its
    `verified` entries stay as history. A page that the plan does not change keeps its status and its file.
    `counts`, when given, gets `made`, `changed`, `reopened` (changed pages that were `stable`) and `run`."""
    graph = Graph(root)
    links: dict = {}
    written = []
    tally: dict = {"made": 0, "changed": 0, "reopened": 0, "run": None}
    mine = [p for p in proposals if p.get("graph") == GRAPH and "page" in p]
    for proposal in sorted(mine, key=lambda p: TYPE_ORDER.index(p["type"])):
        page = proposal["page"]
        type_name = proposal["type"]
        fields = dict(page["fields"])
        for field, target in page["refs"].items():
            if target == "mission":
                fields["mission"] = links["mission"]
            elif target == "run":
                fields["run"] = [links["run"]]
            elif ("dpo", target) in links:
                fields["dpo"] = links[("dpo", target)]
        found = _find(graph, type_name, page["find"], fields, links)
        if found is None:
            # `--title=VALUE`: a value that starts with `-` is not read as an option.
            path = graph.call("new", type_name, "--title=" + proposal["title"], "--description=" + proposal["description"],
                              *["--set=" + pair for pair in _pairs(fields)]).strip()
            tally["made"] += 1
            written.append(path)
        else:
            path, current = found["path"], found["frontmatter"]
            wanted = dict(fields, title=proposal["title"], description=proposal["description"])
            if type_name == "Dpo":  # a rerun adds its run to the list; the earlier runs stay
                runs = list(current.get("run") or [])
                wanted["run"] = runs + ([links["run"]] if links["run"] not in runs else [])
            if any(current.get(key) != value for key, value in wanted.items()):
                # A page is named by its ID: the path that resolve prints is relative to the root.
                graph.call("set", Path(path).stem, *_pairs(dict(wanted, status="draft")))
                tally["changed"] += 1
                tally["reopened"] += current.get("status") == "stable"
                written.append(path)
        key: str | tuple | None = {"Mission": "mission", "Run": "run"}.get(type_name)
        if type_name == "Dpo":
            key = ("dpo", fields["dpo_index"])
        if key is not None:
            links[key] = _ref(path)
        if type_name == "Run":
            tally["run"] = Path(path).stem
    if counts is not None:
        counts.update(tally)
    return written


def _find(graph, type_name, find, fields, links):
    """The page that this proposal changes, as an entry of `pages` (path and front matter), or None."""
    field, value = find
    if type_name in ("Mission", "Run"):
        path = graph.resolve(value)
        if path is None:
            return None
        return next(p for p in graph.pages(type_name) if p["path"] == path)
    if type_name == "Dpo":
        hits = [p for p in graph.pages("Dpo")
                if p["frontmatter"].get("mission") == fields["mission"] and p["frontmatter"].get("dpo_index") == value]
        return hits[0] if hits else None
    hits = [p for p in graph.pages(type_name, links["run"]) if p["frontmatter"].get("title") == value
            or p["frontmatter"].get("title", "").startswith(value + ":")]
    return hits[0] if hits else None


# ---------------------------------------------------------------- the checks after a save

FINDING = ("ERROR:", "WARN:", "SKIP:")
KNOWLEDGE_SCRIPT = "scripts/knowledge.py"


def run_checks(root) -> dict:
    """Run the brain check (`mission_graph.py check`) and the general check of the knowledge plugin
    (`knowledge.py check --graph mission --cache-only`), as the brain hook does. The hook does not
    see the writes of this script, so the script runs them itself.

    Return {"checks": {"brain": ok|failed, "general": ok|failed|not run}, "findings": [lines]}. Each
    finding names its path relative to the root. The knowledge plugin is found and run with the
    helpers of scripts/brain_read.py; when it cannot be, one SKIP line says the general check did not run."""
    root = Path(os.path.abspath(root))  # the general check runs from the folder of the knowledge plugin
    findings = []
    handle = read_lock(root, findings)
    try:
        return checks_of(root, findings)
    finally:
        if handle is not None:
            os.close(handle)


def read_lock(root, findings):
    """Take the shared lock of the graph for both checks, so a write of another save cannot run between
    them. The child `check` takes the shared lock too, and 2 shared locks do not block each other. A write
    that starts while the checks run (a queued writer) waits until both checks end. Never take the
    exclusive lock here: the child `check` would then wait for this process forever.

    Return the open handle, or None when the checks run with no lock."""
    if fcntl is None:
        return None
    try:
        handle = os.open(root, os.O_RDONLY)
    except OSError as error:
        findings.append("WARN: the checks ran with no read lock of the graph: %s" % (error.strerror or error))
        return None
    try:
        fcntl.flock(handle, fcntl.LOCK_SH)
    except OSError as error:
        os.close(handle)
        findings.append("WARN: the checks ran with no read lock of the graph: %s" % (error.strerror or error))
        return None
    return handle


def checks_of(root, findings) -> dict:
    graph = Graph(root)
    done = graph.run("check")
    findings += [line for line in graph.relative(done.stdout + done.stderr).splitlines() if line.startswith(FINDING)]
    checks = {"brain": "ok" if done.returncode == 0 else "failed"}
    module = bp.brain_read()
    reader = module.Reader(str(root))
    try:
        plugin = reader.find_plugin()
        command = reader.interpreter(plugin / KNOWLEDGE_SCRIPT) + ["--root", str(root), "check", "--graph", GRAPH,
                                                                   "--cache-only"]
    except module.Failure as failure:
        findings.append("SKIP: K-general (the general check did not run: %s)" % failure.why.rstrip("."))
        checks["general"] = "not run"
        return {"checks": checks, "findings": findings}
    try:
        done = subprocess.run(command, cwd=str(plugin), capture_output=True, text=True, timeout=CALL_TIMEOUT,
                              env=dict(os.environ, PWD=str(root)))
    except (subprocess.TimeoutExpired, OSError) as error:
        findings.append("SKIP: K-general (the general check did not run: %s)" % type(error).__name__)
        checks["general"] = "not run"
        return {"checks": checks, "findings": findings}
    findings += [line for line in graph.relative(done.stdout + done.stderr).splitlines() if line.startswith(FINDING)]
    checks["general"] = "ok" if done.returncode == 0 else "failed"
    return {"checks": checks, "findings": findings}


# ---------------------------------------------------------------- the queue, and the command line


def queue(mission_dir, proposals) -> int:
    """Add each new proposal to brain-proposals.json, through the one reader and writer of the queue.
    Return the count added."""
    mission_dir = Path(mission_dir)
    if bp.queue_path(mission_dir).is_file():
        doc = bp.read_queue(mission_dir).doc
    else:
        doc = {"schema_version": 1, "mission_id": mission_dir.name.lstrip("."), "proposals": []}
    known = {p["id"] for p in doc["proposals"]}
    added = [{k: v for k, v in p.items() if k != "page"} for p in proposals if p["id"] not in known]
    doc["proposals"].extend(added)
    bp.write_queue(mission_dir, doc)
    return len(added)


def has_graph(root) -> bool:
    """True when the registry of the project names the `mission` graph and its folder exists."""
    local = bp.local_graphs(bp.read_registry(root))
    return GRAPH in local and (Path(root) / local[GRAPH]).is_dir()


def save(mission_dir, root, automated: bool) -> dict:
    notes: list = []  # a WARN line for each DPO folder that gives no Dpo page
    try:
        proposals = plan_graph_writes(mission_dir, root, notes)
    except NoIdentity as error:
        # The identity is needed only for the mission pages: skip them, and leave the queue as it is.
        # An interactive save in a project with no mission graph names the setup first (M-6).
        file = Graph(root).relative(str(Path(os.path.abspath(error.file))))
        line = NOT_SET_UP if not automated and not has_graph(root) else NO_IDENTITY % (file, error)
        return {"mode": "automated" if automated else "interactive", "written": [], "queued": 0, "run": None,
                "line": line}
    if automated:
        added = queue(mission_dir, proposals)
        return {"mode": "automated", "written": [], "queued": added, "run": None,
                "line": "Mission graph: the run is automated, so no page was written; %d new pages wait in "
                        "brain-proposals.json." % added, "findings": notes}
    if not has_graph(root):
        return {"mode": "interactive", "written": [], "queued": 0, "run": None, "line": NOT_SET_UP, "findings": notes}
    counts: dict = {}
    written = apply(proposals, root, counts)
    run = counts["run"]
    result = {"mode": "interactive", "written": written, "queued": 0, "run": run, "made": counts["made"],
              "changed": counts["changed"], "reopened": counts["reopened"]}
    result.update(run_checks(root))
    result["findings"] = notes + result["findings"]
    if not written:
        result["line"] = "Mission graph: %s is saved already; no page changed." % run
        return result
    reopened = (" %d of them were accepted before and are draft again." % counts["reopened"]
                if counts["reopened"] else "")
    result["line"] = ("Mission graph: made %d draft pages and changed %d pages of %s.%s A person accepts the run "
                      "with `/mission-control:learn %s`." % (counts["made"], counts["changed"], run, reopened, run))
    return result


def build_parser():
    parser = argparse.ArgumentParser(prog="mission_to_graph.py", description=__doc__.split("\n\n")[0])
    parser.add_argument("--mission-dir", required=True, help="the folder .mission-NNN")
    parser.add_argument("--root", help="the git root of the project (default: the folder that holds the mission)")
    parser.add_argument("--automated", nargs="?", const="", default=None,
                        help="the mode of the run: only false writes pages; any other value adds them to the queue")
    return parser


def _error(root, file, rule, message) -> int:
    """Print one error line with the project root removed, because the agent relays it. Return 1."""
    print(Graph(root).relative("ERROR: %s:1 [%s] %s" % (file, rule, message)), file=sys.stderr)
    return 1


def main(argv) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)  # exits 2 on wrong arguments
    mission_dir = Path(args.mission_dir)
    if not mission_dir.is_dir():
        parser.error("--mission-dir is not a folder: %s" % args.mission_dir)
    root = Path(args.root) if args.root is not None else Path(os.path.abspath(mission_dir)).parent
    if not root.is_dir():
        parser.error("--root is not a folder: %s" % args.root)
    automated = (args.automated or "").strip().lower() != "false"
    try:
        result = save(mission_dir, root, automated)
    except MissionError as error:
        return _error(root, error.file, error.rule, error)
    except bp.QueueError as error:
        return _error(root, error.file or mission_dir, error.rule, error)
    except GraphError as error:
        return _error(root, mission_dir, "graph", error)
    except OSError as error:
        return _error(root, error.filename or mission_dir, "write", error.strerror or error)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    failed = "failed" in (result.get("checks") or {}).values()
    for line in result.get("findings") or []:
        if line.startswith("ERROR:"):
            print(line, file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    import caller_folder
    caller_folder.enter()
    sys.exit(main(sys.argv[1:]))
