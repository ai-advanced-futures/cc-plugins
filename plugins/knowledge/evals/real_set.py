"""Check a private set of real questions on the local graphs of a repository, and choose the questions of a new set.

The set stays in its own repository. This module holds no set name and no number
of a set: it reads both from the set file. It starts no model and writes no file.
"""
from __future__ import annotations

from collections import Counter
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import tarfile
import zlib

from build_datasets import SHAPES

SET_FILE = "set.json"
REGISTRY = ".claude/knowledge.json"
EXPORT_RULES = "release/export.conf"
MAIN = "origin/main"
PARTS = {"development": "d", "final": "f"}
MINIMUMS = ("questions", "per_graph", "cross_graph")
TARGETS = (*MINIMUMS, "shapes")
SELECTION = ("source", "targets", "excluded")
SOURCE_FIELDS = ("set", "set_sha256", "stability", "stability_sha256")
# A stability run asks each question this many times with each of these readers.
STABILITY_RUNS = 5
STABILITY_VARIANTS = ("search-then-walk-2", "search-then-walk-3")
# 1 selection compares only outcomes of the same reader, runner, models and graphs.
SAME_RUN = ("graph_commit", "reader_hash", "runner_hash", "answer_model", "judge_model")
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


def _leaves(path):
    """True when a path of an untrusted file can be outside the folder that it starts from."""
    return path.is_absolute() or ".." in path.parts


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
        if _leaves(path) or not path.parts:
            raise ValueError(f"the path of the graph {name} is not a folder of the repository")
        result[name] = path.as_posix()
    return result


def graph_files(repo, commit, *paths):
    """Return {path: blob ID} for each file of the graph paths at `commit`. An absent folder gives no file."""
    code, out = git(repo, "ls-tree", "-r", "-z", "--full-tree", commit, "--", *paths)
    if code:
        raise ValueError(f"cannot read {', '.join(paths)} at the graph commit")
    rows = (row.split(b"\t", 1) for row in out.split(b"\0") if row)
    return {name.decode(): entry.split()[2].decode() for entry, name in rows}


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


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def blob_id(data):
    """The ID that `git hash-object --stdin` gives, with no process for each file."""
    return hashlib.sha1(b"blob %d\0" % len(data) + data, usedforsecurity=False).hexdigest()


def set_archive(repo, data):
    """The archive that a run of the checked set unpacks: its own file, or the graphs from git."""
    if data["schema_version"] == 1:
        return graph_archive(repo, data["graph_commit"])
    content = (Path(repo) / data["graph_archive"]["path"]).read_bytes()
    if sha256(content) != data["graph_archive"]["sha256"]:
        raise ValueError("the graph archive changed after the check of the set")
    return content


def archive_members(content):
    """Return ({path: bytes}, faults) for the files of a gzip tar archive."""
    files: dict[str, bytes] = {}
    faults = []
    try:
        with tarfile.open(fileobj=io.BytesIO(content), mode="r:gz") as tar:
            for member in tar:
                path = PurePosixPath(member.name)
                if _leaves(path):
                    faults.append(f"the graph archive has a member path that leaves its folder: {member.name}")
                elif member.name in files:
                    faults.append(f"the graph archive has 2 members with 1 path: {member.name}")
                elif member.isreg():
                    stream = tar.extractfile(member)
                    files[member.name] = stream.read() if stream else b""
                elif not member.isdir():
                    faults.append(f"the graph archive has a member that is not a plain file or a folder: {member.name}")
    except (tarfile.TarError, OSError, EOFError, zlib.error):
        return {}, ["the graph archive is not a gzip tar file"]
    return files, faults


def check_archive(repo, commit, graphs, entry):
    """Return ({path: bytes}, faults) for the graph archive of a set. Each file must be the file of the commit."""
    if (not isinstance(entry, dict) or set(entry) != {"path", "sha256"} or not _text(entry["path"])
            or not re.fullmatch(r"[0-9a-f]{64}", str(entry["sha256"]))):
        return {}, ["graph_archive does not have a path and a sha256 of 64 hex characters"]
    path = PurePosixPath(entry["path"])
    if _leaves(path):
        return {}, ["the path of the graph archive is not a path from the top folder of the repository"]
    faults = place_faults("the graph archive", path.as_posix(), graphs, repo)
    if not (repo / path).is_file():
        return {}, [*faults, "the graph archive is not there"]
    content = (repo / path).read_bytes()
    if sha256(content) != entry["sha256"]:
        return {}, [*faults, "the sha256 of the graph archive is not graph_archive.sha256"]
    files, found = archive_members(content)
    faults += found
    if not found:
        wanted = graph_files(repo, commit, REGISTRY, *graphs.values())
        faults += [f"the graph archive has no member for {name}" for name in sorted(wanted.keys() - files.keys())]
        faults += [f"the graph archive has a member that is not at the graph commit: {name}"
                   for name in sorted(files.keys() - wanted.keys())]
        faults += [f"the graph archive has other bytes than the graph commit: {name}"
                   for name in sorted(files.keys() & wanted.keys()) if blob_id(files[name]) != wanted[name]]
    return files, faults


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


