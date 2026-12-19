"""Check a private set of real questions on the local graphs of a repository.

The set stays in its own repository. This module holds no set name and no number
of a set: it reads both from the set file. It starts no model and writes no file.
"""
from __future__ import annotations

from collections import Counter
import io
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import tarfile

from build_datasets import SHAPES

SET_FILE = "set.json"
REGISTRY = ".claude/knowledge.json"
EXPORT_RULES = "release/export.conf"
MAIN = "origin/main"
PARTS = {"development": "d", "final": "f"}
MINIMUMS = ("questions", "per_graph", "cross_graph")
QUESTION_FIELDS = ("id", "shape", "question", "key", "context", "reference_answer", "forbidden_claims", "part", "graph")


def git(repo, *args):
    """Run 1 git command in `repo`. Return its exit code and its raw output."""
    done = subprocess.run(["git", "--literal-pathspecs", "-C", str(repo), *args], capture_output=True, timeout=120)
    return done.returncode, done.stdout


def top_folder(folder):
    """The real path of the top folder of the repository that holds `folder`."""
    code, out = git(folder, "rev-parse", "--show-toplevel")
    if code:
        raise ValueError(f"not in a git repository: {folder}")
    return Path(out.decode().strip()).resolve()


def local_graphs(repo, commit):
    """Return {name: folder} for each local graph of the registry at `commit`."""
    code, out = git(repo, "show", f"{commit}:{REGISTRY}")
    if code:
        raise ValueError(f"no {REGISTRY} at the graph commit")
    graphs = json.loads(out)["graphs"]
    result = {}
    for name, entry in graphs.items():
        if entry.get("repo") is not None:
            continue
        path = PurePosixPath(entry["path"])
        if path.is_absolute() or ".." in path.parts or not path.parts:
            raise ValueError(f"the path of the graph {name} is not a folder of the repository")
        result[name] = path.as_posix()
    return result


def graph_files(repo, commit, folder):
    """The paths of the files of 1 graph folder at `commit`. An absent folder gives an empty set."""
    code, out = git(repo, "ls-tree", "-r", "-z", "--name-only", "--full-tree", commit, "--", folder)
    if code:
        raise ValueError(f"cannot read {folder} at the graph commit")
    return {name.decode() for name in out.split(b"\0") if name}


def graph_archive(repo, commit):
    """The registry and each local graph at `commit`, and no other file, as a tar archive."""
    graphs = local_graphs(repo, commit)
    for name, folder in graphs.items():
        if not graph_files(repo, commit, folder):
            raise ValueError(f"the folder of the graph {name} is not in the graph commit")
    code, out = git(repo, "-c", "core.autocrlf=false", "archive", "--format=tar", commit, "--",
                    REGISTRY, *graphs.values())
    if code:
        raise ValueError(f"git archive failed with exit code {code}")
    return out


def unpack(archive, target):
    """Write the archive into `target`. The data filter refuses a link that leaves the folder."""
    target.mkdir(parents=True)
    try:
        with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
            tar.extractall(target, filter="data")
    except tarfile.TarError as error:
        raise ValueError(f"cannot unpack the graphs: {error}") from error


def set_path(set_dir, repo):
    """The path of the set folder in the repository, or None when it is in another place."""
    set_dir, repo = Path(set_dir).resolve(), Path(repo).resolve()
    return set_dir.relative_to(repo).as_posix() if set_dir.is_relative_to(repo) else None


def require_frozen(set_dir, repo):
    """A frozen set is on the main branch, with the same bytes (ADR-0014)."""
    path = set_path(set_dir, repo)
    code, out = git(repo, "show", f"{MAIN}:{path}/{SET_FILE}") if path else (1, b"")
    if code or out != (Path(set_dir) / SET_FILE).read_bytes():
        raise ValueError(f"the final part needs a frozen set: {SET_FILE} is not the same as on {MAIN}")


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _inside(path, folder):
    return path == folder or path.startswith(folder + "/")


