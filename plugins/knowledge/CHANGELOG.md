# Changelog

## 2.3.13

- Setup names the link and the action when a link in the graph folders stops it: a link that leads to no file or folder, or a bundle folder that holds only links.
  `knowledge_graph.py init` gives the same errors.

## 2.3.12

- Plugin scripts start in the plugin folder and work in the project folder.
  
  - A script stops with an error when it starts in the plugin folder and the shell gives no `PWD`.

## 2.3.11

- Setup writes its block only into the real `CLAUDE.md` of the project, or into the `AGENTS.md` or other `CLAUDE.md` of the project that `CLAUDE.md` links to. For each other link, setup stops this step and names the file. Put the real file in its place and run setup again. Setup does each check before it writes the first file, so a setup that stops leaves no file.

## 2.3.10

- Plugin scripts start in the plugin folder and work in the project folder.
  A script stops with an error when it starts in the plugin folder and the shell gives no `PWD`.

## 2.3.9

- `/knowledge:ask` and `/knowledge:ponder` now follow links from one local graph to another, for example from a decision to the requirement that it serves. Before, the link walk of `kq.py near` stopped at the edge of each graph. You configure nothing: `.claude/knowledge.json` already gives the folder of each graph name.
  - `near` follows `<graph>:/<path>.md` in the frontmatter or the text, a relative Markdown link, and a frontmatter `resource` with a path from the project root.
  - The output has the same form and the same size limits, so linked pages of another graph can take the place of other pages. A mission of mission-control that reads near a page also gets them.

## 2.3.8

- `docs/brain-studio.md` says that no page has a score. The decision judge of `sofa` reads no score: it trusts the pages that an owner role writes, and a `knowledge` page needs a confirmation by a person or the ID of a decision.

## 2.3.7

- Section 9 of the brain standard names `scripts/plugin_finder.py` as the script that finds another plugin, and gives the meaning of its exit codes. Before, it named `probe-plugin.sh`, which no plugin runs now (PLAN-STORY-937).

## 2.3.6

- The knowledge hook now checks a page on Windows when Claude Code gives the path as `C:\...`, and when `PATH` has no `jq` and no `python3` that works. Before, the hook said nothing in these cases (PLAN-STORY-937).
  
  - The hook reads its input and writes its notes with `jq`, then `python3`, then `uv`. A `jq` that writes CRLF also works.
  - The hook starts `uv` in the folder of the plugin, so a `.venv`, a `.python-version` or a `uv` setting of your project does not select its Python.
  - The new script `scripts/plugin_finder.py` finds the root of another plugin with no `bash` and no `python3` on `PATH`. When it finds none, it prints each place that it read and why. The knowledge plugin uses its search, and the order of the places does not change. A place that cannot be read no longer stops the search.

## 2.3.5

- The README and the texts of the session-start hook and the stop hook say that a step that adds a batch of person pages that a person confirmed, for example step 6 of `/sofa:setup`, can also save to the branch of the knowledge graph. The step first runs `knowledge_branch.py begin` and asks to keep or to drop older changes. Only the texts change: the hooks still save nothing.

## 2.3.4

- When no person can answer, `knowledge:learn` and `knowledge:forget` ask no question about a GitHub issue and open no issue. When the run wrote a Report entry, the skills end their last message with the title and the full body of the issue, so that the caller can give them to a person. The 2 questions for a person do not change. The brain standard (section 10) states the rule.

## 2.3.3

- New skill `/knowledge:judging-altitude <decision or fact>`. It decides the altitude of 1 decision: the level where it is recorded (PRD, domain model, ADR, system design, spec, code, or general knowledge), and gives the scope, the reach and the weight behind the verdict. A technical choice is an ADR only when it has reach (parts outside its owner must obey it or depend on it) and weight (it is expensive to undo, or a stated goal fails without it). The skill writes nothing, and no other skill calls it yet.

## 2.3.2

- `knowledge:ask` and `knowledge:ponder` now read the graphs of the checkout of the current folder, also when `CLAUDE_PROJECT_DIR` names another checkout. Before, after `EnterWorktree` or a `cd` to a second checkout, they answered from the pages of the first checkout. When the checkout of the current folder has no `.claude/knowledge.json`, they read the project of `CLAUDE_PROJECT_DIR`, as before. To read the first checkout, run the skill with the current folder in it.
  
  When `.claude/knowledge.json` names a graph whose folder is not in the checkout, `kq.py` prints a `SKIP:` line to standard error, and the reader names that gap. The exit code stays 0.

## 2.3.1

- `kq.py page` prints more text of 1 page after a search hit. `kq.py page NODE --section HEADING` prints the full body of 1 section, cut at 4,000 characters of passage text. `kq.py page NODE --all` prints the whole page, cut at 12,000 characters of passage text. Headings are not in the count. The letters and the digits of HEADING are enough to find the section, so a caller types no character that a shell can run. A cut output says that it is cut. The output of `find` and `near` does not change (PLAN-STORY-1232).
- `/knowledge:ask` can fetch at most 2 times for 1 question, and `/knowledge:ponder` at most 3 times, when the printed text of a page stops before the fact.

## 2.3.0

