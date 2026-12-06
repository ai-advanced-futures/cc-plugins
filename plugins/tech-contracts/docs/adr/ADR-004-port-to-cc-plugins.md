# ADR-004: Port tech-contracts to cc-plugins

**Status:** Accepted
**Date:** 2026-12-06
**Decides:** what of `tech-contracts` 2.2.0 moves from the source repository into this marketplace, and what stays behind
**Related:** ADR-001 to ADR-003 (decisions made in the source repo), [porting inventory](../porting-inventory.md)

---

## Context

`tech-contracts` reviews, drafts, negotiates and audits technology contracts. It also screens NDAs and holds an org playbook. It lives in the private plugin repository at version 2.2.0.

It moves because `mission-control` is being ported into this marketplace, and `mission-control` dispatches to it. The plugin comes along as a feeder: a plugin that `mission-control` calls. It does not have to be a full product here. 3 plugins here also name `tech-contracts:review`, `tech-contracts:audit` and `tech-contracts:negotiate` as optional calls, so those names must keep working.

The source plugin depends on its repo in these ways:

- It ships 3 MCP servers (26 files, 10 tools). No agent can call a server tool, because no `tools:` line names one. The plugin never declared the servers: a person has to edit `~/.claude/settings.json` by hand.
- It reads 2 schema files from `docs/standards/` at the source repo root. This repo has no such folder.
- It follows rules of the source repo: a `release.json`, a final `DONE: tech-contracts` line, a handoff file, `uv run python3`, and a ruff rule set of its own.
- Its tests import a package from `libs/`, which this repo does not have.

Everything under `plugins/tech-contracts/` here ships in a public marketplace, except `tests/`, `docs/superpowers/` and `CLAUDE.md` files. In the source, 3 files that stay hold a personal name or email.

## Decision

1. **Port, do not rewrite.** The port copies the source at 2.2.0 and keeps its behavior, except for the removals below. The first version here is `2.2.0`. `CHANGELOG.md` opens with a `## 2.2.0` section. The inventory lists each file that is copied, dropped or edited.

2. **Drop `mcp-servers/`.** The owner rule is to keep MCP support only with proven benefit. The inventory tests 4 proofs. 3 fail and 1 is partly met:
   - 5 of the 10 tools have no caller at all.
   - The 5 that have a caller sit in 4 agent sections that run only when a flag is true. The flags come from a test call in the orchestrator that cannot reach a server tool.
   - The user loses little: the compliance agent has `WebSearch`, the Markdown redline stays, and the plugin runs the same without deal memory.
   - Only deal memory has no equal. It needs a Pinecone key and an OpenAI key.

   This repo declares no plugin MCP server anywhere. The port removes the 26 files, the 4 agent sections, and the test call in the orchestrator. A test keeps the agents free of `mcp__` names and of the 3 flags.

3. **Run Python through `uv`.** The plugin has no `pyproject.toml` and no `uv.lock`. A `pyproject.toml` with only ruff settings makes `uv` build an empty environment for the folder. The script that needs packages (`clause_package_serializer.py`, and the maintainer helper that imports it) gets a PEP 723 header (a comment block at the top of the script that lists its packages, which `uv` reads). One new script, `scripts/tc_cli.py`, gives the library calls a command line, so no agent runs `uv run python3 -c`. The README says "Needs `uv`".

4. **Keep a local copy of the 2 charter schemas.** The serializer reads `clause-package.schema.json` and `pattern_catalogue.yaml` at run time. It cannot read them from another plugin or from the source repo root. The plugin holds both in `schemas/`, copied byte for byte from `plugins/pricing`. The `$id` of the schema differs from the source, so the sha256 pin (a stored fingerprint that a test compares) changes and Task 21 re-pins it with the audit flag. A test compares the copy with the pricing file when pricing is beside it.

5. **Keep the 7 test groups, except ruff.** Group 6 ran `ruff check` with the source rules. This repo lints in CI with its own rules, so the group drops. Group 4 (the vocabulary linter) stays and finds the package in `plugins/pricing`.

6. **Replace the `DONE:` line and the handoff file with a plain return.** The orchestrator stops printing `DONE: tech-contracts` and stops writing `tech-contracts-handoff.json`. It returns the path of `final-report.md` and the risk rating. `mission-control` has a map entry for one route, `tech-contracts:review-agent`, which serves its `compliance-review` gate. The route writes no result file, so the agent's return ends the run (ADR-067 decision 6, in the `mission-control` plugin). The gate dispatch passes `mission_dir`, `dpo_id`, `dpo_artifacts_dir`, `artifacts_written` and `automated: true`. `review-agent` reviews the files that `artifacts_written` names, writes `{dpo_artifacts_dir}/gap-analysis.md` and returns its path. When an input is missing, it writes no file and returns one line, `Missing input: <field>`. The 7 worker agents keep `DONE: {slug}` as their own return value to the orchestrator. The plugin does not adopt the result-file standard, because a feeder does not need it.

7. **Drop `release.json` and the root `SKILL.md`.** No plugin here has either. The version lives in `plugin.json`, the release notes in `CHANGELOG.md`. The 6 skills keep their `tech-contracts:<verb>` names.

8. **Drop `docs/plans/`.** The 10 plans are development history. 4 hold a personal name or a home path. 3 ADR lines that name a plan become plain text.

9. **Keep every legal sentence word for word.** The inventory lists the 18 lines. The plugin has no "not legal advice" notice, and the port adds none. The owner decides that question.

10. **Make the shipped files public-safe.** The personal email, the source marketplace name, the source install line and the source repo paths leave the shipped files. The personal name stays in 2 places only, as in mission-control: `NOTICE` and the author line of ADR-002.

## Consequences

- `/tech-contracts:review` and the other 5 skills work as before, without case-law citations from a server, without prior-deal recall, and without a `.docx` redline. A person who needs them uses the plugin in the source repository.
- A plugin run shows no `DONE: tech-contracts` line. Any caller that waited for it must read the return of the agent instead.
- The two copies of the plugin now change apart. A fix in one does not reach the other by itself. The 2 schema copies can drift from the pricing file; the new test shows it.
- `docs/INDEX.md` gains a row for this ADR. ADR-001 to ADR-003 stay as the record of the source decisions, with their plan paths and source paths removed or reworded. ADR-002 keeps its author line, as the mission-control ADRs keep theirs.

## Rejected

- **Keep the 3 MCP servers and declare them in a `.mcp.json`.** No plugin here does it, 5 tools have no caller, and 2 of the 3 servers need an account with an outside service. A declaration would start a server for a user who never asked for one.
- **Keep one server (`docx-generator`) because it has no outside account.** `redline.md` holds the same content, and `gtm` states that it starts no outside service. A single `.docx` writer is not worth a Python package with its own `pyproject.toml`.
- **Read the schemas from `plugins/pricing` at run time.** The plugin cache can put the 2 plugins in different places, or install only one.
- **Adopt the result-file standard now.** It adds 4 files and a checker for a plugin whose output is one Markdown report.
- **Keep `pyproject.toml` for the ruff settings.** It makes `uv` build an empty environment, and this repo already has a lint check in CI.
- **Port the 10 plans as private docs.** `docs/superpowers/` is the private folder here, and the plans have no reader.
