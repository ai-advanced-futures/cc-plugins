# Porting inventory: tech-contracts

**Source:** the private plugin repository, `plugins/tech-contracts`, version 2.2.0
**Measured on:** 2026-12-06
**Decision record:** [ADR-004](adr/ADR-004-port-to-cc-plugins.md)

This file tells Task 20 what to copy and Task 21 what to edit. Every path is relative to the source plugin folder. Task 20 copies the rows marked `keep` and `rewrite`, then deletes each file in section 4. Task 21 makes each edit in section 5. Section 6 lists hits that look like a problem and are not one.

The original plugin in the source repository keeps everything that this port drops.

`tech-contracts` comes along as a feeder (a plugin that `mission-control` calls, and not a product on its own here). `mission-control` dispatches to it (`gate-protocol.yaml` of the source names `tech-contracts:review-agent`), and 3 plugins here name `tech-contracts:review`, `tech-contracts:audit` and `tech-contracts:negotiate` as optional calls (section 3.8). The port keeps the review, draft, negotiate, audit, NDA triage and playbook features. It does not make the plugin a full product here.

## 1. Measured counts

Each count was run in the source plugin folder unless the command says otherwise.

| What | Command | Result |
|---|---|---|
| Files in the plugin | `git ls-files . \| wc -l` | 135 |
| Files on disk that git does not track | `find . -type f -not -path '*/__pycache__/*' \| wc -l` | 135 (same as git: nothing untracked) |
| Agents | `git ls-files agents \| wc -l` | 8 |
| Skills | `git ls-files skills \| wc -l` | 6 |
| Commands | `ls commands` | no such folder |
| Hooks | `ls hooks hooks-handlers` | no such folders |
| Scripts (with `__init__.py`) | `git ls-files scripts \| wc -l` | 12 |
| Clause-library files | `git ls-files clause-library \| wc -l` | 11 (5 Markdown, 6 YAML specimens) |
| Compliance files | `git ls-files compliance \| wc -l` | 9 |
| Docs | `git ls-files docs \| wc -l` | 15 (3 ADRs, 1 index, 1 diagram, 10 plans) |
| `mcp-servers/` files | `git ls-files mcp-servers \| wc -l` | 26 |
| Files under `tests/` | `git ls-files tests \| wc -l` | 37 |
| Test files in `tests/unit/` | `ls tests/unit/test_*.py \| wc -l` | 21 |
| Test files in `mcp-servers/` | `find mcp-servers -name 'test_*.py' \| wc -l` | 3 |
| Tests collected | `uv run --quiet --no-project --with pytest --with pydantic --with jsonschema --with pyyaml --with rfc3339-validator python -m pytest tests/unit --collect-only -q -p no:cacheprovider \| tail -1` | 314 collected (the `vocabulary_linter` import resolves only inside the source workspace; see section 3.4) |
| Last ADR in the source | `ls docs/adr` | `ADR-003-yaml-specimen-format.md`, so the next number is ADR-004 |
| Tools of the 3 MCP servers | `grep -A3 "@mcp.tool" mcp-servers/*/src/*/server.py \| grep "def "` | 10 (3 legal-data, 5 deal-memory, 2 docx-generator) |
| Agents that list an MCP tool in `tools:` | `grep -n "tools:" agents/*.md` | 0 (see section 3.1) |
| Plugin `.mcp.json` files | `find . -name '.mcp.json' -o -name 'mcp.json'` | 0 |
| Agents that list a search tool of Claude Code with Bash | `grep -n "^tools:" agents/*.md` | 6 (section 7) |

Prompt-linter findings (section 7) and legal words (section 3.9) have their own commands.

`plugins/<name>` strings: the plugin names no other plugin by path. Plugins it names by `<plugin>:<name>`: `thinktank:debate` only (`grep -rnE "thinktank|sdlc-harness|fleet|standards:" agents skills SKILL.md README.md`).

## 2. Top-level entries

| Source entry | Files | Decision | Reason |
|---|---|---|---|
| `.claude-plugin/plugin.json` | 1 | rewrite | Task 20 writes it to the global constraints: org author (no personal name or email), this repo's URLs, version `2.2.0`, no `hooks` key. |
| `.claude-plugin/release.json` | 1 | drop | No plugin here has one. Its version and release notes move to `plugin.json` and `CHANGELOG.md`. Its dispatch data has no home: mission-control gives a plugin with no map entry a generic dispatch (ADR-067 decision 5), and that is enough for a feeder (section 3.7). |
| `.charter-conforms` | 1 | keep | 5 plugins here keep the same file (`aiml`, `pricing`, `product-finance`, `architecture-assess`, `mission-control`). It says `clause-package: produces`, and the serializer of this plugin still produces that file (section 3.3). |
| `.benchmarks/` | 0 | not tracked, not copied | An empty folder at the top of the source. `git ls-files .benchmarks` gives 0 files and `ls -A .benchmarks` gives nothing. |
| `.gitignore` | 1 | keep | It hides the runtime folder `.tech-contracts/` and `.tech-contracts-tmp/`. The agents still write there. |
| `agents/` | 8 | keep | All 8 stay. 7 need edits (section 5.1). |
| `skills/` | 6 | keep | The 6 slash entries stay, under the same names (section 3.8). The folder is the plugin's command surface: there is no `commands/` folder to port. No edit. |
| `scripts/` | 12 | keep | All 12 stay. 5 need edits (section 5.2). |
| `clause-library/` | 11 | keep | Core data that `clause_validator.py` and `draft-agent.md` read. 2 legal-wording rows, see section 3.9. |
| `compliance/` | 9 | keep | Core data that `compliance_checker.py` reads. |
| `jurisdiction-map.md` | 1 | keep | `jurisdiction_mapper.py` reads it. |
| `mcp-servers/` | 26 | drop | See section 3.1. No proof of benefit. |
| `docs/` | 15 | keep in part | 5 files stay, 10 plans drop (section 3.6). |
| `tests/` | 37 | keep in part | 1 test file drops (section 4). The rest stays and is private. |
| `pyproject.toml` | 1 | drop | See section 3.2. |
| `uv.lock` | 1 | drop | See section 3.2. It is a 52-byte empty lock. |
| `requirements-dev.txt` | 1 | keep | CI here installs it. Task 21 edits it (section 5.2). |
| `pytest.ini` | 1 | keep | 5 lines, no source-repo path. No edit. |
| `README.md` | 1 | rewrite | It names the source marketplace, the MCP servers, and a personal name. Task 20 starts it and Task 21 finishes it. |
| `SKILL.md` (root) | 1 | drop | No root `SKILL.md` here (global constraints). The one test that reads it skips when it is missing (section 5.3). |