- The generic knowledge graph can live on its own branch (`context/knowledge`), with no pull request for each learn. `/knowledge:setup` asks where to keep the graph, and for the branch it moves the graph: it pushes the branch, stops tracking the graph files, adds the ignore lines, and writes the key `branch` in `.claude/knowledge.json`. The person commits and merges that change. `/knowledge:learn` and `/knowledge:forget` save their changes to the branch as their last step, and ask first about changes that no learn saved. New hooks: the session start recommends `/knowledge:setup` until the person chooses, and syncs the copy of the graph; `EnterWorktree` makes the copy in a new worktree; the stop hook tells the session about changes that no learn saved. `CC_PLUGINS_KNOWLEDGE_KNOWLEDGE_BRANCH_ENABLED=0` turns these hooks off. `registry.add` now keeps the other keys of an entry.

## 2.2.52

- The benchmark reads the saved session time of Claude Code 2.1.353, as it does for 2.1.323 and 2.1.325. Before, each attempt with 2.1.353 failed with `answer_duration_unavailable`. Another version still has no time when its session has a saved state.

## 2.2.51

- `benchmark.py run-stability` goes on when an attempt reaches the time limit of 30 minutes, or when the runner cannot save or measure its records. It records a failed attempt, writes the error to `attempt-error.txt` in the folder of the attempt, and stops after 3 failed attempts in a row. `run-real` still stops at the first such attempt.

## 2.2.50

- The benchmark runner can measure how stable each question of a private set is, and make a new set of the stable questions.
  
  - `benchmark.py run-stability --set <set folder>` asks each question of both parts 5 times with each reader. `plan --set <set folder> --stability` prints its counts and starts no model.
  - `benchmark_report.py <output folder> --stability-summary <file>` writes `true`, `false` or `null` for each run, and no question or answer text.
  - `benchmark.py select-stable` writes a new set of questions that have the expected answer in each run. It starts no model.
  - A set file can have `schema_version` 2. It then names an archive of its graphs, and `run-real` stages the graphs from that archive.
  - The fault for a quote that is not in its page gives the question ID and the place of the evidence, and no longer the text of the quote.

## 2.2.49

- The benchmark runner can measure `knowledge:ask` and `knowledge:ponder` on the local graphs of your own repository. `evals/benchmark.py run-real --set <set folder> --part development|final` reads a private set of questions, checks it, and gives the reader only the graph folders and the registry of 1 commit. `--repo` names the repository of the graphs. `plan --set <set folder> --part <part>` prints the counts and starts no model.
- `evals/benchmark_report.py <output folder> --private-summary <file>` writes the counts and the medians of such a run, with no text of a question or an answer.
- A set and its results stay in your repository. The plugin holds no real question, answer or result. The synthetic sets do not change.

## 2.2.48

Security: the skill that opens a public issue in `ai-advanced-futures/cc-plugins` says that only the person in the session gives the 2 yes answers. A `gh` login, a GitHub App or another session is not that person (STORY-309).

`knowledge:learn` links each page of a source run from the Source page, in a new section `## Pages from this source`. After a learn run, `knowledge_graph.py check` gives no G4 warning for these pages (STORY-352).

`SourceKind` has the new value `note`, for a short note that a person wrote (a meeting note, a chat note, or a memo). Learn sets `source_kind` on each Source page that it makes, when a value fits the raw file. When a learned answer answers an OpenQuestion page, learn sets the page `status: stable` (answered) and links it to the Synthesis page.

## 2.2.47

`knowledge_graph.py set` and `new --set` keep the value of a single-text key (`title`, `description`, `resource`, `source_published`, `stale_after` and the other text slots) as typed, with the end spaces removed. A date, a text with `: ` or `#`, and a text that starts with `[`, `-`, `*`, `!`, `@` or `{` no longer stop the command or lose a part. A quoted value now keeps its quote marks: `description='quoted'` writes `'quoted'`. To write a text with no quote marks, give it with no quote marks. A list or a map reads as before, and a date or a time in it stays the text given (STORY-50).

## 2.2.46

`docs/brain-studio.md` has no `Version` column now. The version PR writes a version only in the files of the plugin that it bumps, so the versions of the other plugins on this page were old, and the row of `mission-control` stopped the version PR. Read the version of a plugin in its `plugin.json` or with `claude plugin list`.

## 2.2.45

### Fixed

- The hook runs its inline Python with a safe path, so a file such as `json.py` in the project folder is not loaded. What you change: nothing (PLAN-STORY-1017).

## 2.2.44

### Changed

