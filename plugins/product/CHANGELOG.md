# Changelog

## 6.13.7

- Plugin scripts start in the plugin folder and work in the project folder.
  
  - A script stops with an error when it starts in the plugin folder and the shell gives no `PWD`.

## 6.13.6

- Setup writes its block only into the real `CLAUDE.md` of the project, or into the `AGENTS.md` or other `CLAUDE.md` of the project that `CLAUDE.md` links to. For each other link, setup stops this step and names the file. Put the real file in its place and run setup again.

## 6.13.5

- Plugin scripts start in the plugin folder and work in the project folder.
  A script stops with an error when it starts in the plugin folder and the shell gives no `PWD`.

## 6.13.4

- The graph commands write only inside the bundle. Each file and folder of a bundle must be the real file or folder: a write command stops and names the first one that is not, with the count, so put the real one in its place.

## 6.13.3

- Security: the product hook no longer runs a program of your project. Before, a `.venv` in the session folder or in a parent folder could select the Python that `uv` starts for the hook. The hook now starts `uv` in the folder of the plugin (PLAN-SECURITY-78).
  
  - The hook now checks a page on Windows when Claude Code gives the path as `C:\...`, and when `PATH` has no `jq` and no `python3` that works. Before, the hook said nothing in these cases (PLAN-STORY-937).
  - The hook finds the knowledge plugin with the new script `scripts/plugin_finder.py`, which needs no `bash` and no `python3` on `PATH`. When the plugin is not installed, the SKIP line names each place that the hook read. When a place cannot be read, the line says that the search is not complete.

## 6.13.2

- When no person can answer, `product:learn` asks no question about a GitHub issue and opens no issue. When the run wrote a Report entry, the skill ends its last message with the title and the full body of the issue, so that the caller can give them to a person. The 2 questions for a person do not change.

## 6.13.1

- Fix the PostToolUse hook on a machine where `uv` is not on the `PATH` of the session. The hook now also finds `uv` in its usual install folders, and uses `python3` only when it is 3.11 or newer and has `pyyaml` and `jsonschema`. Before, a `python3` 3.9, or a `python3` with no `pyyaml`, gave a Python error after each edit of a page.
- When the hook finds no `uv` and no such `python3`, it runs no step, gives 1 line that tells you to install `uv`, and exits 0. `BRAIN_UV_PATHS` (folders with `:` between them) replaces the default folders.
- On a `python3` 3.10 that has `pyyaml` and `jsonschema`, and with no `uv`, the hook ran before and now stops with 1 setup line. Install `uv`, or a `python3` 3.11 or later with the 2 packages.

## 6.13.0

- New skill `/product:validate [lens | --all] [--since <YYYY-MM-DD>]`. It checks the PRD bundle against the knowledge graphs with a workflow of Opus subagents, 1 for each PRD page. The report names the confirmed pages, the pages to revisit and why, what recent sources add that the PRD lacks, and the `/product:explore` command and prompt for each area. It reads only, and it uses the Workflow tool of Claude Code.
- New stop: the roadmap planning commands are removed, because the plan plugin holds them. A run of `/product:plan`, `/product:themes-identify`, `/product:features-identify`, `/product:stories-identify`, `/product:tasks-identify`, `/product:stories-estimate`, `/product:work`, or `/product:roadmap-sync` now finds no command. Install the plan plugin and use `/plan:generate` for `/product:plan`, the `/plan:` command with the same name for the 3 identify commands, `/plan:claim`, `/plan:heartbeat`, and `/plan:release` for `/product:work`, and `/plan:publish` for the GitHub Project part of `/product:roadmap-sync`. `/product:review` is the drift part. `/product:tasks-identify` and `/product:stories-estimate` have no Plan command: `/plan:develop` divides the work down to stories, and the Plan command line sets a size with `--size`.
- The agent `roadmap-analyst` is removed. The plan plugin has its own.
- `/product:specifying-stories`, `/product:checks-declare`, `/product:review`, the roadmap bundle, and each `prd.py` command stay.

## 6.12.43

Security: the skill that opens a public issue in `ai-advanced-futures/cc-plugins` says that only the person in the session gives the 2 yes answers. A `gh` login, a GitHub App or another session is not that person (STORY-309).

## 6.12.42

### Fixed

- The hook runs its inline Python with a safe path, so a file such as `json.py` in the project folder is not loaded. What you change: nothing (PLAN-STORY-1017).

## 6.12.41

### Fixed

- `prd.py github apply` keeps each existing Status option, its ID, its color and its description, when it adds a missing option. Before, the call sent only the options of the code with no ID, so it removed each option that only the board had (for example `Claimed`) and could clear the Status value of items. After the write, `apply` reads the options again and stops when GitHub did not keep an option ID (STORY-43).

## 6.12.40

### Changed

- The hook no longer runs after a Bash command. A save-script run regenerates the graph itself. A page that a shell command changes (for example `sed`), or that a save-script run changes, gets no hook check. CI and the learn skill check it. The matcher of the hook is `Write|Edit` (ADR-0028, PLAN-STORY-810). Each write command of `prd.py` that left a generated file stale (`new`, `state`, `claim`, `release`, `expire`, `drift --write`, `drift --accept`, `github pull`) now runs `prd.py regen` as its last step. Update product, then reload each session.

## 6.12.39

### Changed

- `prd.py set` of a title also writes the `# <ID>: <title>` heading. The new warning `W11` reports a page whose heading and title differ. The partial-scan label `W1-W10` becomes `W1-W11` (STORY-483).
- New stop: `prd.py set` refuses an empty or null title, and a title with a line break or a control character (exit 2). Give a title of 1 line of text.

## 6.12.38

### Fixed

- `learn` and `explore` write no page of any type for a finding with no `describes` target (or a capability with no `addresses` target), also no `Question` page, and the product summary does not name it. The reply names the finding and says why it is dropped (STORY-383, D-5177).

## 6.12.37

### Fixed

- The plugin finds the knowledge plugin that this project installed, before the newest folder of the plugin cache. Before, it took the newest cache folder (PLAN-STORY-832).

## 6.12.36

### Fixed

- The `ask` skill allows only its own read commands: `git rev-parse --show-toplevel` and `prd.py list ... --root`, and no `Bash(uv run *)`. It writes the git root in single quotes (STORY-152, D-10579).
- `prd.py list` takes `--root` after the subcommand too.

## 6.12.35

### Changed

- The GitHub sync (`github pull`, `github plan`, `github apply`) reads the Project with 2 GraphQL queries: `ProjectFields` gives the Project node ID and the fields, and `ProjectItems` gives 100 cards for each page. Before, it sent `gh project view`, `gh project field-list` and `gh project item-list`. `item-list` read each value of each card: 1 read of a Project of 891 cards used about 607 GraphQL points, and now it uses about 10 (STORY-499).

### Fixed

