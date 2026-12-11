# ADR-067: The dispatch contract in cc-plugins

**Superseded in part by:** ADR-072, for decision 10: `dpo_step.py`, not the lifecycle agent, runs dispatch and completion. This record stays as written.
**Status:** Accepted
**Date:** 2026-12-05
**Decides:** how mission-control finds out what a target plugin can do, what an automated dispatch passes to it, and how mission-control knows that a dispatched plugin finished
**Related:** ADR-066 (the port), ADR-013 (DPO quality gates), ADR-052 (the PreToolUse back-stop), ADR-064 (the integration block), [porting inventory](../porting-inventory.md) section 5.5

---

## Context

In the source repo, each target plugin had a `.claude-plugin/release.json`. mission-control read 2 parts of it:

- `gate_capabilities`, as tier 1 of `lib/capability_resolver.py`.
- `mission_control_integration.handoff_contract`, in `lib/handoff_contract_validator.py`.

It also waited for a `DONE: <plugin>` line in the output of the plugin.

No plugin here has a `release.json`, and no plugin here prints a `DONE: <plugin>` line for a caller. The plugins here state their unattended contract in other files:

- `result-file.json` names the writer of each adopting command.
- `questions/<command part>.json` lists the inputs that a run asks for.
- `scripts/result_name.py` gives the name of the result file.
- `caller-grants.json` lists the permissions that a caller needs.

The result file has the shape `plugin-result/1`. The standard text is in `plugins/product-finance/tests/support/PLUGIN_RESULT_FILE.md`. One caller uses this contract today: `business-case`, through `plugin-map/plugin-map-1.0.0.json` and `lib/plugin_map.py`.

## Decision

1. **mission-control keeps its own plugin map.** The file is `plugin-map/plugin-map-1.0.0.json`, with the schema `mission-control-plugin-map/1`. It has the shape of the business-case map. Each plugin has these keys:
   - `min_version`
   - `graph` (`{name, save_script}`), when the plugin writes its results as a knowledge graph
   - `commands`

   Each command has `route`, `coach_runs`, `reads_from` and `kinds`. `coach_runs` has the key and the meaning of the business-case map, and the values are copied from it: `false` marks a person's run (decision 5). The keys `phases`, `never_set`, `ceilings`, `kinds` (top level) and `items` are business-case work and stay out. A command whose `kinds` list is not empty writes a result file. A test holds this equal to the target's `result-file.json`. `lib/plugin_map.py` reads the file and answers questions about it.

2. **The plugins that get an entry.** A plugin gets an entry when it exists under `plugins/` here and the source names it as `<plugin>:<name>` in `gate-protocol.yaml`, `agents/planner.md` or `agents/discoverer.md`. 10 plugins pass. The counts are grep hits of `<plugin>:<name>`:

   | Plugin | Evidence |
   |---|---|
   | `architecture-assess` | `gate-protocol.yaml` 3 and `discoverer.md` 3, under the source name `architecture` (decision 3) |
   | `competitive-intelligence` | `gate-protocol.yaml` 1, `planner.md` 1, `discoverer.md` 2 |
   | `gtm` | `planner.md` 1, `discoverer.md` 1 |
   | `jtbd-market-discovery` | `gate-protocol.yaml` 1, `planner.md` 1 |
   | `product-finance` | `gate-protocol.yaml` 1 |
   | `strategic-partnerships` | `gate-protocol.yaml` 1 |
   | `tech-contracts` | `gate-protocol.yaml` 1 (the plugin was ported here after this ADR, by its own ADR-004) |
   | `thinktank` | `gate-protocol.yaml` 2, `planner.md` 5, `discoverer.md` 3 |
   | `ux-hci-design` | `gate-protocol.yaml` 3, `planner.md` 1 |
   | `value-ip` | `gate-protocol.yaml` 1, `discoverer.md` 1 |

   The commands of an entry are of 2 types:
   - The adopting commands of the plugin, with the `route`, `reads_from` and `kinds` of the business-case map.
   - The routes that `gate-protocol.yaml` names for the plugin, with `kinds: []`.

   `pricing` is not named in the 3 files, so it gets no entry. `competitive-intelligence` and `jtbd-market-discovery` have a `graph`, with the values of the business-case map.

