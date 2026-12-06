"""The brain rules of the mission graph (ADR-069). Each rule is a function of Ctx and gives a list of issues."""
from __future__ import annotations

from missionlib import manifest, regen, schema
from missionlib.bundle import ID_RE
from missionlib.ids import fold
from missionlib.issues import ERROR, WARN

# The page types that need no `run` link: a Run is the run, and a Mission holds its runs (ADR-069 decision 4).
NO_RUN_LINK = ("Run", "Mission")


def mc_schema(ctx):
    out = [ctx.issue(ERROR, "MC-schema", p, pg.error) for p, pg in ctx.pages.items() if pg.error]
    for path, page in ctx.pages.items():
        if not page.error and not page.type:
            out.append(ctx.issue(ERROR, "MC-schema", path, "the page has no type"))
    for path, page in ctx.ok().items():
        for problem in schema.validate(page.type, page.frontmatter):
            out.append(ctx.issue(ERROR, "MC-schema", path, problem, problem.split(":")[0].split(".")[0]))
    return out


def mc_id(ctx):
    out = []
    for path, page in ctx.ok().items():
        spec = schema.types().get(page.type)
        if spec is None:
            out.append(ctx.issue(ERROR, "MC-id", path, f"{page.type!r} is not a page type of the mission graph", "type"))
            continue
        match = ID_RE.match(path.stem)
        if path.parent != ctx.dir / spec["directory"] or not match or match.group(1) != spec["prefix"]:
            out.append(ctx.issue(ERROR, "MC-id", path, f"a {page.type} page is {spec['directory']}/{spec['prefix']}-NN.md", "type"))
    return out


def mc_link(ctx):
    """A link points to a page that exists, of a type that the field allows."""
    out = []
    for path, page in ctx.ok().items():
        for name, spec in schema.edges().items():
            for value in schema.edge_values(page.frontmatter, name):
                if not value.startswith("/"):
                    continue
                target = ctx.at(value)
                if target is None or target.error:
                    out.append(ctx.issue(ERROR, "MC-link", path, f"{name}: {value} does not exist", name))
                elif target.type not in spec["targets"]:
                    out.append(ctx.issue(ERROR, "MC-link", path,
                                         f"{name}: {value} is a {target.type}, not a {' or '.join(spec['targets'])}", name))
                elif not target.live and page.live:
                    out.append(ctx.issue(WARN, "MC-link", path, f"{name}: {value} is deprecated", name))
    return out


def mc_required(ctx):
    out = []
    required = (manifest.read(ctx.dir) or {}).get("required_links") or schema.REQUIRED_LINKS
    for path, page in ctx.ok().items():
        for name in required.get(page.type, []):
            if not schema.edge_values(page.frontmatter, name):
                out.append(ctx.issue(ERROR, "MC-required", path, f"a {page.type} page needs the link {name}", name))
    return out


def mc_run(ctx):
    """Each page except a Run and a Mission links to the Run pages that wrote it (ADR-069 decision 4)."""
    out = []
    for path, page in ctx.ok().items():
        if page.type in NO_RUN_LINK:
            continue
        keys = schema.edge_values(page.frontmatter, "run")
        if not keys:
            out.append(ctx.issue(ERROR, "MC-run", path, "the page has no link to a Run page", "run"))
        for key in keys:
            target = ctx.at(key)
            if target is not None and target.type != "Run":
                out.append(ctx.issue(ERROR, "MC-run", path, f"run: {key} is not a Run page", "run"))
    return out


def mc_duplicate(ctx):
    """A mission has one Mission page, found by `mission_id`. A run has one Run page, found by `run_id`."""
    out, seen = [], {}
    for path, page in ctx.live().items():
        field = {"Mission": "mission_id", "Run": "run_id"}.get(page.type)
        if field and page.frontmatter.get(field):
            seen.setdefault((page.type, field, fold(page.frontmatter[field])), []).append(path)
    for (type_name, field, _value), paths in seen.items():
        if len(paths) > 1:
            names = ", ".join(p.stem for p in sorted(paths))
            out += [ctx.issue(ERROR, "MC-duplicate", p, f"{type_name} pages {names} have the same {field}", field)
                    for p in paths]
    return out


def mc_stale(ctx):
    return [ctx.issue(ERROR, "MC-stale", path, "the generated part is stale. Run mission_graph.py regen.")
            for path in regen.differences(ctx.root, ctx.dir)]


RULES = [mc_schema, mc_id, mc_link, mc_required, mc_run, mc_duplicate, mc_stale]
