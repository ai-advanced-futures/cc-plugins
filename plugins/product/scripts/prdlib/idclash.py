"""Rule E12: a page that the branch adds has an ID that the base ref holds
(STORY-356).

`next_id` reads the pushed branches, but a branch that is not pushed is not
seen. This check is the backstop: run `git fetch origin`, then
`prd.py check --base origin/main`, before each push of a branch that adds a
page. Each path here is relative to the root, because git runs in the root
and prints the names relative to it.
"""
from pathlib import Path

from . import git
from .registry import ID_RE
from .tree import BUNDLES, PRODUCT_DIR, RESERVED_PAGES

RULE = "E12"
MERGE_ORDER = ("git merge --abort, then prd.py renumber {id}, then the "
               "merge again")


class GitFailure(Exception):
    """A git command that the rule needs failed."""


def _git(root: Path, *arguments) -> str:
    result = git.run(root, *arguments)
    if result is None:
        raise GitFailure("git is missing")
    if result.returncode != 0:
        raise GitFailure(f"git {arguments[0]} failed: "
                         + (result.stderr.strip() or "no message"))
    return result.stdout


def page_id(name: str) -> str | None:
    """The ID of a page file of a bundle, else None."""
    path = Path(name)
    parts = path.parts
    if len(parts) < 4 or "/".join(parts[:2]) != PRODUCT_DIR \
            or parts[2] not in BUNDLES:
        return None
    if path.suffix != ".md" or path.name in RESERVED_PAGES:
        return None
    stem = path.name.removesuffix(".md")
    return stem if ID_RE.match(stem) else None


def ids_on(root: Path, commit: str) -> dict[str, str]:
    """ID -> path of each page of the bundles on one commit."""
    names = _git(root, "ls-tree", "-r", "--name-only", commit, "--",
                 *[f"{PRODUCT_DIR}/{bundle}/" for bundle in BUNDLES])
    found: dict[str, str] = {}
    for name in names.splitlines():
        identifier = page_id(name)
        if identifier:
            found.setdefault(identifier, name)
    return found


def merge_in_progress(root: Path) -> bool:
    return git.ok(root, "rev-parse", "-q", "--verify", "MERGE_HEAD")


def merge_base(root: Path, ref: str) -> str:
    return _git(root, "merge-base", "HEAD", ref).strip()


def _added(root: Path, base: str) -> list[str]:
    """The page files that the work tree adds after `base`: committed or
    staged adds, and new files that git does not track yet."""
    pathspec = [f"{PRODUCT_DIR}/{bundle}/" for bundle in BUNDLES]
    names = _git(root, "diff", "--no-ext-diff", "--no-renames", "--relative",
                 "--name-only", "--diff-filter=A", base, "--", *pathspec)
    names += _git(root, "ls-files", "--others", "--exclude-standard", "--",
                  *pathspec)
    return sorted({n for n in names.splitlines() if page_id(n)})


def _add_add_conflicts(root: Path) -> list[str]:
    """The page files with stage 2 and stage 3 and no stage 1."""
    stages: dict[str, set] = {}
    for line in _git(root, "ls-files", "-u", "--",
                     *[f"{PRODUCT_DIR}/{bundle}/" for bundle in BUNDLES]
                     ).splitlines():
        meta, _tab, name = line.partition("\t")
        stages.setdefault(name, set()).add(meta.split()[-1])
    return sorted(name for name, found in stages.items()
                  if found == {"2", "3"} and page_id(name))


def clashes(root: Path, ref: str) -> list[tuple[str, int, str]]:
    """(path, line, message) for each clash. Raises GitFailure."""
    found = []
    conflicted = []
    if merge_in_progress(root):
        conflicted = _add_add_conflicts(root)
        for name in conflicted:
            identifier = page_id(name)
            found.append((name, 1, f"{identifier} is on both sides of the "
                          f"merge. Run: " + MERGE_ORDER.format(id=identifier)))
    on_ref = ids_on(root, ref)
    for name in _added(root, merge_base(root, ref)):
        identifier = page_id(name)
        if name in conflicted or identifier not in on_ref:
            continue
        found.append((name, 1, f"{identifier} is also on {ref} at "
                      f"{on_ref[identifier]}. Run: prd.py renumber "
                      f"{identifier}"))
    return found
