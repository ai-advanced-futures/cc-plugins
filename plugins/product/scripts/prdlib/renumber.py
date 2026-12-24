"""`prd.py renumber OLD [NEW]`: give a page that the branch added a new ID
(STORY-356).

A page that the merge base with the base ref holds keeps its ID, because an
ID on `main` is permanent (D-10560). Each refusal exits 2 and writes nothing.
"""
import re
from datetime import datetime, timezone
from pathlib import Path

from bundle_files import move, write_text

from . import UsageError, idclash, ids, logbook, regen
from .lock import write_lock
from .page import load_page
from .registry import ID_RE, TYPES
from .textsafe import escape_controls
from .tree import BUNDLES, bundle_dir, iter_pages


def _pages(root: Path) -> list[tuple[str, Path]]:
    found: list[tuple[str, Path]] = []
    for bundle in BUNDLES:
        base = bundle_dir(root, bundle)
        if base.is_dir():
            found.extend((bundle, path) for path in iter_pages(base))
    return found


def _refuse(text: str) -> None:
    raise UsageError(f"renumber writes nothing: {text}")


def _git(call, *arguments):
    try:
        return call(*arguments)
    except idclash.GitFailure as error:
        _refuse(str(error))


def renumber(root: Path, old: str, new: str | None, ref: str,
             actor: str) -> tuple[str, list[Path], list[str]]:
    """(NEW, the changed files, the lines that still name OLD)."""
    with write_lock(root):
        if idclash.merge_in_progress(root):
            _refuse("a merge is in progress. Run: "
                    + idclash.MERGE_ORDER.format(id=old))
        pages = _pages(root)
        found = [(b, p) for b, p in pages if p.stem == old]
        if not found:
            _refuse(f"no page has the ID {escape_controls(old)}")
        bundle, path = found[0]
        spec = TYPES.get(load_page(path).type)
        if spec is None or spec.prefix is None:
            _refuse(f"{escape_controls(old)} is not a page with an ID")
        assert spec is not None and spec.prefix is not None
        merge_base = _git(idclash.merge_base, root, ref)
        if old in _git(idclash.ids_on, root, merge_base):
            _refuse(f"{old} is on the merge base with {escape_controls(ref)}. "
                    f"An ID on the base keeps its number.")
        on_ref = _git(idclash.ids_on, root, ref)
        in_tree = {p.stem for _b, p in pages}
        if new is None:
            new = ids.next_id(root, spec.name)
            first = ID_RE.match(new)
            assert first is not None
            number = int(first.group(2))
            while new in on_ref or new in in_tree:
                number += 1
                new = f"{spec.prefix}-{number:0{ids.MIN_DIGITS}d}"
        else:
            match = ID_RE.match(new)
            if not match or match.group(1) != spec.prefix:
                _refuse(f"{escape_controls(new)} is not a {spec.name} ID "
                        f"({spec.prefix}-NN)")
            if new in in_tree or new in on_ref:
                _refuse(f"{new} is used in the work tree or on "
                        f"{escape_controls(ref)}")

        new_path = path.with_name(f"{new}.md")
        move(root, path, new_path)
        changed = [new_path]
        target = re.compile(r"(?<=/)" + re.escape(old) + r"\.md\b")
        local = re.compile(r"\]\(" + re.escape(old) + r"\.md\)")
        title = re.compile(r"^# " + re.escape(old) + r":", re.M)
        for _bundle, page in _pages(root):
            text = page.read_text(encoding="utf-8")
            updated = target.sub(f"{new}.md", text)
            updated = local.sub(f"]({new}.md)", updated)
            if page == new_path:
                updated = title.sub(f"# {new}:", updated, count=1)
            if updated != text:
                write_text(root, page, updated)
                if page not in changed:
                    changed.append(page)
        changed.extend(p for p in regen.write_locked(root) if p not in changed)
        when = datetime.now(timezone.utc)
        log = bundle_dir(root, bundle) / "log.md"
        logbook.append_entries(root, log, [
            f"* **Renumber**: {old} -> {new}, by {actor}, at "
            f"{logbook.timestamp(when)}"], when)
        changed.append(log)

        word = re.compile(r"\b" + re.escape(old) + r"\b")
        left = []
        for _bundle, page in _pages(root):
            for number, line in enumerate(
                    page.read_text(encoding="utf-8").splitlines(), 1):
                if word.search(line):
                    left.append(f"{page.relative_to(root)}:{number}")
    return new, changed, left
