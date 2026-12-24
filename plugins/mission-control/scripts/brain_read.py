#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""Read the brains of a project for mission-control. It writes nothing.

usage: uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/scripts/brain_read.py" <operation> --root <git root> [options]

Operations:
  status    which graphs the project registers, and whether the knowledge plugin can read them
  find      --query Q [--graph G] [--limit N]   the pages that match Q: their ids, types, titles and files
  near      --id <graph>:/<path>                the pages that sit near one page (linked, or alike)

Each page of a found `find` or `near` answer has `file`: the absolute path of the page, under the
folder that the registry gives its graph (None for a graph with no local folder, or for a path
that is not under --root). The script
builds the path from the id and the registry; it does not open the page.

  constraints   the accepted ADRs of the `adr` graph: for each, its id, title, description, register
                summary and file. It runs `adr.py pages --lifecycle accepted` of the architecture
                plugin. An architecture plugin older than 1.4.0 has no `pages` query: the answer is
                `found` false, cause `unavailable`. It prints at most 60 pages (`total` is the true
                count, `capped` is true when pages were dropped) and at most 300 characters of each
                title, description and summary; a cut text ends with `...`.

Each operation prints 1 JSON object with `graph` and `found`. When `found` is false it has `cause`
(`no-registry`, `no-graph`, `no-plugin`, `no-match`, `capped`, `unavailable`, `no-python`, `failed`) and `why`: the `why` is
plain text for the person. `capped` is for `find --graph G`: `kq.py` has no graph option, so it
lists the first hits of the whole project. When it lists 8 or more and none is in G, G may still hold
matches, and the answer says so. A `found` answer has `capped` true when the list may be cut. Exit 0 whenever the object printed. Exit 2 for wrong arguments.

The script reads no page file. It reads `.claude/knowledge.json` (the registry), and it calls
`kq.py` of the knowledge plugin, or `adr.py` of the architecture plugin for `constraints`. It finds
each plugin with `plugin_finder.py`. It turns the page cache of `kq.py` off, so a read leaves no
file behind. Standard library only.

The scripts of the knowledge and architecture plugins run with `MISSION_CONTROL_GRAPH_PYTHON` when it is set, else
`uv run` in the plugin folder of the script, else `python3`. Hooks of this plugin use `MISSION_CONTROL_PYTHON` to
run the scripts of this plugin: that is a different variable for a different plugin.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
FINDER = PLUGIN_ROOT / "scripts" / "plugin_finder.py"
PYTHON_VAR = "MISSION_CONTROL_GRAPH_PYTHON"
CALL_TIMEOUT = 60  # seconds for one call of kq.py or adr.py
PROBE_TIMEOUT = 30  # seconds for the search of the knowledge or the architecture plugin
STATUS_TIMEOUT = 7  # seconds for all calls of `status`
DEFAULT_LIMIT = 8
KQ_PAGES = 8  # the pages that `kq.py find` always prints in full
CONSTRAINTS_LIMIT = 60  # the most accepted ADRs that `constraints` prints
TEXT_LIMIT = 300  # the most characters of a title, description or summary that `constraints` prints
KNOWLEDGE = "knowledge"
KQ = "scripts/kq.py"
ARCHITECTURE = "architecture"
ADR = "scripts/adr.py"
ADR_GRAPH = "adr"
# The text of argparse when adr.py has no such command: an architecture plugin before 1.4.0.
_NO_PAGES = re.compile(r"invalid choice: '?pages'?")
_ID = re.compile(r"\A([a-z0-9][a-z0-9-]*):(/(?!\.{1,2}/)[A-Za-z0-9._-]+(?:/(?!\.{1,2}/)[A-Za-z0-9._-]+)*\.md)\Z")
_ROW = re.compile(r"^== ([a-z0-9][a-z0-9-]*:/\S+\.md) \| ([^|]*?) \| (.*)$")


class Failure(Exception):
    """A read that cannot give data. `cause` is a word, `why` is the text for the person."""

    def __init__(self, cause, why):
        Exception.__init__(self, why)
        self.cause = cause
        self.why = why


def not_found(graph, failure):
    return {"graph": graph, "found": False, "cause": failure.cause, "why": failure.why}


def first_line(text, script="kq.py"):
    for line in (text or "").splitlines():
        if line.strip():
            return line.strip().rstrip(".")[:200]
    return "%s gave no message" % script


