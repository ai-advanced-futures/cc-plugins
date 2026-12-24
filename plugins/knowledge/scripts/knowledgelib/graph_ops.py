"""The save operations of the generic graph (standard section 8)."""
from __future__ import annotations

import os
import re
import shlex
from pathlib import Path, PurePosixPath

import yaml

from claude_md_router import is_link, shown
from knowledgelib import DataError, FileError, UsageError, WriteRefused, graph_regen, links, logbook, manifest, okf, registry
from knowledgelib.graph import (DEFAULT_DIR, GRAPH, LINK_FIELDS, MANIFEST_BODY, OPERATIONS, SLUG_RE, TYPES,
                                bundle_dir, manifest_fields, plugin_actor, stamp, text_keys, validate)

PROTECTED_KEYS = ("type", "generated", "protected")


class _TextTimeLoader(yaml.SafeLoader):
    """A SafeLoader that reads a date or a time as the text that the person gave, at each depth
    of a list or a map. A copy of the loader of business-domain dddlib/page.py (STORY-50)."""


_TextTimeLoader.yaml_implicit_resolvers = {
    first: [(tag, regexp) for tag, regexp in resolvers if tag != "tag:yaml.org,2002:timestamp"]
    for first, resolvers in yaml.SafeLoader.yaml_implicit_resolvers.items()
}


def load_set_value(text):
    """The value of one `set` or `new --set` item, read as YAML with a date or a time kept as text."""
    return yaml.load(text, Loader=_TextTimeLoader)


def parse_set(item, text_keys=frozenset()) -> tuple[str, object]:
    """Split KEY=VALUE. A single-text key keeps the value as typed, with the end spaces removed
    (D-11714). Each other key reads through load_set_value."""
    if "=" not in item:
        raise UsageError(f"{item!r} is not KEY=VALUE")
    key, value = item.split("=", 1)
    key = key.strip()
    if key in text_keys:
        return key, value.strip()
    return key, (load_set_value(value) if value.strip() else "")


def slugify(title) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    if not slug:
        raise UsageError(f"the title {title!r} gives no slug")
    return slug


def _log(bundle, operation, text, actor) -> Path:
    when = stamp()
    return logbook.append(bundle / "log.md", logbook.entry(operation, text, actor, when), when)


def check_links(root, directory) -> None:
    """Refuse a link that stops a new bundle: a dead link in the path of the folder, or a folder that holds only links."""
    root = Path(root)
    place = root
    for part in PurePosixPath(directory).parts:
        place /= part
        if is_link(place) and not os.path.exists(place):
            raise UsageError(f"{shown(place.relative_to(root))} is a symbolic link that leads to no file or folder, "
                             "so nothing is written. Point it to a folder of the project, or remove it.")
    if not place.is_dir() or root.resolve() not in place.resolve().parents:
        return
    entries = sorted(place.iterdir())
    if entries and all(is_link(entry) for entry in entries):
        names = ", ".join(shown(entry.relative_to(root)) for entry in entries)
        raise UsageError(f"{shown(place.relative_to(root))} holds only symbolic links, so nothing is written. "
                         f"Remove {names}.")


def init(root, directory=DEFAULT_DIR, actor=None) -> Path:
    directory = registry.check_path(directory, GRAPH)
    check_links(root, directory)
    bundle = Path(root) / directory
    if os.path.lexists(bundle) and not bundle.is_dir():
        raise UsageError(f"{directory} is not a folder. Put a folder there, or remove it.")
    if (bundle / manifest.NAME).exists():
        raise UsageError(f"{directory} already has a manifest.md. Run upgrade, not init.")
    if bundle.is_dir() and any(bundle.iterdir()):
        raise UsageError(f"{directory} is not empty. Run upgrade on an existing bundle.")
    for folder in TYPES.values():
        (bundle / folder).mkdir(parents=True, exist_ok=True)
    registry.add(root, GRAPH, directory)
    okf.write_text(bundle / "log.md", logbook.HEADER + "\n")
    _log(bundle, "Setup", f"made the bundle {directory}", actor or plugin_actor())
    graph_regen.write(root, bundle)
    manifest.write(bundle, manifest_fields(), MANIFEST_BODY)
    return bundle


