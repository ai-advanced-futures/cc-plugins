"""set, body, link, unlink, and remove (standard section 8)."""
from __future__ import annotations

import re
import sys
from pathlib import Path

import yaml

from bundle_files import remove_file, write_text
from dddlib import DataError, UsageError, logbook, regen, schema, standard
from dddlib.bundle import PAGE_REF_RE, read_whole, ref_of
from dddlib.config import bundle_dir
from dddlib.ids import resolve
from dddlib.links import END, START
from dddlib.page import dump, load_set_value, order_keys, parse

PROTECTED = ("type", "generated", "protected")


def parse_pair(item):
    if "=" not in item:
        raise UsageError(f"{item!r} is not KEY=VALUE")
    key, value = item.split("=", 1)
    return key.strip(), (load_set_value(value) if value.strip() else "")


def _load(root, key):
    bundle = read_whole(root)
    path = resolve(bundle, key)
    page = parse(path)
    if page.frontmatter is None:
        raise DataError(f"{path.name} has no frontmatter")
    return bundle, path, page


def _save(root, path, page, frontmatter, actor) -> Path:
    frontmatter["generated"] = {"by": actor, "at": logbook.timestamp(logbook.now())}
    problems = schema.validate_frontmatter(page.type, frontmatter)
    if problems:
        raise DataError("the page is not valid, so nothing is written: " +
                        "; ".join(f"{field}: {message}" for field, message in problems))
    write_text(root, path, dump(order_keys(frontmatter), page.body))
    regen.write(root)
    return path


SOURCE_FIELD = "sources"


def _source_id(target: str) -> str:
    """The ID or alias of a sources target. A page path must be in the Source folder (STORY-30)."""
    directory = schema.types()[schema.edges()[SOURCE_FIELD]["targets"][0]]["directory"]
    if target.startswith("/"):
        if not PAGE_REF_RE.match(target) or not target.startswith(f"/{directory}/"):
            raise UsageError(f"the sources edge takes a Source page: /{directory}/<ID>.md, not {target}")
        return Path(target).stem
    return target


def _source_entry(bundle, target: str) -> dict:
    """The full SourceRef of the Source page that `target` names (STORY-30)."""
    path = resolve(bundle, _source_id(target))
    page = bundle.pages.get(path)
    if page is None or page.type != "Source":
        raise DataError(f"{path.stem} is not a Source page, so it cannot be a sources entry")
    resource = page.frontmatter.get("resource")
    if not isinstance(resource, str) or not resource.strip():
        raise DataError(f"{path.stem} has no resource, so the sources entry cannot be written")
    return {"id": path.stem, "resource": resource}


def set_fields(root, key, pairs, actor) -> Path:
    _bundle, path, page = _load(root, key)
    frontmatter = dict(page.frontmatter)
    for item in pairs:
        name, value = parse_pair(item)
        if name in PROTECTED:
            raise UsageError(f"set does not change {name}. Only a person changes protected.")
        frontmatter[name] = value
    old = page.frontmatter.get("description")
    note = False
    if frontmatter.get("description") != old and isinstance(old, str) and old.strip():
        changed = _description_paragraph(page.body, old, frontmatter.get("description") or "")
        note = changed is None
        page.body = changed or page.body
    saved = _save(root, path, page, frontmatter, actor)
    if note:
        print(f"NOTE: {path.stem}: no paragraph under the heading repeats the old description, "
              "so set changed only the frontmatter. To change the text, run ddd.py body.", file=sys.stderr)
    return saved


# HEADING_RE, FENCE_RE, _headings and _replace_section are copies of
# plugins/knowledge/scripts/knowledgelib/graph_ops.py (STORY-29).
HEADING_RE = re.compile(r" {0,3}(#{1,6})[ \t]+\S")
FENCE_RE = re.compile(r" {0,3}(`{3,}|~{3,})")


def _headings(lines) -> list[tuple[int, int]]:
    """(line index, level) of each ATX heading line that is not in a code fence."""
    found, fence = [], None
    for index, line in enumerate(lines):
        mark = FENCE_RE.match(line)
        if fence:
            stripped = line.strip()
            if mark and set(stripped) == {fence[0]} and len(stripped) >= len(fence):
                fence = None
            continue
        if mark:
            fence = mark.group(1)
            continue
        heading = HEADING_RE.match(line)
        if heading:
            found.append((index, len(heading.group(1))))
    return found


def _level(heading) -> int:
    match = HEADING_RE.match(heading)
    if not match or "\n" in heading:
        raise UsageError(f"--section {heading!r} is not a heading line: start it with 2 to 6 # and a space")
    level = len(match.group(1))
    if level == 1:
        raise UsageError("--section takes a heading of level 2 to 6. To replace all the text, give no option")
    return level


def _replace_section(above, heading, level, text) -> str:
    """The text above the LINKS block with the section of heading replaced by text. The section runs
    from its heading line to the next heading of the same or a higher level, or to the end."""
    new = text.split("\n")
    if new[0].strip() != heading:
        raise UsageError(f"the text must start with the heading line {heading!r}, so body writes nothing")
    if any(index > 0 and found <= level for index, found in _headings(new)):
        raise UsageError(f"the text holds a second heading of level {level} or higher. "
                         "Use --append for a new section, so body writes nothing")
    lines = above.rstrip("\n").split("\n")
    marks = _headings(lines)
    hits = [index for index, _ in marks if lines[index].strip() == heading]
    if not hits:
        raise UsageError(f"the page has no heading {heading!r}, so body writes nothing")
    if len(hits) > 1:
        raise UsageError(f"the heading {heading!r} is in the page {len(hits)} times, so body writes nothing")
    start = hits[0]
    end = next((index for index, found in marks if index > start and found <= level), len(lines))
    keep = end
    while keep > start + 1 and not lines[keep - 1].strip():
        keep -= 1
    return "\n".join(lines[:start] + new + lines[keep:end] + lines[end:]) + "\n"