- New command `knowledge.py brain-save <set|unlink|remove|log> --root <root> --graph <graph> [--remote] -- <arguments>`: it finds the save code of the graph and runs 1 of its write commands. Another word than these 4 stops with exit 2. `forget-plan`, `remote-checkout` and `remote-publish` also take `--root` after the command name, and `remote-publish --body-file -` reads the pull request body from standard input (STORY-299).
- `knowledge:learn` grants only the commands of its steps: `git rev-parse --show-toplevel`, `knowledge_graph.py`, `knowledge.py brain-save set`, `remote-checkout`, `remote-publish`, `cp`, `mkdir -p` and `ls` (it lists `raw/` for the empty input). It no longer grants `uv run *`, `git *`, `test *` or `mkdir *`. A step that ran another command now gets a permission prompt. Learn Step 3.3 writes `verified` with `brain-save set` (STORY-299).
- `knowledge:forget` grants only `git rev-parse --show-toplevel` and the `MSYS_NO_PATHCONV=1` form of `knowledge.py forget-plan`, `brain-save unlink`, `brain-save remove`, `brain-save log`, `remote-checkout` and `remote-publish`. It no longer grants `uv run *`, `bash *` or `git *`, and it no longer runs the save code of another brain directly (STORY-299).
- The skill now says to run each command alone: a command joined with `;`, `&&`, `||` or `|`, or with `$(...)`, backticks or a redirect, no longer fits a grant, so Claude Code asks before it runs.
- The issue step sends the accepted body on standard input (`gh issue create --repo ai-advanced-futures/cc-plugins --body-file - <<'CC_PLUGINS_ISSUE_BODY_END'`), and the only gh grant is `gh issue create --repo ai-advanced-futures/cc-plugins *`.

## 2.2.43

### Changed

- When a page write is refused because the page or its folder is a link to a place outside the graph root, the error now ends with "Remove or change the link in the path of this page, so that the page resolves inside the graph root." It no longer says "Run the command again." or gives a regen command, because a new run fails the same way (PLAN-STORY-978).

## 2.2.42

### Fixed

- A page write makes its temporary file with a name that no one can guess, and it stops with an error when the page or its folder is a link to a place outside the graph root (STORY-215, issue 814). Before, a link at the page or at the temporary name could change a file outside the graph.

## 2.2.41

### Changed

- The hook no longer runs after a Bash command. A save-script run regenerates the graph itself. A page that a shell command changes (for example `sed`), or that a save-script run changes, gets no hook check. CI and the learn skill check it. The matcher of the hook is `Write|Edit` (ADR-0028, PLAN-STORY-810). The change list `<git dir>/knowledge-changed` and the switch `KNOWLEDGE_NO_CHANGE_LIST` are removed, because no reader is left. Update knowledge, then reload each session.

## 2.2.40

### Changed

- Each write of the generic graph makes 1 entry file in `log/` (`log/<YYYY-MM-DD>/<HHMMSS>-<4 hex>.md`, ADR-0041, PLAN-STORY-925). `log.md` keeps the older entries, and no write changes it. So 2 open PRs that each write an entry do not conflict in `log.md`. `knowledge_graph.py log` with no OPERATION lists the log, newest first (`--since`, `--limit`). The new rule `K-log-entry` checks the entry files of each bundle. Update knowledge, then reload each session.

## 2.2.39

### Removed

- The `walk` subcommand of `knowledge.py` and the `knowledge:neighbor-judge` agent (PLAN-STORY-909, D-10932). `knowledge:ask` and `knowledge:ponder` have not used them since 2.0.0 (ADR-0014). A run of `knowledge.py walk` now exits 2, and an agent call of `knowledge:neighbor-judge` finds no agent. Use `/knowledge:ask`, `/knowledge:ponder`, or `kq.py find` and `kq.py near` in their place.

## 2.2.38

- The `mission-control` row of the Brain Studio plugin table names version 3.34.0.

## 2.2.37

- The general check and `regen --check` read a file with CRLF line ends the same as a file with LF line ends, so a Windows checkout passes `K-links-tsv` and the `K-fresh` of knowledge. Each write of the save code gives LF, also `log.md`, and a write on a CRLF page gives no mixed line ends. The writes of `log.md`, the registry, the walk state, the remote stamp and the change list retry a short file lock. (STORY-182)
- The new rule `K-eol` (WARN) says when a bundle has `.md` or `.tsv` files with CRLF line ends. The new command `knowledge.py eol` rewrites these files to LF and adds `eol=lf` lines for the local bundles to `.gitattributes`. `eol --check` changes nothing and exits 1 when `eol` would change something. Setup runs `eol` before the checks. (STORY-182)

## 2.2.36

### Fixed

- The hook command puts the plugin root path in double quotes. Before, the hook failed when the path of the plugin folder held a space (PLAN-STORY-828).

## 2.2.35

### Changed

- Row 14 of the Brain Studio page: `brain_read.py constraints` of `mission-control` lists the accepted ADRs through `adr.py pages` of `architecture`. The `mission-control` row of the plugin table names version 3.33.0.

## 2.2.34

### Added

- `mission-control` is a brain. `BRAINS` of `scripts/knowledgelib/probe.py` holds the pair `mission-control` with `scripts/mission_graph.py`, so the general check accepts the manifest of the `mission` graph. The Brain Studio page lists the plugin.

### Changed

- The Brain Studio page has 2 journey rows for `mission-control`. It reads the `architecture` and `knowledge` graphs. Its proposals reach those graphs only when a person says yes.

## 2.2.33

### Added

- An Entity page can have the kind `software` or `product` (PLAN-STORY-763). A graph that uses a new kind needs this version: an older version of the plugin gives G1 for that page.

## 2.2.31

### Added

- A manifest can name fields in the new optional key `relative_links` (PLAN-STORY-757). In those fields, a value with no leading `/` (`x.md`, `./x.md`, `../x.md`, or a path from the bundle root) that names a file of the bundle is a link for `knowledge.py neighbors` and `walk`. The general check, `forget` and the regeneration do not read it. A value that is not a list of text is a `K-manifest` ERROR. An older knowledge version ignores the key.

