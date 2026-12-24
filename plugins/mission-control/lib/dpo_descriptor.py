# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6", "jsonschema>=4.17"]
# ///
"""The per-DPO descriptor: its one writer, its one file name, and its one loader (ADR-071).

The plan YAML holds the data of each DPO. `materialize` copies a plan entry into
`<dpo folder>/descriptor.yaml`, so the scripts, hooks and agents of a DPO read one file.

usage: uv run --quiet --directory "<plugin root>" "<plugin root>/lib/dpo_descriptor.py" materialize \
           --plan <plan file> --mission-dir <mission folder> (--dpo N | --all)
       uv run --quiet --directory "<plugin root>" "<plugin root>/lib/dpo_descriptor.py" add-outputs \
           --mission-dir <mission folder> --dpo N [--plan <plan file>] --path <file> [--path <file> ...]

`materialize` takes the plan entry whose `id` is N, writes `id` as `dpo_index`, and adds
`outputs: []` when the plan has none. It stops only on what a reader needs (`_reader_problem`):
a whole-number id, and the shape of `agents` and of the skill lists. A type outside the 12 DPO
types, and any other problem against `schemas/dpo-descriptor.schema.yaml`, is a `WARN:` line,
and the file is still written. An item of the plan's `outputs` that is not an absolute path
is left out, with a `WARN:` line. An empty type is a missing type. Each file is written in one step. The DPO folder is
the one that exists, else `dpo-N`, the path that the prompts use. The file lists the keys
that came from the plan in `plan_fields`. A second run writes the plan entry again, so a
field the re-plan removed is gone and a list the re-plan changed is the new list. It keeps
only the keys of STAGE_OWNED, and only when the file still holds the same DPO (`_same_dpo`).
A file under an old name (from a mission made before this script, see
`descriptor_file.LEGACY_NAMES`) gives its stage-owned keys the same way.

`add-outputs` is how the actor that does a DPO's work records its `outputs`, the stage-owned
key that the I-17 gate reads. It makes each path absolute (from the current folder), refuses a
path that is not a file, and adds each one the list does not hold yet, in order. With no
descriptor it runs `materialize` for the DPO first when it has `--plan`, and stops otherwise.
That branch was made for team mode, which skipped Phase A. Team mode is off; the branch has
no caller on the execute path. It prints {"dpo_index": N, "path": P, "outputs": [...]}.

The answer of `materialize` is one JSON object on stdout: {"descriptors": [{"dpo_index": N, "path": P}, ...]}.
Exit 0 ok, perhaps with `WARN: <message>` lines on stderr. Exit 1 for a data error, with one
`ERROR: <message>` line on stderr, and no file written. Exit 2 for wrong arguments.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import yaml  # noqa: E402

if __name__ == "__main__":
    sys.dont_write_bytecode = True  # the imports write no cache file into the plugin folder

from atomic_write import atomic_write_text  # noqa: E402
from descriptor_file import (  # noqa: E402
    DESCRIPTOR_NAME,
    DescriptorError,
    descriptor_path,
    existing_file,
    load,
)
from mission_state import VALID_DPO_TYPES  # noqa: E402
from dpo_path_resolver import (  # noqa: E402
    DPONotFoundError,
    MultipleDPOFoldersError,
    canonical_dpo_dir,
    resolve_dpo_dir,
)

SCHEMA_FILE = Path(__file__).resolve().parent.parent / "schemas" / "dpo-descriptor.schema.yaml"
MISSION_FOLDER = re.compile(r"^\.mission-\d{3}$")
AGENT_TIERS = ("primary", "sequential", "conditional")
SKILL_LISTS = ("plugin_skills_to_invoke", "plugin_skills_to_skip")
# The keys a stage writes into the descriptor, and who writes each. A second run keeps them.
STAGE_OWNED = {
    "outputs": "the actor that does the DPO's work, with `add-outputs` (agents/planner.md, Output "
               "Declaration Discipline); the I-17 gate of lib/lifecycle_runner.py reads it",
}
# The plan field that names a DPO. The first one the plan entry sets is its identity.
IDENTITY_FIELDS = ("name", "title", "objective", "pathway")


# ─── writing ──────────────────────────────────────────────────────────


def _plan_entries(plan: Path) -> dict[int, dict]:
    try:
        data = yaml.safe_load(plan.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise DescriptorError(f"no plan at {plan}") from exc
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as exc:
        raise DescriptorError(f"cannot read the plan {plan}: {exc}".replace("\n", " ")) from exc
    dpos = data.get("dpos") if isinstance(data, dict) else None
    if not isinstance(dpos, list):
        raise DescriptorError(f"the plan {plan} has no `dpos` list")
    entries: dict[int, dict] = {}
    for position, entry in enumerate(dpos, start=1):
        dpo_id = entry.get("id") if isinstance(entry, dict) else None
        if isinstance(dpo_id, str) and dpo_id.isdigit():
            dpo_id = int(dpo_id)
            entry = {**entry, "id": dpo_id}
        if isinstance(entry, dict) and "dpo_type" in entry and entry["dpo_type"] in ("", None):
            entry = {k: v for k, v in entry.items() if k != "dpo_type"}  # an empty type is a missing type
        if not isinstance(dpo_id, int) or isinstance(dpo_id, bool) or dpo_id < 1:
            raise DescriptorError(f"the plan {plan}: DPO entry {position} has no whole-number `id`")
        if dpo_id in entries:
            raise DescriptorError(f"the plan {plan}: two DPO entries have the id {dpo_id}")
        entries[dpo_id] = entry
    return entries


def _validator():
    from jsonschema import Draft7Validator  # noqa: PLC0415 - only the writer needs it

    return Draft7Validator(yaml.safe_load(SCHEMA_FILE.read_text(encoding="utf-8")))


def _reader_problem(entry: dict) -> str | None:
    """What a reader cannot use: an `agents` value that `descriptor_file.agent_refs` cannot
    read, a skill list whose items name no skill, or a `dpo_type` that is not a string (the
    router looks it up in a set). A string type outside the 12 is a warning: every reader
    takes a safe default for it (see `_type_warning`)."""
    kind = entry.get("dpo_type")
    if kind is not None and not isinstance(kind, str):
        return "dpo_type is not a string"
    agents = entry.get("agents")
    if agents is not None:
        if isinstance(agents, list):
            tiers: dict = {"agents": agents}
        elif isinstance(agents, dict):
            tiers = {f"agents.{t}": agents.get(t) for t in AGENT_TIERS if agents.get(t) is not None}
        else:
            return "agents is not a mapping of primary, sequential and conditional lists"
        for name, tier in tiers.items():
            if not isinstance(tier, list):
                return f"{name} is not a list"
            for item in tier:
                ref = item.get("ref") if isinstance(item, dict) else item
                if not isinstance(ref, str) or not ref:
                    return f"{name} has an entry with no `ref`"
    for name in SKILL_LISTS:
        items = entry.get(name)
        if items is None:
            continue
        if not isinstance(items, list):
            return f"{name} is not a list"
        for item in items:
            skill = item.get("skill") if isinstance(item, dict) else item
            if not isinstance(skill, str) or not skill:
                return f"{name} has an entry with no `skill`"
    return None


def _same_dpo(entry: dict, earlier: dict) -> tuple[bool, str]:
    """Whether `earlier` holds the DPO of `entry`. A re-plan can renumber the DPOs, and then
    another DPO sits at this id. The id must match, and so must the first identity field the
    entry sets, when the earlier file has it. An entry with no identity field is never the same. Not a hash of the entry: a re-plan that only
    changes a setting must keep the executor's outputs."""
    if not earlier:
        return True, ""
    if earlier.get("dpo_index", entry["id"]) != entry["id"]:
        return False, f"the file holds DPO {earlier.get('dpo_index')!r}"
    for field in IDENTITY_FIELDS:
        if field in entry:
            if field in earlier and earlier[field] != entry[field]:
                return False, f"its {field} was {earlier[field]!r} and the plan now says {entry[field]!r}"
            return True, ""
    return False, f"the plan entry has none of {', '.join(IDENTITY_FIELDS)}, so the run cannot tell it is the same DPO"