Totals: 94 of 135 files are copied (2 of them are rewritten), and 41 are not. The 41 are the 26 files of `mcp-servers/`, the 10 plans, `release.json`, `SKILL.md`, `pyproject.toml`, `uv.lock`, and `tests/unit/test_ruff_clean.py`. Check: `git ls-files . | grep -vxF -f <dropped list> | wc -l` where the dropped list is one path per line (`git ls-files mcp-servers docs/plans` plus the 5 single files).

Task 20 also creates 4 files that have no source: `NOTICE`, `CHANGELOG.md`, `schemas/clause-package.schema.json`, `schemas/pattern_catalogue.yaml` (section 3.3).

## 3. Decisions

### 3.1 `mcp-servers/`: drop

The owner rule (2026-12-05): keep MCP support only with a proven benefit for what the plugin gives its user. Default is drop. Keeping needs 4 proofs. Here is what the source shows for each.

**What each server tool does, and who calls it:**

| Server | Tool | Does | Called by |
|---|---|---|---|
| legal-data | `search_case_law` | CourtListener case search | `agents/compliance-agent.md:168-190` |
| legal-data | `search_statutes` | statute search | nothing |
| legal-data | `get_case_details` | one case by id | nothing |
| deal-memory | `search_similar_deals` | Pinecone search of past deals | `agents/intake-agent.md:141-170` |
| deal-memory | `index_deal` | saves the deal after a run | `agents/synthesizer-agent.md:213-239` |
| deal-memory | `get_clause_history` | past positions on a clause | nothing |
| deal-memory | `index_clause` | saves one clause | nothing |
| deal-memory | `update_clause_status` | changes the status of a clause | nothing |
| docx-generator | `generate_redline_docx` | writes a `.docx` redline | `agents/redline-agent.md:149-166` |
| docx-generator | `generate_email_digest` | writes a text digest | `agents/redline-agent.md:163` |

Checked with `grep -rnE "search_statutes|get_case_details|get_clause_history|index_clause|update_clause_status" agents skills SKILL.md README.md scripts tests`: the only hits are the README table. 5 of 10 tools have no caller.

**Proof 1, what each tool does: met.** The table above.

**Proof 2, a skill or agent calls it, and can reach it: not met.**
- The orchestrator decides by a test call (`agents/orchestrator.md:59-90`, Step 0c): it "attempts to call each tool". Each agent that could call a tool has a `tools:` line (`grep -n "^tools:" agents/*.md`), and not one line names an `mcp__` tool. A subagent with a `tools:` line gets only the tools on it. So the test call cannot reach a server tool from the orchestrator, and the 3 flags (`legal_data_available`, `deal_memory_available`, `docx_available`) read `false` on every run. The 4 agent sections that use a server tool are dead on that path.
- The source has no test that proves a server tool was ever reached: `grep -n "mcp\|MCP" tests/unit/*.py` hits only a bare-python3 exclusion and a ruff comment.

**Proof 3, what the user loses without it: small.**
- Case-law citations: `compliance-agent.md` already lists `WebSearch(*)`, and the section says to produce findings "without case citations" when the server is off. That is the shipped default.
- Prior-deal memory: needs a Pinecone account and key, plus an OpenAI key for embeddings (README lines 256 and 257). A user with neither gets nothing from it. The plugin runs the same without it.
- `.docx` and email digest: the Markdown redline (`redline.md`, `redline.json`) stays.

**Proof 4, no script or built-in tool gives the same result: not met for 2 of 3.**
- Case law: `WebSearch` is on the compliance agent's `tools:` line.
- `.docx`: `scripts/redline_generator.py` already makes the annotated diff in plain text, and a person can turn `redline.md` into a document with any Word skill.
- Deal memory: no equal tool exists. This is the only gap. A brain from the `knowledge` plugin may fill it later; that is not a port task.

**Where this repo declares a plugin MCP server with no `release.json`:** nowhere. `find plugins -maxdepth 2 -name '.mcp.json'` finds 0 files. Only `gtm` says in words that it starts no outside service: `plugins/gtm/README.md:127` ("The plugin starts no outside service by itself, and it has no `.mcp.json` file") and `plugins/gtm/CHANGELOG.md:136`. One test refuses a `.mcp.json` file (`product-finance/tests/unit/test_layout.py:61`). 2 tests only refuse the `mcpServers` key in `plugin.json` (`competitive-intelligence/tests/unit/test_version.py:57`, `corporate-development/tests/unit/test_plugin_layout.py:109`). The source also never shipped a plugin-level declaration: the 3 servers need a person to hand-edit `~/.claude/settings.json` (README lines 258 to 263). So there is nothing to carry over.

