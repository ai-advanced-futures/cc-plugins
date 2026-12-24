# Changelog

## 0.4.34

- Plugin scripts start in the plugin folder and work in the project folder.
  
  - A script stops with an error when it starts in the plugin folder and the shell gives no `PWD`.

## 0.4.33

- New option `--no-check` of `resolve-merge`: the command settles the conflicts and runs regen, but it does not run the brain check. It exits 0 when no conflict stays open. Use it where the other graphs of the project are not present, for example in a script that makes a merge again. Without the option, nothing changes.

## 0.4.32

- Setup writes its block only into the real `CLAUDE.md` of the project, or into the `AGENTS.md` or other `CLAUDE.md` of the project that `CLAUDE.md` links to. For each other link, setup stops this step and names the file. Put the real file in its place and run setup again.

## 0.4.31

- Plugin scripts start in the plugin folder and work in the project folder.
  A script stops with an error when it starts in the plugin folder and the shell gives no `PWD`.

## 0.4.30

- New command `resolve-merge`: after a merge in git that stopped on a conflict, it settles the conflicts of the bundle that need no person, then it runs regen and the check. Run it before you edit or add a conflicted file, because it reads the 3 versions of the file from the index of git and writes the file again. Regen writes the generated text again, and a list in the frontmatter (`decisions`, `open_rows`) gets a 3-way merge: a row that 1 side added comes, and a row that 1 side removed goes. A conflict that needs a person stays open, and the command exits 1: settle the file by hand, run `git add` on it, then run the command again. The command works in a merge, a rebase, a cherry-pick and a revert. The README lists the conflicts that stay open, the exit codes and the limits.
  
  A decision row key can now hold the number of its change: `<slug>-<change>-<n>`, for example `contracts-1238-1`, so 2 parallel branches never write the same key. The old form `<slug>-<n>` stays valid. The `learn` skill writes new keys in the new form. An older plugin version refuses a key of the new form, so update the plugin on each machine before you write one.
  
  `check` names a page with a date, a number or a nested value that does not load as an E1 error. Before, `check` stopped with a traceback.

## 0.4.29

- The graph commands write only inside the bundle. Each file and folder of a bundle must be the real file or folder: a write command stops and names the first one that is not, with the count, so put the real one in its place. When the bundle folder is the project root, this holds for the full project: put the real file or folder in place, or move the bundle to a folder below the root.

## 0.4.28

- The check of the graph no longer needs `bash` or `python3` on `PATH` to find the knowledge plugin. Before, with no `bash`, the hook stopped with a traceback on each change of a page. It uses `scripts/plugin_finder.py` in place of `probe-plugin.sh` (PLAN-STORY-937). When it finds no plugin, the message names each place that it read and why that place gave no plugin. When it cannot read a place, the message says that the search is not complete, not that the plugin is not installed.

## 0.4.27

- Security: the system-design hook no longer runs a program of your project. Before, a `.venv` in the session folder or in a parent folder could select the Python that `uv` starts for the hook. The hook now starts `uv` in the folder of the plugin (PLAN-SECURITY-78).
  
  - The hook now checks a page on Windows when Claude Code gives the path as `C:\...`, and when `PATH` has no `jq` and no `python3` that works. Before, the hook said nothing in these cases (PLAN-STORY-937).
  - The hook finds the knowledge plugin with the new script `scripts/plugin_finder.py`, which needs no `bash` and no `python3` on `PATH`. When the plugin is not installed, the SKIP line names each place that the hook read. When a place cannot be read, the line says that the search is not complete.

## 0.4.26

- When no person can answer, `system-design:learn` asks no question about a GitHub issue and opens no issue. When the run wrote a Report entry, the skill ends its last message with the title and the full body of the issue, so that the caller can give them to a person. The 2 questions for a person do not change.

## 0.4.25

- Add the skill `/system-design:derive <specs folder>`. It reads a folder of old specs, newest first, and has an adversarial judge test each design fact against the code of today and the bar of the plugin. It saves the facts that pass through `system-design:learn`, and writes a ledger with the place of each spec and a loss check of that ledger. The skill gives its workflow script 6 batches or less in 1 call, with 2 agents for each batch.