def _type_warning(entry: dict) -> str | None:
    """A type outside the 12 DPO types. The planner's "Default derivation" and the router still
    name older types, and old plans hold `build`. The router reads them, or gives the full
    lifecycle; no other reader needs the type. So it is a warning, not a stop."""
    kind = entry.get("dpo_type")
    if kind is None or kind in VALID_DPO_TYPES:
        return None
    return (f"dpo_type {kind!r} is not one of the 12 DPO types; the router reads it as an older "
            f"name or gives the full lifecycle")


def _merge(entry: dict, earlier: dict, dropped: list | None = None) -> dict:
    """The descriptor from a plan entry, with the stage-owned keys of `earlier`.

    An item of the plan's `outputs` that is not an absolute path is left out, and added to
    `dropped`: the I-17 gate reads `outputs` as files, and a planner often writes a name there."""
    new = {"dpo_index": entry["id"], **{k: v for k, v in entry.items() if k != "id"}}
    new["plan_fields"] = list(new)
    if isinstance(new.get("outputs"), list):
        bad = [item for item in new["outputs"] if not (isinstance(item, str) and Path(item).is_absolute())]
        new["outputs"] = [item for item in new["outputs"] if item not in bad]
        if dropped is not None:
            dropped += bad
    for key in STAGE_OWNED:
        value = earlier.get(key)
        if isinstance(value, list) and isinstance(new.get(key) or [], list):
            new[key] = list(value) + [item for item in new.get(key) or [] if item not in value]
    if new.get("outputs") is None:
        new["outputs"] = []
    return new