**Decision: drop all 26 files.** 3 proofs fail and 1 is partly met, so the default holds. The 4 agent sections and the orchestrator test call go with it (section 5.1). Each tool name above leaves the plugin text. The 3 `mcp-servers/*/tests/` test files and the 3 `uv.lock` files inside the folder drop with it.

### 3.2 `pyproject.toml`, `uv.lock`, `requirements-dev.txt`, and how Python runs

This port runs Python through `uv` and the host needs no Python setup. `mission-control` here has no `pyproject.toml`; its scripts carry a PEP 723 header (`# /// script`, a comment block that lists the packages of the script and that `uv` reads) and run as `uv run --quiet "${CLAUDE_PLUGIN_ROOT}/<path>.py"`.

| File | Decision | Reason |
|---|---|---|
| `pyproject.toml` (5 lines: ruff `line-length` and `select = ["E","F","I"]`, `extend-exclude` for `mcp-servers/`) | drop | It holds ruff settings only, and no `[project]` table. Source Common Mistake 20 says such a file makes `uv` build an empty venv for the folder, so `uv run pytest` fails. This repo lints with `scripts/ci-lint.py` (rules F and E9). The `mcp-servers/` exclude has no subject once the folder drops. |
| `uv.lock` | drop | It holds `version = 1`, `revision = 3`, and `requires-python = ">=3.12"`, with no package. A lock with no `pyproject.toml` has no use. |
| `requirements-dev.txt` | keep, edit | CI runs `pytest tests/ -q -rs` from the plugin folder after `pip install -r requirements-dev.txt`. Task 21 removes `ruff` (CI here lints) and the line `-e ../../libs/vocabulary_linter` (that folder is not in this repo; section 3.4). It keeps `pytest`, `jsonschema`, `rfc3339-validator`, `pyyaml`, `pydantic`. |

Each script, and what `uv` needs from it. Imports found with `grep -hE "^\s*(import|from) " scripts/<file>` minus the standard library.

| Script | Lines | Third-party imports | What Task 21 does |
|---|---|---|---|
| `scripts/clause_package_serializer.py` | 240 | `pydantic`, `jsonschema`, `yaml` | Add the PEP 723 header (the comment block that lists the packages): `requires-python = ">=3.11"`, `dependencies = ["pydantic>=2.5,<3", "jsonschema>=4.17,<5", "rfc3339-validator>=0.1.4", "pyyaml>=6.0"]`. `rfc3339-validator` is needed because the script validates with a format checker for `date-time` (`tests/unit/test_format_checker_anti_regression.py` says so). |
| `scripts/bootstrap_clause_package_schema_hash.py` | 135 | none | Add the PEP 723 header with `dependencies = []`, so a maintainer runs it through `uv`. It is a maintainer tool. Edit its 2 schema paths (section 5.2). |
| `scripts/generate_specimen_fixtures.py` | 41 | none, but it imports `scripts.clause_package_serializer` and `tests.conftest` | It needs the serializer's packages, so it gets the same PEP 723 header. It is a maintainer tool; it imports from `tests/`, which does not ship. Its docstring says so. |
| `scripts/clause_address_parser.py`, `clause_validator.py`, `compliance_checker.py`, `jurisdiction_mapper.py`, `models.py`, `playbook_loader.py`, `redline_generator.py`, `utils.py`, `__init__.py` | 232, 105, 121, 81, 92, 164, 100, 25, 0 | none | No header: standard library only (`dataclasses`, `difflib`, `re`, `pathlib`, `enum`). |

A second change that the `uv` rule forces. 7 agent files run inline snippets: `cd plugins/tech-contracts` then `uv run python3 -c "from scripts.<module> import ..."`. `grep -rn "uv run python3" agents skills SKILL.md README.md` gives 10 lines in 7 agent files (re-run on 2026-12-06), and `grep -rn "cd plugins/tech-contracts" agents skills README.md` gives 9 lines in 6 files. In this repo neither works: `plugins/tech-contracts` is the wrong path for an installed plugin, and `uv run python3` needs the uv workspace of the source repo, which is not here. The 6 library calls (`validate_contract`, `load_clause_library`, `map_jurisdictions`, `check_compliance`, `load_playbook`, `generate_redline`) have no command-line entry. Task 21 adds one script, `scripts/tc_cli.py`, with a PEP 723 header (a comment block at the top of a script that lists its packages, which `uv` reads) (`dependencies = []`, `requires-python = ">=3.11"`) and one subcommand for each call. Each agent then runs `uv run --quiet "${CLAUDE_PLUGIN_ROOT}/scripts/tc_cli.py" <subcommand> ...`. The `uuid` and `datetime` one-liners (orchestrator lines 29 and 47, redline line 133, synthesizer line 220) become a `new-id` and `now` subcommand. Exit codes follow the repo standard: 0 ok, 1 data error, 2 usage error. A failed run prints the cause and the fix ("install uv"). The README says "Needs `uv`".

### 3.3 The charter files: `.charter-conforms`, schemas, the sha256 pin (a stored fingerprint of a file, which a test compares)