## 2.2.29

### Changed

- The readers and the general check do not take a file in the `log/` folder of a bundle as a page (STORY-109, ADR-0041). The standard names the `log/` folder.
- Update product and knowledge together, then reload each session. An older plugin gives errors on a bundle with a `log/` folder.

## 2.2.27

### Fixed

- On Windows, the plugin finds an installed brain with no `bash` and no `python3`, and reads the `C:\`, `C:/` and `/c/` path forms of `installPath`, `projectPath` and `CLAUDE_CONFIG_DIR`. Before, K-fresh gave an ERROR or "not installed", and the hook stopped each write (STORY-180, public issues 1, 3, 4, 5, 14, 16). The finder is now Python code in `knowledgelib/probe.py`, in the order of `probe-plugin.sh`; the cache walk takes the folders in name order. A miss line of K-fresh, `brain-check`, `brain-root` and `forget` now names the places that the finder read and why each gave no plugin.

## 2.2.26

### Fixed

- `knowledge:learn` and `knowledge:forget` give the registry name of each changed graph to the checks, and say what a `not in the registry` line means (PLAN-STORY-908).

## 2.2.23

### Fixed

- `/knowledge:forget` works in Git Bash on Windows (PLAN-STORY-890). Each `forget-plan`, `brain-root` and save-code command starts with `MSYS_NO_PATHCONV=1`, so Git Bash does not change an argument that starts with `/`, such as the link value of `unlink`. The skill grants `Bash(MSYS_NO_PATHCONV=1 uv run *)`. `remove` and `unlink` get the page stem as the key (`TERM-17`, not `/terms/TERM-17.md`), because the stem is the only key form that each brain reads.
- New stop: `STOP the stem <stem> names <n> pages of the graph <graph>: ...`. forget stops when the stem of a page to remove or unlink is the stem of another page of its graph, because the save code takes the first page with that stem. Rename 1 of the 2 pages, then run forget again.

## 2.2.22

### Added

- `body --replace --old-file PATH` replaces 1 exact string of a page. 0 or 2 or more places exit 2 and change no byte. (PLAN-STORY-879)

## 2.2.20

### Fixed

- The knowledge hook no longer blocks a tool call when `uv` is not on `PATH` and the system `python3` is older than 3.11 (STORY-58). It looks for `uv` in the usual install folders (`~/.local/bin`, `~/.cargo/bin`, `/opt/homebrew/bin`, `/usr/local/bin`, or the folders of `BRAIN_UV_PATHS`), then for a `python3` 3.11 or newer with `pyyaml` and `jsonschema`. When it finds none, it runs no step, shows 1 setup line (install `uv` or put its folder on `PATH`), and exits 0. `KNOWLEDGE_PYTHON` still wins.

## 2.2.18

### Fixed

- `/knowledge:ask` and `/knowledge:ponder` put the `kq.py` path in quotes, so they work when the plugin path has a space (PLAN-STORY-923).

## 2.2.12

### Fixed

- `/knowledge:learn` works in Git Bash on Windows (PLAN-STORY-738). Git Bash changes an argument that starts with `/` into a Windows path before `uv.exe` starts. The save code now reads a key or a link target with no `/` at the start: `index.md` is `/index.md`, and `<graph>:<path>` is `<graph>:/<path>`. Learn writes these forms. A key or a target that starts with a drive (`C:/`) gives a usage error that names Git Bash.
- Learn, setup, forget and checking write each command in full, with the script path and the git root in double quotes. They keep no command in a variable (`G`, `K`, `S`, `ROOT`), so a space in a path and zsh no longer break a command.
- The learn guard is `regen --check`. On exit 2 it shows the real error text (no graph, or a root that does not match the registry), not a fixed "no knowledge graph" line.
- Learn now gets the 2 checks 1 time, in Step 5 (`knowledge:checking`), and not after each call, because the hook does not run for a quoted script path. `regen` still runs after each write.
- `knowledge:checking` grants the quoted and the unquoted form of its 2 commands.
## 2.2.9

- The hook shows each `ERROR`, `WARN` and `SKIP` line of a changed page, and 1 count line for each rule and level of the other pages (`<rule> errors|warnings|SKIP lines on pages that did not change: <N>.`). An error on a page that did not change no longer stops the command. A line that names no page shows 1 time in a session. Both checks run each time. (STORY-20)

## 2.2.8

### Fixed

- Use `AskUserQuestion` for setup, save, removal, and public-issue confirmations.

## 2.2.7

- K-link resolves a relative body link only from the folder of its page. The `id_folders` fallback now applies only to a 1-part path (`/<id>.md`, `<graph>:/<id>.md`). A path with a folder part (`/entities/gamma.md`) must be at its path. (PLAN-STORY-762)
- K-link reads the key link `[[key]]`, `[[key|text]]` and `[[key#part]]`. The key resolves as a slug in a folder of `id_folders`, then as the alias of 1 page. A key link in a fenced code block or a code span is not a link. (PLAN-STORY-762)
- A body K-link finding gives the line of the written link and the written form: `body: <link> does not resolve`, with the reason when there is one.
- G4, K-link, `navigate` and `forget` use 1 resolver for body links, so G4 counts each link that K-link passes, also `[[key]]` links.
- New stops of the general check: K-link now gives an ERROR for (1) a relative link that resolved only by its file name in another folder, (2) a path with a folder part that resolved only by its file name, (3) a key link that does not resolve, or whose alias names more than 1 page, and (4) a `[[...]]` text out of a code part that is not meant as a link. What you change: fix the link path, write `/<id>.md` for a page that can move between `id_folders`, or put the `[[...]]` text in a code span.
- `/knowledge:learn` tells you to write a link to another page of the graph as a relative Markdown link.

## 2.2.6

- `knowledge_graph.py body KEY --section HEADING --file PATH` replaces 1 section of a page: from the heading line to the next heading line of the same or a higher level. A missing or a repeated heading exits 2 with the reason, and the page keeps each byte. `/knowledge:learn` names it, and has a Report form for a direct edit with no failed command. `body` without `--section` does not change. (PLAN-STORY-761)

## 2.2.5

- `/knowledge:learn` saves the source of a claude.ai artifact link with the Artifact tool or a claude-artifacts connector, and records its URL, its version and its viewer edits in a raw file. With no such tool, it stops and saves nothing. (PLAN-STORY-742)

## 2.2.4

- Each command hook has a switch, `CC_PLUGINS_KNOWLEDGE_KNOWLEDGE_HOOK_ENABLED`: set it to `0` in the `env` of the project settings to turn the hook off. The README lists the switches.

## 2.2.3

- A write to a remote graph runs K-fresh with the install of the project, not the newest cache folder. `remote-checkout` and `remote-publish` read the installs that Claude Code recorded for the project of the user. With no recorded install and no home install, K-fresh gives `SKIP` and the write goes on (PLAN-STORY-846).

## 2.2.2

- K-fresh of the knowledge check now runs the copy of a brain plugin that is installed for the project (an install of local or project scope, then of user scope, from `installed_plugins.json`), not the newest folder of the plugin cache. With no install for the project, K-fresh gives `SKIP: K-fresh (no installed <plugin> for this project)`. `scripts/probe-plugin.sh` gets the options `--project <dir>` and `--no-cache`; a call with no option finds a plugin as before (PLAN-STORY-800).

## 2.2.1

- A brain manifest can set its own `K-size` limit with the optional field `size_limit: {lines: <n>, words: <n>}` (ADR-0029, PLAN-STORY-809). The general check uses it, and 100 lines and 600 words when the manifest sets none.
- A wrong `size_limit` is a `K-manifest` ERROR: `size_limit must hold lines and words, each a whole number above 0`. Correct the value, or remove the key.
- The `K-size` warning now names the limit of the graph: `the page has <n> lines and <n> words, and this graph allows fewer than <L> lines and fewer than <W> words.`

## 2.2.0

- The router files (`CLAUDE.md`) of the plugin move their long reference text into reference files beside them. No behavior changes.

## 2.1.2

- The hook finds the root of a Bash command from the `cwd` of the hook input, and uses `CLAUDE_PROJECT_DIR` only when the input has no `cwd`. In a worktree session, the hook now checks the graph of the worktree, and takes the change list of the worktree.
- In a worktree session, the hook now exits 2 when the graph of the worktree has an error, where it checked the main checkout before. Correct the page in the worktree, then run the command again.

## 2.1.1

- Add `docs/brain-studio.md`: what the Brain Studio is, its members, the hand-offs between them, and how `sofa` uses the brains. No code changes.

## 2.1.0

- `value-ip` is a known brain: `knowledgelib/probe.py` has the pair `("value-ip", "scripts/vip_graph.py")`, so the general check accepts the manifest of the value-ip graph.

## 2.0.0

- Make `knowledge:ask` the bounded local search with one Sonnet reader, page citations, and relevant context.
- Replace `knowledge:ponder` with a local search and link walk based on the saved `search-then-walk-1` prompt, with citations and fuller context. Remove the draft `knowledge:ask-fast` command.
- Keep other brain callers unchanged. Both readers exclude remote graphs and do not apply supplied start nodes or neighbor filters. Ponder reports requests that require these features as unsupported, with no page-by-page fallback.
- Register the adapted ponder as `search-then-walk-3`. Preserve the earlier page-by-page benchmark as historical results; the replacement needs its own measurements.
- Retire the legacy walk-state evaluator before it starts model sessions. Keep the shared walk API and neighbor judge for direct callers.
- Keep only `find` and `near` in the local search code. Exclude remote registry entries explicitly and keep the read cache private.
- Add synthetic 50-, 120-, and 340-page native evaluation datasets and an explicit benchmark runner with checked model IDs and separate answer and grading measurements.
- Grade benchmark answers with three separate Claude sessions. Keep each raw reply and reject invalid grading records instead of treating them as wrong answers.

## 1.8.0

### Added
- A new skill, `/knowledge:ask-fast <question>`: a fast ask for the local graphs. The script `scripts/kq.py` searches the graphs with the words of the question before the model starts (`find`). A Sonnet sub-agent (`knowledge:reader-s`, `context: fork`) searches again with the words of the graph, runs one walk from the answer page (`near`), and writes the answer with 8 to 10 context lines. `/knowledge:ask` does not change.
- `scripts/kq.py` (standard library only) and its settings file `scripts/kq.json`. The skill uses the commands `find` and `near`. The script writes no file in the project: its page cache goes to the temporary folder, or to the folder that `KQ_CACHE` names, and `KQ_CACHE=off` stops it.
- Limits of `ask-fast`: it reads only the local graphs of `.claude/knowledge.json` (not a graph in another repository), it takes no start nodes from the ask skill of a brain, it names no page path in the answer, and it offers no `knowledge:learn` step.
- `eval/kq_fixture.py` builds a synthetic graph of 12 pages, and `eval/kq-questions.yaml` holds 6 questions for it. Each name, date and number in them is invented. `tests/test_kq.py` tests `kq.py`, the skill and the agent on that graph with no model call.

## 1.7.0

### Added
- The general check has a new rule, `K-cite` (WARN; `--strict` gives exit 1). It reads the pages of the folders in the new optional manifest key `cite_folders`, and it warns on 2 classes of text: a line citation with no commit in its sentence (a path and a line such as `file.py:12`, prose such as `line 12` or `lines 3-5`, and a backticked `:12`), and a PR or issue state next to a number (for example `open`, `not on main`, `not merged`, a draft PR) with no date and no commit in its sentence. A graph with no `cite_folders` key, a `null` value, or an empty list gets no `K-cite` warning. A `cite_folders` value that is not a list of strings, or a folder that is not in `id_folders`, gives a `K-manifest` error. The save code keeps the key and never writes it. Sections 6 and 9 of the brain standard say this (STORY-426).
- The hook keeps each `K-cite` warning only for a changed page, as it does for `K-size`, and it adds the line `K-cite warnings on pages that did not change: <N>.` for the others.

## 1.6.1

### Fixed
- `knowledge.py brain-check` ended with a traceback (`TypeError: unhashable type`) and no `SKIP` line when the `plugin` or the `save_code` of a manifest was a list or a map, and the check of each later graph did not run. Now it tests that each of the 2 values is text before it puts the pair in the set. A value that is not text (a list, a map, `null`, a number) gives the line `SKIP: brain-check (<graph>: the <field> of manifest.md is not text: <value>)` and exit 1, and the run goes on with the next graph. The general check keeps its `K-manifest` error for the same manifest (STORY-318).

## 1.6.0

### Added
- A local registry entry can have `"git": false`: git does not keep its folder, so a new clone has no folder until the person runs the setup skill of that brain. `knowledge.py check` gives a `WARN` `K-registry` for such an entry with an absent folder (before, an `ERROR`), and the text gives the steps to fix it. A link into such a graph that does not resolve in that clone gives a `SKIP` `K-link` (before, an `ERROR`). An entry with no `git` key acts as before. A `git` value that is not `true` or `false` is a usage error (exit 2). Sections 5 and 9 of the brain standard say this (STORY-257).
- `ux-hci-design` is a known brain: `knowledgelib/probe.py` has the pair `("ux-hci-design", "scripts/ux_graph.py")`.

## 1.5.4

### Changed
- The issue offer of `knowledge:learn` and `knowledge:forget` shows the full issue body, asks a second question that says that `ai-advanced-futures/cc-plugins` is public, and opens the issue only after a yes to the second question (STORY-286). Before, it opened the issue after the first yes, which was to the offer and not to the text. Section 10 of the brain standard says the two steps, and `knowledge:learn` says that the report file holds only the body that the person accepted.

## 1.5.3

### Changed
- The hidden skill `knowledge:checking` grants only its 2 check commands and `git rev-parse`. Before, it granted the whole shell, and each skill that called it kept the whole shell after the check.
- New: `knowledge.py brain-check --graph <graph>` runs the check of the save code of each named graph. `brain-check` and `check` take `--root` after the command name too (STORY-282).

## 1.5.2

### Changed
- `probe-plugin.sh` finds another plugin in the Claude config folder: `$CLAUDE_CONFIG_DIR` when it is set, else `~/.claude`. Before, a session with the variable set found no install of another plugin, and the step that needed it gave no result and no error (STORY-281).
- `install_place` reads the same folder.

## 1.5.1

### Changed
- `BRAINS` of `knowledgelib/probe.py` has the pair `business-case` with `scripts/bc_graph.py`, so the manifest check, `K-fresh`, `forget` and the remote save code accept the graph `business-case` (STORY-89). Before, `knowledge.py check` of that graph gave the `K-manifest` ERROR "is not the pair of a known brain".

## 1.5.0

### Changed
- The plugin finder does not take a plugin from the `.claude/plugins/` folder of the project (STORY-202).
- New: `knowledge.py brain-root --graph <graph>` prints the root of the brain of a graph. The skills `checking` and `forget` use it.
- The manifest, the check `K-fresh`, `forget` and the remote save code refuse a plugin name or a `save_code` path that is not the pair of a known brain.

## 1.4.11

### Fixed
- `knowledge.py` and `knowledge_graph.py` accept the Git Bash form of `--root` on Windows (`/c/x`, also `/cygdrive/c/x`), and a drive path with `/` or `\`. Windows Python read `/c/x` as the folder `c` on the current drive, so `resolve /index.md` said that the graph is not in `.claude/knowledge.json`.
- When `.claude/knowledge.json` does not exist at the root, the message says `the root does not match a path in .claude/knowledge.json`, and names the file and the `--root` as given. It does not say that the graph is missing.

## 1.4.10

### Fixed
- The save code tries a read or a write of a file again when a short file lock stops it, as an antivirus or an indexer does on Windows (errno 13 or 22, or Windows error 32 or 33): 5 tries in 1.5 seconds. Before, `link` could lose its write, and `body` stopped in regen with a traceback (public issues 1 and 2).
- A write goes to a temporary file in the same folder first, and then takes the place of the file. So a write that fails keeps the old file.
- When the last try fails, the command exits 1 with 1 line. A page write says that the page was not saved. A failed regen says which page is saved, which file failed, and gives the command `knowledge_graph.py --root "<root>" regen`.

## 1.4.9

### Changed
- `knowledge:ask` allows only its own commands. A run of `uv run` is allowed only for `${CLAUDE_PLUGIN_ROOT}/scripts/knowledge.py`, so `uv run python -c ...` and `uv run --with <package> ...` ask for approval. `mktemp` is allowed only with `-u`, so it makes no file. The walk state file is named by its path: the skill runs `printenv KNOWLEDGE_WALK_STATE` and writes the path it prints in each call, not the variable, because a command with a variable asks for approval. Tests of the skill check that each command of the skill text runs with no prompt, and that the commands above ask for one.

## 1.4.8

### Changed
- `knowledge:ask` writes each command in full in each Bash call, so it runs in zsh and in bash, and it writes no wrapper file and no helper file. The walk state template is `/tmp/knowledge-walk.XXXXXX`, so it works with the `mktemp` of macOS.

## 1.4.7

### Changed
- `knowledge:ask` reads each page and each manifest with the Read tool. Step 1, Step 2, and Step 3 get the path with `$K resolve`, then read that file with the Read tool, not with `cat`, `grep` or another shell command. A test of the skill fails when a step does not name the Read tool.

## 1.4.6

### Changed
- The tests and the docs name the job `knowledge` of the CI workflow `.github/workflows/ci.yml`. One workflow replaces the workflow file of this plugin. The plugin behavior does not change.

## 1.4.5

### Fixed
- The hook runs its steps only when a Bash command runs `knowledge_graph.py`. Before, any command that held the file name, even in a quoted text, started the steps. The hook now looks for the script in command position, and it removes each quoted span first. The hook also ignores a heredoc body and a `#` comment. The time of the check grows in line with the length of the command. A quoted script path, or a script path in a variable, does not start the hook.

## 1.4.4

### Changed
- The marketplace is now `cc-plugins`, in the public repository `ai-advanced-futures/cc-plugins`. The plugin ID is `knowledge@cc-plugins`. The homepage and the repository fields point at the public repository, and the install lines and the issue links name it. Install the plugins again from the new marketplace.

## 1.4.3

### Changed
- The schema `id` and prefix URLs of `base.yaml` and `knowledge.yaml` name the public repository, `cc-plugins`.

## 1.4.2

### Changed
- `knowledge:ask`: an answer that does not come from the walk, for example from a
  grep of the files, starts with the exact first line `not a graph walk: grep fallback`.
- `knowledge:neighbor-judge` has the tool `Read` only. Its steps read the current
  node and never search, so `Grep` and `Glob` are removed.

## 1.4.1

### Changed
- The hook runs its steps only when a file of the graph changed. A Bash command
  that runs `knowledge_graph.py` and changes no file (for example `check` or
  `resolve`) now gives no output and starts no step.
- The hook shows each `K-size` warning only for a page that changed in this
  call. It adds one line, `K-size warnings on pages that did not change: <N>.`,
  for the others. Each other `WARN` and `SKIP` line stays.
- `knowledge_graph.py` writes the change list `<git dir>/knowledge-changed`:
  the paths (relative to the git root) of each file that `new`, `set`, `body`,
  `link`, `unlink`, `remove`, `regen`, `log`, and `upgrade` write or delete.
  The hook takes the list with one `mv`. `KNOWLEDGE_NO_CHANGE_LIST=1` turns the
  list off. Outside a git repository there is no list and no error.
- When a Bash command leaves no change list (for example, `git` failed), the
  hook checks everything and shows every warning, as before 1.4.1. A run that
  changed no file leaves an empty list, and the hook then ends with no output.
- When `knowledge_graph.py` cannot write the change list, it prints one `WARN`
  line on stderr. The exit code does not change.
- A write that does not use the save code (for example `sed -i`) is not in the
  list. The hook still checks the file of an `Edit` or a `Write`.

## 1.4.0

### Added
- `knowledge_graph.py body KEY --file PATH [--append] [--by ACTOR]` writes the
  text of a page above its `LINKS` block. `--file -` reads standard input.
  With no `--append`, the text replaces the text above the block. With
  `--append`, the text goes after the current text, after one empty line.
  `body` keeps the frontmatter, writes `generated`, and lets `regen` write the
  block again. It exits 2 for empty text, a missing file, and text that holds a
  `LINKS` marker. It exits 1 when the key has no page. It changes a protected
  page, as `set` does.

### Fixed
- A key of `set`, `body`, `link`, `unlink`, `remove`, and `resolve` that leaves
  the bundle (`..`), or a page that is a symbolic link out of the bundle, now
  gives no page (exit 1). Before, `remove` could delete a file outside the
  bundle and `set` could change one.

### Changed
- The `learn` skill writes each page text with `body`. A direct edit, with its
  Report entry, is only for a change that no command of the save code can make.

## 1.3.1

### Changed
- `knowledge_graph.py link` now adds a full `sources` entry: `id` (the file
  name of the target with no `.md`), `resource`, `title`, and `last_modified`
  (the date of `generated.at` of the target). Before, the entry had only
  `resource`, so a footnote such as `[^2026-11-02-x]` did not match a source.
- `link` reads the target, as the `K-link` check does. When it cannot read the
  target (no file, no cache of a remote graph, or no `title` or `generated.at`),
  it exits 1 and writes nothing. Before, it wrote the entry anyway.
- A link path that leaves the bundle (`..`) or a symbolic link that leaves it
  is not a file of the graph. `link`, `resolve`, and the checks do not read it.
- `regen` escapes `\`, `[`, `]`, `<`, `>`, and the backtick in a title that it
  writes as the label of a markdown link (the `LINKS` blocks and the indexes).
- An entry with the same `resource` stays as it is. To repair an old entry that
  has only `resource`, run `unlink`, then `link`.

## 1.3.0

### Added
- `knowledge_graph.py new` has the option `--slug SLUG`. It names the page
  file. A slug that is not lowercase letters, digits, and single hyphens
  makes `new` exit with 2 and write nothing.

### Changed
- A Source page with a `resource` that starts with `raw/` now has the base
  name of its raw file. `raw/2026-11-02-x.pdf` gives `sources/2026-11-02-x.md`.
  Before, the slug came from the title. `--slug` wins over the base name.
- When the slug is taken or retired, `new` says to give `--slug` or another
  title.
- The `learn` skill links each page to the Source file name that `new` printed.
- A slug with a final newline is not valid. `new` refuses it, and the general
  check reports a page file with such a name.
- `new` refuses a page path that is a symbolic link (also a dangling one), and
  a type folder that is a symbolic link. Before, `new` could write through a
  dangling link to a file outside the repository.

## 1.2.1

### Changed
- The notes of 1.2.0 did not say this about `move`: when `AGENTS.md`, `raw/`,
  or `bundle/` of the graph is a symbolic link, or a folder in the path of the
  new folder is one, `move` refuses and changes nothing. `move` has done this
  since 1.2.0.

## 1.2.0

### Changed
- The default folder of the generic graph is now `docs/knowledge/`. It was
  `docs/wiki/`. A new graph is written to `docs/knowledge/bundle/`.
- A graph that is in `docs/wiki/` continues to work, because each command reads
  the path from `.claude/knowledge.json`.

### Added
- `knowledge_graph.py move --to <container>` moves `AGENTS.md`, `raw/`, and
  `bundle/` to a new folder, with no data loss, and undoes the move on an
  error.
- `/knowledge:setup` finds a graph in the old default folder `docs/wiki/` and
  offers to move it to `docs/knowledge/`.

## 1.1.3

### Changed
- The skill prompts and the `neighbor-judge` agent prompt are shorter. Each
  prohibition that stays now gives its reason. Duplicate rules are removed.
  The steps and the outputs of each skill stay the same.

## 1.1.2

### Fixed
- `knowledge:checking` runs one brain check for each pair of plugin and save
  code, not one for each graph. `prd` and `roadmap` share one check.
- Brain standard section 9: the hook starts for a Bash command that runs the
  save script, and uses the git root of the session folder.

## 1.1.1

### Changed
- The display name is now lowercase: `knowledge`.

## 1.1.0

### Changed
- Moved to ai-advanced-futures/cc-plugins. Install the plugin with
  `claude plugin install knowledge@cc-plugins`.

## 1.0.0

### Changed
- The `wiki` plugin is now `knowledge`. Remove `wiki` and install `knowledge`.
- `/wiki:setup` and `scaffolding-okf-wikis` are now `knowledge:setup`.
  `/wiki:ask` and `answering-from-okf-wikis` are now `knowledge:ask`.
  `/wiki:ingest` is now `knowledge:learn`.
- The plugin no longer copies `check_okf.py`, `check_links.py`,
  `regen_indexes.py`, and their tests into a project. The general check
  (`knowledge.py check`) replaces them.
- The registry entry `knowledge` in `.claude/knowledge.json` replaces
  `.claude/wiki.json`. `knowledge:setup` migrates an old wiki.

### Added
- The brain standard: `standard/brain-standard.md`.
- The base LinkML schema (`schema/base.yaml`) and the schema of the generic
  graph (`schema/knowledge.yaml`).
- `knowledge.py`: the registry, link resolution, the remote cache,
  navigation, the walk state of an ask, the general check, the forget plan,
  and writes to a remote graph.
- `knowledge_graph.py`: the save code of the generic graph.
- `knowledge:forget`, the hidden `knowledge:checking`, the Haiku agent
  `knowledge:neighbor-judge`, and the PostToolUse hook.
- The skills install: `skills/knowledge/`, built by
  `scripts/build-knowledge-skills.py`, with `knowledge-runtime` and one
  `knowledge-<skill>` for each skill. `probe-plugin.sh` also finds the
  `<brain>-runtime` skill of a skills install.
