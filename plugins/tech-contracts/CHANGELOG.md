# Changelog

## 2.2.1

- Plugin scripts start in the plugin folder and work in the project folder.
  
  - The commands of this plugin have a new form. If you copied the rules of `caller-grants.json` into your settings, copy them again. An old rule does not permit the new command.
  - A script stops with an error when it starts in the plugin folder and the shell gives no `PWD`.

## 2.2.0

- Ported from the private plugin repository, at version 2.2.0. The review, draft, negotiate, audit, NDA triage and playbook features stay. The three MCP servers (`mcp-servers/`) are left out: no agent could reach a server tool, and `WebSearch` and the Markdown redline give the same result (ADR-004).
- Also left out: the root `SKILL.md`, `pyproject.toml`, `uv.lock`, `release.json`, the ten development plans in `docs/plans/`, and the ruff test `test_ruff_clean.py`. The release data of `release.json` moves into this file and `plugin.json`.
- The agents run the plugin's Python through one script, `scripts/tc_cli.py`, by its path under `${CLAUDE_PLUGIN_ROOT}`. Each runnable script names its packages in a PEP 723 header, so the plugin needs `uv` and no Python setup.
- The serializer reads its own copy of the 2 charter files in `schemas/`, copied from `plugins/pricing`. The clause-package hash is re-pinned; the re-pin script no longer corrupts the pin lines.
- A run ends on its report file: the orchestrator returns the path of `final-report.md` and the risk rating, with no `DONE:` line and no handoff file. When mission-control dispatches `review-agent` for its `compliance-review` gate, the agent reviews the DPO's files that the gate names, writes `gap-analysis.md` in the DPO folder and returns its path. A missing input gives one line, `Missing input: <field>`, and no file.
- Each review result says: "This review is not legal advice. Ask a lawyer before you sign." The line is near the top of the README, under the title of `final-report.md` (and above the preview of the executive summary), and the last line of the `gap-analysis.md` that the mission-control gate reads. It is also the last line of the orchestrator's return, of the `TC_SUMMARY` block, and of a report that compliance-agent or review-agent returns inline.
- `caller-grants.json` lists the permissions a caller gives. The 6 agents with Bash no longer list the 2 search tools.