def _question_faults(question, label, prefix, graphs, page):
    """Yield each fault of 1 question. `page(graph, path)` gives the text of a page or None."""
    missing = [field for field in QUESTION_FIELDS if not question.get(field)]
    if missing:
        yield f"{label}: missing field: {', '.join(missing)}"
        return
    if question["part"] not in PARTS:
        yield f"{label}: the part is not development or final"
    elif not re.fullmatch(rf"{re.escape(prefix)}-{PARTS[question['part']]}\d{{3}}", str(question["id"])):
        yield f"{label}: the ID does not have the form of its part"
    if question["shape"] not in SHAPES:
        yield f"{label}: unknown question shape"
    if question["graph"] not in graphs:
        yield f"{label}: the graph is not a local graph of the registry: {question['graph']}"
    if not _text(question["question"]) or not _text(question["reference_answer"]):
        yield f"{label}: the question or the reference answer is not a text"
    claims = question["forbidden_claims"]
    if not isinstance(claims, list) or not all(_text(claim) for claim in claims):
        yield f"{label}: a forbidden claim is not a text"
    for group, high in (("key", 4 if question["shape"] == "multi-page" else 3), ("context", 4)):
        facts = question[group]
        if (not isinstance(facts, list) or not 2 <= len(facts) <= high
                or not all(isinstance(fact, dict) for fact in facts)):
            yield f"{label}: wrong {group} fact count"
            continue
        if len({fact.get("id") for fact in facts}) != len(facts) or not all(_text(fact.get("id")) for fact in facts):
            yield f"{label}: missing or duplicate {group} fact ID"
        for fact in facts:
            if not _text(fact.get("text")) or not fact.get("evidence") or not isinstance(fact["evidence"], list):
                yield f"{label}: a {group} fact has no text or no evidence"
                continue
            for evidence in fact["evidence"]:
                node, quote = (evidence.get("node"), evidence.get("quote")) if isinstance(evidence, dict) else (None, None)
                graph, _, path = str(node).partition(":/")
                if graph not in graphs:
                    yield f"{label}: the evidence is not in a local graph of the registry: {node}"
                    continue
                text = page(graph, path)
                if text is None:
                    yield f"{label}: no such page at the graph commit: {node}"
                elif not _text(quote) or quote not in text:
                    yield f"{label}: the quote is not in {node} at the graph commit: {quote}"


def fact_graphs(facts):
    return [evidence["node"].partition(":/")[0] for fact in facts for evidence in fact["evidence"]]


def _count_faults(questions, minimums, graphs):
    for part in PARTS:
        wanted = minimums.get(part) if isinstance(minimums, dict) else None
        if not isinstance(wanted, dict) or any(type(wanted.get(key)) is not int or wanted[key] < 0 for key in MINIMUMS):
            yield f"minimums: the {part} part needs {', '.join(MINIMUMS)}"
            continue
        group = [question for question in questions if question["part"] == part]
        if len(group) != wanted["questions"]:
            yield f"the {part} part has {len(group)} questions, not {wanted['questions']}"
        counts = Counter(question["graph"] for question in group)
        for name in graphs:
            if counts[name] < wanted["per_graph"]:
                yield f"the {part} part has {counts[name]} questions for the graph {name}, less than {wanted['per_graph']}"
        cross = sum(len(set(fact_graphs(question["key"]))) > 1 for question in group)
        if cross < wanted["cross_graph"]:
            yield f"the {part} part has {cross} questions across graphs, less than {wanted['cross_graph']}"
        for shape in SHAPES:
            if shape not in {question["shape"] for question in group}:
                yield f"the {part} part has no question of the shape {shape}"


