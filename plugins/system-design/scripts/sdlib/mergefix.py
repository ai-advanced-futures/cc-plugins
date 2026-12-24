"""resolve-merge: settle the conflicts of a git merge in the bundle that need no person.

README.md lists what the command settles, what stays open, and the exit codes. The 3 versions of each file come from
the index of git: a section between conflict markers does not hold the full base (the style `zdiff3` moves lines out of
it), and a page can hold such lines as text. The files are written after the last git command, so a git that fails
changes no file.
"""
from __future__ import annotations

import io
import os
import re
import signal
import subprocess
import tempfile
from collections import Counter
from contextlib import suppress
from dataclasses import dataclass, field
from functools import cache, partial
from itertools import chain
from pathlib import Path

from bundle_files import write_text
from sdlib import UsageError, regen, schema
from sdlib.bundle import bundle_dir, hidden, is_page, printable
from sdlib.page import FRONTMATTER_RE, Page, decode, dump, ordered, parse_text
from sdlib.writer import PROTECTED_KEYS, load_set_value

MARKER_RE = re.compile(r"^(?:<{7,}|\|{7,}|>{7,}) .*", re.MULTILINE)
PAGE_ID_RE = re.compile(r"\s*# ([A-Z]+-\d+):")
OURS_KEYS = ("generated",)
PERSON_KEYS = set(PROTECTED_KEYS) - set(OURS_KEYS)
PLAIN_MODES = ("100644", "100755")
SIDES = ("HEAD", "MERGE_HEAD", "CHERRY_PICK_HEAD", "REBASE_HEAD", "REVERT_HEAD^")
SYSTEM = Path("system.md")
SETTLE_FIRST = ("settle this page first and in 1 edit, because regen drops hand text that is in a generated block: delete each "
                "mark and each generated line, and keep the hand text with the changes of both sides. Regen writes the block "
                "again. When the text is not in the file any more, git show :./<path> prints it (AUTO_MERGE:./<path> for a page "
                "with a conflict). Then run git add on this page only, because the text of another such page can be only in the "
                "index. Look for this line: ")
RENAMED = "git saw a rename, so a version of this page is from another page"
GIT = ("git", "--no-literal-pathspecs", "-c", "safe.bareRepository=explicit", "-c", "core.fsmonitor=false")
GIT_TIMEOUT = 60
REPO_ENV_KEYS = (
    "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_CONFIG", "GIT_OBJECT_DIRECTORY", "GIT_DIR", "GIT_WORK_TREE",
    "GIT_IMPLICIT_WORK_TREE", "GIT_GRAFT_FILE", "GIT_INDEX_FILE", "GIT_NO_REPLACE_OBJECTS", "GIT_REPLACE_REF_BASE",
    "GIT_PREFIX", "GIT_SHALLOW_FILE", "GIT_COMMON_DIR", "GIT_NAMESPACE",
)
MISSING = object()


@dataclass
class Result:
    path: Path
    open_lines: list[str] = field(default_factory=list)
    text: str | None = None


def _lines(text, rule=str) -> Counter:
    """The lines of the text of a page, without its frontmatter, and the number of each. Regen cuts the text at a mark also in
    the middle of a line, so each mark is a line here."""
    return Counter(regen.MARK_RE.sub(r"\n\g<0>\n", rule(FRONTMATTER_RE.sub("", text))).split("\n"))


def _markers(text) -> set[str]:
    """The lines that look like a conflict marker, also in a block. With its line break, none is equal to a line of `_lines`."""
    return {f"{line}\n" for line in MARKER_RE.findall(text)}


def side_lines(text) -> set[str]:
    """The hand text of 1 version of a file, and its `_markers`."""
    return {*_lines(text, regen.strip_generated), *_markers(text)}