def _target(mission_dir: Path, dpo_index: int) -> Path:
    try:
        return resolve_dpo_dir(mission_dir, dpo_index)
    except DPONotFoundError:
        return canonical_dpo_dir(mission_dir, dpo_index)
    except MultipleDPOFoldersError as exc:
        raise DescriptorError(str(exc)) from exc


def _earlier(folder: Path) -> dict:
    found = existing_file(folder)
    return load(found) if found else {}


def materialize(plan, mission_dir, dpo: int | None = None) -> list[dict]:
    """Write the descriptor of DPO `dpo`, or of every DPO of the plan when `dpo` is None.
    Check every descriptor before writing any. Return [{"dpo_index", "path"}, ...]."""
    plan, mission_dir = Path(plan), Path(mission_dir)
    if not mission_dir.is_dir() or not MISSION_FOLDER.match(mission_dir.name):
        raise DescriptorError(f"{mission_dir} is not a mission folder (.mission-NNN)")
    entries = _plan_entries(plan)
    if dpo is not None and dpo not in entries:
        raise DescriptorError(f"the plan {plan} has no DPO with the id {dpo}")
    validator = _validator()
    planned, warnings = [], []
    for number in sorted(entries) if dpo is None else [dpo]:
        problem = _reader_problem(entries[number])
        if problem:
            raise DescriptorError(f"DPO {number} of the plan {plan}: {problem}")
        folder = _target(mission_dir, number)
        earlier = _earlier(folder)
        same, why = _same_dpo(entries[number], earlier)
        if not same:
            warnings.append(f"DPO {number}: the descriptor in {folder} is of another DPO ({why}); "
                            f"its stage data is dropped")
            earlier = {}
        dropped: list = []
        descriptor = _merge(entries[number], earlier, dropped)
        warnings += [f"DPO {number}: outputs item {item} is not a file path; it is left out" for item in dropped]
        type_warning = _type_warning(entries[number])
        if type_warning:
            warnings.append(f"DPO {number} of the plan {plan}: {type_warning}")
        for error in sorted(validator.iter_errors(descriptor), key=lambda e: list(e.absolute_path)):
            if type_warning and list(error.absolute_path) == ["dpo_type"]:
                continue
            where = ".".join(str(p) for p in error.absolute_path) or "(top)"
            warnings.append(f"DPO {number} of the plan {plan}: {where}: {error.message}".replace("\n", " "))
        planned.append((number, folder, descriptor))
    for warning in warnings:
        sys.stderr.write(f"WARN: {warning}\n")
    written = []
    for number, folder, descriptor in planned:
        folder.mkdir(parents=True, exist_ok=True)
        path = descriptor_path(folder)
        atomic_write_text(path, yaml.safe_dump(descriptor, sort_keys=False, allow_unicode=True))
        written.append({"dpo_index": number, "path": str(path)})
    return written