def place_faults(what, place, graphs, repo):
    """The private data of a set is outside each graph and each exported path."""
    faults = [f"{what} is inside the graph {name}" for name, folder in graphs.items() if _inside(place, folder)]
    rules = repo / EXPORT_RULES
    if rules.is_file():
        # An exclude line does not make an exported path safe for the set (ADR-0014).
        included = [line.split(None, 1)[1].strip() for line in rules.read_text("utf-8").splitlines()
                    if line.startswith("include ")]
        faults += [f"{what} is in the exported path {rule}" for rule in included if (place + "/").startswith(rule)]
    return faults


def require_frozen(set_dir, repo, run="the final part"):
    """A frozen set is on the main branch, with the same bytes (ADR-0014)."""
    path = set_path(set_dir, repo)
    code, out = git(repo, "show", f"{MAIN}:{path}/{SET_FILE}") if path else (1, b"")
    if code or out != (Path(set_dir) / SET_FILE).read_bytes():
        raise ValueError(f"{run} needs a frozen set: {SET_FILE} is not the same as on {MAIN}")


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
        for number, fact in enumerate(facts, 1):
            if not _text(fact.get("text")) or not fact.get("evidence") or not isinstance(fact["evidence"], list):
                yield f"{label}: a {group} fact has no text or no evidence"
                continue
            for place, evidence in enumerate(fact["evidence"], 1):
                node, quote = (evidence.get("node"), evidence.get("quote")) if isinstance(evidence, dict) else (None, None)
                graph, _, path = str(node).partition(":/")
                if graph not in graphs:
                    yield f"{label}: the evidence is not in a local graph of the registry: {node}"
                    continue
                text = page(graph, path)
                if text is None:
                    yield f"{label}: no such page at the graph commit: {node}"
                elif not _text(quote) or quote not in text:
                    # A CI log can show this line, so it gives the field and no text of the set.
                    yield (f"{label}: {group} fact {number}, evidence {place}: "
                           "the quote is not in its page at the graph commit")


def fact_graphs(facts):
    return [evidence["node"].partition(":/")[0] for fact in facts for evidence in fact["evidence"]]


def _count_faults(questions, minimums, graphs, version):
    for part in PARTS:
        wanted = minimums.get(part) if isinstance(minimums, dict) else None
        if not isinstance(wanted, dict) or any(type(wanted.get(key)) is not int or wanted[key] < 0 for key in MINIMUMS):
            yield f"minimums: the {part} part needs {', '.join(MINIMUMS)}"
            continue
        group = [question for question in questions if question["part"] == part]
        if len(group) != wanted["questions"]:
            yield f"the {part} part has {len(group)} questions, not {wanted['questions']}"
        counts, cross, reached = _reached(group, graphs)
        for name in graphs:
            if counts[name] < wanted["per_graph"]:
                yield f"the {part} part has {counts[name]} questions for the graph {name}, less than {wanted['per_graph']}"
        if cross < wanted["cross_graph"]:
            yield f"the {part} part has {cross} questions across graphs, less than {wanted['cross_graph']}"
        shapes = SHAPES if version == 1 else wanted.get("shapes")
        if not isinstance(shapes, (list, tuple)) or not all(shape in SHAPES for shape in shapes):
            yield f"minimums: the shapes of the {part} part are not a list of question shapes"
            continue
        for shape in shapes:
            if not reached[shape]:
                yield f"the {part} part has no question of the shape {shape}"


def target_faults(targets):
    """Yield each part whose targets are not numbers."""
    for part in PARTS:
        wanted = targets.get(part) if isinstance(targets, dict) else None
        if (not isinstance(wanted, dict) or set(wanted) != set(TARGETS)
                or any(type(value) is not int or value < 0 for value in wanted.values())):
            yield f"targets: the {part} part needs the numbers {', '.join(TARGETS)}"


