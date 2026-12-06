"""The plugin map of mission-control: what each target plugin of this marketplace can do (ADR-067).

The data lives in `plugin-map/plugin-map-<MAP_VERSION>.json`, in the shape of the business-case map. This
module reads it and answers questions about it. It holds no map data of its own. Each plugin has:

- `min_version`: the floor of the plugin that the map was checked against.
- `graph` (`{name, save_script}`), when the plugin writes its results as a knowledge graph.
- `commands`: each command by its canonical name, with `route` (the agent or skill to dispatch,
  `<plugin>:<name>`), `coach_runs` (false for a command that only a person runs: the business-case key and
  meaning, its values copied for the commands both maps hold), `reads_from` (map commands whose results it
  reads through `inputs_from`; recorded, not yet passed) and `kinds` (the result kinds it writes). A command
  with a `kinds` list that is not empty writes a result file.

Standard library only.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

MAP_VERSION = "1.0.0"
SCHEMA = "mission-control-plugin-map/1"

_MAP_DIR = Path(__file__).resolve().parent.parent / "plugin-map"


def load() -> dict:
    m = json.loads((_MAP_DIR / f"plugin-map-{MAP_VERSION}.json").read_text(encoding="utf-8"))
    if m.get("schema") != SCHEMA:
        raise ValueError(f"plugin map schema must be {SCHEMA}")
    if m.get("version") != MAP_VERSION:
        raise ValueError(f"plugin map version must be {MAP_VERSION}")
    return m


def entry(m: dict, plugin: str) -> Optional[dict]:
    """The map entry of a plugin, or None when the plugin has none."""
    return m.get("plugins", {}).get(plugin)


def commands(m: dict) -> dict:
    """Every map command, by its canonical name, with its record."""
    return {name: spec for plugin in m.get("plugins", {}).values() for name, spec in plugin["commands"].items()}


def writes_result(m: dict, command: str) -> bool:
    spec = commands(m).get(command)
    return bool(spec and spec["kinds"])


def coach_runs(m: dict, command: str) -> bool:
    """False for a command that only a person runs (`coach_runs: false`); True for every other map command."""
    return bool(commands(m)[command].get("coach_runs", True))


def person_note(command: str) -> str:
    """The one line that says a command is a person's run, so mission-control does not dispatch it."""
    return (f"{command} is a person's run in the plugin map (coach_runs: false): mission-control does not "
            f"dispatch it; run it yourself, then go on.")


def result_commands(m: dict) -> list:
    """The commands that write a result file: the adopting commands of the standard that the map holds."""
    return sorted(name for name, spec in commands(m).items() if spec["kinds"])


def command_of(m: dict, name: str) -> Optional[str]:
    """The canonical command of a command name or a route, or None when the map has neither."""
    every = commands(m)
    if name in every:
        return name
    for command, spec in every.items():
        if spec["route"] == name:
            return command
    return None


def graph(m: dict, plugin: str) -> Optional[dict]:
    """The `graph` object of a plugin that writes a knowledge graph, or None."""
    return (entry(m, plugin) or {}).get("graph")


def generic_note(plugin: str) -> str:
    """The one line that says a plugin is dispatched with no contract."""
    return (f"{plugin} has no entry in the plugin map: mission-control dispatches it as a generic agent "
            f"and takes its return as the end of the run.")
