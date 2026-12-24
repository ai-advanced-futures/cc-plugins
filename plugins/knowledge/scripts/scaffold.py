#!/usr/bin/env python3
"""Deterministic scaffolder for the knowledge plugin.

Writes the container files (AGENTS.md and raw/.gitkeep), makes the bundle
through the save code (graph_ops.init: the indexes, log.md, manifest.md,
links.tsv, and the registry entry), and writes the knowledge router block in
CLAUDE.md. It never overwrites a file: when any target exists, it refuses and
writes nothing. It does each check before its first write, so a refusal leaves
no file.
"""
import argparse
import os
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import claude_md_router  # noqa: E402
from knowledgelib import UsageError, WriteRefused, graph_ops, okf, registry  # noqa: E402
from knowledgelib.graph import TYPES  # noqa: E402

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
TEMPLATES = PLUGIN_ROOT / "templates"
RENDERED = TEMPLATES / "rendered"
CLAUDE_MD_BLOCK = TEMPLATES / "claude-md-block.md"
TOKEN_NAMES = ("CONTAINER", "SUBJECT", "REPO", "HUMAN_ACTOR", "AGENT_ACTOR", "TODAY")
TYPE_DIRS = tuple(TYPES.values())
RENDERED_FILES = ["AGENTS.md"]
BUNDLE_FILES = ["bundle/index.md", "bundle/log.md", "bundle/manifest.md", "bundle/links.tsv"] + \
    [f"bundle/{name}/index.md" for name in TYPE_DIRS]


class ScaffoldError(Exception):
    pass


def normalize_container(raw: str) -> str:
    c = raw.strip()
    if not c:
        raise ScaffoldError("--container must not be empty")
    if c.startswith("/"):
        raise ScaffoldError(f"--container must be repo-root-relative, not absolute: {raw!r}")
    while c.startswith("./"):
        c = c[2:]
    if not c.endswith("/"):
        c += "/"
    parts = [p for p in c.split("/") if p]
    if not parts or any(p in ("..", ".") for p in parts):
        raise ScaffoldError(f"--container must not escape the target repo: {raw!r}")
    if c == "bundle/":
        raise ScaffoldError("--container must not be 'bundle/': the bundle sits inside the container")
    return c


def render(text: str, tokens: dict) -> str:
    for name, value in tokens.items():
        text = text.replace("{{" + name + "}}", value)
    return text


def container_manifest() -> list:
    return list(RENDERED_FILES) + ["raw/.gitkeep"] + BUNDLE_FILES


def link_in(target: Path, rel: str) -> str:
    """` (<path> is a symbolic link)` for the first link in the path of rel, or an empty text."""
    path = target / rel
    link = next((place for place in (*reversed(path.parents), path)
                 if target in place.parents and claude_md_router.is_link(place)), None)
    return f" ({link.relative_to(target).as_posix()} is a symbolic link)" if link else ""


def check_place(target: Path, rel: str) -> None:
    """Refuse a file that the run cannot write: its path leads out of the project, or a part of it has the wrong kind."""
    try:
        real = okf.check_write(target / rel)
    except WriteRefused as error:
        raise ScaffoldError(f"{error}. {error.hint}") from error
    except RuntimeError as error:  # a loop of links, in Python 3.12 and earlier
        raise ScaffoldError(f"{rel}: {error}, so nothing is written") from error
    place = next(path for path in (real, *real.parents) if os.path.lexists(path))
    kind, fits = ("file", place.is_file()) if place == real else ("folder", place.is_dir())
    if not fits:
        raise ScaffoldError(f"{okf.shown(target, place)} is not a {kind}, so nothing is written. "
                            f"Put a {kind} there, or remove it.")


def main() -> int:
    ap = argparse.ArgumentParser(description="Scaffold the knowledge graph into a target repo")
    for flag in ("--target", "--container", "--subject", "--repo", "--human-actor", "--agent-actor", "--today"):
        ap.add_argument(flag, required=True)
    ap.add_argument("--dry-run", action="store_true", help="print the manifest, write nothing")
    args = ap.parse_args()
    target = Path(args.target).resolve()
    okf.confine(target)
    if not target.is_dir():
        print(f"ERROR: --target '{target}' is not a directory", file=sys.stderr)
        return 1
    try:
        container = normalize_container(args.container)
    except ScaffoldError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    tokens = {"CONTAINER": container, "SUBJECT": args.subject, "REPO": args.repo,
              "HUMAN_ACTOR": args.human_actor, "AGENT_ACTOR": args.agent_actor, "TODAY": args.today}
    full = [container + rel for rel in container_manifest()] + [".claude/knowledge.json"]
    if args.dry_run:
        for rel in full:
            print(f"  {rel}")
        print("  CLAUDE.md  (the knowledge router block)")
        return 0
    # .claude/knowledge.json is shared with every other brain, so only the
    # bundle files and the registry's own "knowledge" entry refuse a rerun. [inferred]
    existing = [rel for rel in full if rel != ".claude/knowledge.json" and (target / rel).exists()]
    try:
        graphs = registry.read(target)
    except UsageError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    if existing or "knowledge" in graphs:
        print("ERROR: refusing to overwrite existing files:", file=sys.stderr)
        for rel in existing or [".claude/knowledge.json (entry knowledge)"]:
            print(f"  {rel}{link_in(target, rel)}", file=sys.stderr)
        return 1
    try:
        claude_md = claude_md_router.check_target(target, "CLAUDE.md")
        for rel in full:
            check_place(target, rel)
    except (claude_md_router.LinkRefused, ScaffoldError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    texts = {rel: render((RENDERED / rel).read_text("utf-8"), tokens) for rel in RENDERED_FILES}
    block = claude_md_router.render("knowledge", render(CLAUDE_MD_BLOCK.read_text("utf-8"), tokens))
    leftover = [name for name, text in {**texts, "CLAUDE.md": block}.items() if "{{" in text]
    if leftover:
        print(f"ERROR: unrendered tokens in {leftover}", file=sys.stderr)
        return 1
    try:
        before = claude_md.read_text("utf-8") if claude_md.exists() else ""
        after = claude_md_router.merge(before, "knowledge", block)
    except ValueError as error:
        print(f"ERROR: CLAUDE.md: {error}", file=sys.stderr)
        return 1
    # init is the first write, because it refuses a bundle folder that is not empty before it writes.
    try:
        graph_ops.init(target, container + "bundle", actor=args.agent_actor)
    except UsageError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    for rel, text in texts.items():
        okf.write_text(target / container / rel, text)
    okf.write_text(target / container / "raw" / ".gitkeep", "")
    if after != before:
        claude_md.write_text(after, encoding="utf-8", newline="\n")
    missing = [rel for rel in full if not (target / rel).exists()]
    if missing:
        print(f"ERROR: missing {missing}", file=sys.stderr)
        return 1
    for rel in full:
        print(f"wrote {rel}")
    print(f"{len(full)} files written, CLAUDE.md router block written")
    return 0


if __name__ == "__main__":
    sys.exit(main())
