# Changelog

## 1.4.25

- `adr.py new` now corrects the value of `--area` to a name that `adr.py check` accepts: `Data Storage` becomes `data-storage`, and a `NOTE:` line on standard error gives the stored name. `architecture:learn` now gives the form of the name.
  New stop: with no `--map-area`, `new` now exits 2 and writes no file for a value with a digit first, with only symbols, or with a character outside ASCII, and also for `true`, `false` and `null`. Before, it wrote an ADR that `check` refused. A reserved word of `links.tsv`, such as `related`, and an empty value now also stop before the write. Give another area name.

## 1.4.24

- ### Fixed
  
  - `architecture:explore` makes no Edit or Write of its own on an ADR file, frontmatter included, also when you ask for one directly. An accepted choice about a proposed ADR becomes a new accepted ADR, and the proposed ADR stays unchanged. For a missing `generated` field, explore names `/architecture:migrate`, which you start. The skill also names `map_area=null`, which clears a map area (PLAN-STORY-710).

## 1.4.23

- Plugin scripts start in the plugin folder and work in the project folder.
  
  - A script stops with an error when it starts in the plugin folder and the shell gives no `PWD`.

## 1.4.22

- ### Fixed
  
  - `architecture:explore` saves the map area of a new ADR only when the person confirmed or named it. The card of a choice shows the proposed area. For external ADRs that you permit without individual questions, explore now asks 1 question about their areas before it saves them. With no confirmed area, it saves the ADR without `map_area` and reports it as unmapped (PLAN-STORY-709).

## 1.4.21

- Setup writes its block only into the real `CLAUDE.md` of the project, or into the `AGENTS.md` or other `CLAUDE.md` of the project that `CLAUDE.md` links to. For each other link, setup stops this step and names the file. Put the real file in its place and run setup again.

## 1.4.20

- Plugin scripts start in the plugin folder and work in the project folder.
  A script stops with an error when it starts in the plugin folder and the shell gives no `PWD`.

## 1.4.19

- The graph commands write only inside the bundle. Each file and folder of a bundle must be the real file or folder: a write command stops and names the first one that is not, with the count, so put the real one in its place. When the bundle folder is the project root, this holds for the full project: put the real file or folder in place, or move the bundle to a folder below the root. This also holds for `/architecture:setup`. `log`, `upgrade` and `regen` stop when the ADR folder of the config does not exist. A repository with its own copy of the ADR scripts gets the new scripts with `/architecture:setup --refresh --force`.

## 1.4.18

- `/architecture:import` no longer needs `bash` or `python3` on `PATH` to find the knowledge plugin. It uses `scripts/plugin_finder.py` in place of `probe-plugin.sh` (PLAN-STORY-937). When it finds no plugin, the message names each place that it read and why that place gave no plugin. When it cannot read a place, the message says that the search is not complete, not that the plugin is not installed.

## 1.4.17

- Security: the ADR hook no longer runs a program of your project. Before, a `.venv` in the session folder or in a parent folder could select the Python that `uv` starts for the hook. The hook now starts `uv` in the folder of the plugin (PLAN-SECURITY-78).
  
  - The hook now checks a page on Windows when Claude Code gives the path as `C:\...`, and when `PATH` has no `jq` and no `python3` that works. Before, the hook said nothing in these cases (PLAN-STORY-937).
  - The hook finds the knowledge plugin with the new script `scripts/plugin_finder.py`, which needs no `bash` and no `python3` on `PATH`. When the plugin is not installed, the SKIP line names each place that the hook read. When a place cannot be read, the line says that the search is not complete.

## 1.4.16

- **`adr.py new` takes the number of the new ADR with `--id` (PLAN-STORY-1347).** `--id 60` makes `0060-<slug>.md`. Use it when another branch or an open pull request already has the next number. With no `--id`, the new ADR gets the next number, as before. `/architecture:learn` gives a number only when the session knows of such a clash.
  
  **A new stop: `scripts/adr/adr_new.py --id` refuses a value that is not a number from 1 to 9999, and each value in a corpus with the id scheme `date`.** Give a valid number, or leave `--id` out.
  
  In gate mode `plugin+repo`, the copy of the scripts in `scripts/adr/` gets the `vendored-drift` warning, and `adr.py check --strict` fails, until you run `/architecture:setup --refresh --force`. `--refresh` alone shows the diff and does not write a file that differs.

## 1.4.15

- `adr.py upgrade` and `scaffold.py --adopt` check all pages before the first write, so a stop leaves no half-written corpus. After the repair, `--adopt` runs again.
- `adr.py upgrade` keeps each value of a `parent_spec` list, and it writes no empty `description`. A `by hand:` line names each page that a person must repair.
- `--adopt` in the gate mode `repo` accepts a page that only the ADR parser can read, for example with `title: A: B`.
- New stop: `adr.py upgrade` names each page that it cannot read, and changes no file. Repair the frontmatter of the pages and run it again.
- New stop: `scaffold.py --adopt` stops on a page that it cannot read, now also in the gate mode `repo`. Repair the page and run it again.
- 3 stops of `adr.py upgrade` give exit 2 in place of exit 1: an `index.md` that the generator did not write, a page that is not UTF-8, and a `manifest.md` with no frontmatter. A script that reads exit 1 for them must read exit 2.
- A project in the mode `plugin+repo` gets the new generator with `/architecture:setup --refresh --force`.