def merge_keys(base, ours, theirs, ours_keys=(), person_keys=()):
    """The merged mapping and the keys that stay a conflict: a 3-way merge of each key."""
    merged, open_keys = {}, []
    for key in ours | theirs:
        o, t, b = (side.get(key, MISSING) for side in (ours, theirs, base))
        if o == t:
            value = o
        elif key in person_keys:
            value = o
            open_keys.append(key)
        elif t == b:
            value = o
        elif o == b:
            value = t
        elif key in ours_keys:
            value = o
        else:
            value = merge_list(b, o, t)
            if value is None:
                value = o
                open_keys.append(key)
        if value is not MISSING:
            merged[key] = value
    return merged, open_keys


def merge_list(base, ours, theirs):
    """The 3-way merge of a list, or None when only a person can merge it.

    Rows that each have a `key` merge row by row. Each other list has no row identity: a changed row shows as 1
    removed item and 1 added item. So an item that both sides removed, together with an added item, is a conflict,
    because the added item can be the new form of the removed one.
    """
    old = [] if base is MISSING else base
    if not all(isinstance(x, list) for x in (old, ours, theirs)):
        return None
    if all(_keyed(x) for x in (old, ours, theirs)):
        rows, clash = merge_keys(*({row["key"]: row for row in side} for side in (old, ours, theirs)))
        return None if clash else list(rows.values())
    if any(x not in ours and x not in theirs for x in old) and any(x not in old for x in ours + theirs):
        return None
    return [x for x in ours if x in theirs or x not in old] + [x for x in theirs if x not in ours and x not in old]


def _keyed(rows) -> bool:
    keys = [row.get("key") if isinstance(row, dict) else None for row in rows]
    return all(isinstance(k, str) for k in keys) and len(set(keys)) == len(keys)


def merge_text(base, ours, theirs, *options) -> tuple[int, str]:
    """The number of conflicts (at most 127), and the merge with the markers of git, in the style `merge` on each machine.
    With the option --ours or --theirs, each conflict gets the text of that side, and the merge has no markers."""
    with tempfile.TemporaryDirectory() as folder:
        for name, text in (("ours", ours), ("base", base), ("theirs", theirs)):
            write_text(folder, Path(folder) / name, text)
        conflicts, output = _git(folder, "merge-file", "--no-diff3", *options, "-p", "ours", "base", "theirs", most=127)
    return conflicts, output.decode("utf-8")


def merge_body(base, ours, theirs):
    """The merged text, or None when a conflict stays.

    An empty LINKS block takes its place at the end of each version. Without it, a change of the last paragraph
    and a new paragraph after it are a conflict, but git merges them in the page with its block.
    """
    end = f"\n\n{regen.LINKS_START}\n{regen.LINKS_END}\n"
    base, ours, theirs = (text.rstrip("\n") + end for text in (base, ours, theirs))
    if ours == theirs or theirs == base:
        merged = ours
    elif ours == base:
        merged = theirs
    else:
        conflicts, merged = merge_text(base, ours, theirs)
        if conflicts:
            return None
    return merged.removesuffix(end) + "\n"


def _page(text) -> Page | None:
    """The page, or None when the text has no frontmatter mapping."""
    page = parse_text("", text, load_set_value)
    return page if page.frontmatter is not None and all(isinstance(key, str) for key in page.frontmatter) else None


def merge_page(path, base, ours, theirs, strip=regen.strip_generated) -> Result:
    """The merged text of 1 page, or what stays open. The base is None when git has none. `strip` takes the generated text
    out of a page, because regen writes it again."""
    was, mine, other = (_page(text) for text in ("---\n{}\n---\n" if base is None else base, ours, theirs))
    if not (was and mine and other):
        return Result(path, ["a version has no frontmatter that parses"])
    page_id = PAGE_ID_RE.match(was.body)
    if page_id and page_id[1] != path.stem:
        return Result(path, [RENAMED])
    merged, open_keys = merge_keys(was.frontmatter, mine.frontmatter, other.frontmatter, OURS_KEYS, PERSON_KEYS)
    open_lines = [f"frontmatter key {printable(k)}" for k in open_keys]
    if merged == mine.frontmatter:
        head = mine.head
    elif merged == other.frontmatter:
        head = other.head
    else:
        type_name = merged.get("type")
        key_order = schema.types().get(type_name, {}).get("key_order", []) if isinstance(type_name, str) else []
        head = dump(ordered(merged, key_order), "")
    body = merge_body(*(strip(page.body) for page in (was, mine, other)))
    if body is None:
        open_lines.append("body text that both sides changed")
    return Result(path, open_lines, None if open_lines else head + body)


