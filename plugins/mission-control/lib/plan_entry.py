"""The one reader of the dependencies of a DPO entry.

The key is `depends_on`: a list of DPO ids. Plans written before mission-control 3.34.0 can
hold the older spelling, `dependencies`. Each script that reads the dependencies of an entry
calls `depends_on`, so the two spellings mean the same in every script, and no script reads
an entry with the older spelling as an entry with no dependency.
"""
from __future__ import annotations

import re

KEY = "depends_on"
OLD_KEY = "dependencies"
# The id at the start of an item such as "DPO 1 (requires …)", which the planner's Phase 5
# example taught before 3.34.0: `DPO 1`, `dpo-1`, `DPO1` or `1`.
LEADING_ID = re.compile(r"^\s*(?:DPO[\s-]*)?(\d+)\b", re.IGNORECASE)


def _ids(entry, key: str) -> tuple[list[int], list[str]]:
    """(the ids under `key`, a warning for each string item read as an id)."""
    value = entry.get(key)
    if value is None:
        return [], []
    name = f"DPO {entry.get('id')}"
    if not isinstance(value, (list, tuple)):
        raise ValueError(f"{name}: `{key}` is not a list of DPO ids")
    ids, warnings = [], []
    for item in value:
        if isinstance(item, str) and item.isdigit():
            item = int(item)
        elif isinstance(item, str) and (found := LEADING_ID.match(item)):
            warnings.append(f"{name}: `{key}` holds {item!r}, read as DPO {found.group(1)}; "
                            f"write the id {found.group(1)} in the plan")
            item = int(found.group(1))
        if not isinstance(item, int) or isinstance(item, bool):
            raise ValueError(f"{name}: `{key}` holds {item!r}, which is not a DPO id")
        ids.append(item)
    return ids, warnings


def depends_on(entry) -> tuple[list[int], list[str]]:
    """(the ids the entry depends on, the warnings, one line each).

    `dependencies` with no `depends_on` is read as `depends_on`, with a warning that names
    the DPO. A string item such as "DPO 1 (requires …)" is read as its leading id, with a
    warning that names the item. Raises ValueError when both keys hold different ids after
    reading, and for an item from which no id can be read.
    """
    (ids, warnings), (old, old_warnings) = _ids(entry, KEY), _ids(entry, OLD_KEY)
    if not old or old == ids:
        return ids, warnings
    name = f"DPO {entry.get('id')}"
    if entry.get(KEY) is not None:
        raise ValueError(f"{name}: `{KEY}` is {ids} and `{OLD_KEY}` is {old}; keep `{KEY}` only")
    return old, [f"{name}: `{OLD_KEY}` is the older spelling and is read as `{KEY}`; write `{KEY}` in the plan",
                 *old_warnings]