3. **The source's `architecture` is `architecture-assess` here.** Each name that the source uses (`software-architecture-assessor`, `orchestrator`, `sdlc-challenger`, `agentic-plugin-assessor`) is an agent of `architecture-assess`. The `architecture` plugin here is a different plugin: a brain with no agents. The `gate-protocol.yaml` key and routes move to `architecture-assess`, and the `architecture` brain gets no entry.

4. **Tier 1 is dropped.** No plugin here declares `gate_capabilities`, so tier 1 of `capability_resolver.py` reads nothing and goes. Tiers 2, 3 and 4 keep their numbers, so a reader of `resolution_tier` does not change. The new `resolve_capabilities(plugin_dir)` reads the plugin map, not `release.json`:
   - For a mapped plugin, it gives the entry.
   - For any other plugin, it gives a generic record with one plain line: "<plugin> has no entry in the plugin map: mission-control dispatches it as a generic agent and takes its return as the end of the run."

5. **What an automated dispatch passes.** `lib/handoff_contract_validator.py dispatch` records one attempt of the DPO in `<dpo dir>/plugin-runs.json` and gives each route a `mode`:
   - `block`: the command writes a result file, and its `coach_runs` is `true`. The dispatch prompt holds one `plugin-run` block, as the standard says.
   - `person`: the command writes a result file, but its `coach_runs` is `false`. mission-control dispatches nothing and writes one line that tells the person to run it.
   - `return`: the plugin has an entry, but the route writes no result file.
   - `generic`: the plugin has no entry (decision 4).

   The block holds these keys:
   - `command`: the command.
   - `automated`: `true`.
   - `answers_path`: the absolute path of `<dpo dir>/answers-<attempt>.json`.
   - `case`: the mission folder, relative to the project root.
   - `run_id`: `<mission>-dpo<N>-<command part>-<attempt>`. The attempt number comes from `plugin-runs.json`, so a retry of the same DPO gets a new `run_id`. It matches the `run_id` pattern of the standard.
   - `inputs_from: []`.

   The answers file holds 1 empty section for each block command. Each input then stays the plugin's default, and the result file marks it as a default. `check_invocation` and `check_answers` of the checker check the block and the file before the dispatch.

   **Open:** `reads_from` is recorded in the map but not passed yet, so a plugin run does not get the earlier runs that it reads.

6. **Completion is the result, not a line of text.** `lib/handoff_contract_validator.py` gives 1 of 4 answers for a dispatched route:
   - **Result file.** The command writes one, and the plugin has no `graph`. A file counts only when its path is inside the project root and its own `run_id` and `case` are those of the run, so a file of another case, or a `run_id` that only shares an ending, does not count. The run is complete when exactly one file counts, and that file passes `check_result` and `check_result_file` and names the command and the `run_id`. A missing file or a failed check is a failure, and the message names the plugin.
   - **Graph.** The command writes one, and the plugin has a `graph`. The run is complete when the save script of the plugin, run as `<save_script> --root <root> results --run-id <run_id> [--case <case>]`, prints a document that passes `check_result`. This is the read that business-case makes in `lib/brain_read.py`. mission-control reads no page file. It finds the save script in the plugin folder that the discovery recorded, so it needs no copy of `probe-plugin.sh`.
   - **Return.** The plugin has an entry, but the route writes no result file. The agent's return ends the run, and the output says so in one line.
   - **Generic.** The plugin has no entry. The agent's return ends the run, and the output says so in one line (decision 4).

   A result-file or graph check without a `case` is a failure.

7. **One checker, the standard's own.** `schemas/plugin-result/` holds a byte copy of the 5 files of the standard: the checker and its 4 schema files. The copy is the one that `business-case/schemas/` holds. A test pins each file to the business-case copy. mission-control writes no rule of its own.