def _load(file):
    page = okf.read_page(file)
    if page.error:
        raise DataError(f"{file}: {page.error}")
    return page


def regen(root, done=None) -> list[Path]:
    """Run regen. When a file cannot be read or written, name the step and the file, say what is done
    (for example "the page <path> is saved"), and give the command to run."""
    try:
        return graph_regen.write(root)
    except FileError as error:
        head = f"{done}, but " if done else ""
        if isinstance(error, WriteRefused):
            raise DataError(f"{head}regen of {okf.shown(root, error.path)} failed: {error.reason}. {error.hint}") from error
        raise DataError(f"{head}regen of {okf.shown(root, error.path)} failed: {error.reason}. "
                        f"Run: knowledge_graph.py --root {shlex.quote(str(root))} regen") from error


def _write_page(root, file, frontmatter, body) -> None:
    problems = validate(frontmatter.get("type"), frontmatter)
    if problems:
        raise DataError("the page is not valid, so nothing is written: " + "; ".join(problems))
    try:
        okf.write_text(file, okf.dump(frontmatter, body))
    except FileError as error:
        if isinstance(error, WriteRefused):
            raise DataError(f"the page {okf.shown(root, file)} was not saved: {error.reason}. {error.hint}") from error
        raise DataError(f"the page {okf.shown(root, file)} was not saved: {error.reason}. "
                        "Run the command again.") from error
    regen(root, done=f"the page {okf.shown(root, file)} is saved")


def _edit(root, key, change, actor, new_body=None) -> Path:
    """Load the page, apply change to a copy of its frontmatter, stamp it, and write it.
    A change that returns False leaves the page as it is. new_body, when given, maps the
    current body to the new body."""
    file = resolve(root, key)
    page = _load(file)
    frontmatter = dict(page.frontmatter)
    if change(frontmatter) is False:
        return file
    frontmatter["generated"] = {"by": actor or plugin_actor(), "at": stamp()}
    _write_page(root, file, frontmatter, new_body(page.body) if new_body else page.body)
    return file


def _apply_sets(frontmatter, sets, verb) -> None:
    keys = text_keys(frontmatter.get("type"))
    for item in sets:
        key, value = parse_set(item, keys)
        if key in PROTECTED_KEYS:
            raise UsageError(f"{verb} does not change {key}. Only a person changes protected.")
        frontmatter[key] = value


def _new_slug(type_name, title, frontmatter, slug) -> str:
    """The slug of a new page: --slug, else the base name of the raw file of a Source, else the title."""
    if slug is not None:
        if not SLUG_RE.fullmatch(slug):
            raise UsageError(f"the slug {slug!r} is not valid: use lowercase letters, digits, and single hyphens")
        return slug
    resource = frontmatter.get("resource")
    if type_name == "Source" and isinstance(resource, str) and resource.startswith("raw/"):
        return slugify(PurePosixPath(resource).stem)
    return slugify(title)


def new(root, type_name, title, description, sets=(), actor=None, slug=None) -> Path:
    bundle = bundle_dir(root)
    if type_name not in TYPES:
        raise UsageError(f"{type_name!r} is not a type: use {', '.join(TYPES)}")
    frontmatter = {"type": type_name, "title": title, "description": description, "status": "draft"}
    _apply_sets(frontmatter, sets, "new")
    slug = _new_slug(type_name, title, frontmatter, slug)
    file = bundle / TYPES[type_name] / f"{slug}.md"
    if slug in ((manifest.read(bundle) or {}).get("retired_ids") or []) or os.path.lexists(file):
        raise UsageError(f"the slug {slug} is taken or retired. Give --slug or another title.")
    if file.parent.is_symlink():
        raise UsageError(f"{file.parent} is a symbolic link, so new writes nothing there.")
    frontmatter["generated"] = {"by": actor or plugin_actor(), "at": stamp()}
    _write_page(root, file, frontmatter, f"\n# {title}\n\n{description}\n")
    return file


