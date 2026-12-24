# Changelog

## 2.0.31

Plugin scripts start in the plugin folder and work in the project folder.

- A script stops with an error when it starts in the plugin folder and the shell gives no `PWD`.

## 2.0.30

Setup writes its block only into the real `CLAUDE.md` of the project, or into the `AGENTS.md` or other `CLAUDE.md` of the project that `CLAUDE.md` links to. For each other link, setup stops this step and names the file. Put the real file in its place and run setup again.

## 2.0.29

Plugin scripts start in the plugin folder and work in the project folder.
A script stops with an error when it starts in the plugin folder and the shell gives no `PWD`.

## 2.0.28

The graph commands write only inside the bundle. Each file and folder of a bundle must be the real file or folder: a write command stops and names the first one that is not, with the count, so put the real one in its place.

## 2.0.27

Security: the business-domain hook no longer runs a program of your project. Before, a `.venv` in the session folder or in a parent folder could select the Python that `uv` starts for the hook. The hook now starts `uv` in the folder of the plugin (PLAN-SECURITY-78).

- The hook now checks a page on Windows when Claude Code gives the path as `C:\...`, and when `PATH` has no `jq` and no `python3` that works. Before, the hook said nothing in these cases (PLAN-STORY-937).
- The hook finds the knowledge plugin with the new script `scripts/plugin_finder.py`, which needs no `bash` and no `python3` on `PATH`. When the plugin is not installed, the SKIP line names each place that the hook read. When a place cannot be read, the line says that the search is not complete.

## 2.0.26

When no person can answer, `business-domain:learn` asks no question about a GitHub issue and opens no issue. When the run wrote a Report entry, the skill ends its last message with the title and the full body of the issue, so that the caller can give them to a person. The 2 questions for a person do not change.

## 2.0.25

Security: the skill that opens a public issue in `ai-advanced-futures/cc-plugins` says that only the person in the session gives the 2 yes answers. A `gh` login, a GitHub App or another session is not that person (STORY-309).

`ddd.py link <ID> sources /sources/<SOURCE-ID>.md` writes a full source entry, `id` and `resource`, from the Source page. Before, it wrote the path, and the page failed the schema. `ddd.py unlink <ID> sources /sources/<SOURCE-ID>.md` removes the entry of that Source page, and also a bare path that an older `link` wrote (STORY-30).

## 2.0.24

### Fixed

- The hook runs its inline Python with a safe path, so a file such as `json.py` in the project folder is not loaded. What you change: nothing (PLAN-STORY-1017).

## 2.0.23

### Fixed

- The hook finds `uv` outside `PATH`, or a `python3` 3.11 or newer with `pyyaml` and `jsonschema`. When it finds neither, it gives 1 setup line and does not block the tool call (STORY-35).
- The hook looks for `uv` in `$XDG_BIN_HOME`, `$XDG_DATA_HOME/../bin`, `~/.local/bin`, `$CARGO_HOME/bin` (or `~/.cargo/bin`), `/opt/homebrew/bin` and `/usr/local/bin`. `BRAIN_UV_PATHS` replaces this list.
- What you change: nothing. If the setup line shows, install `uv` or put its folder on `PATH`.

## 2.0.22

### Changed

- `business-domain:learn` grants only `git rev-parse --show-toplevel`, `ddd.py` (both path forms) and `gh issue create --repo ai-advanced-futures/cc-plugins *`. It no longer grants `uv run *` or `git *`. A step that ran another command now gets a permission prompt (STORY-299).
- The skill now says to run each command alone: a command joined with `;`, `&&`, `||` or `|`, or with `$(...)`, backticks or a redirect, no longer fits a grant, so Claude Code asks before it runs.
- The issue step sends the accepted body on standard input (`gh issue create --repo ai-advanced-futures/cc-plugins --body-file - <<'CC_PLUGINS_ISSUE_BODY_END'`), and the only gh grant is `gh issue create --repo ai-advanced-futures/cc-plugins *`.

## 2.0.21

### Changed

- The hook no longer runs after a Bash command. A save-script run regenerates the graph itself. A page that a shell command changes (for example `sed`), or that a save-script run changes, gets no hook check. CI and the learn skill check it. The matcher of the hook is `Write|Edit` (ADR-0028, PLAN-STORY-810). The Bash stamp `<git dir>/ddd-hook-stamp` and the stale-navigation stop are removed. Update business-domain, then reload each session.

## 2.0.20

### Changed

- Each log entry is 1 file in `log/<YYYY-MM-DD>/<HHMMSS>-<4 hex>.md`, so 2 open PRs that write to the bundle do not conflict in the log. `log.md` holds the older entries, and no code adds a line to it (PLAN-STORY-924).
- `ddd.py log` with no operation prints the entries of `log/` and of `log.md`, newest first, with `--since` and `--limit`.

