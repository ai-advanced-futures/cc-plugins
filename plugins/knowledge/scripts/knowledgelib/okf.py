"""OKF v0.2 pages: read, write, and find links. PyYAML only."""
from __future__ import annotations

import bisect
import datetime as _dt
import errno
import os
import re
import shutil
import tempfile
import time
from contextvars import ContextVar, Token
from dataclasses import dataclass
from pathlib import Path

import yaml

from knowledgelib import FileError, WriteRefused

FRONTMATTER_RE = re.compile(r"\A---\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|\Z)", re.DOTALL)
LINKS_START = "<!-- LINKS:START (generated, do not edit) -->"
LINKS_END = "<!-- LINKS:END -->"
GRAPH_LINK_RE = re.compile(r"^([a-z][a-z0-9-]*):(/[^/\s]\S*)$")
BODY_GRAPH_RE = re.compile(r"(?<![\w/:.-])([a-z][a-z0-9-]*):(/[A-Za-z0-9._-][A-Za-z0-9._/-]*\.md)")
BODY_LINK_RE = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")
EXTERNAL_RE = re.compile(r"^(?:[a-z][a-z0-9+.-]*:|//|#)")
# [[key]], [[key#part]], [[key|text]]: the key starts with a letter or a digit, and no "(" follows the "]]".
BODY_WIKI_RE = re.compile(r"\[\[([A-Za-z0-9][^\[\]|#\n]*)(?:#[^\[\]|\n]*)?(?:\|[^\[\]\n]*)?\]\](?!\()")
FENCE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
CODE_SPAN_RE = re.compile(r"(?<!`)(`+)(?!`).+?(?<!`)\1(?!`)")
SKIP_KEYS = ("generated", "verified")
# A short file lock on Windows (an antivirus or an indexer): errno 13 or 22, or Windows error 32 or 33
# (ERROR_SHARING_VIOLATION, ERROR_LOCK_VIOLATION). 5 tries, with these waits in seconds between them.
RETRY_ERRNOS = (errno.EACCES, errno.EINVAL)
RETRY_WINERRORS = (32, 33)
RETRY_WAITS = (0.1, 0.2, 0.4, 0.8)


def oneline(value) -> str:
    return " ".join(str(value or "").split())


def label(value) -> str:
    """A title as the label of a markdown link: one line, with \\ [ ] < > and the backtick escaped."""
    return re.sub(r"([\\\[\]<>`])", r"\\\1", oneline(value))


def shown(root, path) -> str:
    try:
        return Path(path).relative_to(root).as_posix()
    except ValueError:
        return str(path)


@dataclass
class Page:
    path: Path
    frontmatter: dict | None
    body: str
    error: str = ""

    @property
    def type(self):
        return (self.frontmatter or {}).get("type")


def short_lock(error) -> bool:
    """True for an error that a short file lock gives on Windows, so that a new try can pass."""
    return error.errno in RETRY_ERRNOS or getattr(error, "winerror", None) in RETRY_WINERRORS


def _retry(path, verb, action):
    """Run action. After a short lock, wait and try again, 5 tries in all. Raise FileError at the end."""
    for tries, wait in enumerate((*RETRY_WAITS, None), start=1):
        try:
            return action()
        except OSError as error:
            if wait is None or not short_lock(error):
                raise FileError(path, verb, error, tries) from error
            time.sleep(wait)


def read_text(path) -> str:
    """The text of path, with each CRLF line end changed to LF (STORY-182)."""

    def read():
        with open(path, encoding="utf-8", newline="") as handle:
            return handle.read().replace("\r\n", "\n")

    return _retry(path, "reading", read)


_GRAPH_ROOT: ContextVar[tuple[Path, Path] | None] = ContextVar("knowledge_graph_root", default=None)
LINK_HINT = "Remove or change the link in the path of this page, so that the page resolves inside the graph root."
NO_ROOT_HINT = ("The command did not set the graph root, which is a defect of the knowledge plugin, "
                "so a new run fails the same way.")


def confine(root) -> Token:
    """Set the graph root of this run (STORY-215). Return the token, so a test can reset the root."""
    return _GRAPH_ROOT.set((Path(root).absolute(), Path(root).resolve()))


def _new_mode() -> int:
    """The mode of a new page: 0o666 less the umask (os.umask can only be read by a set)."""
    mask = os.umask(0o022)
    os.umask(mask)
    return 0o666 & ~mask


