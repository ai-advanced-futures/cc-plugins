"""The read queries of the mission graph: `pages`, `results` and `view`. They print JSON and write nothing."""
from __future__ import annotations

from missionlib import DataError, UsageError, regen, schema
from missionlib.bundle import read, ref, shown
from missionlib.ids import require_type, resolve

RUN_FIELDS = ("run_id", "started_at", "finished_at", "plugin_version")
MISSION_FIELDS = ("mission_id", "goal", "why", "criterion", "outcome")
RUN_PAGE_TYPES = ("Dpo", "Decision", "Lesson", "Outcome")


def runs(bundle) -> list:
    return [(path, page) for path, page in sorted(bundle.pages.items()) if page.type == "Run"]


def latest(candidates):
    if not candidates:
        raise DataError("no run matches")
    return max(candidates, key=lambda item: (item[1].frontmatter.get("finished_at") or item[1].frontmatter.get("started_at") or "",
                                             item[0].name))[1]


def find_run(bundle, key):
    """The Run page for an ID (RUN-01), an alias, a bundle path, a run_id, or the word latest."""
    if key == "latest":
        return latest(runs(bundle))
    page = bundle.pages[resolve(bundle, key)]
    if page.type != "Run":
        raise DataError(f"{key} is a {page.type} page, not a Run page")
    return page


def run_pages(bundle, run_page, type_name):
    wanted = ref(bundle.dir, run_page.path)
    return [(path, page) for path, page in sorted(bundle.pages.items())
            if page.type == type_name and wanted in schema.edge_values(page.frontmatter, "run")]


def mission_of(bundle, run_page):
    link = run_page.frontmatter.get("mission")
    page = bundle.pages.get(bundle.dir / str(link).lstrip("/")) if link else None
    return page if page is not None and page.type == "Mission" else None


def entry(root, page) -> dict:
    return {"path": shown(root, page.path), "frontmatter": page.frontmatter,
            "body": regen.strip_generated(page.body).strip("\n")}


def pick_run(bundle, run, latest_flag):
    if bool(run) == bool(latest_flag):
        raise UsageError("results needs one of --run and --latest")
    return find_run(bundle, run or "latest")


def results(root, run, latest_flag) -> dict:
    """The Outcome pages of a run: what it delivered against the success criterion of its mission."""
    bundle = read(root)
    page = pick_run(bundle, run, latest_flag)
    fm = page.frontmatter
    mission = mission_of(bundle, page)
    out = []
    for _path, outcome in run_pages(bundle, page, "Outcome"):
        ofm = outcome.frontmatter
        item = {"id": outcome.id, "title": outcome.title, "description": ofm.get("description")}
        item.update({key: ofm[key] for key in ("criterion", "met") if key in ofm})
        dpo = schema.edge_values(ofm, "dpo")
        if dpo:
            item["dpo"] = shown(root, bundle.dir / dpo[0].lstrip("/"))
        out.append(item)
    return {"schema": "mission-results/1", "plugin": "mission-control", "plugin_version": fm.get("plugin_version"),
            "run": {"page": shown(root, page.path), **{key: fm[key] for key in RUN_FIELDS if key in fm}},
            "mission": None if mission is None else {"page": shown(root, mission.path),
                                                     **{key: mission.frontmatter[key] for key in MISSION_FIELDS
                                                        if key in mission.frontmatter}},
            "results": out}


def view(root, run) -> dict:
    """A run with its Mission page and the pages of the run, grouped by type."""
    bundle = read(root)
    page = find_run(bundle, run)
    mission = mission_of(bundle, page)
    return {"run": entry(root, page), "mission": None if mission is None else entry(root, mission),
            "pages": {name: [entry(root, p) for _path, p in run_pages(bundle, page, name)] for name in RUN_PAGE_TYPES}}


def pages(root, type_name, run) -> list:
    require_type(type_name)
    bundle = read(root)
    wanted = find_run(bundle, run) if run else None
    out = []
    for path, page in sorted(bundle.pages.items()):
        if page.type != type_name:
            continue
        if wanted is not None and path != wanted.path and ref(bundle.dir, wanted.path) not in schema.edge_values(page.frontmatter, "run"):
            continue
        out.append(entry(root, page))
    return out