DRIVE_RE = re.compile(r"^[A-Za-z]:[/\\]")
GIT_BASH_HINT = ("is a Windows path, not a page: Git Bash changes an argument that starts with /."
                 " Write the path with no / at the start, for example index.md or <graph>:<path>")


def resolve(root, key) -> Path:
    bundle = bundle_dir(root)
    if key.startswith("/"):
        file = bundle / key.lstrip("/")
        if links.inside(bundle, file):
            return file
        raise DataError(f"no page is at {key}")
    file, reason = links.find_key(bundle, key, TYPES.values())
    if file is not None:
        return file
    if DRIVE_RE.match(key):
        raise UsageError(f"{key} {GIT_BASH_HINT}")
    bare = okf.bare_key(key)
    if bare.startswith("/"):
        return resolve(root, bare)
    raise DataError(reason)


def set_fields(root, key, sets, actor=None) -> Path:
    return _edit(root, key, lambda frontmatter: _apply_sets(frontmatter, sets, "set"), actor)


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
        raise UsageError(f"--section {heading!r} is not a heading line: start it with 1 to 6 # and a space")
    return len(match.group(1))


def _replace_section(current, heading, level, text) -> str:
    """The body with the section of heading replaced by text. The section runs from its heading line
    to the next heading of the same or a higher level, or to the end of the text above the LINKS block."""
    new = text.split("\n")
    if new[0].strip() != heading:
        raise UsageError(f"the text must start with the heading line {heading!r}, so body writes nothing")
    if any(index > 0 and found <= level for index, found in _headings(new)):
        raise UsageError(f"the text holds a second heading of level {level} or higher. "
                         "Use --append for a new section, so body writes nothing")
    lines = okf.strip_links_block(current).rstrip("\n").split("\n")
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


def _replace_exact(current, old, text) -> str:
    """The text above the LINKS block with its 1 place of old replaced by text. Hits overlap."""
    above = okf.strip_links_block(current)
    hits = [index for index in range(len(above)) if above.startswith(old, index)]
    if not hits:
        raise UsageError("the page has no text equal to the old text, so body writes nothing")
    if len(hits) > 1:
        raise UsageError(f"the old text is in the page {len(hits)} times, so body writes nothing. "
                         "Give more text around it")
    return (above[:hits[0]] + text + above[hits[0] + len(old):]).rstrip("\n") + "\n"


def body(root, key, text, append=False, actor=None, section=None, old=None) -> Path:
    """Write the text above the LINKS block: replace it, add the text after it, replace 1 section,
    or replace 1 exact string. regen owns the block."""
    if not text.strip():
        raise UsageError("the text is empty, so body writes nothing")
    if okf.LINKS_START in text or okf.LINKS_END in text:
        raise UsageError("the text holds a LINKS marker. regen writes the LINKS block, so leave it out.")
    text = text.strip("\n")
    if old is not None:
        old = old.strip("\n")
        if not old:
            raise UsageError("the old text is empty, so body writes nothing")
        if okf.LINKS_START in old or okf.LINKS_END in old:
            raise UsageError("the old text holds a LINKS marker. regen writes the LINKS block, "
                             "so body writes nothing")
    if section is not None:
        heading = section.strip()
        level = _level(heading)

    def new_body(current):
        if old is not None:
            return _replace_exact(current, old, text)
        if section is not None:
            return _replace_section(current, heading, level, text)
        if append:
            return okf.strip_links_block(current).rstrip("\n") + "\n\n" + text + "\n"
        return "\n" + text + "\n"

    return _edit(root, key, lambda frontmatter: None, actor, new_body)