## 1.4.14

- When no person can answer, `architecture:learn` asks no question about a GitHub issue and opens no issue. When the run wrote a Report entry, the skill ends its last message with the title and the full body of the issue, so that the caller can give them to a person. The 2 questions for a person do not change.

## 1.4.13

- ### Fixed
  - The reverse link of `deviates_from` in the LINKS block of an ADR is `deviated from by:`. Before, it was `deviates from from:`. The reverse links `refines from:` and `related from:` do not change (PLAN-STORY-1339).
    Run `adr.py regen` 1 time after the update. This is necessary only when an ADR names another ADR in `deviates_from`. The stop depends on the gate mode:
    - Gate mode `plugin`: the named ADR is stale until the regen. `adr.py check` gives `[index-drift]` and exits 1, and `regen --check` gives `STALE`. Run `/architecture:index`, which runs the regen, and commit the changed ADRs.
    - Gate mode `plugin+repo`: this applies to each repository, because the copy in `scripts/adr/` is old. `adr.py check` gives `[vendored-drift]`, and `check --strict` exits 1. Run `/architecture:setup --refresh`, then `/architecture:setup --refresh --force`, then `/architecture:index`. Commit the script and the ADRs together, because the CI gate (`adr_index.py --check`) fails when only 1 of them is committed.
    - Gate mode `repo`: nothing changes, because the tool of the repository writes the LINKS blocks.

## 1.4.12

- New skill `/architecture:import`: it brings an ADR corpus that another tool wrote into the checks. It prints a report first and writes nothing in the repository. The report gives the findings of today, each change, the tools of the repository that do the same job, the proposed gate mode, and the value of the hook switch.
- After 1 yes, import writes the fixes as 1 change with no commit. The text of each ADR stays the same. It writes nothing while a finding blocks it or when a file changed after the report.
- `/architecture:setup` offers Import first when it finds a corpus and no `.claude/adr.json`, and starts the import skill for that choice. Its text for Adopt now says that Adopt can add a generated LINKS block to an ADR.

## 1.4.11

- `/architecture:ask` tells the model at the start of the skill to search with 1 plain `grep` command and no shell variable or loop, because Claude Code asks for permission for such a command. For the same reason, it tells the model to write no `{m,n}` in a pattern, and to open the files of the skill with the Read tool.

## 1.4.10

- Fix the PostToolUse hook on a machine where `uv` is not on the `PATH` of the session. The hook now also finds `uv` in its usual install folders, and uses `python3` only when it is 3.11 or newer and has `pyyaml` and `jsonschema`. Before, a `python3` 3.9, or a `python3` with no `pyyaml`, gave a Python error after each edit of a page.
- When the hook finds no `uv` and no such `python3`, it runs no step, gives 1 line that tells you to install `uv`, and exits 0. `BRAIN_UV_PATHS` (folders with `:` between them) replaces the default folders.
- On a `python3` 3.10 that has `pyyaml` and `jsonschema`, and with no `uv`, the hook ran before and now stops with 1 setup line. Install `uv`, or a `python3` 3.11 or later with the 2 packages.

## 1.4.9

Security: the skill that opens a public issue in `ai-advanced-futures/cc-plugins` says that only the person in the session gives the 2 yes answers. A `gh` login, a GitHub App or another session is not that person (STORY-309).

## 1.4.8

### Fixed

- The hook runs its inline Python with a safe path, so a file such as `json.py` in the project folder is not loaded. What you change: nothing (PLAN-STORY-1017).

## 1.4.7

### Changed

- `architecture:learn` grants only `git rev-parse --show-toplevel`, `adr.py` (both path forms) and `gh issue create --repo ai-advanced-futures/cc-plugins *`. It no longer grants `uv run *`, `git *` or `test *`. A step that ran another command now gets a permission prompt (STORY-299).
- The skill now says to run each command alone: a command joined with `;`, `&&`, `||` or `|`, or with `$(...)`, backticks or a redirect, no longer fits a grant, so Claude Code asks before it runs.
- The issue step sends the accepted body on standard input (`gh issue create --repo ai-advanced-futures/cc-plugins --body-file - <<'CC_PLUGINS_ISSUE_BODY_END'`), and the only gh grant is `gh issue create --repo ai-advanced-futures/cc-plugins *`.

## 1.4.6

### Changed

- The hook no longer runs after a Bash command. A save-script run regenerates the graph itself. A page that a shell command changes (for example `sed`), or that a save-script run changes, gets no hook check. CI and the learn skill check it. The matcher of the hook is `Write|Edit` (ADR-0028, PLAN-STORY-810). Update architecture, then reload each session.

## 1.4.5

### Changed

- Each adr log entry is 1 file `log/<YYYY-MM-DD>/<HHMMSS>-<4 hex>.md` in the ADR folder, so 2 open PRs that write to the adr brain do not conflict in `log.md`. `log.md` keeps its older entries and gets no new line. `adr.py log` with no operation lists the entries of `log/` and of `log.md`, newest first, with `--since` and `--limit`. `adr.py log` exits 2 when `archive_dir` is `log` (PLAN-STORY-928).
- Update knowledge to 2.2.29 or newer before architecture, then reload each session. An older knowledge plugin gives errors on an ADR folder with a `log/` folder. In `repo` gate mode, the repository tool keeps the `log/` folder as the plugin writes it.