def check_real_set(set_dir: Path, repo: Path) -> dict:
    """Return the checked set. Raise ValueError with 1 line for each fault."""
    set_dir, repo = Path(set_dir).resolve(), Path(repo).resolve()
    data = json.loads((set_dir / SET_FILE).read_text("utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{SET_FILE} is not an object")
    faults = []
    if data.get("schema_version") != 1 or data.get("kind") != "real-graph" or data.get("registry") != REGISTRY:
        faults.append("wrong schema_version, kind or registry")
    prefix = data.get("set")
    if not isinstance(prefix, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]*", prefix):
        faults.append("the set name is not a text of a-z, 0-9 and -")
    questions: list[dict] = []
    listed = data.get("questions")
    if isinstance(listed, list) and all(isinstance(question, dict) for question in listed):
        questions = listed
    else:
        faults.append("questions is not a list of objects")
    commit = data.get("graph_commit")
    if not isinstance(commit, str) or not re.fullmatch(r"[0-9a-f]{40}", commit):
        faults.append("graph_commit is not 40 hex characters")
    elif git(repo, "cat-file", "-e", f"{commit}^{{commit}}")[0]:
        faults.append("graph_commit is not a commit of the repository")
    elif git(repo, "merge-base", "--is-ancestor", commit, MAIN)[0]:
        faults.append(f"graph_commit is not on {MAIN}")
    if faults:
        # Each later check reads the commit and the questions, so it cannot run.
        raise ValueError("\n".join(faults))

    graphs = local_graphs(repo, commit)
    trees = {name: graph_files(repo, commit, folder) for name, folder in graphs.items()}
    faults += [f"the folder of the graph {name} is not in the graph commit" for name, tree in trees.items() if not tree]
    place = set_path(set_dir, repo)
    if place is not None:
        faults += [f"the set folder is inside the graph {name}" for name, folder in graphs.items() if _inside(place, folder)]
        rules = repo / EXPORT_RULES
        if rules.is_file():
            # An exclude line does not make an exported path safe for the set (ADR-0014).
            included = [line.split(None, 1)[1].strip() for line in rules.read_text("utf-8").splitlines()
                        if line.startswith("include ")]
            faults += [f"the set folder is in the exported path {rule}" for rule in included
                       if (place + "/").startswith(rule)]

    pages = {}

    def page(graph, path):
        name = f"{graphs[graph]}/{path}"
        if name not in trees[graph] or not name.endswith(".md"):
            return None
        if name not in pages:
            pages[name] = git(repo, "show", f"{commit}:{name}")[1].decode("utf-8")
        return pages[name]

    # A name with no "-", such as "product", is also a plain word. Only its form with .md reveals a page.
    stems = {PurePosixPath(name).stem.casefold() for tree in trees.values() for name in tree if name.endswith(".md")}
    stems = {stem for stem in stems if "-" in stem}
    node = re.compile("|".join(rf"\b{re.escape(name)}:/" for name in graphs) or r"(?!)")
    ids: Counter[object] = Counter()
    texts: Counter[str] = Counter()
    complete: list[dict] = []
    for index, question in enumerate(questions, 1):
        label = str(question.get("id") or f"question {index}")
        found = list(_question_faults(question, label, prefix, graphs, page))
        faults += found
        ids[question.get("id")] += 1
        text = str(question.get("question")).casefold()
        texts[text] += 1
        words = set(re.findall(r"[\w-]+", text))
        if node.search(text) or re.search(r"\w\.md\b", text) or words & stems:
            faults.append(f"{label}: the question holds a node ID or a page file name")
        if not found:
            complete.append(question)
            if fact_graphs(question["key"])[0] != question["graph"]:
                faults.append(f"{label}: the graph does not hold the first key fact")
    faults += [f"duplicate question ID: {name}" for name, count in ids.items() if count > 1]
    faults += ["duplicate question text" for count in texts.values() if count > 1]
    # A question with a fault can have no part or no graph, so the counts need a set with no such fault.
    if len(complete) == len(questions):
        faults += _count_faults(questions, data.get("minimums"), graphs)
    if faults:
        raise ValueError("\n".join(faults))
    return data