The source tests and the serializer read 2 files from the source repo root: `docs/standards/schemas/agentic-pricing/clause-package.schema.json` and `.../pattern_catalogue.yaml`. That folder is not in this repo. 3 places read it: `scripts/clause_package_serializer.py:32-41` (a runtime read, 4 parents up from the script, so it fails in an installed plugin), `scripts/bootstrap_clause_package_schema_hash.py:21-30`, and `tests/conftest.py:71-80` plus `tests/unit/test_charter_clause_package_schema_sha256.py:13-20`.

`plugins/pricing/schemas/agentic-pricing/` here holds both files. Checked with `shasum -a 256`:

- `pattern_catalogue.yaml`: same bytes as the source (`ca268549...4eca2`).
- `clause-package.schema.json`: differs in 1 line, the `$id` (`diff` shows line 3 only). Here it is `9af84b7c...911e6`. The source pin is `72e9f1bb...1891bf`. **The fingerprint test (test group 2) will fail on the copied pin until Task 21 re-pins.**

Decision: the plugin keeps its own copy of both files at `schemas/clause-package.schema.json` and `schemas/pattern_catalogue.yaml`, as `aiml` and `gtm` do. A runtime script must not read the files of another plugin: the plugin cache can hold them in another place, or not at all. Task 21 copies the pricing files byte for byte, sets the 4 paths above to `<plugin root>/schemas/`, and re-pins the clause-package hash with the script and its `--confirm-audited` flag (the audit is the one-line `$id` diff above). The tests keep both test groups, so drift between the copy and pricing's file still shows: a test compares `schemas/*` to `../pricing/schemas/agentic-pricing/*` and skips with a reason when pricing is not beside it.

`.charter-conforms` keeps its text. `grep -rn charter-conforms plugins scripts .github` finds no repo scan of the file here, so the cross-plugin contract in the source ADR-003 (lines 79 to 95, a pricing test that does not exist here) does not apply. Task 21 rewords that section.

### 3.4 Test group 4, the vocabulary linter

`tests/unit/test_specimen_vocabulary_linter.py` imports `vocabulary_linter`. In the source this is `libs/vocabulary_linter`, installed by `requirements-dev.txt`. Here the same package lives in `plugins/pricing/vocabulary_linter/` (a Charter linter that reads `schemas/agentic-pricing/vocabulary.yaml` from its own plugin). Decision: keep the test group. `tests/conftest.py` puts `plugins/pricing` on `sys.path` when that folder exists, and the test skips with a reason when it does not. The test group protects public customer wording in the 6 specimens from internal terms, which is worth 4 lines. Tests do not ship, so the public plugin has no path to a sibling.

### 3.5 `test_ruff_clean.py` and `test_no_bare_python3.py`

- `tests/unit/test_ruff_clean.py` (test group 6): drop. It runs `ruff check .` with the source rules (E, F, I) and needs `ruff` on `PATH`. This repo lints every changed `.py` file in CI (`scripts/ci-lint.py`, rules F and E9). Two linters with two rule sets would disagree.
- `tests/unit/test_no_bare_python3.py`: keep and turn around. It now forbids `uv run python3` in prompts, in the README and in `.md` files (the string needs the source workspace), and it keeps the exclusion for `#!/usr/bin/env python3`. Task 21 writes the new test before it edits any prompt (RED, then GREEN). The `mcp-servers` entry in its exclude set goes.

### 3.6 `docs/`

Keep (5): `docs/adr/ADR-001`, `ADR-002`, `ADR-003`, `docs/INDEX.md`, `docs/diagrams/tech-contracts-c4.md`. Each stays because it records a kept decision or names the plugin's structure. Task 21 edits them (section 5.4). The new ADR-004 joins them, and the INDEX gains a row.

Drop (10): all of `docs/plans/` (`git ls-files docs/plans`). They are the development history of v1.1 to v2.0 (February to March 2026). 4 of them hold a finding of `check-public-content` (section 8): 2 have an author line with a personal name, and 2 hold home paths of the author's machine (`check-public-content` flags 2 plan files for a home path). The file the global constraints name for private docs is `docs/superpowers/`, not `docs/plans/`. Only text points at a plan: `ADR-001` lines 92, 138 and 147 name 2 plan paths (one of them is not even in the source), and `test_no_bare_python3.py` has a comment. Task 21 rewords those 3 ADR lines to plain text (section 5.4). Found with `grep -rn "docs/plans" . --exclude-dir=plans --exclude-dir=__pycache__`.

### 3.7 Completion: the `DONE:` line and the handoff file

In the source, `release.json` says `done_signal: "DONE: tech-contracts"` and `dpo_reporting_protocol: file-based`. The orchestrator ends with 2 steps (`agents/orchestrator.md:333-358`): write `{output_dir}/tech-contracts-handoff.json`, then print `DONE: tech-contracts` as its last line. `tests/unit/test_agent_structure.py:128-176` pins both.

Here `mission-control` knows a plugin run is complete by its result file (ADR-070 for its own stages, ADR-067 for dispatched plugins). A plugin with no entry in `plugin-map/plugin-map-1.0.0.json` gets a generic dispatch: mission-control takes the return of the agent as the end of the run and says so in one line (ADR-067 decisions 5 and 6). ADR-067 decision 2 gives an entry only to a plugin that exists here and that the source names. `tech-contracts` is named in the source `gate-protocol.yaml` (line 301) and now exists here, so mission-control's own port task decides whether it gets an entry. The result-file standard (`plugin-result/1`, the files `result-file.json`, `questions/*.json`, `caller-grants.json`, `scripts/result_name.py`) is the full contract. This inventory does not adopt it: a feeder needs the generic path, and the standard would add 4 files and a checker for a plugin whose review output is a Markdown report.