## 1.4.4

### Changed

- The skill `ask` allows only the skill `knowledge:ask`, not each skill. A load of another skill from `ask` now asks for permission (PLAN-STORY-910).

## 1.4.3

### Fixed

- The plugin finds the knowledge plugin that this project installed, before the newest folder of the plugin cache. Before, it took the newest cache folder (PLAN-STORY-832).

## 1.4.2

### Changed

- `adr.py set` checks the changed page with the schema check and the required check before it writes. It now refuses, with exit 2 and 1 line `ERROR: set refuses <key>: ...`, a value that the schema refuses and that it wrote with exit 0 before (for example `date=2026-11-09T19:00:00Z`, `flag=true`, `title=~`). The page does not change. Give a value that the schema takes, or fix the page first with `adr.py check`. An error that the page already had does not stop a `set`. A map in an unknown key gives the same line, with no traceback.

## 1.4.1

### Fixed

- The hook command puts the plugin root path in double quotes. Before, the hook failed when the path of the plugin folder held a space (PLAN-STORY-828).

## 1.4.0

### Added

- `adr.py pages` lists the ADR pages of the graph as JSON on stdout, and writes no file. Each page has `id` (`adr:/<path>`), `title`, `lifecycle`, `status`, `date`, `area`, `file`, `description` and `summary`. `description` is the `description` field, or the first sentence of the decision. `summary` is the hand summary of the register row, or null. The archive is listed too. `--lifecycle accepted` keeps only the accepted ADRs. A page with broken frontmatter, or a missing ADR folder, gives 1 `ERROR:` line and exit 1. Mission-control calls `pages --lifecycle accepted` to find the decisions that bind a plan, so it never reads the ADR files itself. `pages` is a read command of the brain hook (`READ_COMMANDS`), so a Bash call of it runs no `regen` and no check.

## 1.3.21

### Changed

- `architecture:amending-adrs` now rewrites the register summary of an amended ADR. When an amendment changes the title, the decision or the `description` of an ADR, the step "Close every amend" rewrites the summary of its bullet in `docs/adr/README.md`, as step 3 of `architecture:indexing-adrs` says, and runs `regen` again (STORY-495). `adr_index.py` keeps a hand summary, so before this step the bullet kept the old summary.

## 1.3.18

### Changed

- The brain hook shows each `ERROR`, `WARN` and `SKIP` line of a changed page, and 1 count line for each rule and level of the other pages (`<rule> errors|warnings|SKIP lines on pages that did not change: <N>.`). An error on a page that did not change no longer stops the command. A line that names no page shows 1 time in a session. Both checks run each time. After a Bash command, the changed pages are the bundle files newer than `<git dir>/<save script>-hook-stamp`, and a command that changed no bundle file runs no step. (STORY-18)

## 1.3.17

### Added

- `adr.py init` and `adr.py upgrade` write `relative_links` in the ADR manifest: the 7 relationship fields that can name an ADR (not `parent_spec`). So `knowledge.py neighbors` and `walk` give the edges between ADRs (PLAN-STORY-757). It needs knowledge 2.2.31 or later. A vendored script that runs longer than 600 s is stopped with its full process group, and `adr.py` exits 1. An existing corpus gets the key with `/architecture:migrate` (or `adr.py upgrade`). An architecture version before 1.3.13 removes the key again at its next `init` or `upgrade`.

## 1.3.13

### Fixed

- `adr.py upgrade` and `adr.py init` keep each key of the manifest that they do not write, for example a hand-set `cite_folders`. Before, they removed it, and `K-cite` stopped for the ADR graph with no message. A hand-set `size_limit` still goes back to 150 lines and 3500 words.

## 1.3.11

### Fixed

- Use `AskUserQuestion` for ADR grooming choices and rewrite confirmations.

## 1.3.10

### Added
- The lint gives a warning `[register-placeholder]` for each `<!-- TODO: ... -->` placeholder in the generated block of the ADR register, with its line (PLAN-STORY-804). Replace each one with 1 line of meaning (`/architecture:index`, step 3). A warning does not stop the CI gate or the hook. `adr.py check --strict` and `adr_lint.py --strict` now exit 1 while 1 placeholder stays:
  - Gate mode `plugin`: the stop comes with the update. Replace the placeholders.
  - Gate mode `plugin+repo`: after the update, `check` gives `[vendored-drift]`, and `check --strict` exits 1, until you refresh the copied scripts and tests with `/architecture:setup --refresh --force` (`--refresh` alone shows the diff and writes nothing). After the refresh, replace the placeholders.
  - Gate mode `repo`: no change.

## 1.3.9

### Changed
- The LINKS block of an ADR writes each document target as a Markdown link relative to the ADR file, for example `- parent_spec: [docs/specs/a-design.md](../specs/a-design.md)`. Before, it was plain text. A URL, a graph link and a missing target stay plain text (PLAN-STORY-777).
  After the update, the stop depends on the gate mode. In gate mode `plugin`, each ADR with a document target is stale until the next index: `adr.py check` gives `[index-drift]`, `regen --check` gives `STALE`, and the general check of `knowledge` gives `[K-fresh]`. Run `/architecture:index` and commit the changed ADRs. In gate mode `plugin+repo`, the ADRs stay fresh, because the plugin and the CI gate run the copy in `scripts/adr/`, but `adr.py check` gives `[vendored-drift]` and `check --strict` exits 1. Run `/architecture:setup --refresh`, then `/architecture:setup --refresh --force` to write the new `scripts/adr/adr_index.py`, then `/architecture:index`, and commit the script and the ADRs together. The CI gate (`adr_index.py --check`) fails when only 1 of them is committed. In gate mode `repo`, nothing changes.

