"""Resolve a link to a file (standard section 5)."""
from __future__ import annotations

import json
import posixpath
import sys
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from knowledgelib import DataError, UsageError, manifest, okf, registry, remote

FOUND, MISSING, UNKNOWN, NO_CACHE, REMOTE_MISSING = (
    "found", "missing", "unknown-graph", "no-cache", "remote-missing")


@dataclass(frozen=True)
class Target:
    graph: str
    path: str
    file: Path | None
    state: str
    reason: str = ""

    @property
    def node(self) -> str:
        return f"{self.graph}:{self.path}"


def split(link: str, current: str = "") -> tuple[str, str]:
    link = link.strip().split("#", 1)[0]
    match = okf.GRAPH_LINK_RE.match(link)
    if match:
        return match.group(1), match.group(2)
    if link.startswith("/"):
        return current, link
    raise UsageError(f"{link!r} is not a link: use /<path> or <graph>:/<path>")


def bundle_dir(root, graph, cache_only=False) -> Path | None:
    if not graph.remote:
        return Path(root) / graph.path
    clone = remote.cache_dir(graph.repo)
    if not (clone / ".git").is_dir():
        if cache_only:
            return None
        clone = remote.ensure_cache(graph.repo)
    return clone / graph.path


def inside(bundle: Path, candidate: Path) -> bool:
    """A file counts only when it resolves inside the bundle: no `..` and no symbolic link leaves it."""
    return candidate.is_file() and candidate.resolve().is_relative_to(bundle.resolve())


def relative(bundle: Path, page_file: Path, data: dict, fields, prefix: str = "") -> list[tuple[str, str]]:
    """The links of the fields that the manifest names in `relative_links` (standard section 6).

    A text value with no leading `/` that names a file of the bundle gives the link `/<path>`.
    The value loses its `#` part. The candidates come in the order of `resolve_target` in
    `adr_index.py` of the architecture plugin: the value with the bundle path `prefix` and `/`
    removed (only when it starts with them), then the value from the folder of the page, then
    the value from the bundle root. A path that leaves the bundle, or that names no file of it
    (for example a document of the repository), gives no link."""
    root = Path(bundle)
    try:
        here = PurePosixPath(Path(page_file).resolve().relative_to(root.resolve()).as_posix()).parent
    except ValueError:  # the page is a symbolic link to a file outside the bundle
        return []
    start = prefix.strip("/") + "/" if prefix.strip("/") else ""
    found = []
    for field in fields:
        value = (data or {}).get(field)
        for item in value if isinstance(value, list) else [value]:
            if not isinstance(item, str) or item.startswith("/"):
                continue
            body = item.strip().split("#", 1)[0]
            if not body.endswith(".md"):
                continue
            candidates = [posixpath.normpath((here / body).as_posix()), posixpath.normpath(body)]
            if start and body.startswith(start):
                candidates.insert(0, posixpath.normpath(body[len(start):]))
            for candidate in candidates:
                if inside(root, root / candidate):
                    found.append((field, "/" + candidate))
                    break
    return found


def find_file(bundle: Path, path: str) -> Path | None:
    """The file at the path. Only a path with no folder part (/<id>.md) is then looked for in id_folders."""
    direct = bundle / path.lstrip("/")
    if inside(bundle, direct):
        return direct
    if "/" in path.strip("/"):
        return None
    try:
        data = manifest.read(bundle)
    except DataError:
        data = None
    for folder in (data or {}).get("id_folders") or []:
        candidate = bundle / folder / Path(path).name
        if inside(bundle, candidate):
            return candidate
    return None


def id_folders(bundle: Path) -> list[str]:
    try:
        data = manifest.read(bundle)
    except DataError:
        data = None
    return list((data or {}).get("id_folders") or [])


def alias_index(bundle: Path) -> dict[str, list[Path]]:
    index: dict[str, list[Path]] = {}
    for file in okf.bundle_pages(bundle):
        if inside(bundle, file):
            for alias in (okf.read_page(file).frontmatter or {}).get("aliases") or []:
                index.setdefault(okf.oneline(alias).casefold(), []).append(file)
    return index