What `tech-contracts` must do to fit:

1. The orchestrator stops printing `DONE: tech-contracts` and stops writing `tech-contracts-handoff.json`. Its last act is the file `{output_dir}/final-report.md`, which it already writes. It returns the path of that file and the risk rating in 2 plain lines.
2. The 7 worker agents keep `DONE: {slug}` (`grep -rn "DONE:" agents | wc -l` gives 11 lines: 7 in the workers, and 4 in the orchestrator at lines 292, 329, 333 and 358). It is the plugin's own return value between its agents, and the orchestrator only logs a warning when it is missing (`orchestrator.md:329`). It is not a signal to a caller.
3. `TestOrchestratorDoneSignal` and `TestOrchestratorHandoffExtraction` change to pin the new last step: the report path and the rating line. `test_orchestrator_handoff_risk_rating_pattern_covers_nda_workflow` keeps its point (the `Classification:` pattern for NDA triage) and moves to the new rating line.
4. The `light_mode` and `TC_SUMMARY` parts stay. They exist so a parent does not flood its context, which still serves mission-control.

Task 21 gave `tech-contracts` a map entry in mission-control for one route, `tech-contracts:review-agent`, with `kinds: []` (no result file). The gate dispatch passes `mission_dir`, `dpo_id`, `dpo_artifacts_dir`, `artifacts_written` and `automated: true`. `review-agent` reviews the files that `artifacts_written` names, writes `{dpo_artifacts_dir}/gap-analysis.md` and returns its path. When an input is missing, it writes no file and returns one line, `Missing input: <field>`.

### 3.8 Skill and agent names

The 6 skills keep `name: tech-contracts:<verb>` (`audit`, `draft`, `negotiate`, `review`, `setup-playbook`, `triage-nda`). 2 reasons. First, 3 plugins here name `tech-contracts:review`, `tech-contracts:audit` and `tech-contracts:negotiate` in their text (`plugins/gtm/README.md:197`, `plugins/corporate-development/README.md:154`), and `mission-control` names `tech-contracts:review-agent`. Second, `plugins/pricing/skills/` already holds bare `audit`, so a bare name would clash. `scripts/check-skill-names.py` accepts `<plugin>:<folder>`. Agent files keep `name:` equal to the file stem (checked: all 8 do).

### 3.9 Legal wording

The plugin holds no sentence that says "not legal advice", and no disclaimer text of its own. These commands were run from the source plugin folder:

- `grep -rniE "not legal advice|attorney|disclaimer|counsel" --exclude-dir=mcp-servers --exclude-dir=plans --exclude-dir=__pycache__ --exclude-dir=tests .` gives 18 lines in 11 files.
- `grep -rniE "advice|lawyer|not a substitute|informational|disclaim" . --exclude-dir=mcp-servers --exclude-dir=plans --exclude-dir=tests` finds nothing more that is a notice (the hits are the word "informational" in a risk-rating rule and the persona "Lawyer" in the C4 diagram).

Task 20 keeps each of these 18 lines word for word. 16 stay byte for byte; 2 differ in punctuation only (the table says which). 11 are routing words that tell a user when to involve a lawyer. 5 are legal terms inside clause or contract text (`consulting.md` 38, 82 and 93, `licensed.md` 93, `P15.yaml` 32). 2 are regulator names (`ccpa.md`):

| File:line | Word | Kind |
|---|---|---|
| `README.md:232` | senior counsel | routing line in an example |
| `agents/review-agent.md:125` | counsel | routing option |
| `agents/nda-triage-agent.md:72` | counsel | routing line |
| `agents/nda-triage-agent.md:76` | counsel | routing line; the outcome name is a code span, so it differs from the source in punctuation only, by ruling |
| `agents/nda-triage-agent.md:95` | counsel | routing format |
| `agents/nda-triage-agent.md:128` | counsel | summary format |
| `skills/triage-nda/SKILL.md:8` | counsel | routing list; the 3 outcome names are code spans, so it differs from the source in punctuation only, by ruling |
| `skills/triage-nda/SKILL.md:48` | counsel | routing line |
| `skills/setup-playbook/SKILL.md:38` | senior counsel | playbook field |
| `skills/setup-playbook/SKILL.md:79` | counsel | routing rule |
| `skills/setup-playbook/SKILL.md:80` | senior counsel | routing rule |
| `clause-library/agentic-pricing/P15.yaml:32` | outside counsel | clause note |
| `clause-library/consulting.md:38` | attorney | clause text ("power of attorney") |
| `clause-library/consulting.md:82` | counsel | clause text |
| `clause-library/consulting.md:93` | counsel | clause text ("legal counsel") |
| `clause-library/licensed.md:93` | Disclaimer | clause text (a warranty disclaimer) |
| `compliance/ccpa.md:3` | Attorney General | regulator name |
| `compliance/ccpa.md:5` | Attorney General | regulator name |

The same words also sit in 3 test files (`tests/unit/test_playbook_loader.py:23,115`, `tests/fixtures/agentic-pricing/P15.example.json:27`). Those stay unchanged.

**Open question for the owner:** a public contract tool ships with no "not legal advice" notice. Task 20 must not add one. The owner decides if the README should carry one, and in which words.

### 3.10 Public content

