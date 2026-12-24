# Changelog

## 1.0.11

Plugin scripts start in the plugin folder and work in the project folder.

- A script stops with an error when it starts in the plugin folder and the shell gives no `PWD`.

## 1.0.10

Plugin scripts start in the plugin folder and work in the project folder.
A script stops with an error when it starts in the plugin folder and the shell gives no `PWD`.

## 1.0.9

The skill `design` no longer needs `bash` or `python3` on `PATH` to find the system-design plugin. It uses `scripts/plugin_finder.py` in place of `probe-plugin.sh` (PLAN-STORY-937). It starts `uv` in the folder of the plugin, so it runs no Python of your project. When it finds no plugin, the message names each place that it read and why that place gave no plugin. When it cannot read a place, the message says that the search is not complete, not that the plugin is not installed.

## 1.0.8

### Fixed

- The plugin finder runs its inline Python with a safe path, so a file such as `json.py` in the project folder is not loaded. What you change: nothing (PLAN-STORY-1017).

## 1.0.7

### Fixed

- The plugin finds the system-design plugin that this project installed, before the newest folder of the plugin cache. Before, it took the newest cache folder (PLAN-STORY-832).

## 1.0.6

### Fixed

- Use `AskUserQuestion` for all assessment and design questions, including domain-plan and diagram confirmations.

## 1.0.5

- K-fresh of the knowledge check now runs the copy of a brain plugin that is installed for the project (an install of local or project scope, then of user scope, from `installed_plugins.json`), not the newest folder of the plugin cache. With no install for the project, K-fresh gives `SKIP: K-fresh (no installed <plugin> for this project)`. `scripts/probe-plugin.sh` gets the options `--project <dir>` and `--no-cache`; a call with no option finds a plugin as before (PLAN-STORY-800).

## 1.0.4

### Fixed
- Route local review of existing components and completion of a partial design
  save to `system-design:explore building-blocks`.
- Supply the saved ADR, the area, existing component IDs, and confirmed row facts
  to `system-design:learn` for an ADR link row, not an area-only request.

## 1.0.3

### Changed
- `probe-plugin.sh` finds another plugin in the Claude config folder: `$CLAUDE_CONFIG_DIR` when it is set, else `~/.claude`. Before, a session with the variable set found no install of another plugin, and the step that needed it gave no result and no error (STORY-281).

## 1.0.2

### Changed
- The plugin finder does not take a plugin from the `.claude/plugins/` folder of the project (STORY-202).

## 1.0.1

### Changed
- The skill `design` lists the component pages with `find` through Bash. Claude Code gives no Glob tool there.

## 1.0.0

First version in this repository. The plugin is a port of the `architecture` plugin, version 2.10.2, under a new name. Versions 1.0.0 to 2.10.2 of the `architecture` plugin came before the port, from commit `c2a329f` of a private repository.

### Changed

- The plugin name is `architecture-assess`. The `architecture` plugin of this marketplace stores decisions, so the two names must differ. The commands are `/architecture-assess:<folder>`.
- Only a skill asks the person a question. An agent never asks, because Claude Code removes the question tool from every subagent. The skill asks the business questions, then shows the domain plan and asks "Proceed?".
- The orchestrator has two phases. In `phase: plan`, it scans the codebase, writes the domain plan into `session.json`, and ends with `NEEDS-INPUT: orchestrator`. In `phase: run`, it dispatches the confirmed assessors in one message, in the foreground. Then it runs the completion sweep, the synthesizer, the executive summary with the SDLC assessor, and the SDLC challenger.
- The wave orchestrator is a completion sweep with no team. It runs one time after the assessors return, reads the `.done` files, and writes `wave-timeout.json`. The live progress path with an agent team is gone, because only the main session manages a team.
- The synthesizer writes the draft to `<temp folder>/unified-adr.md` and returns `DONE: synthesizer — adr_draft=<path>`. In design mode it also writes `design-pages.json`.
- The plugin saves each decision through `architecture:learn`, after the person agrees. It saves design pages through `system_design.py` of the `system-design` plugin. The plan, the draft, and the executive summary are plain files in `docs/architecture-assess/`.
- Each script runs with `uv run ${CLAUDE_PLUGIN_ROOT}/scripts/<file>.py`. A script has a PEP 723 block, so `uv` installs its packages.
- The two schemas of the cost-class gate are in the folder `schemas/` of the plugin. No file reads a path outside the plugin.
- A skill has no `name:` key, so its name is its folder. An agent has `name:` equal to its file name, and a model alias (`opus`, `sonnet`, or `haiku`). Agents are dispatched with the `Agent` tool as `architecture-assess:<agent>`.
- The label that was the family name of a person is now "Architecture Principles". The same change gives "Architecture Principle #n", "Agentic Pipeline Principles" (AP-n), "Agentic Plugin Principles", "Architecture Constitution", and the markers `§principles-core-start` and `§principles-core-end`. The author credit stays in `NOTICE` and in five lines of `docs/frameworks.md` and `docs/adr`.
- The first principle name in a draft names the source of the set one time, so a reader does not take it for a rule of the `architecture` plugin.
- The recommendation for bounded contexts points to the `business-domain` plugin.
- The `README.md`, the ADRs, the docs, and the C4 page are new or changed, and they agree with the plugin. The counts agree in all files: 23 Architecture Principles, 12 Agentic Pipeline Principles, 8 Agentic Plugin Principles, and 18 section markers in 9 sections.

### Removed

- The hand-off file for an outside dispatcher, its step in the orchestrator, and the side file of the synthesizer that only it read.
- The release file with the keys of the outside dispatcher, and each block in an agent that detected the mode of the dispatch, with its branch for a run with no person. Each agent now does what that branch did.
- The live progress path with an agent team, and the steps that sent messages to it.
- The root `SKILL.md`. Its table of skills is now in the `README.md`.
- The table of 20 plugins of a private marketplace in `docs/sdlc-frameworks.md`, and the consulting flag that gated it.
- The name of a private client and its examples. Generic examples take their place.
- Each mention of a deck tool, and each mention of a plugin that this marketplace does not hold, except `architecture-visualizer`, `agentic`, `value-ip` and `superpowers`. These four stay as optional plugins that the skills and the README name.
- The path that read a folder of the source repository root. The Charter of the agentic pricing program is not copied; the prompts name the schema files instead.
- The test files that read files outside the plugin or need a plugin that is not ported.
- The hook function `layer_candidate` of the cost-class band, which always returned `None`.

### Added

- `scripts/session.py`: `new` makes `.architect-tmp/<id>/`, `clean --older-than 60` deletes old folders, and `remove <id>` deletes one. It deletes only folders under `.architect-tmp/`.
- `scripts/design_to_graph.py`: makes the `Component` pages and `uses` links of the `system-design` graph from `design-pages.json`.
- `scripts/probe-plugin.sh`: finds the root of the `system-design` plugin.
- `NOTICE`, with the MIT license of the source plugin.
- Tests for the rules of the port, for the scripts, for the PEP 723 blocks, and for the version.