## 0.4.24

- Fix the PostToolUse hook on a machine where `uv` is not on the `PATH` of the session. The hook now also finds `uv` in its usual install folders, and uses `python3` only when it is 3.11 or newer and has `pyyaml` and `jsonschema`. Before, a system `python3` with no `pyyaml` gave a Python error after each edit of a page.
- When the hook finds no `uv` and no such `python3`, it runs no step, gives 1 line that tells you to install `uv`, and exits 0. `BRAIN_UV_PATHS` (folders with `:` between them) replaces the default folders.
- On a `python3` older than 3.11 that has `pyyaml` and `jsonschema`, and with no `uv`, the hook ran before and now stops with 1 setup line. Install `uv`, or a `python3` 3.11 or later with the 2 packages.

## 0.4.23

Security: the skill that opens a public issue in `ai-advanced-futures/cc-plugins` says that only the person in the session gives the 2 yes answers. A `gh` login, a GitHub App or another session is not that person (STORY-309).

## 0.4.22

### Fixed

- The hook runs its inline Python with a safe path, so a file such as `json.py` in the project folder is not loaded. What you change: nothing (PLAN-STORY-1017).

## 0.4.21

### Changed

- `system_design.py resolve`, `regen --check`, `set`, `link`, `unlink`, `remove`, `new` and `body` stop with exit 1 and 1 `ERROR:` line at a page whose frontmatter does not parse, a page file that they cannot read, or a folder that they cannot list. Before, they answered or wrote from the rest of the graph, or stopped with a traceback. `regen` stops at a folder or a file that it cannot read. To continue, run `system_design.py check`, then fix each page or folder that it names.
- `check` names a folder that it cannot list and a page file that it cannot read as E1, with no traceback.
- `system-design:ask` runs `regen --check` first. It stops at such a page or folder, or at stale generated files, and gives no answer.

## 0.4.20

### Changed

- `system-design:learn` grants only `git rev-parse --show-toplevel`, `system_design.py` (both path forms) and `gh issue create --repo ai-advanced-futures/cc-plugins *`. It no longer grants `uv run *`, `git rev-parse *` or `test *`. A step that ran another command now gets a permission prompt (STORY-299).
- The skill now says to run each command alone: a command joined with `;`, `&&`, `||` or `|`, or with `$(...)`, backticks or a redirect, no longer fits a grant, so Claude Code asks before it runs.
- The issue step sends the accepted body on standard input (`gh issue create --repo ai-advanced-futures/cc-plugins --body-file - <<'CC_PLUGINS_ISSUE_BODY_END'`), and the only gh grant is `gh issue create --repo ai-advanced-futures/cc-plugins *`.

## 0.4.19

### Changed

- A `decisions` row with no ADR accepts the source `decision-judge:<D-id>, <date>`, for example `decision-judge:D-7032, 2026-11-13`, as `docs/adlc.md` section 4 gives it. The schema, the E16 rule and the learn skill name the 3 forms (STORY-477).

## 0.4.18

### Added

- `system_design.py body KEY --file PATH [--append | --section H | --replace --old-file P]` writes the text of a page above its generated blocks, so a text change needs no direct edit (STORY-22).
  In each mode, body refuses a text with a level-1 heading (exit 2), so a page never gets a second H1.

### Changed

- `system_design.py set` also changes the H1 and the first paragraph when they repeat the old `title` or `description`. When they do not, `set` changes only the frontmatter and prints a NOTE.

## 0.4.17

### Changed

- The hook no longer runs after a Bash command. A save-script run regenerates the graph itself. A page that a shell command changes (for example `sed`), or that a save-script run changes, gets no hook check. CI and the learn skill check it. The matcher of the hook is `Write|Edit` (ADR-0028, PLAN-STORY-810). Update system-design, then reload each session.

## 0.4.16

### Changed