def registered(root):
    """The local graphs in <root>/.claude/knowledge.json, in file order: {name: folder}."""
    path = Path(root) / ".claude" / "knowledge.json"
    if not path.is_file():
        raise Failure("no-registry", "The project has no .claude/knowledge.json, so it has no brains yet. "
                      "Run /knowledge:setup to register one.")
    try:
        graphs = json.loads(path.read_bytes().decode("utf-8")).get("graphs")
    except (OSError, ValueError, AttributeError):
        raise Failure("failed", "The registry .claude/knowledge.json cannot be read.")
    if not isinstance(graphs, dict):
        raise Failure("failed", "The registry .claude/knowledge.json has no graphs object.")
    return {name: spec["path"] for name, spec in graphs.items()
            if isinstance(spec, dict) and "repo" not in spec and isinstance(spec.get("path"), str)}


def with_files(root, folders, pages):
    """Add `file` to each page: the absolute path of the page under the folder of its graph. It is
    None for a graph the registry gives no local folder, and for a path that is not under the root
    (an absolute or `..` folder, or a `..` id), so a caller never opens a file outside the project.
    A location only: no page is opened."""
    top = os.path.normpath(str(root))
    for page in pages:
        graph, rel = page["id"].split(":/", 1)
        folder = folders.get(graph)
        page["file"] = in_root(top, os.path.join(folder, rel)) if folder is not None else None
    return pages


def in_root(top, path):
    """The absolute form of `path` (from `top`), or None when it is not under `top`."""
    path = os.path.normpath(os.path.join(top, path))
    return path if os.path.commonpath([top, path]) == top else None


def interpreter(variable, script):
    """The command of a Python script, with no arguments. `script` is its full path. The program, in this order: the
    variable `variable` when it is set, else uv, else `python3`. uv starts in the plugin folder of the script, so it
    takes no Python of the project, and it reads the PEP 723 header of the script. `--no-project`: kq.py has no
    header, and uv would else make a .venv in a plugin folder that has a pyproject.toml.
    lib/mission_to_graph.py uses it with MISSION_CONTROL_PYTHON for scripts/mission_graph.py."""
    script = Path(script)
    python = os.environ.get(variable)
    if python:
        return [python, str(script)]
    if shutil.which("uv"):
        plugin = next((folder for folder in script.parents if (folder / ".claude-plugin" / "plugin.json").is_file()),
                      script.parent)
        return ["uv", "run", "--quiet", "--directory", str(plugin), "--no-project", str(script)]
    if shutil.which("python3"):
        return ["python3", str(script)]
    raise Failure("no-python", "Mission-control cannot run %s: uv and python3 are not on PATH. Install uv."
                  % script.name)


INSTALL = {KNOWLEDGE: "The knowledge plugin is not installed, so a mission cannot read the brains of the project. "
                      "To install it, run: claude plugin install knowledge@cc-plugins",
           ARCHITECTURE: "The architecture plugin is not installed, so a mission cannot list the accepted ADRs. "
                         "To install it, run: claude plugin install architecture@cc-plugins"}


