# Porting inventory: mission-control

**Source:** the private plugin repository, `plugins/mission-control`, version 3.31.1
**Measured on:** 2026-12-05
**Decision record:** [ADR-066](adr/ADR-066-port-to-cc-plugins.md)

This file tells Task 2 what to copy and Task 5 what to edit. Every path is relative to the source plugin folder. Task 2 copies the rows marked `keep` and `rewrite`, then deletes each file in section 4. Task 5 makes each edit in section 5. Section 6 lists hits that look like a dropped coupling and are not one.

The original plugin in the source repository keeps everything that this port drops.

## 1. Measured counts

Each count was run in the source plugin folder unless the command says otherwise.

| What | Command | Result |
|---|---|---|
| Files in the plugin | `git ls-files . \| wc -l` | 814 |
| Python modules in `lib/` | `ls lib/*.py \| wc -l` | 107 |
| Test files | `find tests -name 'test_*.py' \| wc -l` | 308 |
| Entries in `docs/adr/` | `ls docs/adr \| wc -l` | 68 (67 ADR files plus one gap analysis; ADR-014 and ADR-015 each have two files) |
| Test files that read the repo root (the brief's command, run from the repo root) | `grep -rln "docs/standards\|scripts/bump_plugin\|marketplace.json\|plugins/standards\|parents\[[3-9]\]" plugins/mission-control/tests \| wc -l` | 9 (the brief expected 86; that number did not reproduce) |
| Wider count of repo-root reads | `grep -rlE 'parents\[[3-9]\]\|(\.parent){4,}\|rev-parse --show-toplevel\|REPO_ROOT\|repo_root' tests \| wc -l` | 14 (some only pass a `repo_root=` argument to a function) |
| Files that name `sdlc-harness` or `sdlc_harness` | `grep -rlE "sdlc-harness\|sdlc_harness" . \| wc -l` | 31 |
| Files that hold the word `fleet` (any case) | `grep -rli fleet . \| wc -l` | 18 (9 name the `fleet` plugin; 9 are benchmark data about vehicle fleets) |
| Files that hold the word `standards` (any case) | `grep -rli standards . \| wc -l` | 33 |
| Shipped files with a personal name, email, or home path | from this repo's root: `PUBLIC_DENY_LIST="$(git config user.name)" python3 scripts/check-public-content.py --root <source plugin folder> \| grep -E '^[^ ]+:[0-9]+:' \| cut -d: -f1 \| sort -u` (the deny list comes from the git author name, so no name is written here) | 29 files, none under `tests/`; 23 of them are ADRs with an author line. The count covers the whole source plugin, so it includes files that this inventory drops wholesale (section 3.10). A wider pattern search that also matches `user@example.com` and `/users/` gives 31; the 2 extra hits are placeholders in `docs/methodologies-guide.md` and `examples/add-api-endpoint.md`, both dropped. |

`plugins/<name>` strings in the plugin (`grep -rhoE "plugins/[a-z][a-z0-9_-]*" . | sort | uniq -c`):

| String | Count | What it is |
|---|---|---|
| `plugins/mission-control` | 281 | this plugin |
| `plugins/installed_plugins` | 14 | `~/.claude/plugins/installed_plugins.json`, the Claude Code install list. Not a plugin. Keep. |
| `plugins/fleet` | 10 | the `fleet` plugin. Drop. |
| `plugins/cache` | 7 | `~/.claude/plugins/cache/...`, the Claude Code plugin cache. Not a plugin. Keep, but fix the marketplace name in the path (section 5.2). |
| `plugins/sdlc-harness` | 6 | the `sdlc-harness` plugin. Drop. |
| `plugins/standards` | 1 | the `standards` plugin. Drop. |
| `plugins/known_marketplaces` | 1 | `~/.claude/plugins/known_marketplaces.json`. Not a plugin. Keep. |
| `plugins/grounded-synthesis` | 1 | a plugin that exists in this repo. Keep. |
| a plugin path of the source repository | 1 | a plugin of the source repo only, named as an example in ADR-062. Task 6 rewords it. |
| `plugins/x`, `plugins/tree`, `plugins/issues` | 1 each | a test fixture path and two GitHub URL fragments. Not plugins. |

## 2. Top-level entries

| Source entry | Files | Decision | Reason |
|---|---|---|---|
| `.claude-plugin/plugin.json` | 1 | rewrite | Task 2 writes it to the global constraints: org author, this repo's URLs, version `3.31.1`, no `hooks` key. |
| `.claude-plugin/release.json` | 1 | drop | No plugin here has one (global constraints). Its dispatch data moves to the plugin map in Task 3 (ADR-067). Its version and release notes move to `plugin.json` and `CHANGELOG.md`. Each kept file that reads it is listed with an owner in section 5.5. |
| `.charter-conforms` | 1 | keep | The agentic-pricing engagement stays (section 3.6). `pricing` here ships every schema the file names. |
| `.schema-version-allowlist` | 1 | keep | The schema-version guard stays (section 3.1). No entry names a dropped file. |
| `.serena/` | 2 | drop | Local editor tool settings. Not part of the plugin. |
| `agents/` | 27 | keep | 25 agents stay. 2 drop (section 4.1). 8 kept agents need edits (section 5.1). |
| `commands/` | 9 | keep | The folder stays (owner decision: 13 plugins here keep one). `discover.md` needs an edit. |
| `skills/` | 11 | keep | All 11 skills stay. `discover/SKILL.md` needs an edit. |
| `lib/` | 107 | keep | 100 modules stay. 7 drop (section 4.1). Task 3 then deletes `plugin_manifest_reader.py` and its tests. |
| `hooks/hooks.json` | 1 | keep | Remove the 3 `enforce-tdd.sh` entries (section 5.1). Task 4 adds the switches. |
| `hooks-handlers/` | 13 | keep | 12 handlers stay. `enforce-tdd.sh` drops (sections 3.2 and 4.1). |
| `schemas/` | 14 | keep | 13 stay. `harness-evolution-suggestions.schema.yaml` drops. Task 5 adds a local copy of one pricing schema (section 3.6). |
| `workflows/` | 1 | keep | `dpo-stage-fanout.js` is the Workflow fan-out that `commands/execute.md` runs (ADR-062). 4 test files read it. |
| `scripts/` | 8 | keep | All 8 stay. `_jsonschema_formats.py` needs an edit (section 3.6). |
| `examples/` | 6 | drop | No test and no kept prompt reads them (section 3.7). |
| `docs/` | 80 | keep in part | 52 files stay, 28 drop (section 3.8). |
| `tests/` | 525 | keep in part | `tests/benchmark/` (228 files) drops. 14 other test files drop (section 4.2). The rest stays; it is private (global constraints). |
| `gate-protocol.yaml` | 1 | keep | `capability_resolver.py`, the planner, and 5 test files read it. Its `known_plugins` names 5 plugins that are in neither the source repo nor this one (`coderabbit`, `superpowers`, `pr-review-toolkit`, `firework`, `prd`); a person installs them from another marketplace. It also names `tech-contracts`, which was later ported here. ADR-067 keeps them. |
| `pytest.ini` | 1 | keep | Task 5 removes the `benchmark` marker and the `--ignore=examples` flag. |
| `requirements-dev.txt` | 1 | keep | `jsonschema` and `ruamel.yaml` are still needed. Task 5 fixes the comment that names the source CI file. |
| `README.md` | 1 | rewrite | It describes the source repo, its version history, and dropped features. Task 2 starts it and Task 7 finishes it. |
| `SKILL.md` (root) | 1 | drop | No root `SKILL.md` here (global constraints). The 4 kept test files that read it are listed in section 5.5. |
| `LICENSE` | 1 | drop | Task 2 adds a `NOTICE`, as the other ported plugins have. The license file holds a personal name. |

Totals: 522 of 814 files are copied (2 of them are rewritten), and 292 are not. Checked with `git ls-files | grep -vxF -f <dropped list> | wc -l`. The dropped list is one path per line: every path in sections 4.1 and 4.2 (without the benchmark row), the 28 docs paths of section 3.8 (`ls docs/adr | grep -E '^ADR-(00[1-7]|009|01[0-2]|01[78]|035|043|044|047|061)-'` gives the 18 ADR files), `.claude-plugin/release.json`, `SKILL.md`, `LICENSE`, and the output of `git ls-files tests/benchmark examples .serena`.

## 3. Decisions

### 3.1 The schema-version guard: keep

`lib/schema_version.py` holds `CURRENT_SCHEMA_VERSION` (`3.31.0`), `KNOWN_VERSIONS`, and `DISPATCH_SENSITIVE_PATHS`. `tests/unit/test_schema_version_enforcement.py` runs `git diff --name-only origin/main...HEAD` and fails when a sensitive path changes with no version bump and no allowlist entry.

A test here can read the git diff, so the guard stays. The jobs in `.github/workflows/ci.yml` check out with `fetch-depth: 0`, and other plugin tests here already read `origin/main`. The paths in the list start with `plugins/mission-control/`, and the plugin has the same path here, so the list needs no change except one: remove the entry `plugins/mission-control/agents/harness-probe.md` (that agent drops). The test skips when there is no diff, so a run with no base branch stays green.

In the port pull request every file is new. `schema_version.py` is in the diff, so the test passes. The port keeps `CURRENT_SCHEMA_VERSION` at `3.31.0` and adds no version. The guard protects saved mission state across versions of one install; this repo has no install and no saved mission yet. ADR-066 records the stages and the DPO type that the port removes.

### 3.2 `enforce-tdd.sh`: drop

The hook warns when a file in `lib/`, `agents/`, or `hooks/` changes with no test change. That is the source repo's working rule, not a feature of mission-control. Drop the handler, its 3 entries in `hooks/hooks.json` (the `Write`, `Edit`, and `MultiEdit` groups), and `tests/integration/test_enforce_tdd_hook.py`.

### 3.3 `sdlc-harness`: drop

The port removes 4 features that only work with `sdlc-harness`:

1. The harness-gap check and the `harness-bootstrap` DPO type (source ADR-043): `lib/harness_gap_detector.py`, `lib/planner_harness_inject.py`, the orchestrator and discoverer sections that run the check, the planner and plan-auditor sections about the DPO type, and the `harness-bootstrap` value in `schemas/dpo-descriptor.schema.yaml`.
2. Harness-aware planning (source ADR-061): `agents/harness-probe.md`, `lib/harness_probe.py`, Step 2.5 of `skills/discover/SKILL.md`, and the matching paragraph of `commands/discover.md`.
3. The promotion step of the synthesis-discipline stage (source ADR-047): `lib/harness_promotion_client.py`, `lib/promotion_decider.py`, and Step 4 of `agents/synthesis-discipline-stage-agent.md`. The stage stays: its other two steps (merge, and the fact check by `grounded-synthesis`) do not need the harness, and `grounded-synthesis` is in this repo. The stage passes no promotion result. `lib/synthesis_discipline_routing.py` already reads a missing result as "not run" and goes on (`if promotion_result is None`).
4. Harness suggestions at mission end: `schemas/harness-evolution-suggestions.schema.yaml` and Step 7 of `agents/synthesizer-agent.md`.

### 3.4 `fleet`: drop

No code calls `fleet`. The plugin is named in 2 comments in `lib/`, in 3 test files, in ADR-064, ADR-065, and `docs/INDEX.md`. Task 5 removes each mention and the one test class that reads a `fleet` file (section 5).

### 3.5 `standards`: drop, and with it the semantic-review stage

The semantic-review lifecycle stage (source ADR-044) has one job: it sends the DPO output to `standards:semantic-reviewer` and reads the result file that the reviewer writes. No plugin in this repo has that reviewer. The stage is off unless a mission sets `auto_semantic_review: true` in `mission-config.yaml`, so removing it changes no default run.

The port removes the stage: `agents/semantic-review-stage-agent.md`, `lib/semantic_review_dispatcher.py`, and `lib/extract_closures.py` (it writes `closures.yaml`, and only the semantic reviewer reads that file). It also removes the stage from the lifecycle files that name it (section 5). `lib/substantive_creation.py` stays, because `lib/synthesis_producing.py` uses it.

The other mentions of `standards` are history notes ("found by /standards:semantic-review"), a skill example in `agents/planner.md`, the path `docs/standards/` of the source repo root, and test skip reasons. Task 5 removes or rewords each one.

### 3.6 The agentic-pricing engagement: keep

The engagement (source ADR-057) needs 3 things, and `pricing` here has all of them:

- The schema it writes, `agentic-pricing-transition-phase-status.schema.json`, is at `plugins/pricing/schemas/agentic-pricing/` here. It is the same as the source copy in `docs/standards/schemas/agentic-pricing/` except for its `$id`.
- The 7 schemas that `.charter-conforms` says it reads are in the same folder here.
- The 3 inputs it reads have writers here: `.gtm/sales-comp-precondition-gate.json` (`gtm/scripts/sales_comp_gate_emitter.py`), `.aiml/p15-trigger-event.json` (`aiml/agents/p15-trigger-detector-agent.md`), and `.competitive-intelligence/vendor-archetype-classification.json` (`competitive-intelligence/scripts/vendor_archetype_emitter.py`).

One edit is needed. `scripts/_jsonschema_formats.py` sets `SCHEMAS_DIR` to `<repo root>/docs/standards/schemas/agentic-pricing`, a folder this repo does not have. Plugins here keep a local copy of the schemas they use (`aiml/schemas/`, `gtm/schemas/`). Task 5 copies the one schema to `schemas/agentic-pricing-transition-phase-status.schema.json` and sets `SCHEMAS_DIR` to the plugin's own `schemas/` folder. Only that one schema is read (by the emitter and 4 test files).

### 3.7 `tests/benchmark/` and `examples/`: drop

- `tests/benchmark/` (228 files, 34 test files) is the StrategyBench harness. The source CI already skips it (`--ignore=tests/benchmark`). No unit or integration test imports it. `run_benchmark.py` reads the source repo root.
- `examples/` (6 files) is read by no test and no kept prompt. Only the dropped guides and `docs/INDEX.md` link to it.

### 3.8 `docs/`: keep the ADRs that kept files cite

The rule: keep an ADR when a kept file outside `docs/` cites it as an ADR of this plugin, or when it records a kept feature. A link from one ADR to another does not keep the linked ADR; Task 6 changes such a link to plain text ("ADR-NNN, not ported").

Keep (52 files):

- 49 ADR files: ADR-008, ADR-013, both ADR-014 files, both ADR-015 files, ADR-016, ADR-019 to ADR-034, ADR-036 to ADR-042, ADR-045, ADR-046, ADR-048 to ADR-060, ADR-062 to ADR-065. ADR-057 has no citation by number, but it records the kept pricing engagement.
- `docs/INDEX.md`: `test_doc_contracts.py` and `test_workflow_gate_cli.py` read it.
- `docs/diagrams/mission-control-c4.md`: `test_doc_contracts.py` reads it.
- `docs/discovery-schema.yaml`: `agents/discoverer.md` reads it.

Drop (28 files):

| Files | Reason |
|---|---|
| ADR-004, ADR-005, ADR-006, ADR-007, ADR-017, ADR-018 | Benchmark ADRs; the benchmark drops. The kept citations of "ADR-005" and "ADR-007" mean the ADRs of `grounded-synthesis`. |
| ADR-043, ADR-044, ADR-047, ADR-061 | Records of dropped features (sections 3.3 and 3.5). |
| ADR-001, ADR-002, ADR-003, ADR-009, ADR-010, ADR-011, ADR-012, ADR-035 | No kept file outside `docs/` cites them. The one test citation of "ADR-003" means an ADR of `standards`. |
| `docs/adr/gap-analysis-agentic-best-practices.md` | Not an ADR; nothing cites it. |
| `docs/specs/2026-04-15-outer-loop-confidence-design.md` | Nothing cites it; it holds a personal name. |
| `API.md`, `commands-reference.md`, `getting-started.md`, `methodologies-guide.md`, `PATTERNS.md`, `QUICKSTART.md`, `troubleshooting.md` | No kept file reads them. Last changed March to April 2026; they name versions 2.0.0 and 3.9.0 and link to the dropped `examples/`. |
| `plugin-architecture.md` | It explains the source repo's `release.json` model, which Task 3 replaces. Only the old README links to it. |

Every kept ADR loses its `**Author:**`, `**Authors:**`, or `**Deciders:**` line, whatever the value (34 kept ADRs have one; 20 of them hold a personal name). Task 6 makes this edit and runs the public-content check.

### 3.9 The Mode Detection block and the `DONE:` line: keep as this plugin's own contract

In the source repo both are repo rules. Here they are kept because the plugin's own tests and its own runs use them, not because of a rule of this repo.

- `## Mode Detection`: 14 agents hold the block, and 14 agents call `AskUserQuestion` (`wave-orchestrator.md` names the tool in a note but does not call it). `tests/unit/test_agent_structure.py` and 10 other kept test files pin it. Keep the block and its tests. Task 6 may reword it to pass the prompt linter, and must change the pinning tests in the same commit.
- `DONE: mission-control`: 4 agents and 3 commands end with it. Keep it as the last line of this plugin's runs. Many plugins here end the same way (73 agent files hold a `DONE:` line).
- The `DONE: <plugin>` line that mission-control waits for from the plugins it dispatches is not kept: Task 3 makes completion the result file of the dispatched plugin.

### 3.10 Public content

`plugins/mission-control/` ships except `tests/`, `docs/superpowers/`, and `CLAUDE.md` files. The 29 files of section 1 split as follows. The drops and rewrites in this inventory remove 7 files: `LICENSE`, the spec, ADR-012, ADR-044, ADR-047, `plugin.json`, and `README.md`. 22 files stay for Task 6: 20 kept ADRs with an author line, `docs/INDEX.md` (an author line at line 145), and `agents/discoverer.md`. `agents/discoverer.md` counts once: it is 1 file with 4 home-path placeholders (lines 342, 349, 459, 484). Write those placeholders as `~/.claude/...`. 7 + 22 = 29.

## 4. Whole files dropped inside kept folders

Task 2 copies the folder, then deletes each file below. Each path exists in the source at version 3.31.1 (checked with `test -f`).

### 4.1 Plugin files (11)

| File | Coupling |
|---|---|
| `agents/harness-probe.md` | sdlc-harness (3.3) |
| `agents/semantic-review-stage-agent.md` | standards (3.5); holds source issues #290 and #291 |
| `lib/harness_probe.py` | sdlc-harness (3.3) |
| `lib/harness_gap_detector.py` | sdlc-harness (3.3) |
| `lib/harness_promotion_client.py` | sdlc-harness (3.3); runs `plugins/sdlc-harness/lib/promotion_map.py` |
| `lib/planner_harness_inject.py` | sdlc-harness (3.3) |
| `lib/promotion_decider.py` | sdlc-harness (3.3) |
| `lib/semantic_review_dispatcher.py` | standards (3.5) |
| `lib/extract_closures.py` | standards (3.5) |
| `hooks-handlers/enforce-tdd.sh` | source repo rule (3.2) |
| `schemas/harness-evolution-suggestions.schema.yaml` | sdlc-harness (3.3) |


### 4.2 Test files (14, and the benchmark folder)

| File | Reason |
|---|---|
| `tests/unit/test_harness_gap_detector.py` | tests a dropped module |
| `tests/unit/test_harness_probe.py` | tests a dropped module; reads the repo root |
| `tests/unit/test_harness_promotion_client.py` | tests a dropped module |
| `tests/unit/test_planner_harness_inject.py` | tests a dropped module |
| `tests/unit/test_promotion_decider.py` | tests a dropped module |
| `tests/unit/test_harness_evolution_suggestions_schema.py` | tests a dropped schema |
| `tests/integration/test_promotion_map_cross_plugin.py` | runs the `sdlc-harness` CLI; reads the repo root |
| `tests/integration/test_enforce_tdd_hook.py` | tests a dropped hook |
| `tests/unit/test_semantic_review_dispatcher.py` | tests a dropped module |
| `tests/unit/test_auto_semantic_review_flag.py` | tests the dropped stage flag |
| `tests/unit/test_confidence_scorer_semantic_review.py` | tests the dropped stage signal |
| `tests/unit/test_lifecycle_runner_semantic_review.py` | both classes test the dropped stage and `extract_closures` |
| `tests/unit/test_extract_closures.py` | tests a dropped module |
| `tests/integration/test_semantic_review_stage_wiring.py` | tests the dropped agent; reads `plugins/standards/agents/semantic-reviewer.md` |
| `tests/benchmark/` (whole folder) | 3.7 |

## 5. Kept files that need an edit

Found with `grep -lE "sdlc-harness|sdlc_harness|plugins/fleet|fleet v[0-9]|standards:|plugins/standards|docs/standards|standards v[0-9]|/standards|semantic-reviewer|semantic_reviewer|Standards (audit|Check)"` over the kept files (22 hits), then `grep -lwi fleet`, `grep -li harness`, and a grep for the semantic-review stage names (`auto_semantic_review`, `SemanticReviewDecision`, `"semantic-review"`, `semantic-review/stage-signal`). Task 5 owns each edit unless the row says otherwise.

### 5.1 Prompts, commands, skills, hooks

| File | Where | Edit |
|---|---|---|
| `agents/orchestrator.md` | `## Continuous Harness Gap Detection (v3.21.0+)`, lines 195 to 231 | Remove the section (it runs `harness_gap_detector.py` and names `sdlc-harness/release.json`). |
| `agents/discoverer.md` | `## Harness Gap Detection (v3.21.0+)`, lines 1038 to 1067 | Remove the section. |
| `agents/discoverer.md` | line 806 | Change the `/plugin marketplace add` line to this repo. Task 6. |
| `agents/planner.md` | `## Recognizing harness-bootstrap DPO type (v3.21.0+)`, lines 1366 to 1415 | Remove the section. |
| `agents/planner.md` | line 1440 (`harness-canonical slots`) and line 1634 (`skill: "standards:audit"`) | Reword; use a skill of this repo in the example. |
| `agents/plan-auditor.md` | `### Check: harness-bootstrap DPO must have accepted recommendation`, lines 86 to 105 | Remove the check. |
| `agents/synthesis-discipline-stage-agent.md` | description (line 7), `REPO_ROOT` (line 42), `### Step 4`, lines 158 to 185, cross-references (line 234), lines 239 and 247 | Remove the promotion step; pass no promotion result to the routing function. |
| `agents/synthesizer-agent.md` | line 145 and `### Step 7: Write harness evolution suggestions`, lines 221 to 234 | Remove Step 7 and the promotion-map hint; renumber Step 8. |
| `agents/dpo-lifecycle-agent.md` | lines 72 and 73 | Remove the semantic-review stage from the stage list. |
| `agents/validate-agent.md` | line 14 | Remove the semantic-review ordering note. |
| `commands/discover.md` | lines 71 to 77 | Remove the `harness-probe` dispatch and the harness-pack rule. |
| `skills/discover/SKILL.md` | Step 2.5 and lines 45 to 50 | Remove the `harness-probe` step and the `sdlc-harness:bootstrap` rule. |
| `hooks/hooks.json` | `PostToolUse` groups `Write`, `Edit`, `MultiEdit` | Remove the 3 `enforce-tdd.sh` entries. Task 2, before Task 4 adds switches. |

### 5.2 Python and schemas

| File | Where | Edit |
|---|---|---|
| `lib/lifecycle_runner.py` | stage list (line 89), loop cap (line 114), the stage gate (lines 124 to 165), `_read_auto_semantic_review_flag` (line 757), `_invoke_extract_closures_on_execute_signal` (line 766) and its call (line 1769), state field (line 887) | Remove the semantic-review stage and the closure extraction. |
| `lib/confidence_scorer.py` | `SemanticReviewDecision` (line 88), the two fields (lines 118, 121), Step 2.5 (lines 206 to 231), lines 273 and 274 | Remove the stage signal. |
| `lib/schema_version.py` | dispatch-map notes for 3.21.0 (line 238), 3.22.0, 3.24.0 (lines 128, 215), 3.28.0 (lines 57 to 65); `DISPATCH_SENSITIVE_PATHS` line 318 | Reword each note to say the feature is not in this port (ADR-066); keep each version in `KNOWN_VERSIONS`; remove the `harness-probe.md` entry. |
| `lib/synthesis_discipline_dispatcher.py` | lines 10 to 18, 51 to 53, 114, 177, 178 | Remove `HARNESS_MD_PATH`, `HARNESS_META_PATH`, and the two output fields. |
| `lib/synthesis_discipline_routing.py` | lines 49 to 54 | Remove the `harness_not_bootstrapped` status and its note. |
| `lib/synthesis_producing.py` | cites ADR-044 | Reword the citation. |
| `lib/pretool_back_stop.py` | line 60 (comment) and line 83 (`"sdlc-harness:"`) | Remove both. Task 3 checks the rest of the list against this repo's plugins. |
| `lib/hook_pre_compact.py` | line 71 (comment) | Remove the `/standards:` reference. |
| `lib/workflow_eligibility.py` | lines 875 and 876 (comment) | Remove the `plugins/fleet/lib/admission.py` reference; keep the exit-code contract. |
| `lib/plugin_manifest_reader.py` | line 51 (comment) | Task 3 deletes the file. |
| `lib/time_utils.py` | line 31 | Remove `extract_closures` from the list; change "15 modules" to "14 modules". |
| `scripts/_jsonschema_formats.py` | lines 4 and 17 to 24 | Point `SCHEMAS_DIR` at the plugin's own `schemas/` (3.6). |
| `scripts/show-mission-progress.sh` | line 8 | The cache path names the source marketplace; use `cc-plugins`. Task 2. |
| `schemas/dpo-descriptor.schema.yaml` | lines 64 to 69 and 311 | Remove `harness-bootstrap`; remove `semantic-review` from the note. |
| `schemas/dpo-lifecycle-state.schema.yaml` | lines 6, 55 to 62, 69, 88 | Remove the stage from the enum and remove `auto_semantic_review_enabled`. |
| `schemas/stage-signal.schema.yaml` | lines 9 and 10 | Remove the stage from the enum. |
| `schemas/mission-config.schema.yaml` | lines 4, 20 to 22 | Remove `auto_semantic_review`. |

### 5.3 Tests

| File | Edit |
|---|---|
| `tests/unit/test_doc_contracts.py` | Remove the classes about dropped features: `TestHarnessProbeSchemaRegistration`, `TestHarnessProbeSkillContract`, `TestHarnessProbeDispatchContract`, `TestHarnessProbeAgentContract`, `TestHarnessBootstrapPluginSkillsFormat`, `TestPlannerBootstrapInjectAgentSplit`, `TestCrossPluginSDLCVerbsSync`, `TestSemanticReviewAgentProseV322`, and `TestClaudeMdPRHygieneRule` (it reads the source repo's `CLAUDE.md`). Reword the `/standards:` notes (lines 5, 315, 362, 2040, 2273 to 2280, 2558, 2580) and the `fleet` note (line 1098). Change the "15 modules" pin (line 2818) with `lib/time_utils.py`. Check the classes that list stages or ADRs (`TestTask22DocContracts`, `TestDocsIndexADRCompleteness`). |
| `tests/unit/test_agent_structure.py` | Remove `TestHarnessProbeStructure` and `TestSemanticReviewStageAgent`; edit `TestSynthesisDisciplineStageAgent` (promotion step gone). |
| `tests/unit/test_wave1_critical_fixes.py` | Remove `TestSemT1_3_HarnessNotBootstrappedRoutesToProceed`, `TestM2_PromotionDeciderMatchesPathNotJustFilename`, `TestWave2_M2Regression_PromotionDeciderRespectsDirectoryBoundaries`; check `TestSemT1_2_RepoRootDerivedBeforeStep4`. |
| `tests/unit/test_schema_version_enforcement.py` | Remove `TestHarnessProbeSchemaRegistration`. |
| `tests/unit/test_synthesis_discipline_dispatcher.py` | Remove the assertions on the two harness path fields. |
| `tests/integration/test_synthesis_discipline_e2e.py` | Remove the promotion scenarios (`TestScenario4_LoopBackOnPromotionInteractive`) and the `sdlc-harness` note (line 4). |
| `tests/integration/test_synthesis_discipline_gates.py`, `tests/unit/test_lifecycle_runner.py`, `tests/unit/test_confidence_scorer.py`, `tests/unit/test_dpo_outputs_gate.py`, `tests/unit/test_mission_config_schema.py`, `tests/integration/test_universal_lifecycle.py` | Remove `semantic-review` from the expected stage lists and flags. |
| `tests/unit/test_adr_currency.py` | Remove `TestAdr064Check14Reach` (it runs `plugins/standards/scripts/run_structural_checks.py`). |
| `tests/unit/test_pretool_back_stop.py` | Lines 214 and 215: remove `"standards:"` from the set. |
| `tests/unit/test_workflow_gate_cli.py` | Remove `TestNoSurfaceClaimsAdmissionNamesThisModule` (it reads `plugins/fleet/lib/admission.py`); reword the module note (line 5). |
| `tests/unit/test_plugin_manifest_reader.py` | Task 3 deletes it with the module. |
| `tests/integration/test_dispatch_context_propagation.py`, `tests/integration/test_resume_migration.py`, `tests/integration/test_pretool_back_stop_hook.py` | Reword the `/standards:` skip reasons and notes. |

### 5.4 Kept docs

| File | Edit |
|---|---|
| `docs/INDEX.md` | Remove the rows of dropped ADRs and the `examples/` links (lines 10 to 15, 144); change the repo URLs (lines 103, 143); remove the author line (line 145). |
| `docs/diagrams/mission-control-c4.md` | Remove the `harness_probe` container (line 35) and its relation (line 60). |
| `docs/adr/ADR-042-ambient-context-aware-subagent-matching.md` | Line 145: remove the `/standards:` steps. |
| `docs/adr/ADR-046-synthesis-discipline-lifecycle-stage.md` | Mark the promotion step and the ADR-044 and ADR-047 links as not ported (ADR-066). |
| `docs/adr/ADR-048-dpo-outputs-declaration-i17.md`, `docs/adr/ADR-049-bilateral-cross-plugin-handoff-lockstep.md` | Remove the `sdlc-harness` text. |
| `docs/adr/ADR-052-pretool-back-stop.md` | Line 63: remove `standards` from the list of excluded plugins. |
| `docs/adr/ADR-064-mci-block-is-declarative.md` | Remove the `standards` checks (line 122) and the section `## Amendment (standards v1.6.1 and v1.6.3)` (line 135 to the end); line 52 names `docs/standards/`. Task 3 may mark the ADR as replaced by ADR-067, because the block it describes lives in `release.json`. |
| `docs/adr/ADR-065-wire-the-eligibility-gate.md` | Line 136: remove the `plugins/fleet/lib/admission.py` reference. |
| `docs/adr/ADR-062-workflow-stage-delegation.md` | Line 66: the plugin path named there is not in this repo; reword. Task 6. |
| Kept ADRs that link to a dropped ADR: ADR-008, ADR-014 (dispatcher), ADR-015 (synthesizer), ADR-032, ADR-034, ADR-037, ADR-038, ADR-046, ADR-049, ADR-064 | Change each link to a dropped ADR to plain text ("ADR-NNN, not ported"). Task 6. |

### 5.5 Readers of `release.json` and the root `SKILL.md`

Both files drop (section 2). Found with these greps over the 468 kept files outside `docs/`, `README.md`, and `.claude-plugin/` (the kept list is `git ls-files` minus the dropped list of section 2):

- `grep -cE 'release\.json|release_notes|mission_control_integration'`: 18 files hit (3 in `lib/`, 2 in `agents/`, 13 in `tests/`). No hit in `commands/`, `skills/`, `hooks-handlers/`, `scripts/`, `workflows/`, or `gate-protocol.yaml`.
- `grep -nE '"SKILL\.md"|parents\[[0-9]\] */ *"SKILL'`, then the hits under `skills/` removed: 4 test files read the root `SKILL.md`.

Task 3 owns each reader that gets dispatch data from the `release.json` of a TARGET plugin. Task 5 owns each reader of this plugin's own packaging, version, release notes, and root `SKILL.md`. Here the version is in `plugin.json`, and the release notes are the `## <version>` sections of `CHANGELOG.md`.

| File | What it reads | Owner | Action |
|---|---|---|---|
| `lib/capability_resolver.py` | `gate_capabilities` in each target plugin's `release.json` | Task 3 | Rewrite: read the plugin map. |
| `lib/handoff_contract_validator.py` | `mission_control_integration.handoff_contract` of a target plugin | Task 3 | Rewrite: read the plugin map and the result file. |
| `lib/plugin_manifest_reader.py` | the MCI block of each target plugin | Task 3 | Delete. |
| `agents/orchestrator.md` | line 30: the `mission_control_integration` fields; line 222 is inside the harness section that section 5.1 removes | Task 3 | Rewrite line 30. |
| `agents/planner.md` | line 1549: `release.json` `gate_capabilities` | Task 3 | Reword to the plugin map. |
| `tests/unit/test_capability_resolver.py` | `release.json` fixtures (`TestTier1MultiPlugin`, `TestCoversIntraDpo`, `TestCoversIntraDpoMissing`, `TestQualityRankingAcrossTiers`) | Task 3 | Rewrite the fixtures as plugin-map entries. |
| `tests/unit/test_handoff_contract_validator.py` | a `release.json` fixture in `TestValidateHandoff` | Task 3 | Rewrite the fixture. |
| `tests/unit/test_plugin_manifest_reader.py` | fixtures and the source repo's real `release.json` files | Task 3 | Delete with the module. |
| `tests/integration/test_enrichment_pipeline.py` | the tier-1 `release.json` fixture in `TestBuildCapabilityMap` | Task 3 | Rewrite the fixture as a plugin-map entry. |
| `tests/unit/test_packaging_v314.py` | `TestReleaseJsonVersion`: the version in the plugin's own `release.json` | Task 5 | Repoint to `plugin.json` and the `CHANGELOG.md` section. |
| `tests/unit/test_release_json_default_skill.py` | `TestDefaultSkillField`: a field of the plugin's own MCI block | Task 5 | Drop the file: the field has no home here. |
| `tests/unit/test_yolo_headless_compliance.py` | `TestReleaseJsonHeadlessSafety`: the plugin's own MCI block | Task 5 | Drop the class; keep the skill checks in the file. |
| `tests/unit/test_doc_contracts.py` | release notes or the MCI block in `TestLockstepVersion`, `TestReadmeRoadmapCleanup`, `TestTheVersionHistoryClaimMatchesWhatTheReadmeHolds`, `TestTheMaxItemsBulletsStateTheTypeRefusal`, `TestTheFuzzFigureIsDerivedNotRemembered`, `TestPerItemBudgetIsStatedAsDerived`, `TestADRDecisionCitationsPointAtWhatTheyDescribe`, `TestADR063NamesThePathsItEdits`, `TestTask22DocContracts` (`TestClaudeMdPRHygieneRule` drops in section 5.3) | Task 5 | Repoint each release-notes read to `CHANGELOG.md` and each version read to `plugin.json`. Drop an assertion when its claim lived only in the old release notes. |
| `tests/unit/test_workflow_control_flow_contract.py` | release notes in `TestTheScopingRuleDiscriminates`, `TestAShippedNoteIsNotALiveContract`, `TestTheStatedSectionLengthIsMeasured` | Task 5 | Repoint to `CHANGELOG.md`. |
| `tests/unit/test_workflow_gate_cli.py` | `TestTheReleaseNotesCiteTestsThatExist` (release notes); `TestTheReasonCountIsDerived` and `TestTheCeilingCountIsDerived` (`release.json` in their lists of surfaces, lines 1516, 1969, 2490) | Task 5 | Repoint the first to `CHANGELOG.md`; remove `release.json` from the surface lists. |
| `tests/unit/test_adr_currency.py` | line 132, a docstring in a helper of `TestAdr064Check14Reach` | Task 5 | Goes with that class (section 5.3). |
| `tests/unit/test_shipped_workflow_script.py` | line 184, a docstring in `TestAgentCallsMatchTheApi` | Task 5 | Reword the docstring. |
| `tests/integration/test_hook_subprocess_fidelity.py` | line 2, a module docstring | Task 5 | Reword the docstring. |
| `tests/unit/test_skill_triggers.py` | root `SKILL.md`, all 5 tests (line 9 and on) | Task 5 | Drop the file: the trigger words now live in `skills/*/SKILL.md`, and the root file does not ship. |
| `tests/unit/test_agent_structure.py` | root `SKILL.md`, `test_root_skill_documents_task_dispatch` (line 453) | Task 5 | Repoint to `skills/execute/SKILL.md`, which names `subagent_type`. |
| `tests/integration/test_adapter_tier_dispatch.py` | root `SKILL.md`, `TestReadmeAdaptiveTierProse` (line 99) | Task 5 | Remove the root `SKILL.md` assertion. |
| `tests/integration/test_dispatch_context_propagation.py` | root `SKILL.md`, the `SURFACE_DOCS` entry (lines 55 to 59) | Task 5 | Remove the entry. |

Kept ADRs that name `release.json` (ADR-013, ADR-021, ADR-057, ADR-064) describe history; Task 3 decides whether ADR-067 replaces them.

## 6. Hits that are not a dropped coupling

Task 5's scan for dropped names must not flag these. Each was read in context.

| File and line | Word | Meaning |
|---|---|---|
| `tests/benchmark/**` (9 files) | fleet | vehicle fleets in benchmark cases. The folder drops. |
| `agents/brainstorm-agent.md:22` | harness | the Claude Code runtime ("harness-level") |
| `docs/adr/ADR-026-adaptive-lifecycle-routing.md:80` | harness | the Claude Code runtime |
| `docs/adr/ADR-058-hook-subprocess-test-contract.md:28, 47` | harness | a test fixture form |
| `tests/_hook_discovery.py:10`, `tests/unit/test_hook_subprocess_contract.py:4, 16`, `tests/integration/test_hook_subprocess_fidelity.py:67 to 118` | harness | a test fixture form |
| `tests/unit/data/lib_import_convention_allowlist.yaml:12` | harness | "doctest harness", a comment |
| `hooks-handlers/i17-write-tracker.sh:67`, `hooks-handlers/i17-session-start-marker.sh:33`, `hooks-handlers/pretool-back-stop.sh:63`, `lib/synthesis_discipline_rollup.py:59, 109` | semantic-review | review round names in comments; no `standards` text. Leave them. |
| `lib/substantive_creation.py:1` | semantic-review | the module stays for `synthesis_producing.py`; Task 5 rewords its first line. |

A scan for the bare word `standards` also hits phrases such as "logging standards" and "open standards"; all such hits in the source are in files this inventory drops (`docs/commands-reference.md`, ADR-007, ADR-010, ADR-017, `tests/benchmark/`). Match `standards:`, `plugins/standards`, `docs/standards`, and `standards v` rather than the bare word.