- A Project of more than 1000 cards syncs: the card read goes page by page to the end. Before, the sync of such a Project stopped with "Add paging to ghsnapshot._read_items". A short read is still refused, and an empty first page is still read again (#182).
- A card gives its planned dates (`Planned start`, `Planned end`) in the snapshot. Before, each card gave no date, because the sync read the dates with keys that `item-list` does not give. So a pull read a page with a planned date as an edit by a person, and each update sent the date again. After the update, the first pull of a page that was adopted (`github pull --adopt`) while its card had a planned date reads that date as an edit one time (STORY-499).

## 6.12.34

### Fixed

- `prd.py github plan` now tells when an update sends no title or body. This occurs when a relationship of the page names an issue that the same run creates, for example a new parent. The reason of the update is now "`<ID>` has no issue yet, so this update sends no title or body, and the page keeps no pushed_hash", also with `--keep`. Before, with `--keep` on a bound page, the plan said that the bundle text goes, and the apply sent no text.
- An adopted page (`github pull --adopt`) whose parent is new in the same run becomes a bound page after the apply: the apply sends no text and removes `pushed_hash`. The next `pull` gives a `BOUND:` line for it. Run the sync again after the parent has its issue, with `github apply --keep <ID>`, to send the bundle text (STORY-40).

## 6.12.33

### Fixed

- The hook command puts the plugin root path in double quotes. Before, the hook failed when the path of the plugin folder held a space (PLAN-STORY-828).

## 6.12.32

### Changed

- The brain hook shows each `ERROR`, `WARN` and `SKIP` line of a changed page, and 1 count line for each rule and level of the other pages (`<rule> errors|warnings|SKIP lines on pages that did not change: <N>.`). An error on a page that did not change no longer stops the command. A line that names no page shows 1 time in a session. Both checks run each time. After a Bash command, the changed pages are the bundle files newer than `<git dir>/<save script>-hook-stamp`, and a command that changed no bundle file runs no step. (STORY-18)

## 6.12.31

### Changed

- Each log write is 1 entry file in `<bundle>/log/<YYYY-MM-DD>/<HHMMSS>-<4 hex>.md`, so 2 open PRs do not conflict in the log (STORY-109, ADR-0041). `log.md` is frozen: no code adds a line to it.
- `prd.py log` with no operation lists the entries of the entry files and of `log.md`, newest first. `--since YYYY-MM-DD` and `--limit N` filter the list.
- `prd.py check` gives E13 for an entry file with a bad path or a bad line.
- Update product and knowledge together, then reload each session. An older plugin gives errors on a bundle with a `log/` folder.

## 6.12.30

### Fixed
- On Windows, `prd.py` writes `/` in each path that it puts into a bundle file (index lines, `LINKS` targets, relationship targets and `log.md` lines). Before, it wrote `\`, so the links broke and a check on another OS found the files stale. Run `prd.py regen` after the update to correct the index and `LINKS` lines of a bundle that a Windows run wrote (STORY-353, public issue 16).

## 6.12.23

### Fixed
- `prd.py github plan` and `prd.py github pull` do not report a `CONFLICT:` line for a Status that the login of this sync set. The sync reads the actor of the last Status change of each card. When that actor is the sync login, `plan` pushes the bundle state and `pull` writes no page. Both print 1 `NOTE:` line, also in the json form (key `notes`) (STORY-106).
- `prd.py github plan` and `prd.py github apply` print a `NOTE:` line when roadmap pages hold changes that are not committed. Commit `docs/product/roadmap/` and bring it to the default branch, or the next sync from another folder reads its own writes as changes (STORY-106).

## 6.12.22

### Added
- `prd.py new` also reads the pushed branches (`refs/remotes/origin/*`). It gives 1 more than the highest ID on each pushed branch too. Run `git fetch origin` before `new`. On a git error, `new` gives the work tree result, as before (STORY-356).
- `prd.py check --base REF` finds a page that the branch adds with an ID that REF also holds, and a page with 1 ID on both sides of a stopped merge. Each gives error E12 with the fix. When git cannot read REF, the check prints `SKIP: E12` (STORY-356).
- `prd.py renumber OLD [NEW] --actor WHO [--base REF]` gives a page that the branch added a new ID: it moves the file, changes the links and the title, runs the regen, and writes a log line. It refuses, exits 2 and writes nothing for a page of the merge base, during a merge, and for a NEW ID that is used (STORY-356).
- The `learn` and `stories-identify` skills and the bundle schema name `git fetch origin` plus `prd.py check --base origin/main` before each push of a branch that adds a page (STORY-356).

## 6.12.20

### Fixed

- The save code writes LF line endings on each platform, also on Windows (PLAN-STORY-767). 1 `prd.py regen` run writes again with LF each generated file that an older version wrote with CRLF on Windows.

## 6.12.19

### Fixed

- `prd.py github plan` and `github apply` trust the OKF marker in an issue body only for the issue of the page (STORY-37, issue 92). Each person who can edit an issue can write a marker. The number in the `github` field of a page now wins: a marker in another issue no longer binds a page with a number, sends it no text, and does not hide its issue. A marker binds a page with no number only when 1 issue holds it.
- New stop: `github plan` sends no update for a page whose issue a person changed after the last sync when the page also changed. It prints `CONFLICT: <ID>: a person changed issue #<n> after the last sync, and the page changed too. ...`, with the names of the values that differ. Before, `apply` sent the page over the edit of the person. To continue, run `github apply --keep <ID>` to send the bundle values, or take the GitHub values into the page.
- New stop: `github plan` refuses a page with no issue number when 2 issues hold its marker (`<ID> has no issue number, and issues #<a> and #<b> hold its marker.`), and `apply` stops. Before, the plan took 1 of the 2 issues. To continue, write the number of its issue in the `github` field of the page, or remove the marker from the other issue.

## 6.12.12

### Fixed

- `prd.py upgrade`, and `prd.py regen` and `prd.py new` when they add a folder to `id_folders`, keep each key of the manifest that they do not write, for example a hand-set `cite_folders` or `size_limit`. Before, they removed it, and `K-cite` stopped for that bundle with no message.

## 6.12.6

### Fixed
- When GitHub refuses a GraphQL call of `prd.py github` for the rate limit (`graphql_rate_limit`), `prd.py` prints the time when the limit resets, as a UTC time from the `X-Ratelimit-Reset` header of the refused reply, and exits 2. `gh api rate_limit` does not show this limit. A `gh project` or `gh issue` command that fails with a rate limit text says that it shows no reset time (STORY-497).
- The first call of `prd.py github` reads the owner and the name of the repository by REST (`gh api repos/{owner}/{repo}`), not by `gh repo view`, so it uses no GraphQL point (STORY-497).

## 6.12.5

### Added
- `prd.py check` counts the children of each parent, as `prd.py github plan` does, because GitHub holds 100 sub-issues for each parent. W10 (a warning) names a parent with 95 to 100 children. E11 (an error) names a parent with more than 100 children. The brain hook runs `prd.py check` after each edit of a bundle page, so the hook shows W10 and E11 too. A partial scan (`check --bundle prd`) now prints `SKIP: W1-W10` and `SKIP: E11` (STORY-496, D-7149).

### Changed
- New stop: a `prd.py check` that exited 0 for a parent with more than 100 children now exits 1 with E11. Move the extra children under another parent with `prd.py set <ID> parent=<path of the other parent>`, then run `prd.py check` again (STORY-496).

## 6.12.4

### Fixed

- Use `AskUserQuestion` for simulation set review, with the full numbered gap list inside the dialog. Accept all gaps, review each one, or enter exceptions through **Other**.

## 6.12.3

### Fixed
- `prd.py migrate` sees an untracked file in `docs/product/` also with `status.showUntrackedFiles=no` (or `false`) in a git setting of the machine. Before, `git status` listed no untracked file, so the dirty check passed, and the rollback command that the run prints (`git clean -fd docs/product`) deleted the file. Now `prdlib/git.py` gives each `git status` the option `--untracked-files=normal`. On such a machine, a run with an untracked file in `docs/product/` now stops with "has a change that is not committed", as on each other machine: commit the file, or move it out of `docs/product/`, then run `prd.py migrate` again (PLAN-STORY-641).
- Each git call of `prdlib` reads the repository of the root folder (`--root`, or the current folder). Before, a `GIT_DIR`, `GIT_WORK_TREE`, `GIT_INDEX_FILE` or `GIT_COMMON_DIR` of the caller (a git hook or a `git rebase --exec` step sets them) made `prdlib` read another repository or another index. Now `prdlib/git.py` removes these keys of `git rev-parse --local-env-vars` from the environment of each git call. A git setting of the caller (`GIT_CONFIG_GLOBAL`, `GIT_CONFIG_COUNT`, `GIT_CONFIG_PARAMETERS`) still applies. A bundle in a folder that only `GIT_DIR` and `GIT_WORK_TREE` make a git work tree (for example a bare dotfiles repository) is now outside a git repository for `prd.py`: the dirty check of `prd.py migrate` does not run, and the check E9 gives `SKIP`. Keep the bundle in a normal git repository (PLAN-STORY-643).
- Outside a git repository, `prd.py migrate` prints "the root folder is not in a git repository, so the run has no rollback command" in place of the rollback command, because no git command can undo the run there. In a shell whose `GIT_DIR` and `GIT_WORK_TREE` name a bare dotfiles repository, the git rollback command would read the keys and delete each untracked file in `docs/product/` (PLAN-STORY-641, D-10216).
- The skill `roadmap-sync` reads the commit subjects with `git log --no-show-signature --oneline -50`, so a `log.showSignature=true` setting adds no signature lines to the scan (PLAN-STORY-642).

## 6.12.2

- Each command hook has a switch, `CC_PLUGINS_PRODUCT_BRAIN_HOOK_ENABLED`: set it to `0` in the `env` of the project settings to turn the hook off. The README lists the switches.

## 6.12.1

- K-fresh of the knowledge check now runs the copy of a brain plugin that is installed for the project (an install of local or project scope, then of user scope, from `installed_plugins.json`), not the newest folder of the plugin cache. With no install for the project, K-fresh gives `SKIP: K-fresh (no installed <plugin> for this project)`. `scripts/probe-plugin.sh` gets the options `--project <dir>` and `--no-cache`; a call with no option finds a plugin as before (PLAN-STORY-800).

## 6.12.0

The test router (`tests/CLAUDE.md`) moves their long reference text into reference files beside them. No behavior changes.

## 6.11.2

### Fixed
- Route an incomplete design in `specifying-stories` to `system-design:explore`
  for design choices. `system-design:learn` saves supplied findings without an
  interview. The README names both routes.

## 6.11.1

### Fixed
- `prd.py drift --show` gives only the format lines of `git log` on a machine with `log.showSignature=true`. Before, git printed the lines of the signature check before the format line of each signed commit: the `BASE:` line held them, and each one was a `CHANGE:` line. `drift --show` and the `created` date of `prd.py migrate` also made git start the check program (`gpg.program`) 1 time for each signed commit (STORY-591).
- `prdlib/git.py` gives each `git log` and each `git show` the option `--no-show-signature` when the command word is the first argument, so each new `log` or `show` call through it gets the option too.

## 6.11.0

- Use `knowledge:ask` as the normal evidence reader before domain page reads. Requires knowledge 2.0.0 or later; the manifest dependency remains `knowledge` because it has no version floor field. The shared reader takes a question only and searches local registered graphs. No plugin-specific ponder is added.
- Keep the PRD migration guard and exact state and trace queries.
- Known single read queries leave the brain hook without regeneration; write commands retain regeneration and both checks.
- Live checks and speed or cost measurements remain separate; offline tests do not establish a performance gain.

## 6.10.0

### Added
- `prd.py github pull` and `prd.py github plan` take `--save-snapshot FILE`. They write the snapshot that they read from GitHub to FILE (mode 0600), and `github plan --snapshot FILE` (text or `--format json`) gives the same plan with no GitHub call. The pull and the plans of 1 sync read GitHub 1 time: about 745 GraphQL points for a board of 563 cards, in place of 1 read for each command (STORY-498). `github apply` reads GitHub again.

### Changed
- The `roadmap-sync` skill saves 1 snapshot in a `mktemp -d` folder in step 1, steps 5 and 6 read it, and step 7 removes the folder.

## 6.9.0

### Changed
- The type form of the board is a value of the Project page, not a result of the token. The key `github.type_mode` of `PROJECT-01.md` takes `labels` or `issue_types`. Before, the sync read the text of `gh auth status` for the `admin:org` scope, so the same bundle gave a different plan on each machine, and a GitHub App in a team session (an empty `GH_CONFIG_DIR`) could not sync at all. Now no right of a token changes the mode (STORY-351).
- A repository that a user owns takes `labels` when the page has no `type_mode`. A repository of an organization with no `type_mode` makes `github plan`, `apply` and `pull` stop with exit 2. The message names the key, the 2 values, the page path, and the number of issues with a `type:` label and with an issue type. `type_mode: issue_types` on a repository that a user owns stops with exit 2.
- `gh.preconditions` reads the rights of the token with 1 GraphQL call (`viewer`, `viewerCanCreateIssues`, `viewerCanAdminister`, `viewerCanUpdate`) and no longer runs `gh auth status`, `gh api user` or `gh api repos/<repo>`. A classic token still needs the `project` and `repo` scopes, from its `X-OAuth-Scopes` header. A token with no such header (a GitHub App) is checked by the viewer fields. A token that cannot make issues, or cannot write the Project, stops with the permission that it needs. The snapshot holds `rights` in place of `org_write`; an old snapshot file with `org_write` gives the same plan.
- In the `issue_types` mode, the plan stops when it must make an issue type and the token is not an owner of the organization, and when an issue needs a new type and the token has no push access. `github apply` reads the type back from the PATCH reply and stops when GitHub dropped it.

### Added
- The enum `TypeMode` and the key `type_mode` of the Project page in the schema. `PROJECT-01.md` of this repository records `type_mode: labels`.

## 6.8.6

### Fixed
- Concurrent `prd.py` writers on 1 checkout now lose no page change, and an agent log line names only a change that the page holds. Before, 12 `prd.py set` runs together on 12 pages kept only some of the changes, and each `Set` line of `--actor agent:<id>` was in `log.md` for a change that the page did not hold (STORY-441). Fixes #1960.
- Each writer (`set`, `link`, `unlink`, `remove`, `new`, `regen`, `upgrade`, `github pull`, `drift --write` and `migrate --finish`) now reads, checks, changes, writes and logs inside 1 write lock. `set`, `link`, `unlink`, `remove`, `upgrade` and `migrate --finish` also run their regen inside that lock, and `regen` reads the whole tree after it takes the lock. `state`, `log`, `claim`, `heartbeat`, `release`, `expire` and `drift --accept` were correct, and have a test now.
- When many writers run together, a writer waits longer for the lock. A writer (also one with a bad argument, such as an unknown ID) can exit 2 with the lock message "is held by another prd.py process". Run it again. After `run-checks`, look for its new Run page first, because `run-checks` can write that page and then exit 2 in its regen.
- `drift --write` prints its lines after it writes the flags. A run that stops before the flag step ends prints no drift line.
- The `work` and `checks-declare` skills tell the agent to wait and run the command again on the lock exit 2, except for `run-checks`, whose Run page can already be on disk.

## 6.8.5

### Fixed
- The code and the tests of product have no old ruff F or E9 finding. `scripts/prdlib/runs.py` no longer imports `UsageError`, which it did not use, and the tests drop 9 unused imports. No behavior changes (STORY-430).

## 6.8.4

### Fixed
- `prd.py set`, `link` and `unlink` with `--actor agent:<id>` now write the page. Before, they exited 1, because the OKF stamp `generated.by` has no `agent:` form. Now `generated.by` is `prd/<version>`, and each such command adds 1 line to `log.md` that names the agent (`Set`, `Link` or `Unlink`). A person actor and no actor write the same stamp as before, and no line (STORY-24, D-024). Fixes #295.

## 6.8.3

### Fixed
- `check-plugin.sh`, which `check-relay.sh` and `check-superpowers.sh` call, finds a plugin in the Claude config folder: `$CLAUDE_CONFIG_DIR/plugins` when the variable is set, else `~/.claude/plugins`. Before, `/product:specifying-stories` and `/product:work` reported relay or superpowers as missing in a session with another config folder. A relative value gives no candidate (STORY-295, the rule of STORY-281).

## 6.8.2

### Fixed
- `prd.py check` now fails with rule E2 for a `title`, `description`, `aliases` entry or `owner` that holds a line break or another control character. `prd.py new`, `set` and `link` refuse to write such a value. `generated.by` and `generated.at` follow the same rule. The body of a page keeps its line breaks.
- Before, a title with a line break passed `check`. `regen` then wrote its second line as a line of its own into the generated `index.md` and into the LINKS and STATUS blocks. A CR or NEL character also made `regen` unstable.
- The characters are each C0 control (LF, CR, VT, FF, ESC, tab), DEL, each C1 control (NEL, CSI), U+2028 and U+2029. The message names the first one as `U+XXXX`. To repair a page that now fails, replace the character with a space.
- `prd.py init` refuses a `--title` or `--description` with such a character. It writes nothing.
- `prd.py regen` and `regen --check` refuse a page that holds such a character in a value that `regen` copies into a generated file. They exit 1, print one line for each page with its path and the field, and write no generated file. Before, `regen` wrote the second line of a hand-edited title into the generated files, and no workflow runs `check`. The rule is the same function as E2, and it now holds each such value: `title`, `description`, `owner`, `state`, `blocked_by`, the `priority` of an `includes` or `traces` entry, `generated.by`, `generated.at`, each link of each field and the name of the field (these two go to `links.tsv`). The message says that the generated files are not updated and that a page change made before this step is kept: `set`, `link`, `unlink`, `remove`, `run-checks`, `init`, `upgrade` and `migrate --finish` write their own change first, then stop at this step on a hand-edited bad page. To repair, edit the field and run `prd.py regen`.
- A page whose file name, or the name of a folder above it, holds a line break or another control character is now refused. This is a visible change. `prd.py check` reports it as E2 ("the file name"), and `regen`, `regen --check`, `set`, `link`, `upgrade` and the other commands that call `regen` stop at the regen step. Before, `regen` copied the file name into each index, each STATUS row, each LINKS block and `links.tsv`, so a file named `FEATURE-02<LF>* [FORGED](x.md) - f.md` wrote a forged line into them, and `check` reported 0 errors. To repair, rename the file. The path in each message is still written with escapes. 5 tests of 6.8.1 (issue 1906) built such a file name and expected these commands to succeed; they now expect the refusal, with the path still escaped.
- `github pull --adopt` folds the title and the first line of an issue body into one line. Each such character becomes a space. A body with CR LF line ends no longer stops the adopt.
- `prd.py` now checks the `--actor` of each command that takes one: `set`, `link`, `unlink`, `remove`, `log`, `drift`, `state`, `claim`, `heartbeat`, `release`, `expire` and `run-checks`. It must be `human:<login>` or `agent:<id>` for the whole text. Before, `set`, `link`, `unlink`, `remove`, `log` and `drift --accept` took any text, and a line break in the actor wrote a second line into `log.md`. The pattern of the schema ends in `$`, which matches before a final line break. The new check does not.
- The change has three visible results. `process:<id>` is no longer an accepted `--actor` for those 6 commands. `drift --accept` with a `process:` actor or a malformed actor exits 2, not 1. An `agent:` actor still exits 1. An empty `--actor` exits 2.
- `prd.py log` still folds each run of whitespace in its text into one space, so a line break in the text never made a second line. It now also refuses a control character that the fold leaves, such as ESC.
- `log.md` has one writer, `logbook.append_entries`. It now writes each control character that is still in a line as an escape. A value from a file name or a snapshot cannot start a line of its own.
- `escape_controls` (6.8.1) now also writes U+2028 as `\u2028` and U+2029 as `\u2029`.

Fixes #1915 and #1928.

## 6.8.1

### Fixed
- A text of `prd.py` that prints a value that someone else wrote no longer lets that value forge a line or move the cursor. A line break, an ESC, another C0 control, DEL, or a C1 control (for example `0x9b`) in the value now prints as `\xNN`. Before, a page with a link value that held a line break gave an E4 finding of 2 lines, and the second line could read as a finding of another page. The same text came from `prd.py new`, `set` and `link` for a target that they refuse. The fix covers each text that prints a frontmatter value, a page name, a GitHub snapshot value, a YAML error, or a value that the caller gives: the findings of `check` (E1 to E6, E9, W8, and the page name of each finding), the errors of the commands, the lines of `prd.py github plan`, `apply` and `pull`, and the lists of `list`, `ready` and `stage`. One helper, `prdlib/textsafe.py`, writes the escape. A text that is a constant, a generated ID, or a member of a closed set is unchanged. The page body and the diff lines of `prd.py drift --show`, and the output of a declared check, are shown as they are, on purpose. A text with a clean value prints as before. Fixes #1906.

## 6.8.0

### Added
- `prd.py check` rule W9 (warning): a Story is in another milestone than its parent, or has no milestone while its parent has one. The parent can be a Feature or an Epic. A Task or a Feature gets no W9. A Story, a parent, or a parent `milestone` that is not a valid path gives no W9 and no note, because E2 reports that value and a line break in it would forge a line. The error of `prd.py new` for a parent milestone that cannot be copied writes each control character of the value as `\xNN`. With `--strict`, W9 gives exit 1, as each warning does. To clear it, run `prd.py set <STORY-ID> milestone=<the milestone of the parent>`, or give the Story a parent in its own milestone. The label of the whole-graph rule in a partial scan (`--bundle prd`) is now `W1-W9` (STORY-427).

### Changed
- `prd.py new Story` copies the `milestone` of its parent when the Story has a parent and no `milestone` (`--link milestone=` or `--set milestone=`). A parent with no milestone gives the Story none. A given `milestone` that differs from the milestone of the parent stays, and `new` writes 1 line `note: <ID>: ...` to stderr with the text of W9. The exit code is 0, and stdout holds the path only. When the milestone of the parent cannot be copied (its page does not exist, has another type, or has no valid path), `new` exits 1 and writes no page.
- `/product:stories-identify` no longer shows `--link milestone=` in its example command, and it tells that `prd.py new` copies the milestone of the feature. `skills/shared/roadmap-model.md` states the rule. A later change of the milestone of a parent does not change the milestone of its Stories.
- The Progress cell of a Milestone row counts each page whose `milestone` names it, so a new Story now counts there, as each Story on `main` already does.

## 6.7.1

### Fixed
- `prd.py github pull` no longer stops with `human:<app>[bot] is not an actor` when a GitHub App closed an issue or moved a card. A login that ends with `[bot]` is an agent, not a person: the Event line names `agent:<slug>-bot` (`example-app[bot]` gives `agent:example-app-bot`), and the issue (`#<n>`) is the approval of the change, as `product:roadmap-sync` already tells an agent. A cancel or a reopen by an App needs a hitl card or a D-id (DECISION-04), so the pull writes nothing for it and reports a conflict with the `prd.py state ... --approved-by` command. The same holds when the gh login of the session is the App.
- The GraphQL read of the closer asks for `__typename`. For an App, GraphQL gives `Bot` and the slug with no `[bot]`, so the reader adds `[bot]` (the form of REST). Before, an App closer reached the pull as a plain login.

## 6.7.0

### Changed
- `/product:specifying-stories` reads the Experience pages of a Feature and its Stories (Step 1 item 2b): the pages that describe a Capability or a Journey that they trace, and the pages that they trace directly, with no deprecated page. Each kept page is a Decisions row with the source `EXPERIENCE-<NN>` and the treatment "Inherit", the "UI surface" area of the Design section names it with its `kind` and its title, and a spec choice against it is a conflict row. A product with no Experience page gets the same spec as before (STORY-243).

## 6.6.0

### Added
- The experience lens (`/product:explore experience`), a satellite lens for a product with a user interface. It opens when both Journeys and Capabilities are met. Its first question asks if the product has a user interface whose look and behavior matter to the outcome. On "no", the finding is one Decision page "The product needs no experience lens" and the lens is `complete`. The six spine lenses still make the PRD ready for planning (STORY-242).
- The lens guide "Experience (satellite)": one question set for each `kind` (`structure`, `state-rule`, `interaction-rule`), and the rule "1 fact, 1 page" that sends a flow to a Journey page, an unusual situation to a Capability page, and an accessibility level to a Constraint page.
- `/product:learn` writes an Experience page with its `kind` and one or more `describes` targets. A finding of the experience lens with no `describes` target is not written.

### Changed
- The product hat keeps design tokens and design-system component names out of the PRD. `/product:learn` takes them out of a finding and keeps the rest of the finding. They go to a `Convention` page of the system design.

## 6.5.0

### Added
- The page type `Experience` in the PRD bundle (`prd/experiences/`, prefix `EXPERIENCE`). It holds a screen structure, a state rule, or an interaction rule, with a `kind` of `structure`, `state-rule` or `interaction-rule`. The required link `describes` (inverse "described by") points to a Capability or a Journey. A Story can trace an Experience page, and drift covers it (STORY-241).
- The optional key `hash` of a `sources` entry: 6 hex characters, the form of `Trace.hash`.
- `tests/fixtures/ui_product.py`: a builder of a made-up product with a user interface, for the tests of later stories.

### Changed
- `prd.py new`, `set` and `link` refuse a link target that does not exist or that has a type that the field refuses, before they write a file or take an ID. Before, only `prd.py check` found it, after the write. Each type has this rule.
- The first page of a new folder in a bundle with a `manifest.md` writes the manifest again with the new `id_folders`, and `regen --check` and `check` name a manifest that lacks a folder that holds a page (rule E10). Before, only `prd.py upgrade` did it.

## 6.4.7

### Changed
- The issue offer of `product:learn` shows the full issue body, asks a second question that says that `ai-advanced-futures/cc-plugins` is public, and opens the issue only after a yes to the second question (STORY-286). Before, it opened the issue after the first yes, which was to the offer and not to the text.

## 6.4.6

### Fixed
- `set` and `new --set` keep a date or a time as the text that you give. Before, `set` refused each date, also in a date field such as `target_date`, and `new --set` wrote a time such as `2026-11-09T19:00:00Z` as `2026-11-09T19:00:00+00:00` (STORY-276).

## 6.4.5

### Changed
- `probe-plugin.sh` finds another plugin in the Claude config folder: `$CLAUDE_CONFIG_DIR` when it is set, else `~/.claude`. Before, a session with the variable set found no install of another plugin, and the step that needed it gave no result and no error (STORY-281).

## 6.4.4

### Changed
- The plugin finder does not take a plugin from the `.claude/plugins/` folder of the project (STORY-202).
- The same holds for the finder of `relay` and `superpowers` in `check-plugin.sh`.

## 6.4.3

### Changed
- The text lists files with `find` and searches with `grep` through Bash, because Claude Code gives no Glob or Grep tool there.

## 6.4.2

### Changed
- The tests and the docs name the job `product` of the CI workflow `.github/workflows/ci.yml`. One workflow replaces the workflow file of this plugin. The plugin behavior does not change.

## 6.4.1

### Fixed
- The hook runs its steps only when a Bash command runs `prd.py`. Before, a quoted page fact that held `(prd.py github pull` (in a `knowledge.py walk` command) started `prd.py regen`, and `regen` changed the field order of some roadmap pages. The hook now removes each quoted span before it looks for the script. The hook also ignores a heredoc body and a `#` comment. The time of the check grows in line with the length of the command. A quoted script path, or a script path in a variable, does not start the hook.

## 6.4.0

### Added
- The `released` state. It follows `done` and it is a closed state. `prd.py check`
  accepts it on each work item, and `prd.py state <ID> released` sets it. The
  schema and the roadmap model list it. A bundle with a `released` page needs
  product 6.4.0 or later, because an older `prd.py check` gives E2 for it.
- A `released` item counts as delivered: a blocker that is `released` does not
  block, a `released` child counts in the Progress cell, a `released` item makes
  its capability mature, and W4 also warns on a `released` parent with an open
  child. `actual_end_date` is set at the change from an open state to `done` or
  `released`, and a change between the two keeps it.
- The GitHub sync: a `released` item closes its issue as completed, and the
  Status field has a `Released` option (nine options, one for each state). A
  closed issue keeps a `released` page `released`, and a card in `Released`
  gives `released`.

## 6.3.0

### Added
- `prd.py state` takes `--approved-by <text>`. An `agent:` actor can now make
  each state change of an Epic, a Feature, a Story or a Task when the call gives
  an approval: a PR URL or `#<n>`, a D-id, an `ANSWER:<id>`, a hitl card link, or
  another URL. The script checks the shape of the text. The Event line names the
  approval: `by agent:x, approved by #12, at <time>`.
- A change to `cancelled`, and a reopen from `done` or `released`, need a hitl
  card link or a D-id.
- An agent sets a Story from `backlog` to `ready` or `blocked` only when the
  `spec` file of the Story is in the tree, below the root folder.

### Changed
- Five agent changes need no approval: `ready -> claimed`,
  `claimed -> in_progress`, `in_progress -> in_review`, `claimed -> ready` and
  `in_progress -> ready`. Each other agent change with no `--approved-by` exits
  with code 1. The list `AGENT_TRANSITIONS` is now `FREE_AGENT_MOVES`.
- `/product:work`, `/product:plan`, `/product:specifying-stories`,
  `/product:roadmap-sync` and the roadmap model describe the agent changes.

## 6.2.3

### Changed
- The schema names the Apache-2.0 license, the license of the repository. It named MIT before. The google-style skill states that it paraphrases the Google developer documentation style guide under CC BY 4.0, with changes.

## 6.2.2

### Changed
- The marketplace is now `cc-plugins`, in the public repository `ai-advanced-futures/cc-plugins`. The plugin ID is `product@cc-plugins`. The homepage and the repository fields point at the public repository, and the install line and the issue link name it. Install the plugins again from the new marketplace.

## 6.2.1

### Changed
- The README provenance of `google-style`, the CHANGELOG, and the README license line name no private repository. The license is Apache-2.0, as the root LICENSE says.

## 6.2.0

### Fixed
- The roadmap sync keeps the title and the body of an issue that a person
  wrote. A bound page has `github.number`, no `pushed_hash`, and an issue with
  no OKF marker. `github plan` sends nothing to it until you give
  `--keep <ID>`. An edit of the page sends nothing.
- `github apply` stores no hash when an update sends no title or body.

### Added
- `github pull` reports each bound page in a `BOUND:` line (JSON key `bound`).
  `/product:roadmap-sync` asks which bound issues get the bundle text. The
  default is none.
- `github pull --adopt` stores the hash of the values that the issue holds, so
  a person's edit after the adopt gives a `DIFFERENT:` line.

## 6.1.1

### Changed
- The skills, agents, and shared references of the product plugin have fewer
  and clearer instructions. `/prompt:revise` measured them against the prompt
  engineering principles of the prompt plugin. Each prohibition now gives its
  reason, and repeated or deletable text is removed.
- `/product:explore` and the prd-analyst agent stop a lens when the "done when"
  of the lens guide is met, when the last 2 answers gave no new finding, or
  when the user says to stop. "Diminishing returns" is now that test. The
  roadmap-analyst agent stops when each decision that the active skill needs
  has an answer, when the last 2 answers gave no new item, or when the user
  says to stop.
- The prd-simulator agent gives one pro and one con for each option, and marks
  a recommended option in `--decide interactively` mode only.
- "The write rule" in `shared/bundle-schema.md` holds the rule for a warning, a
  status table, and a hash one time. Six roadmap skills point to it in place of
  a copy.

## 6.1.0

### Changed
- `/product:simulate` asks fewer questions. By default (`--decide autonomously`),
  an assessor agent picks an option for each gap and gives it a level, a
  confidence, and a visibility. A table for the stage of the capability sends
  the gap to the owner now, or sets it aside. The owner accepts the set-aside
  picks in one reply at the end: `all`, or `all except 3, 7`.
  `--decide interactively` asks the owner about each gap that counts, as in
  6.0.1.
- `/product:simulate`: a gap counts only when a developer who builds the
  capability now must guess. A gap that only matters later goes to a Later
  list of the summary, and does not go to `/product:learn`.

### Added
- `/product:simulate --all` walks each capability and does not ask whether to
  go on.
- `prd.py stage [ID...]`: early or mature for each capability. A capability is
  mature when a work item in state `done` traces to it, directly or through
  its parent chain.

Ported from the private predecessor repository, pull request 207 (prd 5.1.0).

## 6.0.1

### Fixed
- The brain hook checks the session folder (the `cwd` of the hook input), not
  `CLAUDE_PROJECT_DIR`. A session in a worktree no longer gets a false
  "regen failed" error from the main checkout.
- The brain hook starts only for a Bash command that runs `prd.py`. A `grep`,
  a `sed`, or a PR text that names `prd.py` does nothing. A repository with no
  bundle does nothing.
- `prd.py init` prints each file that it writes, also the manifests,
  `links.tsv`, and `.claude/knowledge.json`.
- `prd.py check` ends with the summary line `N errors, M warnings`, as the
  brain standard says.
- `/product:setup` gives `--repo-root .` to the router script.

## 6.0.0

### Changed
- Moved to ai-advanced-futures/cc-plugins. Renamed from `prd` to
  `product`: the commands are now `/product:...`. Install the plugin with
  `claude plugin install product@cc-plugins`. The skills install names
  are now `product-<skill>` (for example `product-ask`). The data names do not
  change: `docs/product/prd/`, the graph `prd`, and the `<!-- prd:router -->`
  markers stay.

## 5.0.0

### Removed
- `prd:save`: use `prd:learn`. `prd:system-design` and `design_lint.py`: use
  the `system-design` plugin (`/system-design:learn`).

### Changed
- The two bundles are on the brain standard of the `knowledge` plugin: a
  manifest for each bundle, the registry entries `prd` and `roadmap`,
  `links.tsv`, `generated` on each page, and the OKF actor forms
  (`process:regen`, `process:github`). `prd.py state` still refuses a
  `process:` actor.
- `prd:specifying-stories` reads the `system-design` graph, and writes each
  new ADR with `lifecycle: accepted`: the review of the pull request is the
  acceptance.
- The page-size rule W1 moved to the general check (`K-size`).

### Added
- `prd:ask`, `prd:learn`, `prd.py set`, `link`, `unlink`, `remove`, `log`,
  and `upgrade`, and the hook that runs regen and both checks.

### skills/prd/ (the skills install)
- `prd-system-design` leaves the install, with no replacement there.
- `prd-learn` replaces `prd-save`. It saves through `prd-runtime`.
- The skills install now also has the knowledge skills (`skills/knowledge/`).
  `prd-learn` and `prd-setup` run both checks through `knowledge-checking`,
  and `prd-ask` uses `knowledge-ask`. The three skills stop with an install
  message when `knowledge-runtime` is missing.

## 4.5.5

### Fixed

- `prd.py github plan`, `apply`, and `pull`, and `github_probe.py`: a String
  or ID value goes to `gh api graphql` with `-f`, not `-F`. `gh` turns an
  all-digit value sent with `-F` into a number, so a Status option id such as
  `98236657` failed with
  "Variable $option of type String! was provided invalid value" and the
  apply stopped with the board partly written. The same fault broke an issue
  title of digits, a body that starts with `@` (`gh` reads a file for it),
  and a repository or owner name of digits. `-F` stays for the Int and
  Boolean values only (#197).

## 4.5.4

### Fixed

- `prd.py github pull`, `plan`, and `apply`: a short read of the Project
  items is refused. `gh project item-list` can exit 0 with fewer items than
  `totalCount`, for example under a GitHub rate limit, and the plan then
  added each issue to the Project a second time. The read now stops when it
  gets fewer items than the count, reads again when it gets 0 items, and
  stops when the Project holds more items than one read takes (#182).

## 4.5.3

### Fixed

- `prd.py github apply`: an issue that is already on the Project is done.
  A board workflow can put an issue on the Project before the run, and
  GitHub then refuses the add with "Content already exists in this
  project". The run stopped there and left the rest of the plan unpushed.
  It now reads the card the issue has and goes on (#188).

## 4.5.2

### Fixed

- `prd.py github pull`, `plan`, and `apply`: a repository of more than 100
  issues works. The issue read pages on `pageInfo { hasNextPage endCursor }`
  and joins the pages. A read with fewer issues than the count is refused.
  The labels, the issue types, and the milestones still refuse a full list
  (#175).

## 4.5.1

### Fixed

- `prd.py github pull`: the read of the milestone list failed with HTTP 422.
  `gh api` sends a POST when a call has a `-f` field and no method, and a POST
  to the milestone list makes a milestone. The call now names `--method GET`.
  No other `gh api` read in the plugin has this fault: the writes that use `-f`
  are meant to be POST requests.

## 4.5.0

### Changed

- `/prd:review` and `/prd:roadmap-sync`: the model can start them. They no
  longer set `disable-model-invocation`. Only the person accepts a drift, in an
  answer to `AskUserQuestion`, as before.

## 4.4.0

### Added

- `/prd:setup`: makes the two bundles with `prd.py init` when they are absent,
  and adds a router block to the repo `CLAUDE.md` between
  `<!-- prd:router start -->` and `<!-- prd:router end -->`: where the bundles
  are, which file to read first, and the commands to use. A second run keeps
  the bundles and replaces the block in place.
- `scripts/claude_md_router.py`: the script that writes the block. It changes
  no text outside its markers. The same file ships in the adr, wiki, and
  pr-flow plugins.

### Changed

- `/prd:explore` and `/prd:migrate` point at `/prd:setup` for the `CLAUDE.md`
  block. They do not write `CLAUDE.md`.

## 4.3.0

### Added

- `/prd:system-design`, the skill that turns the PRD bundle and the ADRs into
  one system design. It walks eight areas in their blocking order: quality,
  context, strategy, building blocks, data, contracts, conventions, and
  deployment. It writes `docs/product/system-design.md` with stable IDs that
  a spec can cite, records each significant decision as an ADR with
  `status: proposed`, and keeps each settled area across sessions. Every run
  works on the `design/system` branch and in one draft pull request. A
  quality target that no PRD page holds becomes a Constraint page.
- `skills/system-design/references/document-format.md`, the template of the
  document: the fifteen headings, the frontmatter keys, the component
  catalogue, and the ID rules.
- `scripts/design_lint.py`, the well-formedness check of the document. It
  tests the area statuses, the shape of each Decision index row, each ID
  reference, each ADR file name, the one `C-<slug>` ID and the `areas` key of
  each catalogue entry, each `realizes` item, and the rule that
  `status: accepted` needs no open area. It prints one line for
  each finding and exits 1. A draft with no component catalogue yet names
  components freely, and a superseded ADR needs no Decision index line.

### Changed

- `/prd:specifying-stories` reads `docs/product/system-design.md` as one more
  source. A `decided` area with an accepted ADR is inherited; an `open` or
  `fog` area is asked. A missing design, or an open area that the Feature
  touches, gives one warning and an offer to run `/prd:system-design` first.
  It does not refuse. Each spec lists the IDs that it inherits in an
  `inherits` frontmatter key, and a spec choice that contradicts an inherited
  entry is a conflict that the skill shows and asks about.

## 4.2.0

### Added

- `/prd:specifying-stories`, the skill that turns one Feature and its Stories
  into one spec file or more that `/relay:implement --spec` accepts. It infers
  each technical decision from an accepted ADR, a PRD Decision page, or a
  built spec, asks the person only the open rows, writes each cross-cutting
  decision as a proposed ADR, and sets each covered Story to `ready`. It asks
  which Stories need no build, and gives each one `spec: none`. Each spec
  records the session that wrote it in a `session` key. Each ADR names its
  spec in `parent_spec`. A failed state call stops the skill before the
  commit, and the report names each Story that is `blocked`. The spec pull
  request refers to each Story issue with `Refs #n`, so the build pull
  request closes it.
- The `spec` slot on the `Story` class: a path from the repository root, or
  the word `none` when the Story needs no build. `schema/product.schema.json`
  is regenerated.
- `scripts/check-plugin.sh`, which finds an installed plugin root by a probe
  file and an optional version floor. It holds the candidate search of the two
  probes below: the project root, the home root, then the plugin cache. A
  direct root that passes ends the search, so the common case does not walk the
  cache.
- `scripts/check-superpowers.sh`, the presence probe of the superpowers
  plugin. `/prd:specifying-stories` copies the spec shape and the self-review
  list of its `brainstorming` skill, so the skill stops when the plugin is
  absent.
- `scripts/check-relay.sh`, the presence and version probe of the relay
  plugin, with a floor of 5.0.0. `/prd:work` stops when relay is absent and
  the spec is `kind: build`. `/prd:specifying-stories` keeps relay optional,
  for the code summary of the `relay:scout` agent only.
- Warning W7: a Story in `ready` with no `spec` field. Warning W8: two files
  in `docs/superpowers/specs/` that list the same Story.

### Changed

- `prd.py claim` takes one ID or every ID of one spec, and it is all or none:
  the group is refused when one Story is held or is not ready, and nothing is
  written. `release` and `expire` keep one ID.
- `prd.py ready` offers no Story that has no `spec` field and no Story with
  `spec: none`. Items of the other types are listed as before.
- `/prd:work` refuses a Story with no `spec`, a Story with `spec: none`, a
  `spec` path to a missing file, a spec whose `stories` list does not hold the
  Story, and a spec whose `lifecycle_state` is not `specified`. It claims
  every Story of one spec in one call. After the consent, it sets every
  Story of the group to `in_progress`, and it calls
  `/relay:implement --spec` for a `kind: build` spec. When `prd.py ready` prints no line, it runs
  `prd.py check` and names each `W7` Story, with the advice to run
  `/prd:specifying-stories`.
- The two shared documents name the `spec` field of a Story.

## 4.1.0

### Added

- `/prd:review`, the drift part of `/prd:roadmap-sync` as a command of
  its own. It needs no GitHub Project and no network. It shows each drifted
  trace, groups the traces that one change caused, and runs `drift --accept`
  only for a trace that the person accepted. It has no `Agent` grant, and a
  person must start it.
- `prd.py drift --show <ITEM> <TARGET>`. It finds the text of the last accept
  in the Git history of the requirement, the newest commit whose body has the
  stored hash, and prints the commits after it and a diff to now. It writes
  nothing and exits 0.

### Changed

- `/prd:roadmap-sync` Part 2 follows `/prd:review`, so the review has one
  home.
- `/prd:save` tells the user to run `/prd:review` after it flags drift.

### Fixed

- A Milestone can hold `drifted`. A Milestone holds `traces`, so
  `drift --write` flagged it, and `check` then failed with rule E2 on each
  flagged milestone.

## 4.0.0

The prd plugin writes two OKF v0.2 bundles: `docs/product/prd/` for the PRD and
`docs/product/roadmap/` for the roadmap. One page holds one requirement or one
work item, each relationship is a typed field, and a Python command does the
exact work. The design is
`docs/superpowers/specs/2026-09-20-prd-okf-graph-design.md`.

### Breaking

- The PRD and the roadmap are directories, not files. `docs/product/prd.md` and
  `docs/product/roadmap.md` become `docs/product/archive/prd-v3.md` and
  `roadmap-v3.md`.
- `/prd:migrate` does the change. It scans the v3 files, takes a type map from
  the user, builds the new tree in a temporary directory, asserts five
  properties on it, and only then moves it. No ID and no trace is lost.
- Each skill stops when it finds `docs/product/prd.md` and no
  `docs/product/prd/index.md`. It recommends `/prd:migrate`.
- The arc plugin reads the v3 paths. It stops reading the PRD of a repository
  that migrates, until its own change lands. arc is in another repository.

### Added

- `schema/product.yaml`, one LinkML schema for the PRD bundle and the roadmap
  bundle, and the generated `schema/product.schema.json`, written by
  linkml 1.11.1. `requirements-dev.txt` holds that pin, and both
  `scripts/gen-schema.sh` and the CI workflow read it from there.
- `scripts/prd.py` with `init`, `new`, `resolve`, `list`, `check`, `regen`,
  `hash`, `drift`, and `state`.
- `check --bundle <name>` answers rules E1 to E3 only, and prints one
  `SKIP: <rule>` line for each rule it does not run. A rule that cannot run
  must not read as a rule that passed.
- Warning W1 comes at 100 lines or at 600 words. A long block on one line
  does not pass the line count (D34).
- A pytest suite in `tests/` and the CI workflow `.github/workflows/prd.yml`.
- The `google-style` skill, vendored from a private repository of the author at `e799832`. Its
  description is limited to PRD and roadmap text. Every skill and agent that
  writes document text reads it first, and "Writing style" in
  `skills/shared/bundle-schema.md` tells how it applies to a PRD and a roadmap.
  The legacy migration writes merged text in this style. A skill restyles only
  the text it writes or changes, so a style edit gives no false drift.
  `tests/test_writing_style.py` fails if a skill or agent stops loading it.
- `prd.py migrate` with `--scan`, `--map`, `--dry-run`, the main run, and
  `--finish`. `--scan` reports the shapes it finds and the recipe vote,
  `--map` takes the type map, `--dry-run` builds the tree and throws it away,
  the main run asserts the five properties, moves the tree, and archives
  the v3 files, and `--finish` stores the hashes after the skill step.
- The skills `/prd:tasks-identify` and `/prd:migrate`.
- `skills/shared/bundle-schema.md` and `skills/shared/roadmap-model.md`, the
  two documents that hold the page format, the node types, the relationships,
  the states, and the status tables.
- The static skill tests: each skill names the pages it writes, holds the Bash
  grants it needs, and carries the v3 guard.
- The migration golden manifest and the three shape fixtures.
- The GitHub round trip: `prd.py github plan`, `github apply`, and
  `github pull`. `plan` is a pure function of the roadmap pages and one
  snapshot of the GitHub API, so it prints a change set and writes nothing.
  `apply` runs the change set and writes the number, the node ID, the URL, and
  the `pushed_hash` back on each page. It writes a value into `synced` only
  after it sent that value. `pull` reads GitHub back: a push-only field that
  differs is reported, never taken, and a state that a person changed in the
  Project goes through `prd.py state`, so the Event log stays complete.
- `apply` sends each of the nine values that the `pushed_hash` covers: the
  title, the body, the type, the parent, the blockers, the milestone, the two
  planned dates, and the labels. A new issue goes onto the Project with the
  Status of its page and the person who owns it.
- An issue that a person closed reads as `done`, or as `cancelled` when it
  closed as not planned, in `plan` and in `pull` alike.
- `github plan --keep <ID>` and `github apply --keep <ID>` send the values of
  a page over an edit that a person made in GitHub.
- `github pull --adopt` makes a page in `backlog` for an issue on the Project
  that no page names. An issue that is not on the Project is not roadmap work.
- An organization repository gets issue types when the token has the
  `admin:org` scope. Other repositories, and other tokens, get the labels
  `type:epic`, `type:feature`, `type:story`, and `type:task`.
- `github plan`, `github apply --dry-run`, and `github pull` take `--snapshot
  <file>`, which reads a recorded API snapshot. The whole test suite runs on
  recorded snapshots, so no test calls GitHub.
- `scripts/github_probe.py` answers the five GitHub questions that no source
  tested: the Status option IDs, a `blockedBy` cycle, the sub-issue limits, the
  login of the person who moved a card, and the login of the person who closed
  an issue. Until the probe runs, the code takes the safe path for each one
  (D37). The probe refuses to run without `--confirm`. It also prints the
  calls that no test sent to GitHub, as a list to run by hand on a test
  Project.
- `/prd:roadmap-sync` drives three parts: the round trip, `drift --all`, and the
  evidence scan for an item that GitHub does not hold. It asks the user before
  every apply.

- The agent layer: phase 4 of the design spec. `prd.py claim`, `heartbeat`,
  `release`, and `expire` hold one work item under a lease. The lock covers
  one working tree, so between clones git is the check: two claims change the
  same lines and the second push gets a conflict.
- `prd.py ready` lists the items in `ready` that no live claim holds, in the
  order of the milestone date and then the ID. An item with no milestone, or
  with a milestone that has no date, comes last.
- `prd.py run-checks` runs the declared check of each acceptance criterion and
  writes one Run page. A check is an argv list and the script starts no shell.
  A criterion with no check gets the result `not-checked`, which is an entry
  with no `exit_code`. The exit code of the command is the verdict: 0 when
  no check failed, 1 when one failed. A run in which no check ran gets the
  outcome `not-checked`, not `passed`.
- `prd.py new --discovered-from <ID>` writes the `discovered_from` path from
  an ID, for the work that an agent finds.
- `/prd:checks-declare` records the check of each criterion of one story, with
  the login of the person who declares it. Rule E8 refuses a check that has no
  `check_declared_by: human:<login>`, because a check runs code on the machine
  of the user.
- `/prd:work` gives the protocol for one agent and one item: claim, read the
  item and its links only, work, run the checks, review, release. A person
  sets `done`.

- A page with frontmatter that does not parse gives the `E1` finding in
  `check`, and an exit-1 message in `regen` and `drift`, never a traceback.
  `new` refuses a `--set` of `state`, `drifted`, or an actual date, refuses
  `--link includes=` and `--link traces=`, and checks the new page against
  the schema before it writes anything. A usage mistake (an unknown type, a
  bad actor string, a missing `--actor`) exits 2. A lock file that is still
  being written does not read as stale.
- Rule E10 and `regen --check` read the same comparison, so they give the same
  answer for a table.
- A page that does not read and a trace target that is deleted both exit 1.
- `list --where` needs a key and a value. A `--where` with no `=` exits 2.
- A state that leaves `done` clears the actual end date.
- The Event line takes the shape of the spec.
- The hash drops the `# <id>` heading only. It keeps every other heading.
- The limit of the page writer is written down: it rewrites the frontmatter,
  and it does not rewrite the body.

### Removed

- `skills/shared/prd-schema.md` and `skills/shared/roadmap-table-schema.md`.
  The two documents above replace them.