- Each system-design log entry is 1 file `log/<YYYY-MM-DD>/<HHMMSS>-<4 hex>.md` in the bundle, so 2 open PRs that write to the bundle do not conflict in `log.md`. `log.md` keeps its older entries and gets no new line. `system_design.py log` with no operation lists the entries of `log/` and of `log.md`, newest first, with `--since` and `--limit` (PLAN-STORY-926).
- Update knowledge to 2.2.29 or newer before system-design, then reload each session. An older knowledge plugin gives errors on a bundle with a `log/` folder.

## 0.4.15

### Fixed

- The plugin finds the knowledge plugin that this project installed, before the newest folder of the plugin cache. Before, it took the newest cache folder (PLAN-STORY-832).

## 0.4.14

### Fixed

- The `ask` skill allows only its own read commands: `git rev-parse --show-toplevel`, and no `Bash(uv run *)`. It finds linked pages with `grep -F` on `links.tsv`, and writes the git root in single quotes (STORY-152, D-10579).

## 0.4.13

### Fixed

- The hook command puts the plugin root path in double quotes. Before, the hook failed when the path of the plugin folder held a space (PLAN-STORY-828).

## 0.4.12

### Changed

- The brain hook shows each `ERROR`, `WARN` and `SKIP` line of a changed page, and 1 count line for each rule and level of the other pages (`<rule> errors|warnings|SKIP lines on pages that did not change: <N>.`). An error on a page that did not change no longer stops the command. A line that names no page shows 1 time in a session. Both checks run each time. After a Bash command, the changed pages are the bundle files newer than `<git dir>/<save script>-hook-stamp`, and a command that changed no bundle file runs no step. (STORY-18)

## 0.4.11

### Fixed

- The skills learn and setup write each save-code command in full in each `Bash` call, so each command runs in zsh and in bash, and the brain hook now runs after each write of the skill (STORY-108).
## 0.4.5

### Fixed

- `regen --check` reads a page with CRLF line endings the same as LF, so a CRLF checkout no longer shows each page as stale. Each write of the save code (pages, generated files, `log.md` and the JSON files under `.claude/`) gives LF line endings on each platform (PLAN-STORY-907).

## 0.4.3

### Fixed

- Use `AskUserQuestion` for each discovery question and confirmation, including migration and final acceptance. Interactive learn approvals use the same tool.

## 0.4.2

- Each command hook has a switch, `CC_PLUGINS_SYSTEM_DESIGN_BRAIN_HOOK_ENABLED`: set it to `0` in the `env` of the project settings to turn the hook off. The README lists the switches.

## 0.4.1

- K-fresh of the knowledge check now runs the copy of a brain plugin that is installed for the project (an install of local or project scope, then of user scope, from `installed_plugins.json`), not the newest folder of the plugin cache. With no install for the project, K-fresh gives `SKIP: K-fresh (no installed <plugin> for this project)`. `scripts/probe-plugin.sh` gets the options `--project <dir>` and `--no-cache`; a call with no option finds a plugin as before (PLAN-STORY-800).

## 0.4.0

- Move the design interview to `/system-design:explore [area]`. Explore reads
  the design map and asks one choice at a time in blocking order.
- Change `/system-design:learn` to save supplied findings without an
  interview. Explore sends all design saves to Learn, which writes pages
  through `system_design.py` and sends ADR writes to `architecture:learn`.
- Remove the direct page edit of Learn. When `system_design.py` cannot make
  a change, Learn leaves the finding unsaved and names it in a Report entry.
  Before, Learn edited the page by hand.
- Move the legacy migration offer to Explore. Learn saves the migration
  only from an explicit request.
- Route design choices to Explore and supplied findings to Learn in the
  setup offer, Ask, and the router template. Run setup again to update an
  existing repository's router block.

## 0.3.0

