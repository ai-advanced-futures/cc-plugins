"""The file of the per-DPO descriptor: its one name, and the one loader its readers use (ADR-071).

`lib/dpo_descriptor.py materialize` writes `<dpo folder>/descriptor.yaml`. Every script and
hook that reads a descriptor goes through `load` (or `load_for_dpo`), which raises
DescriptorError, naming the path, when the file is missing. A reader never treats a
missing descriptor as an empty one.
"""
from __future__ import annotations

import json
from pathlib import Path

import yaml

try:
    from lib.dpo_path_resolver import DPONotFoundError, MultipleDPOFoldersError, resolve_dpo_dir
except ImportError:  # sibling-lib fallback when `lib/` is on sys.path directly
    from dpo_path_resolver import DPONotFoundError, MultipleDPOFoldersError, resolve_dpo_dir

DESCRIPTOR_NAME = "descriptor.yaml"
# The names of a descriptor in a mission made before this script. Only this module reads them.
LEGACY_NAMES = ("dpo-descriptor.yaml", "dpo-descriptor.json")
READ_ORDER = (DESCRIPTOR_NAME, *LEGACY_NAMES)


class DescriptorError(Exception):
    """A descriptor, a plan or a mission folder that cannot be used. The message names the file."""


def descriptor_path(dpo_dir) -> Path:
    return Path(dpo_dir) / DESCRIPTOR_NAME


def existing_file(dpo_dir) -> Path | None:
    """The descriptor file of a DPO folder: descriptor.yaml, else a file under an old name."""
    return next((Path(dpo_dir) / n for n in READ_ORDER if (Path(dpo_dir) / n).is_file()), None)


def load(path) -> dict:
    """The descriptor at `path`. Raise DescriptorError, naming the path, when it is missing,
    cannot be read, or is not a mapping. A `.json` file is read as JSON, any other as YAML."""
    path = Path(path)
    if not path.is_file():
        raise DescriptorError(
            f"no descriptor at {path}; run dpo_descriptor.py materialize for this DPO first")
    try:
        text = path.read_text(encoding="utf-8")
        data = json.loads(text) if path.suffix == ".json" else yaml.safe_load(text)
    except (OSError, UnicodeDecodeError, ValueError, yaml.YAMLError) as exc:
        raise DescriptorError(f"cannot read the descriptor {path}: {exc}".replace("\n", " ")) from exc
    if not isinstance(data, dict):
        raise DescriptorError(f"the descriptor {path} is not a mapping")
    return data


def load_for_dpo(mission_dir, dpo_index: int) -> dict:
    """The descriptor of DPO `dpo_index` of a mission. Raise DescriptorError when it is missing."""
    try:
        folder = resolve_dpo_dir(Path(mission_dir), dpo_index)
    except (DPONotFoundError, MultipleDPOFoldersError) as exc:
        raise DescriptorError(f"no descriptor for DPO {dpo_index}: {exc}") from exc
    return load(descriptor_path(folder))


def agent_refs(descriptor: dict) -> list[str]:
    """The agent refs the plan assigns to a DPO: `agents.primary`, `sequential` and
    `conditional`, each `{ref, ...}`. An old list of strings is read too."""
    agents = descriptor.get("agents") or {}
    if isinstance(agents, list):
        return [a for a in agents if isinstance(a, str)]
    if not isinstance(agents, dict):
        return []
    refs = []
    for tier in ("primary", "sequential", "conditional"):
        for item in agents.get(tier) or []:
            ref = item.get("ref") if isinstance(item, dict) else item
            if isinstance(ref, str) and ref:
                refs.append(ref)
    return refs