8. **`known_plugins` keeps the plugins from other marketplaces.** Tier 2 has always listed plugins that a person installs from any marketplace. It never checked what is installed. `superpowers`, `pr-review-toolkit`, `firework`, `prd` and `coderabbit` are in neither repo. Each stays, so no gate and no blocking rule changes. A test holds 3 lists to the plugins under `plugins/` plus one explicit `EXTERNAL` set, with one line of reason for each name: `known_plugins`, the back-stop list and the plugin map. A control checks that the scan sees names, and a rot check checks that no `EXTERNAL` name is also a plugin here. The 2 `known_plugins` routes that name a missing agent, `competitive-intelligence:orchestrator` and `jtbd-market-discovery:orchestrator`, now name the `discover` skill of each plugin.
   A token with a native agent keeps a tier 2 provider only when its plugin is installed, that is, named by a folder of `--plugin-paths`; otherwise it runs its native agent, as a stage or as a gate (`simulate` is both), and the map entry lists the left-out provider under `not_installed`. A token with no native agent keeps the providers of plugins from other marketplaces, and drops a provider from a plugin with a map entry that is not installed (addendum of 2026-12-06).

9. **The back-stop list follows the marketplace.** `_DEFAULT_WATCHED_SUBAGENT_PREFIXES` in `lib/pretool_back_stop.py` stays a tuple in code, because an installed plugin has no `marketplace.json` beside it. A test holds the tuple equal to each plugin of `.claude-plugin/marketplace.json` that ships an agent, minus the orchestration plugins (`mission-control` and `relay`). Those two dispatch agents of their own, as ADR-052 says.

10. **The lifecycle agent runs dispatch and completion around the execute stage.** The live path is the orchestrator's Phase B, then `dpo-lifecycle-agent`, then the execute provider that `lifecycle_runner.py` resolves.
    - **The provider is `dpo-worker`.** With no `execute` entry in the capability map, the runner takes `gate-protocol.yaml` `lifecycle_stages.execute.native_fallback`. The source set it to `dpo-dispatcher`, which has only the Read tool, so no plugin ran on the default path. It is now `agents/dpo-worker.md`, which is also what `lifecycle_router.py` plans. A test holds the two equal, and it checks that the provider has a tool that can dispatch a plugin.
    - **Before the stage**, the agent runs `dispatch` and puts `plugin_runs` in the execute context. `dpo-worker` puts each `plugin_run` block at the top of the prompt of its plugin. Exit 1 or 2 ends the DPO, and nothing is dispatched.
    - **After the stage**, the agent runs `completion`. On exit 1 or 2, an interactive run asks the person: **Retry** (a new attempt), **Skip** (go on without the result) or **Abort**. An automated run ends the DPO.
    - **To end the DPO**, the agent writes a REJECT execute signal with `reason`. The runner reads `reason` and returns `reject_dpo`, and the agent writes it to `rejected.json`. A REJECT ends the DPO; it does not run the stage again.
    - **What `dpo-worker` receives.** The lifecycle agent's forwarding contract adds `automated`, `permission_mode` and `destructive_op_policy` to every stage dispatch, so the worker does not fall back to interactive mode in an automated run. `dpo_descriptor` arrives as a path, and the worker reads it. The worker derives `dpo_artifacts_dir` from `mission_dir` and `dpo_index`.
    - **One question for a failed `block` run.** The worker asks nothing about it. The lifecycle agent asks after its completion check, so the person gets one question.
    - The orchestrator runs neither call. This changes dispatch, so `CURRENT_SCHEMA_VERSION` is 3.32.0.

11. **`DONE: mission-control` stays.** It is this plugin's own last line (ADR-066). Only the wait for `DONE: <plugin>` from a dispatched plugin goes.
    ADR-070 supersedes this decision: no agent of this plugin prints a `DONE:` line.

## What is dropped

- Tier 1 of `capability_resolver.py`, and with it the `gate_capabilities` key.
- The `handoff_contract` of the integration block, and the "file presence only" answer of the old validator.
- `lib/plugin_manifest_reader.py` and its test. The module had no caller.
- ADR-013, ADR-021, ADR-057 and ADR-064 stay as history. Where they name `release.json`, this ADR replaces them in this repo.