def _selection_faults(data, questions):
    """Yield each fault of the fields that select-stable writes. A set that a person wrote has none of them."""
    present = [name for name in SELECTION if name in data]
    with_id = [question for question in questions if "source_id" in question]
    if not present and not with_id:
        return
    if len(present) != len(SELECTION) or len(with_id) != len(questions):
        yield "source, source_id, targets and excluded are not all there"
        return
    yield from target_faults(data["targets"])
    sources = data["source"]
    if (not isinstance(sources, list) or not sources
            or not all(isinstance(source, dict) and set(source) == set(SOURCE_FIELDS)
                       and all(_text(value) for value in source.values()) for source in sources)):
        yield f"source is not a list of objects with {', '.join(SOURCE_FIELDS)}"
        return
    excluded = data["excluded"]
    if not isinstance(excluded, list) or not all(_text(name) for name in excluded):
        yield "excluded is not a list of question IDs"
        return
    names = "|".join(re.escape(source["set"]) for source in sources)
    form = re.compile(rf"(?:{names})-[{''.join(PARTS.values())}]\d{{3}}")
    for name, count in Counter(str(question["source_id"]) for question in questions).items():
        if not form.fullmatch(name):
            yield f"the source_id does not have the ID form of a source set: {name}"
        if count > 1:
            yield f"duplicate source_id: {name}"
        if name in excluded:
            yield f"the source_id is also in excluded: {name}"


def check_real_set(set_dir: Path, repo: Path) -> dict:
    """Return the checked set. Raise ValueError with 1 line for each fault."""
    return check_set_data(json.loads((Path(set_dir) / SET_FILE).read_text("utf-8")), set_dir, repo)


def check_set_data(data, set_dir: Path, repo: Path) -> dict:
    """Check the content of a set file for its place `set_dir`, also before the file is there."""
    set_dir, repo = Path(set_dir).resolve(), Path(repo).resolve()
    if not isinstance(data, dict):
        raise ValueError(f"{SET_FILE} is not an object")
    faults = []
    version = data.get("schema_version")
    if version not in (1, 2) or data.get("kind") != "real-graph" or data.get("registry") != REGISTRY:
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
        faults += place_faults("the set folder", place, graphs, repo)
    archived: dict[str, bytes] = {}
    if version == 2:
        faults += _selection_faults(data, questions)
        archived, found = check_archive(repo, commit, graphs, data.get("graph_archive"))
        faults += found
        if found:
            # The evidence check reads the pages of the archive, so it cannot run.
            raise ValueError("\n".join(faults))

    pages = {}

    def page(graph, path):
        name = f"{graphs[graph]}/{path}"
        if name not in trees[graph] or not name.endswith(".md"):
            return None
        if name not in pages:
            content = archived[name] if version == 2 else git(repo, "show", f"{commit}:{name}")[1]
            pages[name] = content.decode("utf-8")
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
        faults += _count_faults(questions, data.get("minimums"), graphs, version)
    if faults:
        raise ValueError("\n".join(faults))
    return data


def _reached(questions, graphs):
    """Count what a group of questions covers: its graphs, its questions across graphs, and its shapes."""
    counts = Counter({name: 0 for name in graphs})
    counts.update(question["graph"] for question in questions)
    return counts, sum(_crosses(question) for question in questions), Counter(question["shape"] for question in questions)


def _crosses(question):
    return len(set(fact_graphs(question["key"]))) > 1


def _unmet(questions, wanted, graphs):
    """Return 1 line for each target of a part that the questions do not reach."""
    counts, cross, shapes = _reached(questions, graphs)
    lines = [f"{counts[name]} questions for the graph {name}, the target is {wanted['per_graph']}"
             for name in graphs if counts[name] < wanted["per_graph"]]
    if cross < wanted["cross_graph"]:
        lines.append(f"{cross} questions across graphs, the target is {wanted['cross_graph']}")
    return lines + [f"{shapes[shape]} questions of the shape {shape}, the target is {wanted['shapes']}"
                    for shape in SHAPES if shapes[shape] < wanted["shapes"]]


def _take(group, wanted, graphs):
    """Take candidates 1 at a time, each time the one that adds to the most unmet targets of the part."""
    chosen: list[dict] = []

    def gain(question):
        return ((counts[question["graph"]] < wanted["per_graph"]) + (shapes[question["shape"]] < wanted["shapes"])
                + (cross < wanted["cross_graph"] and _crosses(question)))

    left = list(group)
    while len(chosen) < wanted["questions"]:
        counts, cross, shapes = _reached(chosen, graphs)
        # max takes the first of equal candidates: the first source, then the ID in text order.
        best = max(left, key=gain)
        left.remove(best)
        chosen.append(best)
    return [question for question in group if question in chosen]