### Upgrade

- Update knowledge to 2.2.29 or newer before business-domain, then reload each session. An older knowledge plugin gives errors on a bundle with a `log/` folder.

## 2.0.19

### Fixed

- The plugin finds the knowledge plugin that this project installed, before the newest folder of the plugin cache. Before, it took the newest cache folder (PLAN-STORY-832).

## 2.0.18

### Fixed

- The hook command puts the plugin root path in double quotes. Before, the hook failed when the path of the plugin folder held a space (PLAN-STORY-828).

## 2.0.17

### Added

- `ddd.py body <ID> --file <path> [--append | --section <heading>]` writes the text of a page above the `LINKS` block, so a new section or a changed section needs no direct edit (STORY-29).

### Changed

- `ddd.py set <ID> description=...` also changes the paragraph under the heading that repeats the old description. When no paragraph repeats it, `set` changes only the frontmatter and prints a NOTE.

## 2.0.15

### Changed

- `ddd.py resolve`, `regen --check`, `set`, `link`, `unlink`, `remove`, `merge` and `new` stop with exit 1 and 1 `ERROR:` line at a page whose frontmatter does not parse, a page file that they cannot read, or a folder that they cannot list (STORY-231). Before, they answered or wrote from the rest of the graph. `regen` stops at a folder or a file that it cannot read. To continue, run `ddd.py check`, then fix each page or folder that it names.
- A page file that cannot be read gives exit 1, not exit 2. `check` names it, and a folder that it cannot list, as E1, with no traceback.
- `business-domain:ask` stops at such a page or folder and does not offer `regen`.

## 2.0.13

### Fixed

- `regen --check` reads a page with CRLF line endings the same as LF, so a CRLF checkout no longer shows each page as stale. Each write of the save code (pages, generated files, `log.md`, `manifest.md` and the JSON files under `.claude/`) gives LF line endings on each platform (PLAN-STORY-906).

## 2.0.12

### Changed

- The hook shows each `ERROR`, `WARN` and `SKIP` line of a changed page, and 1 count line for each rule and level of the other pages (`<rule> errors|warnings|SKIP lines on pages that did not change: <N>.`). An error on a page that did not change no longer stops the command. A line that names no page shows 1 time in a session. Both checks run each time. After a Bash command, the changed pages are the bundle files newer than `<git dir>/ddd-hook-stamp`, and a command that changed no bundle file runs no step. (STORY-19)

## 2.0.11

### Fixed

- The skill learn writes each save-code command in full in each `Bash` call, so it runs in zsh and in bash, and the brain hook now runs after each write of the skill (STORY-108).

## 2.0.6

### Fixed

- `ddd.py upgrade` and `ddd.py init` keep each key of the manifest that they do not write, for example a hand-set `cite_folders` or `size_limit`. Before, they removed it, and `K-cite` stopped for the domain graph with no message.

## 2.0.4

### Fixed

- Use `AskUserQuestion` for interactive save questions and public-issue approvals.

## 2.0.3

- Each command hook has a switch, `CC_PLUGINS_BUSINESS_DOMAIN_REGEN_HOOK_ENABLED`: set it to `0` in the `env` of the project settings to turn the hook off. The README lists the switches.

## 2.0.2

- K-fresh of the knowledge check now runs the copy of a brain plugin that is installed for the project (an install of local or project scope, then of user scope, from `installed_plugins.json`), not the newest folder of the plugin cache. With no install for the project, K-fresh gives `SKIP: K-fresh (no installed <plugin> for this project)`. `scripts/probe-plugin.sh` gets the options `--project <dir>` and `--no-cache`; a call with no option finds a plugin as before (PLAN-STORY-800).

## 2.0.1

- The hook finds the root of a Bash command from the `cwd` of the hook input, and uses `CLAUDE_PROJECT_DIR` only when the input has no `cwd`. In a worktree session, the hook now checks the ddd bundle of the worktree.
- In a worktree session, the hook now exits 2 when the graph of the worktree has an error, where it checked the main checkout before. Correct the page in the worktree, then run the command again.

## 2.0.0

- Use `knowledge:ask` as the normal evidence reader before domain page reads. Requires knowledge 2.0.0 or later; the manifest dependency remains `knowledge` because it has no version floor field. The shared reader takes a question only and searches local registered graphs. No plugin-specific ponder is added.
- Breaking change: ask stops on stale generated files instead of writing repairs. Run regen and check as a separate approved repair, then repeat the lookup. Keep bundle-only answers, aliases, replacements, and exact typed edges.
- The Bash hook runs checks only, even for compound or unrecognized commands. Stale generated files stop with a repair command that requires separate approval. Known single reads skip extra hook work. Navigation-changing CLI operations regenerate their own output; direct Write/Edit events retain automatic regeneration. Successful writes retain the brain and general checks.
- Live checks and speed or cost measurements remain separate; offline tests do not establish a performance gain.