`plugins/` ships to the public marketplace except `tests/`, `docs/superpowers/` and `CLAUDE.md` files (`release/export.conf`; `plugins/mission-control` here has no `export.conf` of its own, so the tech-contracts port needs none). Nothing that ships holds a personal email, home path, session link, or private name.

Measured with `PUBLIC_DENY_LIST="$(git config user.name)" python3 scripts/check-public-content.py --root <source plugin folder>` from the worktree root (the deny list comes from the git author name, so no name is written here): 53 findings in 7 files. Those files: `.claude-plugin/plugin.json` (name and email), `README.md` (line 272), `docs/adr/ADR-002-playbook-and-nda-triage.md` (line 5, an `**Author:**` line), and 4 plans (dropped, section 3.6). After the drops, 3 files remain, and each is rewritten or edited (section 5).

Things that a deny-list search does not catch, and that must not ship (section 8 has the commands):

- `README.md:13` and `docs/adr/ADR-001-tech-contracts-plugin-architecture.md:11`: the marketplace name that starts with the owner's three initials, which is the source marketplace.
- `README.md:18`: `/plugin install tech-contracts@ai-advanced-futures`, the source install line.
- `.claude-plugin/plugin.json:26-27`: the source repo URLs.
- `docs/adr/ADR-003-yaml-specimen-format.md:6`: a path into the source repo (`docs/standards/agentic-pricing-charter.md`) and the pull-request number `#98`; lines 81 to 92 name `PR #105` and a pricing test file that does not exist here.
- `docs/adr/ADR-001`: lines 24 to 27 and 65 name a set of numbered design principles after a person (5 lines; the name is in the first words of each). `plugins/pricing` here ships a rubric with the same name in its skill text, so the owner has not treated the name as private. Task 21 keeps the 5 lines and the owner confirms (open question 2).

An `export.conf` change is not needed: `plugins/` is already an `include` line. The new plugin needs a `release/allowlist.txt` entry only if a file carries an address that the check flags; after Task 21 none does.

## 4. Whole files dropped inside kept folders

Task 20 copies the folders, then deletes each file below. Each path exists in the source at version 2.2.0 (checked with `test -f`).

### 4.1 Plugin files

| File | Reason |
|---|---|
| `mcp-servers/` (26 files: `git ls-files mcp-servers`) | 3.1 |
| `docs/plans/` (10 files: `git ls-files docs/plans`) | 3.6 |
| `.claude-plugin/release.json` | section 2 |
| `SKILL.md` | section 2 |
| `pyproject.toml` | 3.2 |
| `uv.lock` | 3.2 |

### 4.2 Test files

| File | Reason |
|---|---|
| `tests/unit/test_ruff_clean.py` | 3.5 |

The 3 test files inside `mcp-servers/` are counted in 4.1.

## 5. Kept files that need an edit

Found with `grep -rnE` for these words over the kept files: `mcp`, `deal_memory`, `docx_available`, `legal_data`, `DONE:`, `handoff`, `docs/standards`, `libs/`, `REPO_ROOT`, `cd plugins/tech-contracts`, `uv run python3`, the source repository name, `release.json`, and the three initials of the owner. The deny list of the owner name was also run. Each hit was then read in context.

### 5.1 Agents and skills

| File | Where | Edit |
|---|---|---|
| `agents/orchestrator.md` | `### Step 0c: Check MCP Availability`, lines 59 to 90 | Remove the step and the 3 flags. |
| `agents/orchestrator.md` | lines 282 and 287 to 288 (file table rows), lines 316 to 318 (flags in the Task prompt) | Remove the `prior-deals-context.md` row, the 2 `.docx` and email rows, and the 3 flag lines. |
| `agents/orchestrator.md` | lines 29 and 47 (`uv run python3 -c`) | Use the `new-id` and `now` subcommands of `tc_cli.py` (3.2). |
| `agents/orchestrator.md` | `## Final Step: Emit Handoff and DONE Signal`, lines 331 to 358 | Replace with the 2-line return (3.7); remove the handoff JSON and the final `DONE:` line. |
| `agents/orchestrator.md` | line 292 and 329 | Reword so `DONE: {slug}` is the workers' own return value (3.7). |
| `agents/intake-agent.md` | `### Step 9: Surface Prior Deals`, lines 141 to 170; line 180 | Remove the step and the line about `prior-deals-context.md`. Renumber nothing else (Step 9 is the last). Line 121: use `tc_cli.py`. |
| `agents/compliance-agent.md` | `## Legal Citation Grounding`, lines 168 to 190 | Remove the section. Lines 63 and 86: use `tc_cli.py`. |
| `agents/redline-agent.md` | `## DOCX Output`, lines 149 to 166; lines 176 to 180 | Remove the section and the `.docx` and email lines. Lines 51 and 133: use `tc_cli.py`. |
| `agents/synthesizer-agent.md` | `## Deal Auto-Capture`, lines 213 to 239 | Remove the section. |
| `agents/review-agent.md` | line 25 (`cd plugins/tech-contracts`, `uv run python3 -c`) | Use `tc_cli.py`. |
| `agents/draft-agent.md` | line 47 | Use `tc_cli.py`. |
| `skills/*/SKILL.md` | none | No edit. No skill names an MCP tool, a source path, or `uv run python3` (`grep -n "mcp\|python3\|plugins/tech-contracts" skills/*/SKILL.md` gives nothing). |

