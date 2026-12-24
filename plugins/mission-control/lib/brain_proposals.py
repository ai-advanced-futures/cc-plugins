# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6", "jsonschema>=4.17"]
# ///
"""Proposals for the brains of a project, from the outputs of a mission (ADR-068).

At the end of a mission, `build` reads the `outputs` of each DPO and writes
`.mission-NNN/brain-proposals.json`. Each proposal is `pending`. A person decides
each one later. This script writes to no brain: the owner of a brain writes it,
through its own `learn` skill.

usage: uv run --quiet --directory "<plugin root>" "<plugin root>/lib/brain_proposals.py" <operation> --mission-dir D [options]

Operations:
  build    --mission-dir D [--root R]
           Add a proposal for each new output. Keep each proposal the file holds.
           R is the git root of the project, whose .claude/knowledge.json is the
           registry of graphs. Pass it. The default is the folder that holds D.
  list     --mission-dir D [--root R]
           Print the proposals. `missing_evidence` names each evidence file that
           is gone. `owner` is the plugin that owns the graph (the `plugin:` of
           its manifest), or null when it is not known; `notes` says why. The
           marks are in the answer only, never in the file.
  decide   --mission-dir D --id ID --status accepted|rejected --by NAME
           Record the decision of a person on one pending proposal. Call it only
           after the learn call of the owner succeeds (ADR-068, decision 2).
  apply-mission --mission-dir D --root R --id ID --by NAME
           Save one pending proposal of the `mission` graph, then record it as
           accepted. A queue item holds no page fields, so the pages are planned
           again from the mission folder (lib/mission_to_graph.py); a proposal id
           is the same in each plan. The pages that the page links to (its
           Mission, its Run, its Dpo) are written with it. A failed save leaves
           the proposal `pending`. A proposal whose linked page a person rejected
           is refused (`needs-rejected`), and nothing is written. Each pending
           proposal whose page the save wrote is recorded `accepted` too, in the
           same write; the answer names them in `linked`.

/mission-control:learn --queue <mission dir> runs `list`, then `decide` or
`apply-mission` for each proposal that the person decides.

Each answer is one JSON object on stdout. Exit 0 ok. Exit 1 for a data error,
with `ERROR: <file>:1 [<rule>] <message>` on stderr. Exit 2 for wrong arguments.

docs/brain-mapping.md holds the table that picks the brain for each output.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import yaml  # noqa: E402
from jsonschema import Draft7Validator  # noqa: E402

if __name__ == "__main__":
    sys.dont_write_bytecode = True  # the imports write no cache file into the plugin folder

import descriptor_file  # noqa: E402
from atomic_write import atomic_write_json  # noqa: E402
from dpo_path_resolver import DPO_FOLDER_NAME_RE  # noqa: E402

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
SCHEMA_FILE = PLUGIN_ROOT / "schemas" / "brain-proposals.schema.yaml"
MAPPING_FILE = PLUGIN_ROOT / "docs" / "brain-mapping.md"
BRAIN_READ_FILE = PLUGIN_ROOT / "scripts" / "brain_read.py"
KNOWLEDGE_SCRIPT = "scripts/knowledge.py"
QUEUE_NAME = "brain-proposals.json"
REGISTRY = Path(".claude") / "knowledge.json"
MAPPING_COLUMNS = ["dpo_type", "brain", "type", "action"]
DEFAULT_ROW = "*"
NO_MISSION_GRAPH = ("the project has no mission graph, so %d proposals of the graph mission stay pending. "
                    "Run /mission-control:setup first")
DESCRIPTION_MAX = 300
TITLE_MAX = 120
HEAD_LINES = 200  # the lines of an output that the title search reads
# The schema's rule for an absolute path: POSIX, or a Windows drive and a separator.
ABSOLUTE = re.compile(r"^(/|[A-Za-z]:[\\/])")
# The names of the descriptor of a DPO folder, in the order they are read: the one name that
# dpo_descriptor.py materialize writes, then the old names of a mission made before it (ADR-071).
DESCRIPTOR_NAMES = descriptor_file.READ_ORDER

# What the scrub replaces in a title or a description. The evidence path is not scrubbed:
# it is absolute on purpose, and the queue stays in the mission folder.
SECRET_PATTERNS = [
    re.compile(r"sk-ant-[A-Za-z0-9_-]{20,}"),
    re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b"),
    re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}"),
    # The whole block of a private key, through its END line, or to the end of the text without one.
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----(?:.*?-----END [A-Z ]*PRIVATE KEY-----|.*\Z)", re.S),
    re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/=-]{8,}"),
]
# A quoted value, where a backslash escapes the next character (a JSON "ab\"cd" ends at the last quote).
QUOTED = r"\"(?:[^\"\\\n]|\\.)*\"|'(?:[^'\\\n]|\\.)*'"
SECRET_WORD = r"(?:api[_-]?key|access[_-]?key|secret|token|password|passwd|pwd)"
# A key word of the secret family, alone or inside a name joined with `_` (AWS_SECRET_ACCESS_KEY),
# then `=` or `:`. The secret is the quoted value, or else every character up to the next space.
ASSIGNMENT = re.compile(
    r"(?i)(?<![A-Za-z0-9])(" + SECRET_WORD + r"(?:_[A-Za-z0-9]+)*[ \t]*[:=])([ \t]*)(" + QUOTED + r"|\S+)"
    r"(?=([ \t]+\S)?)")
# A key word, then `is`: "the db password is X".
SECRET_IS = re.compile(r"(?i)(?<![A-Za-z0-9])(" + SECRET_WORD + r"[ \t]+is)([ \t]+)(" + QUOTED + r"|\S+)(?=([ \t]+\S)?)")
# A key in JSON, in double or single quotes: the secret word is the whole key or its last part
# (password, access_token, client_secret), never a key that only starts with it (token_count). The
# value ends at its closing quote or, unquoted, at `,`, `}`, `]` or a space: the bracket stays.
QUOTED_KEY = re.compile(
    r"(?i)([\"'])((?:[A-Za-z0-9]+[_-])*(?:api[_-]?key|access[_-]?key|private[_-]?key|secret|token|password|passwd|pwd))"
    r"\1([ \t]*:)([ \t]*)(" + QUOTED + r"|[^,}\]\s]+)(?=([ \t]+\S)?)")
# An HTTP header: `Authorization: Basic X`. The scheme word stays.
AUTHORIZATION = re.compile(r"(?i)(\bauthorization[ \t]*[:=][ \t]*(?:basic|bearer|digest|token))([ \t]+)(\S+)"
                           r"(?=([ \t]+\S)?)")
# The password of a URL: scheme://user:password@host.
URL_PASSWORD = re.compile(r"(://[^/\s:@]+:)[^/\s@]+@")


def _keep_prose(key: str, space: str, value: str, more) -> str:
    """Keep a sentence such as "The token: field must stay": an unquoted ordinary word (letters only, or
    under 4 characters) after a space, then more prose. Anything else after the key word is a secret."""
    word = value.rstrip(".,;:!?)")
    ordinary = value[:1] not in "\"'" and (word.isalpha() or len(word) < 4)
    if space and more and ordinary:
        return key + space + value
    return key + space + "[secret]"


def _assignment(match) -> str:
    return _keep_prose(*match.groups())


def _quoted_key(match) -> str:
    quote, name, colon, space, value, more = match.groups()
    return _keep_prose(quote + name + quote + colon, space, value, more)


def _secret_is(match) -> str:
    """"The password is stored here" stays: an ordinary word after `is` is prose, at the end of the text too."""
    key, space, value, _more = match.groups()
    return _keep_prose(key, space, value, True)


def _authorization(match) -> str:
    """A credential has no prose shape: a word of lower-case letters, then more text, is prose."""
    key, space, value, more = match.groups()
    if more and value.isalpha() and value.islower():
        return match.group(0)
    return key + space + "[secret]"


PATH_PATTERNS = [
    re.compile(r"(?:/Users|/home)/[^\s/]+(?:/\S*)?"),
    re.compile(r"\b[A-Za-z]:[\\/]Users[\\/]\S+"),
    re.compile(r"(?<![\w/])~/\S*"),
]
EMAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")


class QueueError(Exception):
    """A data error. `rule` is one word for the kind; the message is for the person."""

    def __init__(self, message, rule="queue", file=None):
        Exception.__init__(self, message)
        self.rule = rule
        self.file = file


@dataclass
class Queue:
    """The queue as stored (`doc`), and the evidence files that are gone, by proposal id."""

    doc: dict
    missing: dict = field(default_factory=dict)


# ---------------------------------------------------------------- the mapping table


def load_mapping(path=MAPPING_FILE) -> dict:
    """The table of docs/brain-mapping.md: {dpo_type: {brain, type, action}}.
    The table names each type. A type it does not name makes no proposal."""
    path = Path(path)
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as error:
        raise QueueError("cannot read the mapping table: %s" % error, "mapping", path)
    block = re.search(r"<!-- brain-mapping:start -->\n(.*?)<!-- brain-mapping:end -->", text, re.S)
    if not block:
        raise QueueError("the mapping table has no start and end markers", "mapping", path)
    lines = [line.strip() for line in block.group(1).splitlines() if line.strip()]
    cells = [[c.strip() for c in line.strip("|").split("|")] for line in lines]
    if len(cells) < 3 or cells[0] != MAPPING_COLUMNS:
        raise QueueError("the mapping table must have the columns %s" % " | ".join(MAPPING_COLUMNS),
                         "mapping", path)
    rows = {}
    for row in cells[2:]:
        if len(row) != len(MAPPING_COLUMNS) or not all(row):
            raise QueueError("a row of the mapping table has an empty or missing cell: %s" % row, "mapping", path)
        if row[0] in rows:
            raise QueueError("the mapping table names %s twice" % row[0], "mapping", path)
        rows[row[0]] = dict(zip(MAPPING_COLUMNS[1:], row[1:]))
    if DEFAULT_ROW in rows:
        raise QueueError("the mapping table has a default row %s: name each type instead" % DEFAULT_ROW,
                         "mapping", path)
    return rows


# ---------------------------------------------------------------- the registry and the manifests


def read_registry(root) -> dict:
    """The registry <root>/.claude/knowledge.json. A project with no registry has no graphs."""
    path = Path(root) / REGISTRY
    if not path.is_file():
        return {"graphs": {}}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise QueueError("cannot read the registry: %s" % error, "registry", path)
    if not isinstance(data, dict) or not isinstance(data.get("graphs"), dict):
        raise QueueError("the registry has no graphs object", "registry", path)
    return data


def brain_read():
    """scripts/brain_read.py, loaded from its file. It finds the knowledge plugin
    (`Reader.find_plugin`, with its probe) and picks the python that runs its scripts
    (`Reader.interpreter`). This module uses both, so the two scripts find the plugin the same
    way. Loaded by path, so it works from any folder and under `uv run`."""
    global _BRAIN_READ
    if _BRAIN_READ is None:
        spec = importlib.util.spec_from_file_location("mission_control_brain_read", BRAIN_READ_FILE)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        _BRAIN_READ = module
    return _BRAIN_READ


_BRAIN_READ = None


def local_graphs(registry: dict) -> dict:
    """{graph name: path in the project} for the local graphs of the registry."""
    found = {}
    graphs = registry.get("graphs") if isinstance(registry, dict) else None
    for name, spec in (graphs or {}).items():
        if not isinstance(spec, dict) or "repo" in spec or not isinstance(spec.get("path"), str):
            continue
        rel = spec["path"].strip()
        if rel and not ABSOLUTE.match(rel) and ".." not in Path(rel).parts:
            found[name] = rel
    return found


def graph_folders(root: str, registry: dict) -> dict:
    """{graph name: absolute folder} for the local graphs of the registry."""
    return {name: os.path.normpath(os.path.join(root, rel)) for name, rel in local_graphs(registry).items()}


def front_matter_value(folder: Path, key: str):
    """The value of `key` (`brain`, `plugin`) in the front matter of <folder>/manifest.md, or None.
    Used only when the knowledge plugin cannot be run."""
    try:
        text = (folder / "manifest.md").read_text(encoding="utf-8")
    except OSError:
        return None
    match = re.match(r"---\n(.*?)\n---\n", text, re.S)
    if not match:
        return None
    try:
        data = yaml.safe_load(match.group(1))
    except yaml.YAMLError:
        return None
    value = data.get(key) if isinstance(data, dict) else None
    return value if isinstance(value, str) else None


def owner_brains(root: str, names: list) -> list:
    """The answer of `knowledge.py --root R show --cache-only <graph>:/manifest.md ...`, the owner
    command that prints the front matter of each manifest. Raise the Failure of brain_read.py
    when the plugin cannot be found or run. `--cache-only`: a remote graph is never cloned here."""
    module = brain_read()
    reader = module.Reader(root)
    plugin = reader.find_plugin()
    root = os.path.abspath(root)
    command = reader.interpreter(plugin / KNOWLEDGE_SCRIPT) + ["--root", root, "show", "--cache-only"]
    command += ["%s:/manifest.md" % name for name in names]
    timeout = reader.left(module.CALL_TIMEOUT)
    try:
        done = subprocess.run(command, cwd=str(plugin), capture_output=True, text=True, timeout=timeout,
                              env=dict(os.environ, PWD=root))
    except subprocess.TimeoutExpired:
        raise module.Failure("failed", "knowledge.py show did not answer in time")
    except OSError as error:
        raise module.Failure("failed", "knowledge.py cannot be run: %s" % error)
    if done.returncode != 0:
        raise module.Failure("failed", "knowledge.py show failed: %s" % module.first_line(done.stderr or done.stdout))
    try:
        answer = json.loads(done.stdout)
    except ValueError:
        raise module.Failure("failed", "knowledge.py show printed no JSON")
    if not isinstance(answer, list):
        raise module.Failure("failed", "knowledge.py show printed no list")
    return answer


def manifest_value_of_each_graph(root: str, registry: dict, notes: list, key: str, what: str) -> dict:
    """{graph name: value} of the field `key` of the manifest of each graph of the registry, in
    registry order. `what` names the value in a note: `brain`, or `owner` for `plugin`.

    The owner command gives the value. When the knowledge plugin cannot be found or run, the
    value of each local graph comes from the front matter of its manifest, and one note says so.
    A graph whose value is not known, such as a remote graph with no local copy, is named in a note."""
    graphs = registry.get("graphs") if isinstance(registry, dict) else None
    names = [name for name, spec in (graphs or {}).items() if isinstance(spec, dict)]
    if not names:
        return {}
    values = {}
    try:
        answered = set()
        for item in owner_brains(root, names):
            front = item.get("frontmatter") if isinstance(item, dict) else None
            value = front.get(key) if isinstance(front, dict) else None
            graph = item.get("graph") if isinstance(item, dict) else None
            if graph not in names:
                notes.append("the knowledge plugin gave an answer with no graph name of the registry, so it "
                             "was not used")
                continue
            answered.add(graph)
            if isinstance(value, str) and value:
                values[graph] = value
            elif isinstance(front, dict):
                notes.append("the manifest of the graph %s has no %s, so its %s is not known"
                             % (item.get("graph"), key, what))
            elif isinstance(item, dict):
                notes.append("the graph %s has no manifest that the knowledge plugin can read (%s), so its %s "
                             "is not known" % (item.get("graph"), item.get("state"), what))
        for name in names:
            if name not in answered:
                notes.append("the knowledge plugin gave no answer for the graph %s, so its %s is not known"
                             % (name, what))
        return values
    except brain_read().Failure as failure:
        notes.append("the knowledge plugin cannot give the %s of each graph (%s), so it was read from the "
                     "front matter of each manifest.md" % (what, failure.why.rstrip(".")))
    local = local_graphs(registry)
    for name in names:
        value = front_matter_value(Path(root) / local[name], key) if name in local else None
        if value:
            values[name] = value
        elif name not in local:
            notes.append("the graph %s is remote, so its %s is not known" % (name, what))
        elif key != "brain":
            notes.append("the manifest of the graph %s has no %s, so its %s is not known" % (name, key, what))
    return values


def brain_of_each_graph(root: str, registry: dict, notes: list) -> dict:
    """{graph name: brain} for the graphs of the registry, in registry order."""
    return manifest_value_of_each_graph(root, registry, notes, "brain", "brain")


def owner_of_each_graph(root: str, registry: dict, notes: list) -> dict:
    """{graph name: plugin} for the graphs of the registry: the `plugin:` of the manifest names
    the plugin that owns the graph, whose `learn` skill writes it (ADR-068, decision 3)."""
    return manifest_value_of_each_graph(root, registry, notes, "plugin", "owner")


def graphs_by_brain(root: str, registry: dict, notes: list) -> dict:
    """{brain: graph name}, the first graph in registry order for each brain."""
    found = {}
    for name, brain in brain_of_each_graph(root, registry, notes).items():
        found.setdefault(brain, name)
    return found


def owning_graph(evidence: str, folders: dict):
    """The name of the graph whose folder holds the file, or None. Both the path as written and
    the path with links resolved are compared."""
    for path in {os.path.normpath(evidence), os.path.realpath(evidence)}:
        for name, folder in folders.items():
            for base in {folder, os.path.realpath(folder)}:
                if path.startswith(base.rstrip(os.sep) + os.sep):
                    return name
    return None


# ---------------------------------------------------------------- text of a proposal


def scrub(text: str) -> str:
    """Replace secrets with [secret], home paths with [path], and email addresses with [email]."""
    text = AUTHORIZATION.sub(_authorization, text)
    for pattern in SECRET_PATTERNS:
        text = pattern.sub("[secret]", text)
    text = URL_PASSWORD.sub(r"\1[secret]@", text)
    text = QUOTED_KEY.sub(_quoted_key, text)
    text = ASSIGNMENT.sub(_assignment, text)
    text = SECRET_IS.sub(_secret_is, text)
    for pattern in PATH_PATTERNS:
        text = pattern.sub("[path]", text)
    return EMAIL.sub("[email]", text)


def one_line(text: str, limit: int) -> str:
    """Scrub, join to one line, and cut at a word to at most `limit` characters."""
    text = re.sub(r"\s+", " ", scrub(str(text))).strip()
    if len(text) <= limit:
        return text
    cut = text[:limit - 3].rsplit(" ", 1)[0].rstrip(" ,;:")
    return cut + "..."


def title_of(path: Path) -> str:
    """The first heading of a markdown file, or the front matter `title`, or the file name."""
    lines = []
    try:
        with path.open(encoding="utf-8", errors="replace") as handle:
            for _ in range(HEAD_LINES):
                line = handle.readline()
                if not line:
                    break
                lines.append(line.rstrip("\n"))
    except OSError:
        lines = []
    start = 0
    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() == "---":
                match = next((re.match(r"title:\s*['\"]?(.+?)['\"]?\s*$", x) for x in lines[1:i]
                              if x.startswith("title:")), None)
                if match:
                    return one_line(match.group(1), TITLE_MAX)
                start = i + 1
                break
    for line in lines[start:]:
        match = re.match(r"#{1,6}\s+(.+)", line)
        if match:
            text = one_line(match.group(1).strip("# "), TITLE_MAX)
            if text:
                return text
    return one_line(re.sub(r"[-_]+", " ", path.stem), TITLE_MAX) or path.name


def proposal_id(root: str, graph: str, page_type: str, source_dpo: int, evidence: str) -> str:
    """A stable id: a hash of the graph, the type, the DPO number and the output path. The path
    is relative to the project root when the output is inside it, else absolute. Two clones with the
    same layout give the same id when each lists its own outputs."""
    key = evidence
    if evidence == root or evidence.startswith(root.rstrip("/\\") + os.sep):
        key = Path(os.path.relpath(evidence, root)).as_posix()
    digest = hashlib.sha256("\n".join([graph, page_type, str(source_dpo), key]).encode("utf-8"))
    return "p-" + digest.hexdigest()[:12]


# ---------------------------------------------------------------- build


def _dpo_folders(mission_dir: Path):
    """(N, folder) for each dpo-N folder of the mission, in order of N."""
    found = []
    for entry in sorted(mission_dir.iterdir()) if mission_dir.is_dir() else []:
        match = DPO_FOLDER_NAME_RE.match(entry.name)
        if entry.is_dir() and match and int(match.group(1)) >= 1:
            found.append((int(match.group(1)), entry))
    return sorted(found, key=lambda pair: pair[0])


def read_descriptor(folder: Path, loader=yaml.SafeLoader):
    """(file, data, problem) for the descriptor of a DPO folder: the first file of DESCRIPTOR_NAMES that
    exists. `problem` is None when the file is read; else it says, in plain words, why there is no data."""
    path = descriptor_file.existing_file(folder)
    if path is None:
        return None, None, "it has no descriptor file (%s)" % descriptor_file.descriptor_path(folder)
    try:
        text = path.read_text(encoding="utf-8")
        data = json.loads(text) if path.suffix == ".json" else yaml.load(text, Loader=loader)
    except (OSError, ValueError, yaml.YAMLError):
        return path, None, "its %s cannot be read" % path.name
    if not isinstance(data, dict):
        return path, None, "its %s is not a mapping" % path.name
    return path, data, None


def _absolute(raw: str, root: str):
    """The absolute form of an output path, or None for a `~` path."""
    if raw.startswith("~"):
        return None
    if ABSOLUTE.match(raw):
        return os.path.normpath(raw) if raw.startswith("/") else raw
    return os.path.normpath(os.path.join(root, raw))


def build_proposals(mission_dir, registry: dict, *, root=None, skipped=None, mapping=None) -> list:
    """The proposals for the outputs of each DPO of the mission, each `pending`.

    `registry` is the object of .claude/knowledge.json. `root` is the project root, by default
    the folder that holds the mission. A note for each output that makes no proposal is added
    to `skipped` when it is a list. This function reads; it writes nothing."""
    mission_dir = Path(mission_dir)
    root = os.path.abspath(str(root if root is not None else mission_dir.parent))
    mapping = mapping if mapping is not None else load_mapping()
    notes = skipped if skipped is not None else []
    brains = graphs_by_brain(root, registry, notes)
    folders = graph_folders(root, registry)
    unplaced = {}  # brain -> the count of outputs with no graph for it
    proposals, seen = [], set()
    for number, folder in _dpo_folders(mission_dir):
        _file, descriptor, problem = read_descriptor(folder)
        if problem:
            notes.append("DPO %d: %s, so its outputs are not known" % (number, problem))
            continue
        outputs = descriptor.get("outputs") or []
        if not isinstance(outputs, list):
            notes.append("DPO %d: its outputs field is not a list" % number)
            continue
        row = mapping.get(descriptor.get("dpo_type"))
        if row is None:
            if outputs:
                notes.append("DPO %d: the type %s is not in the mapping table, so its %d output(s) got no "
                             "proposal" % (number, descriptor.get("dpo_type") or "(none)", len(outputs)))
            continue
        outcome = descriptor.get("outcome")
        for raw in outputs:
            if not isinstance(raw, str) or not raw.strip():
                notes.append("DPO %d: an output path is empty" % number)
                continue
            evidence = _absolute(raw.strip(), root)
            if evidence is None:
                notes.append("DPO %d: %s starts with ~, so its place is not known" % (number, raw))
                continue
            if not evidence.lower().endswith(".md"):
                notes.append("DPO %d: %s is not a markdown file" % (number, raw))
                continue
            if not os.path.isfile(evidence):
                notes.append("DPO %d: %s does not exist" % (number, raw))
                continue
            owner = owning_graph(evidence, folders)
            if owner is not None:
                notes.append("DPO %d: %s is a page of the graph %s already; its owner saved it" % (number, raw, owner))
                continue
            graph = brains.get(row["brain"])
            if graph is None:
                unplaced[row["brain"]] = unplaced.get(row["brain"], 0) + 1
                continue
            pid = proposal_id(root, graph, row["type"], number, evidence)
            if pid in seen:
                continue
            seen.add(pid)
            text = one_line(outcome, DESCRIPTION_MAX) if isinstance(outcome, str) else ""
            proposals.append({
                "id": pid,
                "graph": graph,
                "action": row["action"],
                "type": row["type"],
                "title": title_of(Path(evidence)),
                "description": text or "An output of DPO %d." % number,
                "source_dpo": number,
                "evidence": [evidence],
                "status": "pending",
                "decided_by": None,
            })
    for brain, count in unplaced.items():
        notes.append("no graph of the project has brain: %s in its manifest, so %d output(s) got no proposal"
                     % (brain, count))
    return proposals


# ---------------------------------------------------------------- read and write the queue


def _validator():
    return Draft7Validator(yaml.safe_load(SCHEMA_FILE.read_text(encoding="utf-8")))


def check(doc, file=None):
    """Raise QueueError when `doc` breaks the schema or repeats an id."""
    errors = sorted(_validator().iter_errors(doc), key=lambda e: list(e.absolute_path))
    if errors:
        where = "/".join(str(p) for p in errors[0].absolute_path) or "the file"
        raise QueueError("the queue breaks its schema at %s: %s" % (where, errors[0].message), "schema", file)
    ids = set()
    for proposal in doc["proposals"]:
        if proposal["id"] in ids:
            raise QueueError("the id %s is in the queue more than once" % proposal["id"], "duplicate-id", file)
        ids.add(proposal["id"])


def queue_path(mission_dir) -> Path:
    return Path(mission_dir) / QUEUE_NAME


def read_queue(mission_dir) -> Queue:
    """The one function that reads the queue file. `list` and `decide` use it.

    It refuses a file that breaks the schema or repeats an id. It marks each proposal whose
    evidence file is gone in `Queue.missing`; the stored file does not change."""
    path = queue_path(mission_dir)
    if not path.is_file():
        raise QueueError("the mission has no queue: its end step wrote no brain-proposals.json, so there is "
                         "nothing to decide. Check the mission folder name", "no-queue", path)
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise QueueError("cannot read the queue: %s" % error, "read", path)
    check(doc, path)
    missing = {}
    for proposal in doc["proposals"]:
        gone = [e for e in proposal["evidence"] if not os.path.isfile(e)]
        if gone:
            missing[proposal["id"]] = gone
    return Queue(doc=doc, missing=missing)


def write_queue(mission_dir, doc) -> Path:
    """Check `doc`, then write it through a temp file and a rename. A failed check or a crash
    leaves the old file whole."""
    path = queue_path(mission_dir)
    check(doc, path)
    atomic_write_json(path, copy.deepcopy(doc))
    return path


def build_queue(mission_dir, registry, *, root=None) -> dict:
    """Write the queue: each proposal the file holds, as it is, then each new one."""
    mission_dir = Path(mission_dir)
    skipped = []
    fresh = build_proposals(mission_dir, registry, root=root, skipped=skipped)
    if queue_path(mission_dir).is_file():
        doc = read_queue(mission_dir).doc
    else:
        doc = {"schema_version": 1, "mission_id": mission_dir.name.lstrip("."), "proposals": []}
    known = {p["id"] for p in doc["proposals"]}
    added = [p for p in fresh if p["id"] not in known]
    doc["proposals"].extend(added)
    path = write_queue(mission_dir, doc)
    return {"file": str(path), "mission_id": doc["mission_id"], "total": len(doc["proposals"]),
            "added": len(added), "skipped": skipped}


def decide(mission_dir, pid: str, status: str, by: str) -> dict:
    """Record the decision on one pending proposal. Return the proposal as written."""
    return decide_all(mission_dir, [pid], status, by)[0]


def decide_all(mission_dir, pids: list, status: str, by: str) -> list:
    """Record one decision on each pending proposal of `pids`, in one write. Return them as written."""
    if status not in ("accepted", "rejected"):
        raise ValueError("status is accepted or rejected")
    if not isinstance(by, str) or not by.strip():
        raise ValueError("the name of the person who decided is empty")
    doc = read_queue(mission_dir).doc
    path = queue_path(mission_dir)
    found = []
    for pid in pids:
        match = [p for p in doc["proposals"] if p["id"] == pid]
        if not match:
            raise QueueError("no proposal has the id %s" % pid, "unknown-id", path)
        proposal = match[0]
        if proposal["status"] != "pending":
            raise QueueError("the proposal %s is %s already, by %s"
                             % (pid, proposal["status"], proposal["decided_by"]), "not-pending", path)
        proposal["status"] = status
        proposal["decided_by"] = by.strip()
        found.append(proposal)
    write_queue(mission_dir, doc)
    return found


def needed_pages(plan: list, chosen: dict) -> list:
    """The plan items to write for `chosen`: the page, and each page it links to, so that each link
    names a page that exists. A Mission links to nothing; each other page links to the Run, and the
    Run links to the Mission; a page of one DPO links to its Dpo page."""
    wanted = [chosen]
    if chosen["type"] != "Mission":
        wanted += [p for p in plan if p["type"] in ("Mission", "Run")]
    dpo = chosen["page"]["refs"].get("dpo")
    if dpo is not None and chosen["type"] != "Dpo":
        wanted += [p for p in plan if p["type"] == "Dpo" and p["page"]["fields"].get("dpo_index") == dpo]
    seen, out = set(), []
    for item in wanted:
        if item["id"] not in seen:
            seen.add(item["id"])
            out.append(item)
    return out


def apply_mission(mission_dir, root, pid: str, by: str) -> dict:
    """Save one pending proposal of the `mission` graph through lib/mission_to_graph.py, then record it as
    accepted. Raise QueueError, with the proposal still pending, when the save cannot run or fails."""
    import mission_to_graph  # here, not at the top: mission_to_graph imports this module

    path = queue_path(mission_dir)
    queue = read_queue(mission_dir)
    match = [p for p in queue.doc["proposals"] if p["id"] == pid]
    if not match:
        raise QueueError("no proposal has the id %s" % pid, "unknown-id", path)
    proposal = match[0]
    if proposal["graph"] != mission_to_graph.GRAPH:
        raise QueueError("the proposal %s is for the graph %s: the learn skill of its owner saves it"
                         % (pid, proposal["graph"]), "not-mission", path)
    if proposal["status"] != "pending":
        raise QueueError("the proposal %s is %s already, by %s"
                         % (pid, proposal["status"], proposal["decided_by"]), "not-pending", path)
    if not mission_to_graph.has_graph(root):
        raise QueueError("the project has no mission graph. Run /mission-control:setup first", "no-graph", path)
    stored = {p["id"]: p for p in queue.doc["proposals"]}
    try:
        plan = mission_to_graph.plan_graph_writes(mission_dir, root)
        chosen = [p for p in plan if p["id"] == pid]
        if not chosen:
            raise QueueError("the mission folder no longer plans the proposal %s, so its page is not known"
                             % pid, "not-planned", path)
        needed = needed_pages(plan, chosen[0])
        # A No to a page that this page links to stands: nothing is written (ADR-068, decision 7).
        refused = [stored[p["id"]] for p in needed if stored.get(p["id"], {}).get("status") == "rejected"]
        if refused:
            raise QueueError("the proposal %s links to a page that a person rejected: %s" % (pid, "; ".join(
                "%s %s (%s)" % (r["type"], r["id"], r["title"]) for r in refused)), "needs-rejected", path)
        written = mission_to_graph.apply(needed, root)
    except mission_to_graph.MissionError as error:
        raise QueueError(str(error), error.rule, error.file)
    except mission_to_graph.GraphError as error:
        raise QueueError(str(error), "graph", path)
    except mission_to_graph.bp.QueueError as error:  # the same class under the module name of an import
        raise QueueError(str(error), error.rule, error.file)
    # The queue matches the graph: the chosen proposal and each pending one whose page this save wrote are
    # recorded accepted, by the same person, in one write.
    linked = [p["id"] for p in needed if p["id"] != pid and stored.get(p["id"], {}).get("status") == "pending"]
    recorded = decide_all(mission_dir, [pid] + linked, "accepted", by)
    return {"written": written, "proposal": recorded[0], "linked": linked}


def listing(mission_dir, root=None) -> dict:
    """The proposals, each with `missing_evidence` and `owner`: the plugin that owns its graph, or
    None when it is not known. `root` is the project root, by default the folder that holds the
    mission. Both marks are in the answer only, never in the file."""
    queue = read_queue(mission_dir)
    root = os.path.abspath(str(root if root is not None else Path(mission_dir).parent))
    notes = []
    try:
        owners = owner_of_each_graph(root, read_registry(root), notes)
    except QueueError as error:  # a broken registry hides the owners, not the queue
        owners = {}
        notes.append("the owner of each graph is not known: %s" % error)
    proposals = [dict(p, missing_evidence=queue.missing.get(p["id"], []), owner=owners.get(p["graph"]))
                 for p in queue.doc["proposals"]]
    waiting = [p for p in proposals if p["graph"] == "mission" and p["status"] == "pending"]
    if waiting:
        import mission_to_graph  # here, not at the top: mission_to_graph imports this module
        try:
            ready = mission_to_graph.has_graph(root)
        except QueueError:  # a broken registry: the note above names it
            ready = False
        if not ready:
            notes.append(NO_MISSION_GRAPH % len(waiting))
    return {"mission_id": queue.doc["mission_id"], "proposals": proposals, "notes": notes}


# ---------------------------------------------------------------- the command line


def build_parser():
    parser = argparse.ArgumentParser(prog="brain_proposals.py", description=__doc__.split("\n\n")[0])
    parser.add_argument("operation", choices=["build", "list", "decide", "apply-mission"])
    parser.add_argument("--mission-dir", required=True, help="the folder .mission-NNN")
    parser.add_argument("--root", help="build, list, apply-mission: the git root of the project (default: the "
                        "folder that holds the mission)")
    parser.add_argument("--id", help="decide, apply-mission: the id of the proposal")
    parser.add_argument("--status", choices=["accepted", "rejected"], help="decide: the decision")
    parser.add_argument("--by", help="decide, apply-mission: who decided")
    return parser


def check_arguments(parser, args):
    if not Path(args.mission_dir).is_dir():
        parser.error("--mission-dir is not a folder: %s" % args.mission_dir)
    allowed = {"build": ("--root",), "list": ("--root",), "decide": ("--id", "--status", "--by"),
               "apply-mission": ("--root", "--id", "--by")}[args.operation]
    for flag, value in (("--root", args.root), ("--id", args.id), ("--status", args.status), ("--by", args.by)):
        if value is not None and flag not in allowed:
            parser.error("%s is not for %s" % (flag, args.operation))
    if args.root is not None and not Path(args.root).is_dir():
        parser.error("--root is not a folder: %s" % args.root)
    if args.operation == "apply-mission" and (not args.id or args.by is None):
        parser.error("apply-mission needs --id and --by")
    if args.operation == "decide" and (not args.id or args.status is None or args.by is None):
        parser.error("decide needs --id, --status and --by")
    if args.operation in ("decide", "apply-mission"):
        if not args.by.strip():
            parser.error("--by is empty: name the person who decided")


def main(argv) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)  # exits 2 on wrong arguments
    check_arguments(parser, args)
    try:
        if args.operation == "build":
            root = args.root if args.root is not None else os.path.dirname(os.path.abspath(args.mission_dir))
            result = build_queue(args.mission_dir, read_registry(root), root=root)
        elif args.operation == "list":
            root = args.root if args.root is not None else os.path.dirname(os.path.abspath(args.mission_dir))
            result = listing(args.mission_dir, root=root)
        elif args.operation == "apply-mission":
            root = args.root if args.root is not None else os.path.dirname(os.path.abspath(args.mission_dir))
            result = apply_mission(args.mission_dir, root, args.id, args.by)
        else:
            result = decide(args.mission_dir, args.id, args.status, args.by)
    except QueueError as error:
        print("ERROR: %s:1 [%s] %s" % (error.file or args.mission_dir, error.rule, error), file=sys.stderr)
        return 1
    except OSError as error:
        print("ERROR: %s:1 [write] %s" % (error.filename or args.mission_dir, error.strerror or error),
              file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    import caller_folder
    caller_folder.enter()
    sys.exit(main(sys.argv[1:]))