def _git(folder, *args, most=0, feed=()) -> tuple[int, bytes]:
    """The exit code and the output of a git command that reads. `feed` is its input, 1 name for each line. A run that
    fails is an error, and so is an exit code above `most`. At the time limit, the full process group stops. A git hook
    or an alias sets variables that name a repository. They go out, so `folder` alone selects the repository."""
    names = "".join(f"{name}\n" for name in feed).encode()
    env = {key: value for key, value in os.environ.items() if key not in REPO_ENV_KEYS}
    try:
        with subprocess.Popen([*GIT, "-C", str(folder), *args], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, start_new_session=True, env=env) as child:
            try:
                out, err = child.communicate(names, timeout=GIT_TIMEOUT)
            except subprocess.TimeoutExpired as error:
                with suppress(OSError):
                    if hasattr(os, "killpg"):
                        os.killpg(child.pid, signal.SIGKILL)
                    else:
                        child.kill()
                raise UsageError(f"git {args[0]} did not end in {GIT_TIMEOUT} s") from error
    except OSError as error:
        raise UsageError(f"git {args[0]} did not run: {error}") from error
    if not 0 <= child.returncode <= most:
        raise UsageError(f"git {args[0]} failed: {err.decode('utf-8', 'replace').strip()}")
    return child.returncode, out


def _in_folder_on_disk(path, directory) -> bool:
    for parent in path.parents:
        with suppress(OSError):
            if parent.samefile(directory):
                return True
    return False


def _listed(directory, *args):
    """(the 3 fields, the name) of each entry that a git command lists with -z."""
    for entry in os.fsdecode(_git(directory, *args)[1]).split("\0")[:-1]:
        fields, name = entry.split("\t", 1)
        yield fields.split(" "), name


def unmerged(directory) -> dict:
    """The conflicted files of the folder, from the index: {path: {stage: (mode, blob)}}. Stage 1 is the base.

    The list of git holds the full repository, because git can have a file of the folder under another name of it."""
    files: dict = {}
    for (mode, blob, stage), name in _listed(directory, "ls-files", "-u", "-z", "--", ":/"):
        path = Path(os.path.normpath(directory / name))
        if directory in path.parents or _in_folder_on_disk(path, directory):
            files.setdefault(path, {})[int(stage)] = (mode, blob)
    return files


def index_pages(directory) -> dict:
    """The versions of each Markdown file of the folder in the index, without the base: {path: [blob]}. A file with no
    conflict has 1 version, the merge of git. The work file can differ, because a hook can run regen before this command
    and git can convert a file."""
    pages: dict = {}
    for (mode, blob, stage), name in _listed(directory, "ls-files", "-s", "-z"):
        if stage != "1" and mode in PLAIN_MODES and name.endswith(".md"):
            pages.setdefault(directory / name, []).append(blob)
    return pages


def side_pages(directory) -> list[dict]:
    """The Markdown files of the folder in each commit that git joins, with HEAD as the first: {path: blob}."""
    _, trees = _git(directory, "cat-file", "--batch-check", feed=[f"{name}^{{tree}}" for name in SIDES])
    return [{directory / name: blob for (mode, _, blob), name in _listed(directory, "ls-tree", "-r", "-z", tree)
             if mode in PLAIN_MODES and name.endswith(".md") and not hidden(Path(name))}
            for tree in re.findall(r"(?m)^(\w+) tree ", trees.decode())]