def _split(body) -> tuple:
    """(the text above the LINKS block, the block and each line after it)."""
    at = body.find(START)
    return (body, "") if at == -1 else (body[:at], body[at:])


def _join(above, tail) -> str:
    return above + ("\n" + tail if tail else "")


def _h1(page, above) -> str:
    """The first line of the text when it is a level-1 heading, else `# <ID>: <title>`."""
    lines = above.lstrip("\n").split("\n")
    marks = _headings(lines)
    return lines[0] if marks and marks[0] == (0, 1) else f"# {page.id}: {page.title}"


def body(root, key, text, append=False, actor=None, section=None) -> Path:
    """Write the text above the LINKS block: replace the text under the H1, add a section, or replace 1 section."""
    if not text.strip():
        raise UsageError("the text is empty, so body writes nothing")
    if START in text or END in text:
        raise UsageError("the text holds a LINKS marker. regen writes the LINKS block, so leave it out.")
    if append and section is not None:
        raise UsageError("--append is not allowed with --section, so body writes nothing")
    text = text.replace("\r\n", "\n").strip("\n")
    level = _level(section.strip()) if section is not None else None
    # Build note 1 of PR 3973: --append also refuses a level-1 heading.
    if section is None and any(found == 1 for _, found in _headings(text.split("\n"))):
        raise UsageError("the text holds a level-1 heading. body keeps the heading of the page, so leave it out")
    _bundle, path, page = _load(root, key)
    above, tail = _split(page.body)
    if section is not None:
        new = _replace_section(above, section.strip(), level, text)
    elif append:
        new = above.rstrip("\n") + "\n\n" + text + "\n"
    else:
        new = f"{_h1(page, above)}\n\n{text}\n"
    page.body = _join(new, tail)
    return _save(root, path, page, dict(page.frontmatter), actor)


def _fold(text) -> str:
    return " ".join(str(text).split())


def _description_paragraph(body, old, new):
    """The body with the first paragraph under the H1 changed to `new`, when that paragraph
    repeats `old` (whitespace folded). None when no such paragraph is there."""
    above, tail = _split(body)
    lines = above.split("\n")
    marks = _headings(lines)
    first = next((index for index, line in enumerate(lines) if line.strip()), None)
    if first is None or (first, 1) not in marks:
        return None
    start = first + 1
    while start < len(lines) and not lines[start].strip():
        start += 1
    stop = start
    while stop < len(lines) and lines[stop].strip() and not HEADING_RE.match(lines[stop]):
        stop += 1
    if stop == start or _fold("\n".join(lines[start:stop])) != _fold(old):
        return None
    return _join("\n".join(lines[:start] + [str(new).strip()] + lines[stop:]), tail)


def link(root, key, field, target, actor, remove=False) -> Path:
    edges = schema.edges()
    if field not in edges:
        raise UsageError(f"{field} is not an edge of ddd: use {', '.join(edges)}")
    bundle, path, page = _load(root, key)
    frontmatter = dict(page.frontmatter)
    current = frontmatter.get(field)
    if field == SOURCE_FIELD:
        values = list(current or [])
        if remove:
            target_id = _source_id(target)
            kept = [v for v in values if not (
                v == target
                or (isinstance(v, dict) and (v.get("id") == target_id or target in v.values())))]
            if kept == values:
                raise DataError(f"{key} has no {field} link to {target}")
            frontmatter[field] = kept
        else:
            entry = _source_entry(bundle, target)
            if not any(isinstance(v, dict) and v.get("id") == entry["id"] for v in values):
                frontmatter[field] = values + [entry]
        return _save(root, path, page, frontmatter, actor)
    if edges[field]["multivalued"]:
        values = list(current or [])
        if remove:
            kept = [v for v in values if v != target and not (isinstance(v, dict) and target in v.values())]
            if kept == values:
                raise DataError(f"{key} has no {field} link to {target}")
            frontmatter[field] = kept
        elif target not in values:
            frontmatter[field] = values + [target]
    elif remove:
        if current != target:
            raise DataError(f"{key} has no {field} link to {target}")
        frontmatter.pop(field)
    else:
        frontmatter[field] = target
    return _save(root, path, page, frontmatter, actor)


def retire(root: Path, directory: Path, page_id: str) -> None:
    path = directory / "manifest.md"
    if not path.is_file():
        # A full manifest, so the general check finds no missing field.
        standard.write_manifest(root, directory)
    head, body = path.read_text("utf-8").split("---\n", 2)[1:]
    data = yaml.safe_load(head)
    data["retired_ids"] = sorted(set(data.get("retired_ids") or []) | {page_id})
    write_text(root, path, "---\n" + yaml.safe_dump(data, sort_keys=False, width=1000) + "---\n" + body)


def remove(root, key, actor) -> Path:
    bundle, path, page = _load(root, key)
    if page.frontmatter.get("protected") is True:
        raise DataError(f"{key} is protected. Only a person can remove protected: true.")
    page_ref = ref_of(bundle, path)
    remove_file(root, path)
    retire(root, bundle_dir(root), path.stem)
    when = logbook.now()
    logbook.append(root, bundle_dir(root) / "log.md", logbook.entry("Forget", f"removed {page_ref}", actor, when), when)
    regen.write(root)
    return path