def check_write(path) -> Path:
    """The real path that a write of path goes to. A link inside the graph root is followed. A page under the
    root that resolves to a place outside the root stops with WriteRefused, a FileError (STORY-215). A path
    that is not under the root (the code gives it) is permitted."""
    path = Path(path)
    root = _GRAPH_ROOT.get()
    if root is None:
        raise WriteRefused(path, f"no graph root is set for this run, so the page {path} is not written",
                           NO_ROOT_HINT)
    given, real = root
    target = path.resolve()
    absolute = path.absolute()
    if (absolute.is_relative_to(given) or absolute.is_relative_to(real)) and not target.is_relative_to(real):
        raise WriteRefused(path, f"the page {path} is a link to a place outside the graph root, so it is not written",
                           LINK_HINT)
    return target


def write_text(path, text) -> None:
    """Write text to a temporary file with a name that no one can guess, in the folder of the page, then put
    it at path with os.replace, so a write that fails leaves the old file. check_write gives the place of the
    write: a link inside the graph root keeps its place, and the write goes to its target."""
    path = Path(path)
    target = check_write(path)
    target.parent.mkdir(parents=True, exist_ok=True)

    def write():
        fd, name = tempfile.mkstemp(dir=target.parent, prefix=f".{target.name}.", suffix=".tmp")
        temp = Path(name)
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="") as handle:
                handle.write(text)
            if target.exists():
                shutil.copymode(target, temp)
            else:
                os.chmod(temp, _new_mode())
            os.replace(temp, target)
        finally:
            if os.path.lexists(temp):
                try:
                    temp.unlink()
                except OSError:
                    pass

    _retry(path, "writing", write)


def create_text(path, text) -> bool:
    """Make the new file path with text (mode x, LF line ends), and retry a short lock. Return False and
    write nothing when path exists."""

    def create():
        try:
            with open(path, "x", encoding="utf-8", newline="") as handle:
                handle.write(text)
        except FileExistsError:
            return False
        return True

    return _retry(path, "writing", create)


def append_text(path, text) -> None:
    """Add text at the end of path with LF line ends, and retry a short lock."""

    def append():
        with open(path, "a", encoding="utf-8", newline="\n") as handle:
            handle.write(text)

    _retry(path, "writing", append)


def normalise(value):
    if isinstance(value, (_dt.datetime, _dt.date)):
        return value.isoformat()
    if isinstance(value, dict):
        return {k: normalise(v) for k, v in value.items()}
    if isinstance(value, list):
        return [normalise(v) for v in value]
    return value


def parse_text(path, text) -> Page:
    match = FRONTMATTER_RE.match(text)
    if not match:
        return Page(Path(path), None, text, "the file has no frontmatter")
    rest = text[match.end():]
    try:
        data = yaml.safe_load(match.group(1))
    except yaml.YAMLError as error:
        return Page(Path(path), None, rest, f"the frontmatter does not parse: {error.__class__.__name__}")
    if not isinstance(data, dict):
        return Page(Path(path), None, rest, "the frontmatter is not a mapping")
    return Page(Path(path), normalise(data), rest)


def read_page(path) -> Page:
    return parse_text(path, read_text(path))


def dump(frontmatter, body) -> str:
    head = yaml.safe_dump(frontmatter, sort_keys=False, allow_unicode=True, width=1000)
    return f"---\n{head}---\n{body}"


def strip_links_block(text) -> str:
    start = text.find(LINKS_START)
    if start < 0:
        return text
    end = text.find(LINKS_END, start)
    end = len(text) if end < 0 else end + len(LINKS_END)
    return text[:start] + text[end:].lstrip("\n")


def size_of(text) -> tuple[int, int]:
    rest = strip_links_block(text)
    return len(rest.splitlines()), len(rest.split())


def bundle_pages(bundle) -> list[Path]:
    bundle = Path(bundle)
    found = []
    for path in bundle.rglob("*.md"):
        rel = path.relative_to(bundle)
        if path.name == "index.md" or any(part.startswith(".") for part in rel.parts):
            continue
        if len(rel.parts) == 1 and path.name in ("log.md", "manifest.md"):
            continue
        # The `log/` folder at the bundle root holds the entry files of the
        # log (STORY-109, ADR-0041). They have no frontmatter and are not pages.
        if len(rel.parts) > 1 and rel.parts[0] == "log":
            continue
        found.append(path)
    return sorted(found)


def bundle_path(bundle, path) -> str:
    return "/" + Path(path).relative_to(Path(bundle)).as_posix()