## 1.3.8

### Changed
- When the person names no area, `architecture:explore` asks each found choice (a choice inferred from documents, an assessment or code, a source conflict, or an external ADR that needs a question) as its own card after the sources question and before the goals card. Before, the goals card could come first (PLAN-STORY-708).

## 1.3.7

- Each command hook has a switch, `CC_PLUGINS_ARCHITECTURE_BRAIN_HOOK_ENABLED`: set it to `0` in the `env` of the project settings to turn the hook off. The README lists the switches.

## 1.3.6

### Fixed
- `setup` prints `NOTE: gate mode <mode>: --gate-command is only for gate mode repo; the command is not written` when `--gate-command` comes with a gate mode that is not `repo`, at first setup and with `--refresh`. Before, the command was dropped with no message. The run still exits 0 (PLAN-STORY-848).

## 1.3.5

### Fixed
- `adr.py` finds an ADR in a subfolder of the archive folder by its key, as the check does. Before, `set`, `link`, `unlink`, `remove` and `resolve` stopped with `no ADR is named KEY`, and `link` to `related` or `deviates_from` stored the bare key. When 2 or more subfolders of the archive hold an ADR with the name of the key, and the ADR folder and the top of the archive have none, each command exits 2, names each path, and writes nothing (PLAN-STORY-850).

## 1.3.4

### Fixed
- `adr.py link` adds no second copy of a link that the field already holds, and puts the stored path in the place of an older form of the same ADR. When the field already holds the link, `link` exits 0, prints `no change: KEY already has a FIELD link to TARGET` on stderr, and changes no file (PLAN-STORY-849).

## 1.3.3

### Fixed
- `setup --refresh --gate-mode repo` keeps the stored `gate.command` when `--gate-command` is absent; it removed it before. When the new mode is not `repo`, `--refresh` still removes `gate.command` (PLAN-STORY-847).

## 1.3.2

### Fixed
- `adr.py link` stores the path of the target ADR from the ADR folder (`NAME.md`, or `archive/NAME.md` for an archived ADR), so the check accepts the link. Before, a key with no `.md` or with a leading `/` was stored as given, and the next check refused it. In `related` and `deviates_from`, a bare ADR key gets the same path; a document path, a URL and a graph link are stored as given. `parent_spec` does not change.
- New stop: `adr.py link` with a target that is not an ADR (also `README`, `CLAUDE`, `log`, `manifest` or an index) in `supersedes`, `superseded_by`, `amends`, `amended_by` or `refines` exits 2 with `no ADR is named TARGET`, and writes nothing. Before, it exited 0 and stored the value. Give the key or the file name of an ADR. To link a document, use `related` or `deviates_from`.
- `adr.py unlink` removes the stored path, and also an old value that an earlier `link` wrote as given, or a link to an ADR that was renamed or removed (PLAN-STORY-844).

## 1.3.1

- K-fresh of the knowledge check now runs the copy of a brain plugin that is installed for the project (an install of local or project scope, then of user scope, from `installed_plugins.json`), not the newest folder of the plugin cache. With no install for the project, K-fresh gives `SKIP: K-fresh (no installed <plugin> for this project)`. `scripts/probe-plugin.sh` gets the options `--project <dir>` and `--no-cache`; a call with no option finds a plugin as before (PLAN-STORY-800). A test keeps the decoded form of a double-quoted page title with an escaped quote in `index.md`, the LINKS block and `archive/index.md` after `regen`.

## 1.3.0

### Added
- `.claude/adr.json` has a new key, `gate.mode`: `plugin`, `plugin+repo` or `repo`. A config with `gate.deterministic: true` and no mode is `plugin+repo`. Change it with `/architecture:setup --refresh --gate-mode <mode>`.
- In `plugin+repo`, regen and `adr.py check` run the vendored `scripts/adr/` copy, so their results match CI. When the vendored copy differs from the plugin copy, `adr.py check` gives 1 warning. A missing vendored script stops regen and the check: run `/architecture:setup --refresh`.
- In `repo`, the plugin writes ADR content, `index.md`, `links.tsv`, the archive index, `log.md` and `manifest.md`, and runs no lint. The repository tool owns the register block and the LINKS blocks; the plugin adds an empty LINKS block to a new page with links. Set `gate.command` to name the tool.
- `adr.py regen`, `adr.py init` and `scaffold.py --adopt` add the seed frontmatter to a register in the ADR folder that has none.

### Changed
- `/architecture:setup --refresh` shows the diff of each vendored file that differs, and writes it only with `--force`.
- `adr.py` now exits 2 for a `--by` value outside `human:<login>`, `<plugin>/<version>` and `process:<id>`. Pass no `--by`, or one of these forms.
- `adr_lint.py` and `adr.py check` now give the error `generated-by` for a `generated.by` value outside these forms. In the gate, the error is only for the ADRs that the pull request changes. Run `adr.py upgrade` first: it rewrites such a value to `adr/<version>` in place, keeps the date and each comment, and names each file that it cannot rewrite (`kept <file>: rewrite generated.by by hand`).
- A project in `plugin+repo` (a project with the deterministic gate) gets the `generated-by` rule in `adr.py check` and in its gate only after `/architecture:setup --refresh --force` writes the new copies `scripts/adr/adr_lib.py` and `scripts/adr/adr_lint.py`, because in that mode `adr.py check` runs the vendored lint. Run `adr.py upgrade` before the refresh, so that the check and the gate find no old stamp.