def find_key(bundle: Path, key: str, folders, aliases=None) -> tuple[Path | None, str]:
    """The page of a slug or an alias: <folder>/<key>.md for each folder, then 1 page with the alias.
    aliases is a callable that gives the alias index, so a caller can keep it for each bundle."""
    for folder in folders:
        candidate = bundle / folder / f"{key}.md"
        if inside(bundle, candidate):
            return candidate, ""
    hits = (aliases() if aliases else alias_index(bundle)).get(okf.oneline(key).casefold(), [])
    if len(hits) == 1:
        return hits[0], ""
    if hits:
        return None, f"the alias {key!r} names more than one page"
    return None, f"no page has the slug or the alias {key!r}"


def resolve(root, graphs, current, link, cache_only=False) -> Target:
    name, path = split(link, current)
    graph = graphs.get(name)
    if graph is None:
        return Target(name, path, None, UNKNOWN)
    bundle = bundle_dir(root, graph, cache_only)
    if bundle is None:
        return Target(name, path, None, NO_CACHE)
    file = find_file(bundle, path)
    if file is None:
        return Target(name, path, None, REMOTE_MISSING if graph.remote else MISSING)
    return Target(name, path, file, FOUND)


def resolve_body(root, graphs, current, item, cache_only=False, cache=None) -> Target:
    """Resolve 1 body link of a page of the graph current: a relative link only from the folder of
    the page, a [[key]] link through find_key, and the other forms through resolve."""
    if item.kind not in ("relative", "wiki"):
        return resolve(root, graphs, current, item.link, cache_only)
    graph = graphs.get(current)
    if graph is None:
        return Target(current, item.text, None, UNKNOWN)
    bundle = bundle_dir(root, graph, cache_only)
    if bundle is None:
        return Target(current, item.text, None, NO_CACHE)
    missing = REMOTE_MISSING if graph.remote else MISSING
    if item.kind == "relative":
        file = bundle / item.link.lstrip("/")
        if inside(bundle, file):
            return Target(current, item.link, file, FOUND)
        return Target(current, item.link, None, missing)
    cache = {} if cache is None else cache
    entry = cache.setdefault(bundle, {})
    if "folders" not in entry:
        entry["folders"] = id_folders(bundle)

    def aliases():
        if "aliases" not in entry:
            entry["aliases"] = alias_index(bundle)
        return entry["aliases"]

    file, reason = find_key(bundle, item.link, entry["folders"], aliases)
    if file is None:
        return Target(current, item.text, None, missing, reason)
    return Target(current, okf.bundle_path(bundle, file), file, FOUND)


def cmd_resolve(args) -> int:
    graphs = registry.read(args.root)
    target = resolve(args.root, graphs, args.graph, args.link, args.cache_only)
    if target.state == UNKNOWN:
        registry.check_root(graphs)
    if target.file is None:
        print(f"MISSING {target.node} ({target.state})", file=sys.stderr)
        return 1
    print(okf.shown(args.root, target.file))
    return 0


def cmd_show(args) -> int:
    graphs = registry.read(args.root)
    out = []
    for link in args.links:
        target = resolve(args.root, graphs, args.graph, link, args.cache_only)
        page = okf.read_page(target.file) if target.file else None
        out.append({"link": link, "graph": target.graph, "path": target.path, "state": target.state,
                    "file": okf.shown(args.root, target.file) if target.file else None,
                    "frontmatter": page.frontmatter if page else None})
    print(json.dumps(out, indent=2, default=str))
    return 0


def register(sub) -> None:
    for name, run, help_text in (("resolve", cmd_resolve, "print the file of one link"),
                                 ("show", cmd_show, "print the frontmatter of links as JSON")):
        parser = sub.add_parser(name, help=help_text)
        if name == "resolve":
            parser.add_argument("link")
        else:
            parser.add_argument("links", nargs="+")
        parser.add_argument("--graph", default="", help="the graph of a / link")
        parser.add_argument("--cache-only", action="store_true", help="never clone a remote graph")
        parser.set_defaults(run=run)