def _source_faults(sources, excluded):
    """Yield each reason why the sources cannot give 1 selection."""
    if not sources:
        yield "a selection needs 1 source or more"
        return
    names = [data["set"] for data, _ in sources]
    yield from (f"2 sources have the set name {name}" for name, count in Counter(names).items() if count > 1)
    for field in SAME_RUN:
        if len({summary[field] for _, summary in sources}) > 1:
            yield f"the stability summaries do not have the same {field}"
    for data, summary in sources:
        name = data["set"]
        if summary["set"] != name or summary["graph_commit"] != data["graph_commit"]:
            yield f"the stability summary is not of the set {name}"
        outcomes = summary["questions"]
        if (set(outcomes) != {question["id"] for question in data["questions"]}
                or any(set(variants) != set(STABILITY_VARIANTS)
                       or any(len(group["runs"]) != STABILITY_RUNS for group in variants.values())
                       for variants in outcomes.values())):
            yield (f"the stability summary of {name} does not hold {STABILITY_RUNS} runs of each question "
                   "with each reader")
    known = {question["id"] for data, _ in sources for question in data["questions"]}
    yield from (f"no source has the excluded question {name}" for name in excluded if name not in known)


def select_stable(sources: list[tuple[dict, dict]], targets: dict, excluded: list[str]) -> dict:
    """Choose the questions of a new set from (set, stability summary) pairs. Start no model, read no file.

    Only a question with the expected answer in each run of each reader is a candidate. The targets
    choose between candidates. The result has `questions` (copies from the sources, in the order of
    the new set), `minimums` (the numbers that they reach) and `unmet` (1 line for each target of a
    part that they do not reach). Raise ValueError when a part has too few candidates.
    """
    faults = [*target_faults(targets), *_source_faults(sources, excluded)]
    if faults:
        raise ValueError("\n".join(faults))
    # A graph with no candidate must still show as an unmet target, so read the graphs of all questions.
    graphs = sorted({question["graph"] for data, _ in sources for question in data["questions"]})
    candidates: dict[str, list[dict]] = {part: [] for part in PARTS}
    for data, summary in sources:
        for question in sorted(data["questions"], key=lambda question: question["id"]):
            runs = [outcome for group in summary["questions"][question["id"]].values() for outcome in group["runs"]]
            if question["id"] not in excluded and all(outcome is True for outcome in runs):
                candidates[question["part"]].append(question)
    if any(len(candidates[part]) < targets[part]["questions"] for part in PARTS):
        lines = []
        for part, group in candidates.items():
            short = max(0, targets[part]["questions"] - len(group))
            lines.append(f"the {part} part has {len(group)} stable questions, the target is "
                         f"{targets[part]['questions']}, the shortfall is {short}")
            lines += [f"the {part} part has {line}" for line in _unmet(group, targets[part], graphs)]
        raise ValueError("\n".join(lines))
    result: dict = {"questions": [], "minimums": {}, "unmet": []}
    for part, group in candidates.items():
        chosen = _take(group, targets[part], graphs)
        counts, cross, shapes = _reached(chosen, graphs)
        result["questions"] += chosen
        result["minimums"][part] = {"questions": len(chosen), "per_graph": min(counts.values()), "cross_graph": cross,
                                    "shapes": [shape for shape in SHAPES if shapes[shape]]}
        result["unmet"] += [f"the {part} part has {line}" for line in _unmet(chosen, targets[part], graphs)]
    return result


def selected_set(name, sources, targets, excluded, archive, repo):
    """Return (the content of a new set, the unmet targets). Each source is (set folder, summary file)."""
    pairs, records, faults = [], [], []
    for folder, summary in sources:
        content, record = (Path(folder) / SET_FILE).read_bytes(), Path(summary).read_bytes()
        data, outcomes = json.loads(content), json.loads(record)
        source, set_hash, place = data["set"], sha256(content), set_path(summary, repo)
        if outcomes["set_hash"] != set_hash:
            faults.append(f"the set_hash of the stability summary is not the sha256 of {source}/{SET_FILE}")
        if place is None:
            faults.append(f"the stability summary of {source} is not in the repository")
        pairs.append((data, outcomes))
        records.append({"set": source, "set_sha256": set_hash, "stability": place, "stability_sha256": sha256(record)})
    if set_path(archive, repo) is None:
        faults.append("the graph archive is not in the repository")
    if faults:
        raise ValueError("\n".join(faults))
    chosen = select_stable(pairs, targets, excluded)
    numbers = {part: 0 for part in PARTS}
    questions = []
    for question in chosen["questions"]:
        part = question["part"]
        numbers[part] += 1
        questions.append({**question, "id": f"{name}-{PARTS[part]}{numbers[part]:03d}", "source_id": question["id"]})
    first = pairs[0][0]
    return {"schema_version": 2, "set": name, "kind": first["kind"], "graph_commit": first["graph_commit"],
            "registry": first["registry"],
            "graph_archive": {"path": set_path(archive, repo), "sha256": sha256(Path(archive).read_bytes())},
            "source": records, "targets": targets, "excluded": excluded, "minimums": chosen["minimums"],
            "questions": questions}, chosen["unmet"]
