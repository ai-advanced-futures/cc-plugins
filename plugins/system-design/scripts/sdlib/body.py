"""The text of a page above its generated blocks: the body command, and the text sync of set (STORY-22)."""
from __future__ import annotations

import re

from sdlib import UsageError, regen

ID_RE = re.compile(r"[A-Z]+-\d+")
MARKERS = (regen.LINKS_START, regen.LINKS_END, "<!-- SD:")

# A copy of plugins/knowledge/scripts/knowledgelib/graph_ops.py. system-design calls knowledge only as a
# subprocess, so it cannot load the knowledge library modules. These copies take the human text (regen.strip_generated).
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


def _replace_section(human, heading, level, text) -> str:
    """The human text with the section of heading replaced by text. The section runs from its heading line
    to the next heading of the same or a higher level, or to the end of the human text."""
    new = text.split("\n")
    if new[0].strip() != heading:
        raise UsageError(f"the text must start with the heading line {heading!r}, so body writes nothing")
    if any(index > 0 and found <= level for index, found in _headings(new)):
        raise UsageError(f"the text holds a second heading of level {level} or higher. "
                         "Use --append for a new section, so body writes nothing")
    lines = human.rstrip("\n").split("\n")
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


def _replace_exact(human, old, text) -> str:
    """The human text with its 1 place of old replaced by text. Hits overlap."""
    hits = [index for index in range(len(human)) if human.startswith(old, index)]
    if not hits:
        raise UsageError("the page has no text equal to the old text, so body writes nothing")
    if len(hits) > 1:
        raise UsageError(f"the old text is in the page {len(hits)} times, so body writes nothing. "
                         "Give more text around it")
    return (human[:hits[0]] + text + human[hits[0] + len(old):]).rstrip("\n") + "\n"


def _first(lines):
    return next((index for index, line in enumerate(lines) if line.strip()), None)


def _h1(path, page, human) -> str:
    """The H1 line of the page, as it is. With no H1: `# <ID>: <title>` on a page with an ID, else `# <title>`."""
    lines = human.split("\n")
    first = _first(lines)
    if first is not None and (first, 1) in _headings(lines):
        return lines[first].strip()
    title = page.frontmatter.get("title", "")
    return f"# {path.stem}: {title}" if ID_RE.fullmatch(path.stem) else f"# {title}"


def write(path, page, text, append=False, section=None, old=None) -> str:
    """The new human text. The caller writes it with writer._write, and regen adds the generated blocks."""
    if not text.strip():
        raise UsageError("the text is empty, so body writes nothing")
    if any(marker in text for marker in MARKERS):
        raise UsageError("the text holds a generated-block marker (LINKS or SD). regen writes those blocks, "
                         "so leave them out")
    text = text.replace("\r\n", "\n").strip("\n")
    if old is not None:
        old = old.replace("\r\n", "\n").strip("\n")
        if not old.strip():
            raise UsageError("the old text is empty, so body writes nothing")
    level = _level(section.strip()) if section is not None else None
    if any(found == 1 for _, found in _headings(text.split("\n"))):
        raise UsageError("the text holds a level-1 heading. body keeps the heading of the page, so leave it out")
    human = regen.strip_generated(page.body)
    if old is not None:
        return _replace_exact(human, old, text)
    if section is not None:
        return _replace_section(human, section.strip(), level, text)
    if append:
        return human.rstrip("\n") + "\n\n" + text + "\n"
    return f"\n{_h1(path, page, human)}\n\n{text}\n"


def _fold(text) -> str:
    return " ".join(str(text).split())


def sync(path, page, frontmatter) -> tuple:
    """(the new human text or None, the NOTE lines) after set changes title or description."""
    human = regen.strip_generated(page.body)
    lines, notes, changed = human.split("\n"), [], False
    first = _first(lines)
    has_h1 = first is not None and (first, 1) in _headings(lines)
    old_title, new_title = page.frontmatter.get("title"), frontmatter.get("title")
    if isinstance(old_title, str) and new_title != old_title:
        forms = {f"# {path.stem}: {old_title}": f"# {path.stem}: {new_title}", f"# {old_title}": f"# {new_title}"}
        if has_h1 and lines[first].strip() in forms:
            lines[first], changed = forms[lines[first].strip()], True
        else:
            notes.append(f"NOTE: {path.stem}: the heading does not repeat the old title, so set did not change it. "
                         "To change the text, run system_design.py body.")
    old_text, new_text = page.frontmatter.get("description"), frontmatter.get("description")
    if isinstance(old_text, str) and old_text.strip() and new_text != old_text:
        start = (first + 1) if has_h1 else len(lines)
        while start < len(lines) and not lines[start].strip():
            start += 1
        stop = start
        while stop < len(lines) and lines[stop].strip() and not HEADING_RE.match(lines[stop]):
            stop += 1
        if stop > start and _fold("\n".join(lines[start:stop])) == _fold(old_text):
            lines[start:stop], changed = [str(new_text or "").strip()], True
        else:
            notes.append(f"NOTE: {path.stem}: no paragraph under the heading repeats the old description, "
                         "so set did not change the text. To change the text, run system_design.py body.")
    return ("\n".join(lines).rstrip("\n") + "\n" if changed else None), notes
