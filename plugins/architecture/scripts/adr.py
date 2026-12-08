#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
"""adr.py: the save code of the adr brain (standard section 8).

It imports the CI scripts from templates/verbatim/scripts, so the hook and the
CI copy run the same code (A15). Exit 0 on success, 1 on a data error, a failed
check, or a stale file, 2 on wrong input.
"""
from __future__ import annotations

import argparse
import io
import json
import os
import re
import secrets
import shlex
import signal
import subprocess
import sys
import tempfile
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timezone
from pathlib import Path

sys.dont_write_bytecode = True
PLUGIN_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PLUGIN_ROOT / "templates" / "verbatim" / "scripts"))
import yaml  # noqa: E402

import adr_index  # noqa: E402
import adr_lib  # noqa: E402
import adr_lint  # noqa: E402
import adr_migrate  # noqa: E402
import adr_new  # noqa: E402

GRAPH = "adr"
OPERATIONS = ("Setup", "Learn", "Forget", "Upgrade", "Migrate", "Report")
ID_PATTERNS = {"sequential": r"^\d{4}[-_].+\.md$", "date": r"^\d{4}-\d{2}-\d{2}-.+\.md$"}
GATE_MODES = ("plugin", "plugin+repo", "repo")
# The runtime files of the vendored copy that the vendored-drift warning compares (806 decision 7).
VENDORED_RUNTIME = {f"scripts/adr/{name}": f"scripts/{name}" for name in
                    ("adr_lib.py", "adr_new.py", "adr_index.py", "adr_lint.py", "adr_migrate.py")}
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


def log(c, operation, text, who) -> None:
    """Write 1 entry file `log/<YYYY-MM-DD>/<HHMMSS>-<4 hex>.md` (PLAN-STORY-928, ADR-0041).

    `log.md` is frozen and gets no line, so 2 branches that each write an entry make 2 file
    names, and git merges them with no conflict."""
    if c.archive is not None and c.archive.resolve() == (c.dir / LOG_DIR).resolve():
        raise UsageError(f"archive_dir is {LOG_DIR!r}: the log entry files and the archived ADRs "
                         f"cannot share 1 folder; rename archive_dir in .claude/adr.json")
    now = stamp()
    entry = f"* **{operation}**: {' '.join(text.split())}, by {who}, at {now}\n"
    day = c.dir / LOG_DIR / now[:10]
    day.mkdir(parents=True, exist_ok=True)
    clock = now[11:19].replace(":", "")
    while True:
        try:
            with (day / f"{clock}-{secrets.token_hex(2)}.md").open("x", encoding="utf-8", newline="\n") as handle:
                handle.write(entry)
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


def write_manifest(c) -> bool:
    path = c.dir / "manifest.md"
    fields = manifest_fields(c)
    if path.is_file():
        old = yaml.safe_load(adr_lib.split_frontmatter(path.read_text("utf-8"))[0])
        # Keep each key of the old manifest that the save code does not write, for example a
        # hand-set `cite_folders` (brain standard, section 6). The fields of the save code win.
        fields = {**old, **fields, "retired_ids": old.get("retired_ids") or []}
        if {k: v for k, v in old.items() if k != "generated"} == {k: v for k, v in fields.items() if k != "generated"}:
            return False
    head = yaml.safe_dump(fields, sort_keys=False, width=1000)
    path.write_text(f"---\n{head}---\n\n# The adr brain\n\nAsk with `/architecture:ask`. Learn with `/architecture:learn`.\n", encoding="utf-8")
    return True


def registry_add(root, path) -> bool:
    file = Path(root) / ".claude" / "knowledge.json"
    data = json.loads(file.read_text("utf-8")) if file.is_file() else {"graphs": {}}
    if data.setdefault("graphs", {}).get(GRAPH) == {"path": path}:
        return False
    data["graphs"][GRAPH] = {"path": path}
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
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