## 1.2.3

### Added
- `manifest.md` of the ADR corpus sets `size_limit: {lines: 150, words: 3500}` (D-9800, PLAN-STORY-809), so the `K-size` rule of the knowledge plugin (2.2.1 or later) warns only on an ADR at or above that size.
- An existing corpus gets the field at its next `adr.py upgrade` (`/architecture:migrate`) or `adr.py init`. An older architecture version removes the field again at its next `init` or `upgrade`.

## 1.2.2

### Fixed
- `adr_index.py` does not resolve a link target to a file outside the repository. Steps 6 and 7 of `resolve_target` skip a path that starts with `../` after normalisation, and the target is `missing`. `adr_lib.leaves_base` holds the test, and `adr_lint.py` uses the same function to tell an escaping reference from a dangling one. Before, a repository checked out inside another one (a git worktree below `.claude/worktrees/`) resolved `../../../data/CLAUDE.md` to the file of the outer checkout, so the LINKS block and `links.tsv` written there differed from those of CI, and `adr_index.py --check` failed in CI.
- In a checkout inside a folder that holds the target file, `adr_lint.py --strict` and `adr.py check --strict` now exit 1 for a doc target that leaves the repository root, as they already do in CI. Point the target at a file of the repository, for example `/data/CLAUDE.md`.
- A project with the deterministic gate (`--gate-deterministic`) gets this fix in its copies `scripts/adr/adr_index.py`, `adr_lib.py` and `adr_lint.py` only when `/architecture:setup --refresh` runs.

## 1.2.1

- Use the Sofa HITL question format in Architecture Explore, with source context, one question, options, pros and cons, and one recommended option.
- Ask for additional information sources at intake. Query registered local graphs through `knowledge:ask` and review supplied documents or code before each exploration question. Reuse context when it still answers the same point and report retrieval limits without inventing evidence.

## 1.2.0

- Add `/architecture:explore` to review evidence and discover architecture choices one question at a time, with or without an existing application or product requirements.
- Record accepted choices through `architecture:learn`. Keep rejected and deferred choices outside the ADR set. Review external decisions before adoption and request approval before saving deferred findings as knowledge.
- Add accepted-decision coverage across eight architecture areas. Keep `area` unchanged, use optional `map_area` for coverage, and let the person select the areas required for the first build. Refuse unfinished accepted records instead of counting them as coverage.
- Compare decisions with product requirements after source review and at the end. Report conflicts and gaps without changing the requirements.
- Continue from accepted decisions and open choices when evidence changes. Confirm replacements and leave unrelated decisions unchanged.
- Supply required model facts and dated evidence during mapped creation. Keep independent amendment behavior, and retire records with the correct lifecycle and OKF status.

## 1.1.0

- Use `knowledge:ask` as the normal evidence reader before domain page reads. Requires knowledge 2.0.0 or later; the manifest dependency remains `knowledge` because it has no version floor field. The shared reader takes a question only and searches local registered graphs. No plugin-specific ponder is added.
- Keep source lifecycle, amendments, partial supersession, archive history, extra corpora, legacy registers, and exact decision sets.
- Known single read queries leave the brain hook without regeneration; write commands retain regeneration and both checks.
- Live checks and speed or cost measurements remain separate; offline tests do not establish a performance gain.

## 1.0.14

### Fixed
- The code, the tests and the verbatim templates have no old ruff F or E9 finding (STORY-431). 6 unused imports are removed, in `scripts/scaffold.py`, `tests/test_adr_py.py`, `tests/test_claude_md_router.py` and `templates/verbatim/tests/test_lifecycle.py`. The test `test_the_vendored_scripts_import_only_the_standard_library` in `templates/verbatim/tests/test_adr_lint.py` no longer builds the unused set `guarded`. No check of any test is weaker. The change to `templates/verbatim/` deletes 4 lines and adds none.
- A project with the deterministic gate (`--gate-deterministic`) gets this fix in its copy `tests/adr/test_adr_lint.py` only when `/architecture:setup --refresh` runs. No project has a copy of `test_lifecycle.py`, because `scaffold.py` does not copy it. The public export leaves out `templates/verbatim/tests/` until STORY-439.

## 1.0.13

### Changed
- The issue offer of `architecture:learn` shows the full issue body, asks a second question that says that `ai-advanced-futures/cc-plugins` is public, and opens the issue only after a yes to the second question (STORY-286). Before, it opened the issue after the first yes, which was to the offer and not to the text.

## 1.0.12

### Fixed
- `adr.py set` keeps a time as the text that you give. Before, it wrote `2026-11-09T19:00:00Z` as `2026-11-09 19:00:00+00:00` (STORY-276).

## 1.0.11

### Changed
- `probe-plugin.sh` finds another plugin in the Claude config folder: `$CLAUDE_CONFIG_DIR` when it is set, else `~/.claude`. Before, a session with the variable set found no install of another plugin, and the step that needed it gave no result and no error (STORY-281).

