"""Expected sources: evidence that the person says comes later (STORY-341).

The case keeps each one in expected-sources.json: `{"sources": [{"id", "source", "item_ids", "added_by",
"added_at"}], "last_id": N}`. Only `bc.py expect` writes it. `last_id` is the
highest number given, so an ID is never given again after a drop. It is a reminder for the person, never a judge input. An
evidence page names a source with its `expected_id`; a source that a page names has come.

Python 3.9 syntax only: the judge guard imports this module through `evidence`."""
from __future__ import annotations

import json
import re
from pathlib import Path

from lib import case_files, clock, paths, rubric

FILE = paths.EXPECTED_SOURCES
SOURCE_LIMIT = 300

_ID_PATTERN = re.compile(r"^XS-[0-9]{3,}$")
_KEYS = ("id", "source", "item_ids", "added_by", "added_at")


class ExpectedRefused(ValueError):
    """An expected source, or an expected-sources.json, that the rules refuse."""


def read(case_dir) -> list:
    """The sources, in file order. An absent file is no source. Raises ExpectedRefused when the file
    cannot be read or has another shape."""
    path = Path(case_dir) / FILE
    if not paths.stat_is_file(path):
        if paths.stat_exists(path):
            raise ExpectedRefused(f"{FILE} is not a file")
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ExpectedRefused(f"cannot read {FILE}: {exc}") from exc
    sources = data.get("sources") if isinstance(data, dict) else None
    if not isinstance(sources, list):
        raise ExpectedRefused(f"{FILE} is not an object with a list of sources")
    for s in sources:
        if not (isinstance(s, dict) and all(isinstance(s.get(k), str) for k in _KEYS if k != "item_ids")
                and _ID_PATTERN.fullmatch(s["id"]) and isinstance(s.get("item_ids"), list)
                and all(isinstance(i, str) for i in s["item_ids"])):
            raise ExpectedRefused(f"{FILE} has a source that is not an object with {', '.join(_KEYS)}")
    return sources


def ids(case_dir) -> set:
    return {s["id"] for s in read(case_dir)}


def named_by_pages(case_dir) -> set:
    """The expected_id of each evidence page. A page that cannot be read names nothing."""
    folder = Path(case_dir) / paths.EVIDENCE_DIR
    out = set()
    for path in sorted(folder.glob("EV-*.json")) if paths.stat_is_dir(folder) else []:
        try:
            page = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            continue
        xs = page.get("expected_id") if isinstance(page, dict) else None
        if isinstance(xs, str):
            out.add(xs)
    return out


def still_expected(case_dir) -> tuple:
    """1 line for each source that no page names: `XS-001 <source> (supports a, b)`."""
    named = named_by_pages(case_dir)
    return tuple(f"{s['id']} {s['source']} (supports {', '.join(s['item_ids'])})"
                 for s in read(case_dir) if s["id"] not in named)


def _last_id(case_dir) -> int:
    """The `last_id` of the file, or 0. read() has checked the file first."""
    path = Path(case_dir) / FILE
    if not paths.stat_is_file(path):
        return 0
    last = json.loads(path.read_text(encoding="utf-8")).get("last_id", 0)
    return last if isinstance(last, int) and not isinstance(last, bool) else 0


def _write(case_dir, sources: list, last_id: int) -> None:
    case_files._write_json(Path(case_dir) / FILE, {"sources": sources, "last_id": last_id})


def add(case_dir, proposal) -> str:
    """Check `{"source", "item_ids"}` and append it as the next XS-NNN. Returns the ID. Needs a named
    person. An ID is never given again: the next number is above `last_id` and each ID of the file and of each page."""
    case_dir = Path(case_dir)
    person = case_files.current_name(case_dir)
    if not isinstance(proposal, dict) or set(proposal) != {"source", "item_ids"}:
        raise ExpectedRefused("an expected source is a JSON object with the keys source and item_ids")
    source = proposal["source"]
    if not isinstance(source, str) or not source.strip():
        raise ExpectedRefused("the expected source is blank or not text")
    source = source.strip()
    if "\n" in source or "\r" in source:
        raise ExpectedRefused("the expected source is 1 line")
    if len(source) > SOURCE_LIMIT:
        raise ExpectedRefused(f"the expected source has {len(source)} characters, more than {SOURCE_LIMIT}")
    items = proposal["item_ids"]
    if not isinstance(items, list) or not items or not all(isinstance(i, str) for i in items):
        raise ExpectedRefused("item_ids is a non-empty list of rubric item IDs")
    if len(set(items)) != len(items):
        raise ExpectedRefused("item_ids repeats an item")
    known = {i["id"] for i in rubric.load_rubric(case_dir / paths.RUBRIC_COPY)["items"]}
    applicable = set(case_files.read_scope(case_dir)["applicable_item_ids"])
    for item_id in items:
        if item_id not in known:
            raise ExpectedRefused(f"item_ids names {item_id}, which is not a rubric item")
        if item_id not in applicable:
            raise ExpectedRefused(f"item_ids names {item_id}, which does not apply to this case's scope")
    sources = read(case_dir)
    used = {s["id"] for s in sources} | {x for x in named_by_pages(case_dir) if _ID_PATTERN.fullmatch(x)}
    n = max([_last_id(case_dir)] + [int(x[3:]) for x in used]) + 1
    xs_id = f"XS-{n:03d}"
    sources.append({"id": xs_id, "source": source, "item_ids": items, "added_by": person,
                    "added_at": clock.now()})
    _write(case_dir, sources, n)
    return xs_id


def drop(case_dir, xs_id) -> str:
    """Remove a source that the person no longer expects. Needs a named person."""
    case_files.current_name(case_dir)
    sources = read(case_dir)
    keep = [s for s in sources if s["id"] != xs_id]
    if len(keep) == len(sources):
        raise ExpectedRefused(f"{xs_id!r} names no expected source of this case")
    _write(case_dir, keep, max([_last_id(case_dir)] + [int(s["id"][3:]) for s in sources]))
    return xs_id
