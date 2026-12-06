"""The line ends of the bundles (STORY-182): find the CRLF files, and the command `eol` that fixes them.

`eol` rewrites each `.md` and `.tsv` file with CRLF of each local bundle to LF. For each bundle that git keeps,
it adds to `.gitattributes` the lines that keep these files LF in a checkout. A remote graph is not changed.
"""
from __future__ import annotations

from pathlib import Path

from knowledgelib import okf, registry
from knowledgelib.okf import shown

SUFFIXES = (".md", ".tsv")
ATTRIBUTES = ".gitattributes"


def crlf_files(bundle) -> list[Path]:
    """The .md and .tsv files of the bundle whose bytes have a CRLF line end."""
    bundle = Path(bundle)
    if not bundle.is_dir():
        return []
    return [file for file in sorted(bundle.rglob("*"))
            if file.suffix in SUFFIXES and file.is_file() and b"\r\n" in file.read_bytes()]


def attribute_lines(path) -> list[str]:
    path = str(path).rstrip("/")
    return [f"{path}/**/*{suffix} text eol=lf" for suffix in SUFFIXES]


def cmd_eol(args) -> int:
    root = Path(args.root)
    attributes = root / ATTRIBUTES
    text = okf.read_text(attributes) if attributes.is_file() else ""
    present = {line.strip() for line in text.split("\n")}
    files, lines = [], []
    for graph in registry.read(root).values():
        if graph.remote:
            continue
        files += crlf_files(root / graph.path)
        if graph.git:
            lines += [line for line in attribute_lines(graph.path) if line not in present and line not in lines]
    if args.check:
        for file in files:
            print(f"{shown(root, file)} has CRLF line ends")
        for line in lines:
            print(f"{ATTRIBUTES} has no line {line}")
        return 1 if files or lines else 0
    for file in files:
        okf.write_text(file, okf.read_text(file), note=False)
        print(f"rewrote {shown(root, file)} with LF line ends")
    if lines:
        if text and not text.endswith("\n"):
            text += "\n"
        okf.write_text(attributes, text + "".join(line + "\n" for line in lines), note=False)
        for line in lines:
            print(f"added to {ATTRIBUTES}: {line}")
    return 0


def register(sub) -> None:
    parser = sub.add_parser("eol", help="rewrite the CRLF files of each local bundle to LF, and add eol=lf lines to .gitattributes")
    parser.add_argument("--check", action="store_true", help="change nothing, and exit 1 when eol would change something")
    parser.set_defaults(run=cmd_eol)