## 1.0.10

### Changed
- The plugin finder does not take a plugin from the `.claude/plugins/` folder of the project (STORY-202).

## 1.0.9

### Changed
- The text searches with `grep -n -E` through Bash, because Claude Code gives no Glob or Grep tool there. The macOS `grep` has no `-P`, so the patterns use `[[:blank:]]` for the tab of `links.tsv`. The text tells the model to write each `'` in a search term as `'\''`.

## 1.0.8

### Changed
- The tests and the docs name the job `architecture` of the CI workflow `.github/workflows/ci.yml`. One workflow replaces the workflow file of this plugin. The plugin behavior does not change.

## 1.0.7

### Fixed
- The hook runs its steps only when a Bash command runs `adr.py`. Before, a quoted text that held `(adr.py` (for example a page fact in a `knowledge.py walk` command) started the steps. The hook now removes each quoted span before it looks for the script. The hook also ignores a heredoc body and a `#` comment. The time of the check grows in line with the length of the command. A quoted script path, or a script path in a variable, does not start the hook.

## 1.0.6

### Changed
- The reference corpus is the synthetic corpus in `tests/parity/`. The README names no other repository.
- `scripts/parity.py` is gone. It compared the plugin with the TypeScript tool of one external repository. `tests/test_parity_fixture.py` checks the synthetic corpus on each test run.

## 1.0.5

### Changed
- The marketplace is now `cc-plugins`, in the public repository `ai-advanced-futures/cc-plugins`. The plugin ID is `architecture@cc-plugins`. The homepage and the repository fields point at the public repository, and the install line and the issue link name it. Install the plugins again from the new marketplace.

## 1.0.4

### Changed
- The schema `id` and prefix URLs name the public repository, `cc-plugins`.

## 1.0.3

### Changed
- The skill and command prompts are shorter. `/prompt:revise` measured them,
  and the instruction count went from 200 to 165. The findings went from 43
  to 0.
- Each "never" or "do not" rule that the prompt lint flagged now gives its
  reason in the same sentence.
- Fewer rules are stated in two files. For example, the `groom` and `index`
  commands no longer repeat the rules of their skills.
- The Grep patterns, the output sections, and the receipts are the same.

## 1.0.2

### Fixed
- The brain hook checks the session folder (the `cwd` of the hook input), not
  `CLAUDE_PROJECT_DIR`. A session in a worktree no longer gets a false error
  from the main checkout.
- The brain hook starts only for a Bash command that runs `adr.py`. A command
  that only names the script does nothing. A repository with no ADR graph
  does nothing, and no longer gets a false `K-registry` error.

## 1.0.1

### Changed
- The display name is now lowercase: `architecture`.

## 1.0.0

### Changed
- Moved to ai-advanced-futures/cc-plugins. Renamed from `adr` to
  `architecture`: the commands are now `/architecture:...`.
  They are `/architecture:check`, `/architecture:groom`, `/architecture:index`,
  and `/architecture:migrate`.
- Install the plugin with `claude plugin install architecture@cc-plugins`.
- The data names do not change: `.claude/adr.json`, `docs/adr/`, the graph
  `adr`, and the `<!-- adr:router start/end -->` markers stay.
- A new register region tells the reader to run `/architecture:index`.
  An existing region keeps its own text, so `/adr:index` stays in it.

## 0.5.0

### Changed
- The ADR corpus is an OKF bundle on the brain standard of the `knowledge`
  plugin: the register has frontmatter, the archive index has none,
  `docs/adr/CLAUDE.md` goes, and each ADR gets a `LINKS` block.
- The ADR lifecycle moves from `status` to `lifecycle`. `status` holds the
  OKF value. Run `/adr:migrate` on an existing corpus.
- `/adr:setup` and `scaffolding-adr-corpora` are now `adr:setup`.
  `/adr:new` and `authoring-adrs` are now `adr:learn`.
  `/adr:ask` and `consulting-decisions` are now `adr:ask`.
- `adr:learn` and `adr.py new` write a new ADR with `lifecycle: accepted`
  and `status: stable`. The review of the pull request is the acceptance.
  Pass `--lifecycle proposed` for a decision that a person keeps open.
- The hook reads the corpus folder from `.claude/adr.json` first, and from
  the registry only when `adr.json` has no `dir`.
- `adr_lint.py` uses the standard output contract and takes `--strict`.
  A `<graph>:/` target in `parent_spec` gives no warning.

### Added
- `scripts/adr.py`, the save code. The hook runs it, then the brain check,
  then the general check.

## 0.4.0

`/adr:setup` adds a router block to the repo `CLAUDE.md` on every path.

### Added

- `scripts/claude_md_router.py`: writes one block between `<!-- adr:router start -->` and
  `<!-- adr:router end -->` in `CLAUDE.md`. It replaces a marked block in place, appends when
  there is none, creates the file when it is absent, keeps a block that 0.3.0 wrote without
  markers, and changes no text outside the markers. A file with CRLF line endings keeps them.
- `scaffold.py --router-only`: writes only the router block, from `.claude/adr.json`. Step 7 runs
  this one command. When `<dir>/CLAUDE.md` does not exist (an adopted corpus), the block leaves out
  the line that links to it.