def _link_check(field, target) -> None:
    if field not in LINK_FIELDS:
        raise UsageError(f"{field} is not a link field: use {', '.join(LINK_FIELDS)}")
    if DRIVE_RE.match(target):
        raise UsageError(f"{target} {GIT_BASH_HINT}")
    if not okf.is_link(target):
        raise UsageError(f"{target!r} is not a link: use <path>.md, /<path>, <graph>:<path> or <graph>:/<path>")


def _source_entry(root, target) -> dict:
    """The full sources entry for target: id, resource, title, last_modified (the keys of SourceRef)."""
    found = links.resolve(root, registry.read(root), GRAPH, target, cache_only=True)
    if found.file is None:
        raise DataError(f"cannot link {target}: {found.state}")
    data = _load(found.file).frontmatter
    title = data.get("title")
    generated = data.get("generated")
    at = generated.get("at") if isinstance(generated, dict) else None
    if not title or not at:
        raise DataError(f"cannot link {target}: the page has no title or no generated.at")
    return {"id": found.file.stem, "resource": target, "title": title, "last_modified": str(at)[:10]}


def link(root, key, field, target, actor=None) -> Path:
    target = okf.bare_key(target)
    _link_check(field, target)

    def change(frontmatter):
        entries = list(frontmatter.get(field) or [])
        if any(isinstance(e, dict) and e.get("resource") == target for e in entries):
            return False
        frontmatter[field] = entries + [_source_entry(root, target)]

    return _edit(root, key, change, actor)


def unlink(root, key, field, target, actor=None) -> Path:
    target = okf.bare_key(target)
    _link_check(field, target)

    def change(frontmatter):
        entries = list(frontmatter.get(field) or [])
        kept = [e for e in entries if not (isinstance(e, dict) and e.get("resource") == target) and e != target]
        if len(kept) == len(entries):
            raise DataError(f"{key} has no {field} link to {target}")
        if kept:
            frontmatter[field] = kept
        else:
            frontmatter.pop(field)

    return _edit(root, key, change, actor)


def remove(root, key, actor=None) -> Path:
    file = resolve(root, key)
    if _load(file).frontmatter.get("protected") is True:
        raise DataError(f"{key} is protected. Only a person can remove protected: true.")
    bundle = bundle_dir(root)
    path = okf.bundle_path(bundle, file)
    file.unlink()
    manifest.retire(bundle, file.stem)
    _log(bundle, "Forget", f"removed {path}", actor or plugin_actor())
    regen(root, done=f"the page {okf.shown(root, file)} is removed")
    return file


MOVE_ITEMS = ("AGENTS.md", "raw", "bundle")


def _move_target(root, container) -> tuple[str, str]:
    """Check the move and return the old container and the new container."""
    from scaffold import ScaffoldError, normalize_container

    graphs = registry.read(root)
    entry = graphs.get(GRAPH)
    if entry is None:
        registry.check_root(graphs)
        raise UsageError("the knowledge graph is not in .claude/knowledge.json. Run /knowledge:setup first.")
    if entry.remote:
        raise UsageError("the knowledge graph is a remote graph. Move it in its own repository.")
    old_bundle = bundle_dir(root)
    if old_bundle.name != "bundle" or old_bundle.parent == Path(root):
        raise UsageError(f"{entry.path} is not <container>/bundle, so the layout is not known.")
    try:
        new = normalize_container(container)
    except ScaffoldError as error:
        raise UsageError(str(error)) from error
    registry.check_path(new, GRAPH)
    old = entry.path[:-len("bundle")]
    target = Path(root) / new
    if new == old:
        raise DataError(f"{new} is the folder of the graph already.")
    if (Path(root) / old / "raw") in (target, *target.parents) or old_bundle in (target, *target.parents):
        raise DataError(f"{new} is inside the graph. Give a folder outside it.")
    for item in MOVE_ITEMS:
        if os.path.lexists(target / item):
            raise DataError(f"{new}{item} exists. Nothing is moved.")
    root = Path(root)
    checked = [root / old / item for item in MOVE_ITEMS] + [target, *target.parents]
    for path in checked:
        if root in path.parents and path.is_symlink():
            raise DataError(f"{path.relative_to(root)} is a symbolic link. Nothing is moved.")
    return old, new