## 1.0.10

### Changed
- The issue offer of `business-domain:learn` shows the full issue body, asks a second question that says that `ai-advanced-futures/cc-plugins` is public, and opens the issue only after a yes to the second question (STORY-286). Before, it opened the issue after the first yes, which was to the offer and not to the text.

## 1.0.9

### Fixed
- `set` and `new --set` keep a date or a time as the text that you give, at each depth of a list or a map. Before, a value such as `2026-11-09T19:00:00Z` became a date object, and the save refused the page. `new --set` wrote such a time as `2026-11-09 19:00:00+00:00` (STORY-276).

## 1.0.8

### Changed
- `probe-plugin.sh` finds another plugin in the Claude config folder: `$CLAUDE_CONFIG_DIR` when it is set, else `~/.claude`. Before, a session with the variable set found no install of another plugin, and the step that needed it gave no result and no error (STORY-281).

## 1.0.7

### Changed
- The plugin finder does not take a plugin from the `.claude/plugins/` folder of the project (STORY-202).

## 1.0.6

### Changed
- The text lists files with `find` and searches with `grep` through Bash, because Claude Code gives no Glob or Grep tool there.

## 1.0.5

### Changed
- The tests and the docs name the job `business-domain` of the CI workflow `.github/workflows/ci.yml`. One workflow replaces the workflow file of this plugin. The plugin behavior does not change.

## 1.0.4

### Fixed
- The hook runs its steps only when a Bash command runs `ddd.py`. Before, any command that held the file name, even in a quoted text, started the steps. The hook now looks for the script in command position, and it removes each quoted span first. The hook also ignores a heredoc body and a `#` comment. The time of the check grows in line with the length of the command. A quoted script path, or a script path in a variable, does not start the hook.

## 1.0.3

### Changed
- The marketplace is now `cc-plugins`, in the public repository `ai-advanced-futures/cc-plugins`. The plugin ID is `business-domain@cc-plugins`. The homepage and the repository fields point at the public repository, and the install line and the issue link name it. Install the plugins again from the new marketplace.

## 1.0.2

### Changed
- The schema `id` and prefix URLs name the public repository, `cc-plugins`.
- The NOTICE file names no private repository.

## 1.0.1

### Changed
- `/prompt:revise` revised the skill prompts. `learn` has one instruction
  fewer. `learn` and `setup` give a reason next to each prohibition. `ask` names
  the commands of Step 2 that it can run with Bash.

## 1.0.0

### Changed
- Moved to ai-advanced-futures/cc-plugins. Renamed from `ddd` to
  `business-domain`: the commands are now `/business-domain:...`.

## 0.2.0

### Added
- The bundle is on the brain standard of the `knowledge` plugin: a manifest,
  the registry entry `ddd`, the base schema, and the output contract.
- `ddd:learn`, and the subcommands `set`, `link`, `unlink`, `remove`, and
  `upgrade`. `ddd:setup` runs `upgrade` on an existing bundle.
- The hook runs the general check after the brain check, and also after a
  Bash command that runs `ddd.py`.

### Changed
- The page-size rule W7 moved to the general check (`K-size`).
- `ddd.py remove` on a bundle with no manifest writes the full manifest, so
  the general check finds no missing field.
- `ddd:ask` hands over to `knowledge:ask` after its shortcuts.

## 0.1.0

### Added

- The domain model as one OKF v0.2 bundle at `docs/domain/`, named by `.claude/ddd.json`.
  Seven page types, one directory for each: Context, Relationship, Term, Aggregate, Event,
  Question, and Source. Each page has a permanent `<PREFIX>-<NN>` ID.
- `schema/domain.yaml`: the LinkML source of the types, the fields, the closed lists, and the
  edge rules. `scripts/gen-schema.sh` writes `schema/domain.schema.json` and
  `schema/domain.slots.json` from it.
- `scripts/ddd.py`: `init`, `new`, `regen` (with `--check`), `check` (rules E1 to E12 and
  W1 to W9, with `--strict`), `merge`, `resolve`, and `log`.
- A `PostToolUse` hook on `Write|Edit`: after an edit of a bundle file, it runs `regen` and
  `check`, and gives an error back to the agent with exit code 2.
- `/ddd:setup`: makes the bundle and adds a router block to `CLAUDE.md`.
- `/ddd:ask`: answers a question from the bundle only, after the drift check.
- `skills/shared/bundle-schema.md`: the bundle format for the skills.

### Known limits

- `scripts/claude_md_router.py` is a byte copy of the prd copy. Its docstring says that the
  file ships in four plugins. It now ships in five. The copies must stay byte-identical, so a
  change to that line is a change to all five plugins, and it is not part of this release.