def read_blobs(directory, names) -> dict:
    """The bytes of each blob, from 1 git command."""
    names, blobs = dict.fromkeys(names), {}
    out = io.BytesIO(_git(directory, "cat-file", "--batch", feed=names)[1])
    for name in names:
        info = out.readline().split()
        if len(info) != 3:
            raise UsageError(f"git cat-file failed: no object {name}")
        blobs[name] = out.read(int(info[2]))
        out.read(1)
    return blobs


def settle(directory, path, versions, contents, sides) -> Result:
    """The merged text of 1 conflicted file, or what stays open. `versions` is {stage: (mode, blob)}."""
    if directory not in path.parents:
        return Result(path, ["git has the folder of the graph under another name"])
    whole, rel = path in regen.whole_files(directory), path.relative_to(directory)
    page = is_page(rel) and is_page(Path(str(rel).casefold()))
    if not whole and not page and rel != Path("manifest.md"):
        return Result(path, ["not a page file"])
    if any(mode not in PLAIN_MODES for mode, _ in versions.values()):
        return Result(path, ["a version is not a plain file"])
    blobs = {stage: contents[blob] for stage, (_, blob) in versions.items()}
    try:
        if any(b"\0" in blob for blob in blobs.values()):
            raise ValueError("a NUL byte")
        base, ours, theirs = (decode(blobs[n]) if n in blobs else None for n in (1, 2, 3))
    except ValueError:
        return Result(path, ["a version is not plain UTF-8 text"])
    if whole:
        return Result(path, text=ours if ours is not None else theirs)
    if ours is None or theirs is None:
        return Result(path, ["1 side deleted the file"])
    if sides[0].get(path) != versions[2][1] or all(side.get(path) != versions[3][1] for side in sides[1:]):
        return Result(path, [RENAMED])
    try:
        result = merge_page(path, base, ours, theirs, regen.strip_generated if page else str)
    except RecursionError:
        return Result(path, ["the frontmatter holds a value with too many levels"])
    if _not_added(path, result.text):
        return Result(path, ["no conflict marker in the file: check the text, then run git add on it"])
    return result


def _not_added(path, text) -> bool:
    """True when the work file has no conflict marker of git and is not the text of an earlier run of this command.
    A line of the page can look like a marker, so the count of these lines in the merged text is the limit."""
    work = regen.current(path) or ""
    if len(MARKER_RE.findall(work)) > len(MARKER_RE.findall(text or "")):
        return False
    return text is None or _own(work) != _own(text)


def _own(text) -> tuple[str, str]:
    """The frontmatter and the hand text of a page. A mark in the frontmatter is only text."""
    body = FRONTMATTER_RE.sub("", text)
    return text.removesuffix(body), regen.strip_generated(body)


def _is_text(line) -> bool:
    """False for an empty line, a mark of a generated block, and the line that git writes between 2 sides."""
    return bool(line.strip().strip("=")) and not regen.MARK_RE.fullmatch(line)


def _in_blocks(text) -> Counter:
    """The lines of a page that regen takes out, because they are in a generated block."""
    return _lines(text) - _lines(text, regen.strip_generated)


def _beside_a_mark(text) -> set[str]:
    """The text on the line of a mark. Regen writes each mark on a line of its own, so this is hand text."""
    return {part for line in text.split("\n") if regen.MARK_RE.search(line) for part in regen.MARK_RE.split(line)}