def _new_container_text(text, old, new) -> str:
    """Replace the old container path where it starts a path, not inside a longer path or a URL."""
    return re.sub(rf"(?<![\w/.-])(\./)?{re.escape(old)}", lambda m: (m.group(1) or "") + new, text)


def move(root, container, actor=None) -> Path:
    """Move AGENTS.md, raw/, and bundle/ of the graph to another container (spec STORY-14, row 4)."""
    old, new = _move_target(root, container)
    root, source, target = Path(root), Path(root) / old, Path(root) / new
    moved, created, agents_text, registered = [], [], None, False
    try:
        for folder in reversed([target, *target.parents]):
            if not folder.exists():
                created.append(folder)
        target.mkdir(parents=True, exist_ok=True)
        for item in MOVE_ITEMS:
            if (source / item).exists():
                (source / item).rename(target / item)
                moved.append(item)
        agents = target / "AGENTS.md"
        if agents.is_file():
            agents_text = agents.read_text("utf-8")
            okf.write_text(agents, _new_container_text(agents_text, old, new))
        registry.add(root, GRAPH, f"{new}bundle")
        registered = True
    except Exception as error:
        left = _undo_move(root, old, new, moved, created, agents_text, registered)
        if left:
            raise DataError(f"the move failed ({error}) and the undo failed: {'; '.join(left)}. "
                            f"Look at {old} and {new}, then move each item back by hand.") from error
        raise DataError(f"the move failed, so the graph is at {old}: {error}") from error
    bundle = target / "bundle"
    try:
        if not any(source.iterdir()):
            source.rmdir()
    except OSError as error:
        raise DataError(f"the graph is at {new}, but the old folder {old} was not removed: {error}") from error
    try:
        _log(bundle, "Upgrade", f"moved {old} to {new}", actor or plugin_actor())
        graph_regen.write(root)
    except Exception as error:
        raise DataError(f"the graph is at {new}, but the log entry or regen failed: {error}") from error
    return bundle


def _undo_move(root, old, new, moved, created, agents_text, registered) -> list[str]:
    """Put everything back. Each step runs, also after an error. Return one line for each step that failed."""
    source, target = root / old, root / new
    left = []

    def step(what, action) -> None:
        try:
            action()
        except Exception as error:
            left.append(f"{what}: {error}")

    if registered:
        step(f"the registry still names {new}bundle", lambda: registry.add(root, GRAPH, f"{old}bundle"))
    if agents_text is not None:
        step(f"{new}AGENTS.md has the new paths", lambda: okf.write_text(target / "AGENTS.md", agents_text))
    for item in reversed(moved):
        step(f"{item} is still in {new}", lambda item=item: (target / item).rename(source / item))
    for folder in reversed(created):
        try:
            folder.rmdir()
        except OSError:
            pass
    return left


def log(root, operation, text, actor=None) -> Path:
    """Write 1 entry file in log/ and return its path."""
    if operation not in OPERATIONS:
        raise UsageError(f"{operation!r} is not an operation: use {', '.join(OPERATIONS)}")
    return _log(bundle_dir(root), operation, text, actor or plugin_actor())


def read_log(root, since=None, limit=None) -> str:
    """The entries of log/ and log.md, newest first, under ## YYYY-MM-DD headings."""
    entries = logbook.read_entries(bundle_dir(root))
    if since:
        entries = [item for item in entries if item[0] >= since]
    if limit is not None:
        entries = entries[:limit]
    return logbook.render(entries)