All edits to an agent file must leave the file at zero findings from `prompt_lint.py` (section 7). The `## Mode Detection` block stays in the 3 agents that hold it (`intake-agent.md:22`, `draft-agent.md:24`, `nda-triage-agent.md:28`; `grep -rn "AskUserQuestion" agents skills` gives these 3 lines and no other). It is how an automated dispatch with `automated: true` skips the questions, and the dispatch contract of mission-control here (ADR-067 decision 5) passes that key. None of the 8 agents lists `AskUserQuestion` in `tools:`, and no skill does. Task 21 may reword the block to pass the linter only if it changes no meaning and keeps the 3 copies equal.

### 5.2 Scripts, schemas, config

| File | Where | Edit |
|---|---|---|
| `scripts/clause_package_serializer.py` | docstring line 6, lines 28 and 32 to 41 | Change the docstring line `cd plugins/tech-contracts && uv run python -m ...` to `uv run --quiet "${CLAUDE_PLUGIN_ROOT}/scripts/clause_package_serializer.py"`; re-pin the clause-package hash; point `_SCHEMA_PATH` and `_PATTERN_CATALOGUE_PATH` at `<plugin root>/schemas/`; add the PEP 723 header (3.2, 3.3). |
| `scripts/bootstrap_clause_package_schema_hash.py` | lines 21 to 30 and the usage text in the docstring | Point `SCHEMA_PATH` and `PATTERN_CATALOGUE_PATH` at the plugin's own `schemas/`; drop `REPO_ROOT`; the usage line says `uv run --quiet scripts/bootstrap_clause_package_schema_hash.py`. |
| `scripts/generate_specimen_fixtures.py` | usage text, import | PEP 723 header; the docstring says it is a maintainer tool that reads `tests/`. |
| `scripts/redline_generator.py` | none | No edit. |
| `scripts/` other 8 files | none | No edit. |
| `requirements-dev.txt` | lines 6 and 8 | Remove `ruff` and `-e ../../libs/vocabulary_linter`. |
| `schemas/clause-package.schema.json`, `schemas/pattern_catalogue.yaml` | new | Copy from `plugins/pricing/schemas/agentic-pricing/` (3.3). |
| `.claude-plugin/plugin.json` | all | Rewrite (section 2). The `description` drops the sentence about v2.2.0 and v2.1.x history. Version `2.2.0`. |

### 5.3 Tests

| File | Edit |
|---|---|
| `tests/conftest.py` | `REPO_ROOT` (line 59) and the 2 fixtures `charter_schema_path` and `pattern_catalogue_path` (lines 71 to 80) point at the plugin's own `schemas/`. Add the `plugins/pricing` path for Gate 4 (3.4). |
| `tests/unit/test_charter_clause_package_schema_sha256.py` | Lines 13 to 20: read the plugin's `schemas/`. Add the pricing-copy equality test (3.3). |
| `tests/unit/test_charter_conformance.py`, `test_charter_conforms_format.py`, `test_conftest_paths.py`, `test_format_checker_anti_regression.py`, `test_pattern_id_membership.py`, `test_pydantic_field_order.py` | They use the fixtures from `conftest.py`. Reword "Charter schema changed upstream" messages to name the pricing copy. No other change. |
| `tests/unit/test_specimen_vocabulary_linter.py` | `pytest.importorskip("vocabulary_linter")` (3.4). |
| `tests/unit/test_no_bare_python3.py` | Turn around (3.5). |
| `tests/unit/test_agent_structure.py` | Lines 128 to 176: pin the new last step (3.7). Lines 204 to 215: the root `SKILL.md` test already skips when the file is absent; remove it, since the file no longer exists. |
| `tests/unit/test_agent_structure.py` (new test) | Pin 3 things: no `mcp__` name, no `deal_memory_available`, no `docx_available` anywhere under `agents/`. This is the guard for section 3.1. |

### 5.4 Docs

| File | Edit |
|---|---|
| `docs/INDEX.md` | Add the row for ADR-004. |
| `docs/adr/ADR-001-tech-contracts-plugin-architecture.md` | Line 11: the marketplace name that starts with the owner's three initials becomes "the source marketplace". Add a note at the top that the file records decisions made in the source repo. Lines 92, 138 and 147 name plan files that drop: change each path to plain text ("design note, not ported"). Lines 91 and 146 name Pinecone as a rejected or future idea: keep them (history). |
| `docs/adr/ADR-002-playbook-and-nda-triage.md` | Line 5 (`**Author:**`) stays, by the precedent of the mission-control ADRs, which keep their author lines. Line 17 names "the Anthropic knowledge-worker marketplace": keep. |
| `docs/adr/ADR-003-yaml-specimen-format.md` | Line 6: replace the source path and `PR #98` with "the agentic-pricing charter (shipped in `plugins/pricing`)"; lines 79 to 95 (the cross-plugin parser contract and `PR #105`): remove, because the pricing test it names is not in this repo; lines 97 to 104: reword to the local `schemas/` copy. |
| `docs/diagrams/tech-contracts-c4.md` | Lines 13 and 20 name `thinktank:debate`, which exists here: keep. Check that no node names an MCP server. |
| `README.md` | Rewrite (section 2). Remove `## MCP Servers (v2)` (lines 237 to 268), the personal name (line 272), the marketplace name (line 13), the install line (line 18), the "Fixture-generation helper", "sha256 bootstrap" and "7-gate drift architecture" bullets that name the source (lines 7 to 11). Add "Needs `uv`", the 6 skill names, and the note that `thinktank` is needed for `negotiate`. |

## 6. Hits that are not a problem

Task 21's scan for dropped names must not flag these. Each was read in context.