def _leftover(rel, text, versions, merges, final, known) -> str:
    """Why a file stays open after the merge, or an empty text. `text` is the text of the file, or None when it does not decode.
    `versions` are the texts of the file in the index. `merges` are 2 merges that a person can take, or None for a file with no
    conflict. `final` is the text that regen writes (for an open page, from our side), or None when the frontmatter of the page
    does not parse.

    A line is lost when 1 of these texts has it in a block, and the file or a merge has it more times than the page after regen.
    While the file has the markers of git, a person can take each merge, so a merge keeps only its own hand text. `known` tells
    if a commit that git joins has the line in its `side_lines`. These commits can miss hand text: a rebase can have joined it in
    an earlier step, and git names only 1 commit of a squash merge. So a line that has not the form of a link row or of a
    conflict marker is hand text too, and so is text on the line of a mark. The blocks of system.md have no such form."""
    conflict = text is None or not all(map(known, _markers(text)))
    if conflict and merges is None:
        return "cannot read the file" if text is None else "conflict markers, and no conflict of this file in the index of git"
    if not is_page(rel):
        return ""
    made = _in_blocks(final or "")
    merges = versions if merges is None else merges
    kept = merges if conflict else [text]
    seen = dict.fromkeys((*kept, *merges, *versions))
    in_a_block = set().union(*map(_in_blocks, seen))
    beside = set().union(*map(_beside_a_mark, seen))

    def lost(version):
        after = _lines(version if conflict else text, regen.strip_generated) + made
        return [line for line in filter(_is_text, _lines(version) - after) if line in in_a_block
                and (rel != SYSTEM and not regen.LINK_ROW_RE.match(line) and not MARKER_RE.match(line) or line in beside
                     or line not in after and known(line))]

    found = [line for version in dict.fromkeys((*kept, *merges)) for line in lost(version)]
    found += [line for version in kept for line in filter(regen.MARK_RE.fullmatch, _lines(version, regen.strip_generated))]
    return SETTLE_FIRST + repr(found[0][:100]) if found else ""


def run(root) -> list[Result]:
    """Settle each conflicted file of the bundle. When no conflict stays open, run regen.

    For a file that a side does not have, the other version can be any file of that side, because git follows a rename."""
    directory = bundle_dir(root).resolve()
    stages, index, sides = unmerged(directory), index_pages(directory), side_pages(directory)
    if stages and len(sides) < 2:
        raise UsageError("git does not name the 2 sides of this conflict, so settle it by hand. This command works in a "
                         "merge, a rebase, a cherry-pick and a revert, and not after git merge --squash, git stash or git am")
    plain = [blob for versions in stages.values() for mode, blob in versions.values() if mode in PLAIN_MODES]
    blobs = read_blobs(directory, chain(plain, *index.values(), *(side.values() for side in sides)))
    results = {path: settle(directory, path, versions, blobs, sides) for path, versions in sorted(stages.items())}
    texts = {path: result.text for path, result in results.items() if result.text is not None}
    ours = {path: decode(blobs[index[path][0]], "replace") for path in stages if path in index}
    plan = regen.expected(root, directory, texts=ours | texts)

    @cache
    def lines(blob):
        return side_lines(decode(blobs[blob], "replace"))

    @cache
    def every(number):
        return set().union(*map(lines, sides[number].values()))

    def known(path, line):
        return any(line in (lines(side[path]) if path in side else every(number)) for number, side in enumerate(sides))

    def merges(path, versions):
        """2 merges that a person can take: 1 with our side at each conflict, and 1 with the other side. An old line that git
        changes or deletes with no conflict is not in them. The base is empty when git has none, and git merges no NUL."""
        base = decode(blobs.get(stages[path].get(1, ("", ""))[1], b""), "replace")
        if len(versions) < 2 or any("\0" in text for text in (base, *versions)):
            return versions
        return [merge_text(base, *versions, side)[1] for side in ("--ours", "--theirs")]

    for path in sorted(set(directory.rglob("*.md")) - regen.whole_files(directory)):
        rel = path.relative_to(directory)
        if hidden(rel) or not path.is_file():
            continue
        versions = [decode(blobs[blob], "replace") for blob in index.get(path, [])]
        both = merges(path, versions) if path in stages else None
        why = _leftover(rel, texts.get(path) or regen.current(path), versions, both, plan.get(path), partial(known, path))
        if why:
            results[path] = Result(path, [*results.get(path, Result(path)).open_lines, why])
    for result in results.values():
        if result.text is not None:
            write_text(root, result.path, result.text)
    if not any(result.open_lines for result in results.values()):
        regen.write(root)
    return list(results.values())
