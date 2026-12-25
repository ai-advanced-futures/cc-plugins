#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
"""adr.py: the save code of the adr brain (standard section 8).

It imports the CI scripts from templates/verbatim/scripts, so the hook and the
CI copy run the same code (A15). Exit 0 on success, 1 on a data error, a failed
check, or a stale file, 2 on wrong input or an unknown caller folder.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import secrets
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
from collections import Counter
from contextlib import redirect_stderr, redirect_stdout, suppress
from dataclasses import replace
from datetime import datetime, timezone
from itertools import takewhile
from pathlib import Path

sys.dont_write_bytecode = True
PLUGIN_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PLUGIN_ROOT / "scripts"))
sys.path.insert(0, str(PLUGIN_ROOT / "templates" / "verbatim" / "scripts"))
import yaml  # noqa: E402

import adr_index  # noqa: E402
import adr_lib  # noqa: E402
import adr_lint  # noqa: E402
import adr_migrate  # noqa: E402
import adr_new  # noqa: E402
from bundle_files import (LinkRefused, create_text, make_folder, move, remove_file,  # noqa: E402
                          write_bytes, write_text)

GRAPH = "adr"
OPERATIONS = ("Setup", "Learn", "Forget", "Upgrade", "Migrate", "Report")
ID_PATTERNS = {"sequential": r"^\d{4}[-_].+\.md$", "date": r"^\d{4}-\d{2}-\d{2}-.+\.md$"}
GATE_MODES = ("plugin", "plugin+repo", "repo")
# The runtime files of the vendored copy that the vendored-drift warning compares (806 decision 7).
VENDORED_RUNTIME = {f"scripts/adr/{name}": f"scripts/{name}" for name in
                    ("adr_lib.py", "adr_new.py", "adr_index.py", "adr_lint.py", "adr_migrate.py", "bundle_files.py")}
VENDORED_RUNTIME["schemas/adr/adr.schema.json"] = "schemas/adr.schema.json"
# The link rule of okf.frontmatter_links in the knowledge plugin (K-links-block), which adr.py cannot import.
GRAPH_LINK_RE = re.compile(r"^([a-z][a-z0-9-]*):(/[^/\s]\S*)$")
LINK_SKIP_KEYS = ("generated", "verified")


VENDORED_TIMEOUT = 600  # seconds for 1 run of a vendored script


class UsageError(Exception):
    pass


class AmbiguousKey(UsageError):
    """2 or more ADRs in subfolders of the archive have the name of the key."""


class DataError(Exception):
    pass


def stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def version() -> str:
    return json.loads((PLUGIN_ROOT / ".claude-plugin" / "plugin.json").read_text("utf-8"))["version"]


def actor(args) -> str:
    return getattr(args, "by", None) or f"adr/{version()}"


def corpus(root):
    try:
        return adr_lib.load_corpus(root)
    except adr_lib.CorpusError as error:
        raise UsageError(str(error)) from error


def rel(root, path) -> str:
    return Path(path).resolve().relative_to(Path(root).resolve()).as_posix()


LOG_DIR = "log"


def check_log_folder(c) -> None:
    if c.archive is not None and c.archive.resolve() == (c.dir / LOG_DIR).resolve():
        raise UsageError(f"archive_dir is {LOG_DIR!r}: the log entry files and the archived ADRs "
                         f"cannot share 1 folder; rename archive_dir in .claude/adr.json")


def log(c, operation, text, who) -> None:
    """Write 1 entry file `log/<YYYY-MM-DD>/<HHMMSS>-<4 hex>.md` (PLAN-STORY-928, ADR-0041).

    `log.md` is frozen and gets no line, so 2 branches that each write an entry make 2 file
    names, and git merges them with no conflict."""
    check_log_folder(c)
    now = stamp()
    entry = f"* **{operation}**: {' '.join(text.split())}, by {who}, at {now}\n"
    day = c.dir / LOG_DIR / now[:10]
    make_folder(c.root, day)
    clock = now[11:19].replace(":", "")
    while True:
        try:
            create_text(c.root, day / f"{clock}-{secrets.token_hex(2)}.md", entry)
            return
        except FileExistsError:
            continue


def log_entries(c) -> list[tuple[str, str]]:
    """Each entry as (date, line), newest first: the entry files, then the lines of `log.md`."""
    found: list[tuple[str, str]] = []
    base = c.dir / LOG_DIR
    files = sorted((p for p in base.glob("*/*.md") if p.is_file()),
                   key=lambda p: (p.parent.name, p.name), reverse=True) if base.is_dir() else []
    for path in files:
        found.extend((path.parent.name, line) for line in path.read_text("utf-8").splitlines() if line.strip())
    path = c.dir / "log.md"
    if path.is_file():
        day = ""
        for line in path.read_text("utf-8").splitlines():
            if line.startswith("## "):
                day = line[3:].strip()
            elif line.startswith("* "):
                found.append((day, line))
    return found


def manifest_fields(c) -> dict:
    folders = ["."] + ([c.archive.name] if c.archive is not None else [])
    register = c.register.name if c.register.parent == c.dir else None
    return {"type": "Manifest", "title": "The adr brain",
            "description": "The architecture decision records of this repository.", "status": "stable",
            "brain": GRAPH, "plugin": "architecture", "plugin_version": version(),
            "ask_skill": {"plugin": "architecture:ask", "skills": "architecture-ask"},
            "install": "claude plugin install architecture@cc-plugins", "save_code": "scripts/adr.py",
            "id_pattern": ID_PATTERNS[c.id_scheme], "id_folders": folders,
            "answers": ["why did we choose X over Y", "which decision binds this change",
                        "is this decision still in force"],
            "required_links": {}, "fixed_pages": [register] if register else [], "retired_ids": [],
            "size_limit": {"lines": 150, "words": 3500},  # D-9800 (STORY-809)
            "relative_links": [key for key, spec in adr_lib.RELATIONS.items() if spec["target_kind"] != "doc"],
            "generated": {"by": f"adr/{version()}", "at": stamp()}}


def read_manifest(c):
    """The fields of `manifest.md`, or None when there is no such file."""
    path = c.dir / "manifest.md"
    if not path.is_file():
        return None
    try:
        front = adr_lib.split_frontmatter(path.read_text("utf-8"))[0]
        fields = None if front is None else yaml.safe_load(front)
    except (UnicodeDecodeError, yaml.YAMLError) as error:
        raise UsageError(f"cannot read {rel(c.root, path)}: {error}") from error
    if not isinstance(fields, dict):
        raise UsageError(f"cannot read {rel(c.root, path)}: it has no frontmatter")
    return fields


def write_manifest(c) -> bool:
    path = c.dir / "manifest.md"
    fields = manifest_fields(c)
    old = read_manifest(c)
    if old is not None:
        # Keep each key of the old manifest that the save code does not write, for example a
        # hand-set `cite_folders` (brain standard, section 6). The fields of the save code win.
        fields = {**old, **fields, "retired_ids": old.get("retired_ids") or []}
        if {k: v for k, v in old.items() if k != "generated"} == {k: v for k, v in fields.items() if k != "generated"}:
            return False
    head = yaml.safe_dump(fields, sort_keys=False, width=1000)
    write_text(c.root, path, f"---\n{head}---\n\n# The adr brain\n\nAsk with `/architecture:ask`. "
               "Learn with `/architecture:learn`.\n", newline=None)
    return True


def read_registry(root) -> dict:
    file = Path(root) / ".claude" / "knowledge.json"
    if not file.is_file():
        return {"graphs": {}}
    try:
        data = json.loads(file.read_text("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise UsageError(f"cannot read .claude/knowledge.json: {error}") from error
    if not isinstance(data, dict) or not isinstance(data.get("graphs", {}), dict):
        raise UsageError("cannot read .claude/knowledge.json: it is not an object with the object `graphs`")
    return data


def registry_add(root, path) -> bool:
    file = Path(root) / ".claude" / "knowledge.json"
    data = read_registry(root)
    if data.setdefault("graphs", {}).get(GRAPH) == {"path": path}:
        return False
    data["graphs"][GRAPH] = {"path": path}
    write_text(root, file, json.dumps(data, indent=2) + "\n", newline=None)
    return True


def _run_main(module, argv) -> int:
    """Run the main() of a CI script. Each one reads sys.argv."""
    saved = sys.argv
    sys.argv = [module.__name__] + argv
    try:
        return module.main()
    finally:
        sys.argv = saved


def gate_mode(c) -> str:
    """The gate mode of decision 1: `gate.mode`, else `plugin+repo` for `gate.deterministic: true`."""
    gate = c.config.get("gate") or {}
    mode = gate.get("mode")
    if mode is None:
        return "plugin+repo" if gate.get("deterministic") is True else "plugin"
    if mode not in GATE_MODES:
        raise UsageError("gate.mode must be plugin, plugin+repo or repo")
    return mode


def gate_command(c) -> str:
    command = (c.config.get("gate") or {}).get("command")
    return command if isinstance(command, str) and command.strip() else "the repository tool"


def vendored_script(root, name) -> Path:
    path = Path(root) / "scripts" / "adr" / name
    if not path.is_file():
        raise UsageError(f"gate mode plugin+repo needs scripts/adr/{name}: run /architecture:setup --refresh")
    return path


def run_vendored(root, name, *argv) -> subprocess.CompletedProcess:
    """Run a script of the vendored copy in `scripts/adr/`, as CI does (806 decisions 4 to 6)."""
    path = vendored_script(root, name)
    return run_bounded([sys.executable, str(path), *argv], root, f"scripts/adr/{name}")


def run_bounded(args, cwd, name, project=None) -> subprocess.CompletedProcess:
    """Run a command with a time limit. `name` is its name in the error text. PWD is `project`, else `cwd`."""
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PWD": os.path.abspath(project or cwd)}
    # Rule 16: the child starts in its own process group, and the time limit stops the full group.
    with subprocess.Popen(args, cwd=str(cwd), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          text=True, env=env, start_new_session=True) as child:
        try:
            out, err = child.communicate(timeout=VENDORED_TIMEOUT)
        except subprocess.TimeoutExpired:
            try:
                if hasattr(os, "killpg"):
                    os.killpg(child.pid, signal.SIGKILL)
                else:
                    child.kill()
            except (ProcessLookupError, PermissionError):  # the group is gone, or on macOS holds only zombies
                pass
            try:
                child.communicate(timeout=10)
            except subprocess.TimeoutExpired:  # a process of another session still holds the pipe
                pass
            raise DataError(f"{name} did not end in {VENDORED_TIMEOUT} s, so adr.py stopped it")
    return subprocess.CompletedProcess(args, child.returncode, out, err)


def vendored_drift(root) -> list[str]:
    """The runtime vendored files whose bytes differ from the plugin copy."""
    verbatim = PLUGIN_ROOT / "templates" / "verbatim"
    out = []
    for vendored, plugin in VENDORED_RUNTIME.items():
        path = Path(root) / vendored
        if path.is_file() and path.read_bytes() != (verbatim / plugin).read_bytes():
            out.append(vendored)
    return out


def is_link(value: str) -> bool:
    if value.startswith("/") and not value.startswith("//"):
        return ".md" in value
    return bool(GRAPH_LINK_RE.match(value))


def has_link(meta) -> bool:
    def walk(value):
        if isinstance(value, str):
            return is_link(value.strip())
        if isinstance(value, list):
            return any(walk(item) for item in value)
        if isinstance(value, dict):
            return any(walk(item) for item in value.values())
        return False
    return any(walk(value) for key, value in (meta or {}).items() if key not in LINK_SKIP_KEYS)


def register_is_root_index(c) -> bool:
    return c.register == (c.dir / adr_index.NAV_INDEX).resolve()


def generator_stops(c):
    """Raise the error of a stop of the index generator, or return its navigation context."""
    plugin = gate_mode(c) != "repo"
    code, messages, context = adr_index.write_stops(c, register=plugin, vendored=plugin)
    if code:
        raise (DataError if code == 1 else UsageError)("\n".join(messages))
    return context


def repo_nav_files(c) -> dict:
    """The knowledge navigation files of `repo` mode (806 decision 9): no ADR page and no register."""
    context = generator_stops(c)
    nav = adr_index.build_navigation(c, context, [])
    prefix = adr_index.corpus_prefix(c)
    drop = {f"{prefix}{path}" for path in context.by_path}
    if register_is_root_index(c):
        drop.add(rel(c.root, c.register))
    return {name: text for name, text in nav.files.items() if name not in drop}


def repo_regen(root) -> None:
    c = corpus(root)
    files = repo_nav_files(c)
    for name, _state in adr_index.stale_files(c, adr_index.Navigation(files=files, cycles=[])):
        write_text(c.root, c.root / name, files[name], newline=None)
    if register_is_root_index(c) and c.register.is_file():
        text = c.register.read_text("utf-8")
        if not text.startswith("---"):
            write_text(c.root, c.register, f"{adr_index.INDEX_FRONTMATTER}\n\n{text}", newline=None)
    if not (c.dir / "log.md").exists():
        write_text(c.root, c.dir / "log.md", "# Log\n", newline=None)
    for record in adr_index.nav_context(c).by_path.values():
        text = record.path.read_text("utf-8")
        if adr_index.LINKS_START in text:
            continue
        head, _body = adr_lib.split_frontmatter(text)
        if head is None:
            continue
        try:
            meta = yaml.safe_load(head)
        except (yaml.YAMLError, ValueError):  # for example `title: A: B`, which the ADR parser reads
            meta = adr_lib.load_frontmatter(head)
        if has_link(meta):
            block = f"{adr_index.LINKS_START}\n{adr_index.LINKS_END}\n"
            write_text(c.root, record.path, text.rstrip("\n") + "\n\n" + block, newline=None)


def regen_write(root) -> None:
    mode = gate_mode(corpus(root))
    if mode == "plugin+repo":
        result = run_vendored(root, "adr_index.py", "--write", "--nav", "--repo-root", str(root))
        if result.returncode:
            raise UsageError("scripts/adr/adr_index.py --write --nav failed: "
                             + (result.stderr.strip() or result.stdout.strip()))
        seed(root)
        return
    if mode == "repo":
        repo_regen(root)
        seed(root)
        return
    # No caller may ignore a regen failure (a cycle, exit 1, or an owner index, exit 2): each
    # one would otherwise write the manifest and exit 0 over stale navigation. [inferred]
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = _run_main(adr_index, ["--write", "--nav", "--repo-root", str(root)])
    if code:
        raise DataError(f"adr_index.py --write --nav failed: {err.getvalue().strip() or out.getvalue().strip()}")
    seed(root)


def seed(root) -> bool:
    """Seed the register frontmatter after a good index run (the run can make a register with none)."""
    c = corpus(root)
    if register_is_root_index(c):
        return False  # the root index of the bundle allows only okf_version (K-root-index)
    text = (PLUGIN_ROOT / "templates" / "register-seed.md").read_text("utf-8")
    return adr_lib.seed_register(c.root, c.register, c.dir, text, stamp()[:10])


def rewrite_generated_by(text, value):
    """The text with only the `by:` line of a block `generated:` mapping rewritten.

    Keep each other character, also comments. Return None when `by` is not a
    plain one-line scalar under a block mapping."""
    front, _body = adr_lib.split_frontmatter(text)
    try:
        root_node = yaml.compose(front)
    except yaml.YAMLError:
        return None
    if not isinstance(root_node, yaml.MappingNode):
        return None
    fields = [node for name, node in root_node.value if name.value == "generated"]
    if len(fields) != 1 or not isinstance(fields[0], yaml.MappingNode) or fields[0].flow_style:
        return None
    nodes = [node for name, node in fields[0].value if name.value == "by"]
    if len(nodes) != 1:
        return None
    node = nodes[0]
    if (not isinstance(node, yaml.ScalarNode) or node.style not in (None, "'", '"')
            or node.start_mark.line != node.end_mark.line):
        return None
    offset = text.index(front)
    start, end = offset + node.start_mark.index, offset + node.end_mark.index
    if start == end and text[start - 1:start] == ":":
        value = " " + value
    new = text[:start] + value + text[end:]
    candidate, _ = adr_lib.split_frontmatter(new)
    if (yaml.safe_load(candidate) or {}).get("generated", {}).get("by") != value:
        return None
    return new


def stale(root) -> list[str]:
    c = corpus(root)
    nav = adr_index.build_navigation(c, adr_index.nav_context(c))
    out = [name for name, _state in adr_index.stale_files(c, nav)]  # name is already root-relative [inferred]
    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
        register_stale = _run_main(adr_index, ["--check", "--repo-root", str(root)]) != 0
    if register_stale and not out:
        out.append(rel(root, c.register))
    return sorted(set(out))


def find(root, key) -> Path:
    c = corpus(root)
    name = key.lstrip("/").rsplit("/", 1)[-1]
    name = name if name.endswith(".md") else f"{name}.md"
    for folder in [c.dir] + ([c.archive] if c.archive is not None else []):
        if (folder / name).is_file():
            return folder / name
    if c.archive is not None and c.archive.is_dir():
        nested = sorted(p for p in c.archive.rglob("*.md") if p.name == name and p.is_file())
        if len(nested) > 1:
            raise AmbiguousKey(f"{len(nested)} ADRs are named {name}: "
                             + ", ".join(rel(root, p) for p in nested) + ". Rename or remove one.")
        if nested:
            return nested[0]
    raise UsageError(f"no ADR is named {key}")


def load(path):
    front, body = adr_lib.split_frontmatter(path.read_text(encoding="utf-8"))
    if front is None:
        record = adr_lib.parse_adr(path)
        lifecycle = record.status if record.status in adr_lib.LIFECYCLES else "unknown"
        migration = shlex.quote(str(PLUGIN_ROOT / "templates/verbatim/scripts/adr_migrate.py"))
        raise UsageError(f"{path.name} has legacy body-only metadata (lifecycle: {lifecycle}). "
                         f"Preview body-header conversion with python3 {migration} "
                         "--repo-root ROOT --frontmatter --dry-run. Replace ROOT with the repository path. "
                         "After you approve the preview, run the same command without --dry-run, "
                         "then retry this change.")
    return adr_lib.load_frontmatter(front), body


def _unresolved_bundle_link(c, value) -> bool:
    """True for an old repo-root-style `/` link that does not resolve inside this
    bundle (D18): migrate_lifecycle's discover() and the general check's bundle-
    relative resolution disagree on scope, so a legacy value like
    `/docs/architecture/x.md` is never a real link to this corpus. [inferred]"""
    if not isinstance(value, str) or not value.startswith("/") or ".md" not in value:
        return False
    return not (c.dir / value.split("#", 1)[0].lstrip("/")).is_file()


def _delink(c, value):
    return value[1:] if _unresolved_bundle_link(c, value) else value


def save_mapping(root, path, meta, original) -> None:
    """Write mapping and plain single-line scalar changes in place.

    Keep generated metadata and all unchanged fields, including relationship
    comments. Refuse changed relationships, lists, objects, block scalars, or
    scalar forms that set_scalar cannot keep intact, before any file write.
    """
    text = path.read_bytes().decode("utf-8")
    front, _body = adr_lib.split_frontmatter(text)
    nodes = yaml.compose(front)
    lines = front.splitlines()
    batch_limit = ("Mapping batches support plain single-line scalar edits and unchanged relationships only. "
                   "Keep all relationship comments in any separately reviewed edit.")
    for key, value in meta.items():
        if key in original and value == original[key]:
            continue
        refusal = f"set with map_area cannot safely change {key} without losing comments. " + batch_limit
        fields = [(name, node) for name, node in nodes.value if name.value.strip().lower() == key]
        if len(fields) > 1 or fields and not lines[fields[0][0].start_mark.line].startswith(f"{key}:"):
            raise UsageError(refusal)
        node = fields[0][1] if fields else None
        # Relationship comments carry meaning even when the field is a scalar.
        # Keep unchanged relationships, but do not transfer a partial mark to a new target.
        if (key in adr_lib.RELATIONS or isinstance(value, (dict, list))
                or isinstance(value, str) and ("\n" in value or "\r" in value)):
            raise UsageError(refusal)
        if node is not None:
            if (not isinstance(node, yaml.ScalarNode) or node.style in ("|", ">")
                    or node.start_mark.line != node.end_mark.line
                    or " #" in front[node.start_mark.index:node.end_mark.index]):
                raise UsageError(refusal)
        rendered = "null" if value is None else str(value).lower() if isinstance(value, bool) else str(value)
        text = adr_lib.set_scalar(text, key, rendered)
    candidate, _body = adr_lib.split_frontmatter(text)
    if adr_lib.load_frontmatter(candidate) != meta:
        raise UsageError("set with map_area cannot preserve this metadata. " + batch_limit)
    write_bytes(root, path, text.encode("utf-8"))
    regen_write(root)


def save(root, path, meta, body, who) -> None:
    meta["generated"] = {"by": who, "at": stamp()}
    if meta.get("lifecycle") in adr_lib.OKF_STATUS_OF:
        meta["status"] = adr_lib.OKF_STATUS_OF[meta["lifecycle"]]
    write_text(root, path, "---\n" + adr_lib.dump_frontmatter(meta) + "---\n" + body, newline=None)
    regen_write(root)


class _TextTimeLoader(yaml.SafeLoader):
    """A SafeLoader that reads a date or a time as the text that the person gave (STORY-276, as STORY-186).

    The ADR writer makes text of each value, so a value such as 2026-11-09T19:00:00Z
    stays that text, at each depth of a list or a map."""


_TextTimeLoader.yaml_implicit_resolvers = {
    first: [(tag, regexp) for tag, regexp in resolvers if tag != "tag:yaml.org,2002:timestamp"]
    for first, resolvers in yaml.SafeLoader.yaml_implicit_resolvers.items()
}


def load_set_value(text):
    """The value of one `set` item, read as YAML with a date or a time kept as text."""
    return yaml.load(text, Loader=_TextTimeLoader)


def parse_pair(item):
    if "=" not in item:
        raise UsageError(f"{item!r} is not KEY=VALUE")
    key, value = item.split("=", 1)
    return key.strip(), load_set_value(value) if value.strip() else ""


def cmd_init(args) -> int:
    c = corpus(args.root)
    if not c.dir.is_dir():
        raise UsageError(f"{c.dir} does not exist. Run /architecture:setup first.")
    if not (c.dir / "log.md").exists():
        write_text(c.root, c.dir / "log.md", "# Log\n", newline=None)
        log(c, "Setup", f"made the bundle {rel(args.root, c.dir)}", actor(args))
    regen_write(args.root)
    write_manifest(c)
    registry_add(args.root, rel(args.root, c.dir))
    print(f"made {rel(args.root, c.dir)}")
    return 0


def upgrade_stops(c):
    """Raise the error of each stop that a later step of `upgrade` has, or return the navigation context.
    It writes nothing."""
    if not c.dir.is_dir():
        raise UsageError(f"{c.dir} does not exist. Run /architecture:setup first.")
    check_log_folder(c)
    if gate_mode(c) == "plugin+repo":
        vendored_script(c.root, "adr_index.py")
    context = generator_stops(c)
    read_manifest(c)
    read_registry(c.root)
    return context


def upgraded(c, record) -> tuple:
    """Bring 1 page to the standard, with no write: (the new text or None, changes, notes for a person)."""
    name = rel(c.root, record.path)
    changes, notes = [], []
    old = text = record.path.read_bytes().decode("utf-8")
    meta, body = load(record.path)
    before = dict(meta)
    # migrate_lifecycle walks discover()/discover_archived(), which drop a
    # register.exclude file, and the pass with no write runs before it. So a
    # legacy status can still be here, and it moves the same way (A14). [inferred]
    if meta.get("lifecycle") is None and meta.get("status") in adr_lib.LIFECYCLES:
        lifecycle = meta["status"]
        meta["status"] = adr_lib.OKF_STATUS_OF[lifecycle]
        meta["lifecycle"] = lifecycle
    for key in adr_lib.RELATIONS:
        value = meta.get(key)
        if isinstance(value, list):
            meta[key] = [_delink(c, item) for item in value]
        elif value is not None:
            meta[key] = _delink(c, value)
    parents = meta.get("parent_spec")
    if isinstance(parents, list):
        notes.append(f"by hand: {name}: parent_spec holds " + (
            "a list with 1 value; write it as 1 string" if len(parents) == 1
            else f"{len(parents)} values; keep 1 value"))
    meta.setdefault("generated", {"by": "process:adr-upgrade", "at": f"{record.date or stamp()[:10]}T00:00:00Z"})
    if not meta.get("description"):
        # Without strip_links, the generated block of an earlier run can be the first text of the body.
        draft = adr_lib.description_draft(adr_index.strip_links(body))
        if draft:
            meta["description"] = draft
        else:
            notes.append(f"by hand: {name}: no description, and no text for a draft; write 1 sentence")
    if meta != before:
        text = "---\n" + adr_lib.dump_frontmatter(meta) + "---\n" + body
    generated = meta.get("generated")
    if isinstance(generated, dict) and not adr_lib.is_actor(generated.get("by")):
        stamped = rewrite_generated_by(text, f"adr/{version()}")
        if stamped is None:
            changes.append(f"kept {record.filename}: rewrite generated.by by hand")
        else:
            text = stamped
    if text == old:
        return None, changes, notes
    return text, changes + [f"updated {record.filename}"], notes


def cmd_upgrade(args) -> int:
    c = corpus(args.root)
    unreadable = adr_lib.unreadable_pages(c)
    if unreadable:
        raise UsageError(f"cannot read {len(unreadable)} ADR page(s), so no file is changed:\n"
                         + "\n".join(unreadable))
    try:
        context = upgrade_stops(c)
    except (UsageError, DataError) as error:
        raise type(error)(f"no file is changed: {error}") from error
    # context.records comes from relationship_corpus, which also walks a nested archive folder that
    # discover_archived does not. [inferred]
    records = [record for record in context.records.values() if record.source == "frontmatter"]
    for record in records:
        try:
            upgraded(c, record)
        except (UsageError, KeyError, TypeError, ValueError, yaml.YAMLError) as error:
            raise UsageError(f"no file is changed: cannot upgrade {rel(c.root, record.path)}: "
                             f"{type(error).__name__}: {error}") from error

    changes, notes = [], []
    with redirect_stdout(io.StringIO()) as out:
        adr_migrate.migrate_lifecycle(c, apply=True)
    if not out.getvalue().startswith("0 ADRs"):
        changes.append("moved the ADR lifecycle to `lifecycle`")
    for record in records:
        text, page_changes, page_notes = upgraded(c, record)
        if text is not None:
            write_bytes(c.root, record.path, text.encode("utf-8"))
        changes += page_changes
        notes += page_notes
    if seed(args.root):
        changes.append("added the register frontmatter")
    if not (c.dir / "log.md").exists():
        write_text(c.root, c.dir / "log.md", "# Log\n", newline=None)
        changes.append("added log.md")
    regen_write(args.root)
    if write_manifest(c):
        changes.append("wrote manifest.md")
    if registry_add(args.root, rel(args.root, c.dir)):
        changes.append("wrote the registry entry adr")
    if changes:
        log(c, "Upgrade", f"brought the corpus to the brain standard ({len(changes)} changes)", "process:adr-upgrade")
    print("\n".join(notes + (changes or ["the corpus is on the standard: nothing to change"])))
    return 0


def area_slug(value) -> str:
    """Return the area in the form that `check` accepts, or refuse it before a write."""
    slug = value
    if not adr_lint.AREA_RE.fullmatch(value):
        slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    if not value.isascii() or not adr_lint.AREA_RE.fullmatch(slug):
        raise UsageError(f"--area {value!r} gives no area name: use a-z, 0-9 and `-`, and start with a letter")
    if slug in adr_index.RESERVED_AREA_WORDS or slug in ("true", "false", "null"):
        raise UsageError(f"--area {value!r} gives the reserved word {slug}: use another area name")
    return slug


def cmd_new(args) -> int:
    if args.model_status is None and (args.model_element is not None or args.model_reason is not None):
        raise UsageError("--model-element and --model-reason require --model-status")
    area = area_slug(args.area)
    argv = ["--title", args.title, "--area", area, "--repo-root", str(args.root)]
    if args.description:
        argv += ["--description", args.description]
    for key in ("lifecycle", "parent_spec", "map_area", "model_status", "model_element", "model_reason"):
        if getattr(args, key) is not None:
            argv += [f"--{key.replace('_', '-')}", getattr(args, key)]
    for evidence in args.evidence:
        argv += ["--evidence", evidence]
    if args.id is not None:
        argv.append(f"--id={args.id}")  # 1 word, so a value that starts with `-` stays a value
    with redirect_stdout(io.StringIO()) as out:
        code = _run_main(adr_new, argv)
    if code:
        return code
    path = Path(args.root) / out.getvalue().strip().splitlines()[-1]
    meta, body = load(path)
    save(args.root, path, meta, body, actor(args))
    if area != args.area:
        print(f"NOTE: --area '{args.area}' is stored as {area}", file=sys.stderr)
    print(rel(args.root, path))
    return 0


def _with_status(meta):
    out = dict(meta)
    if isinstance(out.get("lifecycle"), str) and out["lifecycle"] in adr_lib.OKF_STATUS_OF:
        out["status"] = adr_lib.OKF_STATUS_OF[out["lifecycle"]]
    return out


def refuse_new_errors(c, path, original, meta, pairs):
    """Refuse a set that gives the page a schema error that it did not have before."""
    old = adr_lib.candidate_errors(c, path, _with_status(original))
    new = [m for m in adr_lib.candidate_errors(c, path, _with_status(meta)) if m not in old]
    if not new:
        return
    keys = []
    for item in pairs:
        key = parse_pair(item)[0]
        if key not in keys:
            keys.append(key)
    named = [k for k in keys if any(f"`{k}`" in m for m in new)]
    raise UsageError(f"set refuses {', '.join(named or keys)}: " + "; ".join(new))


def cmd_set(args) -> int:
    path = find(args.root, args.key)
    meta, body = load(path)
    original = dict(meta)
    c = corpus(args.root)
    mapping_requested = False
    for item in args.pairs:
        key, value = parse_pair(item)
        if key in ("type", "generated", "protected", "status"):
            raise UsageError(f"set does not change {key}. Only a person changes protected; status follows lifecycle.")
        if key == "map_area":
            mapping_requested = True
            refusal = adr_lib.map_area_guard(c, value)
            if refusal:
                raise UsageError(refusal.removeprefix("ERROR: "))
        meta[key] = value
    if mapping_requested:
        # Validate the complete candidate, including the status that save writes,
        # before the first file change. Keep prior non-map callers unchanged.
        if isinstance(meta.get("lifecycle"), str) and meta["lifecycle"] in adr_lib.OKF_STATUS_OF:
            meta["status"] = adr_lib.OKF_STATUS_OF[meta["lifecycle"]]
        refusal = adr_lib.candidate_guard(c, path, meta)
        if refusal:
            raise UsageError(refusal)
        save_mapping(args.root, path, meta, original)
    else:
        refuse_new_errors(c, path, original, meta, args.pairs)
        save(args.root, path, meta, body, actor(args))
    print(rel(args.root, path))
    return 0


def link_target(root, field, value, remove=False) -> str:
    """Return the stored form of a link target: the path of the ADR from the ADR folder.

    A field of kind doc, and a mixed value that is not a bare ADR key, keep the value as given.
    A target of kind adr that is not an ADR record stops `link`, but not `unlink`."""
    kind = adr_lib.RELATIONS[field]["target_kind"]
    if kind == "doc":
        return value
    bare = value.strip().lstrip("/").removeprefix("archive/")
    if kind == "mixed" and (":" in bare or "/" in bare):
        return value
    c = corpus(root)
    try:
        target = find(root, value).relative_to(c.dir).as_posix()
    except AmbiguousKey:
        raise
    except UsageError:
        target = None
    if target is not None and target in {r.relative_path for r in adr_lib.relationship_corpus(c).values()}:
        return target
    if kind == "adr" and not remove:
        raise UsageError(f"no ADR is named {value}")
    return value


def cmd_link(args, remove=False) -> int:
    if args.field not in adr_lib.RELATIONS:
        raise UsageError(f"{args.field} is not a link field: use {', '.join(adr_lib.RELATIONS)}")
    path = find(args.root, args.key)
    meta, body = load(path)
    target = link_target(args.root, args.field, args.target, remove)
    if not remove or target in adr_lib.refs(meta, args.field):
        args.target = target
    if args.field == "parent_spec":
        if remove and meta.get("parent_spec") != args.target:
            raise UsageError(f"{args.key} has no parent_spec {args.target}")
        meta["parent_spec"] = None if remove else args.target
    else:
        values = adr_lib.refs(meta, args.field)
        if remove and args.target not in values:
            raise UsageError(f"{args.key} has no {args.field} link to {args.target}")
        if remove:
            meta[args.field] = [v for v in values if v != args.target]
        elif args.target in values:
            print(f"no change: {args.key} already has a {args.field} link to {args.target}", file=sys.stderr)
            print(rel(args.root, path))
            return 0
        else:
            old = [i for i, v in enumerate(values) if link_target(args.root, args.field, v, remove=True) == args.target]
            meta[args.field] = values[:old[0]] + [args.target] + values[old[0] + 1:] if old else values + [args.target]
    save(args.root, path, meta, body, actor(args))
    print(rel(args.root, path))
    return 0


def cmd_remove(args) -> int:
    path = find(args.root, args.key)
    meta, _body = load(path)
    if meta.get("protected") is True:
        print(f"ERROR: {args.key} is protected. Only a person can remove protected: true.", file=sys.stderr)
        return 1
    c = corpus(args.root)
    name = path.name
    remove_file(args.root, path)
    manifest_path = c.dir / "manifest.md"
    front, body = adr_lib.split_frontmatter(manifest_path.read_text("utf-8"))
    data = yaml.safe_load(front)
    data["retired_ids"] = sorted(set(data.get("retired_ids") or []) | {path.stem})
    write_text(c.root, manifest_path, "---\n" + yaml.safe_dump(data, sort_keys=False, width=1000) + "---\n" + body,
               newline=None)
    log(c, "Forget", f"removed /{name}", actor(args))
    regen_write(args.root)
    print(f"removed {name}")
    return 0


def configured_corpus(root):
    """Read an existing setup without adding defaults to its saved object."""
    path = root / ".claude" / "adr.json"
    if not path.is_file():
        raise UsageError(".claude/adr.json does not exist. Run /architecture:setup first.")
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        raise UsageError("invalid ADR config: .claude/adr.json") from error
    c = adr_lib.Corpus(root=root, config=adr_lib._normalize_config(raw))
    # Apply the existing path checks even when a read needs no archive or schema.
    _ = c.dir, c.register, c.archive, c.schema, c.rules, c.extra_corpora
    if not isinstance(c.id_scheme, str) or c.id_scheme not in ID_PATTERNS:
        raise UsageError("id_scheme must be sequential or date")
    return c, path, raw


def unfinished_body_sections(body):
    """Require a written decision and content in each standard section present.

    Older ADRs need not adopt all five headings. Comments, headings, and empty
    code fences cannot make a new or partly filled skeleton count as a save.
    """
    expected = {heading[3:].casefold(): heading[3:] for heading in adr_new.BODY_HEADINGS}
    sections = {}
    current = None
    fence = None
    body = re.sub(r"<!--.*?(?:-->|\Z)", "", body, flags=re.DOTALL)
    for line in body.splitlines():
        text = line.strip()
        if fence:
            if re.fullmatch(re.escape(fence[0]) + "{" + str(len(fence)) + r",}\s*", text):
                fence = None
            elif current and text:
                sections[current] = True
            continue
        opened = re.match(r"(`{3,}|~{3,})", text)
        if opened:
            fence = opened[1]
            continue
        heading = re.match(r"^ {0,3}(#{1,6})\s+(.+?)\s*#*\s*$", line)
        if heading:
            if len(heading[1]) <= 2:
                name = heading[2].casefold()
                current = name if len(heading[1]) == 2 and name in expected else None
                if current:
                    sections[current] = False
            continue
        if current and text and not re.fullmatch(r"(?:-\s*){3,}|(?:\*\s*){3,}|(?:_\s*){3,}", text):
            sections[current] = True
    return [label for name, label in expected.items()
            if (name in sections or name == "decision") and not sections.get(name)]


def cmd_map(args) -> int:
    c, _path, _raw = configured_corpus(args.root)
    if not c.dir.is_dir():
        raise DataError(f"{rel(args.root, c.dir)} does not exist. Run /architecture:setup first.")
    selected = c.config.get("required_areas")
    rows = {area: {"area": area, "required": selected is not None and area in selected,
                   "covered": False, "adrs": []} for area in adr_lib.MAP_AREAS}
    unmapped: list[dict] = []
    for path in adr_lib.discover_active(c):
        record = adr_lib.parse_adr(path, c.id_scheme, root=c.dir)
        name = rel(args.root, path)
        if record.raw_frontmatter is not None:
            try:
                raw = yaml.safe_load(record.raw_frontmatter)
            except yaml.YAMLError as error:
                raise DataError(f"{name}: invalid frontmatter: {error}") from error
            if not isinstance(raw, dict):
                raise DataError(f"{name}: frontmatter must be an object")
            if "type" in raw:
                page_type = raw["type"]
                if not isinstance(page_type, str) or not page_type.strip():
                    raise DataError(f"{name}: type must be a nonempty string")
                if page_type != "adr":
                    continue
            # The tolerant parser turns some empty collections into null. Validate
            # the supplied value first, so an invalid mapping cannot disappear.
            mapping = raw.get("map_area")
        else:
            if record.body.startswith("---"):
                raise DataError(f"{name}: frontmatter is not closed")
            mapping = record.meta.get("map_area")
        try:
            adr_lib.validate_map_area(mapping)
        except adr_lib.CorpusError as error:
            raise UsageError(f"{name}: {error}") from error
        if record.frontmatter_error:
            raise DataError(f"{name}: {record.frontmatter_error}")
        lifecycle = record.status if record.status in adr_lib.LIFECYCLES else None
        if mapping is None:
            unmapped.append({"path": name, "lifecycle": lifecycle})
        elif lifecycle == "accepted":
            unfinished = unfinished_body_sections(record.body)
            if unfinished:
                raise DataError(f"{name}: unfinished accepted ADR; complete these sections before using coverage: "
                                + ", ".join(unfinished))
            rows[mapping]["adrs"].append(name)
    for row in rows.values():
        row["adrs"].sort()
        row["covered"] = bool(row["adrs"])
    result = {"version": 1, "required_areas": selected,
              "ready": selected is not None and all(rows[area]["covered"] for area in selected),
              "areas": list(rows.values()), "unmapped": sorted(unmapped, key=lambda item: item["path"])}
    print(json.dumps(result, ensure_ascii=False))
    return 0


def register_summaries(c) -> dict:
    """{file name: hand summary} of the register bullets. A bullet with no summary is left out."""
    if not c.register.is_file():
        return {}
    sections = adr_index.parse_register(c.register.read_text("utf-8"))
    return {bullet.filename: bullet.summary for section in sections for bullet in section.bullets
            if bullet.summary and bullet.summary != adr_index.MISSING_SUMMARY}


def cmd_pages(args) -> int:
    """Print the ADR pages of the graph as JSON. Read only: it writes no file."""
    c = corpus(args.root)
    if not c.dir.is_dir():
        raise DataError(f"{rel(args.root, c.dir)} does not exist. Run /architecture:setup first.")
    summaries = register_summaries(c)
    pages = []
    for record in sorted(adr_lib.relationship_corpus(c).values(), key=lambda item: item.relative_path):
        name = rel(args.root, record.path)
        if record.frontmatter_error:
            raise DataError(f"{name}: {record.frontmatter_error}")
        page_type = record.meta.get("type")
        if page_type is not None and page_type != "adr":
            continue
        lifecycle = record.status if record.status in adr_lib.LIFECYCLES else None
        if args.lifecycle is not None and lifecycle != args.lifecycle:
            continue
        pages.append({"id": f"{GRAPH}:/{record.relative_path}", "title": record.title, "lifecycle": lifecycle,
                      "status": record.okf_status, "date": record.date, "area": record.area, "file": name,
                      "description": record.meta.get("description") or adr_lib.description_draft(record.body),
                      "summary": summaries.get(record.filename)})
    result = {"version": 1, "graph": GRAPH, "lifecycle": args.lifecycle, "total": len(pages), "pages": pages}
    print(json.dumps(result, ensure_ascii=False))
    return 0


def cmd_required_areas(args) -> int:
    c, path, raw = configured_corpus(args.root)
    if not c.dir.is_dir():
        raise UsageError("the ADR folder does not exist. Run /architecture:setup first.")
    selected = None if args.clear else adr_lib.normalize_required_areas(args.set or [])
    if args.clear:
        changed = "required_areas" in raw
        raw.pop("required_areas", None)
    else:
        changed = "required_areas" not in raw or c.config["required_areas"] != selected
        raw["required_areas"] = selected
    if changed:
        write_text(args.root, path, json.dumps(raw, indent=2, ensure_ascii=False) + "\n", newline=None)
    print(rel(args.root, path))
    return 0


def cmd_resolve(args) -> int:
    print(rel(args.root, find(args.root, args.key)))
    return 0


def repo_stale(root) -> list[str]:
    c = corpus(root)
    files = repo_nav_files(c)
    return sorted(name for name, _state in adr_index.stale_files(c, adr_index.Navigation(files=files, cycles=[])))


def vendored_check(root) -> int:
    """`regen --check` in `plugin+repo` (806 decision 5)."""
    result = run_vendored(root, "adr_index.py", "--check", "--repo-root", str(root))
    if result.returncode == 0:
        return 0
    if result.returncode == 1:
        print(f"STALE: {rel(root, corpus(root).register)}")
        sys.stdout.write(result.stdout)
        sys.stdout.write(result.stderr)
        return 1
    raise UsageError(f"scripts/adr/adr_index.py --check failed: {result.stderr.strip() or result.stdout.strip()}")


def cmd_regen(args) -> int:
    c = corpus(args.root)
    mode = gate_mode(c)
    if args.check:
        if mode == "plugin+repo":
            return vendored_check(args.root)
        paths = repo_stale(args.root) if mode == "repo" else stale(args.root)
        for path in paths:
            print(f"STALE: {path}")
        return 1 if paths else 0
    regen_write(args.root)
    if mode == "repo":
        print(f"NOTE: gate mode repo: the repository tool owns the register block and the LINKS blocks "
              f"({gate_command(c)}); they stay stale until it runs")
    return 0


def cmd_check(args) -> int:
    c = corpus(args.root)
    mode = gate_mode(c)
    argv = ["--repo-root", str(args.root)] + (["--strict"] if args.strict else [])
    if mode == "repo":
        print(f"WARN: .claude/adr.json:1 [gate-mode-repo] the repository tool owns the register block, "
              f"the LINKS blocks and their check ({gate_command(c)}); they stay stale until it runs")
        return 0
    if mode == "plugin":
        return _run_main(adr_lint, argv)
    result = run_vendored(args.root, "adr_lint.py", *argv)
    sys.stdout.write(result.stdout)
    sys.stderr.write(result.stderr)
    code = result.returncode
    drift = vendored_drift(args.root)
    if drift:
        print(f"WARN: scripts/adr:1 [vendored-drift] the vendored copy differs from "
              f"{PLUGIN_ROOT / 'templates' / 'verbatim'} ({', '.join(drift)}): regen and check run the "
              f"vendored copy; run /architecture:setup --refresh to see the diff")
        if args.strict and code == 0:
            code = 1
    return code


def cmd_log(args) -> int:
    if args.operation is None:
        entries = log_entries(corpus(args.root))
        if args.since:
            entries = [e for e in entries if e[0] >= args.since]
        if args.limit is not None:
            entries = entries[:args.limit]
        out: list[str] = []
        day: str | None = None
        for date, line in entries:
            if date != day:
                out.extend(([""] if out else []) + [f"## {date}"])
                day = date
            out.append(line)
        sys.stdout.write("\n".join(out) + ("\n" if out else ""))
        return 0
    if args.text is None:
        raise UsageError("log OPERATION needs a TEXT; give no OPERATION to list the log")
    if args.since or args.limit is not None:
        raise UsageError("--since and --limit work only with no OPERATION")
    if args.operation not in OPERATIONS:
        raise UsageError(f"{args.operation!r} is not an operation: use {', '.join(OPERATIONS)}")
    c = corpus(args.root)
    if not c.dir.is_dir():
        raise UsageError(f"{c.dir} does not exist. Run /architecture:setup first.")
    log(c, args.operation, args.text, actor(args))
    return 0


# --- import: a report on a copy, then the same steps as 1 change (PLAN-STORY-807) ---

SETUP_DIRS = ("docs/adr", "docs/architecture/adrs", "doc/adr", "adr")  # the setup skill, step 2
CLAUDE_FILES = (".claude/adr.json", ".claude/knowledge.json")
# In mode `repo`, the tool of the repository owns the parts that these rules check.
REPO_RULES = {"orphan", "ordering-drift", "wrong-section", "duplicate-bullet", "register-placeholder",
              "index-drift", "links-drift"}
FINDING_RE = re.compile(r"^(ERROR|WARN): (.+?):(\d+) \[([^\]]+)\] (.*)$", re.MULTILINE)
LINKS_BLOCK_RE = re.compile(rb"^" + re.escape(adr_index.LINKS_START.encode()) + rb"[ \t]*\r?\n.*?^"
                            + re.escape(adr_index.LINKS_END.encode()) + rb"[ \t]*(?:\r?\n|\Z)", re.DOTALL | re.MULTILINE)
FRONTMATTER_BYTES_RE = re.compile(adr_lib.FRONTMATTER_RE.pattern.encode(), re.DOTALL)
REFRESH_MODE = "/architecture:setup --refresh --gate-mode <mode> changes the mode"
REPLACE_LINK = "Replace the link by a file or a folder"
STALE_DIGEST = "the corpus changed after the report: run import again"


class ImportPlan:
    # Not a dataclass: that needs this module in sys.modules, and some callers load the file without it.
    def __init__(self, config, mode, command, reason, configured, tools):
        self.config, self.mode, self.command, self.reason = config, mode, command, reason
        self.configured, self.tools = configured, tools
        self.today: dict[str, list[str]] = {}  # kind -> lines
        self.changes: list[str] = []
        self.blocking: list[tuple] = []        # (Issue, action)
        self.after: list[str] = []
        self.writes: dict[str, bytes] = {}
        self.base: dict[str, str] = {}         # path -> SHA-256 of the file that the copy was made from
        self.digest = ""

    def block(self, name, rule, text, action):
        self.blocking.append((adr_lint.Issue(adr_lint.ERROR, name, rule, text), action))


def git_paths(root, *args) -> list[str]:
    result = subprocess.run(["git", "-C", str(root), *args], capture_output=True)
    if result.returncode:
        raise UsageError(f"git {args[0]} failed: {os.fsdecode(result.stderr).strip()}")
    return [os.fsdecode(name) for name in result.stdout.split(b"\0") if name]


def sha256(data) -> str:
    return hashlib.sha256(data).hexdigest()


def link_above(root, name) -> str | None:
    """The first part of the path `name` below `root` that is a symbolic link."""
    parts = Path(name).parts
    return next((part for part in ("/".join(parts[:n]) for n in range(1, len(parts) + 1))
                 if (Path(root) / part).is_symlink()), None)


def copy_repo(root, copy) -> tuple[dict, list]:
    """Copy each file that git shows. Return {path: SHA-256} of the files, and the symbolic links."""
    names = set(git_paths(root, "ls-files", "-z", "-co", "--exclude-standard")) | set(CLAUDE_FILES)
    base, links = {}, []
    for name in sorted(names):
        source, target = root / name, copy / name
        link = link_above(root, name)
        if link not in (None, name) or not (link or source.is_file()):
            continue
        make_folder(copy, target.parent)
        if link:
            os.symlink(os.readlink(source), target)
            links.append(name)
        else:
            shutil.copy2(source, target)
            base[name] = sha256(target.read_bytes())
    return base, links


def copy_changes(root, copy, base) -> dict:
    """{path: bytes} of each file of the copy that the repository does not hold in this form."""
    out = {}
    for folder, _dirs, files in os.walk(copy):
        for file in files:
            path = Path(folder) / file
            name = path.relative_to(copy).as_posix()
            if path.is_symlink():
                continue
            data = path.read_bytes()
            if base.get(name) != sha256(data) and not (
                    name not in base and (root / name).is_file() and (root / name).read_bytes() == data):
                out[name] = data
    return out


def detect_dir(root) -> str:
    for name in SETUP_DIRS:
        if any(path.name not in ("README.md", "CLAUDE.md") for path in (root / name).glob("*.md")):
            return name
    raise UsageError(f"no ADR folder was found ({', '.join(SETUP_DIRS)}): give --dir")


def import_settings(args) -> ImportPlan:
    import adr_overlap  # here, because the hook starts this file at each edit and no other command needs them
    import scaffold

    root = args.root
    tools = adr_overlap.find_tools(root, git_paths(root, "ls-files", "-z"))
    index = adr_overlap.index_tools(tools)
    if (root / CLAUDE_FILES[0]).is_file():
        c = corpus(root)
        mode, command = gate_mode(c), c.config["gate"].get("command")
        if args.dir or args.gate_mode not in (None, mode) or args.gate_command not in (None, command):
            raise UsageError(f"{CLAUDE_FILES[0]} already gives the folder and the gate mode {mode}: {REFRESH_MODE}")
        if not c.dir.is_dir():
            raise UsageError(f"the ADR folder {c.config['dir']} does not exist")
        return ImportPlan(c.config, mode, command, f"{CLAUDE_FILES[0]} records it", True, tools)
    try:
        folder = scaffold.normalize_dir(args.dir) if args.dir is not None else detect_dir(root)
    except scaffold.ScaffoldError as error:
        raise UsageError(str(error)) from error
    names = [path.name for path in (root / folder).glob("*.md")]
    if not names:
        raise UsageError(f"the folder {folder} holds no ADR")
    mode, reason = adr_overlap.propose_mode(tools)
    if args.gate_mode not in (None, mode):
        reason = f"--gate-mode gives it. The proposal was {mode}: {reason}"
    mode = args.gate_mode or mode
    command = None
    if mode == "repo":
        command = args.gate_command or (index[0].command if len(index) == 1 else None)
    dated = sum(adr_lib.prefix_of(name, "date") is not None for name in names)
    numbered = sum(adr_lib.prefix_of(name) is not None for name in names) - dated
    config = adr_lib._normalize_config({
        "dir": folder, "register": f"{folder}/README.md", "id_scheme": "date" if dated > numbered else "sequential",
        "gate": {"mode": mode, "deterministic": mode == "plugin+repo"}})
    plan = ImportPlan(config, mode, command, reason, False, tools)
    if mode == "repo" and command is None and len(index) > 1:
        plan.block(folder, "gate-command", f"the repository has {len(index)} index tools: "
                   + ", ".join(tool.command for tool in index),
                   "Give the command of the tool that owns the generated text, with --gate-command")
    return plan


def without_root(text, root) -> str:
    """The text with paths from the root, because the folder of the copy is gone when the person reads it."""
    return text.replace(f"{root}/", "").replace(str(root), ".")


def yaml_faults(root, names) -> list:
    """Each page whose frontmatter YAML cannot read. The parser of adr_lib accepts some of these pages."""
    out = []
    for name in names:
        front, _body = adr_lib.split_frontmatter((root / name).read_text(encoding="utf-8", errors="replace"))
        try:
            fault = None if front is None or isinstance(yaml.safe_load(front), dict) else "it holds no keys"
        except (yaml.YAMLError, ValueError) as error:  # ValueError: a date such as 2026-13-01
            fault = " ".join(str(error).split())
        if fault:
            out.append(adr_lint.Issue(adr_lint.ERROR, name, "yaml-valid", f"YAML cannot read the frontmatter: {fault}"))
    return out


def page_rules(root, config, mode) -> list:
    """The findings of adr_lint, called directly, so they also come in mode `repo`."""
    c = adr_lib.Corpus(root=root, config=config)
    try:
        found = adr_lint.lint(c)
    except Exception as error:  # a page of another tool can hold any value: the report names the fault and goes on
        return [adr_lint.Issue(adr_lint.ERROR, config["dir"], "page-rules", without_root(f"{type(error).__name__}: {error}", root))]
    out = []
    for issue in found:
        if mode == "repo" and issue.rule in REPO_RULES:
            continue
        text = "the generated block is not the text that the ADRs give" if "\n" in issue.message else issue.message
        out.append(replace(issue, file=config["dir"] if issue.file == "-" else f"{config['dir']}/{issue.file}",
                           message=text))
    return out


def import_step(copy, name, command, check=False) -> list:
    """Run 1 step on the copy. Return its findings, and a finding for a step that failed."""
    try:
        result = run_bounded(command, PLUGIN_ROOT, name, project=copy)
    except DataError as error:
        return [adr_lint.Issue(adr_lint.ERROR, name, "step", str(error))]
    output = without_root(result.stderr + "\n" + result.stdout, copy)
    issues = []
    if check:
        issues = [adr_lint.Issue(level, file, rule, message, int(line))
                  for level, file, line, rule, message in FINDING_RE.findall(output)]
        issues += [adr_lint.Issue("SKIP", name, "skip", line) for line in output.splitlines()
                   # The copy is not a project of Claude Code, so K-fresh can find no installed plugin. The steps
                   # wrote the generated files a moment ago.
                   if line.startswith("SKIP: ") and "K-fresh" not in line]
    if result.returncode and not (check and result.returncode == 1
                                  and any(issue.level == adr_lint.ERROR for issue in issues)):
        issues.append(adr_lint.Issue(adr_lint.ERROR, name, "step",
                                     step_error(output, check) or f"exit {result.returncode}"))
    return issues


def step_error(output, check) -> str:
    """The first error of a failed step, or its last line. An error of a step that writes can name its pages on
    the lines below it, up to an empty line or the next error."""
    lines = output.splitlines()
    first = next((n for n, line in enumerate(lines) if line.startswith("ERROR")), None)
    if first is None:
        return next((line for line in reversed(lines) if line.strip()), "")
    below = [] if check else [line.strip() for line in takewhile(
        lambda line: line.strip() and not line.startswith("ERROR"), lines[first + 1:])]
    return f"{lines[first].rstrip(':')}: {'; '.join(below)}" if below else lines[first]


def find_knowledge(root) -> Path:
    """Find the knowledge plugin as hooks/brain-hook.sh does: the project, then the main folder of a worktree."""
    projects = [str(root)]
    common = git_paths(root, "rev-parse", "--path-format=absolute", "--git-common-dir")[0].strip()
    if common.endswith("/.git") and common[:-5] != str(root):
        projects.append(common[:-5])
    project_options = [part for project in projects for part in ("--project", project)]
    done = subprocess.run([sys.executable, "-I", str(PLUGIN_ROOT / "scripts" / "plugin_finder.py"), "knowledge",
                           "scripts/knowledge.py", *project_options], capture_output=True, encoding="utf-8", errors="replace")
    if done.returncode == 1:
        raise UsageError("import needs the knowledge plugin for the general check: "
                         f"run claude plugin install knowledge@cc-plugins. Cause: {done.stdout.strip()}")
    if done.returncode != 0:
        raise UsageError("the search for the knowledge plugin is not complete, and import needs it for the general "
                         f"check: exit {done.returncode}: {' '.join(done.stderr.split())}")
    return Path(done.stdout.strip()) / "scripts" / "knowledge.py"


def knowledge_command(script, copy) -> list[str]:
    """knowledge.py needs jsonschema, which this process may not have, so it starts as in the hook."""
    plugin = next((folder for folder in script.parents if (folder / ".claude-plugin" / "plugin.json").is_file()),
                  script.parent)
    runner = [os.environ["ADR_PYTHON"]] if os.environ.get("ADR_PYTHON") else (
        ["uv", "run", "--quiet", "--directory", str(plugin)] if shutil.which("uv") else [sys.executable])
    return [*runner, str(script), "--root", str(copy), "check", "--graph", GRAPH]


def adr_names(c) -> list[str]:
    """The ADR pages of the active folder and the archive, also a page that the parser cannot read."""
    paths = list(c.dir.glob("*.md"))
    if c.archive is not None and c.archive.is_dir():
        paths += c.archive.rglob("*.md")
    return sorted({path.relative_to(c.root).as_posix() for path in paths
                   if path.name not in adr_lib.NON_ADR_BASENAMES and path.resolve() != c.register
                   and not adr_lib.is_generated_index(path)})


def adr_body(data) -> bytes:
    match = FRONTMATTER_BYTES_RE.match(data)
    return LINKS_BLOCK_RE.sub(b"", data[match.end():], count=1).rstrip(b"\r\n") if match else data


def front_values(front) -> dict:
    """The frontmatter with each scalar as its text."""
    try:
        values = yaml.load(front, Loader=yaml.BaseLoader)
    except yaml.YAMLError:
        try:
            values = adr_lib.load_frontmatter(front)
        except (adr_lib.FrontmatterError, ValueError):
            values = None
    return values if isinstance(values, dict) else {}


def yaml_comments(front) -> list[str]:
    """Each comment of the text: a `#` that is not in a token of YAML."""
    inside: set[int] = set()
    try:
        for token in yaml.scan(front):
            start = token.start_mark.index
            if isinstance(token, yaml.ScalarToken) and token.style in ("|", ">"):
                start = front.find("\n", start)  # the first line of a block scalar can hold a comment
            inside.update(range(start, token.end_mark.index))
    except yaml.YAMLError:
        pass  # the tokens before the fault stay
    out = []
    for match in re.finditer(r"(?:^|(?<=[ \t]))#[^\n]*", front, re.MULTILINE):
        if match.start() not in inside:
            out.append(match.group().strip())
    return out


def shown_value(values, key) -> str:
    return json.dumps(values[key], ensure_ascii=False) if key in values else "(none)"


def adr_changes(name, old, new) -> tuple[list[str], list[str]]:
    """What changes in 1 ADR: the lines of the report, and the link forms."""
    old_front, old_body = adr_lib.split_frontmatter(old.decode("utf-8", errors="replace"))
    new_front, new_body = adr_lib.split_frontmatter(new.decode("utf-8", errors="replace"))
    before, now = front_values(old_front or ""), front_values(new_front or "")
    lines = [f"{name}: {key}: {shown_value(before, key)} -> {shown_value(now, key)}"
             for key in [*before, *(key for key in now if key not in before)]
             if key not in before or key not in now or before[key] != now[key]]
    lost = Counter(yaml_comments(old_front or "")) - Counter(yaml_comments(new_front or ""))
    lines += [f"{name}: the YAML comment is lost: {text}" for text in lost.elements()]
    if LINKS_BLOCK_RE.search(new) and not LINKS_BLOCK_RE.search(old):
        lines.append(f"{name}: gets a LINKS block")
    elif LINKS_BLOCK_RE.findall(new) != LINKS_BLOCK_RE.findall(old):
        lines.append(f"{name}: the LINKS block changes")
    if adr_body(old) != adr_body(new):
        lines.append(f"{name}: the body changes")
    forms = [f"{name}: link-form: {key}: {a} -> {b}" for key in adr_lib.RELATIONS
             for a, b in zip(adr_lib.refs(before, key), adr_lib.refs(now, key)) if a != b]
    return lines or [f"{name}: only the form of the text changes"], forms


def register_findings(root, plan) -> list[str]:
    name = plan.config["register"]["path"]
    path = root / name
    if not path.is_file():
        return []
    text = path.read_text(encoding="utf-8", errors="replace")
    out = []
    if not text.startswith("---"):
        out.append(f"{name}: register-frontmatter: the register has no frontmatter")
    if plan.mode != "repo" and adr_index.block_of(text) is None:
        rows = [(number, line.strip()) for number, line in enumerate(text.splitlines(), 1)
                if re.match(r"\s*(?:\||[-*+]\s|\d+[.)]\s)", line) and re.search(r"[^\s(/|]+\.md\b", line)]
        if rows:
            out.append(f"{name}:{rows[0][0]}: register-own-list: the register has its own list or table of "
                       f"{len(rows)} rows, and the generated block repeats it: {rows[0][1]}")
    return out


def register_changes(name, old, new) -> list[str]:
    before, now = (adr_index.block_of(data.decode("utf-8", errors="replace")) for data in (old, new))
    lines = [f"{name}: gets frontmatter"] if new.startswith(b"---") and not old.startswith(b"---") else []
    if before != now:
        lines.append(f"{name}: " + ("gets the generated index block" if before is None else "the generated index block changes"))
    return lines or [f"{name}: changes"]


def migrate_command(root, plan) -> str:
    script = shlex.quote(str(PLUGIN_ROOT / "templates/verbatim/scripts/adr_migrate.py"))
    command = f"python3 {script} --repo-root {shlex.quote(str(root))} --frontmatter"
    if plan.configured or plan.config["dir"] == adr_lib.DEFAULT_CONFIG["dir"] and plan.config["id_scheme"] == "sequential":
        return command
    # adr_migrate.py reads docs/adr when the repository has no .claude/adr.json.
    config = json.dumps({"dir": plan.config["dir"], "register": plan.config["register"]["path"],
                         "id_scheme": plan.config["id_scheme"]})
    file = shlex.quote(str(Path(tempfile.gettempdir()) / "adr-import-config.json"))
    return f"printf %s {shlex.quote(config)} > {file} && {command} --config {file}"


def action_of(issue) -> str:
    key = re.search(r"`([^`]+)`", issue.message)
    named = f" `{key.group(1)}`" if key else ""
    if issue.rule in ("required-frontmatter", "schema-required"):
        return f"Add the value of{named}"
    if issue.rule == "schema-unknown-key":
        return f"Rename or remove the key{named}"
    if issue.rule == "yaml-valid" or issue.rule == "K-okf" and "no type" not in issue.message:
        return "Repair the frontmatter of the page"
    if issue.rule == "K-okf":
        return "Add the value of `type`"
    return issue.message


def write_refusals(root, plan, links, copy) -> None:
    """Block each path to write that git cannot show or undo, or that a symbolic link leads to."""
    tracked = set(git_paths(root, "ls-files", "-z"))
    ignored = set(git_ignored(root, CLAUDE_FILES))
    if subprocess.run(["git", "-C", str(root), "rev-parse", "-q", "--verify", "HEAD"], capture_output=True).returncode:
        changed = tracked  # no commit yet
    else:
        changed = {name for flags in (["HEAD"], ["--cached"])
                   for name in git_paths(root, "diff", "--no-ext-diff", "--name-only", "--relative", "-z", *flags)}
    for name in sorted(plan.writes):
        if name in changed:
            plan.block(name, "not-committed", "the file has a change that is not committed", "Commit the change")
        elif name not in tracked and name not in ignored and os.path.lexists(root / name):
            plan.block(name, "not-tracked", "the file exists and git does not track it",
                       "Commit the file, or move it")
        link = link_above(root, name)
        if link:
            plan.block(name, "symbolic-link", f"{link} is a symbolic link", REPLACE_LINK)
    for name in links:
        real = os.path.relpath(os.path.realpath(copy / name), copy)
        if any(path == real or path.startswith(f"{real}/") for path in plan.writes):
            plan.block(name, "symbolic-link", f"the path is a symbolic link to {real}, which import writes",
                       REPLACE_LINK)


def stop_links(copy, links, config, pages) -> list:
    """The links that stop the steps: an ADR page, and a link on a path of the steps that leaves the copy.
    Through the second one, a step would write into the repository."""
    import scaffold

    paths = [config["dir"], config["register"]["path"], *CLAUDE_FILES, *scaffold.VENDOR_DEST.values(), scaffold.GATE_DEST]
    return [name for name in links
            if name in pages or any(f"{name}/".startswith(f"{path}/") or f"{path}/".startswith(f"{name}/") for path in paths)
            and not Path(os.path.realpath(copy / name)).is_relative_to(copy)]


def import_plan(args) -> ImportPlan:
    root = args.root
    git_paths(root, "rev-parse", "--show-toplevel")
    plan = import_settings(args)
    script = find_knowledge(root)
    # realpath: macOS gives a temporary folder below a symbolic link.
    copy = Path(os.path.realpath(tempfile.mkdtemp(prefix="adr-import-")))
    try:
        plan.base, links = copy_repo(root, copy)
        fill_plan(root, copy, plan, links, script)
    finally:
        shutil.rmtree(copy, ignore_errors=True)
    return plan


def write_planned_setup(copy, config) -> None:
    """Write the configuration and the gate files into the copy. A stop of adopt writes none of them, and with no
    configuration the later steps would run on the default folder (PLAN-BUG-93)."""
    import scaffold

    scaffold.write_config(copy, config)
    tokens = {"DIR": config["dir"], "REGISTER": config["register"]["path"], "TODAY": ""}
    with redirect_stdout(io.StringIO()):
        scaffold.stage_gate(copy, config["gate"], tokens, verb="wrote")


def fill_plan(root, copy, plan, links, script) -> None:
    config, mode, folder = plan.config, plan.mode, plan.config["dir"]
    pages = adr_names(adr_lib.Corpus(root=copy, config=config))
    stops = stop_links(copy, links, config, pages)
    issues = [] if stops else yaml_faults(copy, pages)
    before = page_rules(copy, config, mode) + issues
    for name in stops:
        plan.block(name, "symbolic-link", "the path is a symbolic link, so the steps did not run", REPLACE_LINK)
    if not stops:
        adr_py = [sys.executable, str(PLUGIN_ROOT / "scripts" / "adr.py"), "--root", str(copy)]
        if not plan.configured:
            adopt = [sys.executable, str(PLUGIN_ROOT / "scripts" / "scaffold.py"), "--target", str(copy), "--dir", folder,
                     "--id-scheme", config["id_scheme"], "--adopt", "--gate-mode", mode, "--today", stamp()[:10]]
            issues += import_step(copy, "adopt", adopt + (["--gate-command", plan.command] if plan.command else []))
            if not (copy / CLAUDE_FILES[0]).is_file():
                write_planned_setup(copy, config)
        for step in ("upgrade", "regen"):
            issues += import_step(copy, step, [*adr_py, step])
        issues += page_rules(copy, config, mode)
        if mode != "repo":
            issues += import_step(copy, "adr.py check", [*adr_py, "check"], check=True)
        # With no registry or no manifest, a step failed, and the general check would name only that.
        if (copy / CLAUDE_FILES[1]).is_file() and (copy / folder / "manifest.md").is_file():
            issues += import_step(copy, "knowledge.py check", knowledge_command(script, copy), check=True)

    plan.writes = copy_changes(root, copy, plan.base)
    forms = []
    ignored = set(git_ignored(root, [name for name in plan.writes if name not in plan.base]))
    for name, new in sorted(plan.writes.items()):
        if not (root / name).is_file():
            plan.changes.append(f"{name}: new file" + (" (git ignores it, so the change for review does not show it)"
                                                       if name in ignored else ""))
            continue
        old = (root / name).read_bytes()
        if name in pages:
            lines, found = adr_changes(name, old, new)
            plan.changes += lines
            forms += found
            if adr_body(old) != adr_body(new):
                plan.block(name, "body-changed", "a step changes the body of the ADR",
                           "Do not apply. This is a fault of the plugin: report it")
        elif name == config["register"]["path"]:
            plan.changes += register_changes(name, old, new)
        else:
            plan.changes.append(f"{name}: changes")

    line = "{0.file}: {0.rule}: {0.message}".format
    plan.today = {"Bad stamps": [line(i) for i in before if i.rule == "generated-by"],
                  "The register": register_findings(root, plan),
                  "Link forms": forms,
                  "Schema gaps": [line(i) for i in before if i.rule != "generated-by"]}

    bare = [name for name in pages if (copy / name).is_file()
            and not FRONTMATTER_BYTES_RE.match((copy / name).read_bytes())]
    for name in bare:
        plan.block(name, "no-frontmatter", "the page has no frontmatter",
                   f"Run `{migrate_command(root, plan)}`, fill `area`, commit, then import again")
    seen = set()
    for issue in issues:
        if issue.file in bare and issue.rule in ("K-okf", "legacy-metadata"):
            continue
        # 1 fault of a page stops more than 1 step with the same text.
        key = (issue.level, "" if issue.rule == "step" else issue.file, action_of(issue))
        if key in seen:
            continue
        seen.add(key)
        if issue.level == adr_lint.ERROR:
            plan.blocking.append((issue, action_of(issue)))
        else:
            plan.after.append(line(issue))
    if mode == "repo":
        plan.after.insert(0, f"run `{plan.command}`" if plan.command else "run the index tool of the repository")
    write_refusals(root, plan, links, copy)
    plan.digest = import_digest(root, plan)


def git_ignored(root, names) -> list[str]:
    result = subprocess.run(["git", "-C", str(root), "check-ignore", "-z", "--stdin"], capture_output=True,
                            input=b"\0".join(os.fsencode(name) for name in names))
    return [os.fsdecode(name) for name in result.stdout.split(b"\0") if name]


def import_digest(root, plan) -> str:
    """The digest of the inputs. The path of a new file is not in it: the name of the log entry holds the time."""
    folder = plan.config["dir"]
    names = {name for name in plan.base if name.startswith(f"{folder}/")} | set(CLAUDE_FILES) | set(plan.writes)
    files = [[name, plan.base.get(name) or sha256((root / name).read_bytes())]
             for name in sorted(names) if (root / name).is_file()]
    return sha256(json.dumps([version(), folder, plan.mode, plan.command, files]).encode())


def print_lines(lines) -> None:
    print("\n".join(f"- {line}" for line in lines) or "none")


def print_part(title, lines) -> None:
    print(f"\n## {title}\n")
    print_lines(lines)


def print_blocking(plan) -> None:
    print("\n## Work for a person before the apply\n")
    actions: dict[str, list[str]] = {}
    for issue, action in plan.blocking:
        actions.setdefault(action, []).append(f"- {issue.file}: {issue.rule}: {issue.message}")
    for action, lines in actions.items():
        print("\n".join(lines) + f"\n  Action: {action}")
    if not actions:
        print("none")


def print_report(plan) -> None:
    import adr_overlap

    print(f"# Import report of {plan.config['dir']} (architecture {version()}, id scheme {plan.config['id_scheme']})")
    print("\n## Findings today")
    for kind, lines in plan.today.items():
        print(f"\n{kind}:")
        print_lines(lines)
    print_part("What will change", plan.changes)
    found = re.search(r"\$\{(\w+):-1\}", (PLUGIN_ROOT / "hooks" / "hooks.json").read_text("utf-8"))
    if found is None:
        raise UsageError("hooks/hooks.json of the plugin names no hook switch")
    switch = found[1]
    lines, values = [], set()
    for tool in plan.tools:
        value, reason = adr_overlap.switch_value(tool)
        values.add(value)
        command = f" (`{tool.command}`)" if tool.command not in tool.name and tool.command != tool.path else ""
        lines.append(f"{tool.path}:{tool.line}: {tool.kind}: {tool.name}{command}. "
                     f"{switch}{'=' + value if value else ''}: {reason}")
    if "0" in values:
        lines.append(f'To turn the hook of this plugin off, put this in `env` of .claude/settings.json: "{switch}": "0"')
    print_part("Tools that do the same job", lines)
    print_part("The proposed gate mode", [f"`{plan.mode}`" + (f" with the command `{plan.command}`" if plan.command else "")
                                          + f": {plan.reason}"])
    print_blocking(plan)
    print_part("Work for a person after the apply", plan.after)
    if plan.blocking:
        print(f"\napply: blocked by {len(plan.blocking)} findings")
    elif plan.writes:
        print(f"\ndigest: {plan.digest}")
    else:
        print("\nthe corpus is on the standard: nothing to change")


def write_files(root, writes, base) -> None:
    """Write each file, or none: after an error the old files are back."""
    for name in writes:
        if name in base and (root / name).is_file() and sha256((root / name).read_bytes()) != base[name]:
            raise DataError(STALE_DIGEST)
    # The copies are on the disk of the project before the first write, so to put a file back is 1 rename: it needs
    # no free space.
    kept = Path(tempfile.mkdtemp(prefix=".adr-import-", dir=root))
    old: dict[str, Path] = {}
    made: list[Path] = []
    done: list[str] = []
    failed: list[str] = []
    try:
        for name in writes:
            if (root / name).is_file():
                old[name] = kept / name
                old[name].parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(root / name, old[name])
        for name, data in writes.items():
            path = root / name
            made += [folder for folder in path.parents if not folder.exists()]
            done.append(name)
            write_bytes(root, path, data)
    except BaseException as error:
        for name in done:
            try:
                if name in old:
                    move(root, old[name], root / name)
                else:
                    remove_file(root, root / name, missing_ok=True)
            except (OSError, LinkRefused):  # go on: each other file still gets its old text
                # A write that failed keeps the old file, so there is nothing to put back.
                with suppress(OSError):
                    if name in old and (root / name).read_bytes() == old[name].read_bytes():
                        continue
                failed.append(name)
        for folder in sorted(set(made), key=lambda item: len(item.parts), reverse=True):
            with suppress(OSError):
                folder.rmdir()
        if failed:
            raise UsageError(f"import stopped ({error}), and these files are not as before: {', '.join(failed)}. "
                             f"The old text of each one is in {kept.name}, at the same path") from error
        raise
    finally:
        if not failed:
            shutil.rmtree(kept, ignore_errors=True)


def cmd_import(args) -> int:
    if args.digest and not args.apply:
        raise UsageError("--digest works only with --apply")
    if args.apply and not args.digest:
        print("ERROR: --digest is missing: run import, and give its digest. Nothing is written.", file=sys.stderr)
        return 1
    try:
        plan = import_plan(args)
        if not args.apply:
            print_report(plan)
            return 1 if plan.blocking else 0
        if args.digest != plan.digest:
            print(f"ERROR: {STALE_DIGEST}. Nothing is written.", file=sys.stderr)
            return 1
        if plan.blocking:
            print_blocking(plan)
            print("ERROR: a finding blocks the apply. Nothing is written.", file=sys.stderr)
            return 1
        try:
            write_files(args.root, plan.writes, plan.base)
        except DataError as error:
            print(f"ERROR: {error}. Nothing is written.", file=sys.stderr)
            return 1
    except OSError as error:
        raise UsageError(f"import stopped, and the files of the repository are as before: {error}") from error
    print("\n".join(f"wrote {name}" for name in sorted(plan.writes)))
    print_part("Work for a person after the apply", plan.after)
    print("\nNext: git diff (git status shows the new files)")
    return 0


def _day(value):
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise argparse.ArgumentTypeError(f"not a date YYYY-MM-DD: {value!r}")
    return value


def _positive(value):
    if not value.isdigit() or int(value) < 1:
        raise argparse.ArgumentTypeError(f"not a whole number of 1 or more: {value!r}")
    return int(value)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="adr.py", description=__doc__.split("\n\n")[0])
    parser.add_argument("--root", type=Path, default=Path.cwd())
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("init", "upgrade"):
        p = sub.add_parser(name)
        p.add_argument("--by")
        p.set_defaults(run=cmd_init if name == "init" else cmd_upgrade)
    p = sub.add_parser("new")
    p.add_argument("--title", required=True)
    p.add_argument("--area", required=True)
    p.add_argument("--map-area", choices=adr_lib.MAP_AREAS)
    p.add_argument("--description")
    p.add_argument("--lifecycle", choices=list(adr_lib.LIFECYCLES))
    p.add_argument("--parent-spec", dest="parent_spec")
    p.add_argument("--model-status", choices=adr_lib.MODEL_STATUSES)
    p.add_argument("--model-element")
    p.add_argument("--model-reason")
    p.add_argument("--evidence", action="append", default=[])
    p.add_argument("--id", help="the number of the new ADR, 1 to 9999; default: the next number")
    p.add_argument("--by")
    p.set_defaults(run=cmd_new)
    p = sub.add_parser("set")
    p.add_argument("key")
    p.add_argument("pairs", nargs="+")
    p.add_argument("--by")
    p.set_defaults(run=cmd_set)
    for name, remove in (("link", False), ("unlink", True)):
        p = sub.add_parser(name)
        p.add_argument("key")
        p.add_argument("field")
        p.add_argument("target")
        p.add_argument("--by")
        p.set_defaults(run=lambda a, r=remove: cmd_link(a, r))
    for name, run in (("remove", cmd_remove), ("resolve", cmd_resolve)):
        p = sub.add_parser(name)
        p.add_argument("key")
        p.add_argument("--by")
        p.set_defaults(run=run)
    p = sub.add_parser("map")
    p.set_defaults(run=cmd_map)
    p = sub.add_parser("pages")
    p.add_argument("--lifecycle", choices=list(adr_lib.LIFECYCLES))
    p.set_defaults(run=cmd_pages)
    p = sub.add_parser("required-areas")
    selection = p.add_mutually_exclusive_group(required=True)
    selection.add_argument("--set", nargs="+", choices=adr_lib.MAP_AREAS)
    selection.add_argument("--none", action="store_true")
    selection.add_argument("--clear", action="store_true")
    p.set_defaults(run=cmd_required_areas)
    p = sub.add_parser("regen")
    p.add_argument("--check", action="store_true")
    p.set_defaults(run=cmd_regen)
    p = sub.add_parser("check")
    p.add_argument("--strict", action="store_true")
    p.set_defaults(run=cmd_check)
    p = sub.add_parser("import", help="report what the plugin changes in an existing corpus, and write it "
                                      "with --apply")
    p.add_argument("--dir")
    p.add_argument("--gate-mode", choices=GATE_MODES)
    p.add_argument("--gate-command")
    p.add_argument("--apply", action="store_true")
    p.add_argument("--digest")
    p.set_defaults(run=cmd_import)
    p = sub.add_parser("log", help="list the log entries, newest first; with OPERATION TEXT, "
                                   "write 1 entry file in log/")
    p.add_argument("operation", nargs="?")
    p.add_argument("text", nargs="?")
    p.add_argument("--since", type=_day, metavar="YYYY-MM-DD")
    p.add_argument("--limit", type=_positive, metavar="N")
    p.add_argument("--by")
    p.set_defaults(run=cmd_log)
    return parser


# Each subcommand, and if it writes: a command that writes checks the bundle for a link first.
# `import` has a check of its own, with a rule for each path that it writes.
WRITES = {"init": True, "upgrade": True, "new": True, "set": True, "link": True, "unlink": True, "remove": True,
          "required-areas": True, "regen": lambda args: not args.check,
          "log": lambda args: args.operation is not None,
          "import": False, "resolve": False, "map": False, "pages": False, "check": False}
# The settings files that a command writes.
SETTINGS = {"init": CLAUDE_FILES[1:], "upgrade": CLAUDE_FILES[1:], "required-areas": CLAUDE_FILES[:1]}


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    args.root = args.root.resolve()
    try:
        by = getattr(args, "by", None)
        if by is not None and not adr_lib.is_actor(by):
            raise UsageError(f"--by {by!r} is not an actor: {adr_lib.ACTOR_FORMS}")
        writes = WRITES[args.command]
        if writes(args) if callable(writes) else writes:
            adr_lib.refuse_links(args.root, settings=SETTINGS.get(args.command, ()))
        gate_mode(corpus(args.root))
        return args.run(args)
    except (UsageError, adr_lib.CorpusError, adr_lib.FrontmatterError, yaml.YAMLError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2
    except (DataError, LinkRefused, OSError, UnicodeDecodeError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    import caller_folder
    caller_folder.enter(2)
    sys.exit(main())