def add_outputs(mission_dir, dpo: int, paths, plan=None) -> dict:
    """Add the files `paths` to the `outputs` of DPO `dpo`. Check every path before writing.
    Return {"dpo_index", "path", "outputs"}."""
    import fcntl  # noqa: PLC0415 - POSIX, like the other locks of the plugin

    mission_dir = Path(mission_dir)
    if not mission_dir.is_dir() or not MISSION_FOLDER.match(mission_dir.name):
        raise DescriptorError(f"{mission_dir} is not a mission folder (.mission-NNN)")
    files = []
    for raw in paths:
        path = Path(raw).expanduser().absolute()
        if not path.is_file():
            raise DescriptorError(f"{path} is not a file, so it cannot be an output of DPO {dpo}")
        files.append(str(path))
    folder = _target(mission_dir, dpo)
    if not descriptor_path(folder).is_file():
        if plan is None:
            raise DescriptorError(f"DPO {dpo} has no descriptor.yaml in {folder}: run materialize "
                                  f"for it first, or pass --plan")
        materialize(plan, mission_dir, dpo)
    target = descriptor_path(folder)
    with open(folder / f".{DESCRIPTOR_NAME}.lock", "a") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        descriptor = load(target)
        listed = descriptor.get("outputs") or []
        if not isinstance(listed, list):
            raise DescriptorError(f"{target}: outputs is not a list")
        listed = list(listed) + [f for f in dict.fromkeys(files) if f not in listed]
        descriptor["outputs"] = listed
        atomic_write_text(target, yaml.safe_dump(descriptor, sort_keys=False, allow_unicode=True))
    return {"dpo_index": dpo, "path": str(target), "outputs": listed}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="dpo_descriptor", description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="op", required=True)
    m = sub.add_parser("materialize", help="write descriptor.yaml for a DPO of the plan")
    m.add_argument("--plan", required=True, type=Path, help="the plan YAML")
    m.add_argument("--mission-dir", required=True, type=Path, help="the mission folder, .mission-NNN")
    which = m.add_mutually_exclusive_group(required=True)
    which.add_argument("--dpo", type=int, help="the id of one DPO of the plan")
    which.add_argument("--all", action="store_true", help="every DPO of the plan")
    a = sub.add_parser("add-outputs", help="add files to the outputs of a DPO")
    a.add_argument("--mission-dir", required=True, type=Path, help="the mission folder, .mission-NNN")
    a.add_argument("--dpo", required=True, type=int, help="the id of the DPO")
    a.add_argument("--plan", type=Path, help="the plan YAML, to write a missing descriptor first")
    a.add_argument("--path", required=True, action="append", help="a file the DPO wrote or changed; can repeat")
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return 2 if exc.code else 0
    try:
        if args.op == "add-outputs":
            answer = add_outputs(args.mission_dir, args.dpo, args.path, args.plan)
        else:
            answer = {"descriptors": materialize(args.plan, args.mission_dir, None if args.all else args.dpo)}
    except DescriptorError as exc:
        sys.stderr.write(f"ERROR: {' '.join(str(exc).split())}\n")
        return 1
    print(json.dumps(answer))
    return 0


if __name__ == "__main__":
    import caller_folder
    caller_folder.enter()
    sys.exit(main())
