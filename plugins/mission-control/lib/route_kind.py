# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml"]
# ///
"""The kind of each route of a DPO: an agent or a skill of an installed plugin (ADR-072).

A route is `plugin:name`. The kind decides the tool that starts it: the session starts an agent
with the Agent tool, and `dpo-worker` runs a skill with the Skill tool. The plan can set `kind`
on an item of `plugin_skills_to_invoke`. This script checks it against the installed plugins.

- An agent matches when an `agents/*.md` of the plugin has a frontmatter `name` equal to `name`
  or to `plugin:name`, else when the file stem equals `name`.
- A skill matches the same way over `skills/*/SKILL.md` (the folder name is the stem) and
  `commands/*.md`.
- A plan item can name a command of the plugin map. It is checked as the map's route.
- A DPO that names no route is a planned native DPO only with a mark: `primary_fallback` is
  NATIVE_FALLBACK, or its `source` is one of NATIVE_SOURCES.

The plugin folders come from `<root>/.mission-tmp/plugin-paths.json`, the list that the discovery
writes. A folder belongs to the plugin that its `.claude-plugin/plugin.json` names, else to the
plugin of its folder name.

Command line (exit 0 clean; 1 with one `ERROR: <problem>` line on stderr for each problem; 2 usage or an unknown caller folder):
  route_kind.py --root <root> resolve <route>
  route_kind.py --root <root> check  --mission-dir <dir> --dpo <N> [--plugin-paths F]
  route_kind.py --root <root> layers --mission-dir <dir> --dpo <N> [--plugin-paths F] [--claude-home D]

`layers` reads the depth setting from the environment, then from the `env` object of
`<root>/.claude/settings.local.json`, `<root>/.claude/settings.json` and `<claude home>/settings.json`.
No value means DEFAULT_DEPTH.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

import yaml

if __name__ == "__main__":
    sys.dont_write_bytecode = True  # the imports write no cache file into the plugin folder

try:
    from lib import descriptor_file, plugin_map
except ImportError:  # sibling-lib fallback when `lib/` is on sys.path directly
    import descriptor_file  # type: ignore[no-redef]
    import plugin_map  # type: ignore[no-redef]

KINDS = ("agent", "skill")
DEFAULT_DEPTH = 3
DEPTH_ENV = "CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH"
NATIVE_FALLBACK = "direct execution (Claude)"
NATIVE_SOURCES = ("remediation", "standard_injection")
AGENT_TIERS = ("primary", "sequential", "conditional")
SPAWN_TOOLS = ("Agent", "Task")
SKILL_SPAWN_TEXT = ("subagent_type", "Agent(", "Task(")
PLUGIN_PATHS = Path(".mission-tmp") / "plugin-paths.json"


# ─── the installed plugins ────────────────────────────────────────────


def read_plugin_paths(path) -> list[Path]:
    """The plugin folders of the discovery's list. A missing or unreadable list gives []."""
    try:
        paths = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValueError):
        return []
    return [Path(str(p)) for p in paths] if isinstance(paths, list) else []


