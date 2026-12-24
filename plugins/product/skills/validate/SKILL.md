---
description: Validates the PRD bundle against the knowledge graphs with a workflow of Opus subagents, one for each PRD page - which pages are confirmed, which to revisit and why, what recent sources add that the PRD lacks - and gives the /product:explore commands and prompts for each area to revisit. Use for "/product:validate", "validate the PRD", "is the PRD still accurate", and "what should we explore again after the recent meetings".
argument-hint: "[lens | --all] [--since <YYYY-MM-DD>]"
model: opus
allowed-tools: Workflow, Read, Grep, Glob, Bash(uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/prd.py list *), Bash(uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/scripts/prd.py" list *), Bash(git rev-parse --show-toplevel), Bash(date *)
---

# Validate the PRD against the knowledge

Tuned against Claude Opus 5.5 for this session, and against Opus at low effort for the
subagents. Test again after a model change.

## Reference

- The arguments are: **$ARGUMENTS**
- The PRD bundle is `docs/product/prd/`. `${CLAUDE_SKILL_DIR}/../shared/bundle-schema.md` gives its
  page types, IDs, and status values.
- `uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/scripts/prd.py" list <Type> --fields title,status` prints one
  line for each page of a type: the ID, the title, and the status.
- `.claude/knowledge.json` registers the knowledge graphs. A source page of a graph carries its
  date in its file name or its frontmatter.
- The workflow script is `${CLAUDE_SKILL_DIR}/reference/validate-workflow.js`. Its `args` are
  `{pages: [{id, type, title, status, path}], sources: [path], since, today}`, with each path
  relative to the repository root. It returns `counts`, `revisit`, `gaps`, `confirmed`,
  `unverified`, `not_run`, `refuted`, and `plans`.
- The lenses and their page types:

  | Lens | Page types |
  |---|---|
  | `problem` | Problem |
  | `personas` | Persona, Need |
  | `journeys` | Journey |
  | `capabilities` | Capability |
  | `scope` | Scope |
  | `success-metrics` | Metric |
  | `business-model` | Business |
  | `go-to-market` | GTM |
  | `risks-assumptions` | Risk |
  | `experience` | Experience |
  | each lens (only with `--all`) | Constraint, Decision, Question |

## Instructions

1. When `docs/product/prd/index.md` does not exist, reply "This repository has no PRD bundle. Run
   `/product:setup` first." and end the run.
2. Build the page list with `prd.py list`: the page types of the lens in the arguments, or each
   type of the table for `--all` or for no argument. `--since` defaults to 30 days before today.
3. Build the source list: each source page of the registered graphs, other than the PRD and the
   roadmap, dated on or after `--since`.
4. Print 1 line with the count of pages, the count of sources, and the count of agents
   (pages × 1.1, plus sources ÷ 4, plus 10). Then read the workflow script with Read, and call
   the Workflow tool with `script` set to the full text of the file, unchanged, and `args` set to
   the lists and the 2 dates. The tool refuses a `scriptPath` outside the working folder, and
   the plugin folder is outside it.
5. Write the report in the reply, from the workflow result only, in 4 parts: a count line that
   adds up to the page count; "Revisit", with 1 entry for each `revisit` page and each `gaps`
   finding (the ID, the issue kind, the reason in 1 to 3 sentences, the citations); "Confirmed",
   with the IDs grouped by page type and 1 citation each; and "Explore next", with each command
   of `plans` followed by its prompt in a code block.
6. List the `unverified`, `not_run`, and `refuted` items under the count line, so that the
   report shows what the run did not settle.
7. This skill reads only. Send each change to `/product:explore` or `/product:learn`, because
   those skills own each write to the bundle.