- `/adr:setup` Step 7: after both gates are green, it writes the block for an adopted corpus and
  for a corpus that is already configured. Before, only a fresh or `--refresh` run wrote it. The
  Step 4 confirmation says so and gives one way to decline; the receipt reports `written`,
  `unchanged`, `skipped (declined)`, `skipped (gate red)`, or `FAILED exit <n>`.

### Changed

- `scaffold.py` writes the root block between the same markers. The block text is the same as
  in 0.3.0. A broken marker pair in `CLAUDE.md` stops a fresh or `--refresh` run before it writes
  any file. `/adr:new`, `/adr:ask`, `/adr:index`, `/adr:check`, `/adr:groom`, and `/adr:migrate`
  are unchanged.

## 0.3.0

Graph navigation for the corpus, a generated schema, and one new front matter key.
Run `/adr:index --nav` one time to turn navigation on. A corpus that does not run it
behaves as it did in 0.2.0.

### Added

- `description`: one optional line of 30 words or fewer, below `title`. Write it in the
  words of the task. `/adr:new --description` writes it, and the authoring and amending
  skills ask for it. `adr_new.py --description` stops with exit 2 when the active schema
  does not have the property.
- `/adr:index --nav` writes 3 generated files: `<dir>/index.md`,
  `<dir>/<archive_dir>/index.md` and `<dir>/links.tsv`. A plain `/adr:index` then
  keeps them current. Delete the 3 files to stop navigation.
- `index.md` gives one line for each live ADR, grouped by area and by status, with the
  area list, the successor text, and the `description` or a text that the generator
  derives from the `## Decision` section and marks `(derived)`. The archive `index.md`
  gives one line for each archived ADR, with its successor text.
- `links.tsv` gives one row for each stored edge, with the resolved target, the target
  state, the target status, the two area columns and the `note` list. `/adr:ask` walks
  the graph from this file.
- `adr_index.py` reads a generated `index.md` as a generated file, not as an ADR. An
  `index.md` that the owner wrote has no `okf_version` key, so it stays an ADR.
- `adr_index.py` stops with exit 2 when an `index.md` is not a generated file, when the
  vendored scripts are older than the plugin, when an area slug is a reserved word, or
  when a file name holds a comma or a semicolon. It stops with exit 1 on a
  `superseded_by` cycle.
- `consulting-decisions` reads `index.md` first when it exists, walks one hop of the
  graph with 2 Grep patterns on `links.tsv`, follows a supersede chain to its end, and
  opens an ADR by section. It reads the register first only when no index exists.
  `resources/graph-walk.md` holds the `partial` rule, the `now=` rule and the
  set-question procedure.
- The answer names how it reached each record, gives each chain end, and states the
  status of each cited ADR. It never gives a proposed ADR as a decision in force.
- 8 lint rules: `description-length`, `description-repeats-title`,
  `description-missing`, `index-drift`, `links-drift`, `graph-cycle`,
  `target-missing` and `yaml-shape`. 6 of them run only when navigation is on.
  `description-missing` asks for a `description` on each ADR that the `--changed` list
  names. `yaml-shape` reports a list item that has the form of a mapping, and a flow
  list that holds a quote mark; the parser reads the two forms wrongly.
- The LinkML schema pipeline: `schema/adr.yaml` is the source, `scripts/gen-schema.sh`
  and `scripts/flatten_schema.py` generate `templates/verbatim/schemas/adr.schema.json`,
  and `requirements-dev.txt` pins `linkml==1.11.1`. Run `scripts/gen-schema.sh` after
  you change the source, and commit both outputs. LinkML is a build and test
  dependency; every vendored runtime script keeps to the standard library.
- `schema/adr.slots.json`, the slot vocabulary. A test keeps `KEY_ORDER`, `STATUSES`,
  `MODEL_STATUSES`, `LIST_KEYS`, `GRAPH_KEYS`, `RELATIONSHIP_KEYS`, `OBJECT_KEYS` and
  the new `RELATIONS` constant in agreement with it.
- `/adr:migrate --descriptions` drafts the missing `description` values. It prints the
  plan, and `--apply` writes one line marked `# draft` in each ADR.
- `scripts/measure_navigation.py`, a read-only measurement. It asks 10 deterministic
  questions on the `tests/nav` fixture and prints one Markdown table of byte counts.
- `.github/workflows/adr.yml` runs both pytest suites and the schema tests with
  `ADR_REQUIRE_LINKML=1`.
- Tests for each of the three `--changed` input forms: a path with the corpus prefix, a
  bare file name, and a file outside the corpus that has the file name of an ADR. The
  third form reports the ADR. This is a known limit: `--changed` compares file names
  only.
- The OKF profile record: the generated corpus passes the OKF checker when the
  register, the corpus rules file and the archive index are out. The 2 files that stay
  are recorded breaks.

### Changed

- `adr_index.py --check` also compares the 3 generated files with the generator output
  when navigation is on. It reports `navigation files up to date`.
- Greenfield setup and migrate setup run the generator, so the first lint reports no
  drift. The register seed is now the generator output.
- The shipped schema is generated. It gains `description`, and it loses the date-only
  patterns, `minLength` and `format`. A code check keeps the `evidence` finding.
- A schema with a keyword outside the supported subset stops the lint with exit 2 and
  the message `schema-unsupported: <keyword> at <path>`.
- `/adr:index` and `indexing-adrs` take `[--nav] [config path]`. `--nav` writes the
  navigation files one time, and a plain `/adr:index` keeps them current.