- Use `knowledge:ask` as the normal evidence reader before domain page reads. Requires knowledge 2.0.0 or later; the manifest dependency remains `knowledge` because it has no version floor field. The shared reader takes a question only and searches local registered graphs. No plugin-specific ponder is added.
- Keep exact component, interface, scenario, deployment, and ADR lifecycle checks.
- Known single read queries leave the brain hook without regeneration; write commands retain regeneration and both checks.
- Live checks and speed or cost measurements remain separate; offline tests do not establish a performance gain.

## 0.2.12

### Changed
- The issue offer of `system-design:learn` shows the full issue body, asks a second question that says that `ai-advanced-futures/cc-plugins` is public, and opens the issue only after a yes to the second question (STORY-286). Before, it opened the issue after the first yes, which was to the offer and not to the text. The text says that the file holds only the body that the person accepted.

## 0.2.11

### Fixed
- `set` and `new --set` keep a date or a time as the text that you give, at each depth of a list or a map. Before, a value such as `2026-11-09T19:00:00Z` became a date object, and the save refused the page. The same for `link --with` (STORY-276).

## 0.2.10

### Changed
- `probe-plugin.sh` finds another plugin in the Claude config folder: `$CLAUDE_CONFIG_DIR` when it is set, else `~/.claude`. Before, a session with the variable set found no install of another plugin, and the step that needed it gave no result and no error (STORY-281).

## 0.2.9

### Changed
- The plugin finder does not take a plugin from the `.claude/plugins/` folder of the project (STORY-202).

## 0.2.8

### Changed
- The description of the `Component` class in the schema uses the word "persistent" in place of a word that a private-name check matched. The schema files `system-design.yaml` and `system-design.schema.json` change by this one word. The plugin behavior does not change.

## 0.2.7

### Changed
- The tests and the docs name the job `system-design` of the CI workflow `.github/workflows/ci.yml`. One workflow replaces the workflow file of this plugin. The plugin behavior does not change.

## 0.2.6

### Fixed
- The hook runs its steps only when a Bash command runs `system_design.py`. Before, a quoted text that held `(system_design.py` (for example a page fact in a `knowledge.py walk` command) started the steps. The hook now removes each quoted span before it looks for the script. The hook also ignores a heredoc body and a `#` comment. The time of the check grows in line with the length of the command. A quoted script path, or a script path in a variable, does not start the hook.

## 0.2.5

### Changed
- The marketplace is now `cc-plugins`, in the public repository `ai-advanced-futures/cc-plugins`. The plugin ID is `system-design@cc-plugins`. The homepage and the repository fields point at the public repository, and the install lines and the issue link name it. Install the plugins again from the new marketplace.

## 0.2.4

### Changed
- The schema `id` and prefix URLs name the public repository, `cc-plugins`.

## 0.2.3

### Changed
- Four prohibitions now give their reasons (`/prompt:revise`, rule P7): one
  in each skill and one in the CLAUDE.md router block. The steps and the
  output formats do not change.
- A repository gets the new router block text only when the
  `system-design:setup` skill runs again.

## 0.2.2

### Fixed
- The brain hook checks the session folder (the `cwd` of the hook input), not
  `CLAUDE_PROJECT_DIR`. A session in a worktree no longer gets a false error
  from the main checkout.
- The brain hook starts only for a Bash command that runs `system_design.py`.
  A command that only names the script does nothing. A repository with no
  system-design graph does nothing.

## 0.2.1

### Changed
- The display name is now lowercase: `system-design`.

## 0.2.0

### Changed
- Moved to ai-advanced-futures/cc-plugins.

## 0.1.0

### Added
- The system-design brain on the brain standard of the `knowledge` plugin.
  It replaces `/prd:system-design` and its one file.
- Twelve page types: System, Area, Component, Interface, DataEntity,
  QualityScenario, Convention, TechnicalRisk, Deferred, Assumption,
  DeploymentNode, and GlossaryTerm.
- `system_design.py`: init, upgrade, migrate-file, new, set, link, unlink,
  remove, resolve, regen, check, and log.
- `system-design:setup`, `system-design:learn`, and `system-design:ask`.
  `system-design:learn` writes each ADR with `lifecycle: accepted`.
- The hook that runs regen, the brain check, and the general check.
