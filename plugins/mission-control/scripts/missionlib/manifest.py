"""manifest.md of the mission graph (brain standard, section 6)."""
from __future__ import annotations

from pathlib import Path

from bundle_files import write_text
from missionlib import DataError
from missionlib.page import dump, parse

NAME = "manifest.md"
BODY = ("\n# The mission brain\n\nAsk with `/mission-control:ask`. Learn with "
        "`/mission-control:learn`. Forget with `/knowledge:forget`.\n")


def fields() -> dict:
    from missionlib import schema
    from missionlib.logbook import stamp

    types = schema.types()
    version = schema.plugin_version()
    return {"type": "Manifest", "title": "The mission brain",
            "description": "The missions of the project: their goals, runs, work items (DPOs), decisions, lessons and outcomes.",
            "status": "stable", "brain": "mission", "plugin": "mission-control",
            "plugin_version": version,
            "ask_skill": {"plugin": "mission-control:ask", "skills": "mission-control-ask"},
            "install": "claude plugin install mission-control@cc-plugins",
            "save_code": "scripts/mission_graph.py", "id_pattern": r"^[A-Z]+-\d{2,}\.md$",
            "id_folders": [spec["directory"] for spec in types.values()],
            "answers": ["which missions did the project run, and what was the goal of each",
                        "which runs did mission X have, and when did they finish",
                        "which DPOs did run X execute, and what did each one deliver",
                        "which decisions did run X make, and why",
                        "which lessons came from remediations or from the routing telemetry",
                        "did mission X meet its success criterion"],
            "required_links": {name: list(links) for name, links in schema.REQUIRED_LINKS.items()},
            "fixed_pages": [], "retired_ids": [],
            "generated": {"by": schema.plugin_actor(), "at": stamp()}}


def read(directory) -> dict | None:
    file = Path(directory) / NAME
    if not file.is_file():
        return None
    page = parse(file)
    if page.error:
        raise DataError(f"{file}: {page.error}")
    return page.frontmatter


def write(root, directory, data, body=BODY) -> None:
    write_text(root, Path(directory) / NAME, dump(data, body))


def retire(root, directory, key) -> None:
    page = parse(Path(directory) / NAME)
    retired = list(page.frontmatter.get("retired_ids") or [])
    if key not in retired:
        page.frontmatter["retired_ids"] = retired + [key]
        write_text(root, page.path, dump(page.frontmatter, page.body))