## Consequences

- A plugin that is added to the map needs a route that exists, a floor that the checkout meets, and `kinds` that match its `result-file.json`. The tests read the sibling plugins on disk, so a rename in a target fails the mission-control tests.
- A change to the plugin-result standard needs the copy here to change too. The pin test fails until it does.
- A dispatched adopting command must find its answers file before it starts. mission-control writes the file at dispatch, so the order is fixed.
- `tech-contracts` is a plugin here. Its route `tech-contracts:review-agent` writes no result file, so its return ends the run. The gate dispatch passes `mission_dir`, `dpo_id`, `dpo_artifacts_dir`, `artifacts_written` and `automated: true`. `review-agent` reviews the files that `artifacts_written` names, writes `{dpo_artifacts_dir}/gap-analysis.md` and returns its path. When an input is missing, it writes no file and returns one line, `Missing input: <field>`. (addendum, item 2) When `tech-contracts` is not installed, the `compliance-review` gate of the `+legal` modifier rests on tier 3. With no tier 3 provider it has no provider, and `enrich_dpo` marks it `capability_unavailable`. It does not run and does not block, whatever its `on_failure` (`block_mission`), and the person is told before the first DPO and at the end (addendum, item 1).

## Rejected

- **Read `release.json` when it exists.** No plugin here has one, and a reader of a file that never exists hides the gap.
- **Make the map tier 1.** The map states how to dispatch a plugin and how to know that it finished. Gate capabilities stay in one place, `gate-protocol.yaml`, so they do not need to be kept in 2 copies.
- **Remove each plugin that is not in this repo from `known_plugins`.** The `testing` and `brainstorming` gates would lose every provider. They block the DPO, so every implementation, refactor, strategy, design and architecture DPO would block.
- **Copy `probe-plugin.sh`.** The 14 copies in this repo must change together, and mission-control already knows the folder of each plugin from the discovery.
- **Use the business-case map.** Its `items`, `ceilings` and `coach_runs` are the work of a business case, and a change there would change mission-control dispatch.

## Addendum, 2026-12-06

1. **A gate drops a provider whose plugin is here but not installed.** Decision 8 dropped such a provider for a token with a native agent only. A gate with no native agent, such as `compliance-review`, kept it, so a DPO dispatched an agent that did not exist. Now a token with no native agent drops a tier 2 provider when its plugin has an entry in the plugin map and is not installed. The gate then rests on tier 3, or has no provider. A gate whose plugin is not installed, and so has no provider, does not run and does not block, whatever its `on_failure`. The cause decides, not the `on_failure` value: a gate whose provider was dropped because its plugin is not installed (the map's `not_installed`) is `capability_unavailable` for every `on_failure`, `block_dpo` included, and a `block_dpo` gate that no tier serves for any other reason is `MISSING_REQUIRED_CAPABILITY` and blocks. The orchestrator logs it as `capability_unavailable` and names it, with the plugin to install, before the first DPO and again in the closing summary (`capability_resolver.py --gates-not-run`). A provider from another marketplace stays: mission-control cannot know those plugins, and dropping them would block every DPO whose `testing` or `brainstorming` gate has `block_dpo` (see Rejected). Installed means named by a folder of `--plugin-paths`, which `lib/installed_plugins.py` gives to the discovery.
2. **A gate dispatch carries the DPO context.** The orchestrator dispatched a gate with no context, so a plugin gate such as `tech-contracts:review-agent` had nothing to review. Every gate dispatch, pre or post, now passes `mission_dir`, `dpo_id`, `dpo_artifacts_dir` (`{mission_dir}/dpo-{dpo_index}/`, the folder of `dpo-worker`), `artifacts_written` (the list of `{dpo_artifacts_dir}/artifact-bundle.json`, empty for a pre-gate) and `automated: true` (`agents/orchestrator.md`, Change 3a). The names are the ones that the native gate agents, `dpo-worker` and the artifact bundle already use. A test holds the fields that `review-agent` reads equal to these.
