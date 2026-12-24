#!/usr/bin/env python3
"""Convert a legacy bold-key corpus to frontmatter. Standard library only.

Two levers, because one of them breaks links: --frontmatter (the default)
folds the bold keys and leaves every filename alone; --rename also normalises
the filename and carries the register summary to the new key. Every change is
staged for review; this commits nothing.
"""
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import adr_lib  # noqa: E402
from bundle_files import LinkRefused, move, write_text  # noqa: E402

RENAME_RE = re.compile(r"^(?:ADR-)?0*([0-9]+)-(.+)\.md$", re.IGNORECASE)


def normalized_name(filename: str, id_scheme: str) -> str:
    """ADR-002-slug.md -> 0002-slug.md, under the sequential scheme only.
    Under the date scheme nothing needs normalising, so the name is
    returned unchanged. [inferred]"""
    if id_scheme != "sequential":
        return filename
    match = RENAME_RE.match(filename)
    if not match:
        return filename
    number, slug = match.groups()
    return f"{int(number):04d}-{slug}.md"


def fold(path: Path, corpus, *, text=None, known=None) -> tuple:
    """Return (changed, unresolved_refs). A file that already carries
    frontmatter is left exactly as it is. A legacy bold-key line whose
    reference cannot be resolved against the known corpus is left in the
    body, unchanged, so the lint can report it; every other bold-key line
    folds into frontmatter and is dropped from the body. [inferred]"""
    if text is None:
        text = path.read_text(encoding="utf-8")
    if adr_lib.split_frontmatter(text)[0] is not None:
        return False, []
    adr = adr_lib.parse_adr(path, corpus.id_scheme)
    if known is None:
        known = {p.name for p in adr_lib.discover(corpus)}
    unresolved, meta = [], {"type": "adr",
                            "status": adr_lib.OKF_STATUS_OF.get(adr.status, adr.status),
                            "lifecycle": adr.status, "date": adr.date,
                            "title": adr.title, "area": adr.meta.get("area")}
    keys_with_unresolved = set()  # [inferred]
    for key in adr_lib.LIST_KEYS:
        keep = []
        for ref in adr_lib.refs(adr.meta, key):
            if Path(ref).name in known:
                keep.append(Path(ref).name)
            else:
                unresolved.append((path.name, key, ref))
                keys_with_unresolved.add(key)  # [inferred]
        meta[key] = keep

    # Bound to the exact same window parse_legacy read metadata from. A
    # bold-key-shaped line past that window was never folded into `meta`,
    # so it must never be dropped from the body either -- and within the
    # window, only the line whose value actually won (parse_legacy keeps
    # the last match per key) is dropped; an earlier same-key line that
    # was overwritten stays in the body instead of being silently lost.
    lines = text.splitlines()
    winners = {}  # key -> index of the line whose value parse_legacy kept
    for index, raw in enumerate(lines[:adr_lib.LEGACY_HEADER_WINDOW]):
        match = adr_lib.LEGACY_RE.match(raw.strip())
        if not match:
            continue
        key = match.group(1).strip().lower().replace(" ", "_")
        winners[key] = index
    drop_indices = {index for key, index in winners.items()
                    if key not in keys_with_unresolved}

    body = "\n".join(line for index, line in enumerate(lines)
                     if index not in drop_indices)
    write_text(corpus.root, path, "---\n" + adr_lib.dump_frontmatter(meta) + "---\n\n" + body.lstrip("\n"),
               newline=None)
    return True, unresolved


def plan_renames(paths, id_scheme: str):
    """Compute every rename this run would perform, and refuse the whole plan
    -- writing nothing -- if any target name collides with a file that is not
    itself part of the rename. [inferred]"""
    live_names = {path.name for path in paths}
    renames = {}
    for path in paths:
        new_name = normalized_name(path.name, id_scheme)
        if new_name != path.name:
            renames[path.name] = new_name
    targets = list(renames.values())
    if len(set(targets)) != len(targets):
        return renames, "two files would rename to the same target"
    for new_name in targets:
        if new_name in live_names and new_name not in renames:
            return renames, f"rename target {new_name} already exists"
    return renames, None


def apply_renames(corpus, renames: dict) -> None:
    """Rename each file, rewrite the register's hrefs so the hand-authored
    summary survives the next regeneration, and repair every inbound
    cross-reference across the corpus."""
    register_text = None
    if corpus.register.is_file():
        register_text = corpus.register.read_text(encoding="utf-8")

    for old_name, new_name in renames.items():
        move(corpus.root, corpus.dir / old_name, corpus.dir / new_name)
        print(f"renamed: {old_name} -> {new_name}")
        if register_text is not None:
            register_text = register_text.replace(f"(./{old_name})", f"(./{new_name})")

    if register_text is not None:
        write_text(corpus.root, corpus.register, register_text, newline=None)

    for path in adr_lib.discover(corpus):
        text = path.read_text(encoding="utf-8")
        changed = text
        for key in adr_lib.LIST_KEYS:
            for old_name, new_name in renames.items():
                changed = adr_lib.rename_list_item(changed, key, old_name, new_name)
        if changed != text:
            write_text(corpus.root, path, changed, newline=None)


DRAFT_COMMENT = "draft"


def description_plan(paths, id_scheme: str):
    """Return [(path, draft)] for each ADR that has no `description`. A file
    that already holds a value keeps it, so a second run makes no change. A
    legacy bold-key file has no frontmatter to edit, so it is left out; rule
    11 of section 7 keeps those files outside the profile. [inferred: the
    spec names frontmatter files only.]"""
    plan = []
    for path in paths:
        adr = adr_lib.parse_adr(path, id_scheme)
        if adr.raw_frontmatter is None:
            continue
        if str(adr.meta.get("description") or "").strip():
            continue
        plan.append((path, adr_lib.description_draft(adr.body)))
    return plan