class Reader:
    """Calls kq.py, or adr.py of the architecture plugin. `deadline` (seconds from the epoch) is optional."""

    def __init__(self, root, deadline=None):
        self.root = root
        self.deadline = deadline
        self.plugin_roots = {}

    def left(self, limit):
        """The seconds to give to the next call: `limit`, cut by the deadline."""
        if self.deadline is None:
            return limit
        return min(limit, self.deadline - time.time())

    def find_plugin(self, name=KNOWLEDGE, probe=KQ):
        if name in self.plugin_roots:
            return self.plugin_roots[name]
        incomplete = "The search for the %s plugin is not complete, so Mission-control cannot read the brains: %s"
        timeout = self.left(PROBE_TIMEOUT)
        if timeout <= 0:
            raise Failure("failed", "Mission-control cannot read the brains: the time limit passed.")
        try:
            done = subprocess.run([sys.executable, "-I", str(FINDER), name, probe], cwd=str(PLUGIN_ROOT),
                                  env=dict(os.environ, PWD=str(PLUGIN_ROOT)),
                                  capture_output=True, encoding="utf-8", errors="replace", timeout=timeout)
        except subprocess.TimeoutExpired:
            raise Failure("failed", "Mission-control cannot read the brains: the time limit passed.")
        except (OSError, subprocess.SubprocessError) as error:
            raise Failure("failed", incomplete % (name, error))
        if done.returncode == 1:
            raise Failure("no-plugin", "%s. Cause: %s" % (INSTALL[name], done.stdout.strip()))
        if done.returncode != 0:
            raise Failure("failed", incomplete % (name, "exit %d: %s" % (done.returncode, " ".join(done.stderr.split()))))
        self.plugin_roots[name] = Path(done.stdout.strip())
        return self.plugin_roots[name]

    def interpreter(self, script):
        return interpreter(PYTHON_VAR, script)

    def call(self, name, probe, args, env):
        """Run `<probe> --root <root> <args>` of the plugin `name`. Return the finished process."""
        plugin_root = self.find_plugin(name, probe)
        script = probe.rsplit("/", 1)[-1]
        command = self.interpreter(plugin_root / probe) + ["--root", str(self.root)] + list(args)
        timeout = self.left(CALL_TIMEOUT)
        if timeout <= 0:
            raise Failure("failed", "Mission-control cannot read the brains: the time limit passed.")
        try:
            return subprocess.run(command, cwd=str(plugin_root), env=dict(os.environ, PWD=str(self.root), **env),
                                  capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            raise Failure("failed", "Mission-control cannot read the brains: the time limit passed.")
        except OSError as error:
            raise Failure("failed", "Mission-control cannot run %s: %s." % (script, error))

    def kq(self, *args):
        """Run `kq.py --root <root> <args>`. Return its stdout."""
        # KQ_CACHE=off: kq.py then writes no cache file, so a read leaves nothing behind.
        done = self.call(KNOWLEDGE, KQ, args, {"KQ_CACHE": "off"})
        if done.returncode != 0:
            raise Failure("failed", "Mission-control cannot read the brains: %s."
                          % first_line(done.stderr or done.stdout))
        return done.stdout

    def adr_pages(self):
        """The accepted ADR pages that `adr.py pages --lifecycle accepted` prints."""
        done = self.call(ARCHITECTURE, ADR, ["pages", "--lifecycle", "accepted"], {"PYTHONDONTWRITEBYTECODE": "1"})
        if done.returncode == 2 and _NO_PAGES.search(done.stderr):
            raise Failure("unavailable", "The architecture plugin is too old: its adr.py has no `pages` query, so "
                          "a mission cannot list the accepted ADRs. Update the architecture plugin to 1.4.0 or later.")
        if done.returncode != 0:
            raise Failure("failed", "Mission-control cannot list the accepted ADRs: %s."
                          % first_line(re.sub(r"^ERROR: ", "", done.stderr or done.stdout), "adr.py"))
        try:
            pages = json.loads(done.stdout)["pages"]
            if not all(isinstance(page, dict) and isinstance(page.get("id"), str) for page in pages):
                raise ValueError
        except (ValueError, TypeError, KeyError):
            raise Failure("failed", "Mission-control cannot list the accepted ADRs: adr.py pages gave no page list.")
        return pages


def rows(text):
    """The pages that a kq.py answer lists, in its order: id, type and title. The text of a
    page, which kq.py prints under each row, is dropped."""
    pages = []
    for line in text.splitlines():
        match = _ROW.match(line)
        if match:
            title = re.sub(r" \| status: .*\Z", "", match.group(3))
            pages.append({"id": match.group(1), "type": match.group(2), "title": title})
    return pages


def check_graph(root, graph):
    """The graphs the project registers, {name: folder}; raise no-graph when `graph` is not one of them."""
    names = registered(root)
    if graph is not None and graph not in names:
        raise Failure("no-graph", "The project has no graph named %s. It has: %s."
                      % (graph, ", ".join(names) or "none"))
    return names


def op_status(root, _args, status_timeout=None):
    limit = STATUS_TIMEOUT if status_timeout is None else status_timeout
    try:
        names = registered(root)
        Reader(root, deadline=time.time() + limit).find_plugin()
        return {"graph": None, "found": True, "graphs": list(names)}, 0
    except Failure as failure:
        return not_found(None, failure), 0


def op_find(root, args):
    try:
        folders = check_graph(root, args.graph)
        reader = Reader(root)
        listed = rows(reader.kq("find", "--", args.query))
        pages = listed
        # kq.py has no graph option: it lists the first hits of the whole project. The first
        # KQ_PAGES hits are always listed in full, so a shorter list holds every match.
        capped = len(listed) >= KQ_PAGES
        if args.graph:
            pages = [page for page in listed if page["id"].startswith(args.graph + ":/")]
        if not pages and capped and args.graph:
            raise Failure("capped", "The search stops at the first %d hits of the whole project, and none of them "
                          "is in the graph %s. The graph may still hold matches. Search again with narrower words."
                          % (len(listed), args.graph))
        if not pages:
            raise Failure("no-match", "No page of %s matches \"%s\"."
                          % ("the graph " + args.graph if args.graph else "the project", args.query))
        return {"graph": args.graph, "found": True, "query": args.query, "total": len(pages), "capped": capped,
                "pages": with_files(root, folders, pages[:args.limit])}, 0
    except Failure as failure:
        return not_found(args.graph, failure), 0


def cut(text):
    """A text of at most TEXT_LIMIT characters. A longer text keeps its start and ends with `...`."""
    if not isinstance(text, str) or len(text) <= TEXT_LIMIT:
        return text
    return text[:TEXT_LIMIT - 3] + "..."


def op_constraints(root, _args):
    try:
        check_graph(root, ADR_GRAPH)
        top = os.path.normpath(str(root))
        pages = []
        for page in Reader(root).adr_pages():
            keep = {"id": page["id"], "lifecycle": page.get("lifecycle")}
            keep.update({key: cut(page.get(key)) for key in ("title", "description", "summary")})
            # `file` of adr.py is a path from the root. A path that leaves the root becomes None.
            keep["file"] = in_root(top, page["file"]) if isinstance(page.get("file"), str) else None
            pages.append(keep)
        if not pages:
            raise Failure("no-match", "The adr graph holds no accepted ADR.")
        # The list goes into the context of an agent: keep the first CONSTRAINTS_LIMIT pages, and
        # say the true count and whether pages were dropped, as `find` does.
        return {"graph": ADR_GRAPH, "found": True, "total": len(pages), "capped": len(pages) > CONSTRAINTS_LIMIT,
                "pages": pages[:CONSTRAINTS_LIMIT]}, 0
    except Failure as failure:
        return not_found(ADR_GRAPH, failure), 0


def op_near(root, args):
    graph = _ID.match(args.id).group(1)
    try:
        folders = check_graph(root, graph)
        pages = [page for page in rows(Reader(root).kq("near", args.id)) if page["id"] != args.id]
        if not pages:
            raise Failure("no-match", "No page sits near %s." % args.id)
        return {"graph": graph, "found": True, "id": args.id, "total": len(pages),
                "pages": with_files(root, folders, pages)}, 0
    except Failure as failure:
        return not_found(graph, failure), 0


def build_parser():
    parser = argparse.ArgumentParser(prog="brain_read.py", description=__doc__.split("\n\n")[0])
    parser.add_argument("operation", choices=["status", "find", "near", "constraints"])
    parser.add_argument("--root", required=True, help="the git root of the project")
    parser.add_argument("--query", help="find: the words to search for")
    parser.add_argument("--graph", help="find: keep the pages of this graph only")
    parser.add_argument("--limit", help="find: the most pages to print (default %d)" % DEFAULT_LIMIT)
    parser.add_argument("--id", help="near: the id of a page, <graph>:/<path>.md")
    return parser


def check_arguments(parser, args):
    root = Path(args.root)
    if not root.is_dir():
        parser.error("--root is not a folder: %s" % args.root)
    args.root = str(root.resolve())
    given = {"--query": args.query, "--graph": args.graph, "--limit": args.limit, "--id": args.id}
    allowed = {"status": (), "find": ("--query", "--graph", "--limit"), "near": ("--id",), "constraints": ()}[args.operation]
    for flag, value in given.items():
        if value is not None and flag not in allowed:
            parser.error("%s is not for %s" % (flag, args.operation))
    if args.operation == "find":
        if not args.query or not args.query.strip():
            parser.error("find needs --query")
        if args.limit is None:
            args.limit = DEFAULT_LIMIT
        else:
            try:
                args.limit = int(args.limit)
            except ValueError:
                args.limit = 0
            if args.limit < 1:
                parser.error("--limit is a whole number of 1 or more")
    if args.operation == "near" and not (args.id and _ID.match(args.id)):
        parser.error("near needs --id <graph>:/<path>.md, for example knowledge:/concepts/a.md")


def main(argv):
    parser = build_parser()
    args = parser.parse_args(argv)  # exits 2 on wrong arguments
    check_arguments(parser, args)
    operations = {"status": op_status, "find": op_find, "near": op_near, "constraints": op_constraints}
    result, code = operations[args.operation](Path(args.root), args)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return code


if __name__ == "__main__":
    import caller_folder
    caller_folder.enter()
    sys.exit(main(sys.argv[1:]))