def is_link(value: str) -> bool:
    if value.startswith("/") and not value.startswith("//"):
        return ".md" in value
    return bool(GRAPH_LINK_RE.match(value))


BARE_GRAPH_LINK_RE = re.compile(r"^([a-z][a-z0-9-]*):([^/\s]\S*)$")


def bare_key(value: str) -> str:
    """The full form of a key or a link target that has no slash at the start or after the colon.

    Git Bash changes an argument that starts with "/" into a Windows path before it starts uv.exe,
    so a skill writes "index.md" for "/index.md" and "<graph>:<path>" for "<graph>:/<path>"."""
    found = BARE_GRAPH_LINK_RE.match(value)
    if found:
        return f"{found.group(1)}:/{found.group(2)}"
    if value.endswith(".md") and not value.startswith("/") and ":" not in value:
        return "/" + value
    return value


def frontmatter_links(data) -> list[tuple[str, str]]:
    found = []

    def walk(field, value):
        if isinstance(value, str):
            if is_link(value.strip()):
                found.append((field, value.strip()))
        elif isinstance(value, list):
            for item in value:
                walk(field, item)
        elif isinstance(value, dict):
            for item in value.values():
                walk(field, item)

    for key, value in (data or {}).items():
        if key not in SKIP_KEYS:
            walk(key, value)
    return found


@dataclass(frozen=True)
class BodyLink:
    """1 link of a page body. kind: "path" (/<path>), "relative" (from the folder of the page),
    "graph" (<graph>:/<path>) or "wiki" ([[key]]). link: the bundle path, the graph link, or the key.
    text: the link as the page writes it. line: the line of text in the body, from 1."""
    kind: str
    link: str
    text: str
    line: int


def code_spans(body) -> list[tuple[int, int]]:
    """The start and end of each fenced code block and each code span of a body."""
    spans, fence, start, pos = [], None, 0, 0
    for line in body.splitlines(keepends=True):
        match = FENCE_RE.match(line.rstrip("\r\n"))
        if fence is None and match and not (match.group(1)[0] == "`" and "`" in match.group(2)):
            fence, start = match.group(1), pos
        elif fence is not None and match and match.group(1)[0] == fence[0] \
                and len(match.group(1)) >= len(fence) and not match.group(2).strip():
            spans.append((start, pos + len(line)))
            fence = None
        elif fence is None:
            spans += [(pos + m.start(), pos + m.end()) for m in CODE_SPAN_RE.finditer(line)]
        pos += len(line)
    if fence is not None:
        spans.append((start, len(body)))
    return spans


def body_links(page_file, bundle, body, unique=True) -> list[BodyLink]:
    """The links of a body, in the order of the forms. With unique, each link only at its first place."""
    root = Path(bundle).resolve()
    start = body.find(LINKS_START)
    end = len(body) if start < 0 or body.find(LINKS_END, start) < 0 else body.find(LINKS_END, start) + len(LINKS_END)
    block = (start, end) if start >= 0 else (len(body), len(body))
    code = code_spans(body)
    starts = [a for a, _ in code]
    breaks = [m.start() for m in re.finditer("\n", body)]

    def line_of(pos):
        return bisect.bisect_left(breaks, pos) + 1

    def in_code(pos):
        i = bisect.bisect_right(starts, pos) - 1
        return i >= 0 and pos < code[i][1]

    found, seen = [], set()

    def add(kind, link, text, pos):
        if block[0] <= pos < block[1] or (unique and (kind, link) in seen):
            return
        seen.add((kind, link))
        found.append(BodyLink(kind, link, text, line_of(pos)))

    for match in BODY_LINK_RE.finditer(body):
        raw = match.group(1)
        target = raw.split("#", 1)[0]
        if not target or EXTERNAL_RE.match(raw):
            continue
        if target.startswith("/"):
            kind, link = "path", target
        else:
            try:
                kind, link = "relative", "/" + (Path(page_file).parent / target).resolve().relative_to(root).as_posix()
            except ValueError:
                continue
        if link.endswith(".md"):
            add(kind, link, raw, match.start(1))
    for match in BODY_GRAPH_RE.finditer(body):
        link = f"{match.group(1)}:{match.group(2)}"
        add("graph", link, link, match.start())
    for match in BODY_WIKI_RE.finditer(body):
        if not in_code(match.start()):
            add("wiki", match.group(1).strip(), match.group(0), match.start())
    return found