| File and line | Word | Meaning |
|---|---|---|
| `docs/adr/ADR-001-tech-contracts-plugin-architecture.md:91, 146` | Pinecone | a rejected option and a future trigger, in the history of a decision. Not a dependency. |
| `agents/*.md`, `README.md`, `SKILL.md` | `thinktank:debate` | the `thinktank` plugin exists here (`plugins/thinktank/commands/debate.md`). The plugin works without it: `orchestrator.md:257` says to go on without the negotiate layer. |
| `docs/adr/ADR-001`, `README.md` | `mission-control` | a description of the `light_mode` rule and how a parent uses the plugin. It names the plugin that ships here. |
| `compliance/ccpa.md:3, 5` | Attorney General | the regulator. |
| `clause-library/*`, `compliance/*` | words such as "standards" | contract and legal standards. No hit is `docs/standards`. |
| `tests/unit/test_conftest_paths.py` | `Charter` | the agentic-pricing charter, a document that `pricing` ships here. |

## 7. Prompt files and the linter

The check `python3 scripts/check-prompt-fit.py --base origin/main` wants zero findings for a new prompt file from `plugins/prompt/scripts/prompt_lint.py`. Each count below comes from this command, run from the source plugin folder, with the linter from this worktree:

`python3 <worktree>/plugins/prompt/scripts/prompt_lint.py <file>`

A rule count comes from the same output, column 2, with `awk 'NF>3 && $1 ~ /^[0-9]+$/ && $2 ~ /^[A-Z][0-9]$/ {c[$2]++} END{for(k in c) printf "%s=%d ",k,c[k]}'`.

| File | Instructions | Findings | By rule |
|---|---|---|---|
| `agents/compliance-agent.md` | 16 | 7 | P7=5, L1=1, P3=1 |
| `agents/draft-agent.md` | 14 | 4 | P7=3, L1=1 |
| `agents/intake-agent.md` | 19 | 2 | P7=2 |
| `agents/nda-triage-agent.md` | 13 | 2 | P7=2 |
| `agents/orchestrator.md` | 25 | 4 | P7=2, L1=2 |
| `agents/redline-agent.md` | 7 | 3 | P7=1, L1=2 |
| `agents/review-agent.md` | 13 | 7 | P7=3, L1=4 |
| `agents/synthesizer-agent.md` | 33 | 5 | P7=5 |
| `skills/audit/SKILL.md` | 5 | 0 | |
| `skills/draft/SKILL.md` | 2 | 0 | |
| `skills/negotiate/SKILL.md` | 3 | 0 | |
| `skills/review/SKILL.md` | 4 | 0 | |
| `skills/setup-playbook/SKILL.md` | 1 | 0 | |
| `skills/triage-nda/SKILL.md` | 1 | 1 | P7=1 |
| `SKILL.md` (root, dropped) | 1 | 0 | |
| **Total (15 files)** | 157 | 35 | |

Check: `python3 <linter> agents/*.md skills/*/SKILL.md SKILL.md | tail -2` gives `15 files read, 157 instructions, 35 findings, 0 errors`. There is no `commands/` folder, so there is no command file to count.

For the 14 kept files the total is the same 35 findings, because the dropped root `SKILL.md` has 0. 9 files hold a finding: 8 agents and `skills/triage-nda/SKILL.md`. The 5 other skills are at zero. The sections that section 5.1 removes hold some of these findings. Task 21 re-runs the linter after its edits and fixes the rest. `orchestrator.md` has the most instructions after `synthesizer-agent.md` (33), which sits in the "watch" band; the removal of the Deal Auto-Capture section lowers it.

**Tool grants.** `tests/test_tool_grants.py` refuses an agent that lists a search tool of Claude Code (the file-pattern tool or the content-search tool) together with Bash. Found with `grep -n "^tools:" agents/*.md`: 6 agents did (orchestrator, review, redline, nda-triage, draft and compliance). `synthesizer-agent.md` has both search tools and no Bash, and `intake-agent.md` has Bash and neither search tool, so both pass.

Task 21 removes both search tools from the 6 agents, because each has Bash: the agent finds files with `find` and searches with `grep`. No prompt line names either tool outside the `tools:` lines. Task 21 also writes the new `tools:` lines in the plain form (`Read, Write, Bash`) that sibling agents use.

## 8. Commands for the public-content findings

- `PUBLIC_DENY_LIST="$(git config user.name)" python3 scripts/check-public-content.py --root <source plugin folder> | grep -E '^[^ ]+:[0-9]+:' | cut -d: -f1 | sort -u` gives 7 files.
- A `grep -rnE` over the plugin (less `mcp-servers/` and `plans/`) for the source repo name, the source marketplace name and the three initials of the owner gives `README.md:13` and `ADR-001:11` (the initials), plus the 2 URLs in `plugin.json`.
- `grep -n "Author\|Deciders" docs/adr/*.md` gives 1 line, `ADR-002:5`.
- `grep -c "Principle #" docs/adr/ADR-001-tech-contracts-plugin-architecture.md` gives 5.

After Task 20 and 21, the check must be run on the port folder with the same deny list. Expected: 3 findings, each kept by ruling: `NOTICE` lines 4 and 9 (the attribution and copyright lines that the license requires) and `ADR-002` line 5 (the author line, section 5.4).

## 9. Open questions

1. The legal notice (section 3.9). Owner decides.
2. The named design principles in ADR-001 lines 24 to 27 and 65 (section 3.10). Owner confirms they may ship.
