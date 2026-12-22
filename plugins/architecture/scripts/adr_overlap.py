"""adr_overlap.py: find the tools of a repository that do the same job as this plugin (PLAN-STORY-807).

It reads files that git tracks, and it runs nothing. `adr.py import` calls it, and prints each tool with
the gate mode and the value of the hook switch that this module proposes.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

import yaml

INDEX, LINT, REVIEW, UNKNOWN, VENDORED = "index", "lint", "review lens", "unknown", "vendored copy"
# `adr` or `adrs` as a full part of a name. A quote of a shell command also ends a word.
WORD_RE = re.compile(r"(?:^|[-_:./\s\"'])adrs?(?=$|[-_:./\s\"'])", re.IGNORECASE)
INDEX_WORDS = {"index", "toc", "generate", "regen"}
LINT_WORDS = {"lint", "check", "validate", "test"}
REVIEW_WORDS = {"review", "lens", "adherence"}
MARKER_FILES = (".adr-dir", ".log4brains.yml")
VENDORED_LIB = "scripts/adr/adr_lib.py"
TARGET_FILES = (("Makefile", "make"), ("justfile", "just"))
SCRIPT_FOLDERS = ("scripts", "tools", "bin")
LOCK_FILES = (("pnpm-lock.yaml", "pnpm"), ("yarn.lock", "yarn"), ("bun.lockb", "bun"), ("bun.lock", "bun"))
TARGET_RE = re.compile(r"^@?([A-Za-z0-9_][^:=#\t]*?)\s*:(?![=:])")


@dataclass
class Tool:
    path: str
    line: int
    name: str
    kind: str
    command: str  # how a person runs the tool
    refs: set[str] = field(default_factory=set)  # what the tool is and what it runs
    edit_hook: bool = False


def has_word(text: str) -> bool:
    return WORD_RE.search(text) is not None


def words_of(text: str) -> set[str]:
    return set(re.split(r"[^a-z0-9]+", text.lower()))


def kind_of(*texts: str) -> str:
    """The kind of the first text that gives one. `adr:index:check` is a lint, because it checks the index."""
    for text in texts:
        if words_of(text) & LINT_WORDS:
            return LINT
        if words_of(text) & INDEX_WORDS:
            return INDEX
    return UNKNOWN


def line_of(text: str, pattern: str) -> int:
    match = re.search(pattern, text)
    return text.count("\n", 0, match.start()) + 1 if match else 1


def matches_edit(matcher: str) -> bool:
    if matcher == "*":
        return True
    try:
        return any(re.fullmatch(matcher, name) for name in ("Write", "Edit"))
    except re.error:
        return False


def scalar_lines(node) -> set[int]:
    """The line indexes of each scalar below a YAML node."""
    if isinstance(node, yaml.SequenceNode):
        return set().union(*(scalar_lines(item) for item in node.value))
    if isinstance(node, yaml.ScalarNode):
        # A block scalar ends at column 0 of the line after it.
        last = node.end_mark.line + (1 if node.end_mark.column else 0)
        return set(range(node.start_mark.line, last))
    return set()


class Finder:
    def __init__(self, root, tracked):
        self.root = Path(root)
        self.tracked = set(tracked)
        self.tools: list[Tool] = []
        self.manager = next((name for file, name in LOCK_FILES if file in self.tracked), "npm run")
        self.scripts = sorted(name for name in self.tracked
                              if name.split("/")[0] in SCRIPT_FOLDERS and has_word(PurePosixPath(name).name)
                              and not (VENDORED_LIB in self.tracked and name.startswith("scripts/adr/")))
        self.package = self.read_package()
        self.targets = {tool: self.read_targets(file) for file, tool in TARGET_FILES}

    def read(self, name) -> str:
        path = self.root / name
        if name not in self.tracked or path.is_symlink() or not path.is_file():
            return ""
        return path.read_text(encoding="utf-8", errors="replace")

    def read_package(self) -> dict[str, str]:
        try:
            scripts = json.loads(self.read("package.json") or "{}").get("scripts")
        except (ValueError, AttributeError):  # a file of the owner: a broken one gives no tool
            return {}
        return {k: v for k, v in scripts.items() if isinstance(v, str)} if isinstance(scripts, dict) else {}

    def refs_in(self, text: str) -> set[str]:
        """The scripts, the package scripts and the targets that a command runs."""
        end = r"(?=$|[\s\"'`;&|)])"
        found = {name for name in self.scripts
                 if re.search(rf"(?:^|[\s/\"'`=]){re.escape(PurePosixPath(name).name)}{end}", text)}
        found |= {f"package:{name}" for name in self.package
                  if re.search(rf"\b(?:pnpm|yarn|bun|npm)(?:\s+run)?\s+{re.escape(name)}{end}", text)}
        return found | {f"{tool}:{name}" for tool, targets in self.targets.items() for _line, name, _body in targets
                        if re.search(rf"\b{tool}\s+{re.escape(name)}{end}", text)}

    def add(self, path, line, name, kind, command, body="", own=None, edit_hook=False) -> None:
        refs = self.refs_in(body) | {own or f"{path}:{line}"}
        self.tools.append(Tool(path, line, name, kind, command, refs, edit_hook))

    def package_scripts(self) -> None:
        text = self.read("package.json")
        for name, body in self.package.items():
            if has_word(name) or has_word(body):
                line = line_of(text, re.escape(json.dumps(name, ensure_ascii=False)) + r"\s*:")
                self.add("package.json", line, name, kind_of(name, body), f"{self.manager} {name}",
                         body, f"package:{name}")

    def read_targets(self, file) -> list[tuple[int, str, str]]:
        """Each target of a Makefile or a justfile, as (line, name, commands)."""
        found: list[tuple[int, str, list[str]]] = []
        for number, line in enumerate(self.read(file).splitlines(), 1):
            match = TARGET_RE.match(line)
            if match:
                found.append((number, match.group(1).split()[0], [line[match.end():]]))
            elif found and line[:1].isspace():
                found[-1][2].append(line)
        return [(number, name, "\n".join(lines)) for number, name, lines in found]

    def target_tools(self) -> None:
        for file, tool in TARGET_FILES:
            for number, name, body in self.targets[tool]:
                if has_word(name) or has_word(body):
                    self.add(file, number, name, kind_of(name, body), f"{tool} {name}", body, f"{tool}:{name}")

    def script_files(self) -> None:
        for path in self.scripts:
            name = PurePosixPath(path).name
            self.add(path, 1, name, kind_of(name), path, own=path)

    def yaml_commands(self, file, keys) -> None:
        """Each line of the values of `keys`: `run` of a workflow, `entry` and `args` of pre-commit."""
        text = self.read(file)
        try:
            node = yaml.compose(text)
        except yaml.YAMLError:  # a file of the owner: a broken one gives no tool
            return
        found: set[int] = set()
        stack = [node]
        while stack:
            node = stack.pop()
            if isinstance(node, yaml.SequenceNode):
                stack += node.value
            elif isinstance(node, yaml.MappingNode):
                for key, value in node.value:
                    if key.value in keys:
                        found |= scalar_lines(value)
                    else:
                        stack.append(value)
        lines = text.splitlines()
        for index in sorted(found):
            line = re.sub(rf"^(?:-\s+)?(?:(?:{'|'.join(keys)}):\s*)?", "", lines[index].strip())
            if has_word(line) and not line.startswith("#"):
                self.add(file, index + 1, line, kind_of(line), line, line)

    def hooks(self) -> None:
        text = self.read(".claude/settings.json")
        try:
            events = json.loads(text or "{}").get("hooks")
        except (ValueError, AttributeError):  # a file of the owner: a broken one gives no tool
            return
        for event, groups in (events.items() if isinstance(events, dict) else ()):
            for group in (groups if isinstance(groups, list) else ()):
                if not isinstance(group, dict):
                    continue
                matcher = str(group.get("matcher") or "*")
                edits = event in ("PreToolUse", "PostToolUse") and matches_edit(matcher)
                for hook in group.get("hooks") or ():
                    command = hook.get("command") if isinstance(hook, dict) else None
                    if isinstance(command, str) and has_word(command):
                        line = line_of(text, re.escape(json.dumps(command, ensure_ascii=False)))
                        self.add(".claude/settings.json", line, f"{event} {matcher}: {command}",
                                 kind_of(command), command, command, edit_hook=edits)

    def claude_files(self) -> None:
        for name in sorted(self.tracked):
            match = re.fullmatch(r"\.claude/(?:skills/([^/]+)/SKILL|(commands|agents)/([^/]+))\.md", name)
            label = (match.group(1) or match.group(3)) if match else ""
            if match and has_word(label):
                kind = REVIEW if words_of(label) & REVIEW_WORDS else kind_of(label)
                command = name if match.group(2) == "agents" else f"/{label}"
                self.add(name, 1, label, kind, command, self.read(name))

    def find(self) -> list[Tool]:
        """The order gives the command of a tool: a package script, a target, then a file."""
        if VENDORED_LIB in self.tracked:
            self.add(VENDORED_LIB, 1, "scripts/adr", VENDORED, "")
        self.package_scripts()
        self.target_tools()
        self.script_files()
        for name in sorted(self.tracked):
            if re.fullmatch(r"\.github/workflows/[^/]+\.yml", name):
                self.yaml_commands(name, ("run",))
        self.yaml_commands(".pre-commit-config.yaml", ("entry", "args"))
        self.hooks()
        self.claude_files()
        for name in MARKER_FILES:
            if name in self.tracked:
                self.add(name, 1, name, UNKNOWN, "")
        return self.tools


def find_tools(root, tracked) -> list[Tool]:
    return Finder(root, tracked).find()


def index_tools(tools) -> list[Tool]:
    """The different `index` tools. 2 tools with 1 ref in common are 1 tool, and the first one stays."""
    groups: list[tuple[Tool, set[str]]] = []
    for tool in tools:
        if tool.kind != INDEX:
            continue
        same = [group for group in groups if group[1] & tool.refs]
        if not same:
            groups.append((tool, set(tool.refs)))
            continue
        same[0][1].update(tool.refs, *(refs for _first, refs in same[1:]))
        groups = [group for group in groups if group not in same[1:]]
    return [tool for tool, _refs in groups]


def propose_mode(tools) -> tuple[str, str]:
    """The gate mode and its reason. The first match wins."""
    if any(tool.kind == VENDORED for tool in tools):
        return "plugin+repo", f"the repository has a vendored copy of this plugin ({VENDORED_LIB})"
    index = index_tools(tools)
    if index:
        names = ", ".join(f"{tool.path}:{tool.line} {tool.name}" for tool in index)
        return "repo", f"the repository has its own index tool ({names})"
    return "plugin", "the repository has no index tool and no vendored copy"


def switch_value(tool) -> tuple[str | None, str]:
    """The value of the hook switch of this plugin for 1 tool, and its reason."""
    if tool.kind == REVIEW:
        return None, "no switch: /architecture:check runs only when a person or a skill calls it"
    if tool.kind == UNKNOWN:
        return None, ("no value yet: read the tool. Use 0 when it checks the ADR files at each edit, else 1"
                      if tool.edit_hook else "no value yet: read the tool")
    if tool.edit_hook and tool.kind == LINT:
        return "0", "both hooks check each edit"
    return "1", "the gate mode already gives each file 1 owner"
