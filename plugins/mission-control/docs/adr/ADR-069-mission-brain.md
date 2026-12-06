# ADR-069: The mission brain

**Status:** Accepted
**Date:** 2026-12-06
**Decides:** the knowledge graph ("brain") that mission-control owns and writes, its page types, its schema, and how the schema is generated and tested
**Related:** ADR-068 (the proposals queue, Stage A), ADR-066 (the port); root record 0042 (decisions 5 and 6); the brain standard of the `knowledge` plugin (`plugins/knowledge/standard/brain-standard.md`)

---

## Context

Today `mission-control` writes to no brain. At the end of a mission it only proposes changes to the brains of other plugins, and a person decides each one (ADR-068).

A finished mission still holds facts that later missions need: what the goal was, which work items (DPOs) ran, what was decided, what went wrong and how it was fixed, and whether the result met the criterion. These facts are in the `.mission-NNN` folder. A later mission cannot search them, and no other brain owns them.

Decision 6 of root record 0042 plans Stage B: `mission-control` keeps its own `mission` brain, and only its save script writes it. This record decides the brain and its schema. The save script, the registration in the `knowledge` plugin, the write at mission end, and the skills come in later steps of the port.

## Decision

1. **`mission-control` owns one brain, `mission`.** It is the one graph that `mission-control` writes. For every other graph it only proposes, and a person decides (ADR-068). Only the save script `scripts/mission_graph.py` writes the `mission` graph (a later step). The default bundle folder is `docs/missions`.

2. **The brain follows the brain standard.** The bundle is an OKF bundle with a manifest, a log, `links.tsv` and generated `LINKS` blocks. The ID scheme is `<TYPE>-<NN>`: the file name is the ID plus `.md`, and the type, the folder and the ID prefix agree.

3. **Six page types.** Each page also has the shared fields of the base schema: `type`, `title`, `description`, `status`, `tags`, `aliases`, `generated`, `verified` and `protected`.

   | Type | ID | Folder | Own fields (required in bold) |
   |---|---|---|---|
   | `Run` | `RUN-NN` | `runs` | **`run_id`**, **`mission`**, `started_at`, **`finished_at`**, `plugin_version` |
   | `Mission` | `MISSION-NN` | `missions` | **`mission_id`**, **`goal`**, `why`, `criterion`, `outcome` |
   | `Dpo` | `DPO-NN` | `dpos` | **`dpo_index`**, **`mission`**, **`run`**, `duration`, `pathway`, `outcome`, `verified_outcome`, `plugins`, `outputs` |
   | `Decision` | `DECISION-NN` | `decisions` | `why`, `dpo`, **`run`** |
   | `Lesson` | `LESSON-NN` | `lessons` | **`lesson_source`** (`remediation` or `routing_telemetry`), `dpo`, **`run`** |
   | `Outcome` | `OUTCOME-NN` | `outcomes` | **`mission`**, `criterion`, `met`, `dpo`, **`run`** |

4. **Each page except `Run` and `Mission` links to its run.** The field is a list: `run: [/runs/RUN-NN.md]`. A page that a second run changes gets a second entry. A `Run` links to its `Mission`. A `Mission` page is made once for each mission, and the save code finds it by `mission_id`, never by its title. The `mission_id` is the text of the `mission-id` file of the mission folder, `mission-NNN-YYYYMMDDTHHMMSSZ`: the folder name and the UTC time to the second. The prompts make the folder, so the first code that needs the id writes the file, through `lib/mission_directory.py`. A link never replaces a file, so the id stays for the life of the folder. The folder name alone is not enough: the cleanup command archives every `.mission-*` folder, and the numbers start again at `001`. The archive moves the file with the folder, so a new folder gets a new id. A file that is empty, is not an id, or holds the id of another folder is reported and kept. Then the save writes no mission page.

5. **The schema imports the base.** `schema/mission-control.yaml` imports `../../knowledge/schema/base` and defines no name that the base defines. The pinned generator (`linkml==1.11.1`, in `requirements-dev.txt`) writes `schema/mission-control.schema.json`, and `scripts/gen_slots.py` writes `schema/mission-control.slots.json`. `scripts/gen-schema.sh` runs both. The two scripts are the generator set of `competitive-intelligence`, with the names changed. Both outputs are in git.

6. **A test keeps the schema fresh.** `tests/unit/test_schema_fresh.py` runs `gen-schema.sh` into a temporary folder and compares the bytes. With no `gen-json-schema`, the test skips, and the reason names `linkml`. The CI job of `mission-control` installs `requirements-dev.txt` and fails on a skip that names `linkml`, so CI always runs the comparison.

7. **Two schema folders.** `schema/` holds the brain schema in the layout that every brain uses, and `schemas/` keeps the schemas of the plan, state and queue files of a mission, which are a different contract.

8. **A run with no person present writes no graph.** The pages of an automated run join the queue of ADR-068, and a person decides them later. Pages start as `draft`. A person who accepts the mission at its end makes the pages of that run `stable`. A later run that changes such a page makes it a draft again, and its `verified` entries stay as history; a page that the later run does not change stays `stable`. `lib/mission_to_graph.py` decides the mode from the `automated` value that the orchestrator passes: only `false` writes pages, and any other value, or none, queues them.

## Consequences

- A later mission can search earlier missions with the reader of the `knowledge` plugin, as for every other brain.
- The `mission` graph has one writer, so the checks of the standard hold.
- The CI job of `mission-control` installs `linkml`, so it takes longer.
- A change to the base schema of `knowledge` can make the generated files stale. The CI job of `mission-control` runs when `knowledge` changes, so the freshness test finds it.
- `plugin.json` gets `"dependencies": ["knowledge"]` when the brain is registered (a later step), not in this step.

## Rejected

- **A graph of its own form, outside the standard.** The reader of `knowledge`, the general check and the Brain Studio would not see it. Every other brain follows the standard, and one exception costs a second reader.
- **One page for each output file.** A mission writes many files, most of them drafts and logs. A page for each one floods the graph and goes over the page limit. A `Dpo` page holds one line about its outputs and lists their paths in `outputs`.
- **Save the mission pages in the generic `knowledge` graph.** That graph has its own owner. `mission-control` would become a second writer of it, which root record 0006 forbids.