def plugin_folder(plugin: str, plugin_dirs: list) -> Path | None:
    """The folder of `plugin`: its manifest names it, else its folder name is the plugin's name."""
    for folder in map(Path, plugin_dirs):
        try:
            name = json.loads((folder / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8")).get("name")
        except (OSError, UnicodeDecodeError, ValueError, AttributeError):
            name = None
        if plugin in (name, folder.name):
            return folder
    return None


def _frontmatter(path: Path) -> tuple[dict, str]:
    """(frontmatter, text) of a markdown file. No frontmatter, or one that does not parse, is {}."""
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return {}, ""
    match = re.match(r"---\r?\n(.*?)\r?\n---\r?\n", text, re.DOTALL)
    if not match:
        return {}, text
    try:
        data = yaml.safe_load(match.group(1))
    except yaml.YAMLError:
        return {}, text
    return (data if isinstance(data, dict) else {}), text


def _match(files: list[tuple[Path, str]], plugin: str, name: str) -> Path | None:
    """The first file whose frontmatter `name` is `name` or `plugin:name`, else whose stem is `name`."""
    for path, _stem in files:
        if _frontmatter(path)[0].get("name") in (name, f"{plugin}:{name}"):
            return path
    return next((path for path, stem in files if stem == name), None)


def _agent_spawns(path: Path) -> str:
    meta, _ = _frontmatter(path)
    if "tools" not in meta:
        return "yes"
    tools = meta["tools"]
    if isinstance(tools, str):
        items = re.split(r",(?![^(]*\))", tools)  # a comma inside parentheses is part of one tool
    elif isinstance(tools, list):
        items = [str(t) for t in tools]
    else:
        items = []
    for item in (i.strip() for i in items):
        if item in SPAWN_TOOLS or item.startswith(tuple(f"{t}(" for t in SPAWN_TOOLS)):
            return "yes"
    return "no"


def _skill_spawns(path: Path) -> str:
    _, text = _frontmatter(path)
    return "yes" if any(s in text for s in SKILL_SPAWN_TEXT) else "unknown"


def _split(route: str) -> tuple[str, str]:
    plugin, sep, name = str(route).partition(":")
    if not sep or not plugin or not name:
        raise ValueError(f"{route!r} is not a route: a route is plugin:name")
    return plugin, name


def _map_route(route: str) -> str:
    """The map's route when `route` is a command name of the plugin map, else `route`."""
    m = plugin_map.load()
    command = plugin_map.commands(m).get(route)
    return command["route"] if command else route


def resolve(route: str, plugin_dirs: list) -> dict:
    """Where `route` is in the installed plugins, and whether it starts subagents."""
    plugin, name = _split(_map_route(route))
    kinds: list[str] = []
    found: dict = {"route": route, "plugin": plugin, "kinds": kinds, "agent_file": None, "skill_file": None,
             "installed": False, "spawns": "unknown"}
    folder = plugin_folder(plugin, plugin_dirs)
    if folder is None:
        return found
    found["installed"] = True
    agent = _match([(p, p.stem) for p in sorted((folder / "agents").glob("*.md"))], plugin, name)
    skills = [(p, p.parent.name) for p in sorted((folder / "skills").glob("*/SKILL.md"))]
    skills += [(p, p.stem) for p in sorted((folder / "commands").glob("*.md"))]
    skill = _match(skills, plugin, name)
    if agent:
        found["kinds"].append("agent")
        found["agent_file"] = str(agent)
    if skill:
        found["kinds"].append("skill")
        found["skill_file"] = str(skill)
    found["spawns"] = _agent_spawns(agent) if agent else _skill_spawns(skill) if skill else "unknown"
    return found


# ─── a DPO's routes ───────────────────────────────────────────────────


def routes(descriptor: dict) -> list[tuple[str, str | None]]:
    """(route, declared kind) of each item of `plugin_skills_to_invoke` that names a route.
    An item is an object with `skill` (and perhaps `kind`), or a plain string (an old plan)."""
    found = []
    for item in descriptor.get("plugin_skills_to_invoke") or []:
        ref = item.get("skill") if isinstance(item, dict) else item
        declared = item.get("kind") if isinstance(item, dict) else None
        if isinstance(ref, str) and ":" in ref:
            found.append((ref, declared))
    return found


def is_native(descriptor: dict) -> bool:
    """A planned native DPO: it names no route, and it carries the fallback mark or a native source."""
    if routes(descriptor):
        return False
    agents = descriptor.get("agents")
    fallback = {descriptor.get("primary_fallback")}
    if isinstance(agents, dict):
        fallback.add(agents.get("primary_fallback"))
    return NATIVE_FALLBACK in fallback or descriptor.get("source") in NATIVE_SOURCES


def kind_of(route: str, declared: str | None, plugin_dirs: list) -> tuple[str | None, str | None, str | None]:
    """(kind, "plan" or "resolved", None), or (None, None, problem) when the route has no one kind."""
    found = resolve(route, plugin_dirs)
    kinds = found["kinds"]
    if not found["installed"]:
        return None, None, f"{route}: plugin {found['plugin']} is not installed"
    if not kinds:
        return None, None, f"{route}: not found in plugin {found['plugin']}"
    if declared is not None:
        if declared in kinds:
            return declared, "plan", None
        return None, None, f"{route}: the plan says {declared}, the installed plugin has {' and '.join(kinds)}"
    if len(kinds) > 1:
        return None, None, f"{route}: it is both an agent and a skill; set kind in the plan"
    return kinds[0], "resolved", None


def check(descriptor: dict, plugin_dirs: list) -> list[str]:
    """One problem line for each route that has no one kind. [] is clean."""
    named = routes(descriptor)
    if not named and not is_native(descriptor):
        return [f"DPO {descriptor.get('dpo_index', '?')} names no route, and it is not a planned native DPO"]
    agents = _g1 if isinstance(_g1 := descriptor.get("agents"), dict) else {}
    problems = []
    for route, declared in named:
        kind, _source, problem = kind_of(route, declared, plugin_dirs)
        if problem:
            problems.append(problem)
            continue
        if declared is None:
            continue
        for tier in AGENT_TIERS:
            for item in agents.get(tier) or []:
                said = item.get("type") if isinstance(item, dict) else None
                if isinstance(item, dict) and item.get("ref") == route and said and said != kind:
                    problems.append(f"{route}: agents.{tier} says {said}, plugin_skills_to_invoke says {kind}")
    return problems


# ─── the depth setting ────────────────────────────────────────────────


def _depth(raw, source: str) -> int:
    text = "" if isinstance(raw, bool) else str(raw).strip()
    if not re.fullmatch(r"[1-9]", text):
        raise ValueError(f"{DEPTH_ENV} is {raw!r} in {source}; it must be a whole number from 1 to 9")
    return int(text)


def depth_setting(env, settings_files: list) -> tuple[int, str]:
    """(value, source) of the depth setting: the environment first, then the `env` object of each
    settings file in the order given. ValueError when the value is not a whole number from 1 to 9."""
    if DEPTH_ENV in env:
        return _depth(env[DEPTH_ENV], "the environment"), "the environment"
    for path in map(Path, settings_files):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, ValueError):
            continue
        block = data.get("env") if isinstance(data, dict) else None
        if isinstance(block, dict) and DEPTH_ENV in block:
            return _depth(block[DEPTH_ENV], str(path)), str(path)
    return DEFAULT_DEPTH, "the default"


def layers(descriptor: dict, plugin_dirs: list, depth: int, source: str = "the default") -> list[dict]:
    """For each route: the layers it needs, and whether the depth setting gives them."""
    out = []
    for route, declared in routes(descriptor):
        kind, _src, _problem = kind_of(route, declared, plugin_dirs)
        found = resolve(route, plugin_dirs)
        if kind == "agent":
            spawns = _agent_spawns(Path(found["agent_file"]))
        elif kind == "skill":
            spawns = _skill_spawns(Path(found["skill_file"]))
        else:
            spawns = "unknown"
        # The session starts an agent on layer 1; dpo-worker runs a skill on layer 1, so what the
        # skill starts is on layer 2 and needs one more layer below it (dispatch design, part 4).
        needs_min = 1 if spawns != "yes" else 3 if kind == "skill" else 2
        ok = needs_min <= depth
        problem = None if ok else (f"{route}: it starts subagents and needs {needs_min} layers; "
                                   f"the depth setting is {depth} ({source})")
        out.append({"route": route, "kind": kind, "needs_min": needs_min, "spawns": spawns, "ok": ok,
                    "problem": problem})
    return out


# ─── command line ─────────────────────────────────────────────────────


def _fail(problems: list) -> int:
    for problem in problems:
        sys.stderr.write(f"ERROR: {' '.join(str(problem).split())}\n")
    return 1 if problems else 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="route_kind", description=__doc__.splitlines()[0])
    parser.add_argument("--root", required=True, type=Path, help="the project root")
    sub = parser.add_subparsers(dest="op", required=True)
    r = sub.add_parser("resolve", help="where a route is in the installed plugins")
    r.add_argument("route")
    r.add_argument("--plugin-paths", type=Path, help="default: <root>/.mission-tmp/plugin-paths.json")
    for op in ("check", "layers"):
        p = sub.add_parser(op)
        p.add_argument("--mission-dir", required=True, type=Path)
        p.add_argument("--dpo", required=True, type=int)
        p.add_argument("--plugin-paths", type=Path, help="default: <root>/.mission-tmp/plugin-paths.json")
        if op == "layers":
            p.add_argument("--claude-home", type=Path, default=Path.home() / ".claude")
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return 2 if exc.code else 0
    dirs = read_plugin_paths(args.plugin_paths or args.root / PLUGIN_PATHS)
    if args.op == "resolve":
        try:
            found = resolve(args.route, dirs)
        except ValueError as exc:
            sys.stderr.write(f"ERROR: {exc}\n")
            return 2
        print(json.dumps(found))
        _kind, _source, problem = kind_of(args.route, None, dirs) if not found["kinds"] else (None, None, None)
        return _fail([problem] if problem else [])
    try:
        descriptor = descriptor_file.load_for_dpo(args.root / args.mission_dir, args.dpo)
    except descriptor_file.DescriptorError as exc:
        return _fail([exc])
    if args.op == "check":
        problems = check(descriptor, dirs)
        print(json.dumps({"dpo_index": args.dpo, "problems": problems}))
        return _fail(problems)
    claude = args.root / ".claude"
    try:
        depth, source = depth_setting(os.environ, [claude / "settings.local.json", claude / "settings.json",
                                                   args.claude_home / "settings.json"])
    except ValueError as exc:
        return _fail([exc])
    rows = layers(descriptor, dirs, depth, source)
    print(json.dumps({"dpo_index": args.dpo, "depth": depth, "source": source, "layers": rows}))
    return _fail([r["problem"] for r in rows if r["problem"]])


if __name__ == "__main__":
    import caller_folder
    caller_folder.enter(2)
    sys.exit(main())
