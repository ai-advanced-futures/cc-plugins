"""workflow_args.py — assembles the `args` payload for a dynamic Workflow
call (ADR-062, rows 25, 25b, 25h).

Pure module: `assemble_args(block, records)` projects an already-validated
record set into `{id, path}` item pairs plus the stage's configuration. It
takes no path parameter and touches no filesystem, no subprocess — the
`items` list is built from the record set section 7 step 5 already read and
validated; step 6 does not re-read the file. Two reads would let a record
land between them, and `args` could then carry more items than step 5
counted.

Bare imports only, and this module imports no other mission-control lib
module — the same rule lib/work_list_probe.py follows, for the same reason.
Not on DISPATCH_SENSITIVE_PATHS (see plan section 1 / ADR-062's table): it
disqualifies nothing and sets no `spent` field.
"""
from __future__ import annotations

import ast


class MalformedWorkList(Exception):
    """A work-list record is not a mapping, or carries no `id`.

    Its own type, deliberately, and not a bare `KeyError` or `TypeError`.
    Nothing upstream inspects record CONTENT: the probe reports `exists` /
    `parses` / `record_count` / `bytes`, which confirms the artifact is a JSON
    array, counts its elements and measures what reading it costs. `[1, 2, 3]` and `[{"name": "x"}]` therefore pass every
    eligibility check and reach this function — after the user has already
    accepted the offer. A builtin raised from the middle of the main session
    names nothing and reads as a crash; this names the item and lets the caller
    record a disqualification instead.
    """


def assemble_args(block: dict, records: list[dict]) -> dict:
    """Project a record set plus a stage_execution.workflow block into the
    `args` payload the `Workflow` call carries.

    No `fan_out_over` (path) parameter — the caller passes the record set it
    already read at step 5. Items carry only `id` and, when present, `path`;
    never any other record field.

    Raises `MalformedWorkList`, naming the offending index, when a record is
    not a mapping or has no `id`. An empty record set is legal here: the
    artifact parsed and held nothing, which is not the same as holding
    rubbish. The eligibility gate refuses an empty work list under
    `work_list_empty` at step 2 and again at step 5, before any stage reaches
    this builder; this builder does not re-gate it.
    """
    items = []
    for index, record in enumerate(records):
        if not isinstance(record, dict):
            raise MalformedWorkList(
                f"work-list item {index} is {type(record).__name__}, not an object"
            )
        if "id" not in record:
            raise MalformedWorkList(f"work-list item {index} carries no 'id'")
        item = {"id": record["id"]}
        if "path" in record:
            item["path"] = record["path"]
        items.append(item)

    args: dict = {
        "pattern": block["pattern"],
        "leaf": {"prompt_template": block["leaf"]["prompt_template"]},
        "items": items,
        "result_schema": block.get("result_schema", {}),
    }
    if "model" in block:
        args["model"] = block["model"]
    if "effort" in block:
        args["effort"] = block["effort"]
    return args


# Every stdlib module here reaches the filesystem directly. `os`, `io`,
# `shutil`, `tempfile` and `glob` were absent until v3.30.1, so `import os`
# followed by `os.listdir(".")` was reported PURE. The predicate guards this
# module's own shipped text, so the miss was a test contract that would have
# gone green on a future edit rather than a leaf that escaped a runtime check.
# Each member carries its own case in
# test_the_filesystem_predicate_fails_on_each_discriminator_independently;
# adding one here without a case there leaves it unpinned.
_FORBIDDEN_IMPORT_MODULES = {
    "pathlib",
    "subprocess",
    "os",
    "io",
    "shutil",
    "tempfile",
    "glob",
}


def touches_no_filesystem(module_text: str) -> bool:
    """True if `module_text` contains no `open(...)` call, no `json.load(...)`
    call, and no import of a module in `_FORBIDDEN_IMPORT_MODULES`.

    The set is named rather than listed here. It used to read "no `pathlib`
    import ... and no `subprocess` import", which was the whole set at the
    time and silently became a partial list when `os`, `io`, `shutil`,
    `tempfile` and `glob` were added — a summary line that enumerates a
    constant goes stale the first time the constant grows.

    Source-level AST guard — checked against this module's own shipped text
    (must be True) and against mutated copies (must be False), per the
    plan's discriminator pattern for lib/workflow_result_shaping.py's
    ceiling_guard_present/followup_guard_present.
    """
    try:
        tree = ast.parse(module_text)
    except SyntaxError:
        return False

    functions = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]
    if not functions:
        return False

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                top = alias.name.split(".", 1)[0]
                if top in _FORBIDDEN_IMPORT_MODULES:
                    return False
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                top = node.module.split(".", 1)[0]
                if top in _FORBIDDEN_IMPORT_MODULES:
                    return False
        elif isinstance(node, ast.Call):
            func = node.func
            if isinstance(func, ast.Name) and func.id == "open":
                return False
            if (
                isinstance(func, ast.Attribute)
                and func.attr == "load"
                and isinstance(func.value, ast.Name)
                and func.value.id == "json"
            ):
                return False

    return True