- The corpus rules say that `index.md`, `links.tsv` and the archive `index.md` are
  generated, and they ask for a `description` on each new ADR.
- The README gives the navigation surface, the schema pipeline and the measurement.

### Fixed

- A reciprocal pair between two sequential ADRs no longer reports `schema-type`: the
  5 relation keys lost their date-only pattern (DEF-1).
- The register round trip keeps a row whose status cell reads `unknown` (DEF-2). Before
  this release the row grew by one more cell on each `/adr:index` run, and the stale
  report never cleared.
- `adr_index.py --write` prints each dropped row and each unparsed row before the
  receipt line, and a `rows removed:` count, so a lost row is visible (DEF-3). The
  receipt line and the exit code do not change.
- The PyYAML sentence of the README says that the vendored scripts never import PyYAML.
  The old words said that PyYAML is optional, and no vendored script read it (DEF-5).
- The frontmatter writer keeps an unknown scalar key and an unknown list key. It writes
  them after the known keys, in source order. Before this release it dropped them. Only
  `id` is still dropped, because the file name is the identity.

## 0.2.0

- Ports the deterministic ADR graph and register contract of a reference corpus, including partial
  supersession, amendment reciprocity, case-exact reference resolution, exclusions, and
  content-detected status cells.
- Expands the adopter schema and preserves existing frontmatter text and inline comments.
- Carries an existing register's own warning blockquote through verbatim, so adopting a corpus
  never rewrites the line naming the command that regenerates its register.
- Runs skills from `${CLAUDE_PLUGIN_ROOT}` and vendors only an explicitly requested
  deterministic gate.
- Adds the synthetic parity corpus and a release check against a reference checkout.

## 0.1.0

- Deterministic spine: `adr_lib.py` (read-tolerant frontmatter and legacy bold-key parser,
  write-strict frontmatter writer, filename-derived identity, config plus Discovery), `adr_new.py`
  (sequential/date ID allocation, collision refusal), `adr_index.py` (register generation grouped
  by area, hand-authored-summary preservation across regeneration, `--write`/`--check`), and
  `adr_lint.py` (required fields, status enum, date parse, duplicate identity, cross-reference
  resolution, supersede pairing, register staleness, scoped `--changed proposed` check).
- `/adr:setup` and the `scaffolding-adr-corpora` skill: detect or create a corpus, offer
  greenfield/adopt/migrate, write the corpus, `.claude/adr.json`, the vendored tooling, and both
  CLAUDE.md rule blocks. Ends only when the register and lint gates are green.
- `plugins/adr/scripts/scaffold.py`, the deterministic write step behind setup, plus `--refresh`
  and `--adopt` modes.
- `plugins/adr/templates/`: both CLAUDE.md blocks, the ADR template bound to `adr_new.py`'s writer,
  and the register seed bound to `adr_index.py`'s markers.
- `/adr:new` and the `authoring-adrs` skill: writes one ADR with `status: proposed` for a decision
  that is expensive to undo, then keeps working -- it never stops to ask. Carries the bar's
  IN/OUT examples and the distillation standard (`skills/authoring-adrs/distillation.md`) with its
  four append tells.
- `/adr:ask` and the `consulting-decisions` skill: read-only recall (`Read, Grep, Glob` only) that
  reads the register first, cites `path:line`, and states plainly what the corpus does not cover.
- `amending-adrs`: rewrites a changed ADR in place, deprecates, or supersedes with both back-links
  set on a supersede, never a one-sided link.
- `/adr:index` and the `indexing-adrs` skill: regenerates the register, reports dropped and
  unparsed rows from the receipt, and never reports success on a red lint.
- `adr_migrate.py` and `/adr:migrate`: folds legacy bold-key headers into frontmatter
  (`--frontmatter`, the default), leaving every filename untouched, or additionally normalises
  `ADR-002-slug.md` to `0002-slug.md` (`--rename`) and carries the register's hand-authored
  summary to the new key. A supersede reference it cannot resolve to a real file is left for the
  lint to report, never guessed. Stages every change for review; commits nothing. Vendored through
  `scaffold.py`, and wired into `scaffolding-adr-corpora`'s migrate path (adopt, then convert).
- `reviewing-adr-adherence` and `/adr:check`: the gate's model tier. Reads the diff between the
  current branch and its default branch, reports whether it contradicts an accepted ADR or ships a
  hard-to-reverse change with no ADR, and always exits 0 -- findings are advisory, and the
  deterministic tier is what the gate blocks on.
- `templates/gate/adr-gate.yml`: an optional two-tier GitHub Actions gate, offered at `/adr:setup`
  and written by `scaffold.py` only when asked for. The deterministic job (`adr_lint.py`,
  `adr_index.py --check`) runs with no install step and no key, scoping the "still `proposed`"
  check to the pull request's own changed files. The model job runs `claude -p "/adr:check"` only
  when `secrets.ANTHROPIC_API_KEY` is present, and never fails the check on its own.
- `grooming-adrs` and `/adr:groom`: merges overlapping ADRs, retires what reality outgrew,
  compresses prose in place to the distillation standard, and archives the dead into
  `{{DIR}}/archive/`, setting `archive_dir` and repairing every inbound link -- including the
  register's own keys -- before the next regeneration. Always proposes a plan and shows a diff
  first; never rewrites silently.
- Registered in the marketplace.