def run_vendored(root, name, *argv) -> subprocess.CompletedProcess:
    """Run a script of the vendored copy in `scripts/adr/`, as CI does (806 decisions 4 to 6)."""
    path = Path(root) / "scripts" / "adr" / name
    if not path.is_file():
        raise UsageError(f"gate mode plugin+repo needs scripts/adr/{name}: run /architecture:setup --refresh")
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    args = [sys.executable, str(path), *argv]
    # Rule 16: the child starts in its own process group, and the time limit stops the full group.
    with subprocess.Popen(args, cwd=str(root), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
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
            raise DataError(f"scripts/adr/{name} did not end in {VENDORED_TIMEOUT} s, so adr.py stopped it")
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


def repo_nav_files(c) -> dict:
    """The knowledge navigation files of `repo` mode (806 decision 9): no ADR page and no register."""
    context = adr_index.nav_context(c)
    cycles = adr_index.preflight(context)
    if cycles:
        raise DataError("superseded_by chain is a cycle: " + "; ".join(" -> ".join(cycle) for cycle in cycles))
    if not register_is_root_index(c):
        stop = adr_index.owner_index_stop(c)
        if stop:
            raise UsageError(stop)
    nav = adr_index.build_navigation(c, context, cycles)
    prefix = adr_index.corpus_prefix(c)
    drop = {f"{prefix}{path}" for path in context.by_path}
    if register_is_root_index(c):
        drop.add(rel(c.root, c.register))
    return {name: text for name, text in nav.files.items() if name not in drop}


def repo_regen(root) -> None:
    c = corpus(root)
    files = repo_nav_files(c)
    for name, _state in adr_index.stale_files(c, adr_index.Navigation(files=files, cycles=[])):
        path = c.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(files[name], encoding="utf-8")
    if register_is_root_index(c) and c.register.is_file():
        text = c.register.read_text("utf-8")
        if not text.startswith("---"):
            c.register.write_text(f"{adr_index.INDEX_FRONTMATTER}\n\n{text}", encoding="utf-8")
    if not (c.dir / "log.md").exists():
        (c.dir / "log.md").write_text("# Log\n", encoding="utf-8")
    for record in adr_index.nav_context(c).by_path.values():
        text = record.path.read_text("utf-8")
        if adr_index.LINKS_START in text:
            continue
        head, _body = adr_lib.split_frontmatter(text)
        if head is not None and has_link(yaml.safe_load(head)):
            block = f"{adr_index.LINKS_START}\n{adr_index.LINKS_END}\n"
            record.path.write_text(text.rstrip("\n") + "\n\n" + block, encoding="utf-8")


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
    return adr_lib.seed_register(c.register, c.dir, text, stamp()[:10])


def rewrite_generated_by(path, value) -> bool:
    """Rewrite only the `by:` line of a block `generated:` mapping, in place.

    Keep each other byte, also comments. Return False, and change nothing,
    when `by` is not a plain one-line scalar under a block mapping."""
    text = path.read_bytes().decode("utf-8")
    front, _body = adr_lib.split_frontmatter(text)
    try:
        root_node = yaml.compose(front)
    except yaml.YAMLError:
        return False
    if not isinstance(root_node, yaml.MappingNode):
        return False
    fields = [node for name, node in root_node.value if name.value == "generated"]
    if len(fields) != 1 or not isinstance(fields[0], yaml.MappingNode) or fields[0].flow_style:
        return False
    nodes = [node for name, node in fields[0].value if name.value == "by"]
    if len(nodes) != 1:
        return False
    node = nodes[0]
    if (not isinstance(node, yaml.ScalarNode) or node.style not in (None, "'", '"')
            or node.start_mark.line != node.end_mark.line):
        return False
    offset = text.index(front)
    start, end = offset + node.start_mark.index, offset + node.end_mark.index
    if start == end and text[start - 1:start] == ":":
        value = " " + value
    new = text[:start] + value + text[end:]
    candidate, _ = adr_lib.split_frontmatter(new)
    if (yaml.safe_load(candidate) or {}).get("generated", {}).get("by") != value:
        return False
    path.write_bytes(new.encode("utf-8"))
    return True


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
    path.write_bytes(text.encode("utf-8"))
    regen_write(root)


def save(root, path, meta, body, who) -> None:
    meta["generated"] = {"by": who, "at": stamp()}
    if meta.get("lifecycle") in adr_lib.OKF_STATUS_OF:
        meta["status"] = adr_lib.OKF_STATUS_OF[meta["lifecycle"]]
    path.write_text("---\n" + adr_lib.dump_frontmatter(meta) + "---\n" + body, encoding="utf-8")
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
        (c.dir / "log.md").write_text("# Log\n", encoding="utf-8")
        log(c, "Setup", f"made the bundle {rel(args.root, c.dir)}", actor(args))
    regen_write(args.root)
    write_manifest(c)
    registry_add(args.root, rel(args.root, c.dir))
    print(f"made {rel(args.root, c.dir)}")
    return 0


def cmd_upgrade(args) -> int:
    c = corpus(args.root)
    changes = []
    with redirect_stdout(io.StringIO()) as out:
        adr_migrate.migrate_lifecycle(c, apply=True)
    if not out.getvalue().startswith("0 ADRs"):
        changes.append("moved the ADR lifecycle to `lifecycle`")
    # relationship_corpus parses every path into a record (discover/discover_archived give Path
    # objects), and it also walks a nested archive folder that discover_archived does not. [inferred]
    for record in adr_lib.relationship_corpus(c).values():
        if record.source != "frontmatter":
            continue
        meta, body = load(record.path)
        before = dict(meta)
        # migrate_lifecycle walks discover()/discover_archived(), which drop a
        # register.exclude file; this record came from relationship_corpus, so it
        # still sees a legacy status here and moves it the same way (A14). [inferred]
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
        meta.setdefault("generated", {"by": "process:adr-upgrade", "at": f"{record.date or stamp()[:10]}T00:00:00Z"})
        if not meta.get("description"):
            meta["description"] = adr_lib.description_draft(body)
        updated = False
        if meta != before:
            record.path.write_text("---\n" + adr_lib.dump_frontmatter(meta) + "---\n" + body, encoding="utf-8")
            updated = True
        generated = meta.get("generated")
        if isinstance(generated, dict) and not adr_lib.is_actor(generated.get("by")):
            if rewrite_generated_by(record.path, f"adr/{version()}"):
                updated = True
            else:
                changes.append(f"kept {record.filename}: rewrite generated.by by hand")
        if updated:
            changes.append(f"updated {record.filename}")
    if seed(args.root):
        changes.append("added the register frontmatter")
    if not (c.dir / "log.md").exists():
        (c.dir / "log.md").write_text("# Log\n", encoding="utf-8")
        changes.append("added log.md")
    regen_write(args.root)
    if write_manifest(c):
        changes.append("wrote manifest.md")
    if registry_add(args.root, rel(args.root, c.dir)):
        changes.append("wrote the registry entry adr")
    if changes:
        log(c, "Upgrade", f"brought the corpus to the brain standard ({len(changes)} changes)", "process:adr-upgrade")
    print("\n".join(changes) if changes else "the corpus is on the standard: nothing to change")
    return 0


def cmd_new(args) -> int:
    if args.model_status is None and (args.model_element is not None or args.model_reason is not None):
        raise UsageError("--model-element and --model-reason require --model-status")
    argv = ["--title", args.title, "--area", args.area, "--repo-root", str(args.root)]
    if args.description:
        argv += ["--description", args.description]
    for key in ("lifecycle", "parent_spec", "map_area", "model_status", "model_element", "model_reason"):
        if getattr(args, key) is not None:
            argv += [f"--{key.replace('_', '-')}", getattr(args, key)]
    for evidence in args.evidence:
        argv += ["--evidence", evidence]
    with redirect_stdout(io.StringIO()) as out:
        code = _run_main(adr_new, argv)
    if code:
        return code
    path = Path(args.root) / out.getvalue().strip().splitlines()[-1]
    meta, body = load(path)
    save(args.root, path, meta, body, actor(args))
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
    path.unlink()
    manifest_path = c.dir / "manifest.md"
    front, body = adr_lib.split_frontmatter(manifest_path.read_text("utf-8"))
    data = yaml.safe_load(front)
    data["retired_ids"] = sorted(set(data.get("retired_ids") or []) | {path.stem})
    manifest_path.write_text("---\n" + yaml.safe_dump(data, sort_keys=False, width=1000) + "---\n" + body, encoding="utf-8")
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
    unmapped = []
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
        # Stage in the same folder, then replace the complete file. A failed
        # write leaves the old configuration in place and removes the stage.
        staged = None
        try:
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                             prefix=".adr-", suffix=".tmp", delete=False) as stream:
                staged = Path(stream.name)
                stream.write(json.dumps(raw, indent=2, ensure_ascii=False) + "\n")
                stream.flush()
                os.fsync(stream.fileno())
            staged.chmod(path.stat().st_mode & 0o777)
            os.replace(staged, path)
        finally:
            if staged is not None:
                staged.unlink(missing_ok=True)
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
    log(corpus(args.root), args.operation, args.text, actor(args))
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
    p = sub.add_parser("log", help="list the log entries, newest first; with OPERATION TEXT, "
                                   "write 1 entry file in log/")
    p.add_argument("operation", nargs="?")
    p.add_argument("text", nargs="?")
    p.add_argument("--since", type=_day, metavar="YYYY-MM-DD")
    p.add_argument("--limit", type=_positive, metavar="N")
    p.add_argument("--by")
    p.set_defaults(run=cmd_log)
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    args.root = args.root.resolve()
    try:
        by = getattr(args, "by", None)
        if by is not None and not adr_lib.is_actor(by):
            raise UsageError(f"--by {by!r} is not an actor: {adr_lib.ACTOR_FORMS}")
        gate_mode(corpus(args.root))
        return args.run(args)
    except (UsageError, adr_lib.CorpusError, adr_lib.FrontmatterError, yaml.YAMLError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2
    except (DataError, OSError, UnicodeDecodeError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