def report_descriptions(plan, *, dry_run: bool) -> None:
    """Print one line for each file, and then one summary line. The dry run
    shows the draft text; a run that writes reports the file only."""
    verb = "plan" if dry_run else "described"
    to_write = [(path, draft) for path, draft in plan if draft]
    no_text = [path for path, draft in plan if not draft]
    for path, draft in to_write:
        print(f"{verb}: {path.name} -> {draft}" if dry_run
              else f"{verb}: {path.name}")
    for path in no_text:
        print(f"skip: {path.name} (no text found)")
    print(f"descriptions: {len(to_write)} to write, {len(no_text)} with no text")


def apply_descriptions(root, plan) -> None:
    """Insert one `description` line in each ADR of the plan. `set_scalar`
    puts the key at its place in KEY_ORDER, which is after `title`, and it
    keeps every other line and every inline comment."""
    for path, draft in plan:
        if not draft:
            continue
        text = path.read_text(encoding="utf-8")
        write_text(root, path, adr_lib.set_scalar(text, "description", draft, comment=DRAFT_COMMENT), newline=None)


def lifecycle_text(text: str, lifecycle: str) -> str:
    """Move a lifecycle value from `status` to `lifecycle`, and write the OKF status (A13)."""
    front, body = adr_lib.split_frontmatter(text)
    out = []
    for line in front.splitlines():
        if line.startswith("status:"):
            out += [f"status: {adr_lib.OKF_STATUS_OF[lifecycle]}", f"lifecycle: {lifecycle}"]
        else:
            out.append(line)
    return "---\n" + "\n".join(out) + "\n---\n" + body


def migrate_lifecycle(corpus, apply: bool) -> int:
    changed = 0
    paths = adr_lib.discover(corpus) + adr_lib.discover_archived(corpus)
    for adr in (adr_lib.parse_adr(p, corpus.id_scheme, root=corpus.dir) for p in paths):
        if adr.source == "frontmatter" and adr.legacy_status:
            print(f"lifecycle: {adr.relative_path}: status {adr.status} -> "
                  f"status {adr_lib.OKF_STATUS_OF[adr.status]}, lifecycle {adr.status}")
            if apply:
                write_text(corpus.root, adr.path,
                           lifecycle_text(adr.path.read_text(encoding="utf-8"), adr.status), newline=None)
            changed += 1
    print(f"{changed} ADRs {'changed' if apply else 'to change'}")
    return 0


def main() -> int:
    try:
        return run()
    except LinkRefused as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1


def run() -> int:
    parser = argparse.ArgumentParser(description="Migrate a legacy ADR corpus to frontmatter")
    parser.add_argument("--frontmatter", action="store_true",
                        help="fold bold-key headers into frontmatter (the default)")
    parser.add_argument("--rename", action="store_true",
                        help="also normalise ADR-NNN-slug.md to NNNN-slug.md")
    parser.add_argument("--descriptions", action="store_true",
                        help="insert a draft `description` line in each ADR that has none")
    parser.add_argument("--lifecycle", action="store_true",
                        help="move a legacy `status` lifecycle value to `lifecycle`, and write the OKF status")
    parser.add_argument("--apply", action="store_true",
                        help="with --descriptions or --lifecycle, write the changes; the default is a dry run")
    parser.add_argument("--dry-run", action="store_true", help="print the plan, write nothing")
    parser.add_argument("--config")
    parser.add_argument("--repo-root")
    args = parser.parse_args()

    if args.apply if args.lifecycle or args.descriptions else not args.dry_run:
        adr_lib.refuse_links(args.repo_root, args.config)
    corpus = adr_lib.load_corpus(args.repo_root, args.config)
    if not corpus.dir.is_dir():
        print(f"ERROR: corpus directory {corpus.dir} does not exist", file=sys.stderr)
        return 2

    if args.lifecycle:
        return migrate_lifecycle(corpus, args.apply)

    if args.descriptions:
        refusal = adr_lib.descriptions_guard(corpus)
        if refusal:
            print(refusal, file=sys.stderr)
            return 2
        plan = description_plan(adr_lib.discover(corpus), corpus.id_scheme)
        if args.apply:
            apply_descriptions(corpus.root, plan)
        report_descriptions(plan, dry_run=not args.apply)
        return 0

    paths = list(adr_lib.discover(corpus))
    texts = {path: path.read_text(encoding="utf-8") for path in paths}
    known = {path.name for path in paths}

    renames = {}
    if args.rename:
        renames, refusal = plan_renames(paths, corpus.id_scheme)
        if refusal:
            print(f"ERROR: {refusal}", file=sys.stderr)
            return 1

    if args.dry_run:
        for path in paths:
            front, _ = adr_lib.split_frontmatter(texts[path])
            if front is None:
                print(f"fold: {path.name}")
            new_name = renames.get(path.name)
            if new_name:
                print(f"rename: {path.name} -> {new_name}")
        return 0

    for path in paths:
        changed, unresolved = fold(path, corpus, text=texts[path], known=known)
        if changed:
            print(f"folded: {path.name}")
        for filename, key, ref in unresolved:
            print(f"unresolved reference: {filename}: {key}: {ref}")

    if renames:
        apply_renames(corpus, renames)

    return 0


if __name__ == "__main__":
    sys.exit(main())
