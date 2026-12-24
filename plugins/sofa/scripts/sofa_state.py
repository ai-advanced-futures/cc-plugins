#!/usr/bin/env python3
# NOTES (moved from reference.md; a new note goes as a comment at its test case or function, not here)
# `sofa-state` and `sofa_state.py`: `sofa-state` is the program that each caller starts, by its path or through a symbolic link.
# It is a short entry.
# The store code is `sofa_state.py`, next to it.
# The entry runs that code in its own namespace, so a call and a load of `sofa-state` by its path (`SourceFileLoader`) give the names, the messages and the exit codes of `sofa_state.py`.
# Python compiles a script on each run, so the entry keeps the compiled code in `__pycache__` as a checked hash pyc (PEP 552): each run reads `sofa_state.py` and compares the hash of its bytes with the hash in the cache.
# A changed `sofa_state.py` thus never runs old code, also when the change keeps the size and the time of the file.
# The entry compiles the source when the cache is missing, is of another Python, or does not agree with the source, and it writes the cache again (a file of its own process, then 1 rename).
# It writes no cache with `PYTHONDONTWRITEBYTECODE` set, and a cache that cannot be written (a read-only folder) is not an error.
# Each part below that names `sofa-state` gives the behaviour of the code in `sofa_state.py`.
#
# `sofa-state`: the SQLite state store of the team (WAL mode, `.sofa/state.db` in the main folder by default, also when it runs in a worktree).
# An id is `D-` and 1 to 9 ASCII digits (`fullmatch`); `--id` refuses another form with exit 2, and only such ids count for the next id.
# `decision log` with no `--id` takes the next id in 1 write transaction (`BEGIN IMMEDIATE` before each read), and prints the id.
# The next id is the highest `D-<n>` of the store plus 1 (`next_decision_id`, 3 digits at least): a local counter, because a repository has 1 factory.
# It makes no git call and no network call, and it needs no repository.
# The ids of an older store stay valid: its key `decision.block` (the block that sofa 11 and before reserved with a tag `refs/tags/sofa-decision-block/<k>` on `origin`) is not read, and no command reads or pushes a tag.
# The key `decision.floor` (a whole number) is a floor: the next id is above the highest id and above the floor.
# `decision floor` prints `floor <n|none>` and `next D-<n>`; `--set N` writes the floor and refuses an N below the highest id of the store (exit 2).
# `--from-tags` is gone (exit 2); a store of sofa 11 sets its floor with `--set N`.
# A floor that is no number stops `decision log` (exit 1).
# A store that holds `D-999999999` exits 1 with `the store holds D-999999999, so no decision id is free; no decision written.` The command `decision block` is gone (exit 2).
# `kv set` refuses the key `line.label` with a value that is not in the form `[a-z0-9][a-z0-9-]{0,31}` (exit 2, the line gives the form and not the value, nothing written; PLAN-STORY-732), a key that starts with `floor.viewer.` when the caller is a team session (`caller_names`; exit 2, PLAN-STORY-779), a key that starts with `lifecycle.standing.` when the caller is a team session with no `orchestrator` row (exit 2, PLAN-STORY-1156), a value other than `off` for `lifecycle.cancel` or `lifecycle.executor` when the caller is a team session (exit 2, PLAN-STORY-1153), and a key that starts with `decision.` (the store id `decision.store`) or `rows.retired.` (exit 2; the second prefix is for the 4 row leaves of STORY-503, see below).
# The git calls of the script (the roadmap read of `snapshot take`, the private values of the row leaves, the main folder) run with a copy of the environment that has no repository key (`REPO_ENV_KEYS`: the 13 keys of `git rev-parse --local-env-vars` other than `GIT_CONFIG_PARAMETERS` and `GIT_CONFIG_COUNT`, and `GIT_NAMESPACE`; issues 1845 and 1865), plus `GIT_TERMINAL_PROMPT=0` and an empty `GIT_ASKPASS`, each in its own process group with a time limit of 60 seconds (`SOFA_GIT_TIMEOUT`, a number greater than 0, a test setting; a bad value exits 2).
# `git_reason` gives the detail of a failed git step: the first `! ` line of its stderr, then `, ` and the first `remote:` line; else the first line; else `git exited <rc>`.
# `snapshot take` refuses a store id that is not 16 hex digits (`store_id` checks the value that it returns, STORY-536).
# After the commit, `decision log` checks `--summary` against `RISKY_SUBJECTS` (STORY-226, D-10454): the subjects `ADR`, `tool grant`, `permission`, `secret or key`, `licence` and `security`, each a list of regular expressions with `re.IGNORECASE`.
# On a match it prints 1 line to stderr, `sofa-state: decision <D-id> names a risky subject (<subject>, ...): ... send BLOCKED · decision before the PR opens (station Rule 7)`; stdout stays the id and the exit code stays 0.
# `--by decision-judge` and `--by hitl` get no warning, and `--by architect` skips the subject `ADR` only.
# `decision risky --id <D-id>` prints the same subjects of a stored row, joined with `, `, or nothing, and exits 0 (exit 1 for an id that is not in the store).
# `--level`, `--confidence`, `--reversibility` and `--visibility` take only the values of the decision tables (`detail|middle|direction`, `high|medium|low`, `reversible|hard to reverse|irreversible`, `visible|hidden`); another value exits 2 and writes nothing.
# The merge lease and the gate results (PLAN-STORY-896, ADR-0038): the holder of the merge lease is the first process above the call whose first command word has the base name `claude`, as its process ID and its start time in UTC, `2026-12-21T17:16:37Z` (an older sofa stored the text of `ps -o lstart=`; `same_start` compares both forms, PLAN-STORY-1316); with no such process, each `lease` and `gate` write exits 1.
# `lease take --station <name> [--ttl 60m]` reads and writes in 1 `BEGIN IMMEDIATE` transaction: it takes the 1 row of `merge_lease` when the row is empty, expired, of a process that is gone, or of the caller; another holder gets the next generation, and the caller keeps its generation.
# Else it exits 3.
# In the same transaction it writes the row of the caller in `merge_lease_holders` and removes only the rows of processes that are gone (D-10393).
# `lease renew [--ttl]` and `lease release` are for the holder only (exit 3 else); `release` sets `expires_at` to now and keeps the holder and its row of `merge_lease_holders`.
# `lease check` exits 0 only when the caller is the holder, its row of `merge_lease_holders` has the generation of the merge lease, and the merge lease did not expire.
# `lease show [--json]` prints the merge lease and each row of `merge_lease_holders` with `alive`.
# `gate start|end|get --pr --head --gate --inputs --script-version`: the key is the PR, the head (40 lowercase hex characters), the gate name, the inputs (a JSON object, stored sorted and compact) and the script version.
# `gate start` needs `lease check` (exit 3 else) and writes a `started` row with the holder and the generation.
# `gate end --result pass|fail|uncertain [--detail]` ends a started row of the caller only (exit 3 for no row, a row of another holder, or an ended row); `--detail` is 1 line of at most 300 characters with no token form (exit 2 else).
# `gate get [--json]` prints `pass`, `fail`, `uncertain`, `running` (a started row of the live holder of the merge lease, of its generation), `unfinished` (any other started row) or `none`, and exits 0 only for `pass`.
# `prune` also removes gate results whose `started_at` is older than 14 days or than `--days`, the longer of the 2.
# The request ledger (PLAN-STORY-680, ADR-0043): the table `request_keys (key, command, fingerprint, at)`.
# `message log --request K`, `item trip --request K` and `item close` write 1 time for each key.
# The key is the first 16 hex digits of the sha256 of the command, a zero byte and K.
# The fingerprint is the sha256 of the command and its values, with no `--at` and no `--request`.
# In 1 `BEGIN IMMEDIATE` transaction: with no row, the step writes and adds the row; with a row of the same fingerprint, it writes nothing and exits 0; with another fingerprint, it writes nothing, exits 2 and prints `sofa-state: the request <8 hex> was used for another step; nothing written.` K has 1 to 128 characters and no control character (exit 2 else).
# `prune` removes the rows older than N days.
# `item close --id W --state done|cancelled|waiting [--waits-for T] --session N --type TYPE --to NAME --subject S [--request K]` does the `item set` of W (the same guards) and the `message log` from N in 1 transaction, and prints nothing on stdout.
# With no `--request`, K is W, TYPE and the round: the count of the `item_history` rows of W whose new state is `backlog`, `ready`, `in progress`, `in review`, `fix round` or `blocked`.
# `--pr` with any of these flags exits 2.
#
# `sofa-state decision check --body-file <file or -> [--head <commit>] [--root <folder>]`: the merge gate of the merger.
# It reads the last block `## Autonomous decisions` of a PR body and the leading D-id of each line that starts with `- `.
# A finding is: no heading, no line, a line with no leading D-id that does not start with `none`, a D-id that is not in the store, a row with a veto, and a row of a role that was logged after `decision.basis.since` and has no valid basis.
# A line with `· judge <D-id>` of a valid judge or person row passes.
# A page of a basis must be a file under the folder of its graph in `<root>/.claude/knowledge.json`, in the root folder or in the commit of `--head`.
# It prints 1 line `fail: ...` for each finding and the line `decision check: <n> decision(s) checked, <m> finding(s)`.
# Exit 0: no finding.
# Exit 1: a finding.
# Exit 2: it could not read the body, the body is empty, or it could not read `--head` or the graphs.
# `decided_by` and the basis are words that a session gives, so the check is a consistency check and not a security boundary.
#
# `sofa-state report [--json]` (STORY-401): the first line of the text is `bot <slug>[bot]`, then 1 empty line, then the section `sessions`; `--json` has the top-level key `bot` before the 5 keys `sessions`, `items`, `open_asks`, `queue` and `decisions_24h`, and the key `differences` last (PLAN-STORY-858).
# It names no instance, because a repository has 1 factory (the key `instance` of sofa 11 is gone).
# `store_bot` reads only 1 key of the `kv` table: `machine.github-app.slug` (the slug pattern of `sofa-github`, `SLUG_RE`, a copy of `Values.slug`; the bot is `<slug>[bot]`).
# A key that is missing, or a value that does not `fullmatch` the pattern (empty, spaces, a new line), gives `?` in the text and `null` in the JSON, because an empty cell or a guess hides that the value is unknown.
# `report` reads no other `machine.` key, so the key path of the App is not in its output, and it makes no `gh`, `git` or network call.
# No script reads or writes the key `machine.instance`; `kv` stays generic, and a `machine.*` value of the store is still a private value for the snapshot guard.
#
# `sofa-state snapshot take [--config PATH] [--out PATH]` (STORY-443): 1 versioned, scrubbed JSON snapshot of the line, for the views of the floor.
# Version 1 has the keys `schema_version`, `taken_at`, `line.store` (the kv `decision.store`), `rules`, `rules_digest` (`sha256:` and the SHA-256 of the 3 rule sets as read), `nulled`, the 5 sections of `report` (`sessions`, `items`, `open_asks`, `queue`, `decisions_24h`) with the same rows and order, the 2 keys `roadmap` and `defects` (STORY-519, ADR-0018), the key `verdicts` (STORY-448), the key `usage` (STORY-445), the key `factory` (STORY-452), the key `bugs` (STORY-446), the key `stalls` (STORY-603), the key `needs` (STORY-449), the key `open_chores` (STORY-459), the key `quality` (STORY-455), the key `cost` (STORY-454), the key `value` (STORY-521), the key `kpis` (STORY-450), the keys `period` and `replay` (STORY-453), the key `signals` (STORY-598), the key `recommendations` (STORY-600), and the key `loop` (STORY-602; 29 keys in all), and `line.label` (the kv `line.label`; a value that is not `[a-z0-9][a-z0-9-]{0,31}` gives `line-` and the first 6 hex digits of the store id, and `nulled` counts it (PLAN-STORY-732); with no key it is `line-` and the first 6 hex digits of the store id).
# `snapshot publish` and `snapshot lines` (STORY-444, ADR-0012, ADR-0013) are gone, because a repository has 1 factory: no command pushes to or reads `refs/sofa-floor/<store id>`, `snapshot take` makes no call to `origin`, and the team makes no forced push.
# `roadmap` holds `commit`, `committed_at` (UTC, the time of the commit) and the lists `milestones`, `features` and `stories`.
# A work item (a milestone, a feature or a story) has `id`, `stream` and the fields of its page: `state` (the 9 page words `backlog`, `ready`, `claimed`, `in_progress`, `in_review`, `blocked`, `done`, `released` and `cancelled`; a milestone has none), `milestone` (a feature and a story), `feature` (a story), `target_date` (a milestone) and the 4 dates `planned_start_date`, `planned_end_date`, `actual_start_date` and `actual_end_date` (a feature and a story).
# Each list is in the order of the number of its id.
# `read_roadmap` reads the roadmap only from the commit that `refs/remotes/origin/main` names in the repository of the store.
# It reads that ref with `for-each-ref --format=%(refname) %(objecttype) %(objectname)` and keeps only the line of the exact name, because the pattern of `for-each-ref` also gives each ref under it (`refs/remotes/origin/main/x`), and `rev-parse --verify refs/remotes/origin/main` gives the commit of a branch `refs/heads/refs/remotes/origin/main` when the ref does not exist (STORY-579).
# A ref that names no commit exits 1 with `for-each-ref: the ref names no commit`.
# It checks the form `<folder>/.sofa/state.db` with no git, then runs `rev-parse --show-toplevel` through `Git.run` with `LC_ALL=C`: only the answer `fatal: not a git repository`, or a top level that is another folder, gives a null roadmap, and each other failure (for example `dubious ownership`, exit 128) exits 1.
# It uses local git calls only: `for-each-ref`, `show -s --no-show-signature` (so `log.showSignature=true` adds no gpg line to the time), `ls-tree -r -z` and one `cat-file --batch` with `GIT_NO_LAZY_FETCH=1`, in byte mode (`run_git` has the argument `binary`).
# `page_fields` gives no field for a page that has an opening `---` and no closing `---`.
# It never reads a work tree, the index or `HEAD`, and it makes no fetch.
# It reads the pages `docs/product/roadmap/{milestones,features,stories}/<PREFIX>-<n>.md` only.
# A reader of 8 top-level frontmatter lines (`state`, `parent`, `milestone` and the 5 dates) reads the page, with no YAML library; it reads no title, description, owner, `github` block or body.
# An empty value, `null` and `~` mean no value.
# A value of another form is `null` and `nulled` counts it.
# A key that the page does not have is `null` and counts nothing.
# `milestone` is the id of the link `/milestones/MILESTONE-<n>.md`, and `feature` is the id of the link `parent: /features/FEATURE-<n>.md`; a link of another form is `null` and counts.
# `roadmap` is `null`, and `defects` is `{"no_stream": null}` (never a count of 0), in 3 cases only: the store is not `<top level of a repository>/.sofa/state.db`, the repository has no `refs/remotes/origin/main`, or the commit holds no page.
# A git call that fails or does not end in `SOFA_GIT_TIMEOUT` exits 1 with 1 line `sofa-state: cannot read the roadmap: <step>: <reason>; no snapshot written`, no output and no file; so does a page blob that the repository does not hold (`cat-file: a page blob is not in the repository`), also when git exits 0.
# The read runs after the floor configuration and the store id, before the read transaction.
# The stream of an item comes only from the 2 maps of `rules.streams`: a milestone has its own entry; a feature has its own entry, else the stream of its milestone; a story has the stream of its feature, else (its feature has no page at the commit) the stream of its own `milestone` link, else `null`.
# `defects.no_stream` is `{"count": <n>, "ids": [...]}` for each milestone and then each feature with no stream (each group in the order of the number).
# A defect never changes an exit code.
# `SNAPSHOT_FIELDS` is the allowlist of fields and their forms; a field that is not there goes nowhere (not `sessions.id` and `colour`, `items.branch` and `worktree`, `decisions.decided_by` and `summary`, nor the tables `messages`, `trips`, `interactions`, `usage`, `heartbeats` and `kv`).
# `items[].waits_for` (STORY-511) is the reason of a work order in `waiting` or `blocked`, else `null`: 1 line (each run of white space is 1 space), then each link (`<scheme>://...`) is `[hidden]`, then each path and each private value of the guard (any letter case), then the text is cut to 120 characters (119 and `…`).
# The hide comes before the cut, so a cut never leaves a part of a private value.
# A text value that does not `fullmatch` its form is `null` and `nulled` counts it.
# After that, a guard (`private_values`) looks in each string and number of the snapshot and of the rule sets of the file, in each key of the rule sets of the file, and in each key of the snapshot that is not at a place of `SNAPSHOT_LAYOUT` (the full JSON text, but not the key names that the snapshot writes; a boolean and null have no text of a value; STORY-579, D-7676).
# `SNAPSHOT_LAYOUT` holds the place of each key that `build_snapshot` writes, as a tuple of names (`("items", "id")`; a list adds no name).
# A key is skipped only by its place, never by its text: a key of the file, a key of data in the snapshot (a milestone id of `rules.streams.milestones`) and each value are searched, also when their text is a key name of the script.
# So a login that is a part of a key name (`anne` in `planned_start_date`, `tori` in `stories`) takes a snapshot, and a login that is a part of the word of a roadmap id (`miles` in `MILESTONE-1`), of a key of the file (`miles` in `streams.milestones`) or of a word that the script writes as a value (`line` in the default label `line-<6 hex digits>`) still stops it.
# The guard looks for each session id (not an id that is its own name: that name is in the snapshot on purpose; an id of the form of a UUID is always searched), worktree, `HOME`, main folder, folder of the store, `human:<login>` login and `machine.*` value (4 characters or more, any letter case), and a hit exits 1 with `the snapshot holds <kind>; no snapshot written (in <where>)`, no output, no file.
# `<where>` is a path of names of the script (`WHERE_NAMES`: the section and the field, `items.id`), `the snapshot`, or `the floor configuration set <name>`, never the value.
# `<where>` holds only names of `WHERE_NAMES`: a key of the store or of the file adds a part only when its text is such a name, and below any other key the path stops, so no other text of the store or of the file goes into `<where>` (STORY-485).
# The floor configuration is `<main folder>/.claude/sofa-floor.json` or `--config`: an object with exactly `schema_version` (the whole number 1), `health`, `streams` and `prices` (each an object; `{}` in version 1 except `health.snapshot_max_age_seconds`, a whole number from 60 to 86400, else `null`, and `streams`; D-7032).
# `streams` has 2 fields: `milestones` (an object `{"MILESTONE-<n>": "<stream>"}`) and `features` (an object `{"FEATURE-<n>": "<stream>"}`), with `<stream>` one of `product`, `quality` and `operations`.
# A `MapForm` of `RULE_FIELDS` keeps each entry of that form, and `nulled` counts each other entry, or a field that is not an object.
# Another key of `streams` is not read and is not counted.
# `.claude/sofa-floor.json` is read from the main folder, and only the roadmap comes from `origin/main`; a bad file exits 1 with 1 line and no snapshot.
# The line names the file as `.claude/sofa-floor.json`, or as `the file of --config` when `--config` is given, and names the check that failed.
# It never holds the path of the file, or a key or other text read from the file (STORY-488).
# `--out` writes through a temporary file and `os.replace`.
# `snapshot take` writes `decision.store` only when the key is absent (`store_id` reads it first; the `INSERT OR IGNORE` runs only then).
# It makes 1 try: it stops at the first "locked" or "busy" error of the store (after the busy timeout of 5 seconds) with exit 1 and the output line `sofa-state: the store is locked by another writer; no snapshot written`, and writes no stdout and no `--out` file.
# Each other command keeps its 25 tries.
# After the store id is read or written, each read (the sections and the guard) runs in 1 read transaction, so 1 snapshot shows 1 state of the store.
# Rule of change: a new key, section or field keeps `schema_version`; a removed or renamed key or a changed type adds 1; a reader ignores an unknown key.
# A story that adds a key, a section or a field to `build_snapshot` adds its place to `SNAPSHOT_LAYOUT` in the same change (a missing place only makes the guard search that key).
#
# `sofa-state usage scan --name <station> [--id <session id>]` (STORY-445, spec `docs/superpowers/specs/2026-11-25-STORY-445-the-team-store-records-the-token-usage-of-each-session-and-each-work-order-design.md`): writes each priced API call of the Claude Code session logs of a station to `usage_calls`, 1 row for each message id (the largest count of each kind wins), with the model, the 4 token counts, the time and the work order of the station (its started work order that was updated last, when the call is not older than it; else no work order, the overhead of the line).
# The logs are `<CLAUDE_CONFIG_DIR or ~/.claude>/projects/*/<id>.jsonl` and `<id>/subagents/*.jsonl` for each id of `usage_logs` (`SOFA_LOGS_DIR` in the tests).
# `session upsert` and `--id` add the ids, so a restart keeps the earlier logs.
# `usage_files` keeps the read offset of each log by the sha256 of its path, so a scan reads only new full lines, and a shorter log is read again.
# The Stop hook of the mod runs it after each turn.
# The snapshot key `usage` (`usage_section`) gives the totals (`calls`, `input`, `output`, `cache_read`, `cache_write`) of `line`, `overhead`, `periods` (`day`, `week`, `month`), `models`, and `features` and `milestones` (by the roadmap prefix of the work order; null with no roadmap).
# The ids of `usage_logs` are private values of the guard.
# The rename of a row changes `usage_calls.item`, `usage_calls.session` and `usage_logs.name`.
# PLAN-STORY-823: the scan also writes each subagent start to `usage_children` (1 row for each agent id, with the session, item and job of a call at that time).
# A start is a log line whose `toolUseResult` is an object with a non-empty string `agentId`, except a split-pane teammate (`status` `teammate_spawned` and `is_splitpane` `true`).
# `found` is 1 when the scan lists `agent-<id>.jsonl` under a session id of the station; the update also sets `found` on a row of another station with that id, and no write sets it back to 0.
# The back-fill: a log with `usage_files.children` with no value (a log that a scan read before the build) is read again for starts only, from byte 0 to its offset, 1 file for each commit, for at most `BACKFILL_SECONDS` (15; `SOFA_BACKFILL_SECONDS` in the tests) and at least 1 file.
# While such logs wait, the scan prints a second line, `usage scan: <k> logs wait for the back-fill`.
# Operator step, before a reader uses the sides of a story whose work ran before the update: for each station of the story, run `sofa-state usage scan --name <station>` until it prints no second line.
# The rename of a row also changes `usage_children.item`, `usage_children.job` and `usage_children.session`.
# PLAN-STORY-1371: the scan records no advisor call (D-13457). The rows that a scan of an earlier version wrote (PLAN-STORY-822) stay in `usage_calls`: the key is `<message id>#advisor-<n>`, `input` has all the input tokens, and the cache columns are 0.
# The cost of the advisor calls of a session that still uses the advisor is in no row, and nothing shows it.
# An older store has the column `usage_files.advisor`. No code reads or writes it.
#
# `sofa-state merge scan|events|report` (PLAN-STORY-972, spec `docs/superpowers/specs/2026-12-08-PLAN-STORY-972-merger-events-design.md`): telemetry of the merger only; no command of this group changes `merge_lease`, `gate_results` or the merge flow.
# `merge_events` is append-only: each write is `INSERT OR IGNORE` by `key`, and `prune` keeps it.
# Each time is `YYYY-MM-DDTHH:MM:SS.fffZ` (`mev.log_time`), also the `--since` and `--until` values.
# Store events: after the commit of `lease take`, `lease release`, `gate start` and `gate end`, the script appends `lease-take`, `lease-release`, `gate-start` or `gate-end` on its own connection (timeout 1 s).
# A failed append prints `merge events: <cause>; no event` to stderr, and the exit code and stdout of the command do not change.
# Gate key: `store:gate:<pr>:<head>:<gate>:<sha256 of inputs and script version>:<start|end>:<at>`; lease key: `store:lease:<verb>:<holder>:<generation>:<at>`.
# `merge scan --name <station> | --backfill` reads the logs of the station (or of each station), then the subagent logs of the known helpers, from the offset of `merge_scan_files` (`file`, `offset`, `line`).
# It reads only `user`, `assistant`, `system` and `attachment` lines (an attachment only as a `queued_command` with a task notification), so an `api-request-blob` copy gives no event.
# It pairs each tool use with its result; an unpaired use within the last 2000 lines holds the offset, so the next scan reads it again.
# The log kinds: `lease-call` (a simple command whose first word ends in `/sofa-state`, then `lease <verb>`; text, a heredoc body or a `grep` that only names it is no call; more than 1 in 1 call gets the key suffix `:lease:<i>`), `merge-call` (`gh pr merge <n>`, or `gh api -X PUT .../pulls/<n>/merge`), `api-call` (a first command `gh api` or `gh pr`), `gate-call` (a gate script in a helper log), `helper-dispatch` (the Skill `sofa:merge-gate-check`; B_c is the 4th word of the arguments; a background start is at its tool result, a foreground start at its tool use), `helper-end` (a task notification of a known agent id, not a `b...` background shell, or the tool result of a foreground start) and `compaction`.
# A compound call is split into simple commands (`cd` and `VAR=` are dropped, `$VAR` of the same call is expanded).
# `merge-gate-ci-wait` exit 2 with `start ci-wait again` is `pending`.
# The Stop hook of the mod runs `merge scan --name <station>` after `usage scan`.
# `merge events [--pr --kind --since --until --json]` prints the rows in `at`, then `log_line` order.
# `merge report [--since --until --json]` takes the PRs of the merge calls in the window and the closed `PR-<n>-merge` items updated in the window.
# The `merged` time and head come from the store, else from `gh api repos/{owner}/{repo}/pulls/<n>` (`SOFA_MERGED_FIXTURE` in the tests), and are stored as a `merged` event.
# A cycle runs from queue-ready (the first `item_history` row of `PR-<n>-merge`; else the first event, marked `partial: no queue-ready`) to `merged`.
# Each second goes to 1 class, in this order: merge, integration (from the last `lease renew` of the session after its previous merge call), API wait, CI wait, helper run, queue wait.
# A span with no end is `not measured`, never 0.
# `counts` gives `retries`, `uncertain`, `pending ci-wait`, `cache reuse`, `helper_union`, `helper_sum` and `max_concurrency`.
# Cache reuse (spec section 6, item 3): a gate of the merged head whose last `gate-end` `pass` before the last merge call ended before the last `lease-take` before that call, or before the last `compaction` of the session of that call; each cycle lists these gates in `reused`.
# The rule compares times, not generations, because `lease release` removes the lease row and the next take of the same holder gets generation 1 again.
# Store event times and keys keep the milliseconds when `--at` is not given.
# A failed `merged` read gives the note `unavailable: REST read failed (<cause>)`, with the first stderr line of `gh` (a token form is hidden).
# Known limit: `gh pr merge ...; echo $?` exits 0, so such a refused merge counts as `ok`; with no `merged` event it gives no cycle and no incident.
# Incidents (PLAN-STORY-973, spec section 5): the report checks each merge whose `merged_by` (REST, or the detail of a kept `merged` event) is the bot of the store (`machine.github-app.slug`) and whose `merged_at` is not before the first `helper-dispatch` of the store.
# C is the log of the last `merge-call` of the PR before `merged_at`, or up to 120 s after it, because the REST time has whole seconds and the local clock can lead GitHub (D-11529); the events of C are in `log_line`, then `id` order.
# `incident-no-helper`: no `helper-dispatch` of the station of C for the PR and its head (`no dispatch`), or no `helper-end` `completed` of such a dispatch before the merge-call (`no completion`).
# `incident-no-lease`: in C before the merge-call, no `lease take`, or no `lease check` after the last compaction, `lease release` and earlier merge-call (`no lease take`, `no lease check`).
# Only a missing call is an incident: calls that all have the result `error` give the note `unavailable: lease result error`.
# A merge with no merge-call in the scanned logs gives the note `unavailable: no log` and no incident (D-11526).
# The incident row has the key `incident:<kind>:<pr>:<head>`, the session (else `unavailable`), the station, `at` = `merged_at`, and the detail; `merge_events` keeps it.
# The report lists the incidents of the window (`incidents` in `--json`).
# The check only records: it stops no merge.
# File classes and compare (PLAN-STORY-974, spec section 6): the report also takes the PRs that `gh api repos/{owner}/{repo}/pulls?state=closed&sort=updated&direction=desc` lists with `merged_at` in the window (at most 10 pages; the list has no `merged_by`, so it gives only the numbers; a failed read gives the note `unavailable: REST list read failed (<cause>)`; fixture key `_list`).
# Each cycle gets `class` (the `class <name>` stdout of the `file-class` gate of a helper of the PR and head, else the rule of `scripts/merge-gates/file-class` on `pulls/<n>/files`, else `unavailable: <cause>`), `class_source`, `sofa_version` and `claude_version` (the `version` field of the log line of the last merge-call), `compactions` (of that session in the cycle), `refusals` (merge-calls with result `error`) and `queue_length` (open `PR-*-merge` items at queue-ready).
# `file_classes` gives the samples of each class and, for each measure, the merges with a value and the merges with none, with the reasons.
# `merge compare --before T1..T2 --after T3..T4 [--json]` normalizes each time to the `...Z` form (a bare date is 00:00:00Z) and exits 2 on a bad time or T2 before T1.
# For each class it gives the samples of each side and the median change of each measure only with 5 or more samples on each side, else `not measured: fewer than 5 samples`.
# A side with no log or store merge event at or before its end is `not measured: no merge event in the window (before the build)`.
# The confounders of each side: `queue_length` (median), `class_mix`, `sofa_versions`, `claude_versions`, `compactions_per_merge` and `refusals`; a confounder with a source and no value is `unavailable: <cause>`.
#
# `sofa-state metrics --story <id> --sides [--config <file>] [--json]` (sofa 21.1.0, the attribution of 22.6.0): the measures of each build side of a story (`developer`: `<story>-dev*`; `line`: `<story>-build*`; each with the `PR-<n>-*` work orders of its PRs).
# `story_sides` gives the time (`hours`, `hours_to_approval`, `held_hours` from `held_hours`), the trips, the defects, the `audit.PR-<n>.<role>` keys, and the calls, tokens and USD of the phases `build`, `review` and `after` with `model_price` and `call_usd`.
# Each call goes to at most 1 work order: `call_order` reads the active spans of its station (`session_spans`: `in progress` and `fix round` rows of `item_history`, with a margin of `SPAN_SLACK_SECONDS`; the span of a `<story>-dev` work order runs to its close), then the item of the call, then its job (`job_phase`, counted in `inferred_calls`; a `build` or `review` call after the end of the side is `calls_after_end`).
# Do not give a call to a side by its item or its job when a span of its station names another work order, because the usage scan writes the item at the end of a turn and a station keeps its job until its next `TASK`.
# An audit work order (`_AUDIT_ORDER`, also with 2 PR numbers) is of no side: `audit_cost`.
# `pair_of` reads `trial.pair.<story>` (`<commit>`, `<commit> with <lead>`, `<commit> void <cause>`), and a story with `with` gets the sides of its lead (`sides_of`).
# `coverage` is `incomplete` for a call with no price (never count it as 0 USD), for a work order that was active and has no call (`orders_without_calls`), and for a subagent start with no log (`missing_child_logs`, PLAN-STORY-823), because a reader then compares 2 sides on a wrong sum.
# A start with no log (`usage_children` with `found` 0) goes to a work order by the rule of a call; it is not a call, so `calls`, `usd`, the tokens and `orders_without_calls` do not change.
# `audit_cost` has `missing_child_logs` of the audit work orders.
#
# `sofa-state walk --id <id> [--messages] [--config <file>] [--json]` and `walk --summary --id <id> ...` (PLAN-STORY-1096): the read of `/sofa:review`, read-only (`run_read_only`). A step is 1 work order: the `<story>-*` rows and the `PR-<n>-*` and audit rows of their PRs, matched by ID; the roadmap row is the header. A hand-over is a `trips` row. The kind `work` is only for a `<story>-` row that is no build work order. The cost uses the attribution of `--sides` (`call_order`), and an unpriced call is never 0 USD. `--messages` adds the headers of a text match of the subject.
# `usage scan` writes the key `usage.scanned.<station>` (the `--name`, a session name, not a role) with `--at` in its last transaction; `walk` shows it next to each cost, else `no scan time recorded`.
# The text form prints `  missing_child_logs: <n>` and, when `<n>` is above 0, `  usd and tokens are a lower bound (missing subagent logs: <n>)`.
# An advisor row that is in the store (PLAN-STORY-822; the scan writes no new one) is a call of its side, at the full input price of its model; an advisor model with no price is unpriced, never 0.
# The end of a side (`ended_at`, PLAN-STORY-771) is the largest close time of its `build` and `review` work orders, and only when each of them is closed: the close time of 1 work order is the `at` of its last `item_history` row that goes to a closed state from an open state (`close_times`); a change from 1 closed state to another is not a close, and a closed work order with no such row keeps its `updated_at`.
# The `audit` of a side (PLAN-STORY-772) has 1 entry for each key `audit.PR-<n>.<role>` of each PR of the side, with the JSON key `PR-<n>.<role>` and the text line `  audit PR-<n> <role>: <b> blocking, <nb> non-blocking`.
# The `defects` of a side, `review_defects` and `hitl_wait_hours` also count the rows whose `story` is exactly `PR-<n>` for a build PR of the story (`build_prs`), with `NOT_VOIDED`.
#
# `sofa-state metrics --story <id> [--at <time>] [--json]` (PLAN-STORY-636): plain `metrics` also gives `hitl_wait_hours` (the closed asks) and `card_waits`, 1 entry for each ask of the story and of its build PRs in the order of `opened_at`, with `id`, `opened_at`, `closed_at` and `wait_hours` (2 decimals).
# The wait of an open ask runs to `--at`, else to now.
# The text form prints `  card <id>: <wait_hours> h`, with ` (open)` for an open ask.
#
# `sofa-state ask ack --id <ask> --by human:<login> --channel slack|teams|claude|page` (STORY-447, spec `docs/superpowers/specs/2026-11-26-STORY-447-the-team-store-records-who-acknowledged-each-need-and-when-design.md`): the first acknowledgement of a need (an ask to hitl) in the table `need_acks`; a later one writes nothing and prints when the first came.
# `--by` that is not `human:<login>` exits 2, an unknown ask exits 1.
# Each row of the snapshot section `open_asks` has `acknowledged_at`, and the snapshot holds no person; the login is a private value of the guard.
#
# `sofa-state ask reopen --id <ask>` (ADR-0055, `../references/chat-cards.md`): opens a closed ask again, because a person took the answer back.
# It deletes the close time and keeps each other value; an open ask prints "no change" and exits 0; an unknown ask exits 1.
# `ask approve` and `recommend decide` with the same record a second time print "no change" and exit 0, also when the ask is closed; a second record with another value is refused.
#
# `sofa-state ask open ... --question <text> [--option <text>]... [--recommend <n> --reason <text>] [--channel slack|teams|claude]` (STORY-458, spec `docs/superpowers/specs/2026-11-26-STORY-458-the-team-store-keeps-the-words-and-the-options-of-each-question-design.md`): keeps the words of a card in `asks` (`question`, `reason`, `channel`) and `ask_options` (1 row for each option in order, `recommended`).
# Each text has 1 to 2000 characters and no control character but a new line or a tab; at most 6 options; each refusal exits 2 and names the option, not the text.
# Each open ask of the snapshot has `question`, `reason`, `channel`, `options` and `answer` (`options`, `typed`, or null with no words).
# `hide_card_texts` replaces each path and each private value of the guard in these texts with `[hidden]` before the guard runs.
#
# `sofa-state open-work --name <name> [--json]` (STORY-490, spec `docs/superpowers/specs/2026-12-05-STORY-490-sofa-hitl-requests-and-monitoring-keep-their-open-work-in-the-state-store-design.md`): the open work of 1 session, from the role of its `sessions` row.
# Read only: it opens no write transaction, and a missing store is no session.
# The JSON has `name`, `role` and `items` (each work order of the name that is not closed: `id`, `state`, `waits_for`, `left_over_at`). hitl also gets `cards` (each ask with no `closed_at`: `id`, `channel`, `thread` from `hitl.thread.<ts>`, `options` (the `ask_options` rows), `options_posted` (the `hitl.option.` values that start with `<id>:`), `last_read` (`hitl.<thread>`), `interjected` (`hitl.interject.<thread>`)), `digest_last` (the latest date of the `slack.route.` values `hitl:digest:<date>` and of the `hitl.digest.<card id>` values) and `followup_last` (of `hitl:followup:<date>`). requests also gets `requests` (each open work order `requests.request-<id>`: `id`, `request`, `waits_for`) and `people_last` (`requests.people.last`). monitoring also gets `watches` (each open work order `<feature>-release`: `id`, `feature`, `watch` (the parsed JSON of `monitoring.watch.<feature>`), `asked` (`monitoring.ask.<feature>`)) and `sent` (each `monitoring.sent.<env>` as `{env: JSON}`).
# A value that is not JSON stays text.
# Each missing key is `null`.
# With no `--json`, 1 line for each part.
# A name with no `sessions` row exits 1 with 1 line on stderr.
#
# `sofa-state backup check --describe FILE` (PLAN-STORY-1012, spec `docs/superpowers/specs/2026-12-09-PLAN-STORY-1012-a-flap-of-the-automatic-plan-backup-push-makes-no-user-step-design.md`): reads `backup` (`auto`, `pending`, `last_push_at`) of the `sofa-plan describe --json` output (`-` reads stdin) and the key `backup.check`, writes the key in 1 transaction with the clock of `--at`, and prints 1 word, exit 0.
# Rows: a file that does not parse or has no `backup` object exits 2 and changes no key; `auto` false prints `auto-off` 1 time (key `auto-off`), then `none`; `pending` not true empties the key, `none`; `reported <t>` and a `last_push_at` after `<t>` gives `pending <now>`, `none`; `reported <t>` else `none`; a key that is not `pending <t>` or `reported <t>` (empty, `auto-off`, `failed`, the old `pending`, a `<t>` that does not parse) gives `pending <now>` (the old `reported` gives `reported <now>`), `none`; `pending <t>`: `start` is the later of `<t>` and `last_push_at` (a value that is not a time counts as none, a future time counts as now), and `now - start` of `BACKUP_STEP_AGE` (1800 s, D-11422) or more gives `reported <now>` and `step`, else `none`.
# The key holds no path, no address and no error text.
#
# `sofa-state chore open|done|list` (STORY-459, spec `docs/superpowers/specs/2026-11-28-STORY-459-each-step-that-only-a-person-can-do-is-a-chore-record-in-the-team-store-design.md`): the table `chores` holds each step that only a person can do: the station that waits for it, the work order, the words, `open` or `done`, the times and who did it.
# The chores station writes it (`chores.step-<card id>`).
# A done chore does not open again (exit 2), and `done` of a chore that is not open exits 1.
# The snapshot key `open_chores` gives each open chore, the oldest first, with its words hidden as the words of a card, and no person.
#
# `sofa-state item set`, `item list` and `item migrate`, and the restart mark (STORY-502): the rows of the `items` table stay true.
# An item row is a work order of 1 role or a roadmap row.
# A roadmap row has an id of the form `(STORY|FEATURE|MILESTONE)-<n>`, follows the page on `main`, and only the plan-auditor writes it.
# Each other id (`PR-<n>-review`, `STORY-502-spec`) is a work order.
# The states are 12 words, in 4 stages (`STATE_STAGES`): `open` (`backlog`, `ready`, `in progress`, `in review`, `fix round`), `on hold` (`waiting`, `blocked`), `shipped` (`released`) and `closed` (`done`, `merged`, `cancelled`, `superseded`).
# `merged` is `closed`, not `shipped`.
# `item set` refuses another word with exit 2 and 1 line on stderr; for a known old word the line names the new word, for example `(use "in progress")`.
# The check is in `cmd_item_set`, not in argparse.
# `--state` is optional on an existing row (the row keeps its state), and a new row with no `--state` exits 2.
# `--id` must `fullmatch` `[A-Za-z0-9][A-Za-z0-9._:-]{0,79}`, else exit 2.
# The write is 1 `BEGIN IMMEDIATE` transaction, and a refusal rolls back everything, also the map.
# Guards, in this order, each exit 2: (1) the reopen guard: a closed row (`done`, `merged`, `released`, `cancelled`, `superseded`) goes to an open state only with `--reopen`; (2) the session guard: `--session <name>` must be a name of the caller; (3) the owner guard: a work order of another session needs `--take-over`, which needs `--session`; a roadmap row is outside it.
# The caller is the set of `sessions` rows whose `id` is `$CLAUDE_CODE_SESSION_ID` (`caller_names`).
# When the variable is not set or is empty, or no row has that id, the caller is unknown and the session guard and the owner guard do not run; the reopen guard and the holder rule still run, so a terminal, a cron job and the copy of `MIGRATION.md` follow them.
# The guards stop a mistake and are no security boundary: a session can unset the variable, `--take-over` is a plain flag, and `session upsert --name <other> --id <new>` has no check of the caller and marks the started work orders of that name left over (STORY-46 checks only the form: `session upsert` refuses an `--id` that does not have the form of a session id with exit 2 and writes no row; an empty `--id` keeps the stored id, and exits 2 for a name with no stored id; `--no-id` writes a row with no session id, for the copy of MIGRATION.md step 11; it does not check that the id is the id of the caller, because the SessionStart hook of the mod writes the row with the id of its event).
# The help of `item set` and `session upsert` and station rule 6 say this.
# `--session` of `item set` must also `fullmatch` `_NAME` (`[a-z0-9][a-z0-9._-]{0,63}`, the form of `session upsert --name`), else exit 2 (`''` on a roadmap row still clears it); the check comes after the holder rule.
# `plain()` changes each control character and U+2028 and U+2029 to `?`, and `table()` applies it to each cell, so a stored value cannot forge a line of `report` or `item list`.
# The holder rule: after the write a work order has a `session` that is not empty (only spaces count as empty); a new work order with no `--session`, `--session ''` on a work order, and a write with no `--session` to an old work order with no session exit 2.
# A roadmap row is outside the holder rule.
# Each `item set` clears `left_over_at` and `state_was`.
# `map_old_states` maps the known old words (`in_progress`, `building`, `spec`, `claimed`, `in_review`, `review`, `ready to merge`, `fix round <n>`, `waits`, an empty state, `NULL`, `specified`, `approved`, `changes requested`) to the new words in the write transaction of `item set` and `session upsert`, and writes only `state` and `state_was` (the first old word), never `updated_at` or `session`.
# After the commit, `item set` (for each row except its own id) and `session upsert` print 1 line on stderr for each row that the map changed: `<id>: <old> -> <new>` (`NULL` for no state, `""` for an empty one); a refusal rolls the map back and prints nothing, and stdout has no new line (D-7349).
# It never runs in `open_db` or in a read command, because the snapshot needs no write lock.
# `item migrate [--dry-run]` also maps each other word to `blocked` and prints `<old> -> <new>: <count>`, `fallback blocked: <id> (<old word>)` and `open rows: <n>`; `--dry-run` rolls back.
# The columns `items.left_over_at` and `items.state_was` come from `ALTER TABLE ADD COLUMN` in `open_db`, and a `duplicate column name` error counts as done (2 processes can race).
# A store from an older version is changed once, also by a read command.
# `session upsert` keeps the stored id when `--id` is empty, and a new row with an empty `--id` gets `NULL`.
# When the stored id and `--id` both have the form of a session id and differ (a restart), it sets `since` to `--at` and sets `left_over_at` to `--at` on each work order of that name whose state is started (`in progress`, `in review`, `fix round`, `waiting`, `blocked`) and whose `updated_at` is before `--at`; a roadmap row gets no mark.
# `item list [--session NAME] [--open] [--json]` is a read command with the columns `id`, `state`, `pr`, `branch`, `worktree`, `waits`, `left over`; `report` shows `<state> (left over)`.
# `metrics` reads the roadmap row of a story and its work orders (each id that starts with `<story>-`): the first `picked_up_at` of the work orders (that of the roadmap row only when the story has no work order), `released_at` of the roadmap row, and the trips of all.
# The snapshot has the new fields `items[].left_over_at` and `items[].stage` (the stage of the state, computed in `build_snapshot` from `STATE_STAGES`, `null` for a state outside the list); `state_was` is not in it, and `schema_version` stays 1.
# A work order (not a roadmap row) that `--state` sets to `waiting` or `blocked` needs a `waits_for` after the write: no `--waits-for` and no stored text, `--waits-for ''`, or only white space exits 2 with `item <id>: --state <state> needs --waits-for <what it waits for> (owner rule 7); no change` (STORY-511, D-10485).
# A stored text passes; `--waits-on` alone does not; a write with no `--state` is not checked.
#
# `sofa-state item remove --id <id>`, `item rename --id <id> --to <new id>`, `session remove --name <name>` and `session rename --name <name> --to <new name>` (STORY-503, ADR-0016): the 4 leaves remove or rename 1 row of `items` or `sessions` by its key, so `snapshot take` writes a snapshot again after the guard refused `items.id` or `sessions.name`.
# Only the person who runs the team runs them, in their own terminal.
# No team session and no role file runs one.
# Each leaf takes `--db` and `--at`.
# `--at` names the store copy, and it ends the 24-hour window of `decisions_24h.story` in the check of a remove. **Match:** the key that is the same text, else each key that is equal in any letter case (`casefold`, as the guard compares).
# It must match exactly 1 row, else exit 1 (2 keys that differ only in letter case are 2 rows).
# For 0 rows, the message adds that `report` cuts a cell at 28 characters and that `report --json` gives the full key. **Only a refused row:** the key must `fullmatch` the form of its field (`_ID` for an item, `_NAME` for a session) and hold a value of `private_values` in any letter case, else exit 1.
# So a leaf cannot change a row that the guard accepts. **The checks, in this order, before the store copy:** (1) for a rename, `--to` must `fullmatch` the form of its field, else exit 2; then `BEGIN IMMEDIATE`. (2) The key matches 1 row. (3) The key has its form and the guard refuses it. (4) A remove: no other place of the snapshot holds the key (for an item: `sessions.item`, `queue`, `open_asks.story` and `decisions_24h.story`; for a session: `items.session`), else exit 1 with each place and its count of rows.
# A place compares in any letter case, and only the exact text when the key has a twin (another key of the table that is the same in any letter case). (5) A rename: an item keeps the roadmap prefix of the old id (`(STORY|FEATURE|MILESTONE)-<n>-` at its start, or no prefix) and `--to` is not a bare roadmap id.
# For a session with a role, its team form `<team prefix>-<role>` holds no private value (else exit 1), and `--to` is `<team prefix>-<role>` or `<team prefix>-<role>-<n>` (else exit 2).
# The team prefix is the line `Team prefix` of `docs/adlc.md` in the parent of the `.sofa` folder; with no prefix or no role, only `_NAME` applies.
# `--to` holds no private value and is no key of the table in any letter case.
# No reference column of the table holds `--to` in any letter case (exit 1 with each column and its count), because the rename would merge 2 histories.
# `usage` does not hold the old key in 2 letter cases for 1 session or 1 item (exit 1), because `UNIQUE(session, item)` would break.
# The checks read the private values 1 time, after `BEGIN IMMEDIATE`: 1 `git rev-parse` call (2 when the common folder of git is not `.git`) with the time limit `SOFA_GIT_TIMEOUT`; on the limit, exit 1 with `git did not end after <n> seconds`, and a value that is not a number exits 2 before the lock. **The store copy:** after the checks, in the same transaction, the leaf copies the store to `<absolute store path>.copy-<--at with no "-" and no ":">`, for example `state.db.copy-20261113T100000Z`.
# The file is made first with `O_CREAT`, `O_EXCL` and mode 600, so it is never looser than the store and never replaces a file.
# When the name is taken, the leaf tries `-2` to `-99` (then exit 1 with `is there already; no change`).
# The SQLite backup API fills the copy through a second connection, because the store runs in WAL mode (a plain file copy can miss the rows of `state.db-wal`) and a connection that holds a write transaction cannot run a backup.
# A copy that cannot be made exits 1 with `the copy <file name> cannot be made (<reason>); no change` (the file cannot be created) or `the copy <file name> cannot be made; no change` (the backup fails).
# After the commit, the leaf prints `copy <absolute path>`.
# It deletes no older copy.
# A failure after the copy deletes that copy and writes no row. **The change:** a remove deletes the 1 row and prints `removed 1 row of <table>`; the history (`trips`, `usage`, `heartbeats`, `messages`, `interactions`, the closed asks and the older decisions) keeps the old key.
# A rename updates the key row and each reference column that holds the old key, in any letter case (only the exact text when the old key has a twin), and prints `renamed 1 row of <table>, and <n> references to the key in other rows`.
# The 8 columns of an item are `sessions.item`, `queue.item`, `trips.item`, `usage.item`, `messages.subject`, `asks.story`, `decisions.story` and `interactions.story`.
# The 5 columns of a session are `items.session`, `heartbeats.name`, `usage.session`, `messages.from_name` and `messages.to_name`.
# The `kv` keys that name a session (`reload.pending`, `colour.restart.<name>`, `ready.restart.<name>`) keep the old name.
# Each leaf also writes the key `rows.retired.<table>.<digest>` (next bullet) in the same transaction.
# A story that adds a snapshot field that holds a key adds it to `ROW_TABLES` in the same change. **The lock:** the 4 leaves make 1 try (`lock_tries=1`), as `snapshot take` does.
# When another writer holds the lock, they exit 1 after about 5 seconds with `<group> <leaf>: the store is locked by another writer; no change (try again)`.
# Each other `sqlite3` error after the copy exits 1 with `the store gave an error (<SQLite code name>)`, never the SQLite text, and an `IntegrityError` exits 1 with `the change breaks a unique key of the store`.
# Each message starts with `sofa-state: ` and the 2 words of the leaf, holds `no change`, and names no key and no folder.
# Exit codes: 0; 2 for a `--to` with a bad form; 1 for each other check and error.
# A leaf sends no message and makes no network call. **An undo:** `report --json` with `--db <copy path>` shows an old row.
# `item set` or `session upsert` writes it again with a new key that holds no private value (a work order also needs `--session` with its holder), and the old key is refused.
# Never copy a copy over the store, because the sessions write to it.
#
# `sofa-state interaction list --story <id> [--json]` and `interaction void --id <n> --by <role> --reason <text>` (STORY-525): `interactions` is append-only, so a wrong row is voided with 1 new row in `interaction_voids` (`interaction` is `UNIQUE` and `NOT NULL`: 1 void row at most for 1 interaction), and the first row never changes.
# `list` prints the rows of 1 story in id order with `void_at`, `void_by` and `void_reason` (empty for a row with no void), writes nothing, and exits 0 for a story with no row.
# `void` takes `--id` as ASCII digits from 1 to 9223372036854775807 (else exit 2 with the argparse line `not a whole number from 1 to ...`, no traceback), strips `--reason`, and runs these checks in this order: (1) `--reason` is empty after the strip: exit 2. (2) `--reason` has more than 200 characters (`VOID_REASON_MAX`, Python `len`) after the strip: exit 2 with `interaction void: --reason has more than 200 characters; no change` (PLAN-STORY-623, D-10813). (3) `--reason` holds a value of `private_values` (the casefold test of `holds_private`): exit 2 with `interaction void: --reason holds <kinds> of the snapshot guard; no change`, where `<kinds>` is each kind found, in the order of `private_values`, joined by `, ` (D-10814).
# The message names the limit or the kind, never the text or the value.
# Check 3 reads `private_values` with the `git_timeout` limit before `BEGIN IMMEDIATE`: a bad `SOFA_GIT_TIMEOUT` exits 2, and a git call over the limit exits 1, each with the lead `interaction void:` and `; no change`.
# There is no token check: the help says that the reason holds no personal value and no token, and gitleaks of the export stays the token gate (D-10815). (4) The caller is known (`$CLAUDE_CODE_SESSION_ID` names a `sessions` row) and `--by` is not the role of that session: exit 2. (5) No row has the id: exit 1. (6) `--by` is not the logger of the row (`interactions.by_whom`) and not `plan-auditor`: exit 2. (7) The row has a void row already: exit 1.
# Each refusal writes no row.
# So a station voids only its own rows, and `plan-auditor` voids any row.
# Checks 5 to 7 and the write run in 1 `BEGIN IMMEDIATE` transaction, so 2 voids of 1 row never both pass check 7 (the second exits 1 with the line of check 7, not a `UNIQUE` line). **The limit:** this is a consistency guard, not a security boundary, as the guards of `item set` are: a call with no known caller, or with the id of another session, is not stopped, and the logger is a text that the logger gave, so it proves no person. **The rule for each reader:** each reader of `interactions` that counts rows skips a voided row (`NOT_VOIDED`).
# Today only `story_metrics` (`hitl_questions` and `review_defects`) and `story_sides` (`defects`) count; a new reader adds `NOT_VOIDED` too, else it counts a void row again.
# The snapshot holds no `interactions` field, so it needs no change.
#
# `sofa-state item close --pr <n>` and `item sweep` (STORY-510, spec `docs/superpowers/specs/2026-12-05-STORY-510-a-landed-pr-closes-its-open-work-orders-design.md`): a PR on `origin/main` (`read_landed`) closes each open work order whose `pr` is that PR: `merged` for a row with a branch, else `done`.
# A roadmap row, a `closed` row, and a row with a history row after the landed time to an open state (a reopen, or a row made after the landed time) stay.
# The write is 1 `BEGIN IMMEDIATE` transaction and adds 1 `item_history` row with the cause `pr-close` (`item close`) or `pr-sweep` (`item sweep` and `snapshot take`); the role is the role of the caller, null when the caller is unknown.
# `item close` exits 2 when the PR is not on `origin/main`.
# `snapshot take` sweeps with `--at`; a locked store gives 1 line and no write.
# A later `item set --state done` on a row that the close made `merged` keeps `merged`.
# The floor draws 1 merged mark for each PR.
# END NOTES
"""sofa-state: the SQLite state store of sofa.

Many sessions write at the same time, so the database runs in WAL mode with a
busy timeout. Each command creates the schema when it is not there.

Database path: --db PATH, else $SOFA_STATE_DB, else <main folder>/.sofa/state.db.
Exit code: 0 on success; 2 on a bad argument (argparse), when `decision log` refuses
its arguments (also a `--basis` that is not a decision source), when `decision check` cannot run (1 when it has a
finding), when `kv set` gets a key that starts with `decision.` or `rows.retired.`
(or `floor.viewer.` from a team session, or `lifecycle.standing.` from a team session that is not the orchestrator, or a value other than
`off` for `lifecycle.cancel` or `lifecycle.executor` from a team session) or the key `line.label` with a value that is not in the form
`[a-z0-9][a-z0-9-]{0,31}`, when `item set` refuses
its input (an id that is not in the form of an item id, a state that is not in the list, a new row with no
`--state`, a closed row that opens again with no `--reopen`, a `--session` that is not a name of the caller,
the work order of another session with no `--take-over`, `--take-over` with no `--session`, or a work order
with no holder), when
SOFA_GIT_TIMEOUT is not a number greater than 0 (read at the first git call, so a command
that makes no git call does not read it; the 4 leaves `item remove`, `item rename`, `session remove`
and `session rename` read it before the lock), when a `--to` of `item rename` or `session rename`
does not have the form of its key, and when `interaction void` gets an empty `--reason`, a `--by` that is not the role
of the session of the caller, or a `--by` that is not the logger of the row and not plan-auditor (STORY-525); 1 on
`interaction void` for an id that no row has and for a row that has a void row already; 1 on all other errors, also when
a leaf of `item remove`, `item rename`, `session remove` or `session rename` refuses a change of a row (STORY-503); also on
`snapshot take` when the floor configuration is missing or wrong, and when the snapshot or a rule set of the
file would hold a known private value (a session id, a path, a person login or a machine value).
"""

import argparse
import bisect
import contextlib
import hashlib
import html
import io
import json
import math
import os
import random
import re
import secrets
import shlex
import signal
import sqlite3
import statistics
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
from sofa_plan import Plan, PlanFailure, main_repo, selection
import sofa_merge_events as mev
from sofa_store import open_read

SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    name TEXT PRIMARY KEY, id TEXT, role TEXT, model TEXT,
    state TEXT, item TEXT, since TEXT, last_heartbeat TEXT, free_since TEXT,
    colour TEXT);
CREATE TABLE IF NOT EXISTS items (
    id TEXT PRIMARY KEY, state TEXT, pr TEXT, branch TEXT, worktree TEXT,
    waits_for TEXT, session TEXT, picked_up_at TEXT, released_at TEXT, updated_at TEXT);
CREATE TABLE IF NOT EXISTS trips (
    id INTEGER PRIMARY KEY AUTOINCREMENT, item TEXT, from_role TEXT, to_role TEXT, at TEXT);
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT, type TEXT, from_name TEXT, to_name TEXT,
    subject TEXT, at TEXT);
CREATE TABLE IF NOT EXISTS decisions (
    id TEXT PRIMARY KEY, story TEXT, level TEXT, confidence TEXT, reversibility TEXT,
    visibility TEXT, decided_by TEXT, summary TEXT, at TEXT, vetoed_at TEXT, basis TEXT);
CREATE TABLE IF NOT EXISTS interactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT, story TEXT, kind TEXT, by_whom TEXT, at TEXT);
-- 1 void row at most for 1 interaction (STORY-525). Each reader of interactions that counts rows skips a row that
-- interaction_voids names.
CREATE TABLE IF NOT EXISTS interaction_voids (
    id INTEGER PRIMARY KEY AUTOINCREMENT, interaction INTEGER NOT NULL UNIQUE, by_whom TEXT, reason TEXT, at TEXT);
CREATE TABLE IF NOT EXISTS asks (
    id TEXT PRIMARY KEY, story TEXT, priority TEXT, opened_at TEXT, closed_at TEXT);
CREATE TABLE IF NOT EXISTS usage (
    session TEXT, item TEXT, tokens INTEGER, at TEXT, UNIQUE(session, item));
-- STORY-445: each Claude Code session id of a station (a restart gives the station a new id), 1 row for each priced
-- API call of a station (the message id is the key, so a call is counted 1 time across the log of the session and
-- the logs of its subagents), and the read offset of each log file (the key is the sha256 of the path).
CREATE TABLE IF NOT EXISTS usage_logs (name TEXT, id TEXT, at TEXT, UNIQUE(name, id));
CREATE TABLE IF NOT EXISTS usage_calls (
    message_id TEXT PRIMARY KEY, session TEXT, item TEXT, model TEXT, input INTEGER, output INTEGER,
    cache_read INTEGER, cache_write INTEGER, at TEXT, job TEXT);
CREATE TABLE IF NOT EXISTS usage_files (file TEXT PRIMARY KEY, offset INTEGER);
-- PLAN-STORY-823: 1 row for each subagent start in a scanned log, with the session, item and job of a call at that
-- time. found is 1 when a scan listed the log agent-<agent_id>.jsonl; it never goes back to 0.
CREATE TABLE IF NOT EXISTS usage_children (agent_id TEXT PRIMARY KEY, session TEXT, item TEXT, job TEXT, at TEXT,
                                           found INTEGER NOT NULL DEFAULT 0);
-- STORY-459: each step that only a person can do: the station that waits for it, the work order, the words of the
-- step, the state (open or done), the times, and who did it.
CREATE TABLE IF NOT EXISTS chores (
    id TEXT PRIMARY KEY, item TEXT, station TEXT, words TEXT, state TEXT, opened_at TEXT, done_at TEXT, done_by TEXT);
-- STORY-600: the state of each signal of the operating loop (its kind, stream and feature), so a signal that stays the
-- same raises 1 recommendation, and a signal that clears and comes back raises a second.
CREATE TABLE IF NOT EXISTS signal_states (
    signal_key TEXT PRIMARY KEY, state TEXT, since TEXT);
-- STORY-600: each recommendation to the operator (ADR-0023): the signal, its cause and numbers, the recommended action,
-- the role that acts, and the decision of the operator, who made it and when.
CREATE TABLE IF NOT EXISTS recommendations (
    id TEXT PRIMARY KEY, signal_key TEXT, signal TEXT, stream TEXT, feature TEXT, cause TEXT, numbers TEXT,
    action TEXT, role TEXT, raised_at TEXT, cleared_at TEXT, decision TEXT, decided_by TEXT, decided_at TEXT,
    change TEXT);
-- STORY-446: 1 row for each change of state of an item (and 1 for its first state), with the role that made it.
CREATE TABLE IF NOT EXISTS item_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT, item TEXT, old_state TEXT, new_state TEXT, at TEXT, role TEXT);
-- STORY-447: the first acknowledgement of each need (an ask to hitl): the person, the channel and the time.
CREATE TABLE IF NOT EXISTS need_acks (need TEXT PRIMARY KEY, by_whom TEXT, channel TEXT, at TEXT);
-- STORY-458: each option of a question (an ask), in the order of the card, and the option that hitl recommends.
CREATE TABLE IF NOT EXISTS ask_options (
    ask TEXT, position INTEGER, words TEXT, recommended INTEGER, UNIQUE(ask, position));
-- PLAN-STORY-1111 (spec PLAN-STORY-1068, section 2): the Approve record of 1 hitl card, keyed by the question id.
-- hitl writes it 1 time with `ask approve`; no command replaces or changes it.
CREATE TABLE IF NOT EXISTS approvals (
    question TEXT PRIMARY KEY, issue INTEGER NOT NULL, card TEXT NOT NULL, answer TEXT NOT NULL, text TEXT NOT NULL,
    text_sha256 TEXT NOT NULL, labels TEXT NOT NULL, close TEXT NOT NULL, recorded_by TEXT NOT NULL,
    recorded_at TEXT NOT NULL);
-- PLAN-STORY-1069 (spec section 5.1): the public issue writes of the poster `sofa-post`, 1 row for each decision.
-- Only sofa-post writes it. It is not a post of the team chat.
CREATE TABLE IF NOT EXISTS posts (
    decision TEXT PRIMARY KEY, question TEXT NOT NULL UNIQUE, issue INTEGER NOT NULL, comment_id INTEGER,
    comment_url TEXT, labels_at TEXT, closed_at TEXT, key_at TEXT, at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS heartbeats (name TEXT, at TEXT);
CREATE TABLE IF NOT EXISTS queue (position INTEGER PRIMARY KEY, item TEXT);
CREATE TABLE IF NOT EXISTS kv (key TEXT PRIMARY KEY, value TEXT);
-- PLAN-STORY-896, ADR-0038: the gate results of the merger, its merge lease, and each live process that took it.
CREATE TABLE IF NOT EXISTS gate_results (
    pr INTEGER, head TEXT, gate TEXT, inputs TEXT, script_version TEXT, result TEXT, detail TEXT,
    started_at TEXT, ended_at TEXT, holder TEXT, lease_generation INTEGER,
    UNIQUE(pr, head, gate, inputs, script_version));
CREATE TABLE IF NOT EXISTS merge_lease (
    id INTEGER PRIMARY KEY CHECK (id = 1), holder_pid INTEGER, holder_start TEXT, station TEXT,
    generation INTEGER, expires_at TEXT);
CREATE TABLE IF NOT EXISTS merge_lease_holders (
    holder_pid INTEGER, holder_start TEXT, station TEXT, generation INTEGER, taken_at TEXT,
    UNIQUE(holder_pid, holder_start));
-- PLAN-STORY-680, ADR-0043: the request ledger. 1 row for each step that a caller gave a --request key. key is the
-- first 16 hex digits of the SHA-256 of the command, a NUL byte and the caller key; the raw key is never stored.
-- fingerprint is the SHA-256 of the command and its values. No output is kept.
CREATE TABLE IF NOT EXISTS request_keys (
    key TEXT PRIMARY KEY, command TEXT NOT NULL, fingerprint TEXT NOT NULL, at TEXT NOT NULL);
-- ADR-0039, DATA-06: the progress of 1 story in a story station. The station writes 1 row before each action, so a
-- replacement station continues from the rows. The order of the rows is the order of id.
CREATE TABLE IF NOT EXISTS story_steps (
    id INTEGER PRIMARY KEY AUTOINCREMENT, story TEXT NOT NULL, station TEXT NOT NULL, at TEXT NOT NULL,
    kind TEXT NOT NULL, role TEXT, agent_id TEXT, round INTEGER, head TEXT, pr INTEGER, result TEXT, detail TEXT,
    next TEXT);
CREATE INDEX IF NOT EXISTS story_steps_story ON story_steps (story, id);
-- The human team: 1 row for each person, a read copy of the person pages of the knowledge brain (the pages stay the
-- record). owns, aliases and sources hold a JSON list. The kv key people.synced_at says that the rows are the team.
-- teams_id is the Entra object ID of the person in Microsoft Teams. It is personal data, so it is only in this table
-- and on no person page, and a write of the team from the pages keeps it. No snapshot section reads this table.
CREATE TABLE IF NOT EXISTS people (
    slug TEXT PRIMARY KEY, name TEXT, role TEXT, owns TEXT, escalates_to TEXT, slack TEXT, slack_id TEXT,
    github TEXT, aliases TEXT, sources TEXT, updated_at TEXT, teams_id TEXT);
-- PLAN-STORY-1000, ADR-0048: 1 attempt row for each start of a station process (the holder is the first claude
-- process above the call), the append-only checkpoints of a work order, and 1 effect row for each external action.
-- The rows hold IDs, SHAs, numbers and closed words only.
CREATE TABLE IF NOT EXISTS attempts (
    station TEXT NOT NULL, generation INTEGER NOT NULL,
    holder_pid INTEGER NOT NULL, holder_start TEXT NOT NULL,
    session_id TEXT, opened_at TEXT NOT NULL, closed_at TEXT, cause TEXT,
    PRIMARY KEY (station, generation));
CREATE TABLE IF NOT EXISTS checkpoints (
    work_order TEXT NOT NULL, seq INTEGER NOT NULL, station TEXT NOT NULL, generation INTEGER NOT NULL,
    step TEXT NOT NULL, result TEXT, evidence TEXT, next_step TEXT, child_work TEXT,
    recovery_count INTEGER NOT NULL DEFAULT 0, at TEXT NOT NULL,
    PRIMARY KEY (work_order, seq));
CREATE TABLE IF NOT EXISTS effects (
    op TEXT PRIMARY KEY, work_order TEXT NOT NULL, kind TEXT NOT NULL, target TEXT NOT NULL,
    station TEXT NOT NULL, generation INTEGER NOT NULL, begun_at TEXT NOT NULL,
    outcome TEXT, evidence TEXT, ended_at TEXT, checked_at TEXT);
-- PLAN-STORY-1078, conventions-26: 1 row for each PR that waits for a review role, with the session that has its TASK.
CREATE TABLE IF NOT EXISTS review_waits (
    pr INTEGER, role TEXT, session TEXT, since TEXT, PRIMARY KEY (pr, role));
-- PLAN-STORY-1154: 1 row for each background job that got the watchdog values of WATCHDOG_ENV at its start.
CREATE TABLE IF NOT EXISTS start_marks (
    job TEXT PRIMARY KEY, station TEXT NOT NULL, max_wait_ms INTEGER NOT NULL, marked_at TEXT NOT NULL);
"""

INTERACTION_KINDS = ["ask", "answer", "veto", "request", "defect"]
# STORY-525: the role that can void a row of any logger, the largest row id (SQLite INTEGER), and the SQL text that
# each reader of `interactions` that counts rows adds, so that it skips a voided row.
VOID_AUDITOR = "plan-auditor"
# The most characters of a void reason after the strip (PLAN-STORY-623, D-10813).
VOID_REASON_MAX = 200
ROW_ID_MAX = 2 ** 63 - 1
NOT_VOIDED = " AND id NOT IN (SELECT interaction FROM interaction_voids)"
# The states of an item row (a work order or a roadmap row). STORY-502, D-7200, D-7212.
OPEN_STATES = ["backlog", "ready", "in progress", "in review", "fix round", "waiting", "blocked"]
STARTED_STATES = ["in progress", "in review", "fix round", "waiting", "blocked"]
CLOSED_STATES = ["done", "merged", "released", "cancelled", "superseded"]
ITEM_STATES = OPEN_STATES + CLOSED_STATES
# The known old words of the live stores and their new word.
OLD_STATES = {"in_progress": "in progress", "building": "in progress", "spec": "in progress",
              "claimed": "in progress", "in_review": "in review", "review": "in review",
              "ready to merge": "in review", "waits": "waiting", "changes requested": "done",
              "": "backlog", "specified": "done", "approved": "done"}
# The floor stage of each state (owner rule 5). STORY-502 amendment 1, D-7268, D-7276, ADR-0015.
STAGES = ["open", "on hold", "shipped", "closed"]
STATE_STAGES = {"backlog": "open", "ready": "open", "in progress": "open", "in review": "open",
                "fix round": "open", "waiting": "on hold", "blocked": "on hold",
                "released": "shipped",
                "done": "closed", "merged": "closed", "cancelled": "closed", "superseded": "closed"}
_FIX_ROUND = re.compile(r"fix round( [0-9]+)?")
# The work types of a work order (STORY-446 adds the column and `bug`; the 4 words are the words of STORY-461, Done
# when 1). The station that makes the work order gives it with `item set --type`; else the rules W2 to W6 of STORY-461
# give it from the id (`derived_work_types`).
WORK_TYPES = ["feature", "bug", "issue", "operations"]
_WT_ROADMAP = re.compile(r"(?:PLAN-)?(?:STORY|FEATURE|MILESTONE)-[0-9]+(?:[-_.:]|$)")
_WT_ISSUE = re.compile(r"(?:issue[-_.:]|backlog\.)", re.IGNORECASE)
_WT_BUG = re.compile(r"(?:bug|fix|hotfix)[-_.:]", re.IGNORECASE)
_WT_PR = re.compile(r"PR-([0-9]{1,9})(?:[-_.:]|$)", re.IGNORECASE)
# STORY-460: what a work order waits for (`items.waits_on`): a station of the team (`station:<role>`, a role of a row of
# `sessions`), a person (`human:<login>`), or an open chore (`chore:<id>`). The kinds of the snapshot: station, person,
# chore. The free text of `waits_for` stays.
WAITS_KINDS = {"station": "station", "human": "person", "chore": "chore"}
_WAITS_ON = re.compile(r"station:[a-z][a-z0-9-]{0,39}|human:[A-Za-z0-9][A-Za-z0-9._-]{0,63}"
                       r"|chore:[A-Za-z0-9][A-Za-z0-9._:-]{0,79}")
# STORY-463: the summary of the work of a work order: 1 line of 1 to 200 characters, with no control character.
_SUMMARY = re.compile(r"[^\x00-\x1f\x7f]{1,200}")
SUMMARY_ERROR = "--summary is empty, over 200 characters, or holds a control character or a new line; no change"
WAITS_ON_ERROR = ("--waits-on is not station:<a role of a session of the team>, human:<login> or chore:<an open chore "
                  "id>; no change")
# A bug is addressed when its work order reaches 1 of these states (CAPABILITY-10).
ADDRESSED_STATES = ["done", "merged", "released"]
_ROADMAP_ID = re.compile(r"(?:PLAN-)?(STORY|FEATURE|MILESTONE)-[0-9]+")
# The values of the decision tables (docs/adlc.md, section 4).
DECISION_LEVELS = ["detail", "middle", "direction"]
DECISION_CONFIDENCES = ["high", "medium", "low"]
DECISION_REVERSIBILITIES = ["reversible", "hard to reverse", "irreversible"]
DECISION_VISIBILITIES = ["visible", "hidden"]


class UsageError(Exception):
    """A bad argument that argparse cannot catch. `code` is the exit code."""

    def __init__(self, message, code=1):
        super().__init__(message)
        self.code = code


class Quiet(UsageError):
    """An exit code with no message on stderr: the command printed its report on stdout."""


def row_id(text):
    """argparse type: a row id is ASCII digits only, from 1 to ROW_ID_MAX (STORY-525). int() alone would take "1_0",
    " 7" and non-ASCII digits, and a value above the SQLite integer range would raise an OverflowError."""
    if text.isascii() and text.isdigit() and 1 <= int(text) <= ROW_ID_MAX:
        return int(text)
    raise argparse.ArgumentTypeError(f"not a whole number from 1 to {ROW_ID_MAX}")


def now_iso():
    """Return the current UTC time as ISO-8601 with second precision."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def norm_iso(text):
    """Return TEXT in the one timestamp format of this store, as UTC."""
    if text is None:
        return now_iso()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    dt = datetime.fromisoformat(text)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# argparse names the type in its error line, so the name must read well.
norm_iso.__name__ = "ISO-8601 time"


def parse_iso(text):
    """Return the datetime of a stored timestamp, or None."""
    if not text:
        return None
    return datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


class GitTimeout(UsageError):
    """A git call of main_folder did not end in its time limit. Its full process group is stopped."""


def main_folder(limit=None):
    """The main folder of the repository: the parent of the common .git folder.

    The same folder in the main checkout and in each worktree. Raises
    subprocess.CalledProcessError outside a git repository. LIMIT: the time limit of each
    git call in seconds (see rev_parse); None gives no limit, as on main.
    """
    common = rev_parse(["--path-format=absolute", "--git-common-dir"], limit)
    if os.path.basename(common) == ".git":
        return os.path.dirname(common)
    return rev_parse(["--show-toplevel"], limit)


def rev_parse(args, limit=None):
    """The stdout of 1 `git rev-parse ARGS` with no white space at its ends. The environment is the
    environment of the session in each case (the suite case `envall`).

    With LIMIT None, the call of main: no time limit. With LIMIT, git runs in its own process group,
    and on the limit the full group stops, not only git, because a git wrapper can start children
    that hold the pipes open (docs/adlc.md, rule 16, as run_git). Then GitTimeout. A git that exits
    non-zero raises subprocess.CalledProcessError in each case.
    """
    cmd = ["git", "rev-parse", *args]
    if limit is None:
        return subprocess.run(cmd, capture_output=True, text=True, check=True).stdout.strip()
    p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                         start_new_session=True)
    try:
        out, err = p.communicate(timeout=limit)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            # The group ended between the time-out and the kill. macOS answers EPERM for a group that holds only
            # zombies, so PermissionError ends the same way: as the time-out, not as a traceback with the lock held.
            pass
        try:
            p.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            # A child that left the group still holds the pipes: do not wait for it.
            p.stdout.close()
            p.stderr.close()
        raise GitTimeout(f"git did not end after {limit:g} seconds; no change (try again)") from None
    if p.returncode:
        raise subprocess.CalledProcessError(p.returncode, cmd, out, err)
    return out.strip()


def db_path(arg, make=True):
    """Find the database path from the flag, the environment or the main folder. With make=False, it makes no
    .sofa folder (a read that must leave no store, PLAN-STORY-768)."""
    if arg:
        return arg
    if os.environ.get("SOFA_STATE_DB"):
        return os.environ["SOFA_STATE_DB"]
    folder = os.path.join(main_folder(), ".sofa")
    if make:
        os.makedirs(folder, exist_ok=True)
    return os.path.join(folder, "state.db")


def open_db(path):
    """Open the database for many writers and create the schema."""
    con = sqlite3.connect(path, timeout=5)
    con.row_factory = sqlite3.Row
    # busy_timeout must be set first: the change to WAL needs an exclusive lock.
    con.execute("PRAGMA busy_timeout=5000")
    con.execute("PRAGMA journal_mode=WAL")
    con.executescript(SCHEMA)
    con.executescript(mev.SCHEMA)  # PLAN-STORY-972: merge_events and merge_scan_files
    # A store from an earlier version has no sessions.colour, items.left_over_at and items.state_was column.
    add_column(con, "sessions", "colour", "TEXT")
    # The decision sources of a decision (decision-judge role, "Decision sources and information sources").
    add_column(con, "decisions", "basis", "TEXT")
    add_column(con, "items", "left_over_at", "TEXT")
    add_column(con, "items", "state_was", "TEXT")
    # A store of sofa 15.5.0 has usage_calls with no job (STORY-520).
    add_column(con, "usage_calls", "job", "TEXT")
    # The cache write tokens of a 1-hour cache, a part of cache_write (STORY-454).
    add_column(con, "usage_calls", "cache_write_1h", "INTEGER")
    # The premium fields of a call: usage.speed and usage.inference_geo (PLAN-STORY-670, D-10581).
    add_column(con, "usage_calls", "speed", "TEXT")
    add_column(con, "usage_calls", "inference_geo", "TEXT")
    # 1 when the subagent starts of the log are in usage_children (PLAN-STORY-823, the back-fill).
    add_column(con, "usage_files", "children", "INTEGER")
    # The agent id of a call of a subagent log, and the agent type of a subagent (ADR-0039, CONSTRAINT-15): the
    # cost of each role of a story station (`story cost`).
    add_column(con, "usage_calls", "agent_id", "TEXT")
    add_column(con, "usage_children", "agent_type", "TEXT")
    # The work type of a work order (STORY-446, STORY-461).
    add_column(con, "items", "work_type", "TEXT")
    add_column(con, "items", "waits_on", "TEXT")  # STORY-460
    add_column(con, "items", "summary", "TEXT")  # STORY-463
    # The cause of a history row that the close of a landed PR wrote: pr-close or pr-sweep (STORY-510, D-10482).
    add_column(con, "item_history", "cause", "TEXT")
    # The words of a question, the reason of the recommendation and the channel of the card (STORY-458).
    for column in ("question", "reason", "channel"):
        add_column(con, "asks", column, "TEXT")
    # The question id of the hitl card of a decision (PLAN-STORY-1111, spec PLAN-STORY-1068 section 3.2).
    add_column(con, "decisions", "ask", "TEXT")
    # The Teams ID of a person (the Entra object ID). An earlier version kept it in the kv key chat.entra.<slug>.
    add_column(con, "people", "teams_id", "TEXT")
    # The decision that a veto or a correction supersedes, and which of the 2 the row is (PLAN-STORY-1342).
    add_column(con, "decisions", "supersedes", "TEXT")
    add_column(con, "decisions", "kind", "TEXT")
    # The pages, roles and ids of decision-judge: a person reads the summary, and no person reads this (PLAN-STORY-1363).
    add_column(con, "decisions", "note", "TEXT")
    guard_decisions(con)  # the last step, because the update trigger names each column
    return con


def add_column(con, table, column, decl):
    """Add a column that an old store has not. Many processes can open an old store at the same time: the
    process that loses the race gets `duplicate column name`, and the column is there, so that error is no failure."""
    if column in [row[1] for row in con.execute(f"PRAGMA table_info({table})")]:
        return
    try:
        con.execute(f"ALTER TABLE {table} ADD COLUMN {column} {decl}")
    except sqlite3.OperationalError as error:
        if "duplicate column name" not in str(error):
            raise


def blank_to_none(value):
    """An empty string clears a field; None keeps the old value."""
    return None if value == "" else value


# --- sessions ---

def cmd_session_upsert(con, a):
    """Insert or update a session. `since` changes with the state, and at a restart (STORY-502, row 17). A restart is
    an upsert of a name whose stored id and whose new id both have the form of a session id (_UUID) and are not equal.
    At a restart, the work orders of the name that are started and older than --at get the mark left_over_at. A
    roadmap row has no mark: it follows its page. An empty --id keeps the stored id. The upsert maps the known old
    state words first (D-7221). The 3 steps are 1 write transaction. A restart with no --state sets the state live,
    because the new session runs (PLAN-STORY-1124, section 5)."""
    if a.no_id:
        a.id = None
    if a.id and not _UUID.fullmatch(a.id):
        raise UsageError('session upsert: --id does not have the form of a session id; give --id '
                         '"$CLAUDE_CODE_SESSION_ID" as station step 3 says; no change', 2)
    at = a.at
    # PLAN-STORY-858, decisions 4 to 7: the form check applies when --role is not empty and the team prefix is known.
    # The probe of the session list runs only when another row of the same role and number is there, and before the
    # write lock, so most starts make no read and a slow `claude agents` holds no lock.
    prefix = team_prefix(a) if a.role else None
    probed, sessions_read = False, None
    if prefix is not None and team_form(prefix, a.role).fullmatch(a.name):
        number = name_number(a.name)
        if any(name_number(r[0]) == number for r in con.execute(
                "SELECT name FROM sessions WHERE role = ? AND name <> ?", (a.role, a.name))):
            probed, sessions_read = True, session_liveness()
    con.execute("BEGIN IMMEDIATE")
    try:
        _, _, _, changed = map_old_states(con, False)
        fill_work_types(con)
        # Row 19 of STORY-503: under the write lock, after the map and before the upsert (D-7358).
        refuse_retired(con, a, "sessions", a.name, "--name")
        refuse_retired(con, a, "items", a.item, "--item")
        refuse_private_key(con, "session upsert", "sessions", a.name)
        refuse_private_key(con, "session upsert", "items", a.item, "--item")
        if prefix is not None and not team_form(prefix, a.role).fullmatch(a.name):
            raise UsageError("session upsert: --name does not have the form <team prefix>-<role>[-n] of --role; no "
                             "change (start the session with a name of that form)", 2)
        refuse_second_live_row(con, a, probed, sessions_read)
        old = con.execute("SELECT id FROM sessions WHERE name = ?", (a.name,)).fetchone()
        old_id = old["id"] if old else None
        if a.id == "" and old_id is None:
            raise UsageError('session upsert: --id is empty and the name has no stored session id, so '
                             'CLAUDE_CODE_SESSION_ID is empty or not set; give --id "$CLAUDE_CODE_SESSION_ID" as station '
                             'step 3 says, or --no-id for a row with no session id; no change', 2)
        restart = bool(old_id and a.id and _UUID.fullmatch(old_id) and _UUID.fullmatch(a.id) and old_id != a.id)
        con.execute("""
            INSERT INTO sessions (name, id, role, model, state, item, since, free_since)
            VALUES (:name, NULLIF(:id, ''), :role, :model, COALESCE(:state, 'live'), :item, :at, NULL)
            ON CONFLICT(name) DO UPDATE SET
                id = COALESCE(NULLIF(excluded.id, ''), sessions.id),
                role = excluded.role,
                model = COALESCE(excluded.model, sessions.model),
                state = COALESCE(:state, CASE WHEN :restart THEN 'live' ELSE sessions.state END),
                item = COALESCE(excluded.item, sessions.item),
                since = CASE WHEN :restart OR (:state IS NOT NULL AND :state IS NOT sessions.state)
                             THEN excluded.since ELSE sessions.since END,
                free_since = CASE WHEN excluded.item IS NOT NULL THEN NULL ELSE sessions.free_since END
        """, dict(name=a.name, id=a.id, role=a.role, model=a.model,
                  state=a.state, item=a.item, at=at, restart=restart))
        if restart:
            # SQLite has no regex, so the ids are read first and filtered here.
            marks = ", ".join("?" for _ in STARTED_STATES)
            ids = [r["id"] for r in con.execute(
                f"SELECT id FROM items WHERE session = ? AND state IN ({marks}) AND updated_at < ? "
                "AND left_over_at IS NULL", [a.name, *STARTED_STATES, at])]
            for item_id in ids:
                if not _ROADMAP_ID.fullmatch(item_id):
                    con.execute("UPDATE items SET left_over_at = ? WHERE id = ?", (at, item_id))
        # STORY-445: the station keeps each of its session ids, so `usage scan` reads the logs of each start.
        if a.id and _UUID.fullmatch(a.id):
            con.execute("INSERT OR IGNORE INTO usage_logs (name, id, at) VALUES (?, ?, ?)", (a.name, a.id, at))
        con.commit()
    except BaseException:
        con.rollback()
        raise
    report_map(changed)


def refuse_second_live_row(con, a, probed, sessions_read):
    """PLAN-STORY-858, decisions 5 and 6: under the write lock, refuse (exit 1) when the row is live after the write and
    another row of the same role and number has the liveness live. Only `live` refuses: `unknown` (a failed read, a
    row with no id) and `stopped` never refuse. The same name never refuses itself. The --id of the upsert is removed
    from the read first, because liveness_of also reads the ids of usage_logs, and an old row can hold that id."""
    if not probed or sessions_read is None:
        return
    stored = con.execute("SELECT state, id FROM sessions WHERE name = ?", (a.name,)).fetchone()
    # PLAN-STORY-1124, section 5: a restart (a new id for the name) with no --state writes live, so it is checked too.
    restart = bool(stored and stored[1] and a.id and _UUID.fullmatch(stored[1]) and _UUID.fullmatch(a.id)
                   and stored[1] != a.id)
    if not (a.state == "live" or (a.state is None and (stored is None or stored[0] == "live" or restart))):
        return
    number = name_number(a.name)
    words = liveness_of(con, {k: v for k, v in sessions_read.items() if k != a.id})
    for r in con.execute("SELECT name FROM sessions WHERE role = ? AND name <> ? ORDER BY name", (a.role, a.name)):
        if name_number(r[0]) == number and words.get(r[0]) == LIVENESS_WORDS[0]:
            raise UsageError(f"session upsert: the row {r[0]} has the same role and number and runs; no change (stop "
                             "that session, or remove its row)", 1)


def cmd_session_free(con, a):
    """Set the session item to NULL and record when it became free."""
    con.execute("UPDATE sessions SET item = NULL, free_since = ? WHERE name = ?", (a.at, a.name))
    con.commit()


def cmd_session_colour(con, a):
    """Record the colour that /color set in the session. A row is created when it is not there."""
    con.execute("BEGIN IMMEDIATE")  # T1: the check and the write under 1 write lock
    refuse_retired(con, a, "sessions", a.name, "--name")
    refuse_private_key(con, "session colour", "sessions", a.name)
    con.execute("INSERT INTO sessions (name, state, since) VALUES (?, 'live', ?) "
                "ON CONFLICT(name) DO NOTHING", (a.name, a.at))
    con.execute("UPDATE sessions SET colour = ? WHERE name = ?", (a.colour, a.name))
    con.commit()


def cmd_session_heartbeat(con, a):
    """Record a heartbeat. A session row is created when it is not there. The row gets the state live, with a new
    `since` when the state changes (PLAN-STORY-1124, section 5)."""
    con.execute("BEGIN IMMEDIATE")  # T1: the check and the write under 1 write lock
    refuse_retired(con, a, "sessions", a.name, "--name")
    refuse_private_key(con, "session heartbeat", "sessions", a.name)
    con.execute("INSERT INTO sessions (name, state, since) VALUES (?, 'live', ?) "
                "ON CONFLICT(name) DO NOTHING", (a.name, a.at))
    # PLAN-STORY-1124, section 5: only a running session sends a heartbeat, so its row is live.
    con.execute("UPDATE sessions SET since = ? WHERE name = ? AND state IS NOT 'live'", (a.at, a.name))
    con.execute("UPDATE sessions SET last_heartbeat = ?, state = 'live' WHERE name = ?", (a.at, a.name))
    con.execute("INSERT INTO heartbeats (name, at) VALUES (?, ?)", (a.name, a.at))
    con.commit()


def cmd_session_list(con, a):
    """Print all sessions. The store state follows the pid (PLAN-STORY-1124, section 5, D-12011): the command reads
    the probe of PLAN-STORY-1041 first, outside a transaction, with the limit SESSION_LIST_LIMIT (the variable
    SOFA_SESSION_LIST_LIMIT sets a shorter limit in tests only). With a good read, 1 write transaction sets `state`
    of each row to its liveness word when the word is live or stopped and is not the stored state, with `since` at
    the time of the call. A row with the word unknown keeps its state. A read that fails or reaches the limit is a
    failed read: the command writes nothing, and each row has the liveness unknown. Each JSON row has the key
    `liveness`; the text form has no new column. This command is the 1 writer of the probe result.
    With --read-only it prints the rows as they are: no probe, no write and no `liveness` key. A read-only caller
    uses it (`sofa_resume.py duplicates`, PLAN-STORY-964: that check writes no store row)."""
    if a.read_only:
        emit(con.execute("SELECT * FROM sessions ORDER BY name").fetchall(), a.json,
             ["name", "id", "role", "model", "state", "item", "since", "last_heartbeat", "free_since", "colour"])
        return
    sessions_read = session_liveness()
    if sessions_read is None:
        words = {}
    else:
        con.execute("BEGIN IMMEDIATE")
        try:
            words = liveness_of(con, sessions_read)
            for r in con.execute("SELECT name, state FROM sessions").fetchall():
                word = words.get(r["name"])
                if word in LIVENESS_WORDS[:2] and word != r["state"]:
                    con.execute("UPDATE sessions SET state = ?, since = ? WHERE name = ?", (word, a.at, r["name"]))
            con.commit()
        except BaseException:
            con.rollback()
            raise
    rows = con.execute("SELECT * FROM sessions ORDER BY name").fetchall()
    if a.json:
        print(json.dumps([{**dict(r), "liveness": words.get(r["name"], LIVENESS_WORDS[2])} for r in rows]))
        return
    emit(rows, False, ["name", "id", "role", "model", "state", "item", "since",
                       "last_heartbeat", "free_since", "colour"])


def id_item(name, row, holders):
    """1 id of the session NAME in usage_logs. `own` is the 1 rule for the ids of a session: an id that a sessions row
    of another name holds is not an id of NAME (PLAN-STORY-1152). `sofa_resume.py` reads `own` from
    `session ids --json`, and the busy copy check of `sofa_lifecycle.py` reads it from `name_ids`."""
    return {"id": row["id"], "at": row["at"], "holders": sorted(holders), "own": all(h == name for h in holders)}


def id_holders(con):
    """Each id of a sessions row: the names of its rows."""
    holders = {}
    for r in con.execute("SELECT id, name FROM sessions"):
        holders.setdefault(r["id"], []).append(r["name"])
    return holders


def name_ids(con, name):
    """The `id_item` of each id that usage_logs holds for NAME, oldest first."""
    holders = id_holders(con)
    return [id_item(name, r, holders.get(r["id"], []))
            for r in con.execute("SELECT id, at FROM usage_logs WHERE name = ? ORDER BY at, id", (name,))]


def cmd_session_ids(con, a):
    """Print each full session id that usage_logs holds for the name, oldest first (PLAN-STORY-768). With --json,
    each item also has `holders`, the names of the sessions rows that hold the id, and `own`. con is None when there is
    no store: then the name has no ids."""
    if getattr(a, "all", False):
        return session_ids_all(con, a)
    items = []
    if con is not None:
        try:
            items = name_ids(con, a.name)
        except sqlite3.OperationalError as e:
            if "no such table" not in str(e):
                raise
            items = []
    if a.json:
        print(json.dumps(items))
        return
    for item in items:
        print(item["id"])


def session_ids_all(con, a):
    """`session ids --all` (PLAN-STORY-1021): the ids of each name of usage_logs in 1 read, as 1 JSON object.
    2 SELECTs; the names are sorted in Python, so the order does not depend on the collation of SQLite. Each item
    is the item of the per-name form. A name with no usage_logs row is not a key. No store or no table: {}."""
    out = {}
    if con is not None:
        try:
            holders = id_holders(con)
            grouped = {}
            for r in con.execute("SELECT name, id, at FROM usage_logs ORDER BY at, id"):
                grouped.setdefault(r["name"], []).append(id_item(r["name"], r, holders.get(r["id"], [])))
            out = {name: grouped[name] for name in sorted(grouped)}
        except sqlite3.OperationalError as e:
            if "no such table" not in str(e):
                raise
            out = {}
    if a.json:
        print(json.dumps(out))
        return
    for name, items in out.items():
        for item in items:
            print(f"{name} {item['id']}")


def run_read_only(a):
    """Run a leaf that makes no store: no .sofa folder, no file, no schema. A missing file is an empty store."""
    path = a.db_path = db_path(a.db, make=False)
    if not os.path.isfile(path):
        a.func(None, a)
        return
    con = open_read(path)
    con.row_factory = sqlite3.Row
    try:
        con.execute("PRAGMA busy_timeout=5000")
        a.func(con, a)
    finally:
        con.close()


# --- items ---

def plain(text):
    """TEXT with each control character and each line separator (U+2028, U+2029) changed to ?, so a message or a
    table cell is 1 line."""
    return re.sub(r"[\x00-\x1f\x7f-\x9f  ]", "?", text)


def state_hint(word):
    """The new word of a known old state word, or None."""
    if word in OLD_STATES:
        return OLD_STATES[word]
    if _FIX_ROUND.fullmatch(word):
        return "fix round"
    return None


def map_old_states(con, unknown_to_blocked):
    """Change the old state words of the items rows to the words of ITEM_STATES (D-7221). It runs in the transaction
    of its caller and does not commit, so a refusal of the caller rolls it back. A known old word gets its new word
    (OLD_STATES, a numbered fix round, NULL). Another word gets `blocked` when UNKNOWN_TO_BLOCKED is true, else it
    stays. The map changes only `state` and `state_was` (the first old word is kept), so the age and the holder of a
    row stay true. It returns the count of each pair (old word, new word), the (id, old word) of each row that got
    `blocked`, the (id, word) of each row that stayed, and the (id, old word, new word) of each row that it changed.
    When no row has an old word, it reads 1 query and writes nothing."""
    marks = ", ".join("?" for _ in ITEM_STATES)
    rows = con.execute(f"SELECT id, state FROM items WHERE state IS NULL OR state NOT IN ({marks})",
                       ITEM_STATES).fetchall()
    pairs, blocked, stayed, changed = {}, [], [], []
    for row in rows:
        old = row["state"]
        if old in OLD_STATES:
            new = OLD_STATES[old]
        elif old is not None and _FIX_ROUND.fullmatch(old):
            new = "fix round"
        elif old is None:
            new = "backlog"
        elif unknown_to_blocked:
            new = "blocked"
            blocked.append((row["id"], old))
        else:
            stayed.append((row["id"], old))
            continue
        con.execute("UPDATE items SET state_was = COALESCE(state_was, state), state = :new WHERE id = :id",
                    dict(new=new, id=row["id"]))
        pairs[(old, new)] = pairs.get((old, new), 0) + 1
        changed.append((row["id"], old, new))
    return pairs, blocked, stayed, changed


def derived_work_types(rows):
    """The work type of each row of ROWS (each with `id`, `pr` and `work_type`), by the rules of STORY-461: W1 a stored
    work type wins; W2 a row of a roadmap story, feature or milestone (also its work orders) is `feature`; W3 `issue-*`
    and `backlog.*` are `issue`; W4 `bug-*`, `fix-*` and `hotfix-*` are `bug`; W5 `PR-<n>-*` has the work type of the row
    that holds the PR n; W6 each other row is `operations`."""
    stored = {r["id"]: r["work_type"] for r in rows}
    holder = {}
    for r in sorted(rows, key=lambda r: r["id"]):
        if r["pr"] and not _WT_PR.match(r["id"]):
            holder.setdefault(str(r["pr"]).lstrip("#"), r["id"])

    def kind(rid, seen):
        if stored.get(rid) in WORK_TYPES:
            return stored[rid]
        if _WT_ROADMAP.match(rid):
            return "feature"
        if _WT_ISSUE.match(rid):
            return "issue"
        if _WT_BUG.match(rid):
            return "bug"
        m = _WT_PR.match(rid)
        if m and holder.get(m.group(1)) not in (None, *seen):
            return kind(holder[m.group(1)], seen | {rid})
        return "operations"
    return {r["id"]: kind(r["id"], {r["id"]}) for r in rows}


def fill_work_types(con):
    """Give each items row with no work type (or a word that is not a work type) the work type of the rules of
    STORY-461. It runs in the write transaction of its caller (item set, session upsert, item migrate) and does not
    commit. It returns the count of the rows that got each work type."""
    rows = con.execute("SELECT id, pr, work_type FROM items").fetchall()
    kinds = derived_work_types(rows)
    counts = {}
    for r in rows:
        if r["work_type"] not in WORK_TYPES:
            con.execute("UPDATE items SET work_type = ? WHERE id = ?", (kinds[r["id"]], r["id"]))
            counts[kinds[r["id"]]] = counts.get(kinds[r["id"]], 0) + 1
    return counts


def report_map(changed, own_id=None):
    """Print 1 line on stderr for each row that the map changed, except the row OWN_ID (D-7349): `<id>: <old> -> <new>`.
    The caller prints after the commit, so a refusal that rolled the map back prints nothing."""
    for item_id, old, new in changed:
        if item_id != own_id:
            word = "NULL" if old is None else (old if old != "" else '""')
            print(f"{plain(item_id)}: {plain(word)} -> {new}", file=sys.stderr)


def caller_names(con):
    """The names of the sessions rows whose id is $CLAUDE_CODE_SESSION_ID: the caller. An empty set means
    that the caller is unknown (the variable is not set or is empty, or no row has that id), and no guard
    of the caller runs. STORY-469 uses this function too."""
    sid = os.environ.get("CLAUDE_CODE_SESSION_ID")
    if not sid:
        return set()
    return {r["name"] for r in con.execute("SELECT name FROM sessions WHERE id = ?", (sid,))}


HELD_ITEM_STATES = ("waiting", "blocked")


def check_item_set(con, a):
    """The refusals of item set that need the old row. Raise UsageError (exit 2). The caller holds the write lock."""
    old = con.execute("SELECT * FROM items WHERE id = ?", (a.id,)).fetchone()
    if a.state is None and old is None:
        raise UsageError(f"item {a.id} is new; give --state", 2)
    names = caller_names(con)
    stored = (old["session"] if old else None) or ""
    roadmap = bool(_ROADMAP_ID.fullmatch(a.id))
    # The reopen guard (row 2).
    if old is not None and old["state"] in CLOSED_STATES and a.state in OPEN_STATES and not a.reopen:
        raise UsageError(f"item {a.id} is {plain(old['state'])}; a closed row opens again only with --reopen (STORY-502)", 2)
    # The session guard (row 3): a session writes only its own name.
    if names and a.session is not None:
        own = (old is None or stored in names) if a.session == "" else a.session in names
        if not own:
            raise UsageError(f"--session {plain(a.session)} is not your session (you are {', '.join(sorted(names))}); "
                             "a session writes only its own rows (station rule 6)", 2)
    # The owner guard (row 4): a work order of another session. A roadmap row is outside it.
    if names and old is not None and not roadmap and stored.strip() != "" and stored not in names and not a.take_over:
        raise UsageError(f"item {a.id} is a work order of {plain(stored)}; a session writes only its own rows "
                         "(give --take-over only when a TASK gives you this work order)", 2)
    # The holder rule (row 30): a work order always has a holder. It does not read the caller.
    # The raw --session value counts here (blank_to_none comes later), and a new row has no old session.
    after = a.session if a.session is not None else stored
    if not roadmap and (after or "").strip() == "":
        raise UsageError(f"item {a.id} is a work order with no holder; give --session <your name> (owner rule 4)", 2)
    # The reason rule (STORY-511, owner rule 7): a work order that goes to waiting or blocked says what it waits for.
    # A stored text passes; --waits-on alone does not; a write with no --state is not checked.
    if not roadmap and a.state in HELD_ITEM_STATES:
        reason = a.waits_for if a.waits_for is not None else (old["waits_for"] if old is not None else None)
        if (reason or "").strip() == "":
            raise UsageError(f"item {a.id}: --state {a.state} needs --waits-for <what it waits for> (owner rule 7); "
                             "no change", 2)
    # The form of --session (security issue 2354): the name form of `session upsert --name`. '' clears a roadmap row.
    if a.session and not _NAME.fullmatch(a.session):
        raise UsageError(f"--session {plain(a.session)} is not a session name (form [a-z0-9][a-z0-9._-]{{0,63}})", 2)


def cmd_item_set(con, a):
    """Insert or update an item. Omitted flags keep the old value. '' clears --pr, --branch, --worktree,
    --waits-for, and --session of a roadmap row. '' for --id, --state, or --session of a work order exits 2. '' for
    --type gives the row the work type of the rules of STORY-461, so no row stays with no work type."""
    check_item_forms(a)
    caller = gate_caller(con, item_station(con, a.id, a.session))  # PLAN-STORY-1000: before the write lock
    # 1 write transaction: the reads and the write are 1 step. A refusal rolls back and writes nothing.
    con.execute("BEGIN IMMEDIATE")
    try:
        attempt_gate(con, item_station(con, a.id, a.session), caller)
        kept, changed = apply_item_set(con, a)
        con.commit()
    except BaseException:
        con.rollback()
        raise
    if kept:
        print(f"{plain(a.id)}: merged stays (closed by its PR)", file=sys.stderr)
    report_map(changed, a.id)


def check_item_forms(a):
    """The checks of item set that do not read the store."""
    if not _ID.fullmatch(a.id):
        raise UsageError(f"item id {plain(a.id)} is not in the form [A-Za-z0-9][A-Za-z0-9._:-]{{0,79}}", 2)
    if a.state is not None and a.state not in ITEM_STATES:
        hint = state_hint(a.state)
        raise UsageError(f"{plain(a.state)} is not a state of an item row; use 1 of: {', '.join(ITEM_STATES)}"
                         + (f' (use "{hint}")' if hint else ""), 2)
    if a.take_over and a.session is None:
        raise UsageError("--take-over needs --session <your name>", 2)
    if a.work_type is not None and a.work_type not in WORK_TYPES and a.work_type != "":
        raise UsageError(f"--type {plain(a.work_type)} is not a work type; use 1 of: {', '.join(WORK_TYPES)}", 2)
    if a.waits_on and not _WAITS_ON.fullmatch(a.waits_on):
        raise UsageError(WAITS_ON_ERROR, 2)
    if a.summary and not _SUMMARY.fullmatch(a.summary):
        raise UsageError(SUMMARY_ERROR, 2)


def apply_item_set(con, a):
    """The checks and the write of item set. The caller checked the forms and holds the write lock. Return (kept,
    changed): kept is True when the row stays merged (STORY-510), changed is the rows that the map changed."""
    _, _, _, changed = map_old_states(con, False)
    fill_work_types(con)
    # Row 19 of STORY-503: after the map and before the guards of check_item_set, so a key that the operator took
    # out gets the message of row 19, not a guard message (D-7358).
    refuse_retired(con, a, "items", a.id, "--id")
    refuse_retired(con, a, "sessions", a.session, "--session")
    check_item_set(con, a)
    check_waits_on(con, a.waits_on)
    refuse_login_in_keys(con, "item set", a.waits_on)
    refuse_private_key(con, "item set", "items", a.id)
    refuse_private_key(con, "item set", "sessions", a.session, "--session")
    old = con.execute("SELECT state FROM items WHERE id = ?", (a.id,)).fetchone()
    kept = a.state == "done" and closed_by_pr(con, a.id, old)
    if kept:
        a.state = None  # STORY-510, D-10483: the row keeps merged, and the other flags are written
    write_item(con, a)
    fill_work_types(con)
    record_history(con, a, old["state"] if old else None, old is None)
    return kept, changed


def check_waits_on(con, value):
    """The checks of `--waits-on` that read the store (STORY-460, Done when 2): a station is a role of a row of
    `sessions`, and a chore is an open chore. The caller holds the write lock; a refusal exits 2 and names no value."""
    if not value:
        return
    kind, _, name = value.partition(":")
    if kind == "station" and not con.execute("SELECT 1 FROM sessions WHERE role = ?", (name,)).fetchone():
        raise UsageError(WAITS_ON_ERROR, 2)
    if kind == "chore" and not con.execute("SELECT 1 FROM chores WHERE id = ? AND state = 'open'", (name,)).fetchone():
        raise UsageError(WAITS_ON_ERROR, 2)


def record_history(con, a, old_state, new):
    """Add 1 row of item_history when item set made the row (NEW) or changed its state (STORY-446, Done when 1). The
    role is the role of the caller (CLAUDE_CODE_SESSION_ID), else the role of the session that holds the row, else
    null. The caller holds the write lock."""
    row = con.execute("SELECT state, session FROM items WHERE id = ?", (a.id,)).fetchone()
    if not new and row["state"] == old_state:
        return
    names = sorted(caller_names(con)) or ([row["session"]] if row["session"] else [])
    role = None
    if names:
        found = con.execute(f"SELECT role FROM sessions WHERE name IN ({','.join('?' * len(names))}) ORDER BY name",
                            names).fetchone()
        role = found["role"] if found else None
    con.execute("INSERT INTO item_history (item, old_state, new_state, at, role) VALUES (?, ?, ?, ?, ?)",
                (a.id, old_state, row["state"], a.at, role))


def write_item(con, a):
    """The upsert of item set. The caller checked the refusals and holds the write lock."""
    con.execute("""
        INSERT INTO items (id, state, pr, branch, worktree, waits_for, session,
                           picked_up_at, released_at, updated_at, work_type, waits_on, summary)
        VALUES (:id, :state, :pr, :branch, :worktree, :waits_for, :session,
                :at, CASE WHEN :state = 'released' THEN :at END, :at, :work_type, :waits_on, :summary)
        ON CONFLICT(id) DO UPDATE SET
            state = CASE WHEN :state_given THEN excluded.state ELSE items.state END,
            pr = CASE WHEN :pr_given THEN excluded.pr ELSE items.pr END,
            branch = CASE WHEN :branch_given THEN excluded.branch ELSE items.branch END,
            worktree = CASE WHEN :worktree_given THEN excluded.worktree ELSE items.worktree END,
            waits_for = CASE WHEN :waits_for_given THEN excluded.waits_for ELSE items.waits_for END,
            session = CASE WHEN :session_given THEN excluded.session ELSE items.session END,
            work_type = CASE WHEN :work_type_given THEN excluded.work_type ELSE items.work_type END,
            waits_on = CASE WHEN :waits_on_given THEN excluded.waits_on ELSE items.waits_on END,
            summary = CASE WHEN :summary_given THEN excluded.summary ELSE items.summary END,
            released_at = CASE WHEN excluded.state = 'released'
                               THEN COALESCE(items.released_at, excluded.updated_at)
                               ELSE items.released_at END,
            left_over_at = NULL,
            state_was = NULL,
            updated_at = excluded.updated_at
    """, dict(id=a.id, state=a.state, state_given=a.state is not None, at=a.at,
              pr=blank_to_none(a.pr), pr_given=a.pr is not None,
              branch=blank_to_none(a.branch), branch_given=a.branch is not None,
              worktree=blank_to_none(a.worktree), worktree_given=a.worktree is not None,
              waits_for=blank_to_none(a.waits_for), waits_for_given=a.waits_for is not None,
              session=blank_to_none(a.session), session_given=a.session is not None,
              work_type=blank_to_none(a.work_type), work_type_given=a.work_type is not None,
              waits_on=blank_to_none(a.waits_on), waits_on_given=a.waits_on is not None,
              summary=blank_to_none(a.summary), summary_given=a.summary is not None))


# --- STORY-510: when a PR lands on main, each open work order of that PR closes in the same step ---
PR_CLOSE_CAUSES = ("pr-close", "pr-sweep")
SWEEP_LOCKED = "sweep: the store is locked; no row closed"


def closed_by_pr(con, item, old):
    """True when the row ITEM is merged and the close of its landed PR wrote its last history row (D-10483)."""
    if old is None or old["state"] != "merged":
        return False
    last = con.execute("SELECT cause FROM item_history WHERE item = ? ORDER BY id DESC LIMIT 1", (item,)).fetchone()
    return last is not None and last["cause"] in PR_CLOSE_CAUSES


def landed_rows(con, prs):
    """The rows that the close of the landed PRs PRS ({PR number as text: landed time}) closes (D-10480), in the order of
    their ids, as (id, old state, new state). A row closes when it is a work order (not a roadmap row), its pr is a PR of
    PRS, its state is not in CLOSED_STATES, and no history row gives it an open state after the landed time (a reopen,
    the row that made it, or another change to an open state). A row with a branch gets merged, another row done."""
    marks = ", ".join("?" for _ in CLOSED_STATES)
    out = []
    for row in con.execute(f"SELECT id, state, pr, branch FROM items WHERE pr IS NOT NULL "
                           f"AND (state IS NULL OR state NOT IN ({marks})) ORDER BY id", CLOSED_STATES):
        landed = prs.get(str(row["pr"]))
        if landed is None or _ROADMAP_ID.fullmatch(row["id"]):
            continue
        late = con.execute(f"SELECT 1 FROM item_history WHERE item = ? AND at > ? "
                           f"AND (new_state IS NULL OR new_state NOT IN ({marks})) LIMIT 1",
                           [row["id"], landed, *CLOSED_STATES]).fetchone()
        if late is None:
            out.append((row["id"], row["state"], "merged" if (row["branch"] or "").strip() else "done"))
    return out


def close_landed(con, prs, at, cause):
    """Close the rows of the landed PRs PRS at the time AT with the cause CAUSE, and return them (landed_rows). A plain
    read comes first: only when a row must close, it takes the write lock and finds the rows again under it. Each row
    gets its new state, updated_at AT and no left_over_at, and 1 history row with the role of the caller (null when the
    caller is unknown). It prints nothing."""
    prs = {pr: when for pr, when in prs.items() if when}
    if not prs or not landed_rows(con, prs):
        return []
    con.execute("BEGIN IMMEDIATE")
    try:
        rows = landed_rows(con, prs)
        names = sorted(caller_names(con))
        found = names and con.execute(f"SELECT role FROM sessions WHERE name IN ({','.join('?' * len(names))}) "
                                      "ORDER BY name", names).fetchone()
        role = found["role"] if found else None
        for item, old, new in rows:
            con.execute("UPDATE items SET state = ?, updated_at = ?, left_over_at = NULL WHERE id = ?", (new, at, item))
            con.execute("INSERT INTO item_history (item, old_state, new_state, at, role, cause) VALUES (?, ?, ?, ?, ?, ?)",
                        (item, old, new, at, role, cause))
        con.commit()
    except BaseException:
        con.rollback()
        raise
    return rows


def landed_by(landed, at):
    """{PR number: landed time} of each landed change of LANDED (read_landed) whose time is not after AT."""
    return {pr: entry[3] for pr, entry in (landed or {}).items() if entry[3] and entry[3] <= at}


def sweep_landed(con, landed, at):
    """The sweep of snapshot_dict (D-10481): close the rows of each PR that landed by AT, and delete its review_waits
    rows as `item sweep` does (PLAN-STORY-1078), so a PR that lands with no merger keeps no row. It prints nothing on
    stdout. When the write lock is refused, print SWEEP_LOCKED on stderr and go on with the rows that are closed."""
    prs = landed_by(landed, at)
    rows = []
    try:
        rows = close_landed(con, prs, at, "pr-sweep")
        close_review_waits(con, [int(pr) for pr in prs if pr.isascii() and pr.isdigit()])
    except sqlite3.OperationalError as error:
        if "locked" not in str(error) and "busy" not in str(error):
            raise
        print(SWEEP_LOCKED, file=sys.stderr)
    return rows


def print_closed(rows):
    for item, old, new in rows:
        print(f"{plain(item)}: {plain(old if old is not None else 'none')} -> {new}")


def close_review_waits(con, prs):
    """Delete the review_waits rows of the landed PRs PRS (PLAN-STORY-1078), and return their count. A PR on main waits
    for no review role, also when it has no open work order: a TASK that waits in the queue of a session has no work
    order, so this delete does not depend on the rows of close_landed. A plain read comes first: with no row, it takes
    no write lock and writes nothing."""
    prs = sorted(set(prs))
    marks = ", ".join("?" for _ in prs)
    if not prs or con.execute(f"SELECT 1 FROM review_waits WHERE pr IN ({marks}) LIMIT 1", prs).fetchone() is None:
        return 0
    con.execute("BEGIN IMMEDIATE")
    try:
        count = con.execute(f"DELETE FROM review_waits WHERE pr IN ({marks})", prs).rowcount
        con.commit()
    except BaseException:
        con.rollback()
        raise
    return count


def print_review_waits(leaf, count):
    """The line of `item close --pr` and `item sweep` for the review_waits rows; no line when no row went."""
    if count:
        print(f"{leaf}: {count} review waits closed")


CLOSE_STATES = ("done", "cancelled", "waiting")
CLOSE_FLAGS = ("id", "state", "session", "msg_type", "to_name", "subject")
# The open states that start a round of item close (PLAN-STORY-680): each open state but waiting.
ROUND_STATES = tuple(s for s in OPEN_STATES if s != "waiting")


def cmd_item_close(con, a):
    """`item close --pr N` closes the rows of a landed PR (close_pr). `item close --id W ...` (PLAN-STORY-680) does
    the item set of W and the message log of its header in 1 transaction, with 1 request key."""
    if a.pr is not None:
        given = [f for f in CLOSE_FLAGS + ("waits_for", "request") if getattr(a, f) is not None]
        if given:
            raise UsageError("item close: --pr closes the rows of a PR; give no other flag", 2)
        return close_pr(con, a)
    missing = [f for f in CLOSE_FLAGS if getattr(a, f) is None]
    if missing:
        flags = {"msg_type": "--type", "to_name": "--to"}
        raise UsageError("item close: give --pr N, or --id, --state, --session, --type, --to and --subject; missing: "
                         + ", ".join(flags.get(f, "--" + f.replace("_", "-")) for f in missing), 2)
    if a.state not in CLOSE_STATES:
        raise UsageError(f"item close: --state {plain(a.state)} is not 1 of: {', '.join(CLOSE_STATES)}", 2)
    item = argparse.Namespace(id=a.id, state=a.state, pr=None, branch=None, worktree=None, waits_for=a.waits_for,
                              session=a.session, reopen=False, work_type=None, waits_on=None, summary=None,
                              take_over=False, at=a.at, db=getattr(a, "db", None))
    check_item_forms(item)
    if a.request is not None:
        check_request_key(a.request)
    caller = gate_caller(con, a.session)  # PLAN-STORY-1000; `item close --pr` is not gated (it closes rows of others)
    con.execute("BEGIN IMMEDIATE")
    result = {}
    try:
        attempt_gate(con, a.session, caller)
        key = a.request
        if key is None:
            marks = ", ".join("?" for _ in ROUND_STATES)
            rounds = con.execute(f"SELECT COUNT(*) FROM item_history WHERE item = ? AND new_state IN ({marks})",
                                 (a.id, *ROUND_STATES)).fetchone()[0]
            key = f"{a.id}\0{a.msg_type}\0{rounds}"

        def write():
            result["set"] = apply_item_set(con, item)
            con.execute("INSERT INTO messages (type, from_name, to_name, subject, at) VALUES (?, ?, ?, ?, ?)",
                        (a.msg_type, a.session, a.to_name, a.subject, a.at))
        with_request(con, a, "item close", key,
                     [a.id, a.state, a.waits_for, a.session, a.msg_type, a.to_name, a.subject], write)
        con.commit()
    except BaseException:
        con.rollback()
        raise
    if result:
        kept, changed = result["set"]
        if kept:
            print(f"{plain(a.id)}: merged stays (closed by its PR)", file=sys.stderr)
        report_map(changed, a.id)


def close_pr(con, a):
    """`item close --pr N` (STORY-510, D-10481): close the open work orders of the landed PR N. An exception to the owner
    guard: it writes the rows of other sessions with no --take-over, and only the rows of landed_rows. Exit 2 when N is
    not on origin/main."""
    entry = (read_landed(a.db_path) or {}).get(str(a.pr))
    if entry is None or not entry[3]:
        raise UsageError(f"item close: PR {a.pr} is not on origin/main; run git fetch origin main, then try again", 2)
    rows = close_landed(con, {str(a.pr): entry[3]}, a.at, "pr-close")
    waits = close_review_waits(con, [a.pr])
    print_closed(rows)
    print(f"item close: PR {a.pr}: {len(rows)} rows closed")
    print_review_waits("item close", waits)


def cmd_item_sweep(con, a):
    """`item sweep` (STORY-510): the sweep of the snapshot, with no snapshot."""
    landed = landed_by(read_landed(a.db_path), a.at)
    rows = close_landed(con, landed, a.at, "pr-sweep")
    waits = close_review_waits(con, [int(pr) for pr in landed if pr.isascii() and pr.isdigit()])
    print_closed(rows)
    print(f"item sweep: {len(rows)} rows closed")
    print_review_waits("item sweep", waits)


def cmd_item_migrate(con, a):
    """Change each old state word of the items rows to a word of ITEM_STATES (D-7221). A word that the map does not
    know gets `blocked`, and the output names its row. Each row with no work type gets the work type of STORY-461, and
    the output gives the count of each (`work type -> <type>: <n>`). --dry-run prints the same lines and changes
    nothing."""
    con.execute("BEGIN IMMEDIATE")
    try:
        pairs, blocked, _, _ = map_old_states(con, True)
        filled = fill_work_types(con)
        open_rows = con.execute(f"SELECT COUNT(*) FROM items WHERE state NOT IN ({', '.join('?' for _ in CLOSED_STATES)})",
                                CLOSED_STATES).fetchone()[0]
        if a.dry_run:
            con.rollback()
        else:
            con.commit()
    except BaseException:
        con.rollback()
        raise
    for (old, new), count in sorted(pairs.items(), key=lambda p: (p[0][0] or "", p[0][1])):
        word = "NULL" if old is None else (old if old != "" else '""')
        print(f"{plain(word)} -> {new}: {count}")
    if blocked:
        print("fallback blocked: " + " ".join(f"{plain(i)} ({plain(w)})" for i, w in blocked))
    for kind in WORK_TYPES:
        if filled.get(kind):
            print(f"work type -> {kind}: {filled[kind]}")
    print(f"open rows: {open_rows}")


def cmd_item_list(con, a):
    """Print the item rows, oldest write first (a read command: no map, no write). --session keeps the rows of that
    session. --open keeps the rows whose state is not in CLOSED_STATES, also a row with no state or with an old word."""
    where, args = [], []
    if a.session is not None:
        where.append("session = ?")
        args.append(a.session)
    if a.open:
        where.append(f"(state IS NULL OR state NOT IN ({', '.join('?' for _ in CLOSED_STATES)}))")
        args.extend(CLOSED_STATES)
    rows = con.execute("SELECT * FROM items" + (" WHERE " + " AND ".join(where) if where else "")
                       + " ORDER BY updated_at, id", args).fetchall()
    if a.json:
        print(json.dumps([dict(r) for r in rows]))
        return
    table([[r["id"], r["state"], r["pr"], r["branch"], r["worktree"], r["waits_for"], r["left_over_at"]] for r in rows],
          ["id", "state", "pr", "branch", "worktree", "waits", "left over"])


def cmd_item_trip(con, a):
    """Record one hand-over of an item between two roles. With --request K, a second call with K writes nothing."""
    if a.request is not None:
        check_request_key(a.request)
    caller = gate_caller(con, item_station(con, a.id))  # PLAN-STORY-1000: the station is the holder of the row
    con.execute("BEGIN IMMEDIATE")  # T1: the check and the write under 1 write lock
    try:
        attempt_gate(con, item_station(con, a.id), caller)
        refuse_retired(con, a, "items", a.id, "--id")
        refuse_private_key(con, "item trip", "items", a.id, "--id")
        with_request(con, a, "item trip", a.request, [a.id, a.from_role, a.to_role], lambda: con.execute(
            "INSERT INTO trips (item, from_role, to_role, at) VALUES (?, ?, ?, ?)",
            (a.id, a.from_role, a.to_role, a.at)))
        con.commit()
    except BaseException:
        con.rollback()
        raise


# --- the request ledger (PLAN-STORY-680, ADR-0043) ---
# A step with --request K writes 1 time. The ledger keeps the digest of the command and K, and the digest of the values
# of the step. A second call with the same K and the same values writes nothing and exits 0; with other values it
# writes nothing and exits 2. The steps print nothing on a success, so the ledger keeps no output.
REQUEST_KEY_MAX = 128


def check_request_key(key):
    """Exit 2 unless KEY has 1 to 128 characters and no control character."""
    if not 1 <= len(key) <= REQUEST_KEY_MAX or any(ord(c) < 32 or ord(c) == 127 for c in key):
        raise UsageError(f"--request takes 1 to {REQUEST_KEY_MAX} characters with no control character", 2)


def with_request(con, a, command, key, values, write):
    """Run WRITE 1 time for KEY (no KEY: each time). The caller holds the write lock and commits."""
    if key is None:
        write()
        return
    digest = hashlib.sha256(f"{command}\0{key}".encode()).hexdigest()[:16]
    fingerprint = hashlib.sha256(json.dumps([command, values]).encode()).hexdigest()
    row = con.execute("SELECT fingerprint FROM request_keys WHERE key = ?", (digest,)).fetchone()
    if row is None:
        write()
        con.execute("INSERT INTO request_keys (key, command, fingerprint, at) VALUES (?, ?, ?, ?)",
                    (digest, command, fingerprint, a.at))
    elif row[0] != fingerprint:
        raise UsageError(f"the request {digest[:8]} was used for another step; nothing written.", 2)


# --- messages ---

def cmd_message_log(con, a):
    """Record the header of a message. The body is never stored. With --request K, a second call with K writes
    nothing."""
    if a.request is not None:
        check_request_key(a.request)
    caller = gate_caller(con, a.from_name)  # PLAN-STORY-1000: the station is --from
    con.execute("BEGIN IMMEDIATE")
    try:
        attempt_gate(con, a.from_name, caller)
        with_request(con, a, "message log", a.request, [a.type, a.from_name, a.to_name, a.subject], lambda: con.execute(
            "INSERT INTO messages (type, from_name, to_name, subject, at) VALUES (?, ?, ?, ?, ?)",
            (a.type, a.from_name, a.to_name, a.subject, a.at)))
        con.commit()
    except BaseException:
        con.rollback()
        raise


# --- story steps (ADR-0039, DATA-06) ---
# A story station writes 1 row before each action. `story show` gives a replacement station the rows and a summary.
# `story stuck` finds a station with no progress. The rows are append-only.

STORY_ROLES = ["story-specifier", "story-architect", "story-designer", "story-implementer", "story-tester",
               "story-reviewer", "story-verifier", "story-security", "story-code-quality"]
STORY_JUDGES = ["story-reviewer", "story-verifier", "story-security", "story-code-quality"]
# The kinds of a row, and the result words of each kind. A kind with an empty list takes no --result. The --result of
# `answer` is optional: a row with no word answers a decision, a user step or the team.
STORY_KINDS = {
    "start": [], "report": ["done", "failed", "blocked"], "verdict": ["approve", "changes", "missing"],
    "blocked": ["decision", "user step", "team", "spec change", "limit"], "answer": ["go on", "amended"],
    "wait": ["person", "ci", "merge", "amendment"],
    "message": ["review", "done"], "next": [], "done": []}
# The fields that a kind needs.
STORY_NEEDS = {"start": ["role"], "report": ["role", "result"], "verdict": ["role", "head", "result"],
               "blocked": ["result"], "wait": ["result"], "message": ["result"], "next": ["next"]}
_STORY_STEP_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,99}")
_STATION_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,99}")
_AGENT_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,99}")
STORY_TEXT_MAX = 300
STORY_STUCK_MIN = 45
# The limits of `story start-check` (PLAN-STORY-1302): no role starts for this judged head or a later one, and none at
# this cost in USD or more.
STORY_LIMIT_HEADS = 5
STORY_LIMIT_USD = 100
STORY_COLUMNS = ["id", "story", "station", "at", "kind", "role", "agent_id", "round", "head", "pr", "result", "detail",
                 "next"]


def check_story_id(value, end=""):
    """Exit 2 unless VALUE is a story id. END is the end of the message."""
    if not _STORY_STEP_ID.fullmatch(value or ""):
        raise UsageError(f"--story is not a story id (A-Z, a-z, 0-9, _ and -, at most 100 characters){end}", 2)


def story_text(value, flag):
    """Exit 2 unless VALUE (when given) is 1 line of at most 300 characters with no secret."""
    if value is None:
        return None
    if not value.strip() or len(value) > STORY_TEXT_MAX or re.search(r"[\x00-\x1f\x7f  ]", value):
        raise UsageError(f"{flag} is empty, over {STORY_TEXT_MAX} characters, or holds a control character or a new "
                         "line; no change", 2)
    if _SECRET.search(value):
        raise UsageError(f"{flag} looks like it holds a secret; no change", 2)
    return value


def story_step_values(a):
    """Check the values of `story step`. Return the row values, or exit 2 with 1 line."""
    check_story_id(a.story, "; no change")
    if not _STATION_NAME.fullmatch(a.station or ""):
        raise UsageError("--station is not a session name; no change", 2)
    if a.kind not in STORY_KINDS:
        raise UsageError(f"--kind is not 1 of: {', '.join(STORY_KINDS)}; no change", 2)
    words = STORY_KINDS[a.kind]
    if a.result is not None and a.result not in words:
        allowed = ", ".join(words) if words else "no --result"
        raise UsageError(f"--result of kind {a.kind} is not 1 of: {allowed}; no change", 2)
    if a.role is not None and a.role not in STORY_ROLES:
        raise UsageError(f"--role is not 1 of: {', '.join(STORY_ROLES)}; no change", 2)
    if a.agent_id is not None and not _AGENT_ID.fullmatch(a.agent_id):
        raise UsageError("--agent-id is not an agent id; no change", 2)
    if a.round is not None and not 1 <= a.round <= 3:
        raise UsageError("--round is not 1, 2 or 3; no change", 2)
    head = a.head.lower() if a.head is not None else None
    if head is not None and not _HEAD.fullmatch(head):
        raise UsageError("--head is not a commit of 40 hex characters; no change", 2)
    if a.pr is not None and a.pr <= 0:
        raise UsageError("--pr is not a PR number; no change", 2)
    detail = story_text(a.detail, "--detail")
    nxt = story_text(a.next, "--next")
    given = {"role": a.role, "result": a.result, "head": head, "next": nxt, "pr": a.pr}
    needs = STORY_NEEDS.get(a.kind, [])
    if a.kind == "start" and a.role in STORY_JUDGES:
        needs = needs + ["head", "pr"]  # PLAN-STORY-1302: the count of the judged heads reads this row
    missing = [f"--{f}" for f in needs if given[f] is None]
    if missing:
        raise UsageError(f"kind {a.kind} needs {', '.join(missing)}; no change", 2)
    return [a.story, a.station, a.kind, a.role, a.agent_id, a.round, head, a.pr, a.result, detail, nxt]


def cmd_story_step(con, a):
    """Insert 1 row of the progress of a story and print its id. With --request K, a second call with K writes
    nothing and prints nothing."""
    values = story_step_values(a)
    if a.request is not None:
        check_request_key(a.request)
    new_id = []

    def write():
        cur = con.execute("INSERT INTO story_steps (story, station, kind, role, agent_id, round, head, pr, result, "
                          "detail, next, at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (*values, a.at))
        new_id.append(cur.lastrowid)

    con.execute("BEGIN IMMEDIATE")
    try:
        with_request(con, a, "story step", a.request, values, write)
        con.commit()
    except BaseException:
        con.rollback()
        raise
    if new_id:
        print(new_id[0])


def has_story_steps(con):
    """False for no store, or for an old store that a read-only command opened (it has no story_steps table)."""
    return con is not None and con.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'story_steps'").fetchone() is not None


def story_rows(con, story):
    if not has_story_steps(con):
        return []
    return [dict(r) for r in con.execute(f"SELECT {', '.join(STORY_COLUMNS)} FROM story_steps WHERE story = ? "
                                         "ORDER BY id", (story,))]


def story_summary(rows):
    """The summary that a replacement station reads: the last row, the open role subagents, the current round, the
    last head, the last verdict of each judge at the last head, and the last next text."""
    def last_of(field):
        return next((r[field] for r in reversed(rows) if r[field] is not None), None)

    open_starts = []
    for i, r in enumerate(rows):
        if r["kind"] != "start":
            continue
        later = rows[i + 1:]
        if r["agent_id"] is not None:
            # A later start of the same agent (the station continued it) or its report ends this start.
            ended = any(x["agent_id"] == r["agent_id"] and x["kind"] in ("report", "start") for x in later)
        else:
            ended = any(x["role"] == r["role"] and x["kind"] == "report" for x in later)
        if not ended:
            open_starts.append({k: r[k] for k in ("id", "role", "agent_id", "round", "at")})
    head = last_of("head")
    verdicts = {}
    for r in rows:
        if r["kind"] == "verdict" and head is not None and r["head"] == head:
            verdicts[r["role"]] = {"result": r["result"], "comment": r["detail"], "id": r["id"], "at": r["at"]}
    # The id of the row of the next text: a row after it (a wait, a message) can make the text old (live run of
    # 2026-12-14: `next:` named the start of a judge while the last row was `wait merge`).
    next_id = next((r["id"] for r in reversed(rows) if r["next"] is not None), None)
    return {"last": rows[-1] if rows else None, "open": open_starts, "round": last_of("round"), "head": head,
            "verdicts": verdicts, "next": last_of("next"), "next_id": next_id}


def cmd_story_show(con, a):
    """Print the rows of 1 story in order and the summary (a read command; it makes no store)."""
    check_story_id(a.story)
    rows = story_rows(con, a.story)
    summary = story_summary(rows)
    if a.json:
        print(json.dumps({"story": a.story, "rows": rows, "summary": summary}, sort_keys=True))
        return
    print(f"story {plain(a.story)}: {len(rows)} rows")
    if not rows:
        return
    table([[r[c] for c in STORY_COLUMNS if c != "story"] for r in rows], [c for c in STORY_COLUMNS if c != "story"])
    last = summary["last"]
    print(f"last: {last['id']} {last['kind']} {plain(last['role'] or '-')} {plain(last['result'] or '-')} "
          f"by {plain(last['station'])} at {last['at']}")
    opened = ", ".join(f"{o['role'] or '-'} {o['agent_id'] or '-'}" for o in summary["open"]) or "none"
    print(f"open: {plain(opened)}")
    print(f"round: {summary['round'] if summary['round'] is not None else '-'}")
    print(f"head: {summary['head'] or '-'}")
    for role in STORY_JUDGES:
        v = summary["verdicts"].get(role)
        print(f"verdict {role}: " + (f"{v['result']} {plain(v['comment'] or '-')}" if v else "-"))
    if summary["next"] is None:
        print("next: -")
    else:
        newer = "" if summary["next_id"] == last["id"] else f", before the last row {last['id']}"
        print(f"next: {plain(summary['next'])} (row {summary['next_id']}{newer})")


def cmd_story_stuck(con, a):
    """Print 1 line for each story station with no progress for --limit-min minutes (a read command)."""
    if a.limit_min < 1:
        raise UsageError("--limit-min is not a whole number of 1 or more", 2)
    now = parse_iso(a.at)
    stuck = []
    if has_story_steps(con):
        lasts = con.execute(f"SELECT {', '.join(STORY_COLUMNS)} FROM story_steps WHERE id IN "
                            "(SELECT MAX(id) FROM story_steps GROUP BY story) ORDER BY id").fetchall()
        for r in lasts:
            if r["kind"] in ("done", "wait"):
                continue
            beat = con.execute("SELECT MAX(at) FROM heartbeats WHERE name = ?", (r["station"],)).fetchone()[0]
            newest = max(t for t in (parse_iso(r["at"]), parse_iso(beat)) if t is not None)
            minutes = int((now - newest).total_seconds() // 60)
            if (now - newest).total_seconds() > a.limit_min * 60:
                stuck.append({"station": r["station"], "story": r["story"], "minutes": minutes, "kind": r["kind"],
                              "since": newest.strftime("%Y-%m-%dT%H:%M:%SZ")})
    if a.json:
        print(json.dumps(stuck, sort_keys=True))
        return
    for s in stuck:
        print(f"{plain(s['station'])}\t{plain(s['story'])}\t{s['minutes']}\t{s['kind']}")


STATION_TYPE = "station"  # the line of the calls of the story station session itself (no subagent)
NO_TYPE = "unknown"  # the line of a subagent with no agent type (no meta file, or a scan before ADR-0039)


def table_columns(con, table):
    """The column names of TABLE; an empty set when the store has no such table."""
    return {row[1] for row in con.execute(f"PRAGMA table_info({table})")}


def story_windows(con, story):
    """Each station of the rows of STORY, with the time window of the story on it: (station, after, before). A
    station name can serve 2 stories, 1 after the other: the window starts after the last row of an earlier story
    of the station and ends at the first row of a later story of the station (None: no limit)."""
    out = []
    stations = [r[0] for r in con.execute("SELECT station FROM story_steps WHERE story = ? GROUP BY station "
                                          "ORDER BY MIN(id)", (story,))]
    for station in stations:
        first, last = con.execute("SELECT MIN(id), MAX(id) FROM story_steps WHERE story = ? AND station = ?",
                                  (story, station)).fetchone()
        after = con.execute("SELECT MAX(at) FROM story_steps WHERE station = ? AND story != ? AND id < ?",
                            (station, story, first)).fetchone()[0]
        before = con.execute("SELECT MIN(at) FROM story_steps WHERE station = ? AND story != ? AND id > ?",
                             (station, story, last)).fetchone()[0]
        out.append((station, after, before))
    return out


def story_cost(con, story, models, us_factor, since=None):
    """The calls, the tokens and the cost of each agent type of the story stations of STORY (ADR-0039,
    CONSTRAINT-15): 1 entry for the station sessions (STATION_TYPE) and 1 for each agent type of their subagents.
    A subagent start with no log adds to `missing_child_logs`; then the sums are a lower bound. With SINCE, only the
    calls and the starts after that time count."""
    lines, windows = {}, story_windows(con, story) if has_story_steps(con) else []

    def line(kind):
        return lines.setdefault(kind, {"type": kind, "agents": set(), "calls": [], "missing_child_logs": 0})

    line(STATION_TYPE)
    calls_cols, child_cols = table_columns(con, "usage_calls"), table_columns(con, "usage_children")
    for station, after, before in windows:
        after = max(filter(None, (after, since)), default=None)
        bounds = ("session = ?" + (" AND at > ?" if after else "") + (" AND at < ?" if before else ""),
                  [station] + ([after] if after else []) + ([before] if before else []))
        types = {}
        if child_cols:
            kind = "agent_type" if "agent_type" in child_cols else "NULL AS agent_type"
            for row in con.execute(f"SELECT agent_id, found, {kind} FROM usage_children WHERE {bounds[0]}", bounds[1]):
                types[row["agent_id"]] = row["agent_type"] or NO_TYPE
                entry = line(types[row["agent_id"]])
                entry["agents"].add(row["agent_id"])
                entry["missing_child_logs"] += 0 if row["found"] else 1
        if not calls_cols:
            continue
        # An old store has no agent_id (ADR-0039) and no cache_write_1h (STORY-454): NULL in their place.
        agent = "".join(f", NULL AS {c}" for c in ("agent_id", "cache_write_1h") if c not in calls_cols)
        for row in con.execute(f"SELECT *{agent} FROM usage_calls WHERE {bounds[0]} ORDER BY at, message_id",
                               bounds[1]):
            if row["agent_id"] is None:
                line(STATION_TYPE)["calls"].append(row)
                continue
            entry = line(types.get(row["agent_id"]) or NO_TYPE)
            entry["agents"].add(row["agent_id"])
            entry["calls"].append(row)
    order = {kind: n for n, kind in enumerate([STATION_TYPE, *STORY_ROLES])}
    out = []
    for kind in sorted(lines, key=lambda k: (order.get(k, len(order)), k == NO_TYPE, k)):
        entry = lines[kind]
        count, usd, unpriced = _sum_calls(entry["calls"], models, us_factor)
        out.append({"type": kind, "agents": len(entry["agents"]), "calls": count,
                    "tokens": {k: sum(c[k] or 0 for c in entry["calls"]) for k in _TOKEN_KINDS}, "usd": usd,
                    "unpriced_calls": unpriced, "missing_child_logs": entry["missing_child_logs"]})
    missing = sum(x["missing_child_logs"] for x in out)
    unpriced = sum(x["unpriced_calls"] for x in out)
    return {"story": story, "stations": [w[0] for w in windows], "types": out,
            "usd": round(sum(x["usd"] for x in out), 4), "unpriced_calls": unpriced, "missing_child_logs": missing,
            "coverage": "incomplete" if missing or unpriced else "complete"}


def story_prices(a):
    """The (models, us_factor) of the floor configuration. No models, with 1 line on stderr, when it cannot be read."""
    try:
        path, name = floor_config_path(a)
        prices = read_floor_config(path, name).get("prices") or {}
    except UsageError as e:
        print(f"sofa-state: no prices, each call is unpriced: {e}", file=sys.stderr)
        prices = {}
    return prices.get("models") or {}, prices.get("us_inference_factor") or US_INFERENCE_DEFAULT


def cmd_story_cost(con, a):
    """Print the tokens and the cost of each agent type of the story stations of 1 story, at the list prices of the
    floor configuration (a read command; it makes no store). With no floor configuration, no call has a price."""
    check_story_id(a.story)
    models, us_factor = story_prices(a)
    cost = story_cost(con, a.story, models, us_factor) if con is not None else \
        {"story": a.story, "stations": [], "types": [], "usd": 0.0, "unpriced_calls": 0, "missing_child_logs": 0,
         "coverage": "complete"}
    if a.json:
        print(json.dumps(cost, sort_keys=True))
        return
    print(f"story {plain(a.story)}: stations {plain(' '.join(cost['stations']) or '-')}")
    for x in cost["types"]:
        tokens = ", ".join(f"{k} {x['tokens'][k]}" for k in _TOKEN_KINDS)
        print(f"{plain(x['type'])}: agents {x['agents']}, calls {x['calls']}, usd {x['usd']}, unpriced_calls "
              f"{x['unpriced_calls']}, missing_child_logs {x['missing_child_logs']}, tokens {tokens}")
    print(f"usd: {cost['usd']}")
    print(f"coverage: {cost['coverage']}")
    if cost["missing_child_logs"]:
        print(f"usd and tokens are a lower bound (missing subagent logs: {cost['missing_child_logs']})")


def open_block(rows, blocked, answer):
    """True when a `blocked` row with the result BLOCKED has no later `answer` row with the result ANSWER."""
    last = next((r["kind"] for r in reversed(rows)
                 if (r["kind"], r["result"]) in (("blocked", blocked), ("answer", answer))), None)
    return last == "blocked"


def story_scan(con, a):
    """The work of `usage scan` for --station with no output. Return None, or the cause when it failed. A failed scan
    is no stop: the sums of the store stay a lower bound."""
    scan = argparse.Namespace(**{**vars(a), "name": a.station, "id": None})
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            cmd_usage_scan(con, scan)
        return None
    except (UsageError, sqlite3.Error, OSError) as e:
        con.rollback()
        return f"the usage scan failed ({plain(str(e))})"


def cmd_story_start_check(con, a):
    """Say if a role of STORY can start or continue. Exit 0: yes. Exit 3: no, with 1 line for each
    cause. The last 2 lines are always the judged heads and the cost.

    A judged head is a different head in a `start` or a `verdict` row of a judge role, over all stations, parts and PRs
    of the story. An `answer` row with the result `go on` starts both counts again: only the rows and the calls after it
    count. With --station, the usage scan of that station runs first, so the cost holds the calls of the live session."""
    check_story_id(a.story)
    if a.station is not None and not _STATION_NAME.fullmatch(a.station):
        raise UsageError("--station is not a session name", 2)
    head = a.head.lower() if a.head is not None else None
    if head is not None and not _HEAD.fullmatch(head):
        raise UsageError("--head is not a commit of 40 hex characters", 2)
    scan_fault = story_scan(con, a) if a.station is not None else None
    rows = story_rows(con, a.story)
    start = next((r for r in reversed(rows) if (r["kind"], r["result"]) == ("answer", "go on")), None)
    heads = {r["head"] for r in rows if r["kind"] in ("start", "verdict") and r["role"] in STORY_JUDGES and r["head"]
             and (start is None or r["id"] > start["id"])}
    models, us_factor = story_prices(a)
    cost = story_cost(con, a.story, models, us_factor, start["at"] if start else None)
    usd = cost["usd"]
    if not models:
        state = "not checked: no prices"
        print("sofa-state: the cost limit is not checked: no price list", file=sys.stderr)
    else:
        bounds = [scan_fault] if scan_fault else []
        if cost["missing_child_logs"]:
            bounds.append(f"missing subagent logs: {cost['missing_child_logs']}")
        if cost["unpriced_calls"]:
            bounds.append(f"calls with no price: {cost['unpriced_calls']}")
        state = f"lower bound: {', '.join(bounds)}" if bounds else "complete"
    stops = []
    if open_block(rows, "limit", "go on"):
        stops.append("waits: answer to the limit")
    if open_block(rows, "spec change", "amended"):
        stops.append("waits: amendment")
    if head is not None and head not in heads and len(heads) >= STORY_LIMIT_HEADS - 1:
        stops.append(f"limit heads {len(heads) + 1}")
    if usd >= STORY_LIMIT_USD:
        stops.append(f"limit cost {usd:.2f}")
    if a.json:
        print(json.dumps({"story": a.story, "causes": stops, "judged_heads": len(heads), "limit_heads": STORY_LIMIT_HEADS,
                          "usd": usd, "limit_usd": STORY_LIMIT_USD, "cost_state": state}, sort_keys=True))
    else:
        # The hook of the station prints these lines as they are, so the count of the limit has its words here.
        words = f" (a new head after {len(heads)} judged heads)"
        for line in [*(s + words if s.startswith("limit heads ") else s for s in stops), f"judged heads: {len(heads)} of {STORY_LIMIT_HEADS}",
                     f"cost: ${usd:.2f} of ${STORY_LIMIT_USD} ({state})"]:
            print(line)
    if stops:
        raise Quiet("a role cannot start", 3)


# --- decisions ---

# An id is D- and 1 to 9 ASCII digits. Use `fullmatch`: a longer id makes `int()` slow or raise.
DECISION_ID_RE = re.compile(r"D-([0-9]{1,9})")
# A sentence that names a decision id (PLAN-STORY-1363).
NAMES_DECISION_RE = re.compile(r"\bD-[0-9]")

# The table `decisions` takes inserts only (PLAN-STORY-1342): a veto and a correction are new rows. `vetoed_at` is the old
# form of a veto, and no code writes it.
INSERT_DECISION = """
    INSERT INTO decisions (id, story, level, confidence, reversibility, visibility, decided_by, summary, at,
                           basis, ask, supersedes, kind, note)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""

# The 1 home of the rule of a current decision: each reader uses DECISIONS or DECISIONS_SHOWN in place of the table name.
# `vetoed_at` is the time of a veto of each form, and `superseded_by` is the veto or the correction of the row. These are
# constants and not SQL views, because a view in the store stays when the code changes.
_DECISIONS_QUERY = """SELECT d.id, d.story, d.level, d.confidence, d.reversibility, d.visibility, d.decided_by,
    d.summary, d.at, CASE WHEN s.kind = 'veto' THEN COALESCE(d.vetoed_at, s.at) ELSE d.vetoed_at END AS vetoed_at,
    d.basis, d.ask, d.supersedes, d.kind, d.note, s.id AS superseded_by
    FROM decisions d LEFT JOIN decisions s ON s.supersedes = d.id"""
DECISIONS = f"({_DECISIONS_QUERY})"
# Each decision 1 time: with no veto row, and with no row that a correction supersedes. A vetoed decision stays.
DECISIONS_SHOWN = f"({_DECISIONS_QUERY} WHERE d.kind IS NOT 'veto' AND s.kind IS NOT 'correction')"


def decisions_shown(con):
    """DECISIONS_SHOWN, or the plain table in a store that has not the new columns. A read-only command (`walk`,
    `pilot settings`) adds no column, and no row of such a store supersedes another row. A store of the version before
    PLAN-STORY-1363 has no `note`, but its rows can supersede."""
    columns = table_columns(con, "decisions")
    if not {"supersedes", "kind"} <= columns:
        return "decisions"
    return DECISIONS_SHOWN if "note" in columns else DECISIONS_SHOWN.replace("d.note", "NULL AS note")


DECISIONS_GUARD_TEXT = ('decisions takes inserts only: correct with "decision log --corrects", veto with "decision veto '
                        '--by --summary"; an open session of an older sofa version must start again')


def decisions_guard_gaps(con):
    """(type, name, SQL) of each object of the guard of `decisions` that the store has not, or has in another form."""
    changed = " OR ".join(f'OLD."{row[1]}" IS NOT NEW."{row[1]}"' for row in con.execute("PRAGMA table_info(decisions)"))
    refuse = f"BEGIN SELECT RAISE(ABORT, '{DECISIONS_GUARD_TEXT}'); END"
    want = [
        ("INDEX", "decisions_supersedes", "CREATE UNIQUE INDEX decisions_supersedes ON decisions (supersedes) "
         "WHERE supersedes IS NOT NULL"),
        # An update that changes no value passes: `decision log` of an older version runs one.
        ("TRIGGER", "decisions_no_update", "CREATE TRIGGER decisions_no_update BEFORE UPDATE ON decisions "
         f"WHEN {changed} {refuse}"),
        ("TRIGGER", "decisions_no_delete", f"CREATE TRIGGER decisions_no_delete BEFORE DELETE ON decisions {refuse}"),
        # INSERT OR REPLACE goes past the 2 triggers above.
        ("TRIGGER", "decisions_no_overwrite", "CREATE TRIGGER decisions_no_overwrite BEFORE INSERT ON decisions WHEN "
         f"EXISTS (SELECT 1 FROM decisions WHERE id = NEW.id OR supersedes = NEW.supersedes) {refuse}"),
    ]
    have = {row[0]: row[1] for row in con.execute("SELECT name, sql FROM sqlite_master WHERE tbl_name = 'decisions'")}
    return [gap for gap in want if have.get(gap[1]) != gap[2]]


def write_decisions_guard(con):
    """Make each missing object of the guard, in the transaction of the caller: no BEGIN and no commit here."""
    for kind, name, sql in decisions_guard_gaps(con):
        con.execute(f"DROP {kind} IF EXISTS {name}")
        con.execute(sql)


def guard_decisions(con):
    """Make the guard of the table `decisions` in its own transaction. With no gap, it writes nothing and takes no lock.
    The triggers stop a mistake: they are not a security boundary, because each process of the machine can write the
    file."""
    if not decisions_guard_gaps(con):
        return
    con.execute("BEGIN IMMEDIATE")
    try:
        write_decisions_guard(con)  # it reads the gaps again under the lock: another process can have made the guard
        con.commit()
    except BaseException:
        con.rollback()
        raise


def superseded_fault_action(row):
    """(why ROW of DECISIONS is not a current decision, what to do in its place), or None for a current decision."""
    again = "log the decision again as a new one"
    if row["kind"] == "veto":
        return f"{row['id']} is a veto", again
    if row["vetoed_at"]:
        return f"{row['id']} has a veto", again
    if row["superseded_by"]:
        return f"{row['id']} was corrected by {row['superseded_by']}", f"name {row['superseded_by']}"
    return None


def superseded_fault(row):
    """Why ROW of DECISIONS is not a current decision, or None."""
    fault = superseded_fault_action(row)
    return fault[0] if fault else None


def refuse_superseded(con, decision_id, missing_code):
    """The row of DECISION_ID that a veto or a correction can supersede: a current decision. Each other one is refused
    with exit 2, and an id that is not in the store with MISSING_CODE. The caller holds the write lock."""
    row = con.execute(f"SELECT * FROM {DECISIONS} WHERE id = ?", (decision_id,)).fetchone()
    if row is None:
        raise UsageError(f"no decision with id {decision_id}", code=missing_code)
    fault = superseded_fault_action(row)
    if fault:
        raise UsageError(f"decision {fault[0]}; {fault[1]}", code=2)
    return row


# PLAN-STORY-1103: the summary of a decision is 1 line of text: not empty, not only spaces, no control character.
# No length limit (D-11821).
_DECISION_SUMMARY = re.compile(r"[^\x00-\x1f\x7f]+")


def one_line(text):
    """True when TEXT is 1 line of text by the rule above."""
    return bool(_DECISION_SUMMARY.fullmatch(text) and text.strip())


def refuse_summary(lead, summary):
    """Refuse (exit 2) a SUMMARY of `decision log` or `decision veto` that is not 1 line of text."""
    if not one_line(summary):
        raise UsageError(f"{lead}: --summary is empty, holds only spaces, or holds a control character or a new line; "
                         "no decision written.", code=2)


# A repository has 1 factory on 1 machine, so 1 store gives each decision id. The next id is the highest D-<n> of the
# store plus 1: a local counter, with no git call and no network call. The ids of an older store stay valid; its key
# decision.block (the block that it reserved with a tag on origin) is not read any more.
MAX_DECISION_NUMBER = 999999999  # 9 digits, the longest id of DECISION_ID_RE
# The store id (the key decision.store) names the line: it goes into line.store of each snapshot, so it has 1 form
# (STORY-513, STORY-536).
_STORE_ID = re.compile(r"[0-9a-f]{16}")
STORE_ID_RULE = "the store id (the key decision.store) is not 16 hex digits (0-9, a-f)"


def store_numbers(con):
    """The number of each id of the store that has the form of row 2."""
    return [int(m.group(1)) for row in con.execute("SELECT id FROM decisions")
            if (m := DECISION_ID_RE.fullmatch(row[0] or ""))]


# The floor (the key decision.floor, a whole number) is the lowest next id for a store whose older ids are not in it.
FLOOR_RE = re.compile(r"[0-9]{1,9}")
FLOOR_RULE = "the key decision.floor is not a whole number of 1 to 9 digits; set it with decision floor --set"


def stored_floor(con):
    """The floor of the store: 0 with no key. A value that is no number raises, so no id repeats."""
    row = con.execute("SELECT value FROM kv WHERE key = 'decision.floor'").fetchone()
    if row is None:
        return 0
    if not FLOOR_RE.fullmatch(row[0] or ""):
        raise UsageError(f"{FLOOR_RULE}; no decision written.")
    return int(row[0])


def next_decision_id(con):
    """Return the next free D-<n> (3 digits at least): the highest id of the store, or the floor when it is
    higher, plus 1. The caller holds the write transaction, so 2 sessions do not take the same id."""
    n = max(max(store_numbers(con), default=0), stored_floor(con)) + 1
    if n > MAX_DECISION_NUMBER:
        raise UsageError(f"the store holds D-{MAX_DECISION_NUMBER}, so no decision id is free; no decision written.")
    return f"D-{n:03d}"


def git_timeout():
    """The time limit of 1 git call in seconds: SOFA_GIT_TIMEOUT, else 60."""
    raw = os.environ.get("SOFA_GIT_TIMEOUT")
    if raw is None:
        return 60.0
    try:
        value = float(raw)
    except ValueError:
        value = 0.0
    if not (math.isfinite(value) and value > 0):
        raise UsageError("SOFA_GIT_TIMEOUT must be a number of seconds greater than 0", code=2)
    return value


# The keys that select a repository, or change what `git config` reads. A value that a parent git
# process (a hook, an `exec` step of a rebase) set for its own repository is wrong for the
# repository of the store. 13 keys are the list of `git rev-parse --local-env-vars` (githooks(5)
# tells a hook to clear them), without GIT_CONFIG_PARAMETERS and GIT_CONFIG_COUNT, which hold the
# git setup of the session. GIT_CONFIG makes `git config` read 1 file, and `git push` reads the
# full config (git-config(1)). GIT_NAMESPACE is not in the list of git: it moves each ref name of a
# local `origin`. The case `envlist` compares this tuple with git.
REPO_ENV_KEYS = (
    "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_CONFIG", "GIT_OBJECT_DIRECTORY", "GIT_DIR",
    "GIT_WORK_TREE", "GIT_IMPLICIT_WORK_TREE", "GIT_GRAFT_FILE", "GIT_INDEX_FILE",
    "GIT_NO_REPLACE_OBJECTS", "GIT_REPLACE_REF_BASE", "GIT_PREFIX", "GIT_SHALLOW_FILE",
    "GIT_COMMON_DIR", "GIT_NAMESPACE",
)


def git_env():
    """The environment of each git call: a copy of os.environ with no key of REPO_ENV_KEYS.

    The GIT_CONFIG_* entries of the session stay (the App git setup, ADR-0007, decision 3).
    GIT_TERMINAL_PROMPT=0 stops the prompt on the terminal, and an empty GIT_ASKPASS stops each
    askpass program (GIT_ASKPASS, core.askPass, SSH_ASKPASS), so a call with no credential fails.
    """
    env = {k: v for k, v in os.environ.items() if k not in REPO_ENV_KEYS}
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["GIT_ASKPASS"] = ""
    return env


def run_git(repo, args, env=None, stdin=None, binary=False):
    """Run `git -C REPO ARGS` in its own process group. Return (exit code, stdout, stderr).

    With `env=None` the call gets `git_env()`. On the time limit the full group stops, not only
    `git`: `git` starts children (`ssh`, `git-remote-https`, `upload-pack`) that hold the pipes
    open (docs/adlc.md, rule 16). With `binary` true, STDIN and the stdout are bytes (the stderr is
    text), so a byte count of the output is exact (STORY-519, row 5).
    """
    if env is None:
        env = git_env()
    limit = git_timeout()
    p = subprocess.Popen(["git", "-C", repo, *args], stdin=subprocess.PIPE if stdin is not None
                         else subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         **({} if binary else {"text": True, "errors": "replace"}), env=env,
                         start_new_session=True)
    try:
        out, err = p.communicate(stdin, timeout=limit)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            # The group ended between the time-out and the kill. macOS answers EPERM for a group that holds only
            # zombies, so PermissionError ends the same way: as the time-out, not as a traceback.
            pass
        try:
            out, err = p.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            # A child that left the group still holds the pipes: do not wait for it.
            p.stdout.close()
            p.stderr.close()
            out, err = "", ""
        return 124, (b"" if binary else ""), f"no end after {limit:g} seconds"
    if binary:
        err = err.decode("utf-8", errors="replace")
    return p.returncode, out, err


class Git:
    """The git calls of 1 command: 1 repository, 1 environment (row 10 of the STORY-143 spec and
    rows 2 to 4 of the STORY-425 spec). FAILED starts the text of an error, and TAIL ends it."""

    def __init__(self, repo, failed, tail):
        self.failed, self.tail = failed, tail
        self.repo = repo
        self.env = git_env()
        ssh = self.env.get("GIT_SSH_COMMAND")
        if not ssh:
            rc, out, _ = run_git(repo, ["config", "--get", "core.sshCommand"], env=self.env)
            ssh = out.strip() if rc == 0 else ""
        if not ssh:
            ssh = shlex.quote(self.env["GIT_SSH"]) if self.env.get("GIT_SSH") else "ssh"
        self.env["GIT_SSH_COMMAND"] = ssh + " -o BatchMode=yes"

    def run(self, *args, stdin=None, extra=None, binary=False):
        # The output is parsed, so a color setting of the person must not add escape codes to it.
        # EXTRA are more variables for this 1 call (the identity of a commit). BINARY: see run_git.
        env = {**self.env, **extra} if extra else self.env
        return run_git(self.repo, ["-c", "color.ui=never", "-c", "color.grep=never", *args],
                       env=env, stdin=stdin, binary=binary)

    def must(self, *args, stdin=None, extra=None, binary=False):
        """Run a git call. Return stdout. Raise `failure` when it fails."""
        rc, out, err = self.run(*args, stdin=stdin, extra=extra, binary=binary)
        if rc != 0:
            raise self.failure(args[0], rc, err)
        return out

    def failure(self, step, rc, err):
        text = f"{self.failed}: {step}: {git_reason(err, rc)}"
        return UsageError(f"{text}; {self.tail}" if self.tail else text)


def git_reason(err, rc):
    """The detail of a failed git step, from its stderr ERR (row 5 of the STORY-425 spec).

    A refused push prints `To <url>` first, which does not name the reason. The status line of the
    ref (flag `!`, git-push(1)) holds the reason of git, and a `remote:` line is the text of the
    hook or of the server. So: the first `! ` line, then `, ` and the first `remote:` line when
    there is one; else the first line; else `git exited RC`. A line that is only `remote:` is skipped.
    """
    lines = [x for x in (line.strip() for line in err.splitlines()) if x and x != "remote:"]
    flagged = [x for x in lines if x.startswith("! ")]
    if flagged:
        remote = [x for x in lines if x.startswith("remote:")]
        return flagged[0] + (", " + remote[0] if remote else "")
    return lines[0] if lines else f"git exited {rc}"


def is_store_id(value):
    """A store id is a str of 16 lower-case hex digits (a BLOB, a NULL and a str of another form are not)."""
    return isinstance(value, str) and _STORE_ID.fullmatch(value) is not None


def store_id(con, refusal):
    """The id of this store (the key decision.store). It is read first, so a store that has an id needs no write
    lock (in WAL mode a read goes on while another writer holds the lock, STORY-444 row 18). Only when the key is
    absent, it is written and committed at once. The value that it returns is checked (STORY-536): a value that is
    not a store id raises UsageError(REFUSAL), which names the rule and never the value."""
    row = con.execute("SELECT value FROM kv WHERE key = 'decision.store'").fetchone()
    if row is None:
        con.execute("INSERT OR IGNORE INTO kv (key, value) VALUES ('decision.store', ?)",
                    (secrets.token_hex(8),))
        con.commit()
        row = con.execute("SELECT value FROM kv WHERE key = 'decision.store'").fetchone()
    if row is None or not is_store_id(row[0]):
        raise UsageError(refusal)
    return row[0]


def cmd_decision_log(con, a):
    """Record a decision and print its id. With no --id, take the next id of the store. With --corrects, the new row
    supersedes the named decision, which does not change (PLAN-STORY-1342)."""
    if a.id is not None and not DECISION_ID_RE.fullmatch(a.id):
        raise UsageError("--id must be D- and 1 to 9 digits, for example D-042", code=2)
    refuse_summary("decision log", a.summary)
    if a.note is not None and not one_line(a.note):
        raise UsageError("decision log: --note is empty, holds only spaces, or holds a control character or a new line; "
                         "no decision written.", code=2)
    if NAMES_DECISION_RE.search(a.summary):
        # A text for a person quotes the sentence word for word and shows no decision ID (PLAN-STORY-1363).
        raise UsageError("decision log: --summary names a decision ID: say in words what that decision is, because a "
                         "person reads this sentence as it is; no decision written.", code=2)
    # The write lock comes before each read, so 2 sessions do not take the same id, and a rename that commits first
    # is read here.
    con.execute("BEGIN IMMEDIATE")
    refuse_retired(con, a, "items", a.story, "--story")
    refuse_private_key(con, "decision log", "items", a.story, "--story")
    refuse_login_in_keys(con, "decision log", a.by)
    basis_since(con, a.at)
    graph_source_since(con, a.at)
    line_form_since(con, a.at)
    basis = " ".join(a.basis or []) or None
    if basis is not None:
        faults = basis_faults(con, basis, a.level, a.reversibility)
        if faults:
            raise UsageError("decision log: --basis is not a decision source: " + "; ".join(faults)
                             + "; no decision written.", code=2)
    if a.corrects is not None:
        refuse_superseded(con, a.corrects, 2)
    decision_id = a.id or next_decision_id(con)
    old = con.execute("SELECT story FROM decisions WHERE id = ?", (decision_id,)).fetchone()
    if old:
        raise UsageError(f"decision {decision_id} exists (story {old['story']}); give no --id "
                         f"to take the next free id, or --corrects {decision_id} to correct it", code=2)
    # --ask needs no Approve record: a `do not post` decision also gets the link (spec PLAN-STORY-1068 3.2).
    con.execute(INSERT_DECISION, (decision_id, a.story, a.level, a.confidence, a.reversibility, a.visibility, a.by,
                                  a.summary, a.at, basis, a.ask, a.corrects,
                                  None if a.corrects is None else "correction", a.note))
    con.commit()
    print(decision_id)
    subjects = risky_subjects(a.by, a.summary)
    if subjects:
        print(f"sofa-state: decision {decision_id} names a risky subject ({', '.join(subjects)}): if it adds or "
              "changes that subject or accepts a risk on it, send BLOCKED · decision before the PR opens "
              "(station Rule 7)", file=sys.stderr)


# --- the basis of a decision, and the check of the decisions of a PR body ---
#
# A decision source is a page of a graph that its owner role writes, the Plan record, the spec of the story, the code
# on main, or the reference program (decision-judge role, "Decision sources and information sources"). A row of the
# decision log is no source for another decision: a rule that must bind later work is in a graph (PLAN-STORY-1362).
# A basis names 1 or more sources, each as 1 word with a fixed form.
# The check reads no free text, so a model does not judge the form.
BASIS_GRAPHS = ("adr", "prd", "system-design", "ddd")
BASIS_WORDS = ("spec", "code", "reference", "own-detail")
BASIS_PAGE_RE = re.compile(r"([a-z][a-z0-9-]*):/([A-Za-z0-9][A-Za-z0-9._/-]*)")
BASIS_PLAN_RE = re.compile(r"plan:[A-Za-z0-9][A-Za-z0-9._-]{0,79}")
BASIS_FORMS = ("<graph>:/<path> (graph: " + ", ".join(BASIS_GRAPHS) + "), plan:<ID>, " + ", ".join(BASIS_WORDS))
# The heading of the block (station Rule 7), a line of the block, and the D-id of a judge on a line.
DECISIONS_HEADING_RE = re.compile(r"##[ \t]+Autonomous decisions[ \t]*")
BLOCK_LINE_RE = re.compile(r"-[ \t]+[`*]{0,2}(D-[0-9]{1,9})(?![0-9])")
BLOCK_NONE_RE = re.compile(r"-[ \t]+[`*]{0,2}none\b", re.IGNORECASE)
JUDGE_REF_RE = re.compile(r"·[ \t]*judge[ \t]+[`*]{0,2}(D-[0-9]{1,9})(?![0-9])")
# The line form of PLAN-STORY-1363: a quoted sentence, its origin, and an HTML comment at the end of the line. A person
# does not see the comment on GitHub. It holds the id of the decision and at most 1 mark.
LINE_NOTE = r"<!-- (D-[0-9]{1,9})(?: · (?:judge (D-[0-9]{1,9})|cite only: (\S(?:(?!--).)*)))? -->"
LINE_NOTE_END_RE = re.compile(LINE_NOTE + r"\Z")


def is_source_author(by):
    """True when BY is a person, hitl or decision-judge: a row of such an author proves its own approval.
    `--by` is a word that the caller gives, so this is a consistency check and not a security boundary."""
    return by in ("decision-judge", "hitl") or (by or "").startswith("human:")


def basis_since(con, at):
    """The time from which a decision needs a basis: the first time that a sofa-state with the basis rule wrote to
    this store. An older row has no basis and passes the check."""
    return rule_since(con, "decision.basis.since", at)


def rule_since(con, key, at):
    """The value of the store key KEY: the time of the first call of a sofa-state with the rule of that key on this
    store. The first call writes AT. So a rule starts in a store at the update of that team, not at a fixed date."""
    row = con.execute("SELECT value FROM kv WHERE key = ?", (key,)).fetchone()
    if row is None:
        con.execute("INSERT OR IGNORE INTO kv (key, value) VALUES (?, ?)", (key, at))
        row = con.execute("SELECT value FROM kv WHERE key = ?", (key,)).fetchone()
    return row["value"]


def line_form_since(con, at):
    """The time from which a decision needs the line form of PLAN-STORY-1363 in a PR body. A row from before it passes
    in the 2 forms, so a PR that is open at the update of the team merges."""
    return rule_since(con, "decision.line.since", at)


CODE_SPAN_RE = re.compile(r"(?<!`)(`+)(?!`).*?(?<!`)\1(?!`)|[^`]+|`+")


def outside_code(change, text):
    """TEXT with CHANGE applied to each part that is not in a code span, because GitHub reads no escape in one. A run
    of backticks starts a code span only when a later run of the same length ends it."""
    return CODE_SPAN_RE.sub(lambda part: part[0] if part[1] else change(part[0]), text)


def shown_text(text):
    """TEXT for a GitHub comment or a PR body, so that GitHub shows it word for word: outside a code span, the signs
    that start HTML or a bold text are escaped. A backslash is escaped too, or it takes the sign of a code span away."""
    return outside_code(lambda part: re.sub(r"([\\*])", r"\\\1", html.escape(part, quote=False)), text)


# A hold is `hold: <hold>, <hold>; was ...`, so a quote starts the text, or it follows `hold: ` or `, `. Another quoted
# word starts no quote.
QUOTE_RE = re.compile(r'(?:^|(?<=hold: )|(?<=, ))"(.*?)"( \(decision log, [^()]*, [0-9-]{10}\)) ' + LINE_NOTE)


def quotes_for_floor(text):
    """TEXT with each quote of `decision line --form quote` as the store has it: no comment with the id, and no escape
    of `shown_text`, because the floor is not a GitHub page (PLAN-STORY-1363). The other words do not change."""
    def as_stored(part):
        part = re.sub(r"\\([\\*])", r"\1", part)
        return part.replace("&gt;", ">").replace("&lt;", "<").replace("&amp;", "&")
    return QUOTE_RE.sub(lambda quote: f'"{outside_code(as_stored, quote.group(1))}"{quote.group(2)}', text)


def decision_line(row, judge=None, cite_only=None, form="list"):
    """The 1 form in which a text for a person names the decision ROW. `list`: the line of the block
    `## Autonomous decisions`. `quote`: the same with no `- `, for a comment or a wait text. `text`: with no HTML
    comment, for a chat, because a chat shows it. Slack reads `<!channel>` as a mention, also in a code span."""
    by = "a person" if row["decided_by"].startswith("human:") else row["decided_by"]
    origin = f"(decision log, {by}, {row['at'][:10]})"
    if form == "text":
        return f'"{html.escape(row["summary"], quote=False)}" {origin}'
    mark = f" · judge {judge}" if judge else f" · cite only: {cite_only}" if cite_only else ""
    return ("- " if form == "list" else "") + f'"{shown_text(row["summary"])}" {origin} <!-- {row["id"]}{mark} -->'


def cmd_decision_line(con, a):
    """Print the line of 1 decision for a person. It writes nothing."""
    if a.form == "text" and (a.judge or a.cite_only):
        raise UsageError("decision line: --form text has no comment, so it takes no --judge and no --cite-only", code=2)
    if a.cite_only is not None and (not one_line(a.cite_only) or "--" in a.cite_only
                                    or a.cite_only != a.cite_only.strip()):
        raise UsageError("decision line: --cite-only is empty, starts or ends with a space, or holds `--` or a control "
                         "character", code=2)
    for name, value in (("--id", a.id), ("--judge", a.judge)):
        if value is not None and not DECISION_ID_RE.fullmatch(value):
            raise UsageError(f"decision line: {name} must be D- and 1 to 9 digits", code=2)
    row = con.execute("SELECT * FROM decisions WHERE id = ?", (a.id,)).fetchone()
    if row is None:
        raise UsageError(f"no decision with id {a.id}")
    if NAMES_DECISION_RE.search(row["summary"]):
        print(f"sofa-state: the sentence of {a.id} names a decision ID; it is from before the rule. Say in your own "
              "words what it decides, and do not quote it", file=sys.stderr)
    print(decision_line(row, a.judge, a.cite_only, a.form))


def graph_source_since(con, at):
    """The time from which a row of the log is no source for another decision (PLAN-STORY-1362). A row from before it
    keeps the rule of its time, so a PR that is open at the update of the team merges."""
    return rule_since(con, "decision.graph-source.since", at)


def log_source_fault(decision_id):
    """Why a basis that names a row of the log is refused, with the action."""
    return (f"{decision_id} is a row of the decision log, and the log is no source for another decision: name the graph "
            "page that holds the rule, or send BLOCKED · decision when no page holds it")


def judge_mark_fault(con, row, judge_id, old):
    """Why the row JUDGE_ID does not prove the approval of the decision ROW, or None. An approval holds for 1 action,
    so the 2 rows are of 1 story: the same `story`, or `<story>-<word>`, the form of a card of that story. An OLD row
    (from before `graph_source_since`) keeps the rule of its time."""
    fault = source_decision_fault(con, judge_id)
    if fault or old:
        return fault
    story = con.execute("SELECT story FROM decisions WHERE id = ?", (judge_id,)).fetchone()["story"] or ""
    if story == row["story"] or story.startswith(f"{row['story']}-"):
        return None
    return f"{judge_id} is a decision of {story}, and it approves no action of {row['story']}"


def source_decision_fault(con, decision_id):
    """Why the decision DECISION_ID is not an approval of a person or of decision-judge, or None."""
    row = con.execute(f"SELECT * FROM {DECISIONS} WHERE id = ?", (decision_id,)).fetchone()
    if row is None:
        return f"{decision_id} is not in the store"
    if not is_source_author(row["decided_by"]):
        return f"{decision_id} is not a decision of a person or of decision-judge"
    return superseded_fault(row)


def basis_faults(con, basis, level, reversibility, log_is_source=False):
    """The faults of the form of BASIS. LOG_IS_SOURCE is true only for a row from before `graph_source_since`: a
    decision of a person or of decision-judge was a source then. It opens no file."""
    faults = []
    words = basis.split()
    if not words:
        return ["the basis is empty"]
    for word in words:
        page = BASIS_PAGE_RE.fullmatch(word)
        if page:
            if page.group(1) not in BASIS_GRAPHS:
                faults.append(f"a page of the graph {page.group(1)} is an information source, so send the question "
                              "as BLOCKED · decision (station Rule 2)")
            elif ".." in page.group(2).split("/"):
                faults.append("a page path has a .. part")
        elif DECISION_ID_RE.fullmatch(word):
            fault = source_decision_fault(con, word) if log_is_source else log_source_fault(word)
            if fault:
                faults.append(fault)
        elif word == "own-detail":
            if level != "detail" or reversibility != "reversible":
                faults.append("own-detail is only for a decision with the level detail that is reversible")
        elif word not in BASIS_WORDS and not BASIS_PLAN_RE.fullmatch(word):
            faults.append(f"a word has no known form (the forms: {BASIS_FORMS})")
    return faults


def graph_folders(root):
    """The folder of each graph of <root>/.claude/knowledge.json. Raises UsageError (exit 2) when it cannot read it."""
    path = os.path.join(root, ".claude", "knowledge.json")
    try:
        with open(path, encoding="utf-8") as handle:
            graphs = json.load(handle)["graphs"]
        return {name: value["path"] for name, value in graphs.items()}
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        raise UsageError(f"decision check: cannot read the graphs of .claude/knowledge.json ({type(error).__name__}); "
                         "nothing checked.", code=2)


def page_fault(root, head, folders, word):
    """Why the page WORD (<graph>:/<path>) is not in the main folder and not in the commit HEAD, or None."""
    graph, rel = BASIS_PAGE_RE.fullmatch(word).groups()
    folder = folders.get(graph)
    if not isinstance(folder, str) or os.path.isabs(folder) or ".." in folder.split("/"):
        return f"the graph {graph} has no folder in .claude/knowledge.json"
    path = f"{folder.strip('/')}/{rel}"
    if os.path.isfile(os.path.join(root, path)):
        return None
    if head:
        done = subprocess.run(["git", "-C", root, "cat-file", "-e", f"{head}:{path}"],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if done.returncode == 0:
            return None
    return f"the page {word} is not in the main folder" + (" and not in the head of the PR" if head else "")


def decision_block(body):
    """The lines of the block `## Autonomous decisions` of BODY, or None with no heading. A line with a new heading
    ends the block."""
    lines = body.splitlines()
    starts = [i for i, line in enumerate(lines) if DECISIONS_HEADING_RE.fullmatch(line.strip())]
    if not starts:
        return None
    block = []
    for line in lines[starts[-1] + 1:]:
        if re.match(r"#{1,6}[ \t]", line):
            break
        if line.strip().startswith("- "):
            block.append(line.strip())
    return block


def cmd_decision_check(con, a):
    """Check that each decision of the block `## Autonomous decisions` of a PR body has a decision source. 1 line
    for each finding and 1 count line. Exit 0: no finding. Exit 1: a finding. Exit 2: the check could not run."""
    if not HEAD_COMMIT_RE.fullmatch(a.head or "0" * 40):
        raise UsageError("decision check: --head is not a full commit id (40 hex digits); nothing checked.", code=2)
    try:
        body = sys.stdin.read() if a.body_file == "-" else open(a.body_file, encoding="utf-8").read()
    except (OSError, ValueError) as error:
        raise UsageError(f"decision check: cannot read the body ({type(error).__name__}); nothing checked.", code=2)
    if body.strip() in ("", "null"):
        # An empty body, or the `null` that jq prints for a missing field, is a read that failed, not a PR body.
        raise UsageError("decision check: the body is empty; nothing checked.", code=2)
    root = a.root or main_folder()
    since = basis_since(con, a.at)
    risky_since = rule_since(con, "decision.risky.since", a.at)
    graph_since = graph_source_since(con, a.at)
    line_since = line_form_since(con, a.at)
    con.commit()
    block = decision_block(body)
    findings, checked, folders = [], 0, None
    if block is None:
        findings.append("the body has no heading ## Autonomous decisions")
    elif not block:
        findings.append("the block has no line that starts with `- `")
    for line in block or []:
        note = LINE_NOTE_END_RE.search(line)
        found = BLOCK_LINE_RE.match(line)
        if not note and not found:
            if not BLOCK_NONE_RE.match(line):
                findings.append("a line of the block names no decision and does not say none: print the line with "
                                "`sofa-state decision line --id <D-id>`")
            continue
        checked += 1
        if note:
            decision_id, judge_id, cite_only = note.groups()
        else:
            decision_id = found.group(1)
            judge = JUDGE_REF_RE.search(line)
            cite = CITE_ONLY_RE.search(line)
            judge_id, cite_only = judge and judge.group(1), cite and re.sub("-{2,}", "-", cite.group(1))
        row = con.execute(f"SELECT * FROM {DECISIONS} WHERE id = ?", (decision_id,)).fetchone()
        if row is None:
            findings.append(f"{decision_id} is not in the store")
            continue
        fault = superseded_fault(row)
        if fault:
            # A veto fails each row, also a row from before the rule: a person refused that decision.
            findings.append(fault)
            continue
        if note or (row["at"] or "") >= line_since:
            right = decision_line(row, judge_id, cite_only)
            if line != right:
                # The finding gives the full line, so an author on a plugin with no `decision line` can also repair it.
                what = "is not the line of the store" if note else "has the old form"
                findings.append(f"{decision_id}: its line {what}. Write: {right}")
                continue
        if is_source_author(row["decided_by"]):
            continue
        old = (row["at"] or "") < graph_since
        if judge_id:
            fault = judge_mark_fault(con, row, judge_id, old)
            if fault is None:
                continue
            if not old:
                findings.append(f"{decision_id}: its judge mark proves nothing: {fault}")
                continue
        # A risky subject needs the mark of station Rule 7 on its line. The reviewer found such a line with no mark
        # only in its read of the body (live run of 2026-12-14, PLAN-STORY-1206), after this check had passed it: that
        # cost 1 review round. A row from before the first run of this rule on the store (the key
        # `decision.risky.since`) passes, so a PR that is open at the update of the team merges.
        subjects = risky_subjects(row["decided_by"], row["summary"])
        if subjects and (row["at"] or "") >= risky_since and not cite_only:
            findings.append(f"{decision_id} names a risky subject ({', '.join(subjects)}) and its line has no "
                            "`· judge <D-id>` of a decision of decision-judge or of a person, and no "
                            "`· cite only: <reason>`: send BLOCKED · decision, then print the line again with "
                            f"`sofa-state decision line --id {decision_id} --judge <D-id>` or `--cite-only '<reason>'` "
                            "(station Rule 7)")
            continue
        if (row["at"] or "") < since:
            continue
        if not row["basis"]:
            findings.append(f"{decision_id} has no basis: correct it with `sofa-state decision log --corrects "
                            f"{decision_id} ... --basis <decision source>` and write the line of the new ID "
                            "(`sofa-state decision line`), or send BLOCKED · decision")
            continue
        faults = basis_faults(con, row["basis"], row["level"], row["reversibility"], log_is_source=old)
        for word in row["basis"].split():
            if BASIS_PAGE_RE.fullmatch(word) and word.split(":/")[0] in BASIS_GRAPHS and ".." not in word.split("/"):
                if folders is None:
                    folders = graph_folders(root)
                fault = page_fault(root, a.head, folders, word)
                if fault:
                    faults.append(fault)
        findings.extend(f"{decision_id}: {fault}" for fault in faults)
    for finding in findings:
        print(f"fail: {plain(finding)}")
    print(f"decision check: {checked} decision(s) checked, {len(findings)} finding(s)")
    if findings:
        raise Quiet("", code=1)


HEAD_COMMIT_RE = re.compile(r"[0-9a-f]{40}")
# The mark of a line whose decision only names a risky subject (station Rule 7): `· cite only: <reason>`.
CITE_ONLY_RE = re.compile(r"·[ \t]*cite only:[ \t]*(\S.*)")


# STORY-226: the subjects of a self-logged decision that go to decision-judge before the PR opens (D-10454).
# A plain "key" or "token" is not on the list: it gave most of the noise in the store.
RISKY_SUBJECTS = [
    ("ADR", [r"\bADRs?\b", r"\bADR-\d+"]),
    ("tool grant", [r"\b(dis)?allowed-?tools\b", r"\bgrant(s|ed)?\b", r"\bin (its |the )?tools\b",
                    r"\b(Edit|Write|Bash|Read|WebFetch|WebSearch|Agent|Skill)\([^)]*\)", r"\bmcp__"]),
    ("permission", [r"\bpermissions?\b"]),
    ("secret or key", [r"\bsecrets?\b", r"\b(private|secret|api|signing|deploy|ssh|app) keys?\b",
                       r"\bkey files?\b"]),
    ("licence", [r"\blicen[cs]es?\b"]),
    ("security", [r"\bsecurity\b"]),
]


def risky_subjects(by, summary):
    """The risky subjects that `summary` names. None for a judge row; the architect skips its own ADR (D-10455)."""
    if by in ("decision-judge", "hitl"):
        return []
    return [subject for subject, patterns in RISKY_SUBJECTS
            if not (subject == "ADR" and by == "architect")
            and any(re.search(p, summary or "", re.IGNORECASE) for p in patterns)]


def cmd_decision_risky(con, a):
    """Print the risky subjects of 1 decision, the same as the warning of `decision log`, or nothing."""
    row = con.execute("SELECT decided_by, summary FROM decisions WHERE id = ?", (a.id,)).fetchone()
    if row is None:
        raise UsageError(f"no decision with id {a.id}")
    subjects = risky_subjects(row["decided_by"], row["summary"])
    if subjects:
        print(", ".join(subjects))


def cmd_decision_floor(con, a):
    """Print the floor and the next id. --set writes the floor first."""
    con.execute("BEGIN IMMEDIATE")
    highest = max(store_numbers(con), default=0)
    floor = None
    if a.set is not None:
        if not FLOOR_RE.fullmatch(a.set):
            raise UsageError("--set must be a whole number of 1 to 9 digits", code=2)
        floor = int(a.set)
        if floor < highest:
            raise UsageError(f"--set {floor} is below the highest id of the store (D-{highest:03d}); "
                             "no floor written.", code=2)
    if floor is not None:
        con.execute("INSERT INTO kv (key, value) VALUES ('decision.floor', ?) "
                    "ON CONFLICT(key) DO UPDATE SET value = excluded.value", (str(floor),))
    has_key = con.execute("SELECT 1 FROM kv WHERE key = 'decision.floor'").fetchone() is not None
    text = f"floor {stored_floor(con)}" if has_key else "floor none"
    next_id = next_decision_id(con)
    con.commit()
    print(text)
    print(f"next {next_id}")


def cmd_decision_veto(con, a):
    """Veto a decision with a new row, and print its id. The vetoed row does not change (PLAN-STORY-1342). The story gets
    no check of a retired id, because a veto must not fail on the state of its story."""
    refuse_summary("decision veto", a.summary)
    con.execute("BEGIN IMMEDIATE")
    refuse_login_in_keys(con, "decision veto", a.by)
    old = refuse_superseded(con, a.id, 1)
    decision_id = next_decision_id(con)
    con.execute(INSERT_DECISION, (decision_id, old["story"], old["level"], old["confidence"], old["reversibility"],
                                  old["visibility"], a.by, a.summary, a.at, None, None, a.id, "veto", None))
    con.commit()
    print(decision_id)


def cmd_decision_list(con, a):
    """Print each row of the decision log, also a veto and a corrected row, with filters on story and time."""
    sql, args = f"SELECT * FROM {DECISIONS} WHERE 1=1", []
    if a.story:
        sql += " AND story = ?"
        args.append(a.story)
    if a.since:
        sql += " AND at >= ?"
        args.append(a.since)
    rows = con.execute(sql + " ORDER BY at, id", args).fetchall()
    emit(rows, a.json, ["id", "story", "level", "confidence", "reversibility", "visibility",
                        "decided_by", "at", "vetoed_at", "kind", "supersedes", "superseded_by", "basis", "note", "summary"])


# --- asks ---

# STORY-458: the limits of the words of a card. A text has no control character other than a new line or a tab.
ASK_TEXT_MAX, ASK_OPTIONS_MAX = 2000, 6
_ASK_TEXT = re.compile(r"[^\x00-\x08\x0b-\x1f\x7f]{1,2000}")
ASK_CHANNELS = ["slack", "teams", "generic", "claude"]  # "generic": the generic chat adapter (ADR-0055)


def check_ask_words(a):
    """The refusals of the words of `ask open` (exit 2, no row): a text that is empty, too long or holds a control
    character, more than ASK_OPTIONS_MAX options, a recommendation that names no option, a reason with no
    recommendation. The message names the option, never the text."""
    texts = [("--question", a.question), ("--reason", a.reason)] + [("--option", o) for o in a.option or []]
    for name, text in texts:
        if text is not None and not _ASK_TEXT.fullmatch(text):
            raise UsageError(f"ask open: {name} is empty, over {ASK_TEXT_MAX} characters, or holds a control "
                             "character; no change", 2)
    if len(a.option or []) > ASK_OPTIONS_MAX:
        raise UsageError(f"ask open: more than {ASK_OPTIONS_MAX} options; no change", 2)
    if a.recommend is not None and not 1 <= a.recommend <= len(a.option or []):
        raise UsageError("ask open: --recommend is not the number of an option (1 for the first); no change", 2)
    if a.reason is not None and a.recommend is None:
        raise UsageError("ask open: --reason needs --recommend; no change", 2)
    if (a.option or a.recommend is not None) and a.question is None:
        raise UsageError("ask open: --option and --recommend need --question; no change", 2)


def cmd_ask_open(con, a):
    """Open an ask to hitl. With --question, the store keeps the words of the card: the question, each option in the
    order of the card, the option that hitl recommends and its reason, and the channel (STORY-458). An ask opened
    again with --question gets the new words and options."""
    check_ask_words(a)
    con.execute("BEGIN IMMEDIATE")  # T1: the check and the write under 1 write lock
    refuse_retired(con, a, "items", a.story, "--story")
    refuse_private_key(con, "ask open", "items", a.story, "--story")
    con.execute("INSERT INTO asks (id, story, priority, opened_at, closed_at) VALUES (?, ?, ?, ?, NULL) "
                "ON CONFLICT(id) DO UPDATE SET story = excluded.story, priority = excluded.priority",
                (a.id, a.story, a.priority, a.at))
    if a.question is not None:
        con.execute("UPDATE asks SET question = ?, reason = ?, channel = ? WHERE id = ?",
                    (a.question, a.reason, a.channel, a.id))
        con.execute("DELETE FROM ask_options WHERE ask = ?", (a.id,))
        for n, words in enumerate(a.option or [], start=1):
            con.execute("INSERT INTO ask_options (ask, position, words, recommended) VALUES (?, ?, ?, ?)",
                        (a.id, n, words, 1 if n == a.recommend else 0))
    con.commit()


def cmd_ask_close(con, a):
    """Close an ask."""
    cur = con.execute("UPDATE asks SET closed_at = ? WHERE id = ? AND closed_at IS NULL", (a.at, a.id))
    con.commit()
    if cur.rowcount == 0:
        raise UsageError(f"no open ask with id {a.id}")


def cmd_ask_reopen(con, a):
    """Open a closed ask again, with its words, because a person took the answer back. `ask open` keeps closed_at of
    an ask that is there. An open ask stays as it is (exit 0), so a caller can do the step again after a stop."""
    cur = con.execute("UPDATE asks SET closed_at = NULL WHERE id = ? AND closed_at IS NOT NULL", (a.id,))
    con.commit()
    if cur.rowcount == 0:
        if con.execute("SELECT 1 FROM asks WHERE id = ?", (a.id,)).fetchone() is None:
            raise UsageError(f"no ask with id {a.id}")
        print(f"ask {a.id} is open; no change")


APPROVE_CARDS = ("first", "reply")
APPROVE_ANSWERS = ("approve", "change", "accept", "accept and prioritize", "reject")


def cmd_ask_approve(con, a):
    """Write the Approve record of 1 hitl card (PLAN-STORY-1111, spec PLAN-STORY-1068 sections 2 and 3.3). The text
    comes from --text-file as bytes, and the record keeps their SHA-256. The command refuses, and writes nothing, a
    second record of 1 question, an ask that is closed or not there, and a --session whose stored role is not hitl.
    The same record again is no error, also for a closed ask, because hitl does the step again after a stop.
    The session check is a consistency guard, not a security boundary: no store write binds to its caller."""
    try:
        data = Path(a.text_file).read_bytes()
        text = data.decode("utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise UsageError(f"ask approve: --text-file cannot be read as UTF-8 text ({type(error).__name__}); "
                         "no record written", 2) from None
    if not text.strip():
        raise UsageError("ask approve: --text-file is empty; no record written", 2)
    labels = a.label or []
    if any(not lab.strip() or "\n" in lab for lab in labels):
        raise UsageError("ask approve: a --label is empty or holds a new line; no record written", 2)
    con.execute("BEGIN IMMEDIATE")
    role = con.execute("SELECT role FROM sessions WHERE name = ?", (a.session,)).fetchone()
    if role is None or role[0] != "hitl":
        raise UsageError(f"ask approve: the session {a.session} is not a stored session with the role hitl; "
                         "no record written", 2)
    ask = con.execute("SELECT closed_at FROM asks WHERE id = ?", (a.id,)).fetchone()
    if ask is None:
        raise UsageError(f"ask approve: no ask with id {a.id}; no record written", 2)
    record = (a.issue, a.card, a.answer, text, hashlib.sha256(data).hexdigest(), json.dumps(labels), a.close)
    old = con.execute("SELECT issue, card, answer, text, text_sha256, labels, close FROM approvals WHERE question = ?",
                      (a.id,)).fetchone()
    if old is not None and tuple(old) == record:
        con.rollback()
        print(f"the ask {a.id} has this Approve record; no change")
        return
    if old is not None:
        raise UsageError(f"ask approve: the ask {a.id} has an Approve record; a record is never replaced; "
                         "no record written", 2)
    if ask[0] is not None:
        raise UsageError(f"ask approve: the ask {a.id} is closed; no record written", 2)
    con.execute("INSERT INTO approvals (question, issue, card, answer, text, text_sha256, labels, close, recorded_by, "
                "recorded_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (a.id, *record, a.session, a.at))
    con.commit()


NEED_CHANNELS = ["slack", "teams", "generic", "claude", "page"]
_PERSON = re.compile(r"human:[A-Za-z0-9][A-Za-z0-9._-]{0,63}")


# --- the human team: the table people, a read copy of the person pages ---
# The person pages of the knowledge brain stay the record of the human team. `sofa-people add` writes the pages and
# then the rows of its batch (`people upsert`), and `sofa-people sync` writes the rows again from the pages
# (`people upsert --replace`). `sofa-people list` and the login check of the 3 writers below read the rows, so no
# reader starts git or reads a page. The kv key PEOPLE_SYNCED says that the rows are the team. A store with no such
# key (a store of an earlier version, or a new store) gets the person pages of the main folder 1 time
# (page_rows, the base of write_people), so a team that has pages needs no step of a person.

# The same key is in readiness.py (PEOPLE_SYNCED), which holds the reader of the rows (store_people).
PEOPLE_SYNCED = "people.synced_at"
# The fields of a person, as `sofa-people list --json` gives them: the texts (a page with no such tag gives no key,
# and the row holds NULL) and the lists (stored as JSON).
PEOPLE_TEXTS = ("role", "escalates_to", "slack", "slack_id", "github")
PEOPLE_LISTS = ("owns", "aliases", "sources")
PEOPLE_COLUMNS = ("slug", "name", *PEOPLE_TEXTS, *PEOPLE_LISTS)
# teams_id is not in PEOPLE_COLUMNS, because no page holds it: a write from the pages must not clear it. A store of an
# earlier version has the ID in the kv key TEAMS_ID_OLD + slug. `teams_ids` reads the column first, then that key;
# write_people copies the key into the column. Only a sync (REPLACE) removes the key of a slug that is not on the team,
# because another write can come from a folder that does not have each page yet. The key of a person stays, and `people teams-id --slug` changes it too, because a session of an earlier version reads only the key.
TEAMS_ID_OLD = "chat.entra."
# The user ID of a person in the generic chat (ADR-0055 item 12). The sync removes it too (PLAN-STORY-1327).
GENERIC_USER = "chat." + "user.generic."
# A slug is the file name of a person page with no `.md`: 1 to 200 characters, no /, no control character.
_PERSON_SLUG = re.compile(r"[^/\x00-\x1f\x7f]{1,200}")
_TEAMS_ID = re.compile(r"[0-9a-fA-F]{8}-(?:[0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12}")
PEOPLE_UPSERT = (f"INSERT INTO people ({', '.join(PEOPLE_COLUMNS)}, updated_at) "
                 f"VALUES ({', '.join('?' * (len(PEOPLE_COLUMNS) + 1))}) ON CONFLICT(slug) DO UPDATE SET "
                 + ", ".join(f"{c} = excluded.{c}" for c in (*PEOPLE_COLUMNS[1:], "updated_at")))


def people_synced(con):
    """True when the rows of people are the team: a write of the team set the key PEOPLE_SYNCED."""
    return con.execute("SELECT 1 FROM kv WHERE key = ?", (PEOPLE_SYNCED,)).fetchone() is not None


def person_row(person, n, lead):
    """The row of 1 person (the values of PEOPLE_COLUMNS) from an object of `sofa-people list --json`. A wrong form
    exits 2, and the message names the number of the person and the field, never a value."""
    if not isinstance(person, dict):
        raise UsageError(f"{lead}: person {n} is not an object; no change", 2)
    slug = person.get("slug")
    if not isinstance(slug, str) or not _PERSON_SLUG.fullmatch(slug):
        raise UsageError(f"{lead}: person {n} has no slug in the form of a page name; no change", 2)
    row = [slug, person.get("name", slug)]
    for key in PEOPLE_TEXTS:
        row.append(person.get(key))
    for key in PEOPLE_LISTS:
        value = person.get(key, [])
        if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
            raise UsageError(f"{lead}: person {n}: {key} is not a list of texts; no change", 2)
        row.append(json.dumps(value))
    for key, value in zip(PEOPLE_COLUMNS[1:2 + len(PEOPLE_TEXTS)], row[1:]):
        if value is not None and not isinstance(value, str):
            raise UsageError(f"{lead}: person {n}: {key} is not a text; no change", 2)
    return tuple(row)


def page_people(limit=None):
    """The people of the person pages of the main folder, as `readiness.person_pages` gives them. None when there
    are no pages to read: no git repository, or no knowledge graph in .claude/knowledge.json. A GitTimeout (a
    UsageError), a page or a registry that cannot be read, and the ValueError of a refused path go to the caller."""
    try:
        root = Path(main_folder(limit))
    except (subprocess.CalledProcessError, OSError):
        return None
    import readiness as rd
    path, fault = rd.knowledge_entry(root)
    if fault:
        raise ValueError(fault)
    return rd.person_pages(root / path) if path else None


def write_people(con, rows, at, replace=False, dry_run=False, base=()):
    """Write ROWS (person_row) in 1 write transaction, and set PEOPLE_SYNCED. REPLACE removes each person that ROWS
    do not hold. DRY_RUN writes nothing. BASE is the rows of the person pages for a store that never got the team:
    the transaction writes each row of BASE that ROWS do not hold, but only while the store has no PEOPLE_SYNCED key,
    so 2 processes that import at the same time write the pages 1 time. With no row to write and no key to set, it
    writes nothing. Return (added, changed, removed, imported): the counts of the rows of ROWS that are or would be
    new and different, of the rows that are or would be gone, and of the rows that came from BASE."""
    con.execute("BEGIN IMMEDIATE")
    try:
        old = {r[0]: tuple(r) for r in con.execute(f"SELECT {', '.join(PEOPLE_COLUMNS)} FROM people")}
        new = {r[0]: r for r in rows}
        added = sum(1 for slug in new if slug not in old)
        changed = sum(1 for slug, row in new.items() if slug in old and old[slug] != row)
        gone = [slug for slug in old if slug not in new] if replace else []
        pages = {} if replace or people_synced(con) else {r[0]: r for r in base if r[0] not in new}
        if dry_run or (not rows and not pages and not replace):
            con.rollback()
            return added, changed, len(gone), 0
        con.executemany("DELETE FROM people WHERE slug = ?", [(slug,) for slug in gone])
        con.executemany(PEOPLE_UPSERT, [(*row, at) for slug, row in {**pages, **new}.items() if old.get(slug) != row])
        con.execute("INSERT INTO kv (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                    (PEOPLE_SYNCED, at))
        con.execute("UPDATE people SET teams_id = (SELECT value FROM kv WHERE key = ? || slug) WHERE teams_id IS NULL",
                    (TEAMS_ID_OLD,))
        if replace:
            for lead in (TEAMS_ID_OLD, GENERIC_USER):
                con.execute("DELETE FROM kv WHERE substr(key, 1, ?) = ? AND substr(key, ?) NOT IN (SELECT slug FROM people)",
                            (len(lead), lead, len(lead) + 1))
        con.commit()
        return added, changed, len(gone), len(pages)
    except BaseException:
        con.rollback()
        raise


def page_rows(con, lead, limit=None):
    """The rows of the person pages of the main folder, for a store that has no PEOPLE_SYNCED key: the base of its
    first write. An empty list for a store that has the key, with no git call and no page read."""
    if people_synced(con):
        return []
    return [person_row(p, n, lead) for n, p in enumerate(page_people(limit) or [], 1)]


def cmd_people_upsert(con, a):
    """`people upsert --file FILE [--replace] [--dry-run]`: write each person of FILE (a JSON list of the objects of
    `sofa-people list --json`; `-` is stdin) as 1 row. `--replace` also removes each person that FILE does not hold,
    so the rows are FILE. A store that never got the team gets the person pages of the main folder first, so a batch
    of 1 new person does not hide the people who have a page. It prints counts only."""
    lead = "people upsert"
    try:
        text = sys.stdin.read() if a.file == "-" else Path(a.file).read_text("utf-8")
        people = json.loads(text)
    except (OSError, ValueError):
        raise UsageError(f"{lead}: --file is not a JSON file that can be read; no change", 2) from None
    if not isinstance(people, list):
        raise UsageError(f"{lead}: --file does not hold a JSON list; no change", 2)
    rows = [person_row(p, n, lead) for n, p in enumerate(people, 1)]
    if len({r[0] for r in rows}) != len(rows):
        raise UsageError(f"{lead}: 2 people of --file have 1 slug; no change", 2)
    base = []
    if not a.replace and not a.dry_run:
        try:
            base = page_rows(con, lead, git_timeout())
        except UsageError:
            raise
        except Exception:
            raise UsageError(f"{lead}: the person pages of the main folder cannot be read, and the store never "
                             "got the team; no change") from None
    added, changed, removed, imported = write_people(con, rows, a.at, replace=a.replace, dry_run=a.dry_run, base=base)
    same = len(rows) - added - changed
    if a.dry_run:
        print(f"people: {added} to add, {changed} to change, {removed} to remove, {same} the same; no change")
    else:
        print(f"people: {added} added, {changed} changed, {removed} removed, {same} the same"
              + (f"; {imported} more from the person pages of the main folder" if imported else ""))


def cmd_people_teams_id(con, a):
    """`people teams-id`: print 1 JSON object, the Teams ID of each person that has one, by slug. With `--slug S --id ID`:
    keep ID as the Teams ID of S. A store that does not hold the team yet gets a row with only the slug and the ID, and
    the first write of the team fills it. A refusal names no value."""
    lead = "people teams-id"
    if a.slug is None and a.id is None:
        import readiness as rd
        print(json.dumps(rd.teams_ids(con), sort_keys=True))
        return
    if a.slug is None or a.id is None:
        raise UsageError(f"{lead}: --slug and --id go together; no change", 2)
    if not _PERSON_SLUG.fullmatch(a.slug):
        raise UsageError(f"{lead}: --slug is not in the form of a page name; no change", 2)
    if not _TEAMS_ID.fullmatch(a.id):
        raise UsageError(f"{lead}: --id is not a GUID (8-4-4-4-12 hex digits); no change", 2)
    import readiness as rd
    con.execute("BEGIN IMMEDIATE")
    try:
        rows = {slug for slug, in con.execute("SELECT slug FROM people")}
        holders = [s for s, value in rd.teams_ids(con).items() if s != a.slug and value.lower() == a.id.lower()]
        if rows.intersection(holders):
            raise UsageError(f"{lead}: another person has this ID already; no change")
        # An old key with no row is of a person who left, or the store does not hold the team yet. sofa-chat person set
        # has compared the ID with each person of sofa-people list before this call.
        con.executemany("DELETE FROM kv WHERE key = ?", [(TEAMS_ID_OLD + s,) for s in holders])
        if people_synced(con) and not con.execute("SELECT 1 FROM people WHERE slug = ?", (a.slug,)).fetchone():
            raise UsageError(f"{lead}: no person of sofa-people list has this slug; no change")
        con.execute("INSERT INTO people (slug, name, teams_id, updated_at) VALUES (?, ?, ?, ?) "
                    "ON CONFLICT(slug) DO UPDATE SET teams_id = excluded.teams_id, updated_at = excluded.updated_at",
                    (a.slug, a.slug, a.id.lower(), a.at))
        con.execute("UPDATE kv SET value = ? WHERE key = ?", (a.id.lower(), TEAMS_ID_OLD + a.slug))
        con.commit()
    except BaseException:
        con.rollback()
        raise


def person_logins(con, a, lead):
    """The github field of each person of the human team (casefold): the rows of people (PLAN-STORY-922, Q1). It
    reads no page and starts no git, except for the one-time import of a store that never got the team, and that
    import ends before the write lock of the caller. It fails closed: no person with a github field, or an import
    that cannot read the pages, refuses with exit 2."""
    return {github.casefold() for _, github in people_with_github(con, a, lead)}


def people_with_github(con, a, lead):
    """(slug, github) of each person of the human team who has a github field. Fail closed, as person_logins."""
    none = UsageError(f"{lead}: sofa-people list gave no person with a github field; no change", 2)
    if not people_synced(con):
        try:
            base = page_rows(con, lead, git_timeout())
        except UsageError as e:
            raise UsageError(f"{lead}: {e}; no change", 2) from None
        except Exception:
            raise none from None
        # No person page: no write and no key, so the next call reads the pages again.
        if base:
            write_people(con, [], a.at, base=base)
    pairs = github_pairs(con)
    if not pairs:
        raise none
    return pairs


def github_pairs(con):
    """(slug, github) of each row of people with a github field."""
    return [(slug, github.strip()) for slug, github in con.execute("SELECT slug, github FROM people ORDER BY slug")
            if isinstance(github, str) and github.strip()]


def github_by_slug(pairs):
    """{slug: github} of PAIRS (casefold slug), without a slug that is also the github of a person: that text is a login."""
    githubs = {github.casefold() for _, github in pairs}
    return {slug.casefold(): github for slug, github in pairs if slug.casefold() not in githubs}


# The columns that fix-logins changes: columns of the guard union of private_values, and chores.done_by.
# Not `decisions.decided_by`: that table takes inserts only, and private_values reads the person from `people`.
LOGIN_COLUMNS = [("interactions", "by_whom"), ("need_acks", "by_whom"), ("items", "waits_on"),
                 ("recommendations", "decided_by"), ("chores", "done_by")]


def cmd_snapshot_fix_logins(con, a):
    """`snapshot fix-logins [--dry-run]` (PLAN-STORY-922, section 5): change human:<slug> to human:<github> in each
    column of LOGIN_COLUMNS, when slug is the slug of a person of the team with a github field (casefold). 1 copy of
    the store, then 1 write transaction. It prints counts only, never a value or a key. Only the operator runs it
    (ADR-0016)."""
    lead = "snapshot fix-logins"
    pairs = people_with_github(con, a, lead)
    by_slug = github_by_slug(pairs)
    githubs = {github.casefold() for _, github in pairs}
    con.execute("BEGIN IMMEDIATE")
    try:
        changes, left = [], 0
        for table, col in LOGIN_COLUMNS:
            rows = []
            for rowid, value in con.execute(f"SELECT rowid, {col} FROM {table} WHERE {col} LIKE 'human:%'"):
                x = value[len("human:"):].strip().casefold()
                if x in by_slug:
                    rows.append((f"human:{by_slug[x]}", rowid))
                elif x not in githubs:
                    left += 1
            changes.append((table, col, rows))
        if not a.dry_run and any(rows for _, _, rows in changes):
            copy_store(con, a, lead)
            for table, col, rows in changes:
                con.executemany(f"UPDATE {table} SET {col} = ? WHERE rowid = ?", rows)
        verb = "would change" if a.dry_run else "changed"
        for table, col, rows in changes:
            print(f"{table}.{col}: {len(rows)} rows {verb}")
        print(f"left: {left} values that are not a slug or a github login")
        if a.dry_run:
            con.rollback()
        else:
            con.commit()
    except BaseException:
        con.rollback()
        raise


def refuse_not_person(lead, value, logins):
    """Refuse (exit 2) a human:<x> VALUE when x is not the github field of a person of the team (PLAN-STORY-922, Q1).
    The message never holds the value."""
    if value and value.startswith("human:") and value[len("human:"):].strip().casefold() not in logins:
        raise UsageError(f"{lead}: --by is not human:<github login> of a person of sofa-people list; no change", 2)


def refuse_login_in_keys(con, lead, value):
    """Refuse (exit 2) a human:<x> VALUE when x is in a live key of ROW_TABLES in any letter case, the match of the
    guard (PLAN-STORY-922, Q2): the write would make a store that `snapshot take` refuses. The caller holds the write
    lock. The message names the table and the count, never the value or a key."""
    if not value or not value.startswith("human:"):
        return
    login = value[len("human:"):].strip()
    if len(login) < GUARD_MIN_CHARS:
        return
    needle = login.casefold()
    held = []
    for table, t in ROW_TABLES.items():
        n = sum(1 for (k,) in con.execute(f"SELECT {t['key']} FROM {table}") if needle in (k or "").casefold())
        if n:
            held.append(f"{n} of {table}")
    if held:
        raise UsageError(f"{lead}: the login is in {', '.join(held).replace(' of ', ' live keys of ', 1)}; run "
                         "sofa-state snapshot fix-logins --dry-run, or rename the keys; no change", 2)


def refuse_private_key(con, lead, table, key, arg=None):
    """Refuse (exit 2) a new KEY of TABLE that holds a value of `private_values` (PLAN-STORY-922, Q3), with the
    matcher of the guard. An existing key passes, so each old row can still change and close. ARG names a reference
    to a key of TABLE (for example `--story`), which the snapshot also shows; with no ARG, KEY is the new key itself.
    The caller holds the write lock. It starts no git and reads no file (keys_only)."""
    if not key:
        return
    col = ROW_TABLES[table]["key"]
    if con.execute(f"SELECT 1 FROM {table} WHERE {col} = ?", (key,)).fetchone():
        return
    folded = key.casefold()
    for kind, v in private_values(con, None, keys_only=True):
        if v.casefold() in folded:
            word = "id" if table == "items" else "name"
            what = f"{arg} is a new {word} that" if arg else f"the new {word}"
            raise UsageError(f"{lead}: {what} holds {kind}; give another {word}; no change", 2)


def cmd_ask_ack(con, a):
    """Record the first acknowledgement of 1 need, an ask to hitl (STORY-447, Done when 1): the person (human:<login>),
    the channel and the time. The first acknowledgement wins: a later one writes nothing and says when the first came.
    The person stays in the store; the snapshot gives only the time."""
    if not _PERSON.fullmatch(a.by):
        raise UsageError("ask ack: --by is not human:<login> (a person of the human team); no change", 2)
    refuse_not_person("ask ack", a.by, person_logins(con, a, "ask ack"))
    con.execute("BEGIN IMMEDIATE")
    refuse_login_in_keys(con, "ask ack", a.by)
    if con.execute("SELECT 1 FROM asks WHERE id = ?", (a.id,)).fetchone() is None:
        raise UsageError(f"ask ack: no ask with id {plain(a.id)}; no change")
    old = con.execute("SELECT at FROM need_acks WHERE need = ?", (a.id,)).fetchone()
    if old is not None:
        con.rollback()
        print(f"ask {a.id} was acknowledged at {old['at']}; no change")
        return
    con.execute("INSERT INTO need_acks (need, by_whom, channel, at) VALUES (?, ?, ?, ?)", (a.id, a.by, a.channel, a.at))
    con.commit()


CHORE_STATES = ["open", "done"]
_CHORE_BY = re.compile(r"human:[A-Za-z0-9][A-Za-z0-9._-]{0,63}|[a-z][a-z0-9-]{0,39}")


# STORY-600 (ADR-0023): the signals that need the operator, the action that each recommends, and the role that acts. The
# other signals of STORY-598 are actions of the orchestrator alone (the supply, the WIP limit, a feature done but not
# closed), so they raise no recommendation.
REC_ACTIONS = {
    "stream_stalled": "Give the {stream} stream its next ready work, or leave it idle on purpose.",
    "feature_not_moving": "Unblock the open stories of {feature}, or split or stop the feature.",
    "fix_rate_low": "Put the open bugs first in the queue until the fix rate is over its floor.",
    "share_off": "Move work toward the share of the {stream} stream, or change its share.",
}
REC_ROLE = "orchestrator"
REC_DECISIONS = ["accepted", "changed", "declined"]
_REC_ID = re.compile(r"REC-[0-9]{1,9}")


def signal_key(x):
    return f"{x['signal']}|{x.get('stream') or ''}|{x.get('feature') or ''}"


def _num(rid):
    m = re.search(r"([0-9]+)$", rid or "")
    return int(m.group(1)) if m else 0


def loop_actions(snap):
    """The actions that the orchestrator does alone (STORY-601, ADR-0023, docs/adlc.md rule 30), from the snapshot:
    `queue`, the ready stories in the order of `policies.queue_order` (finish-first: the features closest to shipping
    first, the fewest stories left first; current: the order of the roadmap), with no story of `held`; `held`, the ready
    stories of a feature that is not started in a stream whose started features are at `policies.wip_limit` or over
    it; `spec`, the next backlog story of each feature closest to shipping (at most 3, the rule of STORY-521) in a stream
    whose supply of the week is under its target; and `close`, each feature done but not closed, for a TASK to the
    plan-auditor (rule 15). It reads only the snapshot: it writes no row of the store and no roadmap row."""
    policies = snap["rules"][POLICY_SET]
    roadmap = snap.get("roadmap") or {}
    stories = [x for x in roadmap.get("stories") or [] if x.get("id")]
    features = {f["id"]: f for f in roadmap.get("features") or [] if f.get("id")}

    def under(fid):
        return [x for x in stories if x.get("feature") == fid and x.get("state") != "cancelled"]

    def started(f):
        return f.get("state") in STARTED_PAGES or any(
            x.get("state") in STARTED_PAGES or x.get("state") in DONE_PAGES for x in under(f["id"]))
    open_features = {fid: f for fid, f in features.items() if f.get("state") not in CLOSED_PAGES}
    at_limit = {}
    for stream in POLICY_STREAMS:
        n = sum(1 for f in open_features.values() if f.get("stream") == stream and started(f))
        if n >= policies["wip_limit"][stream]:
            at_limit[stream] = n
    # The features closest to shipping: open, with 1 story done or more, the fewest stories left first.
    closest = sorted((fid for fid in open_features if any(x.get("state") in DONE_PAGES for x in under(fid))),
                     key=lambda fid: (sum(1 for x in under(fid) if x.get("state") not in DONE_PAGES), _num(fid)))
    rank = {fid: i for i, fid in enumerate(closest)}
    ready = [x for x in stories if x.get("state") == "ready"]
    held, queue = [], []
    for x in ready:
        f = features.get(x.get("feature")) or {}
        stream = x.get("stream")
        if f and stream in at_limit and f["id"] in open_features and not started(f):
            held.append({"story": x["id"], "feature": f["id"], "stream": stream, "open_features": at_limit[stream],
                         "wip_limit": policies["wip_limit"][stream]})
        else:
            queue.append(x)
    if policies["queue_order"] == "finish-first":
        queue.sort(key=lambda x: (rank.get(x.get("feature"), len(rank)), _num(x.get("feature")), _num(x["id"])))
    else:
        queue.sort(key=lambda x: _num(x["id"]))
    cards = {c["stream"]: c for c in snap["value"]["cards"]}
    low = {s for s, c in cards.items()
           if next((p for p in c["periods"] if p["period"] == "week"), {}).get("supply_word") in ("running low", "starving")}
    spec = []
    for stream in POLICY_STREAMS:
        if stream not in low:
            continue
        for fid in [f for f in closest if open_features[f].get("stream") == stream][:3]:
            nxt = sorted((x for x in under(fid) if x.get("state") == "backlog"), key=lambda x: _num(x["id"]))
            if nxt:
                spec.append({"story": nxt[0]["id"], "feature": fid, "stream": stream})
    close = [{"feature": fid, "stream": stream, "to": "plan-auditor"} for stream in POLICY_STREAMS
             for fid in (cards.get(stream) or {}).get("done_not_closed") or []]
    return {"queue_order": policies["queue_order"], "queue": [x["id"] for x in queue], "held": held, "spec": spec,
            "close": close}


# With no floor configuration the operating loop is off: `loop actions` and `recommend sync` say so and exit 0, so a
# factory that has no file yet keeps its queue as before. A bad file still stops them with its message.
LOOP_OFF = "no floor configuration; the operating loop is off; run /sofa:setup (step 5.7)"


def loop_is_off(a):
    path, _ = floor_config_path(a)
    return not os.path.exists(path)


def roadmap_milestones(roadmap):
    """The milestone ids of the roadmap of `read_selected_roadmap` (git: a tuple, Plan: a dict, none: None), in the
    order of their number."""
    if roadmap is None:
        return []
    pages = roadmap["pages"] if isinstance(roadmap, dict) else roadmap[2]
    return sorted((rid for kind, rid, _ in pages if kind == "milestones"),
                  key=lambda rid: int(re.search(r"([0-9]+)$", rid).group(1)))


def cmd_floor_init(con, a):
    """`floor init` (the bootstrap of the floor configuration): a proposal of the 4 sets of `.claude/sofa-floor.json`
    with each milestone of the roadmap in a stream (`--default-stream`, product by default; `--stream MILESTONE=STREAM`
    for 1 milestone). It prints the proposal; `--write` writes it, only when no file exists, after the strict reader
    checks it. The health limits and the policies are not written, so their defaults apply; prices come from
    `sofa-prices fetch --write`. It is the operator's file of rules, so setup puts it in a PR."""
    path, name = floor_config_path(a)
    default = a.default_stream or "product"
    if default not in STREAMS:
        raise UsageError("floor init: --default-stream is not product, quality or operations", 2)
    milestones = roadmap_milestones(read_selected_roadmap(a.db_path))
    given = {}
    for entry in a.stream or []:
        mid, eq, stream = entry.partition("=")
        if not eq or not RULE_FIELDS["streams"]["milestones"].key.fullmatch(mid) or stream not in STREAMS:
            raise UsageError("floor init: --stream is not MILESTONE-<n>=product|quality|operations", 2)
        if mid not in milestones:
            raise UsageError("floor init: --stream names a milestone that the roadmap does not have", 2)
        given[mid] = stream
    if not milestones:
        print("sofa-state: the roadmap gives no milestone; add them to streams.milestones when the roadmap has them",
              file=sys.stderr)
    # PLAN-STORY-667: revision 2, with the age limit of the prices and the template baseline.
    proposal = {"schema_version": 2, "health": {}, "streams": {"milestones": {m: given.get(m, default)
                                                                            for m in milestones}},
                "prices": {"prices_max_age_d": PRICES_MAX_AGE_DEFAULT}, BASELINE_SET: floor_template()}
    text = json.dumps(proposal, indent=2) + "\n"
    if not a.write:
        sys.stdout.write(text)
        return
    if os.path.exists(path):
        raise UsageError(f"floor init: {name} already exists; edit it, or check it with sofa-state floor check")
    folder = os.path.dirname(os.path.abspath(path))
    os.makedirs(folder, exist_ok=True)
    write_checked_floor(path, name, text)
    print(f"wrote {name}: {len(milestones)} milestones; next: prices (sofa-prices fetch --write), then a PR")


def floor_template():
    """The template baseline. The env SOFA_TEST_BAD_TEMPLATE=1 (a test hook, case 7 of PLAN-STORY-667) gives a template
    that the strict reader refuses."""
    base = baseline_template()
    if os.environ.get("SOFA_TEST_BAD_TEMPLATE") == "1":
        base["parameters"]["loaded_multiplier"]["typical"] = 11
    return base


def write_checked_floor(path, name, text):
    """Write TEXT to PATH through a temporary file in the same folder and a rename, only after the strict reader checks
    the temporary file. On a refusal nothing is written (exit 1). The temporary file has a new random name (mkstemp, as
    write_atomic), so no other file or link of that name is opened, and it keeps the mode of the old file."""
    folder = os.path.dirname(os.path.abspath(path))
    fd, tmp = tempfile.mkstemp(dir=folder, prefix=".sofa-floor-", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        if os.path.exists(path):
            os.chmod(tmp, os.stat(path).st_mode & 0o7777)
        else:
            mask = os.umask(0)
            os.umask(mask)
            os.chmod(tmp, 0o666 & ~mask)
        read_floor_config(tmp, name)
        os.replace(tmp, path)
        tmp = None
    finally:
        if tmp is not None:
            try:
                os.unlink(tmp)
            except OSError:
                pass


def cmd_floor_migrate(con, a):
    """`floor migrate` (PLAN-STORY-667, D-10587): print the revision 2 form of a revision 1 floor configuration; `--write`
    replaces the file after the strict reader checks the new text. The people and the weekly hours of revision 1 go;
    the template baseline comes, and 1 stderr line gives the count of the old people rows that differ from it."""
    path, name = floor_config_path(a)
    sets = read_floor_config(path, name)
    if BASELINE_SET in sets:
        print("floor migrate: the file is revision 2 already")
        return
    prices = {k: v for k, v in sets["prices"].items() if k not in ("people", "weekly_hours")}
    prices.setdefault("prices_max_age_d", PRICES_MAX_AGE_DEFAULT)
    base = floor_template()
    old_share = {x["role"]: x["share"] for x in sets["prices"].get("people") or []}
    for x in base["people"]:
        x["share"] = old_share.get(x["role"], x["share"])  # keep the share of a row of the same role (1 decimal)
    new = {"schema_version": 2, "health": sets["health"], "streams": sets["streams"], "prices": prices,
           BASELINE_SET: base}
    if POLICY_SET in sets:
        new[POLICY_SET] = sets[POLICY_SET]
    template_people, template_hours = floor_people({BASELINE_SET: base})
    old_people = sets["prices"].get("people") or []
    differ = sum(1 for x in old_people if x not in template_people)
    old_hours = sets["prices"].get("weekly_hours", template_hours)
    if differ or len(old_people) != len(template_people) or old_hours != template_hours:
        print(f"floor migrate: {differ} people rows and the weekly hours differ from the template; edit "
              "baseline.people and baseline.parameters.weekly_hours", file=sys.stderr)
    text = json.dumps(new, indent=2) + "\n"
    if not a.write:
        sys.stdout.write(text)
        return
    write_checked_floor(path, name, text)
    print(f"wrote {name}: revision 2; check baseline, then a PR")


def cmd_floor_check(con, a):
    """`floor check`: check the floor configuration with the strict reader of the snapshot, then each price and each
    person of the rule set `prices` (exit 1 and its message). The snapshot keeps its scrub: it drops a bad price or
    person and counts it in `nulled`, so 1 bad line does not stop the floor."""
    path, name = floor_config_path(a)
    sets = read_floor_config(path, name)
    check_prices(sets["prices"], f"the floor configuration ({name})")
    print(f"ok: {name}")


def floor_document_fix(repo):
    """The document-fix route of origin/main (PLAN-STORY-815, ADR-0031): (note or None, refuse|allow). It reads the
    file with `git show` at origin/main, never the working tree or the head of a PR, so a PR cannot change the route of
    its own merge. Each failure gives refuse (fail closed); a missing key gives refuse with no note."""
    try:
        rc, text, _ = run_git(repo, ["show", f"origin/main:{FLOOR_CONFIG}"])
    except OSError:
        rc = 1
    if rc != 0:
        return "no floor configuration on origin/main", DOCUMENT_FIX[0]
    try:
        data = json.loads(text)
    except ValueError:
        return "the floor configuration does not parse", DOCUMENT_FIX[0]
    if not isinstance(data, dict):
        return "the floor configuration does not parse", DOCUMENT_FIX[0]
    policies = data.get(POLICY_SET, {})
    if not isinstance(policies, dict):
        return POLICY_ERRORS["set"], DOCUMENT_FIX[0]
    value = policies.get("document_fix", DOCUMENT_FIX[0])
    if not isinstance(value, str) or value not in DOCUMENT_FIX:
        return POLICY_ERRORS["document_fix"], DOCUMENT_FIX[0]
    return None, value


def cmd_floor_document_fix(con, a):
    """`floor document-fix` (PLAN-STORY-815): print refuse or allow, exit 0. A note goes to stderr."""
    try:
        repo = a.repo or main_folder()
    except (subprocess.CalledProcessError, OSError):
        repo = None
    note, value = floor_document_fix(repo) if repo else ("no git repository", DOCUMENT_FIX[0])
    if note:
        print(f"floor document-fix: {note}; the route is refuse", file=sys.stderr)
    print(value)


def check_prices(prices, where):
    """Refuse the first bad value of the rule set `prices` with UsageError (exit 1). The message names the key and the
    rule, and counts an item of a list or a table from 1; it holds no value and no key of the file (STORY-488)."""
    if "checked_at" in prices and not _is_date(prices["checked_at"]):
        raise UsageError(f"{where}: prices.checked_at is not a date in the form YYYY-MM-DD")
    if "weekly_hours" in prices and not (type(prices["weekly_hours"]) is int and 1 <= prices["weekly_hours"] <= 80):
        raise UsageError(f"{where}: prices.weekly_hours is not a whole number from 1 to 80")
    if "models" in prices:
        models = prices["models"]
        if not isinstance(models, dict):
            raise UsageError(f"{where}: prices.models is not a JSON object")
        table = PriceTable()
        for i, (model, entry) in enumerate(models.items(), 1):
            if table.keep(model, entry) is None:
                raise UsageError(f"{where}: prices.models item {i} is not a price line: a model id, and keys "
                                 f"{', '.join(table.FIELDS)} (numbers from 0 to 10000; optional: "
                                 f"{', '.join(table.OPTIONAL)})")
    if "people" in prices:
        people = prices["people"]
        if not isinstance(people, list):
            raise UsageError(f"{where}: prices.people is not a list")
        form = PeopleList()
        for i, entry in enumerate(people, 1):
            rule = form.problem(entry)
            if rule is not None:
                raise UsageError(f"{where}: prices.people item {i}" + (" " if rule.startswith("is ") else ": ") + rule)


def cmd_loop_actions(con, a):
    """`loop actions` (STORY-601): print the actions alone of the orchestrator as 1 JSON object (`loop_actions`). With
    no floor configuration it prints `{"skipped": LOOP_OFF}`."""
    if loop_is_off(a):
        print(json.dumps({"skipped": LOOP_OFF}))
        return
    print(json.dumps(loop_actions(snapshot_dict(con, a)), sort_keys=True))


def cmd_recommend_sync(con, a):
    """`recommend sync` (STORY-600, Done when 1 and 3): the orchestrator runs it when it fills the queue. It takes the
    signals of the snapshot, raises 1 recommendation for each signal of REC_ACTIONS that opened since the last sync, and
    marks each signal that cleared. A signal that stays the same raises nothing; one that clears and comes back raises a
    new recommendation. It prints 1 JSON line for each new recommendation, for the ASK of the orchestrator to hitl. With
    no floor configuration it raises nothing and says that the loop is off."""
    if loop_is_off(a):
        print(f"sofa-state: {LOOP_OFF}", file=sys.stderr)
        return
    snap = snapshot_dict(con, a)
    now = {signal_key(x): x for x in snap["signals"] if x["signal"] in REC_ACTIONS}
    con.execute("BEGIN IMMEDIATE")
    try:
        was = {r["signal_key"]: r["state"] for r in con.execute("SELECT signal_key, state FROM signal_states")}
        last = max((int(r[0][4:]) for r in con.execute("SELECT id FROM recommendations") if _REC_ID.fullmatch(r[0])),
                   default=0)
        new = []
        for key, x in now.items():
            if was.get(key) == "open":
                continue
            last += 1
            rec = {"id": f"REC-{last}", "signal": x["signal"], "stream": x["stream"], "feature": x["feature"],
                   "cause": x["cause"], "numbers": x["numbers"],
                   "action": REC_ACTIONS[x["signal"]].format(stream=x["stream"], feature=x["feature"]),
                   "role": REC_ROLE}
            con.execute("INSERT INTO recommendations (id, signal_key, signal, stream, feature, cause, numbers, action, "
                        "role, raised_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        (rec["id"], key, x["signal"], x["stream"], x["feature"], x["cause"], dump(x["numbers"]),
                         rec["action"], REC_ROLE, a.at))
            con.execute("INSERT INTO signal_states (signal_key, state, since) VALUES (?, 'open', ?) ON CONFLICT"
                        "(signal_key) DO UPDATE SET state = 'open', since = excluded.since", (key, a.at))
            new.append(rec)
        for key, state in was.items():
            if state == "open" and key not in now:
                con.execute("UPDATE signal_states SET state = 'cleared', since = ? WHERE signal_key = ?", (a.at, key))
                con.execute("UPDATE recommendations SET cleared_at = ? WHERE signal_key = ? AND cleared_at IS NULL",
                            (a.at, key))
        con.commit()
    except BaseException:
        con.rollback()
        raise
    for rec in new:
        print(json.dumps(rec, sort_keys=True))


def cmd_recommend_decide(con, a):
    """`recommend decide` (STORY-600, Done when 2): hitl records the decision of the operator on a recommendation:
    accepted, changed (with the words of the change) or declined, who made it (human:<login>) and when. A decided
    recommendation is not decided again. The same decision of the same person again is no error (exit 0), because hitl
    does the step again after a stop."""
    if a.decision not in REC_DECISIONS:
        raise UsageError(f"recommend decide: --decision is not 1 of {', '.join(REC_DECISIONS)}; no change", 2)
    if not _PERSON.fullmatch(a.by or ""):
        raise UsageError("recommend decide: --by is not human:<login> (a person of the human team); no change", 2)
    if a.decision == "changed" and not (a.change and _ASK_TEXT.fullmatch(a.change)):
        raise UsageError("recommend decide: a changed recommendation needs --change with the words of the change; "
                         "no change", 2)
    refuse_not_person("recommend decide", a.by, person_logins(con, a, "recommend decide"))
    con.execute("BEGIN IMMEDIATE")
    refuse_login_in_keys(con, "recommend decide", a.by)
    row = con.execute("SELECT decision, decided_by, change FROM recommendations WHERE id = ?", (a.id,)).fetchone()
    if row is None:
        con.rollback()
        raise UsageError(f"recommend decide: no recommendation {plain(a.id)}; no change")
    change = a.change if a.decision == "changed" else None
    if tuple(row) == (a.decision, a.by, change):
        con.rollback()
        print(f"{a.id} has this decision; no change")
        return
    if row["decision"] is not None:
        con.rollback()
        raise UsageError(f"recommend decide: {plain(a.id)} is {row['decision']} already; no change")
    con.execute("UPDATE recommendations SET decision = ?, decided_by = ?, decided_at = ?, change = ? WHERE id = ?",
                (a.decision, a.by, a.at, change, a.id))
    con.commit()


def cmd_chore_open(con, a):
    """Open 1 chore (STORY-459): a step that only a person can do. --station is the role that waits for it, --item its
    work order, --words the step. An open chore with the same id gets the new values; a done chore opens again only
    with a new id. Each refusal exits 2 and names the option, not the value."""
    if not _ID.fullmatch(a.id):
        raise UsageError("chore open: --id is not in the form of an id; no change", 2)
    if not _ROLE.fullmatch(a.station):
        raise UsageError("chore open: --station is not a role name; no change", 2)
    if a.item is not None and not _ID.fullmatch(a.item):
        raise UsageError("chore open: --item is not in the form of a work order id; no change", 2)
    if not _ASK_TEXT.fullmatch(a.words):
        raise UsageError(f"chore open: --words is empty, over {ASK_TEXT_MAX} characters, or holds a control character; "
                         "no change", 2)
    con.execute("BEGIN IMMEDIATE")
    if a.item is not None:
        refuse_retired(con, a, "items", a.item, "--item")
        refuse_private_key(con, "chore open", "items", a.item, "--item")
    old = con.execute("SELECT state FROM chores WHERE id = ?", (a.id,)).fetchone()
    if old is not None and old["state"] == "done":
        raise UsageError(f"chore open: chore {plain(a.id)} is done; give a new id; no change", 2)
    con.execute("INSERT INTO chores (id, item, station, words, state, opened_at) VALUES (?, ?, ?, ?, 'open', ?) "
                "ON CONFLICT(id) DO UPDATE SET item = excluded.item, station = excluded.station, "
                "words = excluded.words", (a.id, a.item, a.station, a.words, a.at))
    con.commit()


def cmd_chore_done(con, a):
    """Mark 1 open chore done (STORY-459): the time and who did it (human:<login>, or the role that checked it)."""
    if not _CHORE_BY.fullmatch(a.by):
        raise UsageError("chore done: --by is not human:<login> or a role name; no change", 2)
    if a.by.startswith("human:"):
        refuse_not_person("chore done", a.by, person_logins(con, a, "chore done"))
    con.execute("BEGIN IMMEDIATE")
    refuse_login_in_keys(con, "chore done", a.by)
    cur = con.execute("UPDATE chores SET state = 'done', done_at = ?, done_by = ? WHERE id = ? AND state = 'open'",
                      (a.at, a.by, a.id))
    if cur.rowcount == 0:
        raise UsageError(f"chore done: no open chore with id {plain(a.id)}; no change")
    con.commit()


def cmd_chore_list(con, a):
    """Print each chore (a read command)."""
    rows = con.execute("SELECT * FROM chores ORDER BY opened_at, id").fetchall()
    emit(rows, a.json, ["id", "item", "station", "state", "opened_at", "done_at", "done_by", "words"])


def cmd_ask_list(con, a):
    """Print all asks."""
    rows = con.execute("SELECT * FROM asks ORDER BY opened_at, id").fetchall()
    emit(rows, a.json, ["id", "story", "priority", "opened_at", "closed_at"])


# --- interactions, usage, queue, kv ---

def cmd_interaction_log(con, a):
    """Record one human interaction on a story."""
    con.execute("BEGIN IMMEDIATE")  # T1: the check and the write under 1 write lock
    refuse_retired(con, a, "items", a.story, "--story")
    refuse_private_key(con, "interaction log", "items", a.story, "--story")
    refuse_login_in_keys(con, "interaction log", a.by)
    con.execute("INSERT INTO interactions (story, kind, by_whom, at) VALUES (?, ?, ?, ?)",
                (a.story, a.kind, a.by, a.at))
    con.commit()


def cmd_interaction_list(con, a):
    """Print the interactions of one story with the void row of each (STORY-525). It writes nothing."""
    rows = con.execute(
        "SELECT i.id, i.story, i.kind, i.by_whom, i.at, v.at AS void_at, v.by_whom AS void_by, v.reason AS void_reason "
        "FROM interactions i LEFT JOIN interaction_voids v ON v.interaction = i.id WHERE i.story = ? ORDER BY i.id",
        (a.story,)).fetchall()
    emit(rows, a.json, ["id", "kind", "by_whom", "at", "void_at", "void_by", "void_reason"])


def cmd_interaction_void(con, a):
    """Add 1 void row for 1 interaction (STORY-525). The first row is not changed. The checks run in this order:
    an empty reason (2), a reason over VOID_REASON_MAX characters (2), a reason with a value of private_values (2)
    (PLAN-STORY-623), the caller (2), the row (1), the logger (2), an earlier void (1). The 3 reason checks read no
    row of interactions and run before BEGIN IMMEDIATE, so the git call of private_values never holds the write lock.
    The other checks and the write run under 1 write lock, so 2 voids of the same row cannot both pass the last
    check. A consistency guard, not a security boundary: a call with no known caller is not stopped."""
    reason = a.reason.strip()
    if not reason:
        raise UsageError("interaction void: --reason is empty; no change", 2)
    if len(reason) > VOID_REASON_MAX:
        raise UsageError(f"interaction void: --reason has more than {VOID_REASON_MAX} characters; no change", 2)
    try:
        kinds = private_kinds(private_values(con, a.db_path, git_timeout()), reason)
    except GitTimeout as e:
        raise GitTimeout(f"interaction void: {e}; no change") from None
    except UsageError as e:
        raise UsageError(f"interaction void: {e}; no change", e.code) from None
    if kinds:
        raise UsageError(f"interaction void: --reason holds {', '.join(kinds)} of the snapshot guard; no change", 2)
    names = caller_names(con)
    if names:
        roles = {r["role"] for r in con.execute(
            f"SELECT role FROM sessions WHERE name IN ({','.join('?' * len(names))})", sorted(names))}
        if a.by not in roles:
            raise UsageError("interaction void: --by is not the role of your session; a station voids only its own rows; "
                             "no change", 2)
    con.execute("BEGIN IMMEDIATE")  # T1: the checks and the write under 1 write lock
    row = con.execute("SELECT by_whom FROM interactions WHERE id = ?", (a.id,)).fetchone()
    if row is None:
        raise UsageError(f"interaction void: no interaction has the id {a.id}; no change")
    if a.by != row["by_whom"] and a.by != VOID_AUDITOR:
        raise UsageError(f"interaction void: --by is not the logger of interaction {a.id} and not {VOID_AUDITOR}; "
                         "a station voids only its own rows; no change", 2)
    if con.execute("SELECT 1 FROM interaction_voids WHERE interaction = ?", (a.id,)).fetchone():
        raise UsageError(f"interaction void: interaction {a.id} already has a void row; no change")
    con.execute("INSERT INTO interaction_voids (interaction, by_whom, reason, at) VALUES (?, ?, ?, ?)",
                (a.id, a.by, reason, a.at))
    con.commit()


def cmd_usage_set(con, a):
    """Set the token count of a session on an item."""
    con.execute("INSERT INTO usage (session, item, tokens, at) VALUES (?, ?, ?, ?) "
                "ON CONFLICT(session, item) DO UPDATE SET tokens = excluded.tokens, at = excluded.at",
                (a.session, a.item, a.tokens, a.at))
    con.commit()


# --- usage scan (STORY-445) ---
# The 4 token counts of a call: the column of usage_calls and the key of `message.usage` in a Claude Code log.
USAGE_COUNTS = {"input": "input_tokens", "output": "output_tokens", "cache_read": "cache_read_input_tokens",
                "cache_write": "cache_creation_input_tokens"}
# The model of a line that Claude Code writes itself (no API call), so it has no price.
NO_CALL_MODEL = "<synthetic>"
# The form of a premium value of a log (usage.speed, usage.inference_geo) that the scan keeps (PLAN-STORY-670).
_PREMIUM = re.compile(r"[a-z_]{0,20}")


def premium(value):
    """VALUE when it is a string of the form _PREMIUM (the empty string too), else None."""
    return value if isinstance(value, str) and _PREMIUM.fullmatch(value) else None


def logs_root():
    """The folder of the Claude Code session logs: SOFA_LOGS_DIR (the tests), else <config folder>/projects."""
    if os.environ.get("SOFA_LOGS_DIR"):
        return Path(os.environ["SOFA_LOGS_DIR"])
    return Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "projects"


def session_log_files(root, sid):
    """The log of session SID (<root>/<project>/<sid>.jsonl) and the logs of its subagents
    (<root>/<project>/<sid>/subagents/*.jsonl). SID has the form _UUID, so it holds no glob character."""
    return sorted(root.glob(f"*/{sid}.jsonl")) + sorted(root.glob(f"*/{sid}/subagents/*.jsonl"))


def log_agent(path):
    """The agent id of the subagent log PATH (<sid>/subagents/agent-<id>.jsonl), or None for another log."""
    if path.parent.name == "subagents" and path.name.startswith("agent-") and path.name.endswith(".jsonl"):
        return path.name[len("agent-"):-len(".jsonl")]
    return None


_AGENT_TYPE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,99}")


def agent_type(path, agent):
    """The key agentType of the file agent-<AGENT>.meta.json beside the subagent log PATH (ADR-0039). A missing or
    bad file, or a value of another form, gives the empty string."""
    try:
        meta = json.loads(path.with_name(f"agent-{agent}.meta.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ""
    value = meta.get("agentType") if isinstance(meta, dict) else None
    return value if isinstance(value, str) and _AGENT_TYPE.fullmatch(value) else ""


def log_time(text, default):
    """The time of a log line as YYYY-MM-DDTHH:MM:SSZ, or DEFAULT when the line has no time of that kind."""
    try:
        t = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except (AttributeError, TypeError, ValueError):
        return default
    if t.tzinfo is None:
        return default
    return t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


BACKFILL_SECONDS = 15


def log_start(d, default_at):
    """The subagent start of the log line D as (agent id, at), or None (PLAN-STORY-823, design 1). A start is a line
    whose toolUseResult is an object with a non-empty string agentId, and is not a split-pane teammate."""
    r = d.get("toolUseResult") if isinstance(d, dict) else None
    if not isinstance(r, dict):
        return None
    agent = r.get("agentId")
    if not isinstance(agent, str) or not agent:
        return None
    if r.get("status") == "teammate_spawned" and r.get("is_splitpane") is True:
        return None
    return agent, log_time(d.get("timestamp"), default_at)


def line_call(d, default_at):
    """The call (message id, model, {column: count}, at) of the log line D, or None. A line with no message id or
    usage, or with the model <synthetic>, gives no call."""
    m = d.get("message") if isinstance(d, dict) else None
    usage = m.get("usage") if isinstance(m, dict) else None
    mid, model = (m.get("id"), m.get("model")) if isinstance(m, dict) else (None, None)
    if not isinstance(usage, dict) or not isinstance(mid, str) or not mid or model == NO_CALL_MODEL:
        return None
    counts = usage_counts(usage)
    hour = (usage.get("cache_creation") or {}).get("ephemeral_1h_input_tokens") \
        if isinstance(usage.get("cache_creation"), dict) else None
    counts["cache_write_1h"] = min(hour, counts["cache_write"]) if type(hour) is int and hour >= 0 else 0
    counts["speed"], counts["inference_geo"] = premium(usage.get("speed")), premium(usage.get("inference_geo"))
    return mid, model if isinstance(model, str) else None, counts, log_time(d.get("timestamp"), default_at)


def usage_counts(usage):
    """The 4 token counts of the usage object USAGE; a count that is not a whole number of 0 or more is 0."""
    return {col: (v if type(v) is int and v >= 0 else 0) for col, key in USAGE_COUNTS.items() for v in [usage.get(key)]}


def read_old(path, end, default_at):
    """The subagent starts in the full lines of the log PATH from byte 0 to END (the back-fill of PLAN-STORY-823)."""
    with open(path, "rb") as f:
        data = f.read(end)
    data = data[:data.rfind(b"\n") + 1]
    found = []
    for line in data.splitlines():
        if b'"agentId"' not in line:
            continue
        try:
            d = json.loads(line)
        except ValueError:
            continue
        start = log_start(d, default_at)
        if start:
            found.append(start)
    return found


def read_calls(path, offset, default_at, starts=None):
    """The priced API calls in the log PATH after byte OFFSET, and the offset of the end of its last full line.

    A half-written last line stays for the next scan. A file that is shorter than OFFSET was cut or replaced, so it is
    read again from 0 (the message id keeps each call 1 time). A line that is not JSON, or has no message id or usage,
    is skipped. Return (calls, offset); each call is a call of line_call."""
    with open(path, "rb") as f:
        size = os.fstat(f.fileno()).st_size
        if size < offset:
            offset = 0
        f.seek(offset)
        data = f.read(size - offset)
    end = data.rfind(b"\n") + 1
    calls = []
    for line in data[:end].splitlines():
        try:
            d = json.loads(line)
        except ValueError:
            continue
        start = log_start(d, default_at) if starts is not None else None
        if start:
            starts.append(start)
        call = line_call(d, default_at)
        if call:
            calls.append(call)
    return calls, offset + end


def cmd_usage_scan(con, a):
    """Write the priced API calls of the logs of station --name to usage_calls (STORY-445, Done when 1 and 2).

    --id adds 1 session id of the station first (the Stop hook of the mod gives its own id). The scan reads each log of
    each session id of the station, from the offset of the last scan. A call is 1 row (the message id is the key):
    a log line that repeats a call keeps the largest count of each kind. A new call gets the work order of the
    station: its started work order that was updated last, when the call is not older than that order. Else the call
    has no work order, and counts as the overhead of the line (STORY-520 charges it by role)."""
    if a.id is not None and not _UUID.fullmatch(a.id):
        raise UsageError("usage scan: --id does not have the form of a session id; no change", 2)
    con.execute("BEGIN IMMEDIATE")
    refuse_retired(con, a, "sessions", a.name, "--name")
    if a.id is not None:
        con.execute("INSERT OR IGNORE INTO usage_logs (name, id, at) VALUES (?, ?, ?)", (a.name, a.id, a.at))
    sids = [r[0] for r in con.execute("SELECT id FROM usage_logs WHERE name = ? ORDER BY at, id", (a.name,))]
    con.commit()
    root, found, agents, began = logs_root(), [], set(), time.monotonic()
    # The agent type of each subagent log with no stored type (ADR-0039): the meta file beside the log. A call gets
    # the agent id of the subagent log that holds it; the session log wins, because a fork log repeats calls of its
    # parent, and else the first subagent log that a scan read keeps the call.
    types = {}
    for sid in sids:
        if not _UUID.fullmatch(sid or ""):
            continue
        for path in session_log_files(root, sid):
            agent = log_agent(path)
            if agent is not None:
                agents.add(agent)
                known = con.execute("SELECT agent_type FROM usage_children WHERE agent_id = ?", (agent,)).fetchone()
                if known is None or not known[0]:
                    types[agent] = agent_type(path, agent)
            key = hashlib.sha256(str(path).encode("utf-8", "surrogateescape")).hexdigest()
            row = con.execute("SELECT offset FROM usage_files WHERE file = ?", (key,)).fetchone()
            starts = []
            try:
                calls, end = read_calls(path, row[0] if row else 0, a.at, starts)
            except OSError:
                continue
            found.append((key, calls, end, starts, path))
    marks = ", ".join("?" for _ in STARTED_STATES)
    con.execute("BEGIN IMMEDIATE")
    try:
        order = con.execute(
            f"SELECT id, picked_up_at FROM items WHERE session = ? AND state IN ({marks}) "
            "ORDER BY updated_at DESC, id LIMIT 1", [a.name, *STARTED_STATES]).fetchone()
        if order is not None and _ROADMAP_ID.fullmatch(order["id"]):
            order = None
        # The job of a call is the subject of the last TASK that the station received at the time of the call
        # (STORY-520, Done when 1). A call before the first TASK has no job.
        tasks = con.execute("SELECT at, subject FROM messages WHERE type = 'TASK' AND to_name = ? AND at IS NOT NULL "
                            "ORDER BY at, id", (a.name,)).fetchall()
        task_times = [t["at"] for t in tasks]

        def item_job(at):
            """The work order and the job of a call or a start at AT."""
            item = order["id"] if order is not None and (order["picked_up_at"] or "") <= at else None
            last = bisect.bisect_right(task_times, at)
            return item, tasks[last - 1]["subject"] if last else None

        new = 0
        for key, calls, end, starts, path in found:
            write_starts(con, a.name, starts, agents, item_job, types)
            agent = log_agent(path)
            for mid, model, counts, at in calls:
                item, job = item_job(at)
                new += con.execute("SELECT 1 FROM usage_calls WHERE message_id = ?", (mid,)).fetchone() is None
                con.execute("""
                    INSERT INTO usage_calls (message_id, session, item, model, input, output, cache_read, cache_write, at,
                                             job, cache_write_1h, speed, inference_geo, agent_id)
                    VALUES (:mid, :session, :item, :model, :input, :output, :cache_read, :cache_write, :at, :job,
                            :cache_write_1h, :speed, :inference_geo, :agent)
                    ON CONFLICT(message_id) DO UPDATE SET
                        input = MAX(usage_calls.input, excluded.input),
                        output = MAX(usage_calls.output, excluded.output),
                        cache_read = MAX(usage_calls.cache_read, excluded.cache_read),
                        cache_write = MAX(usage_calls.cache_write, excluded.cache_write),
                        cache_write_1h = MAX(COALESCE(usage_calls.cache_write_1h, 0), excluded.cache_write_1h),
                        speed = COALESCE(excluded.speed, usage_calls.speed),
                        inference_geo = COALESCE(excluded.inference_geo, usage_calls.inference_geo),
                        agent_id = CASE WHEN excluded.agent_id IS NULL THEN NULL ELSE usage_calls.agent_id END
                """, dict(mid=mid, session=a.name, item=item, model=model, at=at, job=job, agent=agent, **counts))
            con.execute("INSERT INTO usage_files (file, offset, children) VALUES (?, ?, 1) "
                        "ON CONFLICT(file) DO UPDATE SET offset = MAX(usage_files.offset, excluded.offset)", (key, end))
        con.executemany("UPDATE usage_children SET found = 1 WHERE agent_id = ? AND found = 0",
                        [(agent,) for agent in sorted(agents)])
        # A start that a scan wrote before its meta file was there gets the type now (an empty type is no type).
        con.executemany("UPDATE usage_children SET agent_type = ? WHERE agent_id = ? AND COALESCE(agent_type, '') = ''",
                        [(types[agent], agent) for agent in sorted(types)])
        # PLAN-STORY-1096: the time of this scan, in the last transaction, after the calls; `walk` shows it.
        con.execute("INSERT INTO kv (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                    (f"usage.scanned.{a.name}", a.at))
        con.commit()
    except BaseException:
        con.rollback()
        raise
    print(f"usage scan: {new} new calls from {len(found)} logs")
    # The back-fill (PLAN-STORY-823, design 3): the starts in the part of a log that a scan read before usage_children
    # was there.
    limit = backfill_seconds()
    waiting, done = 0, 0
    for key, _, _, _, path in found:
        row = con.execute("SELECT offset, children FROM usage_files WHERE file = ?", (key,)).fetchone()
        if row is None or row["children"] is not None or not row["offset"]:
            continue
        if done and time.monotonic() - began >= limit:
            waiting += 1
            continue
        try:
            starts = read_old(path, row["offset"], a.at)
        except OSError:
            waiting += 1
            continue
        con.execute("BEGIN IMMEDIATE")
        try:
            write_starts(con, a.name, starts, agents, item_job, types)
            con.execute("UPDATE usage_files SET children = 1 WHERE file = ?", (key,))
            con.commit()
        except BaseException:
            con.rollback()
            raise
        done += 1
    if waiting:
        print(f"usage scan: {waiting} logs wait for the back-fill")


def backfill_seconds():
    """The time limit of the back-fill: SOFA_BACKFILL_SECONDS (a whole number, 0 or more), else BACKFILL_SECONDS."""
    text = os.environ.get("SOFA_BACKFILL_SECONDS", "")
    return int(text) if text.isdigit() else BACKFILL_SECONDS


def write_starts(con, name, starts, agents, item_job, types):
    """Write the subagent starts STARTS of station NAME to usage_children (design 2): 1 row for each agent id, with
    the item and the job of a call at that time, found 1 when the scan listed its log (the set AGENTS), and the agent
    type of its meta file (TYPES; no type when the scan did not list its log)."""
    for agent, at in starts:
        item, job = item_job(at)
        con.execute("INSERT OR IGNORE INTO usage_children (agent_id, session, item, job, at, found, agent_type) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (agent, name, item, job, at, 1 if agent in agents else 0, types.get(agent)))


def cmd_queue_set(con, a):
    """Replace the queue with the given items, in order."""
    con.execute("BEGIN IMMEDIATE")  # T1: the check and the write under 1 write lock
    for item in a.items:
        refuse_retired(con, a, "items", item, "ITEM")
        refuse_private_key(con, "queue set", "items", item, "ITEM")
    with con:
        con.execute("DELETE FROM queue")
        con.executemany("INSERT INTO queue (position, item) VALUES (?, ?)",
                        list(enumerate(a.items, start=1)))


def cmd_queue_list(con, a):
    """Print the queue, one item per line."""
    for row in con.execute("SELECT item FROM queue ORDER BY position"):
        print(row["item"])


SWITCH_KEYS = ("lifecycle.cancel", "lifecycle.executor")  # a person writes `on` (D-12062, D-12103, PLAN-STORY-1153)
STANDING_PREFIX = "lifecycle.standing."  # `lifecycle.standing.<role>`: 1 full command on each line (PLAN-STORY-1156)


def cmd_kv_set(con, a):
    """Set one key. A key that starts with `decision.` is written only by sofa-state (the store id), and a key that starts
    with `rows.retired.` only by `item remove`, `item rename`, `session remove` and `session rename`. A team session
    does not write a key that starts with `floor.viewer.` (PLAN-STORY-779 decision 15): a person of the human team
    writes it at the factory machine. Of the team sessions, only the orchestrator writes a key that starts with
    `STANDING_PREFIX` (D-12106). A team session writes only the value `off` to a key of `SWITCH_KEYS`. A value of the key `line.label` must be in the label form `_LABEL`
    (PLAN-STORY-732): an other value exits 2 and writes nothing. This is a consistency guard, not a security
    boundary."""
    if a.key.startswith("decision."):
        raise UsageError("a key that starts with decision. is written only by sofa-state "
                         "(the store id, and the floor: use decision floor --set); do not set it by hand", code=2)
    if a.key in (PREP_KEY, PREP_LAST_KEY):
        # building-blocks-43: the record of the next PR is written only under the merge lease, by `prep name`.
        raise UsageError(f"the key {a.key} is written only by sofa-state prep name, under the merge lease; do not "
                         "set it by hand", code=2)
    if a.key.startswith("rows.retired."):
        raise UsageError("a key that starts with rows.retired. is written only by sofa-state item remove, item "
                         "rename, session remove and session rename (the keys that the operator took out); do not "
                         "set it by hand", code=2)
    if a.key.startswith("floor.viewer.") and caller_names(con):
        raise UsageError("a team session does not write a floor.viewer. key; a person of the human team writes it at "
                         "the factory machine, in their own terminal", code=2)
    if a.key in SWITCH_KEYS and a.value != "off" and caller_names(con):
        raise UsageError(f"a team session can write only off to {a.key}; a person writes on at the factory machine, in "
                         "their own terminal; nothing written", code=2)
    if a.key.startswith(STANDING_PREFIX):
        # D-12106: decision-judge approves each program, and only the orchestrator writes it.
        names = caller_names(con)
        if names and not any(r["name"] in names for r in con.execute(
                "SELECT name FROM sessions WHERE role = 'orchestrator'")):
            raise UsageError("only the orchestrator writes a lifecycle.standing. key, after decision-judge approved "
                             "the program; nothing written", code=2)
    if a.key == "line.label" and not _LABEL.fullmatch(a.value):
        # The line gives the form and never the value, because the value can hold the text of a person.
        raise UsageError("the value of line.label is not in the form [a-z0-9][a-z0-9-]{0,31}: 1 to 32 lower case "
                         "letters, digits and -, and the first is a letter or a digit; nothing written", code=2)
    con.execute("INSERT INTO kv (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value", (a.key, a.value))
    con.commit()


# `kv list --prefix` refuses these prefixes: the keys hold the store id and the floor, the digests of the rows that the
# operator took out, and the values of the machine. A reader that lists keys must not see them. An empty prefix would
# list each key, so it is refused too.
KV_LIST_REFUSED = ("decision.", "rows.retired.", "machine.", "chat.entra.", "chat.teams.")


# N of `backup check`: data that waited this many seconds with no good push makes 1 user step. It is the
# `PART_PUSH_AGE` of 1800 seconds of D-11268 and the "about 30 min" of D-9662 (D-11422, PLAN-STORY-1012).
BACKUP_STEP_AGE = 1800


def _backup_time(text):
    """The datetime of an ISO-8601 time (with Z or an offset), or None for each other value."""
    if not isinstance(text, str) or not text:
        return None
    try:
        return parse_iso(norm_iso(text))
    except ValueError:
        return None


def cmd_backup_check(con, a):
    """Read the `describe --json` output of Plan and the key backup.check, write the key, and print 1 word: none,
    auto-off or step (PLAN-STORY-1012, D-11421 to D-11423). A step comes only when data waited BACKUP_STEP_AGE seconds
    with no good push: the wait starts at the later of last_push_at and the first check that saw pending. The key
    holds no path, no address and no error text."""
    try:
        text = sys.stdin.read() if a.describe == "-" else open(a.describe, encoding="utf-8").read()
        data = json.loads(text)
    except (OSError, ValueError) as e:
        raise UsageError(f"backup check: the describe file does not parse ({type(e).__name__})", code=2)
    backup = data.get("backup") if isinstance(data, dict) else None
    if not isinstance(backup, dict):
        raise UsageError("backup check: the describe file has no backup object", code=2)
    now = parse_iso(a.at)
    now_text = a.at
    con.execute("BEGIN IMMEDIATE")
    row = con.execute("SELECT value FROM kv WHERE key = 'backup.check'").fetchone()
    key = row["value"] if row else ""
    word, new = "none", key
    if backup.get("auto") is False:
        word = "none" if key == "auto-off" else "auto-off"
        new = "auto-off"
    elif backup.get("pending") is not True:
        new = ""
    else:
        last = _backup_time(backup.get("last_push_at"))
        head, _, tail = key.partition(" ")
        since = _backup_time(tail) if tail else None
        if head == "reported" and since is not None:
            if last is not None and last > since:
                new = f"pending {now_text}"
        elif head == "pending" and since is not None:
            start = max(since, last) if last is not None else since
            # A last_push_at in the future (a wrong clock) makes now - start negative, so it makes no step.
            if (now - start).total_seconds() >= BACKUP_STEP_AGE:
                word, new = "step", f"reported {now_text}"
        else:
            new = f"reported {now_text}" if key == "reported" else f"pending {now_text}"
    if new != key:
        con.execute("INSERT INTO kv (key, value) VALUES ('backup.check', ?) "
                    "ON CONFLICT(key) DO UPDATE SET value = excluded.value", (new,))
    con.commit()
    print(word)


def cmd_kv_list(con, a):
    """Print `<key>\t<value>` for each key that starts with --prefix, in key order. Read only."""
    prefix = a.prefix
    if not prefix:
        raise UsageError("kv list needs a prefix that is not empty", code=2)
    if any(prefix.startswith(r) or r.startswith(prefix) for r in KV_LIST_REFUSED):
        raise UsageError("kv list does not read keys that start with decision., rows.retired., machine., chat.entra. or "
                         "chat.teams.", code=2)
    # substr compares the text as it is: LIKE would treat % and _ in the prefix as a pattern, and is not case exact.
    rows = con.execute("SELECT key, value FROM kv WHERE substr(key, 1, ?) = ? ORDER BY key", (len(prefix), prefix))
    for row in rows:
        print(f"{row['key']}\t{row['value']}")


def cmd_kv_get(con, a):
    """Print one value. Exit 1 when the key is not there."""
    row = con.execute("SELECT value FROM kv WHERE key = ?", (a.key,)).fetchone()
    if row is None:
        raise UsageError(f"no key {a.key}")
    print(row["value"])


# --- the PRs that wait for a review role (PLAN-STORY-1078, PLAN-STORY-1079, conventions-26) ---
# 1 row of review_waits: PR `pr` waits for the role `role`, and the session `session` has its TASK. A PR waits from the
# TASK of the orchestrator to the REVIEW of the role, so the PR that a session checks now waits too. The primary key
# (pr, role) gives 1 session for each PR and role at 1 time. The guard of `review open` is a consistency check of the
# store, not a permission boundary (ADR-0033).
REVIEW_WAIT_ROLES = ("code-quality", "verifier")


def review_pr(a):
    """The PR number of --pr: 1 to 9 ASCII digits, and not 0 (exit 2 else)."""
    if not _PR.fullmatch(a.pr or "") or int(a.pr) == 0:
        raise UsageError(f"review {a.sub}: --pr is not a PR number; no change", 2)
    return int(a.pr)


def review_role(a):
    if a.role not in REVIEW_WAIT_ROLES:
        raise UsageError(f"review {a.sub}: --role is not 1 of: {', '.join(REVIEW_WAIT_ROLES)}; no change", 2)
    return a.role


def cmd_review_open(con, a):
    """`review open --pr N --role R --session S`: PR N waits for the role R, and the session S has its TASK. No row:
    write it and print `opened`. A row of S: change nothing and print `open` (a second round of the PR). A row of
    another session: change nothing and exit 3 with the name of that session, so 2 sessions never have 1 PR."""
    pr, role = review_pr(a), review_role(a)
    if not _NAME.fullmatch(a.session or ""):
        raise UsageError("review open: --session does not have the form of a session name; no change", 2)
    con.execute("BEGIN IMMEDIATE")  # the check and the write under 1 write lock
    try:
        row = con.execute("SELECT session FROM review_waits WHERE pr = ? AND role = ?", (pr, role)).fetchone()
        if row is None:
            con.execute("INSERT INTO review_waits (pr, role, session, since) VALUES (?, ?, ?, ?)",
                        (pr, role, a.session, a.at))
        con.commit()
    except BaseException:
        con.rollback()
        raise
    if row is not None and row["session"] != a.session:
        raise UsageError(f"review open: PR {pr} is with {plain(row['session'] or 'no session')}; no change", 3)
    print("opened" if row is None else "open")


def cmd_review_close(con, a):
    """`review close --pr N [--role R] [--session S]`: delete the row of the PR and the role, or each row of the PR
    with no --role. With --session, delete only a row that names the session S: a late REVIEW of a session that lost
    the PR then deletes no row of the session that has it now. It prints the count of the deleted rows. No row is not
    an error."""
    pr = review_pr(a)
    where, args = "pr = ?", [pr]
    if a.role is not None:
        where, args = where + " AND role = ?", args + [review_role(a)]
    if a.session is not None:
        if not _NAME.fullmatch(a.session):
            raise UsageError("review close: --session does not have the form of a session name; no change", 2)
        where, args = where + " AND session = ?", args + [a.session]
    con.execute("BEGIN IMMEDIATE")
    try:
        count = con.execute(f"DELETE FROM review_waits WHERE {where}", args).rowcount
        con.commit()
    except BaseException:
        con.rollback()
        raise
    print(count)


def review_verdict(count, limit):
    """The verdict on session 2 of a role (conventions-26): `start` when more PRs wait than the limit, `stop` when no
    PR waits, else `keep`. A count that is equal to the limit is `keep`. This is the only place that compares the
    limit (conventions-14)."""
    if count > limit:
        return "start"
    return "stop" if count == 0 else "keep"


def cmd_review_status(con, a):
    """`review status [--config FILE] [--json]`: for each role of REVIEW_WAIT_ROLES, the count of the PRs that wait
    and the verdict on its session 2. The floor configuration is read first: when it cannot be read, the command exits
    1 with the message of the reader and prints no verdict."""
    path, name = floor_config_path(a)
    limit = read_floor_config(path, name)["health"].get("review_wait_limit", REVIEW_WAIT_LIMIT_DEFAULT)
    roles = {}
    for role in REVIEW_WAIT_ROLES:
        prs = [dict(r) for r in con.execute("SELECT pr, session, since FROM review_waits WHERE role = ? "
                                            "ORDER BY since, pr", (role,))]
        roles[role] = {"waiting": len(prs), "second": review_verdict(len(prs), limit), "prs": prs}
    if a.json:
        print(dump({"limit": limit, "roles": roles}))
        return
    for role, r in roles.items():
        print(f"{role} waiting {r['waiting']} limit {limit} second {r['second']}")


# --- open work (STORY-490) ---

_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


def _cols(con, table):
    """The column names of a table (a read-only store of an earlier version can miss a column)."""
    return {r[1] for r in con.execute(f"PRAGMA table_info({table})")}


def _kv_prefix(con, prefix):
    """Each (key, value) whose key starts with prefix, in key order."""
    return con.execute("SELECT key, value FROM kv WHERE substr(key, 1, ?) = ? ORDER BY key",
                       (len(prefix), prefix)).fetchall()


def _kv_one(con, key):
    row = con.execute("SELECT value FROM kv WHERE key = ?", (key,)).fetchone()
    return None if row is None else row["value"]


def _json_or_text(value):
    if value is None:
        return None
    try:
        return json.loads(value)
    except ValueError:
        return value


def cmd_open_work(con, a):
    """Print the open work of 1 session, from the role of its sessions row (STORY-490 decisions 2 and 3). A fresh
    session runs it 1 time at start. Read only: it opens no write transaction."""
    row = None if con is None else con.execute("SELECT role FROM sessions WHERE name = ?", (a.name,)).fetchone()
    if row is None:
        raise UsageError(f"no session {a.name}")
    role = row["role"]
    lo = "left_over_at" if "left_over_at" in _cols(con, "items") else "NULL AS left_over_at"
    items = [dict(r) for r in con.execute(
        f"SELECT id, state, waits_for, {lo} FROM items WHERE session = ? AND (state IS NULL OR state NOT IN "
        f"({', '.join('?' for _ in CLOSED_STATES)})) ORDER BY id", (a.name, *CLOSED_STATES))]
    out = {"name": a.name, "role": role, "items": items}
    if role == "hitl":
        threads = {v: k[len("hitl.thread."):] for k, v in _kv_prefix(con, "hitl.thread.")}
        options = _kv_prefix(con, "hitl.option.")
        chan = "channel" if "channel" in _cols(con, "asks") else "NULL AS channel"
        cards = []
        for r in con.execute(f"SELECT id, {chan} FROM asks WHERE closed_at IS NULL ORDER BY opened_at, id"):
            ts = threads.get(r["id"])
            cards.append({
                "id": r["id"], "channel": r["channel"], "thread": ts,
                "options": con.execute("SELECT COUNT(*) FROM ask_options WHERE ask = ?", (r["id"],)).fetchone()[0],
                "options_posted": sum(1 for _, v in options if (v or "").startswith(r["id"] + ":")),
                "last_read": None if ts is None else _kv_one(con, f"hitl.{ts}"),
                "interjected": None if ts is None else _kv_one(con, f"hitl.interject.{ts}")})
        out["cards"] = cards
        # The route keys of the chat contract (ADR-0055), and the keys of a version before it.
        routes = [v or "" for prefix in ("slack.route.", "chat.route.") for _, v in _kv_prefix(con, prefix)]

        def last(kind, extra=()):
            dates = [v[len(kind):] for v in routes if v.startswith(kind) and _DATE.fullmatch(v[len(kind):])]
            dates += [v for v in extra if v and _DATE.fullmatch(v)]
            return max(dates) if dates else None
        out["digest_last"] = last("hitl:digest:", [v for _, v in _kv_prefix(con, "hitl.digest.")])
        out["followup_last"] = last("hitl:followup:")
    elif role == "requests":
        pre = "requests.request-"
        out["requests"] = [{"id": i["id"], "request": i["id"][len(pre):], "waits_for": i["waits_for"]}
                           for i in items if i["id"].startswith(pre)]
        out["people_last"] = _kv_one(con, "requests.people.last")
    elif role == "monitoring":
        watches = []
        for i in items:
            if not i["id"].endswith("-release"):
                continue
            feature = i["id"][:-len("-release")]
            watches.append({"id": i["id"], "feature": feature,
                            "watch": _json_or_text(_kv_one(con, f"monitoring.watch.{feature}")),
                            "asked": _kv_one(con, f"monitoring.ask.{feature}")})
        out["watches"] = watches
        out["sent"] = {k[len("monitoring.sent."):]: _json_or_text(v) for k, v in _kv_prefix(con, "monitoring.sent.")}
    if a.json:
        print(json.dumps(out))
        return
    for key, value in out.items():
        print(f"{key}: {value if isinstance(value, str) or value is None else json.dumps(value)}")


# --- metrics, report, prune ---

def story_metrics(con, story):
    """Compute the metrics of one story (STORY-502, row 21; STORY-530). The work orders of a story are the item rows
    whose id starts with the story id and a dash (STORY-1-build is of STORY-1; STORY-10-build is not). `picked_up_at`
    is the earliest `picked_up_at` of the work orders; when no work order has one, the one of the roadmap row.
    For a released story, only the work orders that start at or before `released_at` count, and `picked_up_at` is
    null when each start is after it. `cycle_hours` is null when `picked_up_at` is null or after `released_at`, so
    it is never negative. `released_at` is the one of the roadmap row. `trips` counts the trips of the story and of
    its work orders."""
    one = lambda sql, *args: con.execute(sql, args).fetchone()[0]
    closed_asks = one("SELECT COUNT(*) FROM asks WHERE story = ? AND closed_at IS NOT NULL", story)
    ask_inter = one("SELECT COUNT(*) FROM interactions WHERE story = ? AND kind = 'ask'" + NOT_VOIDED, story)
    item = con.execute("SELECT picked_up_at, released_at FROM items WHERE id = ?", (story,)).fetchone()
    prefix = story + "-"
    starts = [row[0] for row in con.execute(
        "SELECT picked_up_at FROM items WHERE substr(id, 1, length(?)) = ? AND picked_up_at IS NOT NULL",
        (prefix, prefix))]
    released = item["released_at"] if item else None
    row_picked = item["picked_up_at"] if item else None
    if not starts:
        picked = row_picked
    elif released:
        before = [s for s in starts if parse_iso(s) <= parse_iso(released)]
        picked = min(before, key=parse_iso) if before else None
    else:
        picked = min(starts, key=parse_iso)
    cycle = None
    if picked and released and parse_iso(picked) <= parse_iso(released):
        hours = (parse_iso(released) - parse_iso(picked)).total_seconds() / 3600
        cycle = round(hours, 1)
    return {
        "story": story,
        "hitl_questions": closed_asks + ask_inter,
        "autonomous_decisions": one(f"SELECT COUNT(*) FROM {decisions_shown(con)} WHERE story = ? "
                                    "AND decided_by != 'hitl' AND vetoed_at IS NULL", story),
        "review_defects": one("SELECT COUNT(*) FROM interactions WHERE story = ? AND kind = 'defect'" + NOT_VOIDED, story)
                          + pr_rows(con, "interactions", "kind = 'defect'" + NOT_VOIDED, build_prs(con, story)),
        "trips": one("SELECT COUNT(*) FROM trips WHERE item = ? OR substr(item, 1, length(?)) = ?",
                     story, prefix, prefix),
        "picked_up_at": picked,
        "released_at": released,
        "cycle_hours": cycle,
    }


# The build sides of a story (`metrics --story <id> --sides`). A side is 1 way to build the story: `developer` (the work
# orders `<story>-dev` and `<story>-dev-<n>`) or `line` (`<story>-build` and `<story>-build-<n>`), with the work orders
# `PR-<n>-<word>` of each PR that a build work order of the side names.
_SIDE_ORDER = re.compile(r"-(dev|build)(?:-[0-9]+)?")
_SIDE_MODES = {"dev": "developer", "build": "line"}
_DEV_ORDER = re.compile(r".+-dev(?:-[0-9]+)?")
# The first word after `PR-<n>-` of a work order that is a part of the build: the 4 checks and the merge. Each other
# word (scenarios, post, a follow-up) is work after the build, and its cost is not a cost of the build. The match is a
# prefix match, so `reviewer` is `review`. Rule 6 of the station skill gives the same words (D-10801, D-10802); a test
# ties the 2 lists. `domain-review` and `cq-review` stay `after` (D-10803).
_REVIEW_WORDS = ("review", "verify", "verifier", "quality", "code-quality", "security", "merge")
_AUDIT_VALUE = re.compile(r"([0-9]{1,6}) ([0-9]{1,6})")
# An audit work order of the developer trial: `PR-<n>-audit`, `PR-<n>-audit-<role>`, or with 2 PR numbers
# (`PR-<line>-<developer>-audit-<role>`). An audit reads the PRs of both sides, so its cost is a cost of the pair
# and of no side. A work order with another word after `audit` (a follow-up) is work after the build.
_AUDIT_ORDER = re.compile(r"PR-([0-9]{1,9})(?:-([0-9]{1,9}))?-audit(?:-(?:reviewer|verifier))?")
# The value of the key `trial.pair.<story>`: the start commit, then nothing (a pair that counts, and the story is its
# lead), `with <lead story>` (a second story of the same spec and the same PRs: the sides are those of the lead), or
# `void <reason>` (a pair that does not count).
_PAIR_VALUE = re.compile(r"([0-9a-f]{7,40})(?: +(with|void) +(\S.*))?")
SIDE_PHASES = ["build", "review", "after"]
_TOKEN_KINDS = ["input", "cache_write", "cache_read", "output"]
# The states in which a station works on a work order. A call of a station in such a span of 1 of its work orders is
# a call of that work order.
ACTIVE_STATES = ("in progress", "fix round")
HELD_STATES = ("blocked", "waiting")
# A turn starts before its `item set` and ends after it, so a call this near a span, and in no other span, is of it.
SPAN_SLACK_SECONDS = 120


def pair_of(con, story):
    """The pair record of STORY from the key `trial.pair.<story>`: {commit, state, lead, reason}, or None with no key
    or a value of another form. `state` is `counts`, `group` (the sides are those of `lead`) or `void`."""
    row = con.execute("SELECT value FROM kv WHERE key = ?", (f"trial.pair.{story}",)).fetchone()
    m = _PAIR_VALUE.fullmatch((row["value"] or "").strip()) if row else None
    if not m:
        return None
    word, rest = m.group(2), (m.group(3) or "").strip()
    return {"commit": m.group(1), "state": {"with": "group", "void": "void"}.get(word, "counts"),
            "lead": rest if word == "with" else None, "reason": rest if word == "void" else None}


def side_orders(con, story):
    """The work orders of each side of STORY: {mode: [(item row, phase)]}. A cancelled build work order stays in its
    side, because its calls were a cost of that side. An audit work order is of no side (audit_orders)."""
    prefix = story + "-"
    sides = {}
    for row in con.execute("SELECT * FROM items WHERE substr(id, 1, length(?)) = ? ORDER BY id", (prefix, prefix)):
        m = _SIDE_ORDER.fullmatch(row["id"][len(story):])
        if m:
            sides.setdefault(_SIDE_MODES[m.group(1)], []).append((row, "build"))
    for orders in sides.values():
        for pr in sorted({row["pr"] for row, _ in orders if row["pr"]}):
            head = f"PR-{pr}-"
            for row in con.execute("SELECT * FROM items WHERE substr(id, 1, length(?)) = ? ORDER BY id", (head, head)):
                if _AUDIT_ORDER.fullmatch(row["id"]):
                    continue
                word = row["id"][len(head):]
                orders.append((row, "review" if word.startswith(_REVIEW_WORDS) else "after"))
    return sides


def build_prs(con, story):
    """The build PRs of STORY: the `pr` values of its build work orders (PLAN-STORY-772, D-10750)."""
    return sorted({row["pr"] for orders in side_orders(con, story).values() for row, phase in orders
                   if phase == "build" and row["pr"]})


def pr_rows(con, table, where, prs):
    """The count of the rows of TABLE that match WHERE and whose `story` is exactly `PR-<n>` for a PR of PRS. The roles
    file rows under the PR too (D-10749, D-10750). The match is exact, so `PR-41` never matches `PR-410`."""
    if not prs:
        return 0
    names = [f"PR-{pr}" for pr in prs]
    return con.execute(f"SELECT COUNT(*) FROM {table} WHERE story IN ({', '.join('?' for _ in names)}) AND " + where,
                       names).fetchone()[0]


def close_times(con, ids):
    """The close time of each work order of IDS: the `at` of its last `item_history` row that goes to a state of
    CLOSED_STATES from a state that is not closed, or from no state (D-10746). A change from 1 closed state to another
    is no close. A work order with no such row is not in the result."""
    out = {}
    if not ids:
        return out
    marks = ", ".join("?" for _ in ids)
    for row in con.execute(f"SELECT item, old_state, new_state, at FROM item_history WHERE item IN ({marks})", ids):
        if row["new_state"] in CLOSED_STATES and row["old_state"] not in CLOSED_STATES and row["at"]:
            if row["at"] > out.get(row["item"], ""):
                out[row["item"]] = row["at"]
    return out


def audit_orders(con, prs):
    """The audit work orders that name a PR of PRS, in id order."""
    out = []
    for row in con.execute("SELECT * FROM items WHERE substr(id, 1, 3) = 'PR-' ORDER BY id"):
        m = _AUDIT_ORDER.fullmatch(row["id"])
        if m and {m.group(1), m.group(2)} & set(prs):
            out.append(row)
    return out


def session_spans(con):
    """The active spans of each station: {session: [(start, end, item id)]}, from `item_history`. A span starts when a
    work order goes to a state of ACTIVE_STATES and ends at its next change to another state (`end` is None while it
    is active). The span of a developer work order (`<story>-dev`) ends only at its close. The station is the holder of the work order now. A roadmap row is no work order and has no span."""
    spans, start = {}, {}
    for row in con.execute("SELECT h.item, h.new_state, h.at, i.session FROM item_history h JOIN items i ON i.id = h.item "
                           "WHERE i.session IS NOT NULL AND i.session != '' ORDER BY h.item, h.at, h.id"):
        if _ROADMAP_ID.fullmatch(row["item"]):
            continue
        key = (row["session"], row["item"])
        # A developer session works on 1 work order only and runs its own checks while that work order is in
        # review or blocked, so its span runs from the first active state to the close.
        whole = bool(_DEV_ORDER.fullmatch(row["item"]))
        if row["new_state"] in ACTIVE_STATES:
            start.setdefault(key, row["at"])
        elif key in start and whole and row["new_state"] not in CLOSED_STATES:
            continue
        elif key in start:
            spans.setdefault(row["session"], []).append((start.pop(key), row["at"], row["item"]))
    for (session, item), at in start.items():
        spans.setdefault(session, []).append((at, None, item))
    return spans


def call_order(call, spans):
    """The work order of CALL from the active spans of its station: (item id or None, ambiguous). A call in exactly 1
    span is of that work order. A call in 2 or more spans is of the one that its item names, else of the one whose PR
    its job names, else of the one that started last, and it is ambiguous unless its item decided. A call in no span
    and at most SPAN_SLACK_SECONDS from a span is of the nearest one. The item and the job of a call alone do not
    decide, because the usage scan writes them at the end of a turn and a station keeps its job until its next TASK:
    they are true for the last work order of the turn, not for each call."""
    at = parse_iso(call["at"])
    if at is None:
        return None, False
    inside, near = [], []
    for start, end, item in spans.get(call["session"], []):
        lo, hi = parse_iso(start), parse_iso(end) if end else None
        if lo is None:
            continue
        if lo <= at and (hi is None or at <= hi):
            inside.append((start, item))
        else:
            gap = (lo - at).total_seconds() if at < lo else (at - hi).total_seconds()
            if gap <= SPAN_SLACK_SECONDS:
                near.append((gap, item))
    if len(inside) == 1:
        return inside[0][1], False
    if inside:
        items = [item for _, item in inside]
        if call["item"] in items:
            return call["item"], False
        named = set(_JOB_PR.findall(call["job"] or ""))
        by_job = [item for item in items if set(re.findall(r"[0-9]+", item)) & named]
        if len(by_job) == 1:
            return by_job[0], True
        return max(inside)[1], True
    if near:
        return min(near)[1], False
    return None, False


def job_phase(job, story, mode, prs):
    """The phase of a call with no item whose job is JOB, for the side MODE of STORY with the PRs PRS, or None when
    the job is not of that side. The job of a call is the subject of the last TASK of its station at the time of the
    call (STORY-520). A job that starts with a build work order of the side is `build`. A job that names exactly 1 PR,
    a PR of the side, is `build` when it names a fix, `review` when the word after the PR number is a review word or
    `recheck`, and `after` for each other word. A job that names 2 PRs, or an audit, is of no side. The PRs of a job
    are those of job_prs, so a number joined to a PR number (`PR-41-42-merge`, `PR-41-and-42-merge`) is a PR too."""
    if not job:
        return None
    m = _SIDE_ORDER.match(job[len(story):]) if job.startswith(story + "-") else None
    if m:
        return "build" if _SIDE_MODES[m.group(1)] == mode else None
    named = job_prs(job)
    if len(named) != 1 or not named & set(prs):
        return None
    if _FIX.search(job):
        return "build"
    word = re.sub(r"^.*?[0-9]+[ -]*", "", job, count=1)
    if word.startswith("audit"):
        return None
    return "review" if word.startswith(_REVIEW_WORDS + ("recheck",)) else "after"


def held_hours(con, rows, end):
    """The hours that the work orders ROWS were in a state of HELD_STATES (blocked or waiting) before END: the time
    that the side waited for another station or for a person. None while END is None."""
    limit = parse_iso(end) if end else None
    if limit is None:
        return None
    total = 0.0
    for row in rows:
        since = None
        for step in con.execute("SELECT new_state, at FROM item_history WHERE item = ? ORDER BY at, id", (row["id"],)):
            at = parse_iso(step["at"])
            if at is None:
                continue
            if since is not None:
                total += max(0.0, (min(at, limit) - since).total_seconds())
                since = None
            if step["new_state"] in HELD_STATES and at < limit:
                since = at
        if since is not None:
            total += (limit - since).total_seconds()
    return round(total / 3600, 2)


def _sum_calls(calls, models, us_factor=None):
    """The totals of CALLS at the list prices MODELS: (calls, usd, unpriced calls). A call that call_usd cannot price
    (PLAN-STORY-670: a fast call of a model with no fast_factor, an unknown speed or inference_geo) is unpriced."""
    usd, unpriced = 0.0, 0
    for call in calls:
        price = model_price(models, call["model"])
        cost = call_usd(call, price, us_factor or US_INFERENCE_DEFAULT) if price is not None else None
        if cost is None:
            unpriced += 1
        else:
            usd += cost
    return len(calls), round(usd, 4), unpriced


def story_sides(con, story, models, us_factor=None):
    """The measures of each build side of STORY at the list prices MODELS, and of the audits of its PRs: (sides,
    audit). A side has the work orders, the PRs, the time, the trips, the defects, the audit results, and the calls,
    the tokens and the cost of each phase. `hours` runs to the last close of a build or review work order,
    `hours_to_approval` to the pick-up of the first merge work order (to the end, for a side with none), and
    `held_hours` is the part of that time in which a build work order was blocked or waiting. `usd` and `tokens` are
    the phases `build` and `review`; the phase `after` (scenarios, post) is given apart.

    Each call goes to at most 1 work order. The active spans of its station decide first (call_order). A call in no
    span goes by its item, and a call with no item by its job (job_phase): `inferred_calls` counts the calls that the
    job gave to the side, and `calls_after_end` such calls after the end of the side, which no side gets.
    `ambiguous_calls` counts the calls in 2 or more spans of 1 station. A side has `coverage: incomplete` when a call
    has a model with no price (never 0 USD), or when a work order of the side was active and has no call
    (`orders_without_calls`): then the store did not record that work, and the cost is too low."""
    sides = side_orders(con, story)
    all_prs = sorted({row["pr"] for orders in sides.values() for row, phase in orders if phase == "build" and row["pr"]})
    audits = audit_orders(con, all_prs)
    spans = session_spans(con)
    spanned = {item for rows in spans.values() for _, _, item in rows}
    out, audit_calls = [], {row["id"]: [] for row in audits}
    starts = [row["picked_up_at"] for orders in sides.values() for row, phase in orders
              if phase != "after" and row["picked_up_at"]]
    floor = None
    if starts:
        floor = (parse_iso(min(starts)) - timedelta(seconds=SPAN_SLACK_SECONDS)).strftime("%Y-%m-%dT%H:%M:%SZ")
    calls = con.execute("SELECT * FROM usage_calls WHERE at >= ? ORDER BY at, message_id", (floor,)).fetchall() if floor else []
    # The subagent starts with no log (PLAN-STORY-823): each goes to a work order by the rule of a call.
    children = con.execute("SELECT * FROM usage_children WHERE found = 0 AND at >= ? ORDER BY at, agent_id",
                           (floor,)).fetchall() if floor else []
    child_order = {row["agent_id"]: call_order(row, spans)[0] or row["item"] for row in children}
    audit_missing = sum(1 for order in child_order.values() if order in audit_calls)
    resolved = {}
    for call in calls:
        resolved[call["message_id"]] = call_order(call, spans)
        order = resolved[call["message_id"]][0] or call["item"]
        if order in audit_calls:
            audit_calls[order].append(call)
    for mode, orders in sorted(sides.items()):
        phases = {name: {"calls": 0, "usd": 0.0, "tokens": dict.fromkeys(_TOKEN_KINDS, 0)} for name in SIDE_PHASES}
        by_model, by_order = {}, {row["id"]: 0 for row, _ in orders}
        phase_of = {row["id"]: phase for row, phase in orders}
        unpriced = inferred = ambiguous = late = 0
        prs = sorted({row["pr"] for row, phase in orders if phase == "build" and row["pr"]})
        work = [row for row, phase in orders if phase != "after"]
        started = min((row["picked_up_at"] for row in work if row["picked_up_at"]), default=None)
        open_work = [row["id"] for row in work if row["state"] not in CLOSED_STATES]
        # The end is the last close in item_history, not the last write: a same-state `item set` after the close
        # moves `updated_at` and not the end (D-10746). A row that closed before item_history keeps `updated_at`.
        closed_at = close_times(con, [row["id"] for row in work])
        ends = [closed_at.get(row["id"]) or row["updated_at"] for row in work]
        ended = None if open_work else max((end for end in ends if end), default=None)
        for call in calls:
            order, unsure = resolved[call["message_id"]]
            if order is None and call["item"]:
                order = call["item"]
            guessed = False
            if order is not None:
                phase = phase_of.get(order)
            else:
                phase = job_phase(call["job"], story, mode, prs)
                guessed = bool(phase)
                if phase and phase != "after" and ended and (call["at"] or "") > ended:
                    late += 1
                    continue
            if not phase:
                continue
            if order in by_order:
                by_order[order] += 1
            inferred += 1 if guessed else 0
            ambiguous += 1 if unsure else 0
            part = phases[phase]
            part["calls"] += 1
            for kind in _TOKEN_KINDS:
                part["tokens"][kind] += call[kind] or 0
            price = model_price(models, call["model"])
            usd = call_usd(call, price, us_factor or US_INFERENCE_DEFAULT) if price is not None else None
            if usd is None:  # PLAN-STORY-670: no price, or a premium that call_usd cannot price
                unpriced += 1
                continue
            part["usd"] += usd
            if phase != "after":
                by_model[call["model"]] = by_model.get(call["model"], 0.0) + usd
        missing = 0
        for row in children:
            order = child_order[row["agent_id"]]
            if order is not None:
                missing += 1 if phase_of.get(order) else 0
                continue
            phase = job_phase(row["job"], story, mode, prs)
            if phase and not (phase != "after" and ended and (row["at"] or "") > ended):
                missing += 1
        span = lambda end: round((parse_iso(end) - parse_iso(started)).total_seconds() / 3600, 2) if started and end else None
        # The approval: the pick-up of the first merge work order of the side (the 4 checks passed at 1 head). A side
        # with no merge work order (a developer that does not merge) is approved at its end.
        merges = [row["picked_up_at"] for row, phase in orders
                  if phase == "review" and "-merge" in row["id"] and row["picked_up_at"]]
        approved = min(merges) if merges else ended
        ids = [row["id"] for row, _ in orders]
        marks = ", ".join("?" for _ in ids)
        defects = con.execute("SELECT COUNT(*) FROM interactions WHERE story = ? AND kind = 'defect' AND "
                              + ("by_whom = 'developer'" if mode == "developer" else "by_whom != 'developer'")
                              + NOT_VOIDED, (story,)).fetchone()[0]
        defects += pr_rows(con, "interactions", "kind = 'defect'" + NOT_VOIDED, prs)
        # 1 entry for each PR and role, keyed `PR-<n>.<role>` (D-10748): 2 PRs of 1 side keep both results.
        audit = {}
        for pr in prs:
            head = f"audit.PR-{pr}."
            for key, value in con.execute("SELECT key, value FROM kv WHERE substr(key, 1, length(?)) = ? ORDER BY key",
                                          (head, head)):
                m = _AUDIT_VALUE.fullmatch(value or "")
                if m:
                    audit[key[len("audit."):]] = {"blocking": int(m.group(1)), "non_blocking": int(m.group(2))}
        for part in phases.values():
            part["usd"] = round(part["usd"], 4)
        silent = sorted(item for item, count in by_order.items() if count == 0 and item in spanned)
        out.append({
            "mode": mode,
            "work_orders": ids,
            "prs": prs,
            "started_at": started,
            "ended_at": ended,
            "hours": span(ended),
            "approved_at": approved,
            "hours_to_approval": span(approved),
            "held_hours": held_hours(con, [row for row, phase in orders if phase == "build"], approved),
            "open_work_orders": open_work,
            "trips": con.execute(f"SELECT COUNT(*) FROM trips WHERE item IN ({marks})", ids).fetchone()[0],
            "defects": defects,
            "audit": audit,
            "calls": phases["build"]["calls"] + phases["review"]["calls"],
            "tokens": {kind: phases["build"]["tokens"][kind] + phases["review"]["tokens"][kind] for kind in _TOKEN_KINDS},
            "usd": round(phases["build"]["usd"] + phases["review"]["usd"], 4),
            "usd_by_model": {model: round(usd, 4) for model, usd in sorted(by_model.items())},
            "phases": phases,
            "inferred_calls": inferred,
            "ambiguous_calls": ambiguous,
            "calls_after_end": late,
            "unpriced_calls": unpriced,
            "orders_without_calls": silent,
            "missing_child_logs": missing,
            "coverage": "incomplete" if unpriced or silent or missing else "complete",
        })
    every = [call for rows in audit_calls.values() for call in rows]
    count, usd, unpriced = _sum_calls(every, models, us_factor)
    audit = {"work_orders": [row["id"] for row in audits], "calls": count, "usd": usd, "unpriced_calls": unpriced,
             "orders_without_calls": sorted(item for item, rows in audit_calls.items() if not rows and item in spanned),
             "missing_child_logs": audit_missing}
    return out, audit


def hitl_wait_hours(con, story):
    """The hours that the closed asks of STORY, and of each build PR of STORY (`PR-<n>`, D-10750), were open: the time
    that the story waited for a person."""
    total = 0.0
    names = [story] + [f"PR-{pr}" for pr in build_prs(con, story)]
    marks = ", ".join("?" for _ in names)
    for row in con.execute(f"SELECT opened_at, closed_at FROM asks WHERE story IN ({marks}) AND closed_at IS NOT NULL", names):
        if row["opened_at"] and row["closed_at"]:
            total += (parse_iso(row["closed_at"]) - parse_iso(row["opened_at"])).total_seconds() / 3600
    return round(total, 2)


def card_waits(con, story, at):
    """The wait of each card of STORY and of each build PR of STORY (`PR-<n>`), in the order of `opened_at`. An open
    ask has no `closed_at`, and its wait runs to AT (PLAN-STORY-636, D-11102)."""
    names = [story] + [f"PR-{pr}" for pr in build_prs(con, story)]
    marks = ", ".join("?" for _ in names)
    waits = []
    for row in con.execute(f"SELECT id, opened_at, closed_at FROM asks WHERE story IN ({marks}) "
                           "ORDER BY opened_at, id", names):
        hours = None
        if row["opened_at"]:
            end = parse_iso(row["closed_at"] or at)
            hours = round((end - parse_iso(row["opened_at"])).total_seconds() / 3600, 2)
        waits.append({"id": row["id"], "opened_at": row["opened_at"], "closed_at": row["closed_at"],
                      "wait_hours": hours})
    return waits


def cmd_metrics(con, a):
    """Print the metrics of one story. With --sides, also the measures of each build side of the story (story_sides)
    at the list prices of the floor configuration. With no floor configuration, no call has a price."""
    m = story_metrics(con, a.story)
    m["hitl_wait_hours"] = hitl_wait_hours(con, a.story)
    m["card_waits"] = card_waits(con, a.story, a.at or now_iso())
    if a.sides:
        # A second story of a pair (`trial.pair.<story>` is `<commit> with <lead>`) has no work orders of its own:
        # its sides are those of the lead story.
        pair = pair_of(con, a.story)
        lead = pair["lead"] if pair and pair["state"] == "group" else a.story
        prices = {}
        try:
            path, name = floor_config_path(a)
            prices = read_floor_config(path, name).get("prices") or {}
        except UsageError as e:
            print(f"sofa-state: no prices, each call is unpriced: {e}", file=sys.stderr)
        m["hitl_wait_hours"] = hitl_wait_hours(con, lead)
        m["pair"] = pair
        m["sides_of"] = lead
        m["sides"], m["audit_cost"] = story_sides(con, lead, prices.get("models") or {},
                                                   prices.get("us_inference_factor") or US_INFERENCE_DEFAULT)
    if a.json:
        print(json.dumps(m))
        return
    for key, value in m.items():
        if key in ("sides", "pair", "audit_cost", "card_waits"):
            continue
        print(f"{key}: {'' if value is None else value}")
    for wait in m["card_waits"]:
        print(f"  card {wait['id']}: {wait['wait_hours']} h" + (" (open)" if wait["closed_at"] is None else ""))
    if m.get("pair"):
        pair = m["pair"]
        print(f"pair: {pair['state']} {pair['commit']}" + (f" ({pair['lead'] or pair['reason']})" if pair["state"] != "counts" else ""))
    for side in m.get("sides", []):
        print(f"side: {side['mode']}")
        for key in ("work_orders", "prs"):
            print(f"  {key}: {' '.join(side[key])}")
        for key in ("started_at", "ended_at", "hours", "approved_at", "hours_to_approval", "held_hours", "trips", "defects", "calls", "usd", "inferred_calls",
                    "ambiguous_calls", "calls_after_end", "unpriced_calls", "missing_child_logs", "coverage"):
            print(f"  {key}: {'' if side[key] is None else side[key]}")
        for kind in _TOKEN_KINDS:
            print(f"  tokens {kind}: {side['tokens'][kind]}")
        for model, usd in side["usd_by_model"].items():
            print(f"  usd {model}: {usd}")
        for name in SIDE_PHASES:
            print(f"  phase {name}: calls {side['phases'][name]['calls']}, usd {side['phases'][name]['usd']}")
        for key, result in side["audit"].items():
            print(f"  audit {key.replace('.', ' ', 1)}: {result['blocking']} blocking, {result['non_blocking']} non-blocking")
        if side["orders_without_calls"]:
            print(f"  orders_without_calls: {' '.join(side['orders_without_calls'])}")
        if side["missing_child_logs"]:
            print(f"  usd and tokens are a lower bound (missing subagent logs: {side['missing_child_logs']})")
    if m.get("audit_cost") and m["audit_cost"]["work_orders"]:
        cost = m["audit_cost"]
        print(f"audit_cost: calls {cost['calls']}, usd {cost['usd']}, unpriced_calls {cost['unpriced_calls']}, "
              f"missing_child_logs {cost['missing_child_logs']}")
        print(f"  work_orders: {' '.join(cost['work_orders'])}")
        if cost["orders_without_calls"]:
            print(f"  orders_without_calls: {' '.join(cost['orders_without_calls'])}")


# --- walk (PLAN-STORY-1096): the path of 1 story, feature or work order through the factory, read-only ---
# A step is 1 work order at 1 role. The steps of a story are its `<story>-*` rows and the `PR-<n>-*` rows of each PR that
# such a row names, matched by ID (a review row can have no `pr` value), with the audit rows of those PRs. The roadmap
# row is the header. A hand-over is a `trips` row. The kind `work` is only for a `<story>-` row that is no build order.
_WALK_ROADMAP = re.compile(r"(?:PLAN-)?(?:STORY|FEATURE)-[0-9]{1,6}")
_WALK_ORDER = re.compile(r"(?:(?:PLAN-)?(?:STORY|FEATURE)-[0-9]{1,6}|PR-[0-9]{1,9})-[A-Za-z0-9._:-]{1,70}")
_WALK_PR = re.compile(r"PR-([0-9]{1,9})-")
WALK_MESSAGES_NOTE = "text match; the list can be incomplete, and pruned messages are gone"
NO_SCAN = "no scan time recorded"


def walk_rows(con, item):
    """(story or None, work order rows) of ITEM: the steps of a story or feature, or the 1 row of a work order ID."""
    one = "SELECT * FROM items WHERE substr(id, 1, length(?)) = ? ORDER BY id"
    if not _WALK_ROADMAP.fullmatch(item):
        m = _WALK_ROADMAP.match(item)
        row = con.execute("SELECT * FROM items WHERE id = ?", (item,)).fetchone()
        return (m.group(0) if m else None), ([row] if row else [])
    rows = con.execute(one, (item + "-", item + "-")).fetchall()
    seen = {row["id"] for row in rows}
    prs = sorted({str(row["pr"]) for row in rows if row["pr"]})
    extra = []
    for pr in prs:
        extra += con.execute(one, (f"PR-{pr}-", f"PR-{pr}-")).fetchall()
    extra += audit_orders(con, prs)
    for row in extra:
        if row["id"] not in seen:
            seen.add(row["id"])
            rows.append(row)
    return item, rows


def walk_kind(story, work_order):
    """The kind of the step WORK_ORDER: audit, build, work, review or after (the phases of `metrics --sides`)."""
    if _AUDIT_ORDER.fullmatch(work_order):
        return "audit"
    if story and work_order.startswith(story + "-"):
        return "build" if _SIDE_ORDER.fullmatch(work_order[len(story):]) else "work"
    m = _WALK_PR.match(work_order)
    if m:
        return "review" if work_order[m.end():].startswith(_REVIEW_WORDS) else "after"
    return "work"


def _walk_hours(start, end):
    lo, hi = parse_iso(start), parse_iso(end)
    return round((hi - lo).total_seconds() / 3600, 1) if lo and hi else None


def _walk_in(at, step, now):
    return bool(at and step["started_at"] and step["started_at"] <= at <= (step["ended_at"] or now))


def _walk_basis(row):
    """The sources of the decision ROW with no decision ID, or None. A basis from before PLAN-STORY-1362 can name a
    decision, and a person cannot open one. A store from before the basis rule has no such column."""
    words = (row["basis"] or "").split() if "basis" in row.keys() else []
    return " ".join(word for word in words if not NAMES_DECISION_RE.search(word)) or None


def _walk_mention(subject, keys):
    """True when SUBJECT names 1 of KEYS as a whole ID: `#45` is not `#456`, `STORY-1` is not `PLAN-STORY-1`."""
    for key in keys:
        lead = "" if key.startswith("#") else r"(?<![A-Za-z0-9-])"
        if re.search(lead + re.escape(key) + r"(?![0-9])", subject or ""):
            return True
    return False


def walk_prices(a):
    """The models and the US factor of the floor configuration, or None with no configuration (each call unpriced)."""
    try:
        path, name = floor_config_path(a)
        prices = read_floor_config(path, name).get("prices") or {}
    except UsageError:
        return None
    return prices.get("models") or {}, prices.get("us_inference_factor") or US_INFERENCE_DEFAULT


def walk_item(con, item, a, prices, ctx):
    """The walk object of ITEM (Design 1 of the spec). CTX holds the spans and the calls, read 1 time for each run."""
    now = a.at or now_iso()
    out = {"item": item, "row": None, "pair": None, "steps": [], "scan_times": {}, "history": False, "unplaced": []}
    if con is None:
        return out
    head = con.execute("SELECT * FROM items WHERE id = ?", (item,)).fetchone()
    if head is not None and _WALK_ROADMAP.fullmatch(item):
        out["row"] = {k: head[k] for k in ("state", "pr", "picked_up_at", "released_at", "waits_for", "session")}
    walked = item
    if _WALK_ROADMAP.fullmatch(item):
        out["pair"] = pair_of(con, item)
        if out["pair"] and out["pair"]["state"] == "group" and out["pair"]["lead"]:
            walked = out["pair"]["lead"]
            out["note"] = f"steps of {walked}"
    story, rows = walk_rows(con, walked)
    has_cause = "cause" in {r[1] for r in con.execute("PRAGMA table_info(item_history)")}
    ended = close_times(con, [row["id"] for row in rows])
    steps = []
    for row in rows:
        wid = row["id"]
        history = con.execute("SELECT * FROM item_history WHERE item = ? ORDER BY at, id", (wid,)).fetchall()
        first = history[0]["at"] if history else None
        role = None
        if row["session"]:
            found = con.execute("SELECT role FROM sessions WHERE name = ?", (row["session"],)).fetchone()
            role = found["role"] if found else None
        if role is None and history:
            role = history[-1]["role"]
        m = _WALK_PR.match(wid)
        pr = int(row["pr"]) if row["pr"] and str(row["pr"]).isdigit() else (int(m.group(1)) if m else None)
        is_open = row["state"] not in CLOSED_STATES
        start = first or row["picked_up_at"] or row["updated_at"]
        end = None if is_open else (ended.get(wid) or row["updated_at"])
        changes = []
        for h in history:
            cause = h["cause"] if has_cause else None
            changes.append({"old": h["old_state"], "new": h["new_state"], "at": h["at"], "role": h["role"],
                            "cause": cause or (f"set by {h['role']}" if h["role"] else "set by an unknown role")})
        steps.append({
            "work_order": wid, "role": role, "session": row["session"], "pr": pr, "kind": walk_kind(story, wid),
            "started_at": start, "ended_at": end, "hours": _walk_hours(start, end or now), "open": is_open,
            "state": row["state"], "waits_for": row["waits_for"], "changes": changes,
            "handovers": [{"from": t["from_role"], "to": t["to_role"], "at": t["at"]} for t in
                          con.execute("SELECT * FROM trips WHERE item = ? ORDER BY at, id", (wid,))],
            "decisions": [], "asks": [],
            "chores": [{"id": c["id"], "state": c["state"], "opened_at": c["opened_at"], "done_at": c["done_at"]}
                       for c in con.execute("SELECT * FROM chores WHERE item = ? ORDER BY opened_at, id", (wid,))],
        })
    steps.sort(key=lambda s: (s["started_at"] or "", s["work_order"]))
    out["history"] = any(step["changes"] for step in steps)
    # Each decision and each ask goes to the last step that started before it and holds its time, else to `unplaced`.
    keys = sorted({story} - {None} | {f"PR-{s['pr']}" for s in steps if s["pr"]})
    if keys:
        marks = ", ".join("?" for _ in keys)
        records = [("decisions", d["at"], {"id": d["id"], "level": d["level"], "confidence": d["confidence"],
                                           "decided_by": d["decided_by"], "at": d["at"], "summary": d["summary"],
                                           "basis": _walk_basis(d), "vetoed": d["vetoed_at"] is not None})
                   for d in con.execute(f"SELECT * FROM {decisions_shown(con)} WHERE story IN ({marks}) ORDER BY at, id",
                                         keys)]
        records += [("asks", q["opened_at"], {"id": q["id"], "priority": q["priority"], "opened_at": q["opened_at"],
                                              "closed_at": q["closed_at"]})
                    for q in con.execute(f"SELECT * FROM asks WHERE story IN ({marks}) ORDER BY opened_at, id", keys)]
        for kind, at, record in records:
            home = [s for s in steps if _walk_in(at, s, now)]
            if home:
                home[-1][kind].append(record)
            else:
                out["unplaced"].append(dict(record, kind=kind[:-1]))
    sessions = sorted({s["session"] for s in steps if s["session"]})
    for name in sessions:
        found = con.execute("SELECT value FROM kv WHERE key = ?", (f"usage.scanned.{name}",)).fetchone()
        if found:
            out["scan_times"][name] = found["value"]
    by_order = {}
    # Only the calls that can be of a step: the calls of a station with a span of a step, and the calls whose item is
    # a step. A store keeps 100 000 calls and more, so a read of each call makes a walk slow.
    ids = {s["work_order"] for s in steps}
    held = sorted(name for name, rows_ in ctx["spans"].items() if any(wid in ids for _, _, wid in rows_))
    # call_order reads each span of the station for each call, so first keep only the calls near a span of a step.
    slack = timedelta(seconds=SPAN_SLACK_SECONDS)
    windows = {}
    for name in held:
        for start, end, wid in ctx["spans"][name]:
            lo, hi = parse_iso(start), parse_iso(end) if end else None
            if wid in ids and lo is not None:
                windows.setdefault(name, []).append((lo - slack, hi + slack if hi else None))
    def near_step(call):
        at = parse_iso(call["at"])
        return at is not None and any(lo <= at and (hi is None or at <= hi) for lo, hi in windows.get(call["session"], []))
    for call in walk_calls(con, ctx, held, sorted(ids)):
        if call["item"] not in ids and not near_step(call):
            continue
        order = call_order(call, ctx["spans"])[0] or call["item"]
        by_order.setdefault(order, []).append(call)
    missing = {}
    for child in ctx["children"]:
        order = call_order(child, ctx["spans"])[0] or child["item"]
        missing[order] = missing.get(order, 0) + 1
    spanned = {wid for rows_ in ctx["spans"].values() for _, _, wid in rows_}
    for step in steps:
        calls = [c for c in by_order.get(step["work_order"], []) if (c["at"] or "") <= now]
        if prices is None:
            count, usd, unpriced = len(calls), 0.0, len(calls)
        else:
            count, usd, unpriced = _sum_calls(calls, *prices)
        lost = missing.get(step["work_order"], 0)
        scanned = out["scan_times"].get(step["session"])
        step["cost"] = {"calls": count, "usd": usd, "unpriced_calls": unpriced, "missing_child_logs": lost,
                        "coverage": "incomplete" if unpriced or lost or (step["work_order"] in spanned and not count)
                        else "complete", "scanned_at": scanned}
        if scanned is None:
            step["cost"]["scan_note"] = NO_SCAN
        if prices is None:
            step["cost"]["prices"] = "no prices"
    if getattr(a, "messages", False):
        out["messages_note"] = WALK_MESSAGES_NOTE
        heads = con.execute("SELECT * FROM messages ORDER BY at, id").fetchall()
        for step in steps:
            names = [step["work_order"]] + ([story] if story else [])
            if step["pr"]:
                names += [f"PR-{step['pr']}", f"#{step['pr']}"]
            step["messages"] = [{"type": h["type"], "from": h["from_name"], "to": h["to_name"],
                                 "subject": h["subject"], "at": h["at"]}
                                for h in heads if _walk_mention(h["subject"], names) and _walk_in(h["at"], step, now)]
    out["steps"] = steps
    return out


def walk_context(con):
    """The spans, the calls and the subagent starts with no log of the store, read 1 time for each walk."""
    if con is None:
        return {"spans": {}, "children": []}
    try:
        children = con.execute("SELECT * FROM usage_children WHERE found = 0 ORDER BY at, agent_id").fetchall()
    except sqlite3.OperationalError:  # an old store with no usage_children
        children = []
    return {"spans": session_spans(con), "children": children}


def walk_calls(con, ctx, sessions, items):
    """The usage_calls rows of SESSIONS and of ITEMS, in time order. No store gives no call."""
    if con is None or not (sessions or items):
        return []
    marks = lambda values: ",".join("?" * len(values)) or "NULL"
    return con.execute(f"SELECT * FROM usage_calls WHERE session IN ({marks(sessions)}) OR item IN ({marks(items)}) "
                       "ORDER BY at, message_id", (*sessions, *items)).fetchall()


def walk_summary(con, item, walk):
    """The row of the feature table of ITEM: PRs, hours, cost with the scan times, defects and open asks."""
    steps = walk["steps"]
    starts = [s["started_at"] for s in steps if s["started_at"]]
    ends = [s["ended_at"] for s in steps if s["ended_at"]]
    open_now = any(s["open"] for s in steps)
    last = None if open_now or not ends else max(ends)
    defects = story_metrics(con, item)["review_defects"] if con is not None else 0
    keys = [item] + [f"PR-{pr}" for pr in sorted({s["pr"] for s in steps if s["pr"]})]
    open_asks = con.execute(f"SELECT COUNT(*) FROM asks WHERE closed_at IS NULL AND story IN "
                            f"({', '.join('?' for _ in keys)})", keys).fetchone()[0] if con is not None else 0
    costs = [s["cost"] for s in steps]
    return {"item": item, "state": walk["row"]["state"] if walk["row"] else None, "history": walk["history"],
            "prs": sorted({s["pr"] for s in steps if s["pr"]}),
            "hours": _walk_hours(min(starts), last or walk["_now"]) if starts else None,
            "open": open_now,
            "cost": {"calls": sum(c["calls"] for c in costs), "usd": round(sum(c["usd"] for c in costs), 4),
                     "unpriced_calls": sum(c["unpriced_calls"] for c in costs),
                     "missing_child_logs": sum(c["missing_child_logs"] for c in costs),
                     "coverage": "incomplete" if any(c["coverage"] == "incomplete" for c in costs) else "complete"},
            "scan_times": walk["scan_times"], "defects": defects, "open_asks": open_asks}


def cmd_walk(con, a):
    """`walk` (PLAN-STORY-1096): the steps of 1 item, or with --summary 1 row for each --id. It writes nothing: the leaf
    is read_only, so it runs in run_read_only, and a missing store gives an item with no history."""
    for item in a.id:
        if not (_WALK_ROADMAP.fullmatch(item) or _WALK_ORDER.fullmatch(item)):
            raise UsageError("walk: --id has no known form", 2)
    if not a.summary and len(a.id) != 1:
        raise UsageError("walk: give 1 --id, or --summary with 1 or more --id", 2)
    if a.summary and a.messages:
        raise UsageError("walk: --messages is not for --summary", 2)
    prices = walk_prices(a)
    ctx = walk_context(con)
    if a.summary:
        rows = []
        for item in a.id:
            walk = walk_item(con, item, a, prices, ctx)
            walk["_now"] = a.at or now_iso()
            rows.append(walk_summary(con, item, walk))
        result = {"rows": rows}
    else:
        result = walk_item(con, a.id[0], a, prices, ctx)
    # The bot of the store: the skill keeps only the VERDICT comments of this login (Design 6, item 7).
    result["bot"] = store_bot(con) if con is not None else None
    if a.json:
        print(json.dumps(result))
        return
    text = lambda v: "" if v is None else plain(v if isinstance(v, str) else json.dumps(v))
    if a.summary:
        for row in result["rows"]:
            print(" · ".join(f"{k} {text(v)}" for k, v in row.items()))
        return
    for key, value in result.items():
        if key == "steps":
            continue
        print(f"{key}: {text(value)}")
    for n, step in enumerate(result["steps"], 1):
        print(f"step {n}: {plain(step['work_order'])}")
        for key, value in step.items():
            if key != "work_order":
                print(f"  {key}: {text(value)}")


def age(text, now):
    """Return a short age such as 5m or 2h, or '-' when there is no time."""
    dt = parse_iso(text)
    if dt is None:
        return "-"
    seconds = max(0, int((now - dt).total_seconds()))
    if seconds < 60:
        return f"{seconds}s"
    if seconds < 3600:
        return f"{seconds // 60}m"
    if seconds < 86400:
        return f"{seconds // 3600}h"
    return f"{seconds // 86400}d"


# The slug pattern of sofa-github (Values.slug).
SLUG_RE = r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,98}[A-Za-z0-9])?"


def store_bot(con):
    """The bot of this store, from the key machine.github-app.slug. A missing value, or a value that does not match
    the pattern, gives None. It reads no other machine. key, so the report never shows the key path of the App."""
    row = con.execute("SELECT value FROM kv WHERE key = 'machine.github-app.slug'").fetchone()
    slug = (row["value"] or "") if row else ""
    return f"{slug}[bot]" if re.fullmatch(SLUG_RE, slug) else None


def cmd_report(con, a):
    """Print the dashboard: the bot of the store, sessions, items, open asks, queue,
    recent decisions, and the differences of the store with the sessions that run."""
    now = parse_iso(a.at)
    day_ago = (now - timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M:%SZ")
    sessions_read, read_rows = session_liveness(rows=True)  # PLAN-STORY-1041: before the reads of the store
    words = liveness_of(con, sessions_read)
    diffs = differences(con, a, read_rows, words)
    sessions = con.execute("SELECT * FROM sessions ORDER BY name").fetchall()
    items = con.execute("SELECT * FROM items ORDER BY id").fetchall()
    asks = con.execute("SELECT * FROM asks WHERE closed_at IS NULL ORDER BY opened_at").fetchall()
    queue = [r["item"] for r in con.execute("SELECT item FROM queue ORDER BY position")]
    decisions = con.execute(f"SELECT * FROM {DECISIONS_SHOWN} WHERE at >= ? ORDER BY at", (day_ago,)).fetchall()
    bot = store_bot(con)
    if a.json:
        print(json.dumps({
            "bot": bot,
            "sessions": [dict(r, heartbeat_age=age(r["last_heartbeat"], now),
                              liveness=words.get(r["name"], LIVENESS_WORDS[2])) for r in sessions],
            "items": [dict(r) for r in items],
            "open_asks": [dict(r) for r in asks],
            "queue": queue,
            "decisions_24h": [dict(r) for r in decisions],
            "differences": diffs,
        }))
        return
    print(f"bot {bot or '?'}")
    print("\nsessions")
    table([[s["name"], s["role"], s["state"], words.get(s["name"], LIVENESS_WORDS[2]), s["item"],
            age(s["last_heartbeat"], now)] for s in sessions],
          ["name", "role", "state", "liveness", "item", "beat"])
    print("\nitems")
    table([[i["id"], f"{i['state'] or ''} (left over)" if i["left_over_at"] else i["state"], i["pr"], i["session"], i["waits_for"]]
           for i in items],
          ["id", "state", "pr", "session", "waits"])
    print("\nopen asks")
    table([[k["id"], k["story"], k["priority"], age(k["opened_at"], now)] for k in asks],
          ["id", "story", "prio", "age"])
    print("\nqueue")
    print("  " + (" ".join(queue) if queue else "(empty)"))
    print("\ndecisions (24h)")
    table([[d["id"], d["story"], d["decided_by"], "veto" if d["vetoed_at"] else "", d["summary"]]
           for d in decisions], ["id", "story", "by", "veto", "summary"])
    print("\ndifferences")
    if diffs is None:
        print("  (cannot compare: the session list of Claude Code did not read)")
    elif not diffs:
        print("  (none)")
    for d in diffs or []:
        print(f"  {DIFFERENCE_TEXT[d['kind']]}  {d['name']}")


# PLAN-STORY-858, decision 3: the kinds of `differences`, in the order of the list. A line holds no id and no path.
DIFFERENCE_TEXT = {
    "live_not_running": "stored live, not running",
    "stopped_running": "stored stopped, running",
    "running_no_row": "running, no row",
    "running_twice": "2 sessions run with 1 name",
    "id_twice": "2 rows with 1 id",
    "no_role": "row with no role",
    "bad_form": "name not of the team form",
}
_MODEL_TABLE = re.compile(r"^\|\s*Role\s*\|\s*Tier\s*\|\s*Model\s*\|", re.MULTILINE)


def model_roles(main):
    """The roles of the table Model of docs/adlc.md in the main folder (the first cell of each row), or an empty set."""
    try:
        with open(os.path.join(main, "docs", "adlc.md"), encoding="utf-8") as f:
            text = f.read()
    except (OSError, UnicodeDecodeError):
        return set()
    m = _MODEL_TABLE.search(text)
    if not m:
        return set()
    roles = set()
    for line in text[m.end():].splitlines()[1:]:
        if not line.startswith("|"):
            break
        cell = line.strip("|").split("|")[0].strip()
        if cell and not set(cell) <= set("-: "):
            roles.add(cell)
    return roles


def differences(con, a, read_rows, words):
    """The list of {kind, name} of `report` (PLAN-STORY-858, decision 3), sorted by kind, then name, or None when the
    session list did not read. `words` is liveness_of of the same read."""
    if read_rows is None:
        return None
    rows = con.execute("SELECT name, id, role, state FROM sessions").fetchall()
    out = set()
    for r in rows:
        word = words.get(r["name"])
        if r["state"] == "live" and word == LIVENESS_WORDS[1]:
            out.add(("live_not_running", r["name"]))
        if r["state"] == "stopped" and word == LIVENESS_WORDS[0]:
            out.add(("stopped_running", r["name"]))
    ids = {}
    for r in rows:
        if r["id"]:
            ids.setdefault(r["id"], []).append(r["name"])
    for names in ids.values():
        if len(names) > 1:
            out.update(("id_twice", n) for n in names)
    prefix = team_prefix(a)
    for r in rows:
        if not r["role"]:
            out.add(("no_role", r["name"]))
        elif prefix is not None and not team_form(prefix, r["role"]).fullmatch(r["name"]):
            out.add(("bad_form", r["name"]))
    running = [r for r in read_rows if r.get("pid") is not None]
    stored = {r["name"] for r in rows}
    count = {}
    for r in running:
        if isinstance(r.get("name"), str):
            count[r["name"]] = count.get(r["name"], 0) + 1
    out.update(("running_twice", n) for n, c in count.items() if c > 1 and n in stored)
    folder = os.path.dirname(os.path.abspath(a.db_path))
    if prefix is not None and os.path.basename(folder) == ".sofa":
        main = os.path.dirname(folder)
        mains = {main, os.path.realpath(main)}
        roles = {r["role"] for r in rows if r["role"]} | model_roles(main)
        forms = [team_form(prefix, role) for role in sorted(roles)]
        # The ids of liveness_of: the stored ids, and the usage_logs ids of a name that has a row.
        known = {r["id"] for r in rows if r["id"]} | {r[1] for r in con.execute("SELECT name, id FROM usage_logs")
                                                       if r[1] and r[0] in stored}
        for r in running:
            name, cwd = r.get("name"), r.get("cwd")
            if not isinstance(name, str) or not isinstance(cwd, str) or r.get("sessionId") in known:
                continue
            inside = any(cwd == m or cwd.startswith(os.path.join(m, ".claude", "worktrees") + os.sep) for m in mains)
            if inside and any(f.fullmatch(name) for f in forms):
                out.add(("running_no_row", name))
    order = list(DIFFERENCE_TEXT)
    return [{"kind": k, "name": n} for k, n in sorted(out, key=lambda x: (order.index(x[0]), x[1]))]


def cmd_prune(con, a):
    """Remove heartbeats, messages and request keys older than N days, and gate results older than the longer of 14 and N days."""
    limit = (parse_iso(a.at) - timedelta(days=a.days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    gate_limit = (parse_iso(a.at) - timedelta(days=max(a.days, GATE_KEEP_DAYS))).strftime("%Y-%m-%dT%H:%M:%SZ")
    with con:
        con.execute("DELETE FROM heartbeats WHERE at < ?", (limit,))
        con.execute("DELETE FROM messages WHERE at < ?", (limit,))
        con.execute("DELETE FROM request_keys WHERE at < ?", (limit,))
        con.execute("DELETE FROM gate_results WHERE started_at < ?", (gate_limit,))
        # PLAN-STORY-1000: only rows of a closed work order; an open or uncertain effect stays.
        closed = ",".join("?" * len(CLOSED_STATES))
        of_closed = f"work_order IN (SELECT id FROM items WHERE state IN ({closed}))"
        con.execute(f"DELETE FROM checkpoints WHERE at < ? AND {of_closed}", (limit, *CLOSED_STATES))
        con.execute(f"DELETE FROM effects WHERE ended_at < ? AND outcome IN ('done', 'not-done') AND {of_closed}",
                    (limit, *CLOSED_STATES))
        con.execute("DELETE FROM attempts WHERE closed_at IS NOT NULL AND closed_at < ?", (limit,))


# --- gate results and the merge lease (PLAN-STORY-896, ADR-0038) ---
# The merger (the coordinator of the merges) keeps the result of each gate in `gate_results`, and 1 merge lease in
# `merge_lease`. The holder of the merge lease is a process, not a session: the first `claude` process above this call
# (its process ID and its start time). A resumed copy of a session is a new process, so it cannot use the merge lease
# of the old process. `merge_lease_holders` keeps 1 row for each live process that took the merge lease, also after a
# release, an expiry or a take by another process, so the hook of the check helpers still guards that process. Only
# `lease take` removes rows, and only rows of gone processes (D-10393). The merge lease is a guard of the factory, not a
# security boundary.

GATE_RESULTS = ["pass", "fail", "uncertain"]
_GATE_NAME = re.compile(r"[a-z0-9][a-z0-9-]{0,63}")
_HEAD = re.compile(r"[0-9a-f]{40}")
_TTL = re.compile(r"([0-9]{1,6})([smh])")
_SECRET = re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|xox[abposr]-[A-Za-z0-9-]{10,}"
                     r"|-----BEGIN [A-Z ]*PRIVATE KEY-----|claim_token", re.IGNORECASE)
GATE_KEEP_DAYS = 14
LEASE_PROCESS = "claude"


# All `ps` calls of this process share PS_LIMIT seconds in each period of PS_PERIOD seconds, so a slow `ps` cannot add up to
# minutes (PLAN-STORY-1318). The period is for `sofa-board serve`, which runs for days.
PS_LIMIT = 10
PS_PERIOD = 60
_PS_USE = {"since": float("-inf"), "used": 0.0}


def ps_limit():
    """The seconds that `ps` can use in 1 period. SOFA_PS_LIMIT can only make the limit lower."""
    try:
        limit = float(os.environ.get("SOFA_PS_LIMIT", ""))
    except ValueError:
        return PS_LIMIT
    return limit if 0 <= limit <= PS_LIMIT else PS_LIMIT


def ps_line(pid, fields, env=None):
    """The `ps` output of 1 process, stripped, or None when the process is gone, when `ps` fails, or when no time of the
    limit is left."""
    begin = time.monotonic()
    if begin - _PS_USE["since"] >= PS_PERIOD:
        _PS_USE.update(since=begin, used=0.0)
    left = ps_limit() - _PS_USE["used"]
    if left <= 0:
        return None
    try:
        run = subprocess.run(["ps", "-ww", "-o", fields, "-p", str(pid)], capture_output=True, text=True, timeout=left,
                             env=env)
    except (OSError, subprocess.TimeoutExpired):
        return None
    finally:
        _PS_USE["used"] += time.monotonic() - begin
    out = run.stdout.strip()
    return out if run.returncode == 0 and out else None


# The start time of a process in 1 form (PLAN-STORY-1316). The text of `ps -o lstart=` changes with the locale and the
# time zone of the caller, so `ps` runs in the C locale and in UTC, and the stored value is `2026-12-21T17:16:37Z`. The
# month names are a table, because `strptime` reads them in the locale of this process. `../hooks/merge-gate-guard.py`
# has its own copy of `ps_line`, `pid_exists`, `process_start` and `same_start`; a test compares the 2 copies.
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
_LSTART = re.compile(rf"[A-Z][a-z]{{2}} +({'|'.join(MONTHS)}) +([0-9]{{1,2}}) ([0-9]{{2}}:[0-9]{{2}}:[0-9]{{2}}) ([0-9]{{4}})")
_START = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z")


def pid_exists(pid):
    """True when a process has the process ID PID now. Signal 0 sends nothing, and it needs no `ps`. A PID of 0 or less
    names a process group, so it is no process."""
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except (ProcessLookupError, OverflowError):
        return False
    except PermissionError:  # a process of another user
        pass
    return True


def process_start(pid):
    """The start time of a process as `2026-12-21T17:16:37Z`, or None when the process is gone, or when `ps` fails or
    gives another text. For a gone process, no `ps` runs."""
    if not pid_exists(pid):
        return None
    found = _LSTART.fullmatch(ps_line(pid, "lstart=", dict(os.environ, LC_ALL="C", TZ="UTC0")) or "")
    if found is None:
        return None
    month, day, clock, year = found.groups()
    return f"{year}-{MONTHS.index(month) + 1:02}-{int(day):02}T{clock}Z"


def new_form(stored):
    """True when a stored start time has the form of `process_start`. An older sofa stored the text of `ps`."""
    return _START.fullmatch(str(stored)) is not None


def same_start(stored, start, written_at):
    """True when the stored start time STORED is of the process that has its process ID now. START is `process_start` of
    that process, and WRITTEN_AT is the time of the row, or None. The only compare of a stored start time. A START of
    None is a gone process or a bad `ps`: `process_state` tells which.

    No code reads a text of the old form. The holder had the process ID when it wrote the row, so a process that has
    the ID now and started before that time is the same process. The 2 seconds are for a small step of the clock."""
    if start is None:
        return False
    if new_form(stored):
        return stored == start
    return written_at is None or start <= iso_after(written_at, timedelta(seconds=2))


class CallerUnknown(UsageError):
    """`ps` gives no answer for a live process above this call, so the process of the caller is unknown."""

    def __init__(self):
        super().__init__("ps gives no answer for a process above this call, so the process of the caller is unknown; "
                         "no change")


def lease_caller():
    """The holder value of this call: (process ID, start time) of the first `claude` process above it. CallerUnknown
    when `ps` gives no answer for a process of the walk that still exists."""
    pid = os.getppid()
    for _ in range(64):
        if pid <= 1:
            break
        ppid, _, command = (ps_line(pid, "ppid=,command=") or "").partition(" ")
        words = command.split()
        if words and os.path.basename(words[0]) == LEASE_PROCESS:
            start = process_start(pid)
            if start is not None:
                return pid, start
        elif ppid.isdigit():
            pid = int(ppid)
            continue
        if pid_exists(pid):  # `ps` is bad for this process; else the process ended
            raise CallerUnknown()
        break
    raise UsageError(f"no {LEASE_PROCESS} process above this call, so it cannot hold the merge lease; no change")


# A process check has 3 answers (PLAN-STORY-1318). `ps` exits 1 for a gone process and also when it fails, so a `ps` with
# no answer proves nothing.
# - RUNS: `ps` gives the start time of the row.
# - GONE: a proof. No process has the process ID, or `ps` gives another start time.
# - UNKNOWN: a process has the process ID, and `ps` gives no start time. It can be the process of the row or a later one.
# Only GONE lets another process take what the row holds, or deletes the row. Each reader shows UNKNOWN as still in work.
# The checks run before the write lock, because a slow `ps` in a transaction stops each other write of the store. A row
# that changed between the check and the lock is UNKNOWN.
RUNS, GONE, UNKNOWN = "runs", "gone", "unknown"


def process_state(pid, stored, written_at):
    """RUNS, GONE or UNKNOWN for the process of a row: its process ID, its stored start time and the time of the row."""
    start = process_start(pid)
    if start is not None:
        return RUNS if same_start(stored, start, written_at) else GONE
    return UNKNOWN if pid_exists(pid) else GONE  # a second signal: the process can end while `ps` runs


def holder_of(row):
    """The 3 values of a row that `process_state` and `is_caller` take."""
    return row["holder_pid"], row["holder_start"], row["taken_at"]


def lease_holders(con):
    """The holder of the merge lease (first, when there is one) and each holder of `merge_lease_holders`."""
    row = lease_row(con)
    rows = con.execute("SELECT holder_pid, holder_start, taken_at FROM merge_lease_holders").fetchall()
    return list(dict.fromkeys(holder_of(r) for r in ([row] if row is not None else []) + rows))


def is_caller(pid, stored, written_at, caller):
    """True when CALLER (the value of `lease_caller`) is the process of a row."""
    return pid == caller[0] and same_start(stored, caller[1], written_at)


def parse_ttl(text):
    match = _TTL.fullmatch(text or "")
    if not match:
        raise UsageError("--ttl is not <n>s, <n>m or <n>h; no change", code=2)
    return timedelta(seconds=int(match.group(1)) * {"s": 1, "m": 60, "h": 3600}[match.group(2)])


def iso_after(at, delta):
    return (parse_iso(at) + delta).strftime("%Y-%m-%dT%H:%M:%SZ")


def lease_row(con):
    """The merge lease, with `taken_at` of the row of its holder in `merge_lease_holders` (None with no such row)."""
    return con.execute("SELECT l.holder_pid, l.holder_start, l.station, l.generation, l.expires_at, h.taken_at "
                       "FROM merge_lease l LEFT JOIN merge_lease_holders h ON h.holder_pid = l.holder_pid "
                       "AND h.holder_start = l.holder_start WHERE l.id = 1").fetchone()


def lease_live(row, at):
    return row is not None and parse_iso(row["expires_at"]) > parse_iso(at)


def is_holder(row, caller):
    return row is not None and is_caller(row["holder_pid"], row["holder_start"], row["taken_at"], caller)


def holder_text(pid, start):
    return f"{pid}@{start}"


def lease_report(row, at, caller=None):
    if row is None:
        return {"holder_pid": None, "holder_start": None, "station": None, "generation": 0, "expires_at": None,
                "live": False}
    out = {k: row[k] for k in ("holder_pid", "holder_start", "station", "generation", "expires_at")}
    out["live"] = lease_live(row, at)
    if caller is UNKNOWN:
        out["caller_is_holder"] = None
    elif caller is not None:
        out["caller_is_holder"] = is_holder(row, caller)
    return out


def insert_events(con, events):
    """INSERT OR IGNORE each event (the key keeps 1 row for 1 piece of evidence); return the count of new rows."""
    new = 0
    for e in events:
        detail = (e.get("detail") or "")[:300]
        if _SECRET.search(detail):
            detail = ""
        row = dict(e, detail=detail)
        cols = [c for c in mev.COLUMNS if c in row]
        cur = con.execute(f"INSERT OR IGNORE INTO merge_events ({', '.join(cols)}, recorded_at) "
                          f"VALUES ({', '.join('?' for _ in cols)}, ?)", [row[c] for c in cols] + [now_iso()])
        new += cur.rowcount
    return new


def cmd_merge_scan(con, a):
    """Write the merge events of the logs of station --name, or of each station with --backfill and no --name
    (spec PLAN-STORY-972, section 2). Each log is read from its offset of merge_scan_files, or from 0 with
    --backfill. The keys keep each event 1 time, so a second read writes no new row."""
    if a.name is None and not a.backfill:
        raise UsageError("merge scan: give --name, or --backfill for each station; no change", 2)
    if a.name is None:
        stations = con.execute("SELECT name, id FROM usage_logs ORDER BY at, id").fetchall()
    else:
        stations = con.execute("SELECT name, id FROM usage_logs WHERE name = ? ORDER BY at, id", (a.name,)).fetchall()
    root, new, files = logs_root(), 0, 0
    for st in stations:
        sid, station = st["id"], st["name"]
        if not _UUID.fullmatch(sid or ""):
            continue
        known = {r[0] for r in con.execute("SELECT agent_id FROM merge_events WHERE kind = 'helper-dispatch' AND "
                                           "session = ? AND agent_id <> ''", (sid,))}
        for path in sorted(root.glob(f"*/{sid}.jsonl")):
            new += scan_one(con, a, path, sid, station, None, known)
            files += 1
            known |= {r[0] for r in con.execute("SELECT agent_id FROM merge_events WHERE kind = 'helper-dispatch' "
                                                "AND session = ? AND agent_id <> ''", (sid,))}
        for agent in sorted(known):
            if not re.fullmatch(r"[A-Za-z0-9_-]+", agent):
                continue
            for path in sorted(root.glob(f"*/{sid}/subagents/agent-{agent}.jsonl")):
                new += scan_one(con, a, path, sid, station, agent, frozenset())
                files += 1
    con.execute("BEGIN IMMEDIATE")
    try:
        for r in con.execute("SELECT item, MIN(at) AS at FROM item_history WHERE item LIKE 'PR-%-merge' "
                             "GROUP BY item").fetchall():
            m = re.fullmatch(r"PR-([0-9]+)-merge", r["item"])
            if m and r["at"]:
                new += insert_events(con, [{"key": f"store:ready:{m.group(1)}:{r['at']}", "kind": "queue-ready",
                                            "source": "store", "at": mev.log_time(r["at"]), "pr": int(m.group(1)),
                                            "sofa_version": "unavailable"}])
        con.commit()
    except BaseException:
        if con.in_transaction:
            con.rollback()
        raise
    print(f"{new} new events from {files} logs")


def scan_one(con, a, path, sid, station, helper_of, known):
    key = mev.path_key(path)
    row = con.execute("SELECT offset, line FROM merge_scan_files WHERE file = ?", (key,)).fetchone()
    offset, line = (0, 0) if a.backfill or row is None else (row["offset"], row["line"] or 0)
    try:
        events, _, end, last = mev.scan_log(path, offset, line, sid, station, helper_of, known)
    except OSError:
        return 0
    con.execute("BEGIN IMMEDIATE")
    try:
        new = insert_events(con, events)
        con.execute("INSERT INTO merge_scan_files (file, offset, line) VALUES (?, ?, ?) ON CONFLICT(file) DO UPDATE "
                    "SET offset = excluded.offset, line = excluded.line", (key, end, last))
        con.commit()
    except BaseException:
        if con.in_transaction:
            con.rollback()
        raise
    return new


EVENT_FILTERS = (("pr", "pr = ?"), ("head", "head = ?"), ("base", "base = ?"), ("session", "session = ?"),
                 ("sofa_version", "sofa_version = ?"), ("kind", "kind = ?"), ("since", "COALESCE(NULLIF(at, ''), "
                 "end_at) >= ?"), ("until", "COALESCE(NULLIF(at, ''), end_at) <= ?"))


def event_rows(con, a):
    where, args = [], []
    for name, sql in EVENT_FILTERS:
        v = getattr(a, name, None)
        if v is not None and name in ("since", "until"):
            v = mev.log_time(v) or v
        if v is not None:
            where.append(sql)
            args.append(int(v) if name == "pr" else v)
    sql = "SELECT * FROM merge_events" + (" WHERE " + " AND ".join(where) if where else "")
    return con.execute(sql + " ORDER BY COALESCE(NULLIF(at, ''), end_at), session, log_line, id", args).fetchall()


def cmd_merge_events(con, a):
    rows = [{k: r[k] for k in r.keys()} for r in event_rows(con, a)]
    if a.json:
        print(json.dumps(rows, indent=2))
        return
    for r in rows:
        when = r["at"] or r["end_at"] or "-"
        bits = [f"{k}={r[k]}" for k in ("pr", "head", "gate", "result", "agent_id", "detail") if r[k] not in (None, "")]
        print(f"{when}  {r['kind']:<15} {r['source']:<5} " + " ".join(bits))


def merged_info(pr):
    """(the pulls response of PR from GitHub REST, None) or (None, the cause of a failed read).

    SOFA_MERGED_FIXTURE (the tests) names a JSON file of {pr: pulls response}."""
    fixture = os.environ.get("SOFA_MERGED_FIXTURE")
    if fixture:
        try:
            got = json.loads(Path(fixture).read_text()).get(str(pr))
            return (got, None) if got else (None, "no fixture entry")
        except (OSError, ValueError) as e:
            return None, f"fixture: {type(e).__name__}"
    try:
        out = subprocess.run(["gh", "api", f"repos/{{owner}}/{{repo}}/pulls/{pr}"], capture_output=True, text=True,
                             timeout=30)
    except (OSError, subprocess.SubprocessError) as e:
        return None, f"gh did not run: {type(e).__name__}"
    if out.returncode != 0:
        line = next((x.strip() for x in out.stderr.splitlines() if x.strip()), f"gh exited {out.returncode}")
        return None, "gh: " + ("(hidden: token form)" if _SECRET.search(line) else line[:160])
    try:
        return json.loads(out.stdout), None
    except ValueError:
        return None, "gh: the output is no JSON"


def _fixture():
    """The JSON of SOFA_MERGED_FIXTURE (the tests), else None."""
    path = os.environ.get("SOFA_MERGED_FIXTURE")
    return json.loads(Path(path).read_text()) if path else None


def _gh_json(args):
    """(the JSON output of `gh ARGS`, None) or (None, the cause of a failed read)."""
    try:
        out = subprocess.run(["gh", *args], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError) as e:
        return None, f"gh did not run: {type(e).__name__}"
    if out.returncode != 0:
        line = next((x.strip() for x in out.stderr.splitlines() if x.strip()), f"gh exited {out.returncode}")
        return None, "gh: " + ("(hidden: token form)" if _SECRET.search(line) else line[:160])
    try:
        return json.loads(out.stdout), None
    except ValueError:
        return None, "gh: the output is no JSON"


LIST_PAGES = 10


def merged_list(since, until):
    """(the PRs that GitHub REST lists as merged in the window, None) or (set(), the cause of a failed read).

    The list `pulls?state=closed&sort=updated` has no merged_by, so it gives only the PR numbers (spec section 6).
    The fixture key `_list` holds [{number, merged_at}] for the tests."""
    lo, hi = mev.log_time(since) if since else "", mev.log_time(until) if until else "9999"
    try:
        fx = _fixture()
    except (OSError, ValueError) as e:
        return set(), f"fixture: {type(e).__name__}"
    if fx is not None:
        if fx.get("_list") == "fail":
            return set(), "fixture: list read failed"
        return {p["number"] for p in fx.get("_list", []) if p.get("merged_at") and lo <= mev.log_time(p["merged_at"])
                <= hi}, None
    found = set()
    for page in range(1, LIST_PAGES + 1):
        got, cause = _gh_json(["api", f"repos/{{owner}}/{{repo}}/pulls?state=closed&sort=updated&direction=desc"
                               f"&per_page=100&page={page}"])
        if cause:
            return found, cause
        for p in got:
            m = mev.log_time(p.get("merged_at") or "")
            if m and lo <= m <= hi:
                found.add(p["number"])
        if len(got) < 100 or (lo and min(mev.log_time(p.get("updated_at") or "") or "" for p in got) < lo):
            return found, None
    return found, f"more than {LIST_PAGES} pages"


def pr_files(pr):
    """(the changed files of PR from GitHub REST, None) or (None, the cause). The fixture gives `files` of the PR."""
    try:
        fx = _fixture()
    except (OSError, ValueError) as e:
        return None, f"fixture: {type(e).__name__}"
    if fx is not None:
        files = (fx.get(str(pr)) or {}).get("files")
        return (files, None) if files else (None, "no fixture files")
    got, cause = _gh_json(["api", "--paginate", "--slurp", f"repos/{{owner}}/{{repo}}/pulls/{pr}/files?per_page=100"])
    if cause:
        return None, cause
    return [f["filename"] for page in got for f in page], None


_LOG_PATHS: dict = {}


def log_version(session, log_file, log_line):
    """The Claude Code version of the log line of an event (the `version` field), else `unavailable: <cause>`."""
    if not session or not log_file or not log_line:
        return "unavailable: no log line"
    if session not in _LOG_PATHS:
        _LOG_PATHS[session] = {mev.path_key(f): f for f in session_log_files(logs_root(), session)}
    path = _LOG_PATHS[session].get(log_file)
    if not path:
        return "unavailable: log gone"
    try:
        with open(path, "rb") as f:
            for n, raw in enumerate(f, 1):
                if n == log_line:
                    v = json.loads(raw).get("version")
                    return str(v) if v else "unavailable: no version field"
    except (OSError, ValueError):
        return "unavailable: log not readable"
    return "unavailable: log line gone"


def queue_length(con, at):
    """The open PR-*-merge work orders at time AT: made at or before AT, and open at AT."""
    return con.execute("SELECT count(*) FROM items WHERE id LIKE 'PR-%-merge' AND COALESCE(picked_up_at, updated_at) <= ? AND "
                       "(state NOT IN ('done', 'merged', 'cancelled', 'superseded') OR updated_at > ?)",
                       (at, at)).fetchone()[0]


def percentile(values, q):
    v = sorted(values)
    if not v:
        return None
    k = (len(v) - 1) * q
    lo, hi = math.floor(k), math.ceil(k)
    return round(v[lo] + (v[hi] - v[lo]) * (k - lo), 3)


def pr_cycle(rows, merged_at, merged_head, session_rows=()):
    """The cycle and the class spans of 1 PR from its events (spec section 4). Return (start, end, spans, marks)."""
    end = mev.secs(merged_at)
    marks = []
    ready = [mev.secs(r["at"]) for r in rows if r["kind"] == "queue-ready" and r["at"]]
    times = [mev.secs(r["at"] or r["end_at"]) for r in rows if (r["at"] or r["end_at"])]
    start = min(ready) if ready else (min(times) if times else None)
    if not ready:
        marks.append("partial: no queue-ready")
    merges = sorted((r for r in rows if r["kind"] == "merge-call" and r["at"]), key=lambda r: r["at"])
    spans = {c: [] for c in mev.CLASSES}
    clock = False
    if merges:
        last = mev.secs(merges[-1]["at"])
        if end is not None and end < last:
            clock = True
        else:
            spans["merge"].append((last, end))
        # The lease calls and the helper ends name no PR: take them from the session of the last merge-call.
        near = [r for r in session_rows if r["session"] == merges[-1]["session"]]
        before = [r["at"] for r in near if r["kind"] == "merge-call" and r["at"] and r["at"] < merges[-1]["at"]]
        floor = max(before) if before else ""
        renews = [mev.secs(r["at"]) for r in near if r["kind"] == "lease-call" and r["detail"] == "renew"
                  and r["at"] and floor < r["at"] <= merges[-1]["at"]]
        if renews:
            begin = max(renews)
            mine = {r["agent_id"] for r in rows if r["kind"] == "helper-dispatch"
                    and (not merged_head or r["head"] in ("", merged_head))}
            ends = [mev.secs(r["end_at"]) for r in near if r["kind"] == "helper-end" and r["end_at"]
                    and r["agent_id"] in mine and mev.secs(r["end_at"]) <= last]
            if ends and max(ends) > begin:
                begin = max(ends)
            spans["integration"].append((begin, last))
    for r in rows:
        if r["kind"] == "api-call" and r["at"]:
            spans["API wait"].append((mev.secs(r["at"]), mev.secs(r["end_at"]) if r["end_at"] else None))
        if r["kind"] == "gate-call" and r["gate"] == "ci-wait" and r["at"]:
            spans["CI wait"].append((mev.secs(r["at"]), mev.secs(r["end_at"]) if r["end_at"] else None))
    return start, end, spans, marks, clock


def helper_spans(rows):
    """(start, end or None) of each helper: dispatch to its helper-end (same agent)."""
    ends = {r["agent_id"]: mev.secs(r["end_at"]) for r in rows if r["kind"] == "helper-end" and r["end_at"]}
    return {r["agent_id"]: (mev.secs(r["at"]), ends.get(r["agent_id"]), r["pr"]) for r in rows
            if r["kind"] == "helper-dispatch" and r["at"] and r["agent_id"]}


def cache_reuse(mine, every, merged_at, head):
    """The gates of the merged key whose result was used again from the cache (spec section 6, item 3).

    The merge time is the last merge-call of the PR, else `merged_at`; C is the session of that merge-call. A gate is
    reused when its last `gate-end` `pass` before the merge ended before the last `lease-take` before the merge, or
    before the last `compaction` of C before the merge. The rule compares times, not generations: `lease release`
    removes the lease row, so a later take of the same holder gets generation 1 again (D-10985).
    Return the sorted gate names."""
    merges = sorted((r for r in mine if r["kind"] == "merge-call" and r["at"]), key=lambda r: r["at"])
    t = merges[-1]["at"] if merges else (mev.log_time(merged_at) or merged_at)
    session = merges[-1]["session"] if merges else None
    takes = [r["at"] for r in every if r["kind"] == "lease-take" and r["at"] and r["at"] < t]
    comps = [r["at"] for r in every if r["kind"] == "compaction" and r["at"] and r["at"] < t
             and session and r["session"] == session]
    marks = [m for m in (max(takes) if takes else None, max(comps) if comps else None) if m]
    last = {}
    for r in mine:
        if r["kind"] == "gate-end" and r["result"] == "pass" and r["gate"] and r["at"] and r["at"] < t \
                and (not head or r["head"] == head):
            if r["at"] > last.get(r["gate"], ""):
                last[r["gate"]] = r["at"]
    return sorted(g for g, at in last.items() if any(at < m for m in marks))


def _pos(r):
    """The place of an event in its log: the line, then the order of the write (1 call can give 2 events)."""
    return (r["log_line"] or 0, r["id"])


def _before(r, m):
    """True when event R came before the merge-call M: by the log order in the same log, else by time."""
    if r["source"] == "log" and r["log_file"] == m["log_file"]:
        return _pos(r) < _pos(m)
    t = r["end_at"] or r["at"]
    return bool(t) and t < m["at"]


def merged_by_of(info, old):
    """The login that merged the PR: from the REST response, or from the detail of a kept `merged` event."""
    if old is not None:
        m = re.match(r"merged_by (\S*)", old["detail"] or "")
        return m.group(1) if m else ""
    return (info.get("merged_by") or {}).get("login") or ""


def incident_scope(con, every):
    """(the bot of the factory, the first helper-dispatch) for the incident check."""
    dispatches = [r["at"] for r in every if r["kind"] == "helper-dispatch" and r["at"]]
    return store_bot(con), min(dispatches) if dispatches else None


CLOCK_SLACK = 120


def incident_check(every, pr, head, merged_at, merged_by, scope):
    """The incidents of 1 merge (spec PLAN-STORY-972, section 5). Return (incident events, notes).

    Only a merge of the factory account on or after the first helper-dispatch is in scope. C is the log that holds
    the last merge-call of the PR before merged_at. A merge whose merge-call no scanned log holds (the log is gone, or
    the scan did not read it yet) gives a note and no incident (D-11526), so a report that runs before the next scan
    writes no incident that no command can remove."""
    bot, first_dispatch = scope
    if not bot or merged_by != bot or not first_dispatch or merged_at < first_dispatch:
        return [], []
    # REST merged_at has whole seconds, and the local clock can lead GitHub: a merge-call up to CLOCK_SLACK seconds
    # after merged_at is the merge (D-11529).
    limit = mev.secs(merged_at) + CLOCK_SLACK
    calls = [r for r in every if r["kind"] == "merge-call" and r["pr"] == pr and r["at"]
             and (mev.secs(r["at"]) or 0) <= limit]
    if not calls:
        return [], ["unavailable: no log"]
    m = max(calls, key=lambda r: (r["at"], r["id"]))
    # The events of 1 command share 1 log line. A release in the command of the merge comes after the merge
    # (`lease check && gh pr merge && lease release`): it is not before the merge, whatever its write order.
    c = sorted((r for r in every if r["source"] == "log" and r["log_file"] == m["log_file"]
                and r["id"] != m["id"]
                and ((r["log_line"] or 0) < (m["log_line"] or 0)
                     or (r["log_line"] == m["log_line"]
                         and not (r["kind"] == "lease-call" and r["detail"] == "release")))), key=_pos)
    found, notes = [], []
    agents = {r["agent_id"] for r in every if r["kind"] == "helper-dispatch" and r["station"] == m["station"]
              and r["pr"] == pr and r["head"] == head and r["agent_id"]}
    if not agents:
        found.append(("incident-no-helper", "no dispatch"))
    elif not any(r["kind"] == "helper-end" and r["agent_id"] in agents and r["result"] == "completed"
                 and _before(r, m) for r in every):
        found.append(("incident-no-helper", "no completion"))
    floor = max((_pos(r) for r in c if r["kind"] in ("compaction", "merge-call")
                 or (r["kind"] == "lease-call" and r["detail"] == "release")), default=(-1, -1))
    missing = []
    for verb, rows in (("take", [r for r in c if r["kind"] == "lease-call" and r["detail"] == "take"]),
                       ("check", [r for r in c if r["kind"] == "lease-call" and r["detail"] == "check"
                                  and _pos(r) > floor])):
        if not rows:
            missing.append(f"no lease {verb}")
        elif not any(r["result"] == "ok" for r in rows):
            notes.append("unavailable: lease result error")
    if missing:
        found.append(("incident-no-lease", ", ".join(missing)))
    version = plugin_version()
    return [{"key": f"incident:{kind}:{pr}:{head}", "kind": kind, "source": "store", "at": merged_at, "pr": pr,
             "head": head, "session": m["session"] or "unavailable", "station": m["station"] or "", "detail": detail,
             "sofa_version": version} for kind, detail in found], sorted(set(notes))


def build_report(con, since, until):
    """The timing split of each merged PR of the window, the counts, the file classes and the incidents (spec
    sections 4 to 6), as a dict."""
    a = argparse.Namespace(since=since, until=until)
    rows = event_rows(con, a)
    every = con.execute("SELECT * FROM merge_events").fetchall()
    scope = incident_scope(con, every)
    gate_rows = [r for r in every if r["kind"] == "gate-call"]
    helpers = helper_spans(every)
    by_agent = {}
    for r in gate_rows:
        by_agent.setdefault(r["agent_id"], []).append(r)
    prs = sorted({r["pr"] for r in rows if r["kind"] == "merge-call" and r["pr"]}
                 | {int(m.group(1)) for r in con.execute(
                     "SELECT id FROM items WHERE id LIKE 'PR-%-merge' AND state IN ('done', 'merged') "
                     "AND updated_at >= ? AND updated_at <= ?", (a.since or "", a.until or "9999"))
                    if (m := re.fullmatch(r"PR-([0-9]+)-merge", r[0]))})
    cycles, notes = [], []
    listed, cause = merged_list(a.since, a.until)
    prs = sorted(set(prs) | listed)
    if cause:
        notes.append({"pr": None, "reason": f"unavailable: REST list read failed ({cause})"})
    dispatch = {r["agent_id"]: (r["pr"], r["head"]) for r in every if r["kind"] == "helper-dispatch"}
    for pr in prs:
        old = con.execute("SELECT at, head, detail FROM merge_events WHERE key = ?", (f"github:merged:{pr}",)).fetchone()
        info, cause = ({"merged_at": old["at"], "head": {"sha": old["head"]}}, None) if old else merged_info(pr)
        if not info:
            notes.append({"pr": pr, "reason": f"unavailable: REST read failed ({cause})"})
            continue
        if not info.get("merged_at"):
            continue
        merged_at = info["merged_at"]
        merged_at = mev.log_time(merged_at) or merged_at
        if (a.since and merged_at < (mev.log_time(a.since) or a.since)) or \
                (a.until and merged_at > (mev.log_time(a.until) or a.until)):
            continue
        head = (info.get("head") or {}).get("sha") or ""
        merged_by = merged_by_of(info, old)
        found, why = incident_check(every, pr, head, merged_at, merged_by, scope)
        notes.extend({"pr": pr, "head": head, "reason": w} for w in why)
        if found:
            insert_events(con, found)
            con.commit()
        if not old:
            insert_events(con, [{"key": f"github:merged:{pr}", "kind": "merged", "source": "github", "at": merged_at,
                                 "pr": pr, "head": head,
                                 "detail": f"merged_by {(info.get('merged_by') or {}).get('login') or ''} "
                                           f"merge_commit {info.get('merge_commit_sha') or ''}"[:300],
                                 "sofa_version": "unavailable"}])
            con.commit()
        # The rows that the report writes (the merged event and the incidents) are no event of the PR: else a
        # second report on the same store finds a start that the first did not find.
        mine = [r for r in every if r["source"] != "github" and not r["kind"].startswith("incident-")
                and (r["pr"] == pr or (r["kind"] == "api-call" and r["pr"] is None and head and r["head"] == head))]
        start, end, spans, marks, clock = pr_cycle(mine, merged_at, head, every)
        for agent, (s, e, hp) in helpers.items():
            if hp == pr:
                spans["helper run"].append((s, e))
                for g in by_agent.get(agent, []):
                    if g["gate"] == "ci-wait" and g["at"]:
                        spans["CI wait"].append((mev.secs(g["at"]), mev.secs(g["end_at"]) if g["end_at"] else None))
        if start is None or end is None:
            notes.append({"pr": pr, "reason": "unavailable: no event of the PR"})
            continue
        if end < start:
            notes.append({"pr": pr, "reason": "unavailable: the first event is after merged_at (negative cycle)"})
            continue
        split = mev.split(start, end, spans)
        if clock:
            split["merge"] = "unavailable: clock"
        if not any(r["kind"] == "merge-call" and r["at"] for r in mine):
            split["merge"] = split["integration"] = "unavailable: no merge-call"
        for k, v in split.items():
            if isinstance(v, (int, float)) and v < 0:
                split[k] = "unavailable: negative span"
        reused = cache_reuse(mine, every, merged_at, head)
        cycles.append({"pr": pr, "head": head, "merged_at": merged_at, "cycle": round(end - start, 3), "split": split,
                       "marks": marks, "reused": reused,
                       **confounders(con, pr, head, mine, every, by_agent, dispatch, start, merged_at)})
    window = [h for h in helpers.values() if h[0] is not None and (not a.since or h[0] >= mev.secs(a.since))
              and (not a.until or h[0] <= mev.secs(a.until))]
    numbers = mev.helper_numbers([(s, e) for s, e, _ in window])
    classes = {}
    for cls in mev.CLASSES + ["queue wait"]:
        vals = [c["split"][cls] for c in cycles if isinstance(c["split"].get(cls), (int, float))]
        classes[cls] = {"median": percentile(vals, 0.5), "p90": percentile(vals, 0.9), "samples": len(vals)}
    starts = {}
    retries = 0
    for r in sorted((r for r in rows if r["kind"] in ("gate-start", "helper-dispatch")), key=lambda r: r["at"] or ""):
        k = (r["kind"], r["pr"], r["head"], r["gate"] if r["kind"] == "gate-start" else "")
        retries += k in starts
        starts[k] = True
    counts = {"retries": retries,
              "uncertain": sum(1 for r in rows if r["kind"] in ("gate-call", "gate-end") and r["result"] == "uncertain"),
              "cache reuse": sum(len(c["reused"]) for c in cycles),
              "pending ci-wait": sum(1 for r in rows if r["kind"] == "gate-call" and r["gate"] == "ci-wait"
                                     and r["result"] == "pending"),
              **numbers}
    incidents = [{k: r[k] for k in ("kind", "pr", "head", "session", "station", "at", "detail")}
                 for r in event_rows(con, argparse.Namespace(since=a.since, until=a.until))
                 if r["kind"].startswith("incident-")]
    return {"since": a.since, "until": a.until, "merges": len(cycles), "classes": classes, "counts": counts,
            "file_classes": file_classes(cycles), "cycles": cycles, "notes": notes, "incidents": incidents}


MEASURES = mev.CLASSES + ["queue wait"]


def confounders(con, pr, head, mine, every, by_agent, dispatch, start, merged_at):
    """The file class and the confounders of 1 merge (spec section 6). A value with no source is `unavailable: ...`."""
    cls, source = None, None
    for agent, (dpr, dhead) in dispatch.items():
        if dpr == pr and dhead == head:
            for g in by_agent.get(agent, []):
                if g["gate"] == "file-class" and (g["detail"] or "").startswith("class "):
                    cls, source = g["detail"].split()[1], "file-class gate"
    if not cls:
        files, cause = pr_files(pr)
        cls, source = (mev.file_class(files), "REST files") if files else (f"unavailable: {cause}", None)
    calls = sorted((r for r in mine if r["kind"] == "merge-call" and r["at"]), key=lambda r: (r["at"], r["id"]))
    m = calls[-1] if calls else None
    ready = sorted(r["at"] for r in mine if r["kind"] == "queue-ready" and r["at"])
    return {"class": cls, "class_source": source,
            "sofa_version": (m["sofa_version"] or "unavailable") if m else "unavailable: no merge-call",
            "claude_version": log_version(m["session"], m["log_file"], m["log_line"]) if m
            else "unavailable: no merge-call",
            "compactions": sum(1 for r in every if m and r["kind"] == "compaction" and r["session"] == m["session"]
                               and r["at"] and start <= mev.secs(r["at"]) <= mev.secs(merged_at))
            if m else "unavailable: no merge-call",
            "refusals": sum(1 for r in calls if r["result"] == "error"),
            "queue_length": queue_length(con, ready[0]) if ready else "unavailable: no queue-ready"}


def file_classes(cycles):
    """The sample count of each file class and the coverage of each measure: the merges with a value, and the
    merges with none, with the reasons."""
    out = {}
    for cls in sorted({c["class"] for c in cycles}):
        mine = [c for c in cycles if c["class"] == cls]
        cover = {}
        for k in MEASURES:
            why = {}
            for c in mine:
                v = c["split"].get(k)
                if not isinstance(v, (int, float)):
                    r = v if isinstance(v, str) else "no value"
                    why[r] = why.get(r, 0) + 1
            cover[k] = {"have": len(mine) - sum(why.values()), "missing": sum(why.values()), "reasons": why}
        out[cls] = {"samples": len(mine), "coverage": cover}
    return out


def print_notes(notes):
    for n in notes:
        print(f"  note: {'PR ' + str(n['pr']) if n.get('pr') else 'report'}: {n['reason']}")


def cmd_merge_report(con, a):
    out = build_report(con, a.since, a.until)
    if a.json:
        print(json.dumps(out, indent=2))
        return
    print(f"merges: {out['merges']}")
    for cls, v in out["classes"].items():
        print(f"  {cls:<12} median {v['median']} s  p90 {v['p90']} s  samples {v['samples']}")
    for k, v in out["counts"].items():
        print(f"  {k}: {v}")
    for cls, v in out["file_classes"].items():
        gaps = "; ".join(f"{k} {c['missing']} ({', '.join(f'{r} {n}' for r, n in c['reasons'].items())})"
                         for k, c in v["coverage"].items() if c["missing"])
        print(f"  class {cls}: samples {v['samples']}" + (f"; missing: {gaps}" if gaps else ""))
    print_notes(out["notes"])
    print(f"incidents: {len(out['incidents'])}")
    for i in out["incidents"]:
        print(f"  {i['kind']}: PR {i['pr']} head {i['head']} session {i['session']} station {i['station']} "
              f"merged {i['at']}: {i['detail']}")


MIN_SAMPLES = 5


def window(text, flag):
    """(T1, T2) of `T1..T2` in the `...Z` form; exit 2 when a time does not parse or T2 is before T1."""
    parts = (text or "").split("..")
    got = [mev.log_time(p if ("T" in p) else p + "T00:00:00Z") if p else None for p in parts]
    if len(parts) != 2 or not all(got):
        raise UsageError(f"{flag}: give T1..T2 with 2 UTC times, for example 2026-12-01T00:00:00Z..2026-12-05T00:00:00Z", 2)
    if got[1] < got[0]:
        raise UsageError(f"{flag}: T2 {got[1]} is before T1 {got[0]}", 2)
    return got


def counted(values):
    out = {}
    for v in values:
        out[str(v)] = out.get(str(v), 0) + 1
    return dict(sorted(out.items()))


def side(con, t1, t2):
    """The report of 1 window for compare, and the cause when the window has no source (`not measured`)."""
    rep = build_report(con, t1, t2)
    first = con.execute("SELECT min(at) FROM merge_events WHERE source != 'github' AND kind NOT LIKE 'incident-%' AND at > ''"
                        ).fetchone()[0]
    none = None if first and first <= t2 else "not measured: no merge event in the window (before the build)"
    cyc = rep["cycles"]
    qs = [c["queue_length"] for c in cyc if isinstance(c["queue_length"], int)]
    comp = [c["compactions"] for c in cyc if isinstance(c["compactions"], int)]
    conf = {"queue_length": percentile(qs, 0.5) if qs else "unavailable: no queue-ready",
            "class_mix": counted(c["class"] for c in cyc),
            "sofa_versions": counted(c["sofa_version"] for c in cyc),
            "claude_versions": counted(c["claude_version"] for c in cyc),
            "compactions_per_merge": round(sum(comp) / len(comp), 3) if comp else "unavailable: no merge-call",
            "refusals": sum(c["refusals"] for c in cyc)}
    if none:
        conf = {k: none for k in conf}
    return rep, none, conf


def cmd_merge_compare(con, a):
    """The medians of 2 windows by file class, with the sample counts and the confounders (spec section 6)."""
    (b1, b2), (a1, a2) = window(a.before, "--before"), window(a.after, "--after")
    (rb, nb, cb), (ra, na, ca) = side(con, b1, b2), side(con, a1, a2)
    classes = {}
    for cls in sorted({c["class"] for c in rb["cycles"]} | {c["class"] for c in ra["cycles"]}):
        sb = [c for c in rb["cycles"] if c["class"] == cls]
        sa = [c for c in ra["cycles"] if c["class"] == cls]
        change = {}
        for k in MEASURES:
            vb = [c["split"][k] for c in sb if isinstance(c["split"].get(k), (int, float))]
            va = [c["split"][k] for c in sa if isinstance(c["split"].get(k), (int, float))]
            if nb or na:
                change[k] = nb or na
            elif len(vb) < MIN_SAMPLES or len(va) < MIN_SAMPLES:
                change[k] = f"not measured: fewer than {MIN_SAMPLES} samples ({len(vb)} before, {len(va)} after)"
            else:
                change[k] = {"before": percentile(vb, 0.5), "after": percentile(va, 0.5),
                             "change": round(percentile(va, 0.5) - percentile(vb, 0.5), 3)}
        classes[cls] = {"samples": {"before": len(sb), "after": len(sa)}, "median": change}
    out = {"before": {"since": b1, "until": b2, "merges": rb["merges"], "confounders": cb, "notes": rb["notes"]},
           "after": {"since": a1, "until": a2, "merges": ra["merges"], "confounders": ca, "notes": ra["notes"]},
           "classes": classes}
    if a.json:
        print(json.dumps(out, indent=2))
        return
    for name in ("before", "after"):
        o = out[name]
        print(f"{name} {o['since']}..{o['until']}: merges {o['merges']}")
        for k, v in o["confounders"].items():
            print(f"  {k}: {v}")
        print_notes(o["notes"])
    for cls, v in classes.items():
        print(f"class {cls}: samples {v['samples']['before']} before, {v['samples']['after']} after")
        for k, m in v["median"].items():
            if isinstance(m, dict):
                print(f"  {k:<12} median {m['before']} s -> {m['after']} s, change {m['change']} s")
            else:
                print(f"  {k:<12} note: {m}")


def plugin_version():
    """The version of the plugin.json beside this script, else `unavailable` (spec PLAN-STORY-972, section 1)."""
    try:
        data = json.loads((Path(__file__).resolve().parent.parent / ".claude-plugin" / "plugin.json").read_text())
        return str(data.get("version") or "unavailable")
    except (OSError, ValueError, AttributeError):
        return "unavailable"


def event_at(a):
    """The time of a store merge event: the milliseconds of now, else the --at value in the event form."""
    return getattr(a, "event_at", None) or mev.log_time(a.at)


def store_event(a, kind, key, **fields):
    """Append 1 merge event after the commit of the command, in its own transaction (PLAN-STORY-972, section 2).

    Telemetry only: a failure writes 1 stderr line and changes neither the exit code nor stdout."""
    try:
        row = dict(fields, key=key, kind=kind, source="store", at=event_at(a), sofa_version=plugin_version())
        cols = [c for c in mev.COLUMNS if c in row]
        ev = sqlite3.connect(a.db_path, timeout=1)
        try:
            ev.execute(f"INSERT OR IGNORE INTO merge_events ({', '.join(cols)}, recorded_at) "
                       f"VALUES ({', '.join('?' for _ in cols)}, ?)", [row[c] for c in cols] + [now_iso()])
            ev.commit()
        finally:
            ev.close()
    except Exception as e:  # noqa: BLE001 - the event is telemetry, the command result stands
        print(f"merge events: {type(e).__name__}: {str(e)[:120]}; no event", file=sys.stderr)


def gate_event(a, kind, verb, key, caller, generation, result):
    pr, head, gate, inputs, script_version = key
    try:
        base = json.loads(inputs).get("B_c", "")
    except (ValueError, AttributeError):
        base = ""
    ident = hashlib.sha256(f"{inputs}\n{script_version}".encode()).hexdigest()
    store_event(a, kind, f"store:gate:{pr}:{head}:{gate}:{ident}:{verb}:{event_at(a)}", pr=pr, head=head,
                base=base if isinstance(base, str) else "", gate=gate, result=result, holder=holder_text(*caller),
                lease_generation=generation)


def cmd_lease_take(con, a):
    ttl = parse_ttl(a.ttl)
    if not a.station.strip():
        raise UsageError("--station is empty; no change", code=2)
    caller = lease_caller()  # the ps calls run before the write lock
    states = {h: process_state(*h) for h in lease_holders(con) if not is_caller(*h, caller)}
    con.execute("BEGIN IMMEDIATE")  # the compare-and-set: the read and the write under 1 write lock
    try:
        row = lease_row(con)
        mine = is_holder(row, caller)
        state = GONE if row is None else states.get(holder_of(row), UNKNOWN)
        free = not lease_live(row, a.at) or state == GONE
        if not (mine or free):
            con.rollback()
            if state == UNKNOWN:
                raise UsageError("lease take: the state of the holder of the merge lease is unknown (station "
                                 f"{row['station']}, generation {row['generation']}, until {row['expires_at']}); "
                                 "no change", code=3)
            raise UsageError(f"lease take: the merge lease is held by station {row['station']} (generation "
                             f"{row['generation']}) until {row['expires_at']}; no change", code=3)
        generation = row["generation"] if (mine and row is not None) else (row["generation"] + 1 if row else 1)
        expires = iso_after(a.at, ttl)
        if not (mine and lease_live(row, a.at)):
            end_prep(con)  # a new hold starts with no next PR, also when the generation stays
        con.execute("INSERT INTO merge_lease (id, holder_pid, holder_start, station, generation, expires_at) "
                    "VALUES (1, ?, ?, ?, ?, ?) ON CONFLICT(id) DO UPDATE SET holder_pid = excluded.holder_pid, "
                    "holder_start = excluded.holder_start, station = excluded.station, "
                    "generation = excluded.generation, expires_at = excluded.expires_at",
                    (caller[0], caller[1], a.station, generation, expires))
        # Only rows of gone processes go away (D-10393); the row of a live or unknown process stays, also of an old holder.
        for (pid, start, taken_at), answer in states.items():
            if answer == GONE:
                con.execute("DELETE FROM merge_lease_holders WHERE holder_pid = ? AND holder_start = ? AND taken_at = ?",
                            (pid, start, taken_at))
        con.execute("INSERT INTO merge_lease_holders (holder_pid, holder_start, station, generation, taken_at) "
                    "VALUES (?, ?, ?, ?, ?) ON CONFLICT(holder_pid, holder_start) DO UPDATE SET "
                    "station = excluded.station, generation = excluded.generation, taken_at = excluded.taken_at",
                    (caller[0], caller[1], a.station, generation, a.at))
        con.commit()
    except BaseException:
        if con.in_transaction:
            con.rollback()
        raise
    store_event(a, "lease-take", f"store:lease:take:{holder_text(*caller)}:{generation}:{event_at(a)}",
                holder=holder_text(*caller), station=a.station, lease_generation=generation,
                detail=f"expires_at {expires}")
    print(f"generation {generation} expires {expires}")


def held_lease(con, caller, verb):
    """The lease row when the caller holds it; else refuse with exit 3. Runs inside BEGIN IMMEDIATE."""
    row = lease_row(con)
    if not is_holder(row, caller):
        raise UsageError(f"lease {verb}: this process does not hold the merge lease; no change", code=3)
    return row, caller


def cmd_lease_renew(con, a):
    ttl = parse_ttl(a.ttl)
    caller = lease_caller()  # the ps calls run before the write lock
    con.execute("BEGIN IMMEDIATE")
    try:
        row, _ = held_lease(con, caller, "renew")
        expires = iso_after(a.at, ttl)
        if not lease_live(row, a.at):
            end_prep(con)  # the hold had a gap, so the record of the next PR goes
        con.execute("UPDATE merge_lease SET expires_at = ? WHERE id = 1", (expires,))
        con.commit()
    except BaseException:
        if con.in_transaction:
            con.rollback()
        raise
    print(f"generation {row['generation']} expires {expires}")


def lease_check_reason(con, at, caller):
    """None when the caller holds a live merge lease of its own generation; else the reason."""
    row = lease_row(con)
    if not is_holder(row, caller):
        return "this process does not hold the merge lease"
    # 1 process can have a row of the old form and a row of the new form (PLAN-STORY-1316): the highest generation counts.
    own = [h["generation"] for h in con.execute("SELECT holder_pid, holder_start, taken_at, generation FROM "
                                                "merge_lease_holders WHERE holder_pid = ?", (caller[0],))
           if is_caller(h["holder_pid"], h["holder_start"], h["taken_at"], caller)]
    if not own or max(own) != row["generation"]:
        return "the generation of the merge lease changed"
    if not lease_live(row, at):
        return f"the merge lease expired at {row['expires_at']}"
    return None


def cmd_lease_check(con, a):
    caller = lease_caller()
    reason = lease_check_reason(con, a.at, caller)
    if reason is not None:
        raise UsageError(f"lease check: {reason}", code=3)
    print(f"generation {lease_row(con)['generation']} ok")


def cmd_lease_release(con, a):
    caller = lease_caller()  # the ps calls run before the write lock
    con.execute("BEGIN IMMEDIATE")
    try:
        row, _ = held_lease(con, caller, "release")
        # The holder and its row of merge_lease_holders stay, so the hook still guards the helpers of the process.
        con.execute("UPDATE merge_lease SET expires_at = ? WHERE id = 1", (a.at,))
        end_prep(con)  # a merger that released the merge lease leaves no next PR
        con.commit()
    except BaseException:
        if con.in_transaction:
            con.rollback()
        raise
    store_event(a, "lease-release", f"store:lease:release:{holder_text(*caller)}:{row['generation']}:{event_at(a)}",
                holder=holder_text(*caller), station=row["station"], lease_generation=row["generation"],
                detail=f"expires_at {a.at}")
    print("released")


def cmd_lease_show(con, a):
    caller = None
    try:
        caller = lease_caller()
    except CallerUnknown:
        caller = UNKNOWN
    except UsageError:
        pass
    out = lease_report(lease_row(con), a.at, caller)
    holders = [dict(r) for r in con.execute("SELECT holder_pid, holder_start, station, generation, taken_at "
                                            "FROM merge_lease_holders ORDER BY taken_at")]
    for h in holders:
        h["alive"] = {RUNS: True, GONE: False, UNKNOWN: None}[process_state(*holder_of(h))]
    out["holders"] = holders
    print(json.dumps(out, indent=2 if not a.json else None, sort_keys=True))


# --- the next PR in merge order (PLAN-STORY-1075, building-blocks-43) ---
# The merger names the 1 PR that comes after the PR that it merges now, so the author station of that PR can prepare
# it. The record is the kv row PREP_KEY, a JSON object with the keys of PREP_FIELDS, `generation` (the generation of
# the merge lease at the write) and `at`. Only the holder of the live merge lease writes it (`prep name`) and deletes
# it (`prep clear`); `kv set` refuses the key. A record is valid only while the same hold of the merge lease lasts:
# the merge lease is live, its generation is the generation of the record, and its holder process runs. `lease take`
# (a new hold), `lease renew` after an expiry and `lease release` delete the record, because a later take by the same
# process keeps the generation. They keep the 3 values `pr`, `ahead` and `ahead_head` in the kv row PREP_LAST_KEY, so
# the next `prep name` or `prep clear` can still print the record that it replaces (the line `was`). That row is no
# record: no reader shows it. The merge lease is a guard of the factory, not a security boundary: the gates
# `prepared` and `foreign-merge` read no value of this record.
# A changed record does not say that a prep is dead: in the normal case the record changes because the PR ahead
# merged. `prep life` holds the 1 rule that says if a prep is live or dead (the spec amendment of 2026-12-12).
PREP_KEY = "merge.next"
PREP_LAST_KEY = "merge.last"
PREP_FIELDS = ("pr", "ahead", "ahead_head", "main")
PREP_WAS = ("pr", "ahead", "ahead_head")
_PREP_PR = re.compile(r"[1-9][0-9]{0,8}")


def keep_prep(con, old, shown=False):
    """Delete the record of the next PR, and keep the 3 values OLD in `merge.last` for the next `was` line. SHOWN:
    `prep clear` printed them already. The caller commits."""
    value = {k: old[k] for k in PREP_WAS}
    if shown:
        value["shown"] = True
    con.execute("INSERT INTO kv (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (PREP_LAST_KEY, dump(value)))
    con.execute("DELETE FROM kv WHERE key = ?", (PREP_KEY,))


def end_prep(con):
    """A change of the merge lease ends the record: delete it, and keep its 3 values for the next `was` line. With
    no record, the kept values of an older hold stay. The caller commits."""
    old = prep_stored(con)
    if old is not None:
        keep_prep(con, old)
    con.execute("DELETE FROM kv WHERE key = ?", (PREP_KEY,))


def prep_before(con):
    """(the 3 values that the next write replaces, shown). The values: of the stored record, else the kept values of
    a record that a change of the merge lease or a `prep clear` ended, else None. SHOWN is true when a `prep clear`
    printed the kept values already. Kept values of another form are no values."""
    old = prep_stored(con)
    if old is not None:
        return {k: old[k] for k in PREP_WAS}, False
    row = con.execute("SELECT value FROM kv WHERE key = ?", (PREP_LAST_KEY,)).fetchone()
    try:
        rec = json.loads(row["value"]) if row is not None else None
    except (TypeError, ValueError):
        return None, False
    if not isinstance(rec, dict) or set(rec) - {"shown"} != set(PREP_WAS) or rec.get("shown", True) is not True:
        return None, False
    numbers = all(type(rec[k]) is int and rec[k] > 0 for k in ("pr", "ahead"))
    if not (numbers and isinstance(rec["ahead_head"], str) and _HEAD.fullmatch(rec["ahead_head"])):
        return None, False
    return {k: rec[k] for k in PREP_WAS}, "shown" in rec


def prep_was(old):
    return f"was {old['pr']} {old['ahead']} {old['ahead_head']}"


def prep_number(a, flag, text, tail="no change"):
    """A PR number: 1 to 9 ASCII digits with no zero at the start (exit 2 else). `02` is not the text of a PR number,
    and a reader compares the text."""
    if not _PREP_PR.fullmatch(text or ""):
        raise UsageError(f"prep {a.sub}: {flag} is not a PR number; {tail}", 2)
    return int(text)


def prep_commit(a, flag, text):
    """A full commit id: 40 lower case hex characters (exit 2 else). A short id or a ref name is refused, because a
    reader compares the text."""
    if not _HEAD.fullmatch(text or ""):
        raise UsageError(f"prep {a.sub}: {flag} is not a commit of 40 hex characters; no change", 2)
    return text


def prep_stored(con):
    """The stored record as a dict, or None when there is no row or the row does not have the form of a record. A
    row of another form is no record: a reader never shows it."""
    row = con.execute("SELECT value FROM kv WHERE key = ?", (PREP_KEY,)).fetchone()
    if row is None:
        return None
    try:
        rec = json.loads(row["value"])
    except (TypeError, ValueError):
        return None
    if not isinstance(rec, dict) or set(rec) != {*PREP_FIELDS, "generation", "at"}:
        return None
    numbers = all(type(rec[k]) is int and rec[k] > 0 for k in ("pr", "ahead", "generation"))
    commits = all(isinstance(rec[k], str) and _HEAD.fullmatch(rec[k]) for k in ("ahead_head", "main"))
    return rec if numbers and commits and isinstance(rec["at"], str) and rec["pr"] != rec["ahead"] else None


def prep_valid(con, at):
    """The record when it is valid, else None. Valid: the merge lease is live at AT, its generation is the generation
    of the record, and the holder process of the merge lease runs or is unknown. A reader does not need a claude process above
    it, so each session and each script can read."""
    rec = prep_stored(con)
    row = lease_row(con)
    if rec is None or row is None or not lease_live(row, at) or row["generation"] != rec["generation"]:
        return None
    return rec if process_state(*holder_of(row)) != GONE else None


def prep_text(rec):
    return f"next {rec['pr']} ahead {rec['ahead']} ahead_head {rec['ahead_head']} main {rec['main']}"


def cmd_prep_name(con, a):
    """`prep name --pr N --ahead M --ahead-head C --main C`: write the record of the next PR. Only the process that
    holds the live merge lease of its generation (the check of `lease check`), else exit 3 and no write. The check
    and the write run under 1 write lock. The same 4 values under the same generation: no write, also not of `at`,
    and it prints `unchanged`. Else it writes the record. It prints `updated` when only the main commit changed in
    the same hold (the next PR, the PR ahead and its head are the same, so the author needs no new TASK), else
    `named`. When the record before it named another next PR, another PR ahead or another head ahead, a second line
    `was <n> <m> <old head>` gives its 3 values, also for a record that a change of the merge lease ended. The line
    does not say that the old prep is dead: the caller asks `prep life`."""
    new = {"pr": prep_number(a, "--pr", a.pr), "ahead": prep_number(a, "--ahead", a.ahead),
           "ahead_head": prep_commit(a, "--ahead-head", a.ahead_head), "main": prep_commit(a, "--main", a.main)}
    if new["pr"] == new["ahead"]:
        raise UsageError("prep name: --pr and --ahead are the same PR; no change", 2)
    try:
        caller = lease_caller()  # the ps calls run before the write lock
    except UsageError as e:
        raise UsageError(f"prep name: {e}", 3) from None
    con.execute("BEGIN IMMEDIATE")
    try:
        reason = lease_check_reason(con, a.at, caller)
        if reason is not None:
            raise UsageError(f"prep name: {reason}; no change", 3)
        generation = lease_row(con)["generation"]
        old = prep_stored(con)
        before = prep_before(con)[0]
        hold = old is not None and old["generation"] == generation
        same = hold and all(old[k] == new[k] for k in PREP_FIELDS)
        moved = hold and not same and all(old[k] == new[k] for k in PREP_WAS)
        if not same:
            con.execute("INSERT INTO kv (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = "
                        "excluded.value", (PREP_KEY, dump({**new, "generation": generation, "at": a.at})))
            con.execute("DELETE FROM kv WHERE key = ?", (PREP_LAST_KEY,))
        con.commit()
    except BaseException:
        if con.in_transaction:
            con.rollback()
        raise
    print("unchanged" if same else "updated" if moved else "named")
    if not same and before is not None and any(before[k] != new[k] for k in PREP_WAS):
        print(prep_was(before))


def cmd_prep_clear(con, a):
    """`prep clear`: delete the record. Only the holder of the live merge lease (exit 3 else, no change). It prints
    `cleared`, and a second line `was <n> <m> <old head>` when a record was there, also a record that a change of
    the merge lease ended. It prints that line 1 time, and it keeps the 3 values: a later `prep name` with another
    next PR, another PR ahead or another head ahead prints the line again, because the old prep can be dead only
    then."""
    try:
        caller = lease_caller()
    except UsageError as e:
        raise UsageError(f"prep clear: {e}", 3) from None
    con.execute("BEGIN IMMEDIATE")
    try:
        reason = lease_check_reason(con, a.at, caller)
        if reason is not None:
            raise UsageError(f"prep clear: {reason}; no change", 3)
        old, shown = prep_before(con)
        if old is None:
            con.execute("DELETE FROM kv WHERE key IN (?, ?)", (PREP_KEY, PREP_LAST_KEY))
        else:
            keep_prep(con, old, shown=True)
        con.commit()
    except BaseException:
        if con.in_transaction:
            con.rollback()
        raise
    print("cleared")
    if old is not None and not shown:
        print(prep_was(old))


def cmd_prep_show(con, a):
    """`prep show [--json]`: print the valid record and exit 0, else print `none` and exit 1 (a read command)."""
    rec = prep_valid(con, a.at)
    if rec is None:
        print("none")
        raise Quiet("", code=1)
    print(dump(rec) if a.json else prep_text(rec))


def cmd_prep_check(con, a):
    """`prep check --pr N --ahead-head C`: exit 0 and `ok` only when the valid record names PR N with the head C of
    the PR ahead. A `--pr` that is not a PR number exits 2. Each other state, also a bad head, exits 3: the caller
    pushes only on exit 0."""
    pr = prep_number(a, "--pr", a.pr, "do not push")
    rec = prep_valid(con, a.at)
    if rec is None or rec["pr"] != pr or rec["ahead_head"] != a.ahead_head:
        raise UsageError(f"prep check: PR {pr} is not the next PR with this head ahead; do not push", 3)
    print("ok")


def cmd_prep_life(con, a):
    """`prep life --pr N --ahead-head C --state S --merged M --head C2`: the 1 rule that says if the prep of PR N on
    the head C of the PR ahead is live or dead (a read command). S, M and C2 are the state, the merged value and the
    head of the PR ahead now, from 1 REST read of the caller. Live in 2 cases only, exit 0: `live merged` (the PR
    ahead is merged, and its head is C), and `live open` (the PR ahead is open with the head C, and no valid record
    names another next PR or another head ahead). Each other case prints `dead: <cause>` and exits 1. A bad value
    exits 2 and prints no answer. With no valid record (the merge lease changed, or the merger stopped) an open PR
    ahead with the head C is `live open`: a gap of the merge lease changes no PR, and the next `prep name` prints the
    `was` line when the order changed in that time. A live prep is a candidate only: the gate `prepared` decides the
    merge from the parents in git."""
    pr = prep_number(a, "--pr", a.pr, "no answer")
    for flag, text in (("--ahead-head", a.ahead_head), ("--head", a.head)):
        if not _HEAD.fullmatch(text or ""):
            raise UsageError(f"prep life: {flag} is not a commit of 40 hex characters; no answer", 2)
    if (a.state, a.merged) not in (("open", "false"), ("closed", "false"), ("closed", "true")):
        raise UsageError("prep life: --state and --merged are not open false, closed false or closed true; no answer",
                         2)
    if a.merged == "true":
        cause = None if a.head == a.ahead_head else "the PR ahead merged at another head"
        word = "merged"
    elif a.state == "closed":
        cause = "the PR ahead is closed and not merged"
    elif a.head != a.ahead_head:
        cause = "the PR ahead has another head"
    else:
        rec = prep_valid(con, a.at)
        other = rec is not None and (rec["pr"] != pr or rec["ahead_head"] != a.ahead_head)
        cause = f"the record names another next PR or another head, not PR {pr} with this head" if other else None
        word = "open"
    if cause is not None:
        print(f"dead: {cause}")
        raise Quiet("", code=1)
    print(f"live {word}")


def gate_key(a):
    try:
        pr = int(a.pr)
    except ValueError:
        pr = 0
    if pr <= 0:
        raise UsageError("--pr is not a PR number; no change", code=2)
    if not _HEAD.fullmatch(a.head or ""):
        raise UsageError("--head is not a commit of 40 lowercase hex characters; no change", code=2)
    if not _GATE_NAME.fullmatch(a.gate or ""):
        raise UsageError("--gate is not a gate name (a-z, 0-9 and -); no change", code=2)
    try:
        inputs = json.loads(a.inputs)
    except ValueError:
        raise UsageError("--inputs is not JSON; no change", code=2) from None
    if not isinstance(inputs, dict):
        raise UsageError("--inputs is not a JSON object; no change", code=2)
    if not (a.script_version or "").strip() or "\n" in a.script_version:
        raise UsageError("--script-version is empty or has a new line; no change", code=2)
    # 1 text for 1 value, so the key match does not depend on the order or the spaces of the JSON.
    return pr, a.head, a.gate, json.dumps(inputs, sort_keys=True, separators=(",", ":")), a.script_version


GATE_KEY_SQL = "pr = ? AND head = ? AND gate = ? AND inputs = ? AND script_version = ?"


def cmd_gate_start(con, a):
    key = gate_key(a)
    caller = lease_caller()
    con.execute("BEGIN IMMEDIATE")
    try:
        reason = lease_check_reason(con, a.at, caller)
        if reason is not None:
            raise UsageError(f"gate start: {reason}; no change", code=3)
        generation = lease_row(con)["generation"]
        con.execute(f"DELETE FROM gate_results WHERE {GATE_KEY_SQL}", key)
        con.execute("INSERT INTO gate_results (pr, head, gate, inputs, script_version, result, detail, started_at, "
                    "ended_at, holder, lease_generation) VALUES (?, ?, ?, ?, ?, 'started', '', ?, NULL, ?, ?)",
                    (*key, a.at, holder_text(*caller), generation))
        con.commit()
    except BaseException:
        if con.in_transaction:
            con.rollback()
        raise
    gate_event(a, "gate-start", "start", key, caller, generation, "")
    print("started")


def started_by(row, pid, start):
    """True when the process PID with the start time START wrote the gate row ROW (`holder` is `<pid>@<start>`)."""
    holder, _, stored = str(row["holder"]).partition("@")
    return holder == str(pid) and same_start(stored, start, row["started_at"])


def gate_runs(row, lease, start):
    """True when the holder of LEASE runs or is unknown, and it wrote the started gate row ROW in the generation of LEASE.
    START is `process_start` of the holder, from the caller, so a reader of many rows runs `ps` 1 time (the Board)."""
    if row["lease_generation"] != lease["generation"]:
        return False
    if start is None:  # gone or unknown, as in `process_state`: with no start time, the process ID and the generation tell
        return str(row["holder"]).startswith(f"{lease['holder_pid']}@") and pid_exists(lease["holder_pid"])
    return (started_by(row, lease["holder_pid"], start)
            and same_start(lease["holder_start"], start, lease["taken_at"]))


def cmd_gate_end(con, a):
    key = gate_key(a)
    detail = a.detail or ""
    if len(detail) > 300 or re.search(r"[\x00-\x1f\x7f]", detail):
        raise UsageError("--detail is over 300 characters or holds a control character or a new line; no change",
                         code=2)
    if _SECRET.search(detail):
        raise UsageError("--detail looks like it holds a secret; no change", code=2)
    caller = lease_caller()
    con.execute("BEGIN IMMEDIATE")
    try:
        row = con.execute(f"SELECT result, holder, started_at, lease_generation FROM gate_results WHERE {GATE_KEY_SQL}",
                          key).fetchone()
        if row is None:
            raise UsageError("gate end: no started row for this key; no change", code=3)
        if not started_by(row, *caller):
            raise UsageError("gate end: the row was started by another holder; no change", code=3)
        if row["result"] != "started":
            raise UsageError(f"gate end: the row already ended ({row['result']}); no change", code=3)
        con.execute(f"UPDATE gate_results SET result = ?, detail = ?, ended_at = ? WHERE {GATE_KEY_SQL}",
                    (a.result, detail, a.at, *key))
        con.commit()
    except BaseException:
        if con.in_transaction:
            con.rollback()
        raise
    gate_event(a, "gate-end", "end", key, caller, row["lease_generation"], a.result)
    print(a.result)


def gate_state(con, row, at):
    """The word of a row: pass, fail, uncertain (ended rows), running (a started row of the live or unknown
    holder and its generation), unfinished (any other started row: never a pass), or none."""
    if row is None:
        return "none"
    if row["result"] in GATE_RESULTS and row["ended_at"]:
        return row["result"]
    lease = lease_row(con)
    if (row["result"] == "started" and lease is not None and lease_live(lease, at)
            and gate_runs(row, lease, process_start(lease["holder_pid"]))):
        return "running"
    return "unfinished"


def cmd_gate_get(con, a):
    key = gate_key(a)
    row = con.execute(f"SELECT * FROM gate_results WHERE {GATE_KEY_SQL}", key).fetchone()
    word = gate_state(con, row, a.at)
    if a.json:
        out = {"state": word}
        if row is not None:
            out.update({k: row[k] for k in ("pr", "head", "gate", "inputs", "script_version", "result", "detail",
                                              "started_at", "ended_at", "holder", "lease_generation")})
        print(json.dumps(out, sort_keys=True))
    else:
        print(word)
    # Exit 0 only for a valid pass: an ended pass of this exact key.
    if word != "pass":
        raise Quiet("", code=1)


# --- snapshot ---
# `snapshot take` writes 1 versioned, scrubbed JSON snapshot of the line (STORY-443). Each view of the
# floor reads this and nothing else, so no view can leak a value that it did not get.
#
# How a later story adds data and keeps SCHEMA_VERSION at 1: it adds a new top-level section or a new field of
# a row, with its form, to SNAPSHOT_FIELDS (or RULE_FIELDS, for a field of a rule set), and 1 new key or field
# of `build_snapshot`. A story that removes or renames a key, or changes the meaning or the type of a value,
# adds 1 to SCHEMA_VERSION. A reader ignores a key that it does not know, and a reader that gets a higher
# number, or a number below 1, judges nothing in that line (`unknown schema <n>`).

SCHEMA_VERSION = 1
FLOOR_CONFIG = os.path.join(".claude", "sofa-floor.json")
FLOOR_MAX_BYTES = 262144
FLOOR_SETS = ["health", "streams", "prices"]

_NAME = re.compile(r"[a-z0-9][a-z0-9._-]{0,63}")
_ROLE = re.compile(r"[a-z][a-z0-9-]{0,39}")
_MODEL = re.compile(r"[a-z0-9][a-z0-9.\[\]-]{0,63}")
_STATE = re.compile(r"[a-z][a-z _-]{0,31}")
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,79}")
_TIME = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z")
_PR = re.compile(r"[0-9]{1,9}")
# A text of a card in the snapshot (STORY-458): no control character other than a new line or a tab.
_CARD_TEXT = re.compile(r"[^\x00-\x08\x0b-\x1f\x7f]{1,2000}")
# The reason of a held work order in the snapshot (STORY-511): 1 line, no control character. hide_card_texts cuts it.
_WAITS_TEXT = re.compile(r"[^\x00-\x1f\x7f]+")
_UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", re.IGNORECASE)
_LEVEL, _CONFIDENCE = set(DECISION_LEVELS), set(DECISION_CONFIDENCES)
_REVERSIBILITY, _VISIBILITY = set(DECISION_REVERSIBILITIES), set(DECISION_VISIBILITIES)

# A section of the snapshot: the query of cmd_report, and each field that may go into it with its form (a regex,
# fullmatch, or a set of words). The field `stage` of `items` is not a column: build_snapshot computes it from
# STATE_STAGES. A field that is not here goes nowhere: only a list of allowed fields is safe,
# because the free-text columns (waits_for, summary) and the person columns (decided_by, by_whom) hold any text.
SNAPSHOT_FIELDS: dict[str, tuple[str, dict]] = {
    "sessions": ("SELECT * FROM sessions ORDER BY name", {
        "name": _NAME, "role": _ROLE, "model": _MODEL, "state": _STATE, "item": _ID,
        "since": _TIME, "last_heartbeat": _TIME, "free_since": _TIME}),
    "items": ("SELECT * FROM items ORDER BY id", {
        "id": _ID, "state": _STATE, "pr": _PR, "session": _NAME,
        "picked_up_at": _TIME, "released_at": _TIME, "updated_at": _TIME,
        "left_over_at": _TIME, "stage": set(STAGES), "work_type": set(WORK_TYPES),
        "waits_on_kind": set(WAITS_KINDS.values()), "waits_on": _ID, "summary": _SUMMARY,
        "waits_for": _WAITS_TEXT}),
    "open_asks": ("SELECT a.*, n.at AS acknowledged_at FROM asks a LEFT JOIN need_acks n ON n.need = a.id "
                  "WHERE a.closed_at IS NULL ORDER BY a.opened_at", {
        "id": _ID, "story": _ID, "priority": _STATE, "opened_at": _TIME, "acknowledged_at": _TIME,
        "question": _CARD_TEXT, "reason": _CARD_TEXT, "channel": {"slack", "teams", "generic", "claude"}}),
    "decisions_24h": (f"SELECT * FROM {DECISIONS_SHOWN} WHERE at >= ? ORDER BY at", {
        "id": _ID, "story": _ID, "level": _LEVEL, "confidence": _CONFIDENCE,
        "reversibility": _REVERSIBILITY, "visibility": _VISIBILITY, "at": _TIME, "vetoed_at": _TIME}),
}
# The fields of each rule set that may go into the key `rules`. The story that owns a field adds it here with its
# form (D-7032, CONSTRAINT-01). `health.snapshot_max_age_seconds` (STORY-444, D-7199) is the age in seconds after
# which a reader marks the snapshot of a line as old: a whole number from 60 to 86400.
SNAPSHOT_MAX_AGE = range(60, 86401)


class MapForm:
    """The form of a JSON object: each key has the regex KEY (fullmatch), and each value is a word of the set VALUE.
    `Scrubber.value` keeps each entry of that form and counts each other entry (STORY-519, row 9)."""

    def __init__(self, key, value):
        self.key, self.value = key, value


# The streams of DECISION-06, item 4, and the form of the 2 maps of `rules.streams` (STORY-519, row 9).
STREAMS = {"product", "quality", "operations"}
RULE_FIELDS: dict[str, dict] = {name: {} for name in FLOOR_SETS}
RULE_FIELDS["health"]["snapshot_max_age_seconds"] = SNAPSHOT_MAX_AGE
# STORY-603: the hours with no landed change after which a stream is stalled (the owner, 2026-11-15: 6). A value of the
# wrong type or out of range stops the read of the file with exit 1 (Done when 2), so it is in STRICT_FIELDS too.
STREAM_STALL = range(1, 721)
STREAM_STALL_DEFAULT = 6
RULE_FIELDS["health"]["stream_stall_h"] = STREAM_STALL
class Between:
    """The form of a number from LO to HI, with or without a fraction (STORY-455). A boolean is no number."""

    def __init__(self, lo, hi):
        self.lo, self.hi = lo, hi

    def __contains__(self, value):
        return type(value) in (int, float) and self.lo <= value <= self.hi


class PriceTable:
    """The form of `prices.models` (STORY-454): a JSON object of model name -> object of prices in USD per million
    tokens (`input`, `output`, `cache_read`, and the optional `long_context_threshold` in tokens and
    `long_context_factor`). Scrubber.value keeps each good entry and counts each other entry."""
    FIELDS = {"input": Between(0, 10000), "output": Between(0, 10000), "cache_read": Between(0, 10000)}
    OPTIONAL = {"long_context_threshold": range(1, 100000001), "long_context_factor": Between(1, 10),
                "cache_write_5m": Between(0, 10000), "cache_write_1h": Between(0, 10000),
                "fast_factor": Between(1, 10)}  # PLAN-STORY-670: the fast mode price / the standard price

    def keep(self, name, entry):
        if not (isinstance(name, str) and _MODEL.fullmatch(name) and isinstance(entry, dict)):
            return None
        if any(entry.get(k) not in form for k, form in self.FIELDS.items()):
            return None
        if any(k not in self.FIELDS and k not in self.OPTIONAL for k in entry):
            return None
        for k, form in self.OPTIONAL.items():
            if k in entry and not (entry[k] in form if isinstance(form, Between) else
                                   (type(entry[k]) is int and entry[k] in form)):
                return None
        return dict(entry)


class PeopleList:
    """The form of `prices.people` (STORY-454, DECISION-13): a list of FTE line items of the factory, each with `role`
    (a text of 1 to 80 characters), `count` (1 to 50), `share` (0 to 100, in %, with at most 1 decimal) and
    `hourly_rate` (USD, 0 to 1000). The optional keys give the source of the rate: `basis` (contract, salary or
    loaded), `as_of` (the date of the rate), `rate_low` and `rate_high` (the range of the rate, USD, 0 to 1000, low <=
    rate <= high), `source` (an https URL with no user, query or fragment) and `weekly_hours` (1 to 80: the hours of
    this line, in place of `prices.weekly_hours`). Scrubber.value keeps each good entry and counts each other entry;
    `floor check` refuses the file at the first bad entry, with the rule (`problem`)."""
    REQUIRED = ("role", "count", "share", "hourly_rate")
    OPTIONAL = ("basis", "as_of", "rate_low", "rate_high", "source", "weekly_hours")
    BASES = ("contract", "salary", "loaded")
    SHAPE = (f"keys {', '.join(REQUIRED)} (optional: {', '.join(OPTIONAL)})")
    RULES = {"role": "role is not 1 to 80 characters of letters, digits, space and ():,.- that start with a letter",
             "count": "count is not a whole number from 1 to 50",
             "share": "share is not a number from 0 to 100 with at most 1 decimal",
             "hourly_rate": "hourly_rate is not a number from 0 to 1000",
             "basis": f"basis is not 1 of {', '.join(BASES)}",
             "as_of": "as_of is not a date in the form YYYY-MM-DD",
             "rate_low": "rate_low is not a number from 0 to 1000",
             "rate_high": "rate_high is not a number from 0 to 1000",
             "source": "source is not an https URL of at most 300 characters with no user, query or fragment",
             "weekly_hours": "weekly_hours is not a whole number from 1 to 80",
             "range": "the rates are not in the order rate_low <= hourly_rate <= rate_high"}

    def problem(self, entry):
        """The rule that ENTRY breaks, as words of the script (no value or key of the file, STORY-488), or None."""
        if not isinstance(entry, dict) or not set(self.REQUIRED) <= set(entry) <= set(self.REQUIRED + self.OPTIONAL):
            return f"is not a person line: {self.SHAPE}"
        checks = {"role": isinstance(entry["role"], str) and _PEOPLE_ROLE.fullmatch(entry["role"]),
                  "count": type(entry["count"]) is int and 1 <= entry["count"] <= 50,
                  "share": entry["share"] in Between(0, 100) and round(entry["share"], 1) == entry["share"],
                  "hourly_rate": entry["hourly_rate"] in Between(0, 1000)}
        for key, form in (("rate_low", Between(0, 1000)), ("rate_high", Between(0, 1000))):
            if key in entry:
                checks[key] = entry[key] in form
        if "basis" in entry:
            checks["basis"] = isinstance(entry["basis"], str) and entry["basis"] in self.BASES
        if "as_of" in entry:
            checks["as_of"] = _is_date(entry["as_of"])
        if "source" in entry:
            checks["source"] = (isinstance(entry["source"], str) and len(entry["source"]) <= 300
                                and _PEOPLE_SOURCE.fullmatch(entry["source"]) is not None)
        if "weekly_hours" in entry:
            checks["weekly_hours"] = type(entry["weekly_hours"]) is int and 1 <= entry["weekly_hours"] <= 80
        for key, ok in checks.items():
            if not ok:
                return self.RULES[key]
        if not entry.get("rate_low", entry["hourly_rate"]) <= entry["hourly_rate"] <= entry.get("rate_high", entry["hourly_rate"]):
            return self.RULES["range"]
        return None

    def keep(self, entry):
        return None if self.problem(entry) is not None else dict(entry)


def _is_date(value):
    """True for a real date in the form YYYY-MM-DD."""
    if not (isinstance(value, str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value)):
        return False
    try:
        datetime.strptime(value, "%Y-%m-%d")
    except ValueError:
        return False
    return True


# The source of a rate: https, a host and a path only. No user part, no query and no fragment, so no token or other
# free text of a URL goes into the snapshot.
_PEOPLE_SOURCE = re.compile(r"https://[A-Za-z0-9](?:[A-Za-z0-9.-]{0,252}[A-Za-z0-9])?(?::[0-9]{1,5})?(?:/[A-Za-z0-9._~%!$&'()*+,;=:-]*)*")
_PEOPLE_ROLE = re.compile(r"[A-Za-z][A-Za-z0-9 ():,.-]{0,79}")
RULE_FIELDS["prices"]["checked_at"] = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
RULE_FIELDS["prices"]["models"] = PriceTable()
RULE_FIELDS["prices"]["people"] = PeopleList()
RULE_FIELDS["prices"]["weekly_hours"] = range(1, 81)
# PLAN-STORY-667 (CONSTRAINT-05, PLAN-STORY-670): the age limit of the price table in days (default 30). A value of the
# wrong type or out of range stops the read in each revision.
PRICES_MAX_AGE = range(1, 366)
PRICES_MAX_AGE_DEFAULT = 30
RULE_FIELDS["prices"]["prices_max_age_d"] = PRICES_MAX_AGE
# PLAN-STORY-670 (D-10582): the data residency multiplier of a call with inference_geo `us` (default 1.1).
US_INFERENCE_DEFAULT = 1.1
RULE_FIELDS["prices"]["us_inference_factor"] = Between(1, 2)

# --- PLAN-STORY-667: revision 2 of the floor configuration, the rule set baseline (ADR-0040) ---
# Revision 2 adds the required rule set baseline, and moves the people and the weekly hours of the factory from prices
# to baseline.
FLOOR_REVISIONS = (1, 2)
BASELINE_SET = "baseline"
# The text form of a label, a source and a role of baseline.
_BASE_LABEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9 ,.;:()/'%&+-]*")
_BASE_REGION = re.compile(r"[A-Z]{2,10}")
BASE_QUALITIES = ("primary", "second-hand", "unsourced")
BASE_PARAM_KEYS = ("low", "typical", "high", "unit", "label", "source", "quality")
BASE_PEOPLE_KEYS = ("team", "role", "count", "share", "pay", "seat")
BASE_TEAMS = ("human-led", "factory")
_USD_YEAR = ("USD per year", Between(0, 1000000), "a number of USD per year from 0 to 1000000")
_RATIO = ("ratio", Between(0, 10), "a number from 0 to 10")
_USD_MONTH = ("USD per person-month", Between(0, 10000), "a number of USD per person-month from 0 to 10000")
# Each parameter of baseline.parameters: its unit, its range, the words of the range in a message, and the template
# values (low, typical, high, label, source, quality). Low and high are the cheaper and the more expensive team
# (CONSTRAINT-05), so low can be more than high, and the reader does not check their order.
BASE_PARAMS = {
    "developer_pay": (*_USD_YEAR, (105210, 135980, 171980, "Developer base pay",
                                   "BLS OEWS 15-1252, May 2025; owner-attributed", "second-hand")),
    "product_manager_pay": (*_USD_YEAR, (125000, 125000, 125000, "Product manager base pay", "Estimate", "unsourced")),
    "designer_pay": (*_USD_YEAR, (105000, 105000, 105000, "Designer base pay", "Estimate", "unsourced")),
    "architect_pay": (*_USD_YEAR, (157000, 157000, 157000, "Architect base pay", "Estimate", "unsourced")),
    "tester_pay": (*_USD_YEAR, (104300, 104300, 104300, "Tester base pay", "Estimate", "unsourced")),
    "devops_pay": (*_USD_YEAR, (133817, 133817, 133817, "DevOps/SRE base pay", "Estimate", "unsourced")),
    "loaded_multiplier": (*_RATIO, (1.32, 1.35, 1.47, "Loaded multiplier", "Estimate", "unsourced")),
    "productive_hours": ("hours per person-year", Between(1, 8784), "a number of hours per person-year from 1 to 8784",
                         (1855, 1815, 1799, "Productive hours a year", "Estimate", "unsourced")),
    "weekly_hours": ("hours per person-week", Between(1, 80), "a number of hours per person-week from 1 to 80",
                     (40, 40, 40, "Weekly hours",
                      "Estimate; proposed in the amendment of DECISION-13 for the owner to confirm", "unsourced")),
    "story_hours": ("hours per story", Between(0, 1000), "a number of hours per story from 0 to 1000",
                    (6.7, 13, 25, "Paid developer hours per story",
                     "Jellyfish benchmark, not calibrated; owner-attributed", "second-hand")),
    "fix_hours": ("hours per closed problem", Between(0, 1000), "a number of hours per closed problem from 0 to 1000",
                  (2.4, 6, 15.3, "Hands-on hours per fix", "NIST 2002; owner-attributed", "second-hand")),
    "operations_factor": (*_RATIO, (1.0, 1.0, 1.0, "Operations story factor", "Owner decision, 2026-11-17", "primary")),
    "hands_on_share": ("share of paid hours", Between(0, 1), "a number from 0 to 1",
                       (0.60, 0.45, 0.30, "Hands-on share", "Estimate", "unsourced")),
    "ai_saving": ("share of paid effort", Between(0, 1), "a number from 0 to 1",
                  (0.15, 0.08, 0, "AI level-1 saving", "Estimate", "unsourced")),
    "engineer_seat": (*_USD_MONTH, (19, 39, 69, "Engineer AI seat", "Estimate", "unsourced")),
    "pm_designer_seat": (*_USD_MONTH, (20, 20, 20, "PM/designer AI seat", "Estimate", "unsourced")),
    "token_overage": (*_USD_MONTH, (20, 20, 20, "Capped token overage", "Estimate", "unsourced")),
    "story_cycle_d": ("days per story", Between(0, 365), "a number of days per story from 0 to 365",
                      (3, 9, 15, "Story cycle days", "Estimate", "unsourced")),
    "region_ratio": (*_RATIO, (1.0, 1.0, 1.0, "Region ratio", "Owner decision, 2026-11-17", "primary")),
    # The only parameter that can be null in all 3 values: the operator supplies it.
    "delay_cost": ("USD per feature-week", Between(0, 1000000000),
                   "a number of USD per feature-week from 0 to 1000000000",
                   (None, None, None, "Delay cost", "Operator supplies the value", "unsourced")),
    "operator_min_per_touch": ("minutes per touch", Between(0, 600), "a number of minutes per touch from 0 to 600",
                               (10, 10, 10, "Operator minutes per touch", "Estimate", "unsourced")),
}
BASE_NULLABLE = {"delay_cost"}
BASE_PAYS = ("developer_pay", "product_manager_pay", "designer_pay", "architect_pay", "tester_pay", "devops_pay")
BASE_SEATS = ("engineer_seat", "pm_designer_seat")
# The template line items of both teams (CONSTRAINT-05, DECISION-13): team, role, count, pay, seat; each share is 100.
BASE_PEOPLE = [
    ("human-led", "Product manager", 1, "product_manager_pay", "pm_designer_seat"),
    ("human-led", "Designer", 1, "designer_pay", "pm_designer_seat"),
    ("human-led", "Architect", 1, "architect_pay", "engineer_seat"),
    ("human-led", "Developer", 2, "developer_pay", "engineer_seat"),
    ("human-led", "Tester", 1, "tester_pay", "engineer_seat"),
    ("human-led", "Operations engineer", 1, "devops_pay", "engineer_seat"),
    ("factory", "Operator as product manager (answers hitl)", 1, "product_manager_pay", "pm_designer_seat"),
    ("factory", "Operator as engineer (answers hitl)", 1, "developer_pay", "engineer_seat"),
]


def baseline_template():
    """The template rule set baseline of `floor init` and `floor migrate`."""
    params = {}
    for name, (unit, _, _, (low, typical, high, label, source, quality)) in BASE_PARAMS.items():
        params[name] = {"low": low, "typical": typical, "high": high, "unit": unit, "label": label, "source": source,
                        "quality": quality}
    people = [{"team": t, "role": r, "count": c, "share": 100, "pay": p, "seat": s} for t, r, c, p, s in BASE_PEOPLE]
    return {"region": "US", "parameters": params, "people": people}


def base_text(value, most, form=True):
    """True when VALUE is a text of 1 to MOST characters; with FORM, also of the text form (the scrubber checks it,
    the strict reader does not: spec PLAN-STORY-667, design 1)."""
    if not isinstance(value, str) or not 1 <= len(value) <= most:
        return False
    return not form or _BASE_LABEL.fullmatch(value) is not None


def base_param_ok(name, p, form=True):
    """True when P is a parameter NAME of the right form: the 7 keys, the unit, the quality, the texts and the range."""
    if name not in BASE_PARAMS or not isinstance(p, dict) or set(p) != set(BASE_PARAM_KEYS):
        return False
    unit, rng = BASE_PARAMS[name][0], BASE_PARAMS[name][1]
    values = [p["low"], p["typical"], p["high"]]
    vals_ok = (name in BASE_NULLABLE and all(v is None for v in values)) or all(v in rng for v in values)
    return (vals_ok and p["unit"] == unit and p["quality"] in BASE_QUALITIES
            and base_text(p["label"], 120, form) and base_text(p["source"], 120, form))


def base_person_ok(entry, form=True):
    if not isinstance(entry, dict) or set(entry) != set(BASE_PEOPLE_KEYS):
        return False
    return (entry["team"] in BASE_TEAMS and base_text(entry["role"], 80, form)
            and type(entry["count"]) is int and 1 <= entry["count"] <= 50
            and entry["share"] in Between(0, 100) and round(entry["share"], 1) == entry["share"]
            and entry["pay"] in BASE_PAYS and entry["seat"] in BASE_SEATS)


def check_baseline(data, where):
    """Check the rule set baseline of a revision 2 file. Raise UsageError (exit 1). Each message names the field and the
    rule with words of the script only: no path and no value of the file (STORY-488)."""
    at0 = f"{where}: {BASELINE_SET}"
    if not isinstance(data, dict):
        raise UsageError(f"{at0} is not a JSON object")
    for key in ("region", "parameters", "people"):
        if key not in data:
            raise UsageError(f"{at0}.{key} is missing")
    if set(data) != {"region", "parameters", "people"}:
        raise UsageError(f"{at0} has an unknown key; its keys are region, parameters and people")
    if not (isinstance(data["region"], str) and _BASE_REGION.fullmatch(data["region"])):
        raise UsageError(f"{at0}.region is not a text of 2 to 10 capital letters")
    params = data["parameters"]
    if not isinstance(params, dict):
        raise UsageError(f"{at0}.parameters is not a JSON object")
    if any(name not in BASE_PARAMS for name in params):
        raise UsageError(f"{at0}.parameters has an unknown name")
    for name, (unit, rng, words, _) in BASE_PARAMS.items():
        at = f"{at0}.parameters.{name}"
        if name not in params:
            raise UsageError(f"{at} is missing")
        p = params[name]
        if not isinstance(p, dict):
            raise UsageError(f"{at} is not a JSON object")
        if any(k not in BASE_PARAM_KEYS for k in p):
            raise UsageError(f"{at} has an unknown key; its keys are {', '.join(BASE_PARAM_KEYS)}")
        for k in BASE_PARAM_KEYS:
            if k not in p:
                raise UsageError(f"{at}.{k} is missing")
        if p["unit"] != unit:
            raise UsageError(f"{at}.unit is not {unit}")
        if p["quality"] not in BASE_QUALITIES:
            raise UsageError(f"{at}.quality is not primary, second-hand or unsourced")
        for k in ("label", "source"):
            if not base_text(p[k], 120, form=False):
                raise UsageError(f"{at}.{k} is not a text of 1 to 120 characters")
        values = {k: p[k] for k in ("low", "typical", "high")}
        if name in BASE_NULLABLE and all(v is None for v in values.values()):
            continue
        for k, v in values.items():
            if v not in rng:
                extra = ", or null in all 3" if name in BASE_NULLABLE else ""
                raise UsageError(f"{at}.{k} is not {words}{extra}")
    people = data["people"]
    if not isinstance(people, list) or not 1 <= len(people) <= 20:
        raise UsageError(f"{at0}.people is not a list of 1 to 20 line items")
    for i, entry in enumerate(people):
        at = f"{at0}.people item {i + 1}"
        if not isinstance(entry, dict) or set(entry) != set(BASE_PEOPLE_KEYS):
            raise UsageError(f"{at} does not have exactly the keys {', '.join(BASE_PEOPLE_KEYS)}")
        if entry["team"] not in BASE_TEAMS:
            raise UsageError(f"{at}: team is not human-led or factory")
        if entry["pay"] not in BASE_PAYS:
            raise UsageError(f"{at}: pay is not the name of a pay parameter")
        if entry["seat"] not in BASE_SEATS:
            raise UsageError(f"{at}: seat is not engineer_seat or pm_designer_seat")
        if not base_person_ok(entry, form=False):
            raise UsageError(f"{at}: role, count or share is not of its form (role 1 to 80 characters, "
                             "count 1 to 50, share 0 to 100 with at most 1 decimal)")


def floor_people(rules):
    """The people of the factory and the weekly hours: (people, weekly hours). People is a list of {role, count, share,
    hourly_rate}. Revision 1: `prices.people` and `prices.weekly_hours` (or 40). Revision 2 (a rule set baseline): the
    factory line items of `baseline.people`, with the hourly rate pay typical x loaded_multiplier typical x region_ratio
    typical / productive_hours typical, rounded to 2 places, and the typical weekly hours."""
    base = rules.get(BASELINE_SET)
    if not isinstance(base, dict):
        prices = rules.get("prices") or {}
        return prices.get("people") or [], prices.get("weekly_hours") or WEEKLY_HOURS_DEFAULT
    params = base.get("parameters") or {}

    def typical(name):
        p = params.get(name) if isinstance(name, str) else None
        v = p.get("typical") if isinstance(p, dict) else None
        return v if type(v) in (int, float) else None

    mult, ratio, hours = (typical(n) for n in ("loaded_multiplier", "region_ratio", "productive_hours"))
    people = []
    for x in base.get("people") or []:
        if not isinstance(x, dict) or x.get("team") != "factory":
            continue
        pay = typical(x.get("pay"))
        if None in (pay, mult, ratio) or not hours:
            continue
        people.append({"role": x["role"], "count": x["count"], "share": x["share"],
                       "hourly_rate": round(pay * mult * ratio / hours, 2)})
    return people, typical("weekly_hours") or WEEKLY_HOURS_DEFAULT

# STORY-455, Done when 6: the fix rate at or under which the backlog grows fast (the owner, 2026-11-15: 0.70).
FIX_RATE_RED = Between(0, 1)
FIX_RATE_RED_DEFAULT = 0.70
RULE_FIELDS["health"]["fix_rate_red"] = FIX_RATE_RED
# STORY-521, Done when 8: the days of supply under which a stream is starving (1) or running low (2).
SUPPLY_DAYS = Between(0, 90)
SUPPLY_DEFAULTS = {"supply_red_d": 1, "supply_watch_d": 2}
RULE_FIELDS["health"]["supply_red_d"] = SUPPLY_DAYS
RULE_FIELDS["health"]["supply_watch_d"] = SUPPLY_DAYS
# STORY-450, Done when 1: the days of history of each normal range that comes from the history of the line (the 25th to
# the 75th percentile of a daily figure): the token cost, the changes landed and the open problems.
NORMAL_DAYS = range(7, 91)
NORMAL_DAYS_DEFAULT = 30
# PR 0 (floor data): a normal range from the history counts only the days from the first event of its series (the first
# landed change of the line, the first bug found), and needs this many of them. A day before the history is no data: a
# young line with 30 days of zeros gave the range 0 to 0, and each change was "above".
HISTORY_MIN_DAYS = 7
RULE_FIELDS["health"]["normal_days"] = NORMAL_DAYS
# STORY-597: the operating policies, the optional rule set `policies` of the floor configuration (CAPABILITY-26). Each
# policy has a default (Done when 3), so a file with no key policies, or with only some, gives each policy:
# - goal: the words and the period of the goal; "No goal is set for this period." for the week, the period of the cards.
# - wip_limit: the most open features of each stream; 2, 1 in build and 1 in review, for 1 line (ADR-0020).
# - queue_order: finish-first (CAPABILITY-26 item 3: the work of the features closest to shipping goes first), or
#   current (the order of the queue as it is).
# - supply_target_d: the days of ready work of each stream; health.supply_watch_d, so the card word and the signal read
#   1 value (Done when 2, CONSTRAINT-02). A value card reads the target of its stream as its limit of "running low".
# - share: the share of each stream in %, the 3 summing to 100; product 60, quality 20 and operations 20, so the value
#   stream leads and the 2 others keep a fixed part, a start that the operator sets.
# The fix-rate floor is no key of policies: it is health.fix_rate_red (STORY-455), and the snapshot copies it as
# `fix_rate_floor` (Done when 2).
POLICY_SET = "policies"
# STORY-598: the 7 signals of the operating loop, in this order, and the keys of a signal and of its numbers.
SIGNAL_KINDS = ["supply_low", "stream_stalled", "feature_not_moving", "done_not_closed", "fix_rate_low", "wip_over",
                "share_off"]
SIGNAL_FIELDS = ["signal", "stream", "feature", "level", "cause", "numbers"]
# STORY-600: the keys of a recommendation of the snapshot.
REC_FIELDS = ["id", "signal", "stream", "feature", "cause", "numbers", "action", "role", "raised_at", "cleared_at",
              "decision", "decided_at", "change"]
# STORY-602: the keys of the measures of the loop, and the results of an action.
LOOP_PERIOD = ["period", "decision_hours", "decisions", "accepted_share", "actions", "cleared_share"]
LOOP_RESULTS = ["cleared", "not cleared", "waiting", "cleared before"]
SIGNAL_NUMBERS = ["supply_days", "target_days", "red_days", "age_hours", "limit_hours", "open_stories", "hours",
                  "not_moving_h", "fix_rate", "floor", "found", "closed", "open_features", "wip_limit", "share",
                  "target_share", "tolerance"]
# The page states of a feature or a story that is started, and of one that is closed (CAPABILITY-27).
STARTED_PAGES = {"claimed", "in_progress", "in_review", "blocked"}
CLOSED_PAGES = {"done", "released", "cancelled"}
# STORY-598 adds 2 policies: not_moving_h, the hours with no story done after which a feature with open stories is not
# moving (72: 3 days, the cycle of a story is 9 days in CONSTRAINT-05, so a feature that finishes no story in a third
# of it is worth a look); share_tolerance_pp, the points off its share at which a stream raises a signal (15: a week of
# 1 line moves the shares by some points, so a smaller gap is noise).
# STORY-602 adds clear_wait_h: the hours after a decision in which the signal of an accepted or changed recommendation
# must clear for the action to count as cleared (48: 2 days, so a work order of 1 line can land after the decision).
POLICY_KEYS = ["goal", "wip_limit", "queue_order", "supply_target_d", "share", "not_moving_h", "share_tolerance_pp",
               "clear_wait_h", "document_fix"]
# PLAN-STORY-815 adds document_fix: the document-fix merge route of ADR-0031. refuse (the default): each merge of a
# document PR with a fix after the last APPROVE needs an APPROVE at the merge head. allow: the route of "A document-fix
# head" of the merger role file. The reviewer and the merger read it with `floor document-fix`, from origin/main.
DOCUMENT_FIX = ["refuse", "allow"]
CLEAR_WAIT = range(1, 721)
CLEAR_WAIT_DEFAULT = 48
NOT_MOVING = range(1, 721)
NOT_MOVING_DEFAULT = 72
SHARE_TOLERANCE = range(0, 101)
SHARE_TOLERANCE_DEFAULT = 15
POLICY_STREAMS = ["product", "quality", "operations"]
QUEUE_ORDERS = ["finish-first", "current"]
GOAL_PERIODS = ["day", "week", "month"]
GOAL_DEFAULT = {"words": "No goal is set for this period.", "period": "week"}
WIP_DEFAULT = 2
SHARE_DEFAULT = {"product": 60, "quality": 20, "operations": 20}
_GOAL_WORDS = re.compile(r"[^\x00-\x1f\x7f]{1,200}")
WIP_LIMIT = range(1, 51)
POLICY_ERRORS = {
    "set": "policies is not a JSON object",
    "key": "policies holds a key that is not a policy; the policies are goal, wip_limit, queue_order, supply_target_d, "
           "share, not_moving_h, share_tolerance_pp, clear_wait_h and document_fix (the fix-rate floor is health.fix_rate_red)",
    "document_fix": "policies.document_fix is not refuse or allow",
    "clear_wait_h": "policies.clear_wait_h is not a whole number of hours from 1 to 720",
    "not_moving_h": "policies.not_moving_h is not a whole number of hours from 1 to 720",
    "share_tolerance_pp": "policies.share_tolerance_pp is not a whole number of points from 0 to 100",
    "goal": "policies.goal is not an object of words (1 to 200 characters, 1 line) and period (day, week or month)",
    "wip_limit": "policies.wip_limit is not an object of a stream (product, quality, operations) to a whole number from "
                 "1 to 50",
    "queue_order": "policies.queue_order is not finish-first or current",
    "supply_target_d": "policies.supply_target_d is not an object of a stream (product, quality, operations) to a number "
                       "of days from 0 to 90",
    "share": "policies.share does not sum to 100 over the 3 streams (each share a whole number from 0 to 100)",
}


def check_policies(data, where):
    """Check the rule set `policies` of the floor configuration (STORY-597, Done when 4). A value of the wrong type or
    out of range raises UsageError (exit 1) with the schema name of the rule, never a key or a value of the file."""
    def fail(rule):
        raise UsageError(f"{where}: {POLICY_ERRORS[rule]}")

    def stream_map(value, ok):
        return isinstance(value, dict) and all(k in POLICY_STREAMS and ok(v) for k, v in value.items())
    if not isinstance(data, dict):
        fail("set")
    if any(k not in POLICY_KEYS for k in data):
        fail("key")
    goal = data.get("goal", GOAL_DEFAULT)
    if not (isinstance(goal, dict) and set(goal) == {"words", "period"} and isinstance(goal["words"], str)
            and _GOAL_WORDS.fullmatch(goal["words"]) and goal["period"] in GOAL_PERIODS):
        fail("goal")
    if not stream_map(data.get("wip_limit", {}), lambda v: type(v) is int and v in WIP_LIMIT):
        fail("wip_limit")
    if data.get("queue_order", QUEUE_ORDERS[0]) not in QUEUE_ORDERS:
        fail("queue_order")
    if not stream_map(data.get("supply_target_d", {}), lambda v: v in SUPPLY_DAYS):
        fail("supply_target_d")
    share = data.get("share", {})
    if not stream_map(share, lambda v: type(v) is int and 0 <= v <= 100):
        fail("share")
    if sum({**SHARE_DEFAULT, **share}.values()) != 100:
        fail("share")
    for key, form, default in (("not_moving_h", NOT_MOVING, NOT_MOVING_DEFAULT),
                               ("share_tolerance_pp", SHARE_TOLERANCE, SHARE_TOLERANCE_DEFAULT),
                               ("clear_wait_h", CLEAR_WAIT, CLEAR_WAIT_DEFAULT)):
        value = data.get(key, default)
        if not (type(value) is int and value in form):
            fail(key)
    if data.get("document_fix", DOCUMENT_FIX[0]) not in DOCUMENT_FIX:
        fail("document_fix")


def policies_of(sets):
    """The policies of the snapshot (STORY-597): each policy of the file, else its default; and the fix-rate floor,
    which is health.fix_rate_red."""
    data = sets.get(POLICY_SET) or {}
    health = sets.get("health") or {}
    watch = health.get("supply_watch_d")
    watch = SUPPLY_DEFAULTS["supply_watch_d"] if watch is None or watch not in SUPPLY_DAYS else watch
    red = health.get("fix_rate_red")
    red = FIX_RATE_RED_DEFAULT if red is None or red not in FIX_RATE_RED else red
    return {"goal": dict(data.get("goal", GOAL_DEFAULT)),
            "wip_limit": {k: (data.get("wip_limit") or {}).get(k, WIP_DEFAULT) for k in POLICY_STREAMS},
            "queue_order": data.get("queue_order", QUEUE_ORDERS[0]),
            "supply_target_d": {k: (data.get("supply_target_d") or {}).get(k, watch) for k in POLICY_STREAMS},
            "share": {**SHARE_DEFAULT, **(data.get("share") or {})},
            "not_moving_h": data.get("not_moving_h", NOT_MOVING_DEFAULT),
            "share_tolerance_pp": data.get("share_tolerance_pp", SHARE_TOLERANCE_DEFAULT),
            "clear_wait_h": data.get("clear_wait_h", CLEAR_WAIT_DEFAULT),
            "document_fix": data.get("document_fix", DOCUMENT_FIX[0]),
            "fix_rate_floor": red}


# PLAN-STORY-1078, conventions-26: session 2 of a review role starts when more PRs wait for the role than this limit.
# The key is not in RULE_FIELDS, so the snapshot does not hold it. It is a key of `health` because a reader of an
# older plugin ignores an unknown key of `health`, so the key needs no new revision (ADR-0040, decision 1).
REVIEW_WAIT_LIMIT = range(1, 51)
REVIEW_WAIT_LIMIT_DEFAULT = 3
STRICT_FIELDS = {("health", "stream_stall_h"): (STREAM_STALL, "a whole number of hours from 1 to 720"),
                 ("health", "fix_rate_red"): (FIX_RATE_RED, "a number from 0 to 1"),
                 ("health", "supply_red_d"): (SUPPLY_DAYS, "a number of days from 0 to 90"),
                 ("health", "supply_watch_d"): (SUPPLY_DAYS, "a number of days from 0 to 90"),
                 ("health", "normal_days"): (NORMAL_DAYS, "a whole number of days from 7 to 90"),
                 ("health", "review_wait_limit"): (REVIEW_WAIT_LIMIT, "a whole number from 1 to 50"),
                 ("prices", "prices_max_age_d"): (PRICES_MAX_AGE, "a whole number of days from 1 to 365")}
RULE_FIELDS["streams"]["milestones"] = MapForm(re.compile(r"(?:PLAN-)?MILESTONE-[0-9]+"), STREAMS)
RULE_FIELDS["streams"]["features"] = MapForm(re.compile(r"(?:PLAN-)?FEATURE-[0-9]+"), STREAMS)
# STORY-520, Done when 3: the stream of the area of a landed change with no roadmap item (the scope of its conventional
# commit subject, or `test` for a commit of the type test), and the stream of a role. The file sets them; an area or a
# role that the file does not name takes its default here, then AREA_OTHER or ROLE_OTHER.
_AREA = re.compile(r"[a-z][a-z0-9-]{0,39}")
RULE_FIELDS["streams"]["areas"] = MapForm(_AREA, STREAMS)
RULE_FIELDS["streams"]["roles"] = MapForm(re.compile(r"[a-z][a-z0-9-]{0,39}"), STREAMS)
STREAM_DEFAULTS = {
    "areas": {**dict.fromkeys(["adlc", "review", "roadmap", "product", "prd", "knowledge", "domain", "adr",
                               "architecture", "system-design"], "operations"), "test": "quality"},
    "roles": {"tester": "quality", "security": "quality"},
}
AREA_OTHER, ROLE_OTHER, FIX_STREAM = "product", "operations", "quality"
# The fix rule (Done when 3): a job or a landed change whose text names a fix or a bug is quality. The conventional
# commit types fix and bug count too.
_FIX = re.compile(r"(?<![a-z])(fix|fixes|fixed|bug|bugs|bugfix|hotfix)(?![a-z])", re.IGNORECASE)
# A PR in any form of the subject of a job (Done when 2): `PR 2237`, `PR-2237`, `PR2237`, `#2237`.
_JOB_PR = re.compile(r"(?:(?<![A-Za-z0-9])PR[ -]?|#)([0-9]{1,9})(?![0-9])", re.IGNORECASE)
# A number joined to a PR number of a job: a joiner (`-`, or `and`, `&`, `+`, `,` or `/` with spaces or `-` around it),
# an optional `PR` or `#`, and a number that a letter or a digit does not follow (PLAN-STORY-774, D-10804). So
# `PR-3428-813a69f9` names only PR 3428, because `813a69f9` is a commit.
_JOIN_PR = re.compile(r"(?:[\s-]+and[\s-]+|[\s-]*[&+,/][\s-]*|-)(?:PR[ -]?|#)?([0-9]{1,9})(?![A-Za-z0-9])",
                      re.IGNORECASE)


def job_prs(job):
    """The set of the PR numbers that JOB names: each number of _JOB_PR, and each number that follows such a number
    through 1 or more joiners of _JOIN_PR (D-10804). Only job_phase reads it (D-10805). Limit: `PR-41-2` reads as
    PRs 41 and 2."""
    named = set()
    for m in _JOB_PR.finditer(job or ""):
        named.add(m.group(1))
        pos = m.end()
        while (j := _JOIN_PR.match(job, pos)):
            named.add(j.group(1))
            pos = j.end()
    return named
_JOB_ITEM = re.compile(r"(?<![A-Za-z0-9])((?:PLAN-)?(?:STORY|FEATURE)-[0-9]+)(?![0-9])")
# A landed change: the subject of a commit of origin/main, `type(scope)!: text (#N)` (the squash form of GitHub).
_LANDED = re.compile(r"([a-z]+)(?:\(([^)]*)\))?!?: .*\(#([0-9]{1,9})\)\s*")
LANDED_LIMIT = 5000  # the commits of origin/main that the snapshot reads, newest first

# --- the verdicts of the floor (STORY-448) ---
# The 6 levels of CONVENTION-02, lowest first, and the 4 states of a line (CAPABILITY-03), each as a word (CONSTRAINT-03).
VERDICT_LEVELS = ["off", "standing by", "working", "caution", "serious", "critical"]
LINE_STATES = ["working", "on hold", "standing by", "stopped"]  # the order of the state of the floor (spec, after S5)
# The 2 health rules of the verdicts, with their defaults (spec, decision 9): a field that is absent or null gives the
# default. heartbeat_stale_seconds: 15 minutes, the age after which the scheduler holds a heartbeat as old.
# need_critical_seconds: 2 hours, the age after which a blocked item or an open ask is critical.
RULE_FIELDS["health"]["heartbeat_stale_seconds"] = range(60, 86401)
RULE_FIELDS["health"]["need_critical_seconds"] = range(60, 604801)
VERDICT_DEFAULTS = {"heartbeat_stale_seconds": 900, "need_critical_seconds": 7200}
WORKING_STATES = {"in progress", "in review", "fix round"}  # rule L4
OPEN_STAGES = {"open", "on hold"}  # decision 6
ASK_NOW = "blocks code now"  # rule A1: the priority word of the station skill
NO_ROLE, ASK_STATION = "no role", "hitl"  # decisions 5 and 8
# The kv key that /sofa:pause writes (rule S1). It is 2 adjacent strings, because the scope scan of sofa-slack.test.sh
# reads each quoted <word>.<word> of a script as a Slack method, and `team.` is a prefix of a Slack method.
TEAM_STATE_KEY = "team" ".state"
# The keys of `reasons` of a station (spec, rules L1 to L7 and A1 to A3). They are words of the script, so the guard
# skips them by their place (SNAPSHOT_LAYOUT).
VERDICT_REASONS = ["working", "waiting", "blocked", "blocked_overdue", "stale_heartbeat", "stopped_with_work",
                   "unknown_with_work", "ask_blocks_now", "ask_blocks_later", "ask_overdue"]
VERDICT_NAMES = {"verdicts", "floor", "lines", "stations", "station", "level", "state", "label", "sessions", "reasons",
                 *VERDICT_REASONS, "orders", "id"}
# STORY-452: the key `factory` of the snapshot, the data of the factory band of each surface (design record of
# PLAN-STORY-666, sections 2 and 4): the run state, and the time of the last hand-off (the last row of `messages`).
FACTORY_RUNS = ["running", "paused", "not running"]
FACTORY_NAMES = {"factory", "run", "last_handoff_at", "session_list"}
# PLAN-STORY-1041 (building-blocks-15, D-11693): the probe reads the Claude Code session list 1 time for each snapshot
# and each `report`. A row with a pid gives live, a row with no pid or no row in a good read gives stopped, and a
# failed or slow read, or a store row with no session id to read, gives unknown. The probe reads only the keys
# `sessionId` and `pid`, makes no network call and writes nothing to the store.
LIVENESS_WORDS = ("live", "stopped", "unknown")
SESSION_LIST_WORDS = ("read", "not read")
SESSION_LIST_LIMIT = 10  # seconds; SOFA_SESSION_LIST_LIMIT (tests only) sets a shorter limit


def session_liveness(limit=None, rows=False):
    """1 read of `claude agents --json --all` with the list reader of sofa_resume.py: a map from each sessionId to True
    when its row has a pid that is not null, else False; None when the read fails (no claude, the time limit, an exit
    code that is not 0, no JSON, no list)."""
    import sofa_resume
    if limit is None:
        try:
            limit = float(os.environ.get("SOFA_SESSION_LIST_LIMIT") or SESSION_LIST_LIMIT)
        except ValueError:
            limit = SESSION_LIST_LIMIT
    # With rows=True it returns (map, rows of the read), or (None, None), from the same 1 read (PLAN-STORY-858).
    want_rows = rows
    try:
        rows = sofa_resume.read_rows(limit)
    except sofa_resume.Unread:
        return (None, None) if want_rows else None
    found = {}
    for row in rows:
        sid = row.get("sessionId") if isinstance(row, dict) else None
        if isinstance(sid, str):
            found[sid] = found.get(sid, False) or row.get("pid") is not None
    return (found, rows) if want_rows else found


def liveness_of(con, sessions_read):
    """The liveness word of each `sessions` row, by name (PLAN-STORY-1041, section 2). The candidate ids are the stored
    id, then each id of the name in `usage_logs`, the newest first, that is not the stored id of another row."""
    rows = con.execute("SELECT name, id FROM sessions").fetchall()
    held = {r["id"] for r in rows if r["id"]}
    logs = {}
    for r in con.execute("SELECT name, id FROM usage_logs ORDER BY at DESC, id DESC"):
        logs.setdefault(r["name"], []).append(r["id"])
    words = {}
    for r in rows:
        ids = [r["id"]] if r["id"] else []
        ids += [i for i in logs.get(r["name"], []) if i and i not in held]
        if sessions_read is None or not ids:
            words[r["name"]] = LIVENESS_WORDS[2]
        else:
            words[r["name"]] = LIVENESS_WORDS[0] if any(sessions_read.get(i) for i in ids) else LIVENESS_WORDS[1]
    return words


def effective_state(session):
    """The state of a session row of the snapshot that the verdicts and the run state read: live or stopped from the
    probe, else (unknown, or an older snapshot with no `liveness`) the store state (PLAN-STORY-1041, section 5)."""
    word = session.get("liveness")
    return "live" if word == LIVENESS_WORDS[0] else "stopped" if word == LIVENESS_WORDS[1] else session["state"]

# --- the token usage of the line (STORY-445, Done when 3) ---
# The totals of a group of calls, the 3 periods that end at taken_at (in days), and the groups of the section
# `usage`. A feature or a milestone comes from the roadmap prefix of the work order (roadmap_prefix, or a bare
# roadmap id); a work order with no such prefix counts only in `line` and its period (STORY-520 gives it a stream).
USAGE_TOTALS = ["calls", "input", "output", "cache_read", "cache_write"]
USAGE_PERIODS = {"day": 1, "week": 7, "month": 30}
# STORY-453: the period that the operator selects (`snapshot take --period`): a day, the 7 days to a day, a release (the
# time after the release before it, to the release: a landed change `chore(release): ...` of origin/main), or 2 dates
# (both in). Each section that has periods adds 1 named `selected`, and the period of the same length before it.
_PERIOD = re.compile(r"(day|week):([0-9]{4}-[0-9]{2}-[0-9]{2})|dates:([0-9]{4}-[0-9]{2}-[0-9]{2})\.\.([0-9]{4}-[0-9]{2}"
                     r"-[0-9]{2})|release:(last|[0-9]{1,9})")
PERIOD_ERROR = "--period is not day:DATE, week:DATE, release:last|PR or dates:FROM..TO; no snapshot written"
PERIOD_KINDS = ["day", "week", "release", "dates"]
PERIOD_NAMES = {"period", "selected", "kind", "from", "to", "days", "release", "releases", "pr", "at"}
# STORY-453: the replay of a period: the state of each open work order at its start, and each row of item_history in it
# (at most REPLAY_LIMIT steps; `cut` says that more were left out).
REPLAY_LIMIT = 2000
REPLAY_NAMES = {"replay", "from", "to", "start", "steps", "cut", "id", "state", "role", "at"}
USAGE_GROUPS = {"periods": "period", "models": "model", "features": "feature", "milestones": "milestone"}
# STORY-520: the stream of each call (`streams`), the overhead that the role rule charged (`roles`), each rule that
# charged a call (`charges`), the calls that no rule charged (`not_tied`, Done when 4: always 0 calls), and the state of
# the cost data of the line (`state`).
USAGE_CHARGE_RULES = ["fix", "story", "pr", "row", "area", "role"]
USAGE_STATES = ["measured", "not measured"]
# STORY-449: the keys of each entry of `needs`.
NEED_FIELDS = ["id", "level", "line", "station", "work_order", "waited_seconds", "new"]
# STORY-459: the keys of each open chore.
CHORE_FIELDS = ["id", "item", "station", "words", "opened_at"]
# STORY-446, Done when 3: the key `bugs`: for each period of USAGE_PERIODS, the bug work orders found (the time of
# their first history row) and addressed (the time of their last change to a state of ADDRESSED_STATES).
BUG_NAMES = {"bugs", "periods", "period", "found", "addressed", "id", "found_at", "addressed_at"}
# STORY-455: the words of the fix rate (0 found, at 1 or more, over fix_rate_red, at fix_rate_red or under), the value of
# a figure with no data yet, and the keys of `quality`.
QUALITY_WORDS = ["no problems found", "healthy", "backlog growing", "backlog growing fast"]
# STORY-521: the keys of `value`.
VALUE_COUNTS = ["shipped", "moved_forward", "stories_finished", "changes_landed"]
VALUE_PERIOD = ["period", "scopes", "ready", "pace_per_day", "supply_days", "supply_word", "supply_level"]
VALUE_CARD = ["stream", "periods", "next", "closest", "done_not_closed", "stalled", "stall_words", "last_landed_at",
              "landed_series", "landed_normal_low", "landed_normal_high"]
VALUE_NAMES = {"value", "supply_red_d", "supply_watch_d", "measured", "cards", "line", "roadmap", "previous", "verb",
               "features", "at", "landed", *VALUE_COUNTS, *VALUE_PERIOD, *VALUE_CARD}
# STORY-454: the label of the cost, the weekly hours with no value in the file (CONSTRAINT-05, DECISION-13), and the
# keys of `cost`.
COST_ESTIMATE = "estimate at API list prices, not the bill"
# PLAN-STORY-670 (D-10584): what the cost excludes (CAPABILITY-32, Done when 6).
COST_SCOPE = ("token cost excludes the people of the factory, CI and hosting; list-price cost is not a reconciled API "
              "bill")
PRICES_STATES = ("current", "stale", "not checked")
WEEKLY_HOURS_DEFAULT = 40
COST_PERIOD_FIELDS = ["period", "tokens", "tokens_usd", "unpriced_calls", "missing_logs", "people_usd", "total_usd", "streams",
                      "changes_landed", "usd_per_change", "normal_low", "normal_high", "normal"]
# The input keys of a person line (PeopleList) and the 2 figures that the snapshot adds to each line: `week_usd` (count x
# share x hours x rate) and `year_rate_usd` (the rate x hours x 52: the cost of 1 person of the line for a year at a
# full share).
PEOPLE_INPUT = ["role", "count", "share", "hourly_rate", "basis", "as_of", "rate_low", "rate_high", "source",
                "weekly_hours"]
PEOPLE_FIELDS = [*PEOPLE_INPUT, "week_usd", "year_rate_usd"]
COST_NAMES = {"cost", "estimate", "scope", "prices_max_age_d", "prices_age_d", "prices_state", "state", "checked_at",
              "weekly_hours", "unpriced_models", "periods", "people",
              "features", "milestones", "feature", "milestone", "usd", "stream", *COST_PERIOD_FIELDS, *PEOPLE_FIELDS}
NOT_MEASURED = "not measured"
QUALITY_FIELDS = ["found", "closed", "median_hours", "fix_rate"]
# PLAN-STORY-719 (ADR-0059): the Plan records that the quality card counts, the 5 fields of each record that the
# snapshot reads with the form of each, and the fields of `escape` and `security` in each period (METRIC-04, METRIC-05).
RECORD_TYPES = ("Bug", "SecurityFinding")
RECORD_KEYS = ("type", "found_at", "found_in", "closed_at", "severity")
ESCAPE_FIELDS = ["measured", "found", "escaped", "rate", "level"]
SECURITY_FIELDS = ["measured", "found", "closed", "open_high", "level"]
QUALITY_NAMES = {"quality", "fix_rate_red", "periods", "period", "level", "word", "previous", "open_problems", "at",
                 "open", "escape_rate", "security_findings", "open_normal_low", "open_normal_high", *QUALITY_FIELDS,
                 "escape", "security", *ESCAPE_FIELDS, *SECURITY_FIELDS}
# STORY-450: the KPIs of each card and the periods of each KPI (`now` for a figure of the time of the snapshot), the
# fields of a KPI, and the words of its state against its normal range.
KPI_PERIODS = ["day", "week", "month", "selected"]
KPI_PLAN = {"quality": {"fix_rate": KPI_PERIODS, "open_problems": ["now"], "stall_hours": ["now"]},
            "cost": {"token_cost": KPI_PERIODS},
            "product": {"changes_landed": KPI_PERIODS, "supply_days": KPI_PERIODS, "stall_hours": ["now"]},
            "operations": {"changes_landed": KPI_PERIODS, "supply_days": KPI_PERIODS, "stall_hours": ["now"]}}
KPI_FIELDS = ["value", "low", "high", "state"]
KPI_STATES = ["within", "below", "above", "not measured"]
KPI_NAMES = {"kpis", "normal_days", "cards", "now", *KPI_PLAN, *(k for c in KPI_PLAN.values() for k in c), *KPI_PERIODS,
             *KPI_FIELDS}
# STORY-458: the keys that build_snapshot adds to each open ask, and the 2 words of `answer`.
ASK_ANSWERS = ["options", "typed"]
ASK_NAMES = {"options", "words", "recommended", "answer"}
# STORY-603: the keys of `stalls`, and the 3 words of the state of a stream.
STALL_STATES = ["moving", "stalled", "not measured"]
STALL_NAMES = {"stalls", "limit_hours", "streams", "stream", "last_landed_at", "age_minutes", "state", "words"}
USAGE_GROUPS["streams"] = "stream"
USAGE_GROUPS["roles"] = "role"
USAGE_NAMES = {"usage", "overhead", "not_tied", "state", "charges", "rule", *USAGE_TOTALS, *USAGE_GROUPS,
               *USAGE_GROUPS.values()}
# The label of a line (the key line.label of the store): the name that a view shows for the line (STORY-444).
_LABEL = re.compile(r"[a-z0-9][a-z0-9-]{0,31}")

# The section `roadmap` of the snapshot (STORY-519, rows 5 to 8): the 8 fields of a roadmap page that the script reads,
# and the form of each value in the snapshot. A value of another form is null and counts 1 in `nulled`.
ROADMAP_DIR = "docs/product/roadmap"
ROADMAP_PAGES = {"milestones": "MILESTONE", "features": "FEATURE", "stories": "STORY"}
PAGE_KEYS = ["state", "parent", "milestone", "target_date", "planned_start_date", "planned_end_date",
             "actual_start_date", "actual_end_date"]
PAGE_STATES = {"backlog", "ready", "claimed", "in_progress", "in_review", "blocked", "done", "released", "cancelled"}
_COMMIT = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
_MILESTONE_ID, _FEATURE_ID, _STORY_ID = (re.compile(f"(?:PLAN-)?{prefix}-[0-9]+") for prefix in ROADMAP_PAGES.values())
_MILESTONE_LINK = re.compile(r"/milestones/((?:PLAN-)?MILESTONE-[0-9]+)\.md")
_FEATURE_LINK = re.compile(r"/features/((?:PLAN-)?FEATURE-[0-9]+)\.md")
_PAGE_PATH = re.compile(re.escape(ROADMAP_DIR) + r"/(milestones|features|stories)/(MILESTONE|FEATURE|STORY)-([0-9]+)\.md")
_DEFECT_ID = re.compile(r"(?:PLAN-)?(MILESTONE|FEATURE)-[0-9]+")
_DATES = {d: _DATE for d in ("planned_start_date", "planned_end_date", "actual_start_date", "actual_end_date")}
ROADMAP_FIELDS = {
    "milestones": {"id": _MILESTONE_ID, "stream": STREAMS, "target_date": _DATE},
    "features": {"id": _FEATURE_ID, "state": PAGE_STATES, "milestone": _MILESTONE_ID, "stream": STREAMS, **_DATES},
    "stories": {"id": _STORY_ID, "state": PAGE_STATES, "feature": _FEATURE_ID, "milestone": _MILESTONE_ID,
                "stream": STREAMS, **_DATES},
}
# The kinds of `defects` that this version knows (STORY-519, row 11; STORY-512 adds its kinds).
DEFECT_KINDS = ["no_stream"]
ROADMAP_NAMES = {"roadmap", "source", "read_at", "commit", "committed_at", "milestones", "features", "stories", "defects", "count", "ids",
                 *DEFECT_KINDS, *(f for fields in ROADMAP_FIELDS.values() for f in fields)}

# The names that may go into the place (WHERE) of a guard message: each key that build_snapshot writes. A key of a
# dict that is not here comes from data (the store or the file), so it never goes into a message (STORY-485). A story
# that adds a section, a key or a field adds its name here, and its place to SNAPSHOT_LAYOUT, in the same change.
# Each name is a word of the script: a key that comes from data (a login, a path, a work order) is never added here.
WHERE_NAMES = frozenset({
    "schema_version", "taken_at", "line", "store", "label", "queue", "rules", "rules_digest", "nulled",
    *SNAPSHOT_FIELDS, *(f for _, fields in SNAPSHOT_FIELDS.values() for f in fields),
    *FLOOR_SETS, *(f for fields in RULE_FIELDS.values() for f in fields), *ROADMAP_NAMES, *VERDICT_NAMES,
    BASELINE_SET, "region", "parameters", *BASE_PARAMS, *BASE_PARAM_KEYS, *BASE_PEOPLE_KEYS,
    POLICY_SET, *POLICY_KEYS, *POLICY_STREAMS, "fix_rate_floor", "words", "period", "supply_target_d",
    "signals", *SIGNAL_FIELDS, *SIGNAL_NUMBERS, "recommendations", *REC_FIELDS, "loop", "periods", *LOOP_PERIOD,
    "median", "count", "accepted", "changed", "declined", "result", "hours",
    *USAGE_NAMES, *FACTORY_NAMES, "liveness", *BUG_NAMES, *QUALITY_NAMES, *KPI_NAMES, *PERIOD_NAMES, *REPLAY_NAMES, *VALUE_NAMES, *COST_NAMES, *ASK_NAMES, *STALL_NAMES, "needs", *NEED_FIELDS, "open_chores", *CHORE_FIELDS,
})

# The place of each key that build_snapshot writes, as a tuple of names (a list adds no name): ("items", "id"),
# ("rules", "streams", "milestones"), ("roadmap", "stories", "planned_start_date"). The guard skips a key of the
# snapshot only at such a place (STORY-579, D-7676): a key with the same text at another place comes from data, so the
# guard searches it. A story that adds a key to build_snapshot adds its place here. A place that is missing only makes
# the guard search that key.
SNAPSHOT_LAYOUT = frozenset({
    *((k,) for k in ("schema_version", "taken_at", "line", "queue", "rules", "rules_digest", "nulled", "roadmap",
                     "defects", *SNAPSHOT_FIELDS)),
    ("line", "store"), ("line", "label"), ("roadmap", "commit"), ("roadmap", "committed_at"),
    ("roadmap", "source"), ("roadmap", "read_at"),
    *((s, f) for s, (_, fields) in SNAPSHOT_FIELDS.items() for f in fields),
    *(("rules", n) for n in FLOOR_SETS), *(("rules", n, f) for n, fields in RULE_FIELDS.items() for f in fields),
    ("rules", POLICY_SET), *(("rules", POLICY_SET, k) for k in (*POLICY_KEYS, "fix_rate_floor")),
    ("rules", BASELINE_SET), *(("rules", BASELINE_SET, k) for k in ("region", "parameters", "people")),
    *(("rules", BASELINE_SET, "parameters", n) for n in BASE_PARAMS),
    *(("rules", BASELINE_SET, "parameters", n, k) for n in BASE_PARAMS for k in BASE_PARAM_KEYS),
    *(("rules", BASELINE_SET, "people", k) for k in BASE_PEOPLE_KEYS),
    ("signals",), *(("signals", k) for k in SIGNAL_FIELDS), *(("signals", "numbers", k) for k in SIGNAL_NUMBERS),
    ("recommendations",), *(("recommendations", k) for k in REC_FIELDS),
    ("loop",), ("loop", "clear_wait_h"), ("loop", "periods"), *(("loop", "periods", k) for k in LOOP_PERIOD),
    ("loop", "periods", "decision_hours", "median"), ("loop", "periods", "decision_hours", "count"),
    *(("loop", "periods", "decisions", k) for k in ("accepted", "changed", "declined")),
    *(("loop", "periods", "actions", k) for k in ("id", "decision", "result", "hours")),
    *(("recommendations", "numbers", k) for k in SIGNAL_NUMBERS),
    ("rules", POLICY_SET, "goal", "words"), ("rules", POLICY_SET, "goal", "period"),
    *(("rules", POLICY_SET, k, st) for k in ("wip_limit", "supply_target_d", "share") for st in POLICY_STREAMS),
    ("value", "cards", "supply_target_d"),
    *(("roadmap", k) for k in ROADMAP_FIELDS),
    *(("roadmap", k, f) for k, fields in ROADMAP_FIELDS.items() for f in fields),
    *(("defects", k) for k in DEFECT_KINDS), *(("defects", k, f) for k in DEFECT_KINDS for f in ("count", "ids")),
    ("verdicts",), ("verdicts", "floor"), ("verdicts", "floor", "level"), ("verdicts", "floor", "state"),
    ("verdicts", "lines"), *(("verdicts", "lines", f) for f in ("label", "level", "state")),
    ("verdicts", "stations"), *(("verdicts", "stations", f) for f in ("station", "level", "sessions", "reasons")),
    *(("verdicts", "stations", "reasons", r) for r in VERDICT_REASONS),
    ("verdicts", "orders"), *(("verdicts", "orders", f) for f in ("id", "level", "reasons")),
    *(("verdicts", "orders", "reasons", r) for r in VERDICT_REASONS),
    ("factory",), ("factory", "run"), ("factory", "last_handoff_at"), ("factory", "session_list"),
    ("sessions", "liveness"),
    ("usage",), *(("usage", k) for k in ("line", "overhead", "not_tied", "state", "charges", *USAGE_GROUPS)),
    *(("usage", k, f) for k in ("line", "overhead", "not_tied") for f in USAGE_TOTALS),
    *(("usage", "charges", f) for f in ("rule", "stream", *USAGE_TOTALS)),
    ("cost",), *(("cost", k) for k in ("estimate", "scope", "prices_max_age_d", "prices_age_d", "prices_state", "state",
                                     "checked_at", "weekly_hours", "unpriced_models", "periods", "people", "features",
                                     "milestones")),
    *(("cost", "periods", k) for k in COST_PERIOD_FIELDS), ("cost", "periods", "streams", "stream"),
    ("cost", "periods", "streams", "usd"), *(("cost", "people", k) for k in PEOPLE_FIELDS),
    ("cost", "features", "feature"), ("cost", "features", "usd"), ("cost", "milestones", "milestone"),
    ("cost", "milestones", "usd"), *(("rules", "prices", "people", k) for k in PEOPLE_INPUT),
    ("value",), *(("value", k) for k in ("supply_red_d", "supply_watch_d", "measured", "cards")),
    *(("value", "cards", k) for k in VALUE_CARD), *(("value", "cards", "periods", k) for k in VALUE_PERIOD),
    *(("value", "cards", "periods", "scopes", sc) for sc in ("line", "roadmap")),
    *(("value", "cards", "periods", "scopes", sc, k) for sc in ("line", "roadmap") for k in (*VALUE_COUNTS, "previous")),
    *(("value", "cards", "periods", "scopes", sc, "previous", k) for sc in ("line", "roadmap") for k in VALUE_COUNTS),
    ("value", "cards", "next", "verb"), ("value", "cards", "next", "features"),
    ("value", "cards", "landed_series", "at"), ("value", "cards", "landed_series", "landed"),
    ("quality",), *(("quality", k) for k in ("fix_rate_red", "periods", "open_problems", "escape_rate",
                                            "security_findings")),
    *(("quality", "periods", k) for k in ("period", "level", "word", "previous", *QUALITY_FIELDS)),
    *(("quality", "periods", "previous", k) for k in QUALITY_FIELDS),
    *(("quality", "periods", *at, k) for at in ((), ("previous",)) for k in ("escape", "security")),
    *(("quality", "periods", *at, kind, f) for at in ((), ("previous",))
      for kind, fields in (("escape", ESCAPE_FIELDS), ("security", SECURITY_FIELDS)) for f in fields
      if not at or f != "level"),
    ("quality", "open_problems", "at"), ("quality", "open_problems", "open"),
    ("quality", "open_normal_low"), ("quality", "open_normal_high"),
    ("period",), ("period", "selected"), *(("period", "selected", k) for k in ("kind", "from", "to", "days", "release")),
    ("period", "releases"), ("period", "releases", "pr"), ("period", "releases", "at"),
    ("replay",), *(("replay", k) for k in ("from", "to", "start", "steps", "cut")),
    *(("replay", "start", k) for k in ("id", "state", "role")),
    *(("replay", "steps", k) for k in ("at", "id", "from", "to", "role")),
    ("kpis",), ("kpis", "normal_days"), ("kpis", "cards"),
    *(("kpis", "cards", card) for card in KPI_PLAN),
    *(("kpis", "cards", card, kpi) for card, kpis in KPI_PLAN.items() for kpi in kpis),
    *(("kpis", "cards", card, kpi, period) for card, kpis in KPI_PLAN.items() for kpi, periods in kpis.items()
      for period in periods),
    *(("kpis", "cards", card, kpi, period, f) for card, kpis in KPI_PLAN.items() for kpi, periods in kpis.items()
      for period in periods for f in KPI_FIELDS),
    ("bugs",), ("bugs", "periods"), ("bugs", "periods", "period"),
    *(("bugs", "periods", k) for k in ("found", "addressed")),
    *(("bugs", "periods", k, f) for k in ("found", "addressed") for f in ("id", "found_at", "addressed_at")),
    ("open_asks", "options"), ("open_asks", "options", "words"), ("open_asks", "options", "recommended"),
    ("open_asks", "answer"),
    ("open_chores",), *(("open_chores", f) for f in CHORE_FIELDS),
    ("stalls",), ("stalls", "limit_hours"), ("stalls", "streams"),
    *(("stalls", "streams", f) for f in ("stream", "last_landed_at", "age_minutes", "state", "words")),
    ("needs",), *(("needs", f) for f in NEED_FIELDS),
    *(("usage", k, f) for k, name in USAGE_GROUPS.items() for f in (name, *USAGE_TOTALS)),
})

GUARD_MIN_CHARS = 4


def scrub_baseline(scrub, base):
    """The rule set baseline in the snapshot (PLAN-STORY-667): the region, each parameter of BASE_PARAMS and each line
    item, each kept only when it has its form. Each other value is null (a parameter) or left out (a line item), and is
    counted in nulled."""
    if not isinstance(base, dict):
        scrub.nulled += 1
        return None
    params = base.get("parameters") if isinstance(base.get("parameters"), dict) else {}
    kept = {}
    for name in BASE_PARAMS:
        p = params.get(name)
        if base_param_ok(name, p):
            kept[name] = dict(p)
        else:
            kept[name] = None
            scrub.nulled += 1
    people = base.get("people") if isinstance(base.get("people"), list) else []
    good = [dict(x) for x in people if base_person_ok(x)]
    scrub.nulled += len(people) - len(good)
    return {"region": scrub.value(_BASE_REGION, base.get("region")), "parameters": kept, "people": good}


class Scrubber:
    """Keep a value only when it has the form of its field, and count each value that it replaces."""

    def __init__(self):
        self.nulled = 0

    def value(self, form, value):
        """FORM is a regex (fullmatch), a set of words, a `range` (a whole number inside it; a boolean and a
        float are no whole number), or a MapForm (a JSON object: it keeps each good entry and counts each other)."""
        if value is None:
            return None
        if isinstance(form, MapForm):
            if not isinstance(value, dict):
                self.nulled += 1
                return None
            kept = {}
            for k, v in value.items():
                if isinstance(k, str) and form.key.fullmatch(k) and isinstance(v, str) and v in form.value:
                    kept[k] = v
                else:
                    self.nulled += 1
            return kept
        if isinstance(form, PriceTable):
            if not isinstance(value, dict):
                self.nulled += 1
                return None
            kept = {}
            for name, entry in value.items():
                good = form.keep(name, entry)
                if good is None:
                    self.nulled += 1
                else:
                    kept[name] = good
            return kept
        if isinstance(form, PeopleList):
            if not isinstance(value, list):
                self.nulled += 1
                return None
            kept = [form.keep(x) for x in value]
            self.nulled += sum(1 for x in kept if x is None)
            return [x for x in kept if x is not None]
        if isinstance(form, Between):
            ok = value in form
        elif isinstance(form, range):
            ok = type(value) is int and value in form
        else:
            ok = isinstance(value, str) and (value in form if isinstance(form, set) else form.fullmatch(value))
        if ok:
            return value
        self.nulled += 1
        return None


def read_floor_config(path, name):
    """Read and check the floor configuration at PATH. Return its 3 rule sets, and the set policies when the file has
    it (STORY-597). Raise UsageError (exit 1).

    NAME names the file in each message: FLOOR_CONFIG for the default file, or "the file of --config". A message never
    holds PATH or a part of it, and never a key or other text read from the file; the key names that it prints come
    from the script (STORY-488)."""
    keys = ["schema_version"] + FLOOR_SETS
    where = f"the floor configuration ({name})"
    if not os.path.exists(path):
        raise UsageError(f"no floor configuration: {name} does not exist; run /sofa:setup (step 5.7), "
                         "or make it with sofa-state floor init --write")
    try:
        with open(path, "rb") as f:
            raw = f.read(FLOOR_MAX_BYTES + 1)
    except OSError as e:
        raise UsageError(f"{where} cannot be read: {e.strerror or type(e).__name__}") from None
    if len(raw) > FLOOR_MAX_BYTES:
        raise UsageError(f"{where} is over {FLOOR_MAX_BYTES} bytes")
    try:
        data = json.loads(raw)
    except (ValueError, RecursionError) as e:
        raise UsageError(f"{where} is not JSON: {e if isinstance(e, json.JSONDecodeError) else type(e).__name__}") from None
    if not isinstance(data, dict):
        raise UsageError(f"{where}: the top level is not a JSON object")
    if "schema_version" in data:
        version = data["schema_version"]
        if type(version) is int and version > FLOOR_REVISIONS[-1]:
            raise UsageError(f"{where}: schema_version is newer than this plugin reads; update the sofa plugin")
        if type(version) is not int or version not in FLOOR_REVISIONS:
            raise UsageError(f"{where}: schema_version is not 1 or 2")
        if version == 2:
            keys = keys + [BASELINE_SET]
    for key in keys:
        if key not in data:
            raise UsageError(f"{where}: {key} is missing")
    for key in keys[1:]:
        if not isinstance(data[key], dict):
            raise UsageError(f"{where}: {key} is not a JSON object")
    if any(key not in keys and key != POLICY_SET for key in data):
        raise UsageError(f"{where}: a key is unknown; the keys of the file are "
                         f"{', '.join(keys)} and {POLICY_SET} (optional)")
    if BASELINE_SET in data:
        for field in ("people", "weekly_hours"):
            if field in data["prices"]:
                raise UsageError(f"{where}: prices.{field} is not a key of revision 2; it is in {BASELINE_SET}")
        check_baseline(data[BASELINE_SET], where)
    for (rule_set, field), (form, words) in STRICT_FIELDS.items():
        if field in data[rule_set]:
            value = data[rule_set][field]
            ok = value in form if isinstance(form, Between) else (type(value) is int and value in form)
            if not ok:
                raise UsageError(f"{where}: {rule_set}.{field} is not {words}")
    if POLICY_SET in data:
        check_policies(data[POLICY_SET], where)
    # A file with no key policies keeps the digest of its 3 rule sets (STORY-597: the digest holds the policies only
    # when the file gives them).
    # A revision 1 file keeps the digest of its 3 rule sets; revision 2 adds baseline (PLAN-STORY-667).
    return {key: data[key] for key in keys[1:] + ([POLICY_SET] if POLICY_SET in data else [])}


def dump(obj, ascii_only=True):
    """The one JSON text of this module: sorted keys, no space, so the same state gives the same text."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=ascii_only)


# --- the roadmap of the snapshot (STORY-519, ADR-0018) ---
# The roadmap comes from the commit that `refs/remotes/origin/main` names in the repository of the store, and from no
# other place: never a work tree, the index or HEAD. The script makes no fetch, and no call can start a network call.
ROADMAP_FAILED = "cannot read the roadmap"
ROADMAP_TAIL = "no snapshot written"
ROADMAP_REF = "refs/remotes/origin/main"
NO_LAZY_FETCH = {"GIT_NO_LAZY_FETCH": "1"}
_PAGE_LINE = re.compile(r"([A-Za-z][A-Za-z0-9_]*):(?: (.*))?")


def page_fields(text):
    """The 8 fields of PAGE_KEYS from the frontmatter of the page TEXT, as {key: raw text}.

    The frontmatter is the lines after a first line `---` and before the next line `---`; a page with no such block
    has no fields. A line that starts with a letter and has `: ` (or ends with `:`) is a top-level key; an indented
    line belongs to the key above it and is not read. The value is the text after `: ` with 1 pair of `'` or `"` at
    its ends taken off. An empty value, `null` and `~` mean no value, so the key is left out. A line of the body is
    not read. No YAML library: the script uses the standard library only."""
    lines = text.split("\n")
    if not lines or lines[0].rstrip() != "---":
        return {}
    fields = {}
    for line in lines[1:]:
        line = line.rstrip("\r")
        if line.rstrip() == "---":
            break
        m = _PAGE_LINE.fullmatch(line.rstrip())
        if not m or m.group(1) not in PAGE_KEYS or m.group(1) in fields:
            continue
        value = (m.group(2) or "").strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
            value = value[1:-1]
        elif value in ("", "null", "~"):
            continue
        fields[m.group(1)] = value
    else:
        return {}  # no closing line: the page has no block, so the lines of its body are no fields
    return fields


def origin_main(db_path, failed):
    """(Git, commit) of `refs/remotes/origin/main` in the repository of the store at DB_PATH, or None when the store is
    not `<top level of a repository>/.sofa/state.db` or the repository has no such ref. FAILED starts the text of a
    git error (UsageError, exit 1). See read_roadmap for the rules of each step."""
    sofa = os.path.dirname(os.path.realpath(db_path))
    if os.path.basename(sofa) != ".sofa":
        return None
    repo = os.path.dirname(sofa)
    git = Git(repo, ROADMAP_FAILED, ROADMAP_TAIL)
    rc, top, err = git.run("rev-parse", "--show-toplevel", extra={"LC_ALL": "C"})
    if rc != 0:
        if err.startswith("fatal: not a git repository"):
            return None
        raise git.failure("rev-parse", rc, err)
    if os.path.realpath(top.strip()) != repo:
        return None
    # A for-each-ref pattern also gives each ref under it (refs/remotes/origin/main/x), so only the line of the exact
    # name counts (STORY-579). `rev-parse --verify refs/remotes/origin/main` is not exact either: with no such ref, it
    # gives the commit of a branch refs/heads/refs/remotes/origin/main.
    lines = git.must("for-each-ref", "--format=%(refname) %(objecttype) %(objectname)", ROADMAP_REF,
                     extra=NO_LAZY_FETCH).split("\n")
    exact = [line.split(" ") for line in lines if line.split(" ", 1)[0] == ROADMAP_REF]
    if not exact:
        return None
    if len(exact[0]) != 3 or not _COMMIT.fullmatch(exact[0][2]):
        raise git.failure("for-each-ref", 0, "the ref names no object id")
    if exact[0][1] != "commit":
        raise git.failure("for-each-ref", 0, "the ref names no commit")
    commit = exact[0][2]
    return git, commit


LANDED_FAILED = "cannot read the landed changes"


def read_landed(db_path):
    """The landed changes of origin/main (STORY-520, Done when 3): {PR number: (type, area, roadmap ids, time)} from the
    subjects of its last LANDED_LIMIT commits, newest first, or None as `origin_main` gives None. Only a subject of the
    form `type(scope): text (#N)` is a landed change. The area is the first scope, or `test` for the type test. The time
    is the commit time (STORY-603). A PR keeps its newest commit."""
    found = origin_main(db_path, LANDED_FAILED)
    if found is None:
        return None
    git, commit = found
    out = git.must("log", "--no-show-signature", f"-n{LANDED_LIMIT}", "--format=%ct %s", commit, extra=NO_LAZY_FETCH)
    landed = {}
    for entry in out.split("\n"):
        stamp, _, line = entry.partition(" ")
        m = _LANDED.fullmatch(line.strip())
        if not m or m.group(3) in landed:
            continue
        kind = m.group(1).lower()
        area = "test" if kind == "test" else (m.group(2) or "").split(",")[0].strip().lower()
        when = (datetime.fromtimestamp(int(stamp), timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                if stamp.isascii() and stamp.isdigit() else None)
        landed[m.group(3)] = (kind, area, _JOB_ITEM.findall(line), when)
    return landed


def read_roadmap(db_path):
    """The roadmap of the store at DB_PATH: (commit, committed_at, pages), or None (STORY-519, rows 2, 5 and 12).

    PAGES is a list of (kind, id, fields), with KIND one of the keys of ROADMAP_PAGES and FIELDS from `page_fields`.
    The result is None in 3 cases only: the store is not `<top level of a repository>/.sofa/state.db`, the repository
    has no `refs/remotes/origin/main`, or its commit holds no page. A git call that fails, or that does not end in
    `SOFA_GIT_TIMEOUT`, raises UsageError (exit 1), also a blob that git does not hold with exit 0. That holds for
    the first call too: the form `<folder>/.sofa/state.db` is checked with no git, and then `rev-parse
    --show-toplevel` runs through `Git.run`. Only the answer `not a git repository` (the folder is in no repository)
    and a top level that is another folder give None; each other failure (for example `dubious ownership`, exit 128)
    raises (fix round 1)."""
    found = origin_main(db_path, ROADMAP_FAILED)
    if found is None:
        return None
    git, commit = found
    # --no-show-signature: with `log.showSignature=true` git prints the lines of gpg on stdout before the format, and
    # GitHub signs the merge commits of main (fix round 1).
    stamp = git.must("show", "-s", "--no-show-signature", "--format=%ct", commit, extra=NO_LAZY_FETCH).strip()
    if not (stamp.isascii() and stamp.isdigit()):
        raise git.failure("show", 0, "the commit has no time")
    committed_at = datetime.fromtimestamp(int(stamp), timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    tree = git.must("ls-tree", "-r", "-z", commit, "--", *(f"{ROADMAP_DIR}/{k}" for k in ROADMAP_PAGES),
                    extra=NO_LAZY_FETCH)
    found = []  # (kind, id, blob id), in the order of the tree
    for entry in tree.split("\0"):
        meta, _, path = entry.partition("\t")
        parts = meta.split()
        m = _PAGE_PATH.fullmatch(path)
        # A link (mode 120000) and each other entry that is no file are not read.
        if len(parts) != 3 or not m or parts[1] != "blob" or not parts[0].startswith("100"):
            continue
        if m.group(2) != ROADMAP_PAGES[m.group(1)]:
            continue
        if not _COMMIT.fullmatch(parts[2]):
            raise git.failure("ls-tree", 0, "an entry has no object id")
        found.append((m.group(1), f"{m.group(2)}-{m.group(3)}", parts[2]))
    if not found:
        return None
    data = git.must("cat-file", "--batch", stdin="".join(f"{oid}\n" for _, _, oid in found).encode("ascii"),
                    extra=NO_LAZY_FETCH, binary=True)
    pages, pos = [], 0
    for kind, page_id, oid in found:
        end = data.find(b"\n", pos)
        head = data[pos:end].decode("ascii", errors="replace").split(" ") if end >= 0 else []
        if len(head) == 2 and head[1] == "missing":
            # A partial clone does not hold the blob, and git can exit 0.
            raise git.failure("cat-file", 0, "a page blob is not in the repository")
        if len(head) != 3 or head[0] != oid or head[1] != "blob" or not (head[2].isascii() and head[2].isdigit()):
            raise git.failure("cat-file", 0, "the output has no header of a blob")
        size = int(head[2])
        body = data[end + 1:end + 1 + size]
        if len(body) != size or data[end + 1 + size:end + 2 + size] != b"\n":
            raise git.failure("cat-file", 0, "the output ends inside a blob")
        pos = end + 2 + size
        # The cut is by bytes, and only the page is decoded.
        pages.append((kind, page_id, page_fields(body.decode("utf-8", errors="replace"))))
    return commit, committed_at, pages


def read_selected_roadmap(db_path):
    """Use Plan only when the main ADLC selects it. Keep the Product reader unchanged."""
    sofa = Path(db_path).resolve().parent
    candidate = sofa.parent
    if sofa.name != ".sofa" or not (candidate / "docs/adlc.md").is_file():
        return read_roadmap(db_path)
    try:
        try:
            root = main_repo(candidate)
        except PlanFailure:
            # A legacy non-repository store keeps the null roadmap of the Product reader.
            _, backend, _ = selection(candidate, known_main=True)
            if backend == "product":
                return read_roadmap(db_path)
            raise
        root, backend, profile = selection(root, known_main=True)
        if backend == "product":
            return read_roadmap(db_path)
        records = Plan(root, profile).validate()
        aliases = {}
        for record in records:
            fields = record["fields"]
            for name in [record.get("id"), record.get("native_id"), *(fields.get("aliases") or [])]:
                if isinstance(name, str):
                    aliases[name] = record.get("id")

        def relation(value, folder):
            if value is None:
                return None
            if not isinstance(value, str):
                return value
            identifier = Path(value).stem if "/" in value or value.endswith(".md") else value
            identifier = aliases.get(identifier, identifier)
            return f"/{folder}/{identifier}.md"

        pages, kept = [], []
        for record in records:
            fields, identifier = record["fields"], record.get("id")
            if fields.get("type") in RECORD_TYPES:
                # PLAN-STORY-719 (ADR-0059): only the 5 fields that the counts need; never an id or a text.
                kept.append({key: fields.get(key) for key in RECORD_KEYS})
                continue
            kind = {"Milestone": "milestones", "Feature": "features", "Story": "stories"}.get(fields.get("type"))
            if kind is None:
                continue
            if not isinstance(identifier, str) or not ROADMAP_FIELDS[kind]["id"].fullmatch(identifier):
                raise PlanFailure("Plan list returned an invalid roadmap id")
            allowed = {key: fields[key] for key in PAGE_KEYS if key in fields}
            if kind != "milestones" and "effective_state" in record:
                allowed["state"] = record["effective_state"]
            if "milestone" in allowed:
                allowed["milestone"] = relation(allowed["milestone"], "milestones")
            if "parent" in allowed:
                allowed["parent"] = relation(allowed["parent"], "features")
            pages.append((kind, identifier, allowed))
        return {"pages": pages, "read_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "records": kept}
    except PlanFailure as exc:
        raise UsageError(f"{ROADMAP_FAILED}: {exc}; {ROADMAP_TAIL}") from None


def roadmap_section(scrub, streams, roadmap):
    """The section `roadmap` and the key `defects` for ROADMAP from `read_roadmap` (rows 7, 10 and 11 of STORY-519).

    STREAMS is the scrubbed `rules.streams`, so a bad entry of the file has no effect. A stream: a milestone, its entry;
    a feature, its entry, else the stream of its milestone; a story, the stream of its feature, else (its feature has
    no page at the commit) the stream of its own milestone line, else null. A bad link or value is null and counts 1; a
    key that the page does not have is null and counts nothing. Return (roadmap, defects)."""
    if isinstance(roadmap, dict):
        commit, committed_at, pages = None, None, roadmap["pages"]
    else:
        commit, committed_at, pages = roadmap
    by_milestone, by_feature = streams.get("milestones") or {}, streams.get("features") or {}
    kinds = {k: sorted(((pid, f) for kind, pid, f in pages if kind == k),
                       key=lambda x: (int(x[0].rsplit("-", 1)[1]), x[0])) for k in ROADMAP_PAGES}

    def link(form, raw):
        got = scrub.value(form, raw)
        return form.fullmatch(got).group(1) if got else None

    def item(kind, raw):
        return {f: scrub.value(form, raw.get(f)) for f, form in ROADMAP_FIELDS[kind].items()}

    milestones = [item("milestones", {**f, "id": pid, "stream": by_milestone.get(pid)}) for pid, f in kinds["milestones"]]
    features, feature_stream = [], {}
    for pid, f in kinds["features"]:
        milestone = link(_MILESTONE_LINK, f.get("milestone"))
        feature_stream[pid] = by_feature.get(pid) or by_milestone.get(milestone)
        features.append(item("features", {**f, "id": pid, "milestone": milestone, "stream": feature_stream[pid]}))
    stories = []
    for pid, f in kinds["stories"]:
        feature, milestone = link(_FEATURE_LINK, f.get("parent")), link(_MILESTONE_LINK, f.get("milestone"))
        stream = feature_stream[feature] if feature in feature_stream else by_milestone.get(milestone)
        stories.append(item("stories", {**f, "id": pid, "feature": feature, "milestone": milestone, "stream": stream}))
    ids = [m["id"] for m in milestones if m["stream"] is None] + [x["id"] for x in features if x["stream"] is None]
    section = {"commit": commit, "committed_at": committed_at, "milestones": milestones, "features": features,
               "stories": stories}
    if isinstance(roadmap, dict):
        section.update(source="plan", read_at=roadmap["read_at"])
    return section, {"no_stream": {"count": len(ids), "ids": ids}}


def ask_needs(snap):
    """Each open ask of SNAP with its station, its level and its work order: decision 8 and the rules A1 to A3 of
    STORY-448, in 1 place, so the verdicts and the list `needs` (STORY-449) give the same level for each ask
    (CONVENTION-04). The station is the role of the session that holds the item whose id is the story of the ask, else
    of the session that holds a work order of that story (`<story>-...`), else hitl. The work order is that item."""
    now = parse_iso(snap["taken_at"])
    limit = snap["rules"]["health"].get("need_critical_seconds") or VERDICT_DEFAULTS["need_critical_seconds"]
    role = {s["name"]: s["role"] or NO_ROLE for s in snap["sessions"] if s["name"]}
    holder = {i["id"]: i["session"] for i in snap["items"] if i["id"] and i["session"] in role}
    out = []
    for ask in snap["open_asks"]:
        story = ask["story"]
        item = story if story in holder else next((i for i in holder if story and i.startswith(story + "-")), None)
        overdue = ask["opened_at"] is not None and (now - parse_iso(ask["opened_at"])).total_seconds() > limit
        if overdue:
            level, reason = "critical", "ask_overdue"  # A3
        elif ask["priority"] == ASK_NOW:
            level, reason = "serious", "ask_blocks_now"  # A1
        else:
            level, reason = "caution", "ask_blocks_later"  # A2
        out.append({"id": ask["id"], "station": role[holder[item]] if item else ASK_STATION, "level": level,
                    "reason": reason, "work_order": item, "opened_at": ask["opened_at"],
                    "acknowledged_at": ask.get("acknowledged_at")})
    return out


def needs_section(snap):
    """The key `needs` (STORY-449): the needs-you list of the line, the open hitl cards (design record of
    PLAN-STORY-666, section 6, rule 4), the most urgent first, then the oldest first. Each need names the line, the
    station and the work order, and gives how long it waited and if it is new (no person acknowledged it). The words of a
    card stay in `open_asks`, under the same id."""
    now = parse_iso(snap["taken_at"])
    rows = sorted(ask_needs(snap), key=lambda n: (-VERDICT_LEVELS.index(n["level"]), n["opened_at"] or "9", n["id"] or ""))
    return [{"id": n["id"], "level": n["level"], "line": snap["line"]["label"], "station": n["station"],
             "work_order": n["work_order"],
             "waited_seconds": int((now - parse_iso(n["opened_at"])).total_seconds()) if n["opened_at"] else None,
             "new": n["acknowledged_at"] is None} for n in rows]


# PLAN-STORY-1044, section 2: the id of a check order, `PR-<n>-<kind>` with a review kind word, `recheck` or
# `domain-review` (the kind words of station Rule 6).
_CHECK_ORDER = re.compile(r"PR-[0-9]+-(.+)")


def check_order(order_id):
    """True when ORDER_ID is a check order of a PR (PLAN-STORY-1044, section 2). Each other order is an own order, and
    its holder is the Author of its PR."""
    m = _CHECK_ORDER.fullmatch(order_id or "")
    return bool(m) and (m.group(1).startswith(_REVIEW_WORDS + ("recheck",)) or m.group(1) == "domain-review")


def waiting_orders(con):
    """{(session, work order)} of each waiting station (PLAN-STORY-1300): a story station that the orchestrator stopped
    after `REVIEW`, and that `sofa-claim-renew` registered. A registration whose claim is lost needs the operator, so it
    is not here. A renewal result counts only for the registration with the same `since`."""
    def read(prefix):
        # An empty value (the registration ended) stays text, so it is left out.
        return {key[len(prefix):]: value for key, raw in _kv_prefix(con, prefix)
                if isinstance(value := _json_or_text(raw), dict)}

    renewals = read("claim.renew.")
    lost = {(story, r.get("since")) for story, r in renewals.items() if r.get("state") == "lost"}
    return {(w.get("station"), f"{story}-station") for story, w in read("station.wait.").items()
            if (story, w.get("since")) not in lost}


def verdict_section(snap, team_state, waits=frozenset()):
    """The section `verdicts` of SNAP (STORY-448): 1 level for the floor, each line and each station, and 1 state for the
    floor and each line. The rules are in the spec: the levels L1 to L7 and A1 to A3, the verdicts V1 to V3, and the
    states S1 to S5. It reads only the scrubbed sections of SNAP, so a verdict never holds a value that the snapshot
    does not hold. TEAM_STATE is the kv value `team.state` (rule S1). WAITS is `waiting_orders`."""
    now = parse_iso(snap["taken_at"])
    health = snap["rules"]["health"]
    limit = {k: health.get(k) or v for k, v in VERDICT_DEFAULTS.items()}

    def older(text, seconds):
        return text is not None and (now - parse_iso(text)).total_seconds() > seconds

    def top(levels):
        return max(levels, key=VERDICT_LEVELS.index, default="off")

    stations = {}

    def note(station, level, reason=None):
        entry = stations.setdefault(station, {"levels": [], "reasons": {}, "sessions": 0})
        entry["levels"].append(level)
        if reason:
            entry["reasons"][reason] = entry["reasons"].get(reason, 0) + 1

    work = {}  # decision 6: the open work of each session
    for item in snap["items"]:
        if item["session"] and item["stage"] in OPEN_STAGES:
            work.setdefault(item["session"], []).append(item)
    live = working = False
    orders = []  # STORY-451: the level of each open work order, and the reason that gives it

    def order(item, level, reason=None):
        # The reason is a key of `reasons`, as for a station, so the guard skips it by its place (STORY-579): a login
        # inside a reason word does not stop the snapshot.
        if not _ROADMAP_ID.fullmatch(item["id"] or ""):
            orders.append({"id": item["id"], "level": level, "reasons": {reason: 1} if reason else {}})
    for s in snap["sessions"]:
        if not s["name"]:
            continue
        station, items = s["role"] or NO_ROLE, work.get(s["name"], [])
        stations.setdefault(station, {"levels": [], "reasons": {}, "sessions": 0})["sessions"] += 1
        # PLAN-STORY-1044, section 1: the probe word decides; a row with no `liveness` reads as unknown.
        word = s.get("liveness") or LIVENESS_WORDS[2]
        if word == LIVENESS_WORDS[2] and items:
            note(station, "caution", "unknown_with_work")  # L2b
            for item in items:
                order(item, "caution", "unknown_with_work")
            live = live or effective_state(s) == "live"  # section 4: a failed read never makes the line stopped
            continue
        if effective_state(s) != "live":
            # L2c (PLAN-STORY-1300): the order of a waiting station waits for the merge of its PR.
            stopped = [item for item in items if (s["name"], item["id"]) not in waits]
            if not items:
                note(station, "off")  # L1
            elif stopped:
                note(station, "serious", "stopped_with_work")  # L2
            else:
                note(station, "caution", "waiting")
            for item in items:
                order(item, *(("serious", "stopped_with_work") if item in stopped else ("caution", "waiting")))
            continue
        live = True
        note(station, "standing by")  # L3
        busy = False  # section 3: the session adds 1 to `reasons.working`, whatever its count of working orders
        for item in items:
            author_waits = item["state"] == "in review" and not check_order(item["id"])
            if item["state"] in WORKING_STATES and item["stage"] == "open" and not author_waits:
                note(station, "working")  # L4
                order(item, "working", "working")
                busy = working = True
            elif item["state"] == "waiting" or (author_waits and item["stage"] == "open"):
                note(station, "caution", "waiting")  # L5, L4b
                order(item, "caution", "waiting")
            elif item["state"] == "blocked":  # L6
                overdue = older(item["updated_at"], limit["need_critical_seconds"])
                note(station, "critical" if overdue else "serious", "blocked_overdue" if overdue else "blocked")
                order(item, "critical" if overdue else "serious", "blocked_overdue" if overdue else "blocked")
            else:
                order(item, "standing by")  # open and not started (backlog, ready)
        if busy:
            entry = stations[station]["reasons"]
            entry["working"] = entry.get("working", 0) + 1
        if items and word == LIVENESS_WORDS[0] and older(s["last_heartbeat"], limit["heartbeat_stale_seconds"]):
            note(station, "caution", "stale_heartbeat")  # L7
    for need in ask_needs(snap):
        note(need["station"], need["level"], need["reason"])  # A1 to A3
    rows = [{"station": name, "level": top(e["levels"]), "sessions": e["sessions"], "reasons": e["reasons"]}
            for name, e in sorted(stations.items())]  # V1
    if team_state == "paused":
        state = "on hold"  # S1
    elif not live:
        state = "stopped"  # S2
    elif working:
        state = "working"  # S3
    elif snap["open_asks"] or any(i["stage"] == "on hold" for i in snap["items"]):
        state = "on hold"  # S4
    else:
        state = "standing by"  # S5
    lines = [{"label": snap["line"]["label"], "level": top(r["level"] for r in rows), "state": state}]  # V2
    floor_state = min((ln["state"] for ln in lines), key=LINE_STATES.index)
    return {"floor": {"level": top(ln["level"] for ln in lines), "state": floor_state},  # V3
            "lines": lines, "stations": rows, "orders": sorted(orders, key=lambda o: o["id"] or "")}


def stream_items(roadmap):
    """The stream of each STORY and FEATURE id of the section `roadmap`, also with no `PLAN-` prefix."""
    found = {}
    for kind in ("features", "stories"):
        for x in (roadmap or {}).get(kind) or []:
            if x["id"] and x["stream"]:
                found[x["id"]] = x["stream"]
                found.setdefault(x["id"].removeprefix("PLAN-"), x["stream"])
    return found


def landed_stream(change, item_stream, areas):
    """The stream of 1 landed change (STORY-603, Done when 1, with the rules of STORY-520 Done when 3): a fix type is
    quality; else the stream of a STORY or FEATURE id of its subject; else the stream of its area."""
    kind, area, ids, _ = change
    if _FIX.fullmatch(kind):
        return FIX_STREAM
    for rid in ids:
        if item_stream.get(rid) or item_stream.get(rid.removeprefix("PLAN-")):
            return item_stream.get(rid) or item_stream.get(rid.removeprefix("PLAN-"))
    return areas.get(area, AREA_OTHER)


def stall_section(rules, roadmap, landed, at):
    """The key `stalls` (STORY-603, Done when 3): for each stream, the time of its last landed change, its age in words,
    and `stalled` when it is `stream_stall_h` hours old or more, or when the stream has no landed change. With no landed
    changes (no repository or no origin/main), each state is `not measured`."""
    limit = (rules.get("health") or {}).get("stream_stall_h") or STREAM_STALL_DEFAULT
    areas = {**STREAM_DEFAULTS["areas"], **((rules.get("streams") or {}).get("areas") or {})}
    item_stream = stream_items(roadmap)
    last = {}
    for change in (landed or {}).values():
        stream, when = landed_stream(change, item_stream, areas), change[3]
        if when and (stream not in last or when > last[stream]):
            last[stream] = when
    end = parse_iso(at)
    out = []
    for stream in ["product", "quality", "operations"]:
        when = last.get(stream)
        if landed is None:
            state, age, words = "not measured", None, "not measured"
        elif when is None:
            state, age, words = "stalled", None, "Stalled: no landed change"
        else:
            age = max(0, int((end - parse_iso(when)).total_seconds() // 60))
            words = f"{age // 1440} d {age % 1440 // 60} h" if age >= 2880 else f"{age // 60} h {age % 60} min"
            state = "stalled" if age >= limit * 60 else "moving"
            words = f"Stalled: no change for {words}" if state == "stalled" else f"Last change {words} ago"
        out.append({"stream": stream, "last_landed_at": when, "age_minutes": age, "state": state, "words": words})
    return {"limit_hours": limit, "streams": out}


def charge_calls(con, scrub, rules, roadmap, landed, totals, add):
    """The keys `streams`, `roles`, `charges`, `not_tied` and `state` of the section `usage` (STORY-520).

    Each call goes to 1 stream by the rules C1 to C7 of the spec, from its job (the subject of the last TASK of its
    station, `usage_calls.job`) and the role of its station. RULES is the scrubbed `rules.streams`; ROADMAP the section
    `roadmap` (or None); LANDED the result of `read_landed` (or None)."""
    charge = make_charge(con, rules, roadmap, landed)
    cols = "COUNT(*), " + ", ".join(f"COALESCE(SUM(c.{c}), 0)" for c in USAGE_TOTALS[1:])
    streams, roles, charges = {}, {}, {}
    for row in con.execute(f"SELECT c.job, s.role, {cols} FROM usage_calls c LEFT JOIN sessions s ON s.name = c.session "
                           "GROUP BY c.job, s.role"):
        role = row[1] if row[1] else NO_ROLE
        rule, stream = charge(row[0], role)
        add(streams, stream, row[2:])
        add(charges, (rule, stream), row[2:])
        if rule == "role":
            add(roles, role, row[2:])
    zero = dict.fromkeys(USAGE_TOTALS, 0)
    order = ["product", "quality", "operations"]
    return {
        "streams": [{"stream": k, **streams.get(k, zero)} for k in order],
        "roles": [{"role": k if k == NO_ROLE else scrub.value(_ROLE, k), **t} for k, t in sorted(roles.items())],
        "charges": [{"rule": r, "stream": st, **t} for (r, st), t in
                    sorted(charges.items(), key=lambda x: (USAGE_CHARGE_RULES.index(x[0][0]), order.index(x[0][1])))],
        # A call whose rule gave no stream word (Done when 4 wants none): each rule ends in a word of STREAMS.
        "not_tied": {k: sum(t[k] for st, t in streams.items() if st not in order) for k in USAGE_TOTALS},
    }


def make_charge(con, rules, roadmap, landed):
    """The function charge(job, role) -> (rule, stream) of the rules C1 to C7 of STORY-520, for 1 snapshot. RULES is the
    scrubbed `rules.streams`."""
    areas = {**STREAM_DEFAULTS["areas"], **(rules.get("areas") or {})}
    role_map = {**STREAM_DEFAULTS["roles"], **(rules.get("roles") or {})}
    item_stream = stream_items(roadmap)
    landed = landed or {}
    rows = {r["id"]: r["pr"] for r in con.execute("SELECT id, pr FROM items")}
    pr_items = {}
    for rid, pr in rows.items():
        key = roadmap_prefix(rid).rstrip("-") or (rid if _ROADMAP_ID.fullmatch(rid) else "")
        if pr and key:
            pr_items.setdefault(str(pr).strip(), []).append(key)

    def stream_of(rid):
        return item_stream.get(rid) or item_stream.get(rid.removeprefix("PLAN-"))

    def story_of_pr(n):
        for rid in pr_items.get(n, []) + (landed[n][2] if n in landed else []):
            if stream_of(rid):
                return stream_of(rid)
        return None

    def charge(job, role):
        if not job:
            return "role", role_map.get(role, ROLE_OTHER)  # C7: the spend before the first job
        prs = _JOB_PR.findall(job)
        row_pr = str(rows.get(job.strip()) or "").strip()
        row_prs = [row_pr] if row_pr.isdigit() else []
        # C1: a job that names a fix or a bug, and a landed change of a fix type, for the PR of C3 or C4.
        if _FIX.search(job) or any(n in landed and _FIX.fullmatch(landed[n][0]) for n in prs + row_prs):
            return "fix", FIX_STREAM
        for rid in _JOB_ITEM.findall(job):
            if stream_of(rid):
                return "story", stream_of(rid)  # C2
        for rule, numbers in (("pr", prs), ("row", row_prs)):
            for n in numbers:
                if story_of_pr(n):
                    return rule, story_of_pr(n)  # C3, C4
        for n in prs + row_prs:
            if n in landed:
                return "area", areas.get(landed[n][1], AREA_OTHER)  # C5
        return "role", role_map.get(role, ROLE_OTHER)  # C6
    return charge


def usage_section(con, scrub, at, roadmap, rules=None, landed=None, windows=None):
    """The section `usage` (STORY-445, Done when 3): the token totals of the line, of its overhead (the calls with no
    work order), of each period that ends at AT, of each model, and of each feature and milestone of ROADMAP (the
    section `roadmap` of the snapshot; None gives null for both). Each group is a list of objects, so no key of the
    section comes from the store, and each model and id is scrubbed by its form."""
    cols = "COUNT(*), " + ", ".join(f"COALESCE(SUM({c}), 0)" for c in USAGE_TOTALS[1:])

    def totals(row):
        return dict(zip(USAGE_TOTALS, (int(v or 0) for v in row)))

    def add(into, key, row):
        old = into.setdefault(key, dict.fromkeys(USAGE_TOTALS, 0))
        for k, v in totals(row).items():
            old[k] += v

    periods = [{"period": name, **totals(con.execute(f"SELECT {cols} FROM usage_calls WHERE at > ? AND at <= ?",
                                                      (start, stop)).fetchone())}
               for name, start, stop, _, _ in windows or period_windows(at)]
    models = {}
    for row in con.execute(f"SELECT model, {cols} FROM usage_calls GROUP BY model ORDER BY model"):
        add(models, scrub.value(_MODEL, row[0]), row[1:])
    section = {"line": totals(con.execute(f"SELECT {cols} FROM usage_calls").fetchone()),
               "overhead": totals(con.execute(f"SELECT {cols} FROM usage_calls WHERE item IS NULL").fetchone()),
               "periods": periods,
               "models": [{"model": m, **t} for m, t in sorted(models.items(), key=lambda x: (x[0] is None, x[0] or ""))],
               "features": None, "milestones": None}
    section.update(charge_calls(con, scrub, rules or {}, roadmap, landed, totals, add))
    section["state"] = USAGE_STATES[0] if section["line"]["calls"] else USAGE_STATES[1]  # Done when 4
    if roadmap is None:
        return section
    story_of = {x["id"]: (x["feature"], x["milestone"]) for x in roadmap["stories"] if x["id"]}
    feature_of = {x["id"]: x["milestone"] for x in roadmap["features"] if x["id"]}
    features, milestones = {}, {}
    for row in con.execute(f"SELECT item, {cols} FROM usage_calls WHERE item IS NOT NULL GROUP BY item"):
        rid = roadmap_prefix(row[0]).rstrip("-") or (row[0] if _ROADMAP_ID.fullmatch(row[0]) else "")
        feature, milestone = story_of.get(rid) or (
            (rid, feature_of.get(rid)) if rid in feature_of else (None, rid if _MILESTONE_ID.fullmatch(rid) else None))
        if feature:
            add(features, feature, row[1:])
        if milestone:
            add(milestones, milestone, row[1:])
    order = lambda x: (int(x[0].rsplit("-", 1)[1]), x[0])  # noqa: E731
    section["features"] = [{"feature": k, **t} for k, t in sorted(features.items(), key=order)]
    section["milestones"] = [{"milestone": k, **t} for k, t in sorted(milestones.items(), key=order)]
    return section


def bug_section(con, scrub, at, windows=None):
    """The key `bugs` (STORY-446, Done when 3). A bug is a work order with the work type bug. It is found at the time
    of its first history row (else its picked_up_at), and addressed at the time of its last history row with a new
    state of ADDRESSED_STATES. A bug found in a period that ends at AT is in `found` of the period; a bug addressed in
    it is in `addressed`. Each entry has the id, found_at and addressed_at (null when not addressed)."""
    marks = ", ".join("?" for _ in ADDRESSED_STATES)
    rows = con.execute(f"""
        SELECT i.id,
               COALESCE((SELECT MIN(h.at) FROM item_history h WHERE h.item = i.id), i.picked_up_at) AS found_at,
               (SELECT MAX(h.at) FROM item_history h WHERE h.item = i.id AND h.new_state IN ({marks})) AS addressed_at,
               i.state
        FROM items i WHERE i.work_type = 'bug' ORDER BY i.id""", ADDRESSED_STATES).fetchall()
    periods = []
    for name, start, stop, _, _ in windows or period_windows(at):

        def entry(r):
            addressed = r["addressed_at"] if r["state"] in ADDRESSED_STATES else None
            return {"id": scrub.value(_ID, r["id"]), "found_at": scrub.value(_TIME, r["found_at"]),
                    "addressed_at": scrub.value(_TIME, addressed)}
        found = [entry(r) for r in rows if r["found_at"] and start < r["found_at"] <= stop]
        addressed = [entry(r) for r in rows if r["state"] in ADDRESSED_STATES and r["addressed_at"]
                     and start < r["addressed_at"] <= stop]
        periods.append({"period": name, "found": sorted(found, key=lambda x: (x["found_at"] or "", x["id"] or "")),
                        "addressed": sorted(addressed, key=lambda x: (x["addressed_at"] or "", x["id"] or ""))})
    return {"periods": periods}


_MODEL_DATE = re.compile(r"-[0-9]{8}$")


def model_price(models, model):
    """The price of MODEL in MODELS: its exact name, else its name with no `[...]` context mark and no dated suffix
    (`claude-sonnet-4-5-20250929` -> `claude-sonnet-4-5`), so a dated model id of a log finds the price of its model."""
    if not model:
        return None
    if model in models:
        return models[model]
    base = _MODEL_DATE.sub("", re.sub(r"\[[^\]]*\]$", "", model))
    return models.get(base)


def call_usd(row, price, us_factor=US_INFERENCE_DEFAULT):
    """The cost of 1 call in USD at the list price PRICE (STORY-454, Done when 3): input, output and cache read at their
    prices, a 5-minute and a 1-hour cache write at `cache_write_5m` and `cache_write_1h` when the table gives them (the
    price page of Anthropic does, `sofa-prices`), else at 1.25 and 2 times the input price. When the input of the
    call (input, cache read and cache write tokens) is over `long_context_threshold`, the cost is times
    `long_context_factor`."""
    hour = min(row["cache_write_1h"] or 0, row["cache_write"] or 0)
    tokens = {"input": row["input"] or 0, "output": row["output"] or 0, "cache_read": row["cache_read"] or 0}
    usd = (tokens["input"] * price["input"] + tokens["output"] * price["output"]
           + tokens["cache_read"] * price["cache_read"]
           + ((row["cache_write"] or 0) - hour) * price.get("cache_write_5m", 1.25 * price["input"])
           + hour * price.get("cache_write_1h", 2 * price["input"])) / 1e6
    limit = price.get("long_context_threshold")
    if limit and tokens["input"] + tokens["cache_read"] + (row["cache_write"] or 0) > limit:
        usd *= price.get("long_context_factor", 1)
    # PLAN-STORY-670 (D-10582): the premiums multiply each category, after the long context factor. An unknown value,
    # or a fast call of a model with no fast_factor, is unpriced (None), never priced at the standard price.
    keys = row.keys()
    speed = row["speed"] if "speed" in keys else None
    geo = row["inference_geo"] if "inference_geo" in keys else None
    if speed == "fast" and "fast_factor" in price:
        usd *= price["fast_factor"]
    elif speed not in (None, "", "standard"):
        return None
    if geo == "us":
        usd *= us_factor
    elif geo not in (None, "", "global"):
        return None
    return usd


def cost_section(con, scrub, at, rules, roadmap, landed, windows=None):
    """The key `cost` (STORY-454): the factory cost of each period that ends at AT. The token cost is the usage at the
    list prices of `rules.prices.models` (a call of a model with no price is counted as unpriced, never as 0); the
    people cost is the FTE line items of `rules.prices.people` (DECISION-13); the total is both. Each period gives the
    split of the token cost by stream (the rules of STORY-520), the landed changes and the spend for each, and the
    normal range of its token cost: the 25th to the 75th percentile of the daily token cost of the `health.normal_days`
    days before it (STORY-450, default 30), times its days (with 7 or more days of cost data). The features and the milestones give their token cost."""
    prices = rules.get("prices") or {}
    models = prices.get("models") or {}
    people, week_hours = floor_people(rules)  # PLAN-STORY-667: revision 1 or revision 2
    charge = make_charge(con, rules.get("streams") or {}, roadmap, landed)
    calls, unpriced_models, unpriced_count = [], set(), {}
    us_factor = prices.get("us_inference_factor") or US_INFERENCE_DEFAULT
    children = [r[0] or "" for r in con.execute("SELECT at FROM usage_children WHERE found = 0")]
    for row in con.execute("SELECT c.*, s.role AS station FROM usage_calls c LEFT JOIN sessions s ON s.name = c.session"):
        price = model_price(models, row["model"])
        usd = call_usd(row, price, us_factor) if price is not None else None
        if usd is None:
            name = scrub.value(_MODEL, row["model"])
            unpriced_models.add(name)
            unpriced_count[name] = unpriced_count.get(name, 0) + 1
        calls.append((row["at"] or "", usd, charge(row["job"], row["station"] or NO_ROLE)[1], row["item"],
                      sum((row[k] or 0) for k in ("input", "output", "cache_read", "cache_write"))))
    end = parse_iso(at)
    stamp = lambda t: t.strftime("%Y-%m-%dT%H:%M:%SZ")  # noqa: E731
    order = ["product", "quality", "operations"]
    # Each line has its own hours when it gives weekly_hours (PR 1 of the floor config), else the hours of the file.
    lines = []
    for x in people:
        hours = x.get("weekly_hours") or week_hours
        lines.append({**x, "week_usd": round(x["count"] * x["share"] / 100 * hours * x["hourly_rate"], 2),
                      "year_rate_usd": round(x["hourly_rate"] * hours * 52, 2)})
    week_usd = sum(x["count"] * x["share"] / 100 * (x.get("weekly_hours") or week_hours) * x["hourly_rate"]
                   for x in people)
    window = normal_days(rules)
    periods = []
    for name, start, stop, days, _ in windows or period_windows(at):
        mine = [c for c in calls if start < c[0] <= stop]
        tokens_usd = round(sum(c[1] for c in mine if c[1] is not None), 2)
        streams = {k: round(sum(c[1] for c in mine if c[1] is not None and c[2] == k), 2) for k in order}
        changes = sum(1 for ch in (landed or {}).values() if ch[3] and start < ch[3] <= stop)
        daily = []
        for back in range(1, window + 1):
            d0, d1 = stamp(parse_iso(start) - timedelta(days=back)), stamp(parse_iso(start) - timedelta(days=back - 1))
            day = [c for c in calls if d0 < c[0] <= d1]
            if day:
                daily.append(sum(c[1] for c in day if c[1] is not None))
        if len(daily) >= 7:
            q = statistics.quantiles(daily, n=4)
            low, high = round(q[0] * days, 2), round(q[2] * days, 2)
            state = "below" if tokens_usd < low else "above" if tokens_usd > high else "within"
        else:
            low = high = None
            state = NOT_MEASURED
        people_usd = round(week_usd * days / 7, 2)
        periods.append({"period": name, "tokens": sum(c[4] for c in mine), "tokens_usd": tokens_usd,
                        "unpriced_calls": sum(1 for c in mine if c[1] is None),
                        "missing_logs": sum(1 for t in children if start < t <= stop), "people_usd": people_usd,
                        "total_usd": round(tokens_usd + people_usd, 2),
                        "streams": [{"stream": k, "usd": streams[k]} for k in order], "changes_landed": changes,
                        "usd_per_change": round(tokens_usd / changes, 2) if changes else None,
                        "normal_low": low, "normal_high": high, "normal": state})
    groups = {"features": {}, "milestones": {}}
    if roadmap is not None:
        story_of = {x["id"]: (x["feature"], x["milestone"]) for x in roadmap["stories"] if x["id"]}
        feature_of = {x["id"]: x["milestone"] for x in roadmap["features"] if x["id"]}
        for _, usd, _, item, _ in calls:
            if usd is None or not item:
                continue
            rid = roadmap_prefix(item).rstrip("-") or (item if _ROADMAP_ID.fullmatch(item) else "")
            feature, milestone = story_of.get(rid) or (
                (rid, feature_of.get(rid)) if rid in feature_of else (None, rid if _MILESTONE_ID.fullmatch(rid) else None))
            for key, value in (("features", feature), ("milestones", milestone)):
                if value:
                    groups[key][value] = groups[key].get(value, 0) + usd
    by_id = lambda x: (int(x[0].rsplit("-", 1)[1]), x[0])  # noqa: E731
    max_age = prices.get("prices_max_age_d") or PRICES_MAX_AGE_DEFAULT
    checked = prices.get("checked_at")
    age = (end.date() - datetime.strptime(checked, "%Y-%m-%d").date()).days \
        if isinstance(checked, str) and _is_date(checked) else None
    return {
        "estimate": COST_ESTIMATE, "scope": COST_SCOPE, "prices_max_age_d": max_age, "prices_age_d": age,
        "prices_state": PRICES_STATES[2] if age is None else PRICES_STATES[1] if age > max_age else PRICES_STATES[0],
        "unpriced_count": unpriced_count,  # snapshot_dict takes it out for the warnings of snapshot take
        "state": USAGE_STATES[0] if calls else USAGE_STATES[1],
        "checked_at": prices.get("checked_at"), "weekly_hours": week_hours,
        "unpriced_models": sorted(m for m in unpriced_models if m), "periods": periods,
        "people": lines,
        "features": None if roadmap is None else
        [{"feature": k, "usd": round(v, 2)} for k, v in sorted(groups["features"].items(), key=by_id)],
        "milestones": None if roadmap is None else
        [{"milestone": k, "usd": round(v, 2)} for k, v in sorted(groups["milestones"].items(), key=by_id)],
    }


DONE_PAGES = {"done", "released"}
OPEN_PAGES = {"backlog", "ready", "claimed", "in_progress", "in_review", "blocked"}


def value_section(snap, landed, at, windows=None):
    """The key `value` (STORY-521): the Product and Operations cards. Each landed change counts toward exactly 1 stream
    (`landed_stream`, the rules of STORY-519 and STORY-520 Done when 3). For each period that ends at AT and the period
    before it, and for 2 scopes (`line`: a story counts when a landed change of the line names it, a feature when the
    line worked on 1 of its stories; `roadmap`: each story and feature of the roadmap): the features shipped (done in
    the period, by `actual_end_date`), the features moved forward (1 story or more done in the period), and the stories
    finished. Supply (roadmap-wide): the ready stories / (the stories finished in the period / its days), with its word
    by `supply_red_d` and `supply_watch_d`, or `no pace yet`. Next: at most 2 verbs, in the order close, spec, unblock,
    build. The stall of STORY-603. The changes landed of each stream on each of the last 7 days, against the normal
    range of the `health.normal_days` days before (STORY-450, default 30; the 25th to 75th percentile of the daily
    count). Only the days from the first landed change of the line count, and the range needs HISTORY_MIN_DAYS of
    them (PR 0)."""
    roadmap = snap.get("roadmap")
    health = snap["rules"]["health"]
    red = health.get("supply_red_d")
    red = SUPPLY_DEFAULTS["supply_red_d"] if red is None else red
    watch = health.get("supply_watch_d")
    watch = SUPPLY_DEFAULTS["supply_watch_d"] if watch is None else watch
    areas = {**STREAM_DEFAULTS["areas"], **((snap["rules"].get("streams") or {}).get("areas") or {})}
    item_stream = stream_items(roadmap)
    changes = [(landed_stream(ch, item_stream, areas), ch[3], ch[2]) for ch in (landed or {}).values() if ch[3]]
    named = {rid.removeprefix("PLAN-") for _, _, ids in changes for rid in ids}
    first = min((when for _, when, _ in changes), default=None)  # the start of the history of the line (PR 0)
    end = parse_iso(at)
    stamp = lambda t: t.strftime("%Y-%m-%dT%H:%M:%SZ")  # noqa: E731
    stories = (roadmap or {}).get("stories") or []
    features = (roadmap or {}).get("features") or []
    stalls = {x["stream"]: x for x in (snap.get("stalls") or {}).get("streams") or []}
    out = {"supply_red_d": red, "supply_watch_d": watch, "measured": roadmap is not None, "cards": []}
    window = normal_days(snap["rules"])
    targets = (snap["rules"].get(POLICY_SET) or {}).get("supply_target_d") or {}
    for stream in ("product", "operations"):
        target = targets.get(stream, watch)  # STORY-597: the supply target of the stream is its limit of running low
        mine_stories = [x for x in stories if x["stream"] == stream and x["id"]]
        mine_features = [x for x in features if x["stream"] == stream and x["id"]]
        line_features = {x["feature"] for x in mine_stories if x["id"].removeprefix("PLAN-") in named}

        def counts(start, stop, scope):
            def inside(x):
                # The days of a period: after the day of the second before its start, to the day of the second
                # before its end (so the day of a boundary is in 1 period only, today is 1 day, and a selected period
                # from 00:00 to 00:00 holds its first and its last day, STORY-453).
                day0 = (parse_iso(start) - timedelta(seconds=1)).strftime("%Y-%m-%d")
                day1 = (parse_iso(stop) - timedelta(seconds=1)).strftime("%Y-%m-%d")
                return x["state"] in DONE_PAGES and x["actual_end_date"] and day0 < x["actual_end_date"] <= day1
            done = [x for x in mine_stories if inside(x) and (scope == "roadmap" or x["id"].removeprefix("PLAN-") in named)]
            shipped = [x for x in mine_features if inside(x) and (scope == "roadmap" or x["id"] in line_features)]
            return {"shipped": len(shipped), "moved_forward": len({x["feature"] for x in done if x["feature"]}),
                    "stories_finished": len(done),
                    "changes_landed": sum(1 for st, when, _ in changes if st == stream and start < when <= stop)}
        periods = []
        for name, start, stop, days, before in windows or period_windows(at):
            scopes = {sc: {**counts(start, stop, sc), "previous": counts(before, start, sc)} for sc in ("line", "roadmap")}
            ready = sum(1 for x in mine_stories if x["state"] == "ready")
            pace = scopes["roadmap"]["stories_finished"] / days
            if pace <= 0:
                supply, word, level = None, "no pace yet", "standing by"
            else:
                supply = round(ready / pace, 1)
                word, level = (("starving", "serious") if supply < red else ("running low", "caution")
                               if supply < target else ("enough", "standing by"))
            periods.append({"period": name, "scopes": scopes, "ready": ready, "pace_per_day": round(pace, 2),
                            "supply_days": supply, "supply_word": word, "supply_level": level})
        # Next (Done when 2, part 3): the order close, spec, unblock, build; at most 2 verbs.
        left = {}
        for f in mine_features:
            if f["state"] in DONE_PAGES or f["state"] == "cancelled":
                continue
            under = [x for x in stories if x["feature"] == f["id"] and x["state"] != "cancelled"]
            left[f["id"]] = (under, [x for x in under if x["state"] not in DONE_PAGES])
        close = sorted(fid for fid, (under, rest) in left.items() if under and not rest)
        closest = sorted((fid for fid, (under, rest) in left.items() if rest and len(rest) < len(under)),
                         key=lambda fid: (len(left[fid][1]), fid))[:3]
        spec = [fid for fid in closest if min(left[fid][1], key=lambda x: x["id"])["state"] == "backlog"]
        unblock = sorted(fid for fid, (under, rest) in left.items() if rest and all(x["state"] == "blocked" for x in rest))
        build = sorted(fid for fid, (under, rest) in left.items() if any(x["state"] == "ready" for x in rest))
        nxt = [{"verb": v, "features": fs} for v, fs in (("close", close), ("spec", spec), ("unblock", unblock),
                                                        ("build", build)) if fs][:2]
        series, daily = [], []
        for back in range(6, -1, -1):
            d1 = end - timedelta(days=back)
            series.append({"at": stamp(d1), "landed": sum(1 for st, when, _ in changes if st == stream
                                                          and stamp(d1 - timedelta(days=1)) < when <= stamp(d1))})
        for back in range(7, 7 + window):
            d1 = end - timedelta(days=back)
            if first is None or stamp(d1) <= first:
                continue  # PR 0: a day that ends before the first landed change of the line is no data
            daily.append(sum(1 for st, when, _ in changes if st == stream
                             and stamp(d1 - timedelta(days=1)) < when <= stamp(d1)))
        q = statistics.quantiles(daily, n=4) if len(daily) >= HISTORY_MIN_DAYS and any(daily) else None
        stall = stalls.get(stream) or {}
        out["cards"].append({
            "stream": stream, "periods": periods, "next": nxt, "closest": closest, "done_not_closed": close,
            "stalled": stall.get("state") == "stalled", "stall_words": stall.get("words"),
            "last_landed_at": stall.get("last_landed_at"), "landed_series": series, "supply_target_d": target,
            "landed_normal_low": round(q[0], 1) if q else None, "landed_normal_high": round(q[2], 1) if q else None})
    return out


RECORD_FORMS = {"type": set(RECORD_TYPES), "found_at": _TIME, "found_in": {"pr", "main"}, "closed_at": _TIME,
                "severity": {"low", "medium", "high"}}


def record_counts(records, kind, start, stop, level=True):
    """The `escape` (KIND Bug, METRIC-04) or `security` (KIND SecurityFinding, METRIC-05) counts of the period from
    START to STOP for RECORDS, the scrubbed Plan records of PLAN-STORY-719. A period is measured only when the earliest
    `found_at` of KIND is at or before START; else each field but `measured` is null. With no LEVEL (the period
    before), the result has no `level`."""
    fields = ESCAPE_FIELDS if kind == "Bug" else SECURITY_FIELDS
    mine = [r for r in records if r["type"] == kind]
    if not mine or min(r["found_at"] for r in mine) > start:
        out = {**dict.fromkeys(fields), "measured": False}
    else:
        found = [r for r in mine if start < r["found_at"] <= stop]
        if kind == "Bug":
            escaped = sum(1 for r in found if r["found_in"] == "main")
            out = {"measured": True, "found": len(found), "escaped": escaped,
                   "rate": round(escaped / len(found), 2) if found else None,
                   "level": "caution" if escaped else "standing by"}
        else:
            still_open = [r for r in found if not (r["closed_at"] and r["closed_at"] <= stop)]
            open_high = sum(1 for r in still_open if r["severity"] == "high")
            out = {"measured": True, "found": len(found), "closed": len(found) - len(still_open),
                   "open_high": open_high,
                   "level": "serious" if open_high else "caution" if still_open else "standing by"}
    return {f: out[f] for f in fields if level or f != "level"}


def quality_section(con, scrub, at, rules, windows=None, plan_records=None):
    """The key `quality` (STORY-455): for each period that ends at AT, the problems (the bug work orders of STORY-446)
    found and closed, the median hours from found to closed, the fix rate (closed / found) with its level and word, and
    the same counts for the period of the same length just before it. `open_problems` gives the open problems at the end
    of each of the last 7 days, for the sparkline. PLAN-STORY-719: PLAN_RECORDS are the Bug and SecurityFinding records
    of Plan (None: a Product factory or a legacy store). Each period and its `previous` get `escape` and `security`
    (`record_counts`), and the top keys `escape_rate` and `security_findings` are `measured` when PLAN_RECORDS has a
    record of their type, else `not measured`. `open_normal_low` and `open_normal_high` (STORY-450)
    give the normal range of the open problems: the 25th to the 75th percentile of the open problems at the end of each
    of the `health.normal_days` days before the last 7; null when no problem was found by the end of those days."""
    red = (rules.get("health") or {}).get("fix_rate_red")
    red = FIX_RATE_RED_DEFAULT if red is None else red
    marks = ", ".join("?" for _ in ADDRESSED_STATES)
    rows = con.execute(f"""
        SELECT COALESCE((SELECT MIN(h.at) FROM item_history h WHERE h.item = i.id), i.picked_up_at) AS found_at,
               CASE WHEN i.state IN ({marks}) THEN
                    (SELECT MAX(h.at) FROM item_history h WHERE h.item = i.id AND h.new_state IN ({marks})) END AS closed_at
        FROM items i WHERE i.work_type = 'bug'""", ADDRESSED_STATES + ADDRESSED_STATES).fetchall()
    rows = [(r["found_at"], r["closed_at"]) for r in rows if r["found_at"]]
    end = parse_iso(at)
    stamp = lambda t: t.strftime("%Y-%m-%dT%H:%M:%SZ")  # noqa: E731

    def counts(start, stop):
        found = sum(1 for f, _ in rows if start < f <= stop)
        closed = [(f, c) for f, c in rows if c and start < c <= stop]
        hours = sorted((parse_iso(c) - parse_iso(f)).total_seconds() / 3600 for f, c in closed)
        median = round(statistics.median(hours), 1) if hours else None
        rate = round(len(closed) / found, 2) if found else None
        return {"found": found, "closed": len(closed), "median_hours": median, "fix_rate": rate}

    def judge(c):
        if not c["found"]:
            return "standing by", QUALITY_WORDS[0]
        if c["fix_rate"] >= 1:
            return "standing by", QUALITY_WORDS[1]
        if c["fix_rate"] > red:
            return "caution", QUALITY_WORDS[2]
        return "serious", QUALITY_WORDS[3]
    # PLAN-STORY-719: each record keeps only the fields of their form; a record with no type or no found_at is left out.
    records = []
    for raw in plan_records or []:
        r = {k: scrub.value(form, raw.get(k) if isinstance(raw, dict) else None) for k, form in RECORD_FORMS.items()}
        if r["type"] and r["found_at"]:
            records.append(r)
    kinds = {"escape": "Bug", "security": "SecurityFinding"}
    periods = []
    for name, start, stop, _, before in windows or period_windows(at):
        now_c = counts(start, stop)
        level, word = judge(now_c)
        periods.append({"period": name, **now_c, "level": level, "word": word,
                        **{k: record_counts(records, t, start, stop) for k, t in kinds.items()},
                        "previous": {**counts(before, start),
                                     **{k: record_counts(records, t, before, start, False) for k, t in kinds.items()}}})
    series = []
    for back in range(6, -1, -1):
        t = stamp(end - timedelta(days=back))
        series.append({"at": t, "open": sum(1 for f, c in rows if f <= t and not (c and c <= t))})
    # PR 0: only the days from the first bug found are history, and the range needs HISTORY_MIN_DAYS of them.
    first = min((f for f, _ in rows), default=None)
    history = [t for t in (stamp(end - timedelta(days=back)) for back in range(7, 7 + normal_days(rules)))
               if first is not None and first <= t]
    if len(history) >= HISTORY_MIN_DAYS:
        q = statistics.quantiles([sum(1 for f, c in rows if f <= t and not (c and c <= t)) for t in history], n=4)
        low, high = round(q[0], 1), round(q[2], 1)
    else:
        low = high = None
    return {"fix_rate_red": red, "periods": periods, "open_problems": series, "open_normal_low": low,
            "open_normal_high": high,
            **{key: "measured" if any(r["type"] == t for r in records) else NOT_MEASURED
               for key, t in (("escape_rate", "Bug"), ("security_findings", "SecurityFinding"))}}


def item_field(r, f, kinds):
    """The value of the field F of the items row R in the snapshot. `stage` comes from STATE_STAGES (D-7303),
    `work_type` from KINDS (STORY-461), and `waits_on_kind` and `waits_on` from `items.waits_on` (STORY-460): the kind,
    and the station or the chore id; a person gives no login, so `waits_on` is null for a person."""
    if f == "stage":
        return STATE_STAGES.get(r["state"])
    if f == "work_type":
        return kinds[r["id"]]
    if f in ("waits_on_kind", "waits_on"):
        kind, _, name = (r["waits_on"] or "").partition(":")
        if kind not in WAITS_KINDS:
            return None
        return WAITS_KINDS[kind] if f == "waits_on_kind" else (None if kind == "human" else name)
    if f == "waits_for":  # STORY-511: only a held work order gives its reason, as 1 line
        if r["state"] not in HELD_ITEM_STATES or _ROADMAP_ID.fullmatch(r["id"] or ""):
            return None
        return " ".join(quotes_for_floor(r["waits_for"] or "").split()) or None
    return r[f]


def parse_period(spec):
    """The form of `--period` (STORY-453): (kind, day1, day2, release) or None for no period. A bad form or a date that
    does not exist exits 2, before any git call."""
    if spec is None:
        return None
    m = _PERIOD.fullmatch(spec)
    if not m:
        raise UsageError(PERIOD_ERROR, 2)
    try:
        if m.group(1):
            day = datetime.strptime(m.group(2), "%Y-%m-%d").replace(tzinfo=timezone.utc)
            return m.group(1), day, day, None
        if m.group(3):
            first = datetime.strptime(m.group(3), "%Y-%m-%d").replace(tzinfo=timezone.utc)
            last = datetime.strptime(m.group(4), "%Y-%m-%d").replace(tzinfo=timezone.utc)
            if first > last:
                raise UsageError(PERIOD_ERROR, 2)
            return "dates", first, last, None
    except ValueError:
        raise UsageError(PERIOD_ERROR, 2) from None
    return "release", None, None, m.group(5)


def release_list(landed):
    """The releases of origin/main, the newest first: (time, PR) of each landed change `chore(release): ...`."""
    return sorted(((when, pr) for pr, (kind, area, _, when) in landed.items()
                   if kind == "chore" and area == "release" and when), reverse=True)


def select_period(parsed, at, landed):
    """The selected period (STORY-453, Done when 1): {kind, from, to, days, release}, or None. A day is that day; a week
    is the 7 days to that day; 2 dates are the days from the first to the last; each ends at the time of the snapshot
    at the latest, and one that starts at it or later exits 2. A release is the time after the release before it, to
    the release; an unknown release, a first release, or no landed changes exit 1."""
    if parsed is None:
        return None
    kind, first, last, release = parsed
    stamp = lambda t: t.strftime("%Y-%m-%dT%H:%M:%SZ")  # noqa: E731
    if kind == "release":
        if landed is None:
            raise UsageError("--period release needs the landed changes of origin/main; no snapshot written")
        found = release_list(landed)
        at_pr = 0 if release == "last" and found else next((i for i, (_, pr) in enumerate(found) if pr == release), None)
        if at_pr is None:
            raise UsageError(f"the release {release} is not a release of origin/main; no snapshot written")
        if at_pr + 1 >= len(found):
            raise UsageError(f"the release {found[at_pr][1]} is the first release of origin/main, so its start is not "
                             "known; give --period dates:FROM..TO; no snapshot written")
        start, stop, release = parse_iso(found[at_pr + 1][0]), parse_iso(found[at_pr][0]), found[at_pr][1]
    else:
        start = first - timedelta(days=6) if kind == "week" else first
        stop = min(last + timedelta(days=1), parse_iso(at))
        if start >= parse_iso(at):
            raise UsageError("--period starts at the time of the snapshot or after it; no snapshot written", 2)
        release = None
    return {"kind": kind, "from": stamp(start), "to": stamp(stop),
            "days": round((stop - start).total_seconds() / 86400, 2), "release": release}


def period_windows(at, selected=None):
    """The periods of the sections: (name, start, stop, days, before) for day, week and month (ending at AT), and for
    the selected period of STORY-453. BEFORE is the start of the period of the same length just before it."""
    end = parse_iso(at)
    stamp = lambda t: t.strftime("%Y-%m-%dT%H:%M:%SZ")  # noqa: E731
    out = [(name, stamp(end - timedelta(days=days)), at, days, stamp(end - timedelta(days=2 * days)))
           for name, days in USAGE_PERIODS.items()]
    if selected:
        start, stop = parse_iso(selected["from"]), parse_iso(selected["to"])
        out.append(("selected", selected["from"], selected["to"], selected["days"], stamp(start - (stop - start))))
    return out


def replay_section(con, scrub, at, selected):
    """The key `replay` (STORY-453, Done when 3): for the selected period (else the last 7 days), `start` (each work
    order that is open or on hold at the start of the period, with its state and the role of its last change) and
    `steps` (each row of item_history in the period, in order: the time, the work order, the old and the new state, the
    role). A view replays the floor from `start`, 1 step at a time."""
    stamp = lambda t: t.strftime("%Y-%m-%dT%H:%M:%SZ")  # noqa: E731
    first, last = (selected["from"], selected["to"]) if selected else (stamp(parse_iso(at) - timedelta(days=7)), at)
    # Only the work orders of `items`: the history keeps the old key of a row that `item remove` took out (STORY-503),
    # and that key must not come back into the snapshot.
    rows = con.execute("SELECT item, old_state, new_state, at, role FROM item_history "
                       "WHERE item IN (SELECT id FROM items) ORDER BY at, id").fetchall()
    before = {}
    for r in rows:
        if r["at"] and r["at"] <= first:
            before[r["item"]] = (r["new_state"], r["role"])
    start = [{"id": scrub.value(_ID, item), "state": scrub.value(_STATE, state), "role": scrub.value(_ROLE, role)}
             for item, (state, role) in sorted(before.items()) if STATE_STAGES.get(state) in ("open", "on hold")]
    steps = [{"at": scrub.value(_TIME, r["at"]), "id": scrub.value(_ID, r["item"]),
              "from": scrub.value(_STATE, r["old_state"]), "to": scrub.value(_STATE, r["new_state"]),
              "role": scrub.value(_ROLE, r["role"])} for r in rows if r["at"] and first < r["at"] <= last]
    return {"from": first, "to": last, "start": start, "steps": steps[:REPLAY_LIMIT], "cut": len(steps) > REPLAY_LIMIT}


def normal_days(rules):
    """The days of history of a normal range (STORY-450): `health.normal_days`, else 30."""
    value = (rules.get("health") or {}).get("normal_days")
    return NORMAL_DAYS_DEFAULT if value is None else value


def kpi_section(snap):
    """The key `kpis` (STORY-450): each KPI of each card with its value, its normal range and its state against it (a
    word of KPI_STATES, so a value outside its range is marked by a word, not only by a colour). A range comes from a
    rule of `health` (the fix rate over `fix_rate_red`, supply at `supply_watch_d` or more, the hours since the last
    landed change under `stream_stall_h`) or from the history of the line in the window of `health.normal_days` (the
    token cost, the changes landed and the open problems). A KPI with no value or no range is `not measured`."""
    nm = KPI_STATES[3]

    def kpi(value, low, high, state):
        return {"value": value, "low": low, "high": high, "state": state}

    def against(value, low, high):
        if value is None or low is None or high is None:
            return kpi(value, None, None, nm)
        return kpi(value, low, high, "below" if value < low else "above" if value > high else "within")

    stalls = snap["stalls"]
    by_stream = {x["stream"]: x for x in stalls.get("streams") or []}

    def stall(stream):
        x = by_stream.get(stream) or {}
        age = x.get("age_minutes")
        state = nm if x.get("state") in (None, nm) else "above" if x["state"] == "stalled" else "within"
        return {"now": kpi(None if age is None else round(age / 60, 1), None, stalls.get("limit_hours"), state)}

    q = snap["quality"]
    red = q["fix_rate_red"]
    series = q.get("open_problems") or []
    cards = {"quality": {
        "fix_rate": {p["period"]: kpi(p["fix_rate"], red, None, nm if p["fix_rate"] is None else
                                      "below" if p["fix_rate"] <= red else "within") for p in q["periods"]},
        "open_problems": {"now": against(series[-1]["open"] if series else None, q.get("open_normal_low"),
                                         q.get("open_normal_high"))},
        "stall_hours": stall("quality")}}
    cards["cost"] = {"token_cost": {p["period"]: kpi(p["tokens_usd"], p["normal_low"], p["normal_high"], p["normal"])
                                    for p in snap["cost"]["periods"]}}
    v = snap["value"]
    for card in v["cards"]:
        watch = card.get("supply_target_d", v["supply_watch_d"])  # STORY-597
        lo, hi = card.get("landed_normal_low"), card.get("landed_normal_high")
        landed, supply = {}, {}
        for p in card["periods"]:
            days = {**USAGE_PERIODS, "selected": ((snap.get("period") or {}).get("selected") or {}).get("days")}[p["period"]]
            landed[p["period"]] = against(p["scopes"]["roadmap"]["changes_landed"],
                                          None if lo is None else round(lo * days, 1),
                                          None if hi is None else round(hi * days, 1))
            supply[p["period"]] = kpi(p["supply_days"], watch, None, nm if p["supply_days"] is None else
                                      "below" if p["supply_days"] < watch else "within")
        cards[card["stream"]] = {"changes_landed": landed, "supply_days": supply, "stall_hours": stall(card["stream"])}
    return {"normal_days": normal_days(snap["rules"]), "cards": cards}


def signals_section(snap):
    """The key `signals` (STORY-598): each open signal of the operating loop, in the order of SIGNAL_KINDS, each with
    its stream, its feature (or null), its level, its cause in 1 sentence and its numbers (CONSTRAINT-03). A signal that
    the dashboard also shows reads the value of the dashboard, so they never disagree (CONSTRAINT-02): the supply word
    and the level of the value card of the week, the stall of `stalls`, the features done but not closed of the value
    card, and the word of the fix rate of the week. The other 3 read their limit from the policies: a feature with open
    stories and no story done for `not_moving_h` hours, the open features of a stream over its `wip_limit`, and the
    share of the token cost of the week of a stream off its `share` by more than `share_tolerance_pp` points."""
    policies = snap["rules"][POLICY_SET]
    out = []

    def add(kind, stream, feature, level, cause, numbers):
        out.append({"signal": kind, "stream": stream, "feature": feature, "level": level, "cause": cause,
                    "numbers": numbers})
    cards = {c["stream"]: c for c in snap["value"]["cards"]}
    red = snap["value"]["supply_red_d"]
    for stream in POLICY_STREAMS:
        card = cards.get(stream)
        week = next((p for p in (card or {}).get("periods") or [] if p["period"] == "week"), None)
        if week and week.get("supply_word") in ("running low", "starving"):
            target = card.get("supply_target_d")
            add("supply_low", stream, None, week["supply_level"],
                f"The {stream} stream has {week['supply_days']:g} days of ready work this week, under its target of "
                f"{target:g} days.", {"supply_days": week["supply_days"], "target_days": target, "red_days": red})
    stalls = snap["stalls"]
    for x in sorted((x for x in stalls.get("streams") or [] if x.get("state") == "stalled"),
                    key=lambda x: POLICY_STREAMS.index(x["stream"]) if x["stream"] in POLICY_STREAMS else 9):
        age = None if x.get("age_minutes") is None else round(x["age_minutes"] / 60, 1)
        limit = stalls.get("limit_hours")
        cause = (f"No change landed in the {x['stream']} stream for {age:g} h (limit {limit} h)." if age is not None
                 else f"No change has landed in the {x['stream']} stream yet (limit {limit} h).")
        add("stream_stalled", x["stream"], None, "caution", cause, {"age_hours": age, "limit_hours": limit})
    roadmap = snap.get("roadmap") or {}
    stories, features = roadmap.get("stories") or [], roadmap.get("features") or []
    at = parse_iso(snap["taken_at"])
    for f in features:
        if not f.get("id") or f.get("state") in CLOSED_PAGES:
            continue
        mine = [x for x in stories if x.get("feature") == f["id"] and x.get("state") != "cancelled"]
        open_stories = [x for x in mine if x.get("state") not in CLOSED_PAGES]
        marks = [parse_iso(x["actual_end_date"] + "T00:00:00Z") + timedelta(days=1)
                 for x in mine if x.get("state") in DONE_PAGES and x.get("actual_end_date")]
        if f.get("actual_start_date"):
            marks.append(parse_iso(f["actual_start_date"] + "T00:00:00Z"))
        if not open_stories or not marks:
            continue
        hours = round((at - max(marks)).total_seconds() / 3600, 1)
        if hours > policies["not_moving_h"]:
            n = len(open_stories)
            add("feature_not_moving", f.get("stream"), f["id"], "caution",
                f"{f['id']} has {n} open stor{'y' if n == 1 else 'ies'} and no story done for {hours:g} h (limit "
                f"{policies['not_moving_h']} h).", {"open_stories": n, "hours": hours,
                                                    "not_moving_h": policies["not_moving_h"]})
    for stream in POLICY_STREAMS:
        for fid in (cards.get(stream) or {}).get("done_not_closed") or []:
            add("done_not_closed", stream, fid, "caution",
                f"Each story of {fid} is done, but the feature is not closed.", {})
    q = next((p for p in snap["quality"]["periods"] if p["period"] == "week"), None)
    if q and q.get("word") == QUALITY_WORDS[3]:
        add("fix_rate_low", "quality", None, q["level"],
            f"The fix rate of this week is {q['fix_rate']:g}, at or under its floor of {policies['fix_rate_floor']:g}.",
            {"fix_rate": q["fix_rate"], "floor": policies["fix_rate_floor"], "found": q["found"],
             "closed": q["closed"]})
    for stream in POLICY_STREAMS:
        started = [f for f in features if f.get("id") and f.get("stream") == stream and f.get("state") not in CLOSED_PAGES
                   and (f.get("state") in STARTED_PAGES or any(
                       x.get("feature") == f["id"] and (x.get("state") in STARTED_PAGES or x.get("state") in DONE_PAGES)
                       for x in stories))]
        limit = policies["wip_limit"][stream]
        if len(started) > limit:
            add("wip_over", stream, None, "caution",
                f"The {stream} stream has {len(started)} open features, over its WIP limit of {limit}.",
                {"open_features": len(started), "wip_limit": limit})
    week = next((p for p in snap["cost"]["periods"] if p["period"] == "week"), None)
    total = sum(x["usd"] for x in (week or {}).get("streams") or [])
    if total > 0:
        for x in week["streams"]:
            share = round(100 * x["usd"] / total, 1)
            target = policies["share"].get(x["stream"])
            if target is not None and abs(share - target) > policies["share_tolerance_pp"]:
                add("share_off", x["stream"], None, "caution",
                    f"The {x['stream']} stream took {share:g}% of the token cost of this week, off its share of "
                    f"{target}% by more than {policies['share_tolerance_pp']} points.",
                    {"share": share, "target_share": target, "tolerance": policies["share_tolerance_pp"]})
    return sorted(out, key=lambda x: SIGNAL_KINDS.index(x["signal"]))


def loop_section(snap, at, windows):
    """The key `loop` (STORY-602): for each period, the 3 measures of the operating loop, from the recommendations of
    STORY-600. `decision_hours`: the median of the hours from a recommendation to the decision of the operator, of the
    decisions in the period, and their count. `decisions` and `accepted_share`: the count of each decision and the share
    accepted. `actions`: for each recommendation accepted or changed in the period, its result: `cleared` when its signal
    cleared after the decision and in `policies.clear_wait_h` hours (with the hours), `cleared before` when it cleared
    before the decision, `waiting` while the wait runs, else `not cleared`; and `cleared_share`, cleared / (cleared + not
    cleared). A measure with no data is null, never 0."""
    wait = snap["rules"][POLICY_SET]["clear_wait_h"]
    end = parse_iso(at)
    recs = [r for r in snap.get("recommendations") or [] if r.get("decided_at") and r.get("raised_at")]
    periods = []
    for name, start, stop, _, _ in windows:
        mine = sorted((r for r in recs if start < r["decided_at"] <= stop), key=lambda r: _num(r["id"]))
        hours = [(parse_iso(r["decided_at"]) - parse_iso(r["raised_at"])).total_seconds() / 3600 for r in mine]
        counts = {k: sum(1 for r in mine if r["decision"] == k) for k in REC_DECISIONS}
        actions = []
        for r in mine:
            if r["decision"] not in ("accepted", "changed"):
                continue
            decided = parse_iso(r["decided_at"])
            cleared = parse_iso(r["cleared_at"]) if r.get("cleared_at") else None
            after = None if cleared is None else (cleared - decided).total_seconds() / 3600
            if after is not None and after <= 0:
                result, hrs = LOOP_RESULTS[3], None
            elif after is not None and after <= wait:
                result, hrs = LOOP_RESULTS[0], round(after, 1)
            elif after is None and (end - decided).total_seconds() / 3600 < wait:
                result, hrs = LOOP_RESULTS[2], None
            else:
                result, hrs = LOOP_RESULTS[1], None
            actions.append({"id": r["id"], "decision": r["decision"], "result": result, "hours": hrs})
        done = [a for a in actions if a["result"] in (LOOP_RESULTS[0], LOOP_RESULTS[1])]
        periods.append({
            "period": name,
            "decision_hours": {"median": round(statistics.median(hours), 1) if hours else None, "count": len(hours)},
            "decisions": counts, "accepted_share": round(counts["accepted"] / len(mine), 2) if mine else None,
            "actions": actions,
            "cleared_share": round(sum(1 for a in done if a["result"] == LOOP_RESULTS[0]) / len(done), 2) if done else None})
    return {"clear_wait_h": wait, "periods": periods}


def build_snapshot(con, sets, at, store, roadmap=None, landed=None, selected=None, sessions_read=None):
    """Return the snapshot of version 1 as a dict. SETS are the rule sets as read from the file.

    ROADMAP is the result of `read_roadmap` (None: the section `roadmap` and `defects.no_stream` are null).

    The caller has an open read transaction (`cmd_snapshot_take`), so all sections show 1 state of the store.
    """
    scrub = Scrubber()
    day_ago = (parse_iso(at) - timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M:%SZ")
    # The label is the key line.label of the store. A store with no such key, and a stored value that is not in the
    # label form (an old row; it counts in `nulled`), get line-<6 hex digits of its id> (PLAN-STORY-732).
    row = con.execute("SELECT value FROM kv WHERE key = 'line.label'").fetchone()
    label = (scrub.value(_LABEL, row[0]) if row else None) or f"line-{store[:6]}"
    snap = {"schema_version": SCHEMA_VERSION, "taken_at": at, "line": {"store": store, "label": label}}
    for section, (query, fields) in SNAPSHOT_FIELDS.items():
        rows = con.execute(query, (day_ago,) if "?" in query else ()).fetchall()
        # `items.stage` is no column. It comes from STATE_STAGES in Python, and not from the query: the query must stay
        # `SELECT * FROM items` (D-7303). A state with no stage gives null.
        # `items.work_type` (STORY-461) is the stored work type, else the work type of the rules of STORY-461, so the
        # snapshot of a store that no write has filled yet gives a work type for each row too.
        kinds = derived_work_types(rows) if section == "items" else {}
        snap[section] = [{f: scrub.value(form, item_field(r, f, kinds) if section == "items" else r[f])
                          for f, form in fields.items()} for r in rows]
    # PLAN-STORY-1041: the liveness word of each session, from the read of the session list before the transaction.
    words = liveness_of(con, sessions_read)
    raw = [r["name"] for r in con.execute(SNAPSHOT_FIELDS["sessions"][0])]
    for name, session in zip(raw, snap["sessions"]):
        session["liveness"] = words.get(name, LIVENESS_WORDS[2])
    # STORY-458: the options of each open question, in the order of the card, and how a person answers it: with an
    # option, or with typed words when the question has no option. An ask with no words has neither (null).
    for ask in snap["open_asks"]:
        rows = con.execute("SELECT words, recommended FROM ask_options WHERE ask = ? ORDER BY position", (ask["id"],))
        ask["options"] = [{"words": scrub.value(_CARD_TEXT, r["words"]), "recommended": bool(r["recommended"])}
                          for r in rows]
        ask["answer"] = None if ask["question"] is None else ASK_ANSWERS[0] if ask["options"] else ASK_ANSWERS[1]
    # STORY-459: each open chore with the station that waits for it, the oldest first.
    snap["open_chores"] = [{"id": scrub.value(_ID, r["id"]), "item": scrub.value(_ID, r["item"]),
                            "station": scrub.value(_ROLE, r["station"]), "words": scrub.value(_CARD_TEXT, r["words"]),
                            "opened_at": scrub.value(_TIME, r["opened_at"])}
                           for r in con.execute("SELECT * FROM chores WHERE state = 'open' ORDER BY opened_at, id")]
    snap["queue"] = [scrub.value(_ID, r["item"])
                     for r in con.execute("SELECT item FROM queue ORDER BY position")]
    snap["rules"] = {name: {f: scrub.value(form, sets[name][f]) for f, form in RULE_FIELDS[name].items()
                            if f in sets[name]} for name in FLOOR_SETS}
    if BASELINE_SET in sets:  # PLAN-STORY-667: revision 2
        snap["rules"][BASELINE_SET] = scrub_baseline(scrub, sets[BASELINE_SET])
    snap["rules"][POLICY_SET] = policies_of(sets)  # STORY-597: each policy, with its default
    snap["rules_digest"] = "sha256:" + hashlib.sha256(dump(sets).encode()).hexdigest()
    if roadmap is None:
        snap["roadmap"], snap["defects"] = None, {kind: None for kind in DEFECT_KINDS}
    else:
        snap["roadmap"], snap["defects"] = roadmap_section(scrub, snap["rules"]["streams"], roadmap)
    row = con.execute("SELECT value FROM kv WHERE key = ?", (TEAM_STATE_KEY,)).fetchone()
    snap["verdicts"] = verdict_section(snap, row[0] if row else None, waiting_orders(con))
    snap["needs"] = needs_section(snap)
    # The run state (STORY-452): not running when no session is live, also when the team is paused (`/sofa:stop`
    # pauses, then stops each session), else paused when /sofa:pause holds the team, else running.
    live = any(effective_state(x) == "live" for x in snap["sessions"])
    run = FACTORY_RUNS[2] if not live else FACTORY_RUNS[1] if (row[0] if row else None) == "paused" else FACTORY_RUNS[0]
    last = con.execute("SELECT MAX(at) FROM messages").fetchone()[0]
    snap["factory"] = {"run": run, "last_handoff_at": scrub.value(_TIME, last),
                       "session_list": SESSION_LIST_WORDS[1] if sessions_read is None else SESSION_LIST_WORDS[0]}
    # STORY-453: the selected period, the releases of origin/main, and the windows of each section.
    snap["period"] = {"selected": selected, "releases": None if landed is None else
                      [{"pr": pr, "at": when} for when, pr in release_list(landed)]}
    windows = period_windows(at, selected)
    snap["usage"] = usage_section(con, scrub, at, snap["roadmap"], snap["rules"]["streams"], landed, windows)
    snap["bugs"] = bug_section(con, scrub, at, windows)
    snap["quality"] = quality_section(con, scrub, at, snap["rules"], windows,
                                      plan_records=roadmap.get("records") if isinstance(roadmap, dict) else None)
    snap["stalls"] = stall_section(snap["rules"], snap["roadmap"], landed, at)
    snap["value"] = value_section(snap, landed, at, windows)
    snap["cost"] = cost_section(con, scrub, at, snap["rules"], snap["roadmap"], landed, windows)
    snap["replay"] = replay_section(con, scrub, at, selected)
    snap["kpis"] = kpi_section(snap)
    snap["signals"] = signals_section(snap)
    # STORY-600: each recommendation and its decision, the time and not the person (CONSTRAINT-01, STORY-447).
    snap["recommendations"] = [
        {"id": scrub.value(_ID, r["id"]), "signal": scrub.value(set(REC_ACTIONS), r["signal"]),
         "stream": scrub.value(STREAMS, r["stream"]), "feature": scrub.value(_ID, r["feature"]),
         "cause": scrub.value(_CARD_TEXT, r["cause"]), "numbers": json.loads(r["numbers"] or "{}"),
         "action": scrub.value(_CARD_TEXT, r["action"]), "role": scrub.value(_ROLE, r["role"]),
         "raised_at": scrub.value(_TIME, r["raised_at"]), "cleared_at": scrub.value(_TIME, r["cleared_at"]),
         "decision": scrub.value(set(REC_DECISIONS), r["decision"]), "decided_at": scrub.value(_TIME, r["decided_at"]),
         "change": scrub.value(_CARD_TEXT, r["change"])}
        for r in con.execute("SELECT * FROM recommendations ORDER BY raised_at, id")]
    snap["loop"] = loop_section(snap, at, windows)
    snap["nulled"] = scrub.nulled
    return snap


def private_values(con, db_path_arg, limit=None, keys_only=False):
    """The values that no snapshot may hold, as a list of (kind, value). A value under 4 characters is left out.

    KEYS_ONLY (PLAN-STORY-922, Q3): only the values that a key can hold. It skips the kind "a path", so it starts no
    git and reads no file: a path value holds /, and the forms _ID and _NAME permit no /.

    LIMIT: the time limit of the git call of main_folder (None: no limit, as on main, for `snapshot take`). A
    GitTimeout is not caught here: the caller stops, and the main folder never leaves the list without a word.
    """
    found = []

    def add(kind, values):
        found.extend((kind, v.strip()) for v in values if isinstance(v, str) and len(v.strip()) >= GUARD_MIN_CHARS)

    # A session id that is its own name is no secret: the name goes into the snapshot on purpose. A real store holds
    # such a row (a stopped session that was written by hand), and it would stop the snapshot each time. An id of the
    # form of a UUID is a real session id (issue 2097), so it stays on the list also when it is its own name.
    add("a session id", [sid for sid, name in con.execute("SELECT id, name FROM sessions")
                         if (sid or "").strip() != (name or "").strip() or _UUID.fullmatch((sid or "").strip())])
    # The earlier session ids of each station (STORY-445): a restart replaces sessions.id, not these.
    add("a session id", [sid for (sid,) in con.execute("SELECT id FROM usage_logs")])
    if not keys_only:
        paths = [r[0] for r in con.execute("SELECT worktree FROM items")]
        paths.append(os.environ.get("HOME"))
        paths.append(os.path.realpath(os.path.dirname(os.path.abspath(db_path_arg))))
        try:
            paths.append(main_folder(limit))
        except (subprocess.CalledProcessError, OSError):
            pass
        add("a path", paths)
    def human(sql):
        found_in = (re.fullmatch(r"human:(.+)", who or "", re.DOTALL) for (who,) in con.execute(sql))
        return [m.group(1) for m in found_in if m]

    logins = human("SELECT by_whom FROM interactions "
                   "UNION ALL SELECT by_whom FROM need_acks UNION ALL SELECT waits_on FROM items "
                   "UNION ALL SELECT decided_by FROM recommendations")
    # A decision row keeps the slug of a person for ever (inserts only), so the list gets the github field of that person
    # in its place, as `snapshot fix-logins` wrote it before PLAN-STORY-1342. A slug that is also a login stays.
    by_slug = github_by_slug(github_pairs(con))
    logins += [by_slug.get(who.strip().casefold(), who) for who in human("SELECT decided_by FROM decisions")]
    add("a person login", logins)
    add("a machine value", [r[0] for r in con.execute("SELECT value FROM kv WHERE key LIKE 'machine.%'")])
    return found


def _texts(obj, where, found, extend, place=None):
    """Add each text of OBJ (a parsed JSON value) to FOUND as (where, text): each key of a dict that is not at a place
    of SNAPSHOT_LAYOUT (such a key is a key that build_snapshot writes, STORY-579), each string, and the text of each
    number. A boolean and null have no text of a value, so they are left out.

    PLACE is the place of OBJ in SNAPSHOT_LAYOUT: () for the snapshot, None for data and for a rule set of the file,
    so each key of the file is a text. A key at a place of SNAPSHOT_LAYOUT keeps its place. Each other key is a text,
    and no key below it has a place, so only the place decides, never the text of the key.

    WHERE of a key is the path of its dict, and WHERE of a value is its own path (a list adds nothing). A key adds a
    part to the path of its value only when the path is still open and the text of the key is in WHERE_NAMES. Below
    any other key, the path stops: that value and each node under it get the path of the dict, so no key of the store
    or of the file goes into a message (STORY-485). When EXTEND is false, the path is closed from the start, because
    the keys of that OBJ come from the file.
    """
    stack = [(where, obj, extend, place)]
    while stack:
        path, node, grows, at = stack.pop()
        if isinstance(node, dict):
            for k, v in node.items():
                name = str(k)
                # A key at a place of SNAPSHOT_LAYOUT is a key that build_snapshot writes, not data, so it is no text of
                # the guard (STORY-579, D-7676). Each other key comes from data: it is searched, also when its text is
                # a name of the script, and no key below it has a place.
                spot = at + (name,) if at is not None else None
                if spot not in SNAPSHOT_LAYOUT:
                    found.append((path, name))
                    spot = None
                if grows and name in WHERE_NAMES:
                    stack.append((f"{path}.{name}" if path else name, v, True, spot))
                else:
                    stack.append((path, v, False, spot))
        elif isinstance(node, list):
            stack.extend((path, v, grows, at) for v in node)
        elif isinstance(node, str):
            found.append((path, node))
        elif isinstance(node, (int, float)) and not isinstance(node, bool):
            found.append((path, str(node)))


def snapshot_strings(snap, sets):
    """Each text that goes into the snapshot, or that the file holds in a rule set, as (where, text).

    This is the full JSON text of spec row 10: the keys, the strings and the numbers of the snapshot and of the rule
    sets, but not a key of the snapshot at a place of `SNAPSHOT_LAYOUT` (STORY-579). Each key of a rule set of the
    file is a text. WHERE is a path of names of `WHERE_NAMES` (`items.id`; a key adds its dict), or `the snapshot`, or
    `the floor configuration set <name>`. WHERE holds only names of `WHERE_NAMES`: a key of the store or of the file
    adds a part only when its text is such a name, and below any other key the path stops, so no other text of the
    store or of the file goes into WHERE.
    """
    found = []
    _texts(snap, "", found, True, ())
    for name in FLOOR_SETS + [n for n in (BASELINE_SET, POLICY_SET) if n in sets]:
        _texts(sets[name], f"the floor configuration set {name}", found, False)
    return [(where or "the snapshot", text) for where, text in found]


# A path in a text of a card: a word that starts with / or ~/ and holds 1 more / (STORY-458, Done when 3).
_TEXT_PATH = re.compile(r"(?<![\w.])(?:~|/)[^\s/]*/\S*")
# A link in a free text (STORY-511): a scheme and ://. It runs before _TEXT_PATH, which leaves the https: of a link.
_TEXT_LINK = re.compile(r"\b[a-z][a-z0-9+.-]*://\S+", re.IGNORECASE)
WAITS_FOR_MAX = 120
HIDDEN = "[hidden]"
CARD_FIELDS = ["question", "reason"]


def hide_card_texts(con, a, snap):
    """Replace each private value of the guard (any letter case) and each path in the words of each open question with
    [hidden], before the guard runs (STORY-458, Done when 3), so 1 question cannot stop the snapshot of the floor and no
    such value is published. It returns the count of texts that it changed."""
    values = sorted({v for _, v in private_values(con, a.db_path)}, key=len, reverse=True)
    pattern = re.compile("|".join(re.escape(v) for v in values), re.IGNORECASE) if values else None
    changed = 0

    def hide(text):
        nonlocal changed
        if not isinstance(text, str):
            return text
        new = _TEXT_PATH.sub(HIDDEN, text)
        if pattern is not None:
            new = pattern.sub(HIDDEN, new)
        changed += new != text
        return new
    for ask in snap["open_asks"]:
        for field in CARD_FIELDS:
            ask[field] = hide(ask.get(field))
        for option in ask.get("options") or []:
            option["words"] = hide(option["words"])
    for chore in snap.get("open_chores") or []:
        chore["words"] = hide(chore["words"])  # STORY-459
    for item in snap.get("items") or []:
        item["summary"] = hide(item.get("summary"))  # STORY-463
        reason = item.get("waits_for")
        if isinstance(reason, str):  # STORY-511: links, then paths and private values, then the cut
            new = hide(_TEXT_LINK.sub(HIDDEN, reason))
            if len(new) > WAITS_FOR_MAX:
                new = new[:WAITS_FOR_MAX - 1] + "…"
            item["waits_for"] = new
    return changed


def guard_snapshot(con, a, snap, sets):
    """Fail closed: stop when the snapshot, or a rule set of the file, holds a known private value (any letter case).

    The rule sets are read too, because version 1 copies none of their fields into the snapshot, so a path in the
    file would not show in the snapshot, and the file is the place where an operator can write one. The message names
    the kind and where the value is (never the value), so the operator can find it.
    """
    strings = [(where, s.casefold()) for where, s in snapshot_strings(snap, sets)]
    for kind, value in private_values(con, a.db_path):
        needle = value.casefold()
        where = sorted({w for w, s in strings if needle in s})
        if where:
            raise UsageError(f"the snapshot holds {kind}; no snapshot written (in {', '.join(where[:5])})")


def write_atomic(path, text):
    """Write TEXT to PATH through a temporary file in the same folder, so a reader sees all of it or none."""
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(os.path.abspath(path)), prefix=".snapshot-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(tmp, path)
        tmp = None
    finally:
        if tmp is not None:
            try:
                os.unlink(tmp)
            except OSError:
                pass


def snapshot_text(con, a):
    """The snapshot text of this line (rows 3 to 5 and 15)."""
    return dump(snapshot_dict(con, a)) + "\n"


def floor_config_path(a):
    """The path of the floor configuration and the name of it in the messages: --config, else the file of the main
    folder (FLOOR_CONFIG)."""
    if a.config:
        return a.config, "the file of --config"
    try:
        return os.path.join(main_folder(), FLOOR_CONFIG), FLOOR_CONFIG
    except (subprocess.CalledProcessError, OSError):
        raise UsageError("not in a git repository; give --config") from None


def snapshot_dict(con, a):
    """The snapshot of this line as an object: read the floor configuration, take the store id, then build and guard
    the snapshot in 1 read transaction."""
    path, name = floor_config_path(a)
    sets = read_floor_config(path, name)
    parsed = parse_period(getattr(a, "period", None))  # STORY-453: a bad form exits 2 before any git call
    store = store_id(con, f"{STORE_ID_RULE}; no snapshot written")  # a write only when the store has no id yet: it commits at once
    # The roadmap comes from origin/main with local git calls, before the read transaction, so that transaction does not
    # wait for git (STORY-519, row 2). A failed git call stops here with exit 1 and no output.
    roadmap = read_selected_roadmap(a.db_path)
    landed = read_landed(a.db_path)  # STORY-520: the landed changes of origin/main, with the same git rules
    sweep_landed(con, landed, a.at)  # STORY-510: close the open work orders of each PR that landed by --at
    selected = select_period(parsed, a.at, landed)
    sessions_read = session_liveness()  # PLAN-STORY-1041: before the transaction, so it never waits for claude
    # 1 read transaction for each read below (WAL): the sections and the guard show 1 state of the store, also when
    # another session writes while this command runs.
    con.execute("BEGIN")
    try:
        snap = build_snapshot(con, sets, a.at, store, roadmap, landed, selected, sessions_read)
        # PLAN-STORY-670: the count of unpriced calls of each model goes to the warnings of snapshot take, not into
        # the snapshot.
        a.unpriced_count = snap["cost"].pop("unpriced_count", {})
        hide_card_texts(con, a, snap)
        guard_snapshot(con, a, snap, sets)
        return snap
    except RecursionError:
        raise UsageError("the floor configuration is nested too deep; no snapshot written") from None
    finally:
        con.rollback()


def cost_warnings(cost, unpriced_count):
    """The warnings of the key `cost` (PLAN-STORY-670, D-10583): a stale price table, a table with no check date when
    calls are there, and 1 line for each unpriced model, in name order. They do not change the exit code."""
    lines = []
    if cost["prices_state"] == PRICES_STATES[1]:
        lines.append(f"the price table is stale (checked {cost['checked_at']}, {cost['prices_age_d']} days ago, limit "
                     f"{cost['prices_max_age_d']} days); run sofa-prices fetch --write")
    elif cost["prices_state"] == PRICES_STATES[2] and cost["state"] == USAGE_STATES[0]:
        lines.append("the price table has no check date")
    for model in sorted(m for m in unpriced_count if m):
        lines.append(f"{unpriced_count[model]} calls of {model} have no price")
    return lines


def cmd_snapshot_take(con, a):
    """Write 1 scrubbed snapshot of this line as JSON, to stdout or to --out."""
    snap = snapshot_dict(con, a)
    text = dump(snap) + "\n"
    for line in cost_warnings(snap["cost"], getattr(a, "unpriced_count", {})):
        print(f"sofa-state: warning: {line}", file=sys.stderr)
    if a.out:
        write_atomic(a.out, text)
    else:
        sys.stdout.write(text)


# --- rows: remove or rename 1 row of items or sessions (STORY-503) ---
# The guard of `snapshot take` refuses a snapshot when a key (items.id, sessions.name) holds a private value, and no
# other leaf changes a key: `item set` and `session upsert` write a row by its key. These 4 leaves change 1 key row,
# and only a row that the guard refuses. They are a delete of data, so the rule card of the STORY-503 spec decides
# who runs them and when. Each of the 4 records the old key as retired (a digest in kv), and the writers of a key call
# refuse_retired, so no writer writes a key again that the operator took out. Any other key passes as on main.
# A twin of a key K is another key of the same table that is K in any letter case, and is not the exact text of K. The
# 1 rule of the twins: at each place that compares a key or a reference, a key that has a twin compares the exact text,
# and a key with no twin compares in any letter case, as the guard (compare_of). A writer of the exact text of a live
# key passes refuse_retired, also when its twin was taken out. Each of the 9 writers checks under the write lock of
# its write (BEGIN IMMEDIATE before refuse_retired), so a writer that starts during a rename reads the kv row of the
# rename after its commit (review 3, T1).

# For each table: the key column, the form of a key (the form of the field in SNAPSHOT_FIELDS: the snapshot keeps
# only a value of this form), the places of the snapshot that hold a reference to the key (section and field; a
# remove stops while one holds it), and each column of the store that holds a reference (a rename writes the new key
# into each). An item id is also the story id of asks, decisions and interactions (story_metrics reads them with 1
# value). A story that adds a field of the snapshot that holds a key adds it here in the same change, as for
# WHERE_NAMES.
ROW_TABLES = {
    "items": {"key": "id", "form": _ID, "label": "item",
              "places": [("sessions", "item"), ("queue", "item"), ("open_asks", "story"), ("decisions_24h", "story")],
              "refs": [("sessions", "item"), ("queue", "item"), ("trips", "item"), ("usage", "item"),
                         ("usage_calls", "item"), ("usage_calls", "job"), ("usage_children", "item"),
                         ("usage_children", "job"), ("item_history", "item"), ("messages", "subject"),
                         ("asks", "story"), ("decisions", "story"),
                         ("interactions", "story")]},
    "sessions": {"key": "name", "form": _NAME, "label": "session",
                 "places": [("items", "session")],
                 "refs": [("items", "session"), ("heartbeats", "name"), ("usage", "session"),
                            ("usage_calls", "session"), ("usage_children", "session"), ("usage_logs", "name"),
                            ("messages", "from_name"), ("messages", "to_name"), ("start_marks", "station")]},
}
# The rows of each section of the snapshot: the query of build_snapshot (decisions_24h takes the time 24 hours ago).
PLACE_QUERIES = {"queue": "SELECT item FROM queue ORDER BY position",
                 **{s: q for s, (q, _) in SNAPSHOT_FIELDS.items()}}
# The line `| Team prefix | `<prefix>` ...` of docs/adlc.md: the regex of teamPrefix in hooks/register.tsx.
TEAM_PREFIX_RE = re.compile(r"^\|\s*Team prefix\s*\|\s*`([^`<>]+)`", re.MULTILINE)
# The kv row of a key that remove or rename took out. Its value is the --at of the change.
RETIRE = "INSERT INTO kv (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value"
# The names of the copy of 1 second of --at: <store>.copy-<stamp>, then -2 to -99 (review 3, T2).
COPY_NAMES = 99
# The roadmap prefix of an item id: STORY-<n>-, FEATURE-<n>- or MILESTONE-<n>- at its start. story_metrics counts the
# work orders of a story by this prefix (STORY-502, row 20), so an item rename keeps it (row 10, D-7357).
_ROADMAP_PREFIX = re.compile(r"(?:PLAN-)?(STORY|FEATURE|MILESTONE)-[0-9]+-")


def roadmap_prefix(key):
    """The roadmap prefix at the start of KEY (its exact text, as story_metrics compares it), or "" for none."""
    m = _ROADMAP_PREFIX.match(key)
    return m.group(0) if m else ""


def match_rows(con, table, key):
    """The key of TABLE that is exactly KEY; when there is none, each key that is KEY in any letter case (casefold,
    the match of the guard)."""
    col = ROW_TABLES[table]["key"]
    if con.execute(f"SELECT 1 FROM {table} WHERE {col} = ?", (key,)).fetchone():
        return [key]
    needle = key.casefold()
    return [k for (k,) in con.execute(f"SELECT {col} FROM {table}") if (k or "").casefold() == needle]


# The 2 compares of compare_of, as SQL conditions on the column {c} with 1 parameter.
EXACT, ANY_CASE = "{c} = ?", "lower({c}) = lower(?)"
# For each table: the column of usage that holds its key, and the other column of UNIQUE(session, item).
USAGE_PAIR = {"items": ("item", "session"), "sessions": ("session", "item")}


def compare_of(con, table, key):
    """The compare of a key or a reference with KEY of TABLE: EXACT when KEY has a twin, else ANY_CASE (the match of
    the guard). The forms _ID and _NAME are ASCII, so lower() gives the result of casefold() for a key of the form."""
    col = ROW_TABLES[table]["key"]
    twin = con.execute(f"SELECT 1 FROM {table} WHERE lower({col}) = lower(?) AND {col} != ?", (key, key)).fetchone()
    return EXACT if twin else ANY_CASE


def holds_private(values, text):
    """True when TEXT holds a value of VALUES (the list of `private_values`) in any letter case, as the guard tests
    it."""
    folded = text.casefold()
    return any(v.casefold() in folded for _, v in values)


def private_kinds(values, text):
    """The kinds of VALUES (the list of `private_values`) that TEXT holds, in the order of the list, each 1 time. The
    test is the casefold test of holds_private (PLAN-STORY-623)."""
    folded = text.casefold()
    kinds = []
    for kind, v in values:
        if kind not in kinds and v.casefold() in folded:
            kinds.append(kind)
    return kinds


def retired_key(table, key):
    """The kv key that records KEY of TABLE as taken out: the sha256 of the casefolded key, so the store keeps no old
    key, and the match is in any letter case, as the match of the guard."""
    digest = hashlib.sha256(key.casefold().encode("utf-8", "surrogateescape")).hexdigest()
    return f"rows.retired.{table}.{digest}"


def refuse_retired(con, a, table, value, arg):
    """Stop a writer that would write a key that remove or rename took out of TABLE. Exit 1 and write nothing.

    VALUE passes when it is exactly a key of TABLE (the table of its key kind): a live key, also the twin of a key that
    was taken out, or a key that a rename gave again. Else VALUE is refused when kv records it as retired, in any
    letter case. Any other value passes as on main. A new key that holds a private value is refused by
    refuse_private_key (PLAN-STORY-922, Q3), not here. It does no form check, reads no private value and starts no git. The message names ARG,
    never the value.
    """
    if not value:
        return
    col = ROW_TABLES[table]["key"]
    if con.execute(f"SELECT 1 FROM {table} WHERE {col} = ?", (value,)).fetchone():
        return
    if con.execute("SELECT 1 FROM kv WHERE key = ?", (retired_key(table, value),)).fetchone():
        raise UsageError(f"{a.cmd} {a.sub}: {arg} is a key that the operator took out of {table}; no change "
                         "(use the new key)")


def team_prefix(a):
    """The team prefix of docs/adlc.md in the main folder of the store, or None.

    db_path puts the store at <main folder>/.sofa/state.db, so the main folder is the parent of the folder `.sofa`. A
    store in another folder has no main folder here, and no prefix.
    """
    folder = os.path.dirname(os.path.abspath(a.db_path))
    if os.path.basename(folder) != ".sofa":
        return None
    try:
        with open(os.path.join(os.path.dirname(folder), "docs", "adlc.md"), encoding="utf-8") as f:
            m = TEAM_PREFIX_RE.search(f.read())
    except (OSError, UnicodeDecodeError):
        return None
    return m.group(1) if m else None


def team_form(prefix, role):
    """The regex of the team form of a role: <team prefix>-<role> or <team prefix>-<role>-<n> (PLAN-STORY-858,
    decision 4). `session rename` and `session upsert` use it with fullmatch."""
    return re.compile(re.escape(f"{prefix}-{role}") + r"(-[0-9]+)?")


_NAME_NUMBER = re.compile(r"-([0-9]+)$")


def name_number(name):
    """The number of a name: its last -<digits> part, or None (also for a name that is not of the team form)."""
    m = _NAME_NUMBER.search(name or "")
    return int(m.group(1)) if m else None


def copy_store(con, a, lead):
    """Copy the store to a new file next to it with the backup API, and return the path. LEAD: the words of the leaf.

    The store runs in WAL mode, so the last writes can be in the -wal file: a copy of the main file alone can miss
    them. The backup API reads 1 consistent state. It reads through a second connection, because SQLite refuses
    (SQLITE_LOCKED) a backup from a connection that holds a write transaction, and the backup of Python then waits
    for ever. The caller holds the write lock (BEGIN IMMEDIATE) and has written nothing yet, so the second
    connection reads the state before the change, and no other session can commit between the copy and the change.
    The file is made first with O_EXCL and mode 600, so the copy is never looser than the store and never replaces a
    file. When the name <store>.copy-<stamp> is taken (2 commands in the same second of --at), the copy takes the
    next free name <store>.copy-<stamp>-2 to -99, each with O_EXCL. Each message names the file, not its folder: the
    folder can hold the home path.
    """
    stamp = a.at.replace("-", "").replace(":", "")
    first = f"{os.path.abspath(a.db_path)}.copy-{stamp}"
    for n in range(1, COPY_NAMES + 1):
        path = first if n == 1 else f"{first}-{n}"
        try:
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            break
        except FileExistsError:
            continue
        except OSError as e:
            raise UsageError(f"{lead}: the copy {os.path.basename(path)} cannot be made ({e.strerror}); "
                             "no change") from None
    else:
        raise UsageError(f"{lead}: the copy {os.path.basename(first)} is there already; no change "
                         "(give another --at, not later than now)")
    os.close(fd)
    try:
        src, dst = sqlite3.connect(a.db_path, timeout=5), sqlite3.connect(path)
        try:
            src.backup(dst)
        finally:
            dst.close()
            src.close()
    except (sqlite3.Error, OSError):
        os.unlink(path)
        raise UsageError(f"{lead}: the copy {os.path.basename(path)} cannot be made; no change") from None
    except BaseException:
        os.unlink(path)
        raise
    return path


def change_row(con, a, table, key, new_key):
    """Remove (NEW_KEY None) or rename 1 row of TABLE, in 1 write transaction, after 1 copy of the store. The same
    transaction records the old key as retired (refuse_retired)."""
    t = ROW_TABLES[table]
    col, where = t["key"], f"{table}.{t['key']}"
    verb = "remove" if new_key is None else "rename"
    lead = f"{t['label']} {verb}"
    if new_key is not None and not t["form"].fullmatch(new_key):
        raise UsageError(f"{lead}: --to does not have the form of {where}; no change", code=2)
    # The time limit of the git call of the checks (review 5, risk 10). A SOFA_GIT_TIMEOUT that is not a number stops
    # the leaf here, before the write lock, with exit 2.
    try:
        limit = git_timeout()
    except UsageError as e:
        raise UsageError(f"{lead}: {e}; no change", code=e.code) from None
    con.execute("BEGIN IMMEDIATE")
    path = None
    try:
        rows = match_rows(con, table, key)
        if len(rows) != 1:
            hint = "; `report` cuts a cell at 28 characters, `report --json` gives the full key" if not rows else ""
            raise UsageError(f"{lead}: the key matches {len(rows)} rows of {table} in any letter case; no change{hint}")
        old = rows[0]
        # The guard reads the scrubbed snapshot, where a key without the form of its field is null.
        if not t["form"].fullmatch(old):
            raise UsageError(f"{lead}: the key does not have the form of {where}, so the snapshot has no such value "
                             "and the guard does not refuse it; no change")
        # 1 read of the private values for the command (1 git call, main_folder), under the write lock: the block
        # "row 11" uses this git call as its seam. Each check of a private value below uses this list (review 3, Q2).
        # The git call runs in its own process group with the time limit LIMIT, and the full group stops on the
        # limit: a git that does not end cannot hold the write lock of the team (review 5, risk 10).
        try:
            values = private_values(con, a.db_path, limit)
        except GitTimeout as e:
            raise UsageError(f"{lead}: {e}") from None
        if not holds_private(values, old):
            raise UsageError(f"{lead}: the key holds no private value of the snapshot guard, so the guard does not "
                             "refuse it; no change")
        if new_key is None:
            # The guard matches in any letter case, so a place holds the key also in another letter case, unless the
            # key has a twin: then a place in another letter case belongs to the twin, and only the exact text counts.
            same = compare_of(con, table, old)
            # The window ends at --at, and never later than now: an --at in the future (a typo of a year) would move
            # the start of the window past each decision of now, and the remove would leave a key that the snapshot
            # still refuses for 24 hours (review 6, finding 1). --at still names the copy and the retired value.
            day_ago = (min(parse_iso(a.at), datetime.now(timezone.utc)) - timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M:%SZ")
            held = []
            for section, field in t["places"]:
                query = PLACE_QUERIES[section]
                n = con.execute(f"SELECT COUNT(*) FROM ({query}) WHERE {same.format(c=field)}",
                                ((day_ago,) if "?" in query else ()) + (old,)).fetchone()[0]
                if n:
                    held.append(f"{section if section == 'queue' else section + '.' + field} ({n} rows)")
            if held:
                raise UsageError(f"{lead}: the key is still in {', '.join(held)}; no change (rename the row instead)")
        else:
            # An item rename keeps the roadmap prefix of the old id, or has none when the old id has none (row 10,
            # D-7357). Else story_metrics moves the trips and the start of the work order to another story, or out of
            # its story.
            if table == "items" and roadmap_prefix(new_key) != roadmap_prefix(old):
                raise UsageError(f"{lead}: --to must keep the roadmap prefix of the old id; no change")
            # A bare roadmap id is the id of a roadmap row, which only the plan-auditor writes (rule 15). A rename to it
            # would turn the work order into a roadmap row (D-7393).
            if table == "items" and _ROADMAP_ID.fullmatch(new_key):
                raise UsageError(f"{lead}: --to is a bare roadmap id; no change (give a work order id)")
            # The hook counts a session as a team session only by the form <team prefix>-<role>[-n] (roleOf).
            role = con.execute("SELECT role FROM sessions WHERE name = ?", (old,)).fetchone()[0] \
                if table == "sessions" else None
            prefix = team_prefix(a) if role else None
            if prefix is not None and holds_private(values, f"{prefix}-{role}"):
                raise UsageError(f"{lead}: the team form of the row holds a private value; no change (remove the row)")
            if prefix is not None and not team_form(prefix, role).fullmatch(new_key):
                raise UsageError(f"{lead}: --to does not have the form <team prefix>-<role>[-n] of the row; no change",
                                 code=2)
            if holds_private(values, new_key):
                raise UsageError(f"{lead}: --to holds a private value of the snapshot guard; no change")
            if match_rows(con, table, new_key):
                raise UsageError(f"{lead}: --to is a key of {table} already; no change")
            # A reference column that holds --to in any letter case is the history of another key (old rows of a key
            # that was removed, or rows with no key row). The rename would merge it with the history of the row, and
            # story_metrics would count both as 1 (review 3, Q1).
            history = []
            for tbl, c in t["refs"]:
                n = con.execute(f"SELECT COUNT(*) FROM {tbl} WHERE lower({c}) = lower(?)", (new_key,)).fetchone()[0]
                if n:
                    history.append(f"{tbl}.{c} ({n} rows)")
            if history:
                raise UsageError(f"{lead}: --to is in the history of other rows ({', '.join(history)}); no change "
                                 "(give another --to)")
            # A reference in another letter case is a reference to the old key, unless the old key has a twin: then
            # such a reference belongs to the twin, and only the exact text changes.
            same = compare_of(con, table, old)
            # With no twin, the rename changes each reference in any letter case. When usage holds the key in 2 letter
            # cases for 1 session (an item) or for 1 item (a session), both rows get the same pair, and
            # UNIQUE(session, item) breaks. The check of the history reads only --to, so it cannot see them (review 4,
            # F1).
            mine, other = USAGE_PAIR[table]
            if same == ANY_CASE and con.execute(
                    f"SELECT 1 FROM usage WHERE lower({mine}) = lower(?) AND {other} IS NOT NULL GROUP BY {other} HAVING COUNT(*) > 1 LIMIT 1",
                    (old,)).fetchone():
                raise UsageError(f"{lead}: usage holds the key in 2 letter cases for 1 {other}; no change "
                                 "(no rename can pass; clear each place that the remove names, then remove the row)")
        path = copy_store(con, a, lead)
        # From the copy to the commit, each error of SQLite stops the leaf with the leaf words. The rollback below
        # takes back the change and deletes the copy (review 4, F1; review 5, G2).
        try:
            if new_key is None:
                con.execute(f"DELETE FROM {table} WHERE {col} = ?", (old,))
            else:
                if table == "items":  # it changes decisions.story (ADR-0016); the guard comes back below
                    con.execute("DROP TRIGGER IF EXISTS decisions_no_update")
                con.execute(f"UPDATE {table} SET {col} = ? WHERE {col} = ?", (new_key, old))
                # The check of the history refuses a --to that a reference column holds, and the check of usage
                # refuses 2 rows of usage that would get the same pair. So UNIQUE(session, item) of usage does not
                # break here. Another unique key of the store (a later index) can still break: the catch below.
                refs = sum(con.execute(f"UPDATE {tbl} SET {c} = ? WHERE {same.format(c=c)}", (new_key, old)).rowcount
                           for tbl, c in t["refs"])
                if table == "items":
                    write_decisions_guard(con)
            con.execute(RETIRE, (retired_key(table, old), a.at))
            con.commit()
        except sqlite3.IntegrityError:
            raise UsageError(f"{lead}: the change breaks a unique key of the store; no change") from None
        except sqlite3.Error as e:
            # Only the code name of the error (for example SQLITE_IOERR_WRITE), never its text: a trigger can put any
            # text in it, and a message names no key and no folder.
            name = getattr(e, "sqlite_errorname", type(e).__name__)
            raise UsageError(f"{lead}: the store gave an error ({name}); no change") from None
    except BaseException:
        con.rollback()
        if path is not None:
            os.unlink(path)
        raise
    print(f"copy {path}")
    if new_key is None:
        print(f"removed 1 row of {table}")
    else:
        print(f"renamed 1 row of {table}, and {refs} references to the key in other rows")


def cmd_item_remove(con, a):
    """Remove 1 item whose id the snapshot guard refuses."""
    change_row(con, a, "items", a.id, None)


def cmd_item_rename(con, a):
    """Give 1 item whose id the snapshot guard refuses a new id."""
    change_row(con, a, "items", a.id, a.to)


def cmd_session_remove(con, a):
    """Remove 1 session whose name the snapshot guard refuses."""
    change_row(con, a, "sessions", a.name, None)


def cmd_session_rename(con, a):
    """Give 1 session whose name the snapshot guard refuses a new name."""
    change_row(con, a, "sessions", a.name, a.to)


# --- the watchdog pilot and the start mark of a session (PLAN-STORY-999, PLAN-STORY-1154) ---

# The 5 values of the pilot. No other file has a copy: `pilot settings`, `pilot mark` and the reader
# `watchdog_values` of sofa_lifecycle.py use this constant.
WATCHDOG_ENV = {
    "CLAUDE_BYTE_STREAM_IDLE_TIMEOUT_MS": "180000",
    "CLAUDE_STREAM_IDLE_TIMEOUT_MS": "300000",
    "CLAUDE_STREAM_FIRST_BYTE_TIMEOUT_MS": "180000",
    "CLAUDE_CODE_RETRY_WATCHDOG": "1",
    "CLAUDE_CODE_RETRY_WATCHDOG_MAX_WAIT_MS": "600000",
}
WATCHDOG_MAX_WAIT_MS = int(WATCHDOG_ENV["CLAUDE_CODE_RETRY_WATCHDOG_MAX_WAIT_MS"])
PILOT_KEY = "pilot.watchdog"
_JOB = re.compile(r"[0-9a-f]{8}")


def pilot_settings_json(a):
    """The --settings value as an object. The message never holds the text: it can hold a secret."""
    try:
        data = json.loads(a.settings)
    except (ValueError, RecursionError):
        data = None
    if not isinstance(data, dict):
        raise UsageError(f"pilot {a.sub}: --settings is not a JSON object; nothing written", 2)
    return data


def watchdog_pilot(con):
    """The pilot key as an object, or None when it is off. A bad key raises ValueError with the cause (no key text)."""
    row = con.execute("SELECT value FROM kv WHERE key = ?", (PILOT_KEY,)).fetchone()
    if row is None or row[0] == "off":
        return None
    try:
        key = json.loads(row[0])
    except (TypeError, ValueError, RecursionError):
        raise ValueError("it is not JSON") from None
    if not isinstance(key, dict) or set(key) != {"sessions", "env", "approved_by"}:
        raise ValueError("it is not an object with exactly sessions, env and approved_by")
    names = key["sessions"]
    if not isinstance(names, list) or not names or not all(isinstance(n, str) and _NAME.fullmatch(n) for n in names):
        raise ValueError("sessions is not a list of 1 or more session names")
    if key["env"] != WATCHDOG_ENV:
        raise ValueError("env is not exactly the 5 values of the pilot")
    by = key["approved_by"]
    if not isinstance(by, str) or not DECISION_ID_RE.fullmatch(by):
        raise ValueError("approved_by is not a decision id")
    if con.execute(f"SELECT 1 FROM {decisions_shown(con)} WHERE id = ? AND vetoed_at IS NULL", (by,)).fetchone() is None:
        raise ValueError("approved_by is not a current decision of the decision log")
    return key


def cmd_pilot_settings(con, a):
    """Print the settings JSON of a fresh start: with the 5 values when the pilot names the station, else the text as
    it came. A bad key or a store that cannot be read gives 1 warning and the text as it came, so it stops no start."""
    data = pilot_settings_json(a)
    out = a.settings
    try:
        key = watchdog_pilot(con) if con is not None else None
        if key is not None and a.station in key["sessions"]:
            env = data.get("env", {})
            if not isinstance(env, dict):
                raise ValueError("the env of --settings is not an object")
            out = json.dumps({**data, "env": {**env, **WATCHDOG_ENV}})
            print(f"dispatch.sh: {a.station} starts with the watchdog pilot values ({key['approved_by']})",
                  file=sys.stderr)
    except ValueError as e:
        print(f"sofa-state: warning: {PILOT_KEY}: {e}; no pilot value set", file=sys.stderr)
    except sqlite3.Error:
        print(f"sofa-state: warning: {PILOT_KEY}: the store cannot be read; no pilot value set", file=sys.stderr)
    print(out)


def cmd_pilot_mark(con, a):
    """Record that the job got the watchdog values. It reads the JSON that the session got, and not the key, because
    the key can change after the start."""
    env = pilot_settings_json(a).get("env")
    if not isinstance(env, dict) or any(env.get(k) != v for k, v in WATCHDOG_ENV.items()):
        print("no mark")
        return
    if not _JOB.fullmatch(a.job):
        raise UsageError("pilot mark: --job is not 8 characters of 0-9a-f; nothing written", 2)
    if not _NAME.fullmatch(a.station):
        raise UsageError("pilot mark: --station is not a session name; nothing written", 2)
    con.execute("BEGIN IMMEDIATE")
    row = con.execute("SELECT station FROM start_marks WHERE job = ?", (a.job,)).fetchone()
    if row is not None:
        con.rollback()
        if row["station"] != a.station:
            raise UsageError(f"pilot mark: the job {a.job} has the mark of another station; nothing written", 2)
        print(f"{a.job} has its mark; no change")
        return
    refuse_retired(con, a, "sessions", a.station, "--station")
    refuse_private_key(con, "pilot mark", "sessions", a.station)
    con.execute("INSERT INTO start_marks (job, station, max_wait_ms, marked_at) VALUES (?, ?, ?, ?)",
                (a.job, a.station, WATCHDOG_MAX_WAIT_MS, a.at))
    con.commit()
    print(f"marked {a.job}")


# --- output helpers ---

def table(rows, header, width=28):
    """Print rows as aligned text columns. Each cell is 1 line (plain) and is cut at WIDTH."""
    if not rows:
        print("  (none)")
        return
    cells = [[plain("" if c is None else str(c))[:width] for c in r] for r in [header] + rows]
    widths = [max(len(r[i]) for r in cells) for i in range(len(header))]
    for r in cells:
        print("  " + "  ".join(c.ljust(w) for c, w in zip(r, widths)).rstrip())


def emit(rows, as_json, columns):
    """Print rows as JSON or as a text table with the given columns."""
    if as_json:
        print(json.dumps([dict(r) for r in rows]))
        return
    table([[r[c] for c in columns] for r in rows], columns)


# --- argument parsing ---

# --- attempts, checkpoints and effects (PLAN-STORY-1000, ADR-0048) ---
# The attempt of a station is the first `claude` process above the call (its process ID and its start time), as the
# holder of the merge lease. `attempt open` is the only writer of attempt rows, and the newest process wins. The gate of
# a station is off until `kv attempt.gate.<station>` is `on`. When it is on, a gated write from a process that is not
# the holder of the open attempt of its station writes nothing and exits 3. A call with no claude process above it, a
# station with no open attempt and a station with the gate off are not gated. The gate is a consistency guard, not a
# security boundary (ADR-0033).

ATTEMPT_GATE_KEY = "attempt.gate."
EFFECT_KINDS = ["push", "pr-open", "pr-comment", "pr-review", "merge", "issue-open", "issue-comment", "slack-post"]
EFFECT_OUTCOMES = ["done", "not-done", "uncertain"]
CHECKPOINT_RESULTS = ["ok", "fail", "none"]
_STEP = re.compile(r"[a-z0-9-]{1,40}")
# A value of --evidence, --child-work and --target: <kind>:<id> (for example pr:4237, sha:<40 hex>, op:<op>).
_REF = re.compile(r"[a-z][a-z0-9-]{0,19}:[A-Za-z0-9._:-]{1,128}")
EVIDENCE_MAX = 5
CHILD_WORK_MAX = 10


def started_after(a_pid, a_start, b_pid, b_start):
    """True when process A started after process B (2 values of `process_start`, which sort as text). 2 starts in the
    same second: the higher process ID is newer. A start of None is never newer, so it takes no attempt."""
    if a_start is None:
        return False
    if b_start is None:
        return True
    return (a_start, a_pid) > (b_start, b_pid)


def gate_on(con, station):
    if not station:
        return False
    row = con.execute("SELECT value FROM kv WHERE key = ?", (ATTEMPT_GATE_KEY + station,)).fetchone()
    return row is not None and row[0] == "on"


def gate_caller(con, station):
    """The caller of a gated write, found before the write lock: None when the gate of STATION is off (so no `ps` call
    runs) or when no claude process is above the call (a person in a terminal, A4)."""
    if not gate_on(con, station):
        return None
    try:
        return lease_caller()
    except UsageError:
        return None


def open_attempt(con, station):
    return con.execute("SELECT * FROM attempts WHERE station = ? AND closed_at IS NULL ORDER BY generation DESC",
                       (station,)).fetchone()


def holds_attempt(row, caller):
    """True when CALLER is the process of the attempt ROW (None: no open attempt)."""
    return row is not None and is_caller(row["holder_pid"], row["holder_start"], row["opened_at"], caller)


def attempt_gate(con, station, caller):
    """The gate of 1 write. The caller holds the write lock. Exit 3 when the gate of STATION is on, the caller is
    known, the station has an open attempt, and the caller is not its holder."""
    if not gate_on(con, station) or caller is None:
        return
    row = open_attempt(con, station)
    if row is None or holds_attempt(row, caller):
        return
    raise UsageError(f"stale attempt: {station} generation {row['generation']} is open; this process is not its "
                     "holder; nothing written", 3)


def item_station(con, item_id, session=None):
    """The station of a write of a work order: SESSION when given, else the holder of the row."""
    if session:
        return session
    row = con.execute("SELECT session FROM items WHERE id = ?", (item_id,)).fetchone()
    return row["session"] if row and row["session"] else None


def cmd_attempt_open(con, a):
    """Open the attempt of a station for this process. The holder of the open attempt keeps its generation, and it
    writes only its start time, when the row has the old form (PLAN-STORY-1316). A gone holder or a holder that started
    before the caller: the next generation, and the older row closes as superseded. A live holder that started after the
    caller, an unknown holder, or an unknown process of the caller: exit 3, nothing written (PLAN-STORY-1318)."""
    if not _NAME.fullmatch(a.station):
        raise UsageError(f"--station {plain(a.station)} is not a session name; nothing written", 2)
    try:
        caller = lease_caller()  # the ps calls run before the write lock
    except CallerUnknown:
        raise UsageError("attempt open: ps gives no answer for a process above this call; nothing written", 3) from None
    except UsageError:
        raise UsageError("attempt open: no claude process above this call; nothing written", 3) from None
    seen = open_attempt(con, a.station)
    live = process_start(seen["holder_pid"]) if seen is not None and not holds_attempt(seen, caller) else None
    sid = os.environ.get("CLAUDE_CODE_SESSION_ID") or ""
    con.execute("BEGIN IMMEDIATE")
    try:
        row = open_attempt(con, a.station)
        if holds_attempt(row, caller):
            con.execute("UPDATE attempts SET holder_start = ? WHERE station = ? AND generation = ? AND holder_start <> ?",
                        (caller[1], a.station, row["generation"], caller[1]))
            con.commit()
            print(f"generation {row['generation']}")
            return
        if row is not None and (seen is None or tuple(row) != tuple(seen)
                                or live is None and pid_exists(row["holder_pid"])):
            raise UsageError(f"attempt open: the state of the holder of {a.station} generation {row['generation']} is "
                             "unknown; nothing written", 3)
        if (row is not None and same_start(row["holder_start"], live, row["opened_at"])
                and not started_after(caller[0], caller[1], row["holder_pid"], live)):
            raise UsageError(f"attempt open: {a.station} generation {row['generation']} is held by a newer live "
                             "process; nothing written", 3)
        top = con.execute("SELECT MAX(generation) FROM attempts WHERE station = ?", (a.station,)).fetchone()[0]
        generation = (top or 0) + 1
        if row is not None:
            con.execute("UPDATE attempts SET closed_at = ?, cause = 'superseded' WHERE station = ? AND generation = ?",
                        (a.at, a.station, row["generation"]))
        con.execute("INSERT INTO attempts (station, generation, holder_pid, holder_start, session_id, opened_at) "
                    "VALUES (?, ?, ?, ?, ?, ?)", (a.station, generation, caller[0], caller[1],
                                                  sid if _UUID.fullmatch(sid) else None, a.at))
        con.commit()
    except BaseException:
        if con.in_transaction:
            con.rollback()
        raise
    print(f"generation {generation}")


def cmd_attempt_show(con, a):
    """Print the gate, the open attempt of a station, and whether this process is its holder (a read)."""
    row = open_attempt(con, a.station)
    try:
        caller = lease_caller()
    except CallerUnknown:
        caller = UNKNOWN
    except UsageError:
        caller = None
    if caller is None:
        me = "none"
    elif caller is UNKNOWN:
        me = "unknown"
    elif holds_attempt(row, caller):
        me = "holder"
    else:
        me = "not-holder"
    out = {"station": a.station, "gate": "on" if gate_on(con, a.station) else "off",
           "generation": row["generation"] if row else None, "caller": me}
    if a.json:
        print(json.dumps(out))
        return
    print(f"gate {out['gate']}")
    print(f"open generation {row['generation']}" if row else "no open attempt")
    print(f"caller {me}")


def item_round(con, item_id):
    """1, plus each change of the work order from a closed state to an open state (each --reopen)."""
    closed, opened = ",".join("?" * len(CLOSED_STATES)), ",".join("?" * len(OPEN_STATES))
    return 1 + con.execute(f"SELECT COUNT(*) FROM item_history WHERE item = ? AND old_state IN ({closed}) "
                           f"AND new_state IN ({opened})", (item_id, *CLOSED_STATES, *OPEN_STATES)).fetchone()[0]


def cmd_item_round(con, a):
    if con.execute("SELECT 1 FROM items WHERE id = ?", (a.id,)).fetchone() is None:
        raise UsageError(f"item {plain(a.id)} has no row", 2)
    print(item_round(con, a.id))


def check_refs(flag, values, limit):
    values = values or []
    if len(values) > limit:
        raise UsageError(f"{flag}: at most {limit} values; nothing written", 2)
    for v in values:
        if not _REF.fullmatch(v):
            raise UsageError(f"{flag}: a value is not <kind>:<id> ([a-z][a-z0-9-]*:[A-Za-z0-9._:-]+); nothing "
                             "written", 2)
    return " ".join(values) or None


def refuse_secret(command, values):
    if any(v and _SECRET.search(str(v)) for v in values):
        raise UsageError(f"{command}: a value looks like a secret; nothing written", 2)


def check_station_name(session):
    if not _NAME.fullmatch(session or ""):
        raise UsageError(f"--session {plain(session or '')} is not a session name; nothing written", 2)


def cmd_checkpoint_write(con, a):
    """Add 1 checkpoint row of a work order (append-only; the highest seq is the current step). Gated."""
    if not _ID.fullmatch(a.work_order):
        raise UsageError(f"--work-order {plain(a.work_order)} is not an item id; nothing written", 2)
    check_station_name(a.session)
    for flag, word in (("--step", a.step), ("--next-step", a.next_step)):
        if word is not None and not _STEP.fullmatch(word):
            raise UsageError(f"{flag}: 1 to 40 characters of [a-z0-9-]; nothing written", 2)
    if a.result is not None and a.result not in CHECKPOINT_RESULTS:
        raise UsageError(f"--result: 1 of {', '.join(CHECKPOINT_RESULTS)}; nothing written", 2)
    if a.recovery_count < 0:
        raise UsageError("--recovery-count: 0 or more; nothing written", 2)
    evidence = check_refs("--evidence", a.evidence, EVIDENCE_MAX)
    child = check_refs("--child-work", a.child_work, CHILD_WORK_MAX)
    refuse_secret("checkpoint write", [a.work_order, a.step, a.next_step, evidence, child])
    caller = gate_caller(con, a.session)
    con.execute("BEGIN IMMEDIATE")
    try:
        attempt_gate(con, a.session, caller)
        row = open_attempt(con, a.session)
        seq = (con.execute("SELECT MAX(seq) FROM checkpoints WHERE work_order = ?", (a.work_order,)).fetchone()[0]
               or 0) + 1
        con.execute("INSERT INTO checkpoints (work_order, seq, station, generation, step, result, evidence, next_step, "
                    "child_work, recovery_count, at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (a.work_order, seq, a.session, row["generation"] if row else 0, a.step, a.result, evidence,
                     a.next_step, child, a.recovery_count, a.at))
        con.commit()
    except BaseException:
        con.rollback()
        raise
    print(f"seq {seq}")


def cmd_checkpoint_show(con, a):
    rows = con.execute("SELECT * FROM checkpoints WHERE work_order = ? ORDER BY seq", (a.work_order,)).fetchall()
    if not a.all:
        rows = rows[-1:]
    out = [dict(r) for r in rows]
    if a.json:
        print(json.dumps(out))
        return
    if not out:
        print(f"{plain(a.work_order)}: no checkpoint")
    for r in out:
        print(" ".join(f"{k}={plain(str(v))}" for k, v in r.items() if v is not None))


def effect_row(con, op):
    return con.execute("SELECT * FROM effects WHERE op = ?", (op,)).fetchone()


def cmd_effect_begin(con, a):
    """Open the effect OP before its action. Print `begin <op>` (act), `done <op> <evidence>` (do not act), or
    `check <op> <kind> <target>` with exit 4 (run the read-only check of the kind first). Gated."""
    check_request_key(a.request)
    if not _ID.fullmatch(a.work_order):
        raise UsageError(f"--work-order {plain(a.work_order)} is not an item id; nothing written", 2)
    check_station_name(a.session)
    if a.kind not in EFFECT_KINDS:
        raise UsageError(f"--kind: 1 of {', '.join(EFFECT_KINDS)}; nothing written", 2)
    check_refs("--target", [a.target], 1)
    refuse_secret("effect begin", [a.request, a.work_order, a.target])
    caller = gate_caller(con, a.session)
    con.execute("BEGIN IMMEDIATE")
    try:
        attempt_gate(con, a.session, caller)
        row = effect_row(con, a.request)
        if row is not None and (row["work_order"], row["kind"], row["target"]) != (a.work_order, a.kind, a.target):
            raise UsageError("effect begin: the op was used for another effect; nothing written", 2)
        attempt = open_attempt(con, a.session)
        generation = attempt["generation"] if attempt else 0
        if row is None:
            con.execute("INSERT INTO effects (op, work_order, kind, target, station, generation, begun_at) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?)",
                        (a.request, a.work_order, a.kind, a.target, a.session, generation, a.at))
            line = f"begin {a.request}"
        elif row["outcome"] == "not-done":
            con.execute("UPDATE effects SET station = ?, generation = ?, begun_at = ?, outcome = NULL, evidence = NULL, "
                        "ended_at = NULL WHERE op = ?", (a.session, generation, a.at, a.request))
            line = f"begin {a.request}"
        elif row["outcome"] == "done":
            line = f"done {a.request} {row['evidence'] or ''}".rstrip()
        else:  # open (any attempt) or uncertain
            con.rollback()
            print(f"check {a.request} {row['kind']} {row['target']}")
            raise Quiet("", 4)
        con.commit()
    except BaseException:
        if con.in_transaction:
            con.rollback()
        raise
    print(line)


def cmd_effect_end(con, a):
    """Record the outcome of the effect OP. Gated. Open: any outcome. uncertain: done or not-done (a later check proved
    it), or uncertain again (only checked_at changes). done: only the same outcome with the same evidence (nothing
    written). Each other change: exit 2."""
    check_request_key(a.request)
    check_station_name(a.session)
    if a.outcome not in EFFECT_OUTCOMES:
        raise UsageError(f"--outcome: 1 of {', '.join(EFFECT_OUTCOMES)}; nothing written", 2)
    evidence = check_refs("--evidence", a.evidence, EVIDENCE_MAX)
    refuse_secret("effect end", [a.request, evidence])
    caller = gate_caller(con, a.session)
    con.execute("BEGIN IMMEDIATE")
    try:
        attempt_gate(con, a.session, caller)
        row = effect_row(con, a.request)
        if row is None:
            raise UsageError("effect end: no effect row of this op; begin it first; nothing written", 2)
        if row["station"] != a.session:
            raise UsageError(f"effect end: the op is an effect of {plain(row['station'])}; nothing written", 2)
        now = row["outcome"]
        if now is None or (now == "uncertain" and a.outcome != "uncertain"):
            con.execute("UPDATE effects SET outcome = ?, evidence = ?, ended_at = ?, checked_at = ? WHERE op = ?",
                        (a.outcome, evidence, a.at, a.at, a.request))
        elif now == "uncertain":
            con.execute("UPDATE effects SET checked_at = ? WHERE op = ?", (a.at, a.request))
        elif not (now == "done" and a.outcome == "done" and evidence == row["evidence"]):
            raise UsageError(f"effect end: the outcome is {now}; it does not change to {a.outcome}; nothing written", 2)
        con.commit()
    except BaseException:
        con.rollback()
        raise


def cmd_effect_open(con, a):
    """Print each effect with no outcome or with `uncertain` (a read)."""
    sql = "SELECT * FROM effects WHERE (outcome IS NULL OR outcome = 'uncertain')"
    args = ()
    if a.session:
        sql, args = sql + " AND station = ?", (a.session,)
    rows = [dict(r) for r in con.execute(sql + " ORDER BY begun_at, op", args)]
    if a.json:
        print(json.dumps(rows))
        return
    for r in rows:
        print(f"{r['outcome'] or 'open'} {r['op']} {r['kind']} {r['target']} {r['station']} generation "
              f"{r['generation']}")


def build_parser():
    """Build the argparse tree. --db and --at are accepted before and after the command words."""
    def add_common(parser, default):
        parser.add_argument("--db", default=default,
                            help="database path (else $SOFA_STATE_DB, else <main folder>/.sofa/state.db)")
        parser.add_argument("--at", type=norm_iso, default=default,
                            help="time to record, ISO-8601 (default: now, UTC)")

    # SUPPRESS on the leaf copy keeps a value given before the command words.
    common = argparse.ArgumentParser(add_help=False)
    add_common(common, argparse.SUPPRESS)

    p = argparse.ArgumentParser(prog="sofa-state", description="The SQLite state store of sofa.")
    add_common(p, None)
    top = p.add_subparsers(dest="cmd", required=True, metavar="COMMAND")

    def leaf(parent, name, func, help_text):
        sp = parent.add_parser(name, parents=[common], help=help_text, description=help_text)
        sp.set_defaults(func=func)
        return sp

    def group(name, help_text):
        g = top.add_parser(name, help=help_text, description=help_text)
        return g.add_subparsers(dest="sub", required=True, metavar="ACTION")

    leaf(top, "init", lambda con, a: None, "create the schema when it is not there")

    s = group("session", "sessions of the fleet")
    sp = leaf(s, "upsert", cmd_session_upsert, "insert or update a session; it refuses an --id that does not have the form of a session id (an empty --id keeps the stored id, and exits 2 for a name with no stored id; --no-id writes a row with no session id, for a migration); it does not check the caller (a consistency guard, not a security boundary), and at a restart it marks the started work orders of that name left over")
    sp.add_argument("--name", required=True)
    ig = sp.add_mutually_exclusive_group(required=True)
    ig.add_argument("--id", help='the session id: give "$CLAUDE_CODE_SESSION_ID"')
    ig.add_argument("--no-id", action="store_true",
                    help="write the row with no session id (a migration); a name that has a row keeps its stored id")
    sp.add_argument("--role", required=True)
    sp.add_argument("--model")
    sp.add_argument("--state", choices=["live", "stopped"],
                    help="live on insert when omitted; kept on update when omitted")
    sp.add_argument("--item", help="item the session works on; clears free_since")
    sp = leaf(s, "free", cmd_session_free, "set the item to NULL and free_since to now")
    sp.add_argument("--name", required=True)
    sp = leaf(s, "colour", cmd_session_colour, "record the colour that /color set in the session")
    sp.add_argument("--name", required=True)
    sp.add_argument("--colour", required=True)
    sp = leaf(s, "heartbeat", cmd_session_heartbeat, "record a heartbeat")
    sp.add_argument("--name", required=True)
    sp = leaf(s, "remove", cmd_session_remove, "remove 1 session whose name the snapshot guard refuses")
    sp.add_argument("--name", required=True)
    sp.set_defaults(lock_tries=1, locked="session remove: the store is locked by another writer; no change (try again)")
    sp = leaf(s, "rename", cmd_session_rename, "give 1 session whose name the snapshot guard refuses a new name")
    sp.add_argument("--name", required=True)
    sp.add_argument("--to", required=True)
    sp.set_defaults(lock_tries=1, locked="session rename: the store is locked by another writer; no change (try again)")
    sp = leaf(s, "list", cmd_session_list, "print all sessions; it first sets the state of each row to live or "
              "stopped from the session list of Claude Code, when that list reads (--json adds the key liveness)")
    sp.add_argument("--json", action="store_true")
    sp.add_argument("--read-only", action="store_true",
                    help="print the rows as they are: no read of the session list of Claude Code, and no write")
    sp = leaf(s, "ids", cmd_session_ids, "print each full session id of the name in usage_logs, oldest first; "
              "--json adds the time and the names of the sessions rows that hold the id. --all in place of --name "
              "reads the ids of each name of usage_logs in 1 read (--json: 1 object with a key for each name; "
              "text: `<name> <id>` lines). It makes no store")
    who = sp.add_mutually_exclusive_group(required=True)
    who.add_argument("--name")
    who.add_argument("--all", action="store_true")
    sp.add_argument("--json", action="store_true")
    sp.set_defaults(read_only=True)

    i = group("item", "work items (stories, features)")
    sp = leaf(i, "set", cmd_item_set, "insert or update an item; an empty value clears --pr, --branch, --worktree, --waits-for, and --session of a roadmap row. The guards (reopen, session, owner) are a consistency check, not a security boundary: they run only when the caller is known (CLAUDE_CODE_SESSION_ID names a session). It prints 1 stderr line `<id>: <old> -> <new>` for each other row that the map of old state words changed")
    sp.add_argument("--id", required=True)
    sp.add_argument("--state")
    sp.add_argument("--pr")
    sp.add_argument("--branch")
    sp.add_argument("--worktree")
    sp.add_argument("--waits-for", dest="waits_for")
    sp.add_argument("--session")
    sp.add_argument("--reopen", action="store_true")
    sp.add_argument("--type", dest="work_type",
                    help="the work type of a work order: feature, bug, issue or operations (with no value or an "
                         "empty value, the work type of its id: STORY-461)")
    sp.add_argument("--waits-on", dest="waits_on",
                    help="what the work order waits for: station:<a role of a session of the team>, human:<login> or "
                         "chore:<an open chore id> (an empty value clears it; STORY-460)")
    sp.add_argument("--summary", help="1 line on the work of the work order, at most 200 characters (an empty value "
                                      "clears it; STORY-463)")
    sp.add_argument("--take-over", dest="take_over", action="store_true",
                    help="write a work order of another session; give it only when a TASK gives you that work order (a plain flag: no check of who gave it)")
    sp = leaf(i, "migrate", cmd_item_migrate, "change the old state words of the items to the new words")
    sp.add_argument("--dry-run", dest="dry_run", action="store_true")
    sp = leaf(i, "list", cmd_item_list, "print the item rows (a read command)")
    sp.add_argument("--session", help="keep only the rows of this session")
    sp.add_argument("--open", action="store_true", help="keep only the rows whose state is not closed")
    sp.add_argument("--json", action="store_true")
    sp = leaf(i, "remove", cmd_item_remove, "remove 1 item whose id the snapshot guard refuses")
    sp.add_argument("--id", required=True)
    sp.set_defaults(lock_tries=1, locked="item remove: the store is locked by another writer; no change (try again)")
    sp = leaf(i, "rename", cmd_item_rename, "give 1 item whose id the snapshot guard refuses a new id")
    sp.add_argument("--id", required=True)
    sp.add_argument("--to", required=True)
    sp.set_defaults(lock_tries=1, locked="item rename: the store is locked by another writer; no change (try again)")
    sp = leaf(i, "close", cmd_item_close, "with --pr N: close the open work orders of a PR that is on origin/main: "
              "merged for a row with a branch, else done (STORY-510); it writes the rows of other sessions; exit 2 when "
              "the PR is not landed. With --id: set the work order to done, cancelled or waiting and log the header of "
              "its message in 1 transaction (PLAN-STORY-680); a second call in the same round writes nothing")
    sp.add_argument("--pr", type=int)
    sp.add_argument("--id")
    sp.add_argument("--state", help="done, cancelled or waiting")
    sp.add_argument("--waits-for", dest="waits_for")
    sp.add_argument("--session", help="your name; also the --from of the message")
    sp.add_argument("--type", dest="msg_type", help="the type of the message")
    sp.add_argument("--to", dest="to_name")
    sp.add_argument("--subject")
    sp.add_argument("--request", help="the key of the step; with no --request, the work order, the type and the round")
    leaf(i, "sweep", cmd_item_sweep, "close the open work orders of each PR on origin/main that landed by --at (STORY-510)")
    request_help = ("a key of this step (1 to 128 characters; the msg_id of the message): a second call with the key "
                    "writes nothing (PLAN-STORY-680)")
    sp = leaf(i, "trip", cmd_item_trip, "record a hand-over between two roles")
    sp.add_argument("--id", required=True)
    sp.add_argument("--from", dest="from_role", required=True)
    sp.add_argument("--to", dest="to_role", required=True)
    sp.add_argument("--request", help=request_help)

    m = group("message", "message headers")
    sp = leaf(m, "log", cmd_message_log, "record a message header (never the body)")
    sp.add_argument("--type", required=True)
    sp.add_argument("--from", dest="from_name", required=True)
    sp.add_argument("--to", dest="to_name", required=True)
    sp.add_argument("--subject", required=True)
    sp.add_argument("--request", help=request_help)

    st = group("story", "the progress of 1 story in a story station (ADR-0039, DATA-06)")
    sp = leaf(st, "step", cmd_story_step, "insert 1 row of the progress of a story and print its id; a bad value "
              "exits 2 and writes nothing")
    sp.add_argument("--story", required=True, help="the story id, for example PLAN-STORY-1234")
    sp.add_argument("--station", required=True, help="the session name of the story station")
    sp.add_argument("--kind", required=True, help="start, report, verdict, blocked, answer, wait, message, next or done")
    sp.add_argument("--role", help="the role type, for example story-reviewer")
    sp.add_argument("--agent-id", dest="agent_id", help="the agent id of the role subagent")
    sp.add_argument("--round", type=int, help="the review round, 1 to 3")
    sp.add_argument("--head", help="the head commit of the PR, 40 hex characters")
    sp.add_argument("--pr", type=int)
    sp.add_argument("--result", help="the result word of the kind")
    sp.add_argument("--detail", help=f"1 line, at most {STORY_TEXT_MAX} characters, with no secret")
    sp.add_argument("--next", help=f"the next step in plain words: 1 line, at most {STORY_TEXT_MAX} characters")
    sp.add_argument("--request", help="a key of this step (1 to 128 characters): a second call with the key writes "
                                      "nothing and prints nothing")
    sp = leaf(st, "show", cmd_story_show, "print the rows of 1 story in order and a summary for a replacement "
              "station (a read command; it makes no store)")
    sp.add_argument("--story", required=True)
    sp.add_argument("--json", action="store_true")
    sp.set_defaults(read_only=True)
    sp = leaf(st, "stuck", cmd_story_stuck, "print station, story, minutes and the last kind (1 tab between) for each "
              "story station with no progress for --limit-min minutes (a read command; it makes no store)")
    sp.add_argument("--limit-min", dest="limit_min", type=int, default=STORY_STUCK_MIN,
                    help=f"the minutes with no row and no heartbeat (default {STORY_STUCK_MIN})")
    sp.add_argument("--json", action="store_true")
    sp.set_defaults(read_only=True)
    sp = leaf(st, "cost", cmd_story_cost, "print the calls, the tokens and the cost of the story station sessions of "
              "1 story and of each agent type of their subagents (a read command; it makes no store)")
    sp.add_argument("--story", required=True)
    sp.add_argument("--config", help=f"the floor configuration with the prices (default: <main folder>/{FLOOR_CONFIG})")
    sp.add_argument("--json", action="store_true")
    sp.set_defaults(read_only=True)
    sp = leaf(st, "start-check", cmd_story_start_check, "say if a role of 1 story can start: exit 0, or exit 3 with 1 "
              "line for each cause (an open block, the judged heads, the cost); it writes no story row "
              "(PLAN-STORY-1302)")
    sp.add_argument("--story", required=True)
    sp.add_argument("--station", help="the session name of the story station: first scan its logs, as `usage scan` does")
    sp.add_argument("--head", help="the head that a judge gets, 40 hex characters")
    sp.add_argument("--config", help=f"the floor configuration with the prices (default: <main folder>/{FLOOR_CONFIG})")
    sp.add_argument("--json", action="store_true")

    d = group("decision", "decisions per story")
    sp = leaf(d, "log", cmd_decision_log, "record a decision and print its id")
    sp.add_argument("--id", help="the id; with no --id, the highest D-<n> of the store plus 1")
    sp.add_argument("--corrects", metavar="D-ID", help="the decision that this new row corrects; give the full right "
                    "entry. The old row stays, and it is not current any more")
    sp.add_argument("--story", required=True)
    # The 4 values of the decision tables of docs/adlc.md, section 4. A value outside
    # the list exits 2 and writes nothing, so the digest and the band audit can read each row.
    sp.add_argument("--level", required=True, choices=DECISION_LEVELS)
    sp.add_argument("--confidence", required=True, choices=DECISION_CONFIDENCES)
    sp.add_argument("--reversibility", required=True, choices=DECISION_REVERSIBILITIES)
    sp.add_argument("--visibility", required=True, choices=DECISION_VISIBILITIES)
    sp.add_argument("--by", required=True, help="who decided, for example decision-judge or hitl")
    sp.add_argument("--summary", required=True)
    sp.add_argument("--basis", action="append", metavar="SOURCE",
                    help="a decision source of the decision; repeat it. The forms: " + BASIS_FORMS)
    sp.add_argument("--note", help="the pages, the recommendations of the roles and the ids of the decision: 1 line that "
                    "no text for a person shows")
    sp.add_argument("--ask", help="the question id of the hitl card of this decision (PLAN-STORY-1111)")
    sp = leaf(d, "check", cmd_decision_check,
              "check that each decision of the block ## Autonomous decisions of a PR body has a decision source")
    sp.add_argument("--body-file", required=True, help="the file with the PR body; - reads stdin")
    sp.add_argument("--head", help="the head commit of the PR: a page that the PR adds counts")
    sp.add_argument("--root", help="the folder with .claude/knowledge.json (default: the main folder)")
    sp = leaf(d, "line", cmd_decision_line, "print a decision as a quoted sentence for a person, with no visible id")
    sp.add_argument("--id", required=True)
    sp.add_argument("--form", choices=["list", "quote", "text"], default="list",
                    help="list: a line of ## Autonomous decisions; quote: for a comment or a wait text; text: for a chat")
    group_mark = sp.add_mutually_exclusive_group()
    group_mark.add_argument("--judge", metavar="D-ID", help="the decision that approves this one (station Rule 7)")
    group_mark.add_argument("--cite-only", metavar="REASON", help="the decision only names a risky subject")
    sp = leaf(d, "floor", cmd_decision_floor, "print the floor of the decision ids and the next id")
    sp.add_argument("--set", metavar="N", help="set the floor to N; not below the highest id of the store")
    sp = leaf(d, "risky", cmd_decision_risky, "print the risky subjects that the summary of a decision names")
    sp.add_argument("--id", required=True)
    sp = leaf(d, "veto", cmd_decision_veto, "veto a decision with a new row, and print its id")
    sp.add_argument("--id", required=True, help="the decision to veto")
    sp.add_argument("--by", required=True, help="who vetoes, for example human:<github login>")
    sp.add_argument("--summary", required=True, help="why, in 1 line")
    sp = leaf(d, "list", cmd_decision_list, "print decisions")
    sp.add_argument("--story")
    sp.add_argument("--since", type=norm_iso, help="ISO-8601 lower bound")
    sp.add_argument("--json", action="store_true")

    k = group("ask", "asks to hitl")
    sp = leaf(k, "open", cmd_ask_open, "open an ask; with --question, keep the words and the options of the card")
    sp.add_argument("--id", required=True)
    sp.add_argument("--story", required=True)
    sp.add_argument("--priority", required=True)
    sp.add_argument("--question", help="the words of the question (STORY-458)")
    sp.add_argument("--option", action="append", help="the words of 1 option; repeat it in the order of the card")
    sp.add_argument("--recommend", type=int, help="the number of the option that hitl recommends (1 for the first)")
    sp.add_argument("--reason", help="1 sentence: why hitl recommends that option")
    sp.add_argument("--channel", choices=ASK_CHANNELS, help="where hitl asked the question")
    sp = leaf(k, "approve", cmd_ask_approve, "write the Approve record of 1 hitl card (PLAN-STORY-1111); only hitl")
    sp.add_argument("--id", required=True, help="the question id of the card")
    sp.add_argument("--issue", required=True, type=int, help="the number of the public issue")
    sp.add_argument("--card", required=True, choices=APPROVE_CARDS)
    sp.add_argument("--answer", required=True, choices=APPROVE_ANSWERS)
    sp.add_argument("--text-file", required=True, help="the file with the final comment text; stored as it is")
    sp.add_argument("--label", action="append", help="1 label to add; repeat it")
    sp.add_argument("--close", required=True, choices=("yes", "no"))
    sp.add_argument("--session", required=True, help="the name of the hitl session")
    sp = leaf(k, "close", cmd_ask_close, "close an ask")
    sp.add_argument("--id", required=True)
    sp = leaf(k, "reopen", cmd_ask_reopen, "open a closed ask again, after a person took the answer back")
    sp.add_argument("--id", required=True)
    sp = leaf(k, "ack", cmd_ask_ack, "record the first acknowledgement of an ask by a person (STORY-447)")
    sp.add_argument("--id", required=True)
    sp.add_argument("--by", required=True, help="human:<github field of the person in sofa-people list>")
    sp.add_argument("--channel", required=True, choices=NEED_CHANNELS, help="where the person saw it")
    sp = leaf(k, "list", cmd_ask_list, "print all asks")
    sp.add_argument("--json", action="store_true")

    n = group("interaction", "human interactions per story")
    sp = leaf(n, "log", cmd_interaction_log, "record one interaction")
    sp.add_argument("--story", required=True)
    sp.add_argument("--kind", required=True, choices=INTERACTION_KINDS)
    sp.add_argument("--by", required=True)
    sp = leaf(n, "list", cmd_interaction_list, "print the interactions of one story with their void rows")
    sp.add_argument("--story", required=True)
    sp.add_argument("--json", action="store_true")
    sp = leaf(n, "void", cmd_interaction_void,
              "add a void row for one interaction; the metrics skip it (a consistency guard, not a security boundary: "
              "a station voids its own rows, and plan-auditor voids any row; a call with no known caller is not stopped)")
    sp.add_argument("--id", required=True, type=row_id)
    sp.add_argument("--by", required=True)
    sp.add_argument("--reason", required=True,
                    help=f"at most {VOID_REASON_MAX} characters after the strip; no personal value (a session id, a path, "
                         "a person login, a machine value) and no token")

    u = group("usage", "tokens per session per item")
    sp = leaf(u, "set", cmd_usage_set, "set the token count")
    sp.add_argument("--session", required=True)
    sp.add_argument("--item", required=True)
    sp.add_argument("--tokens", required=True, type=int)
    sp = leaf(u, "scan", cmd_usage_scan, "write the priced API calls of the session logs of a station to usage_calls "
              "(the Stop hook runs it after each turn)")
    sp.add_argument("--name", required=True, help="the station (the session name)")
    sp.add_argument("--id", help="a Claude Code session id of the station to add before the scan")

    c = group("chore", "the steps that only a person can do (STORY-459)")
    fl = group("floor", "the floor configuration: a guided bootstrap and a check")
    sp = leaf(fl, "init", cmd_floor_init, "propose the floor configuration from the roadmap; --write writes it")
    sp.add_argument("--config", help=f"the floor configuration (default: <main folder>/{FLOOR_CONFIG})")
    sp.add_argument("--stream", action="append", help="MILESTONE-<n>=product|quality|operations (repeatable)")
    sp.add_argument("--default-stream", dest="default_stream", help="the stream of each other milestone (product)")
    sp.add_argument("--write", action="store_true", help="write the file, only when it does not exist")
    sp = leaf(fl, "check", cmd_floor_check, "check the floor configuration with the strict reader")
    sp.add_argument("--config", help=f"the floor configuration (default: <main folder>/{FLOOR_CONFIG})")
    sp2 = leaf(fl, "migrate", cmd_floor_migrate, "print the revision 2 form of a revision 1 floor configuration; "
               "--write replaces the file")
    sp2.add_argument("--config", help=f"the floor configuration (default: <main folder>/{FLOOR_CONFIG})")
    sp2.add_argument("--write", action="store_true", help="replace the file after the strict reader checks it")
    sp2 = leaf(fl, "document-fix", cmd_floor_document_fix, "print the document-fix route of origin/main: refuse or "
               "allow (ADR-0031); each failure prints refuse")
    sp2.add_argument("--repo", help="the main folder (default: the main folder of the current folder)")
    lp = group("loop", "the actions alone of the orchestrator in the operating loop (STORY-601, ADR-0023)")
    sp = leaf(lp, "actions", cmd_loop_actions, "print the queue order, the held work, the spec work and the closes")
    sp.add_argument("--config", help=f"the floor configuration (default: <main folder>/{FLOOR_CONFIG})")
    r = group("recommend", "the recommendations of the operating loop to the operator (STORY-600, ADR-0023)")
    sp = leaf(r, "sync", cmd_recommend_sync, "raise a recommendation for each signal that needs the operator and opened")
    sp.add_argument("--config", help=f"the floor configuration (default: <main folder>/{FLOOR_CONFIG})")
    sp = leaf(r, "decide", cmd_recommend_decide, "record the decision of the operator on a recommendation")
    sp.add_argument("--id", required=True)
    sp.add_argument("--decision", required=True, help="accepted, changed or declined")
    sp.add_argument("--by", required=True, help="human:<github field of the operator in sofa-people list>")
    sp.add_argument("--change", help="changed: the words of the change")
    sp = leaf(c, "open", cmd_chore_open, "open a chore: a step that only a person can do")
    sp.add_argument("--id", required=True)
    sp.add_argument("--station", required=True, help="the role that waits for the step")
    sp.add_argument("--item", help="the work order that waits for the step")
    sp.add_argument("--words", required=True, help="the words of the step")
    sp = leaf(c, "done", cmd_chore_done, "mark an open chore done")
    sp.add_argument("--id", required=True)
    sp.add_argument("--by", required=True, help="human:<github field of the person in sofa-people list>, or the role that checked the step")
    sp = leaf(c, "list", cmd_chore_list, "print each chore (a read command)")
    sp.add_argument("--json", action="store_true")

    pe = group("people", "the human team: a read copy of the person pages (sofa-people writes and reads it)")
    sp = leaf(pe, "upsert", cmd_people_upsert, "write each person of a JSON file as 1 row; it prints counts only")
    sp.add_argument("--file", required=True,
                    help="a JSON list of the objects of sofa-people list --json; - is stdin")
    sp.add_argument("--replace", action="store_true", help="also remove each person that the file does not hold")
    sp.add_argument("--dry-run", dest="dry_run", action="store_true", help="print the counts and write nothing")
    sp = leaf(pe, "teams-id", cmd_people_teams_id, "print the Teams ID of each person by slug, or keep the ID of 1 person")
    sp.add_argument("--slug", help="the person whose ID to keep (with --id)")
    sp.add_argument("--id", help="the Entra object ID of the person (a GUID)")

    q = group("queue", "the item queue")
    sp = leaf(q, "set", cmd_queue_set, "replace the queue")
    sp.add_argument("items", nargs="*", metavar="ITEM")
    leaf(q, "list", cmd_queue_list, "print the queue in order")

    rv = group("review", "the PRs that wait for code-quality or for the verifier, and the verdict on session 2 of "
               "each role (conventions-26)")
    sp = leaf(rv, "open", cmd_review_open, "PR --pr waits for --role, with --session; exit 3 and no change when "
              "another session has the PR")
    sp.add_argument("--pr", required=True)
    sp.add_argument("--role", required=True, help=" or ".join(REVIEW_WAIT_ROLES))
    sp.add_argument("--session", required=True, help="the store name of the session that gets the TASK")
    sp = leaf(rv, "close", cmd_review_close, "delete the row of --pr and --role, or each row of --pr; with --session "
              "only a row of that session; print the count")
    sp.add_argument("--pr", required=True)
    sp.add_argument("--role", help=" or ".join(REVIEW_WAIT_ROLES))
    sp.add_argument("--session", help="delete only a row that names this session")
    sp = leaf(rv, "status", cmd_review_status, "for each role: the count of the PRs that wait, the limit "
              "(health.review_wait_limit of the floor configuration, default 3) and start, stop or keep for session 2")
    sp.add_argument("--config", help=f"the floor configuration (default: <main folder>/{FLOOR_CONFIG})")
    sp.add_argument("--json", action="store_true")

    v = group("kv", "key-value pairs")
    sp = leaf(v, "set", cmd_kv_set, "set a key; a team session cannot set a floor.viewer. key; "
                "only the orchestrator sets a lifecycle.standing. key; "
                "a line.label value must be in the label form [a-z0-9][a-z0-9-]{0,31}")
    sp.add_argument("key")
    sp.add_argument("value")
    sp = leaf(v, "get", cmd_kv_get, "print a value; exit 1 when the key is not there")
    sp.add_argument("key")
    sp = leaf(v, "list", cmd_kv_list, "print key and value (tab between) for each key with a prefix")
    sp.add_argument("--prefix", required=True)

    b = group("backup", "the backup check of the orchestrator (PLAN-STORY-1012)")
    sp = leaf(b, "check", cmd_backup_check, "read the describe --json output of Plan and the key backup.check; print "
              "none, auto-off or step; a step only when data waited 30 minutes with no good push")
    sp.add_argument("--describe", required=True, help="the file of sofa-plan describe --json; - reads stdin")

    sp = leaf(top, "open-work", cmd_open_work, "print the open work of 1 session from the role of its sessions row "
              "(items; hitl cards, digest and follow-up; requests; monitoring watches); read only, exit 1 for no session")
    sp.add_argument("--name", required=True)
    sp.add_argument("--json", action="store_true")
    sp.set_defaults(read_only=True)

    sp = leaf(top, "metrics", cmd_metrics, "print the metrics of one story")
    sp.add_argument("--story", required=True)
    sp.add_argument("--sides", action="store_true",
                    help="also the time, the findings, the tokens and the cost of each build side of the story")
    sp.add_argument("--config", help=f"with --sides: the floor configuration (default: <main folder>/{FLOOR_CONFIG})")
    sp.add_argument("--json", action="store_true")

    sp = leaf(top, "walk", cmd_walk, "read the steps of 1 story, feature or work order (PLAN-STORY-1096); writes nothing")
    sp.set_defaults(read_only=True)
    sp.add_argument("--id", action="append", required=True, help="a story or feature ID, or a work order ID")
    sp.add_argument("--summary", action="store_true", help="1 row for each --id: the rows of the feature table")
    sp.add_argument("--messages", action="store_true", help="also the message headers of each step (a text match)")
    sp.add_argument("--config", help=f"the floor configuration of the prices (default: <main folder>/{FLOOR_CONFIG})")
    sp.add_argument("--json", action="store_true")

    sp = leaf(top, "report", cmd_report, "print the dashboard tables")
    sp.add_argument("--json", action="store_true")

    sn = group("snapshot", "the scrubbed snapshot of this line")
    sp = leaf(sn, "take", cmd_snapshot_take, "write 1 scrubbed snapshot of this line as JSON")
    sp.add_argument("--config", help=f"the floor configuration (default: <main folder>/{FLOOR_CONFIG})")
    sp.add_argument("--out", help="write the snapshot to this file, not to stdout")
    sp.add_argument("--period", help="the period that the operator selects (STORY-453): day:DATE, week:DATE (the 7 days "
                                     "to DATE), release:last|PR, or dates:FROM..TO (both in)")
    sp.set_defaults(lock_tries=1, locked="the store is locked by another writer; no snapshot written")
    sp = leaf(sn, "fix-logins", cmd_snapshot_fix_logins, "change human:<slug> to human:<github> of each person in the "
              "login columns, after 1 copy of the store; prints counts only (PLAN-STORY-922; only the operator runs it)")
    sp.add_argument("--dry-run", action="store_true", help="print the counts with 'would change' and write nothing")
    sp.set_defaults(lock_tries=1, locked="snapshot fix-logins: the store is locked by another writer; no change")

    ls = group("lease", "the merge lease of the merger (ADR-0038); the holder is the first claude process above the call")
    sp = leaf(ls, "take", cmd_lease_take, "take the merge lease when it is free, expired, of a gone process, or "
              "already of this process; exit 3 when another live process holds it")
    sp.add_argument("--station", required=True, help="the session name, for a report only")
    sp.add_argument("--ttl", default="60m", help="time of the merge lease: <n>s, <n>m or <n>h (default 60m)")
    sp = leaf(ls, "renew", cmd_lease_renew, "set the expiry again; the holder only (exit 3 else)")
    sp.add_argument("--ttl", default="60m")
    leaf(ls, "check", cmd_lease_check, "exit 0 only when this process holds a live merge lease of its own generation")
    leaf(ls, "release", cmd_lease_release, "end the merge lease now; the holder and its holders row stay")
    sp = leaf(ls, "show", cmd_lease_show, "print the merge lease and each process that took it (a read command)")
    sp.add_argument("--json", action="store_true")

    pp = group("prep", "the next PR in merge order, which its author prepares while the PR ahead merges "
               "(building-blocks-43)")
    sp = leaf(pp, "name", cmd_prep_name, "write the record of the next PR; only the holder of the live merge lease "
              "(exit 3 else); prints named, updated (only the main commit changed) or unchanged, and was <n> <m> "
              "<head> for a record that it replaced")
    sp.add_argument("--pr", required=True, help="the next PR")
    sp.add_argument("--ahead", required=True, help="the PR that merges now")
    sp.add_argument("--ahead-head", required=True, help="the head commit of the PR ahead, 40 hex characters")
    sp.add_argument("--main", required=True, help="the main commit that the merger fetched, 40 hex characters")
    leaf(pp, "clear", cmd_prep_clear, "delete the record; only the holder of the live merge lease (exit 3 else)")
    sp = leaf(pp, "show", cmd_prep_show, "print the record; none and exit 1 when the merge lease is not live or has "
              "another generation (a read command)")
    sp.add_argument("--json", action="store_true")
    sp = leaf(pp, "check", cmd_prep_check, "exit 0 and ok only when the record names --pr with --ahead-head; exit 3 "
              "else")
    sp.add_argument("--pr", required=True)
    sp.add_argument("--ahead-head", required=True)
    sp = leaf(pp, "life", cmd_prep_life, "the rule of a live prep: exit 0 and live merged or live open, exit 1 and "
              "dead: <cause>; --state, --merged and --head are the REST values of the PR ahead (a read command)")
    sp.add_argument("--pr", required=True, help="the prepared PR")
    sp.add_argument("--ahead-head", required=True, help="the head of the PR ahead that the prep merged")
    sp.add_argument("--state", required=True, help="open or closed: .state of the PR ahead")
    sp.add_argument("--merged", required=True, help="true or false: .merged of the PR ahead")
    sp.add_argument("--head", required=True, help="the head of the PR ahead now: .head.sha")

    gt = group("gate", "the gate results of the merger (ADR-0038)")
    for name, func, text in (
            ("start", cmd_gate_start, "write a started row; needs the merge lease (exit 3 else)"),
            ("end", cmd_gate_end, "end a started row of this holder with its result; exit 3 for another holder"),
            ("get", cmd_gate_get, "print pass, fail, uncertain, running, unfinished or none; exit 0 only for pass")):
        sp = leaf(gt, name, func, text)
        sp.add_argument("--pr", required=True)
        sp.add_argument("--head", required=True, help="the head commit, 40 hex characters")
        sp.add_argument("--gate", required=True)
        sp.add_argument("--inputs", required=True, help="a JSON object of the other inputs (V, B_c, hash of F)")
        sp.add_argument("--script-version", required=True, help="the sofa version and the SHA-256 of the gate script")
        if name == "end":
            sp.add_argument("--result", required=True, choices=GATE_RESULTS)
            sp.add_argument("--detail", default="", help="1 line, at most 300 characters, with no secret")
        if name == "get":
            sp.add_argument("--json", action="store_true")

    mg = group("merge", "the append-only merge events of the merger (PLAN-STORY-972): telemetry only")
    sp = leaf(mg, "scan", cmd_merge_scan, "write the merge events of the session logs of a station (and of its "
              "check helpers) from the last offset; --backfill reads each log from the start")
    sp.add_argument("--name", help="the station (usage_logs.name); with --backfill and no --name: each station")
    sp.add_argument("--backfill", action="store_true")
    sp = leaf(mg, "events", cmd_merge_events, "print the merge events that match each filter, in time order")
    for flag in ("--pr", "--head", "--base", "--session", "--sofa-version", "--kind", "--since", "--until"):
        sp.add_argument(flag)
    sp.add_argument("--json", action="store_true")
    sp = leaf(mg, "report", cmd_merge_report, "print the timing split of each merged PR of the window and the counts "
              "(reads GitHub REST, and records github:merged and incident rows in merge_events of the store; "
              "a repeat writes no duplicate (INSERT OR IGNORE); it changes no merge, gate or lease)")
    sp.add_argument("--since")
    sp.add_argument("--until")
    sp.add_argument("--json", action="store_true")
    sp = leaf(mg, "compare", cmd_merge_compare, "compare the medians of 2 windows by file class, with the sample "
              "counts and the confounders (reads GitHub REST, and records github:merged and incident rows in "
              "merge_events of the store; a repeat writes no duplicate (INSERT OR IGNORE); it changes no merge, "
              "gate or lease)")
    sp.add_argument("--before", required=True, help="T1..T2")
    sp.add_argument("--after", required=True, help="T3..T4")
    sp.add_argument("--json", action="store_true")

    att = group("attempt", "the attempt of a station (PLAN-STORY-1000, ADR-0048); the holder is the first claude process "
               "above the call")
    sp = leaf(att, "open", cmd_attempt_open, "open the attempt of a station for this process; the holder writes nothing; "
              "a gone or older holder gets superseded; exit 3 when a newer live process holds it or no claude process "
              "is above the call")
    sp.add_argument("--station", required=True)
    sp = leaf(att, "show", cmd_attempt_show, "print the gate, the open attempt of a station, and whether this process "
              "is its holder (a read command)")
    sp.add_argument("--station", required=True)
    sp.add_argument("--json", action="store_true")
    pw = group("pilot", "the watchdog pilot of a fresh start and its start mark (PLAN-STORY-1154)")
    sp = leaf(pw, "settings", cmd_pilot_settings, "print the settings JSON of a fresh start, with the 5 watchdog values "
              "when kv pilot.watchdog names the station, else as it came (a read command; exit 2 when the JSON is not "
              "an object)")
    sp.add_argument("--station", required=True)
    sp.add_argument("--settings", required=True, help="the settings JSON of the start")
    sp.set_defaults(read_only=True)
    sp = leaf(pw, "mark", cmd_pilot_mark, "record that a job started with the 5 watchdog values; prints no mark when "
              "the JSON does not hold them; exit 2 for a bad job ID or a job with the mark of another station")
    sp.add_argument("--station", required=True)
    sp.add_argument("--job", required=True, help="the 8 characters of the job ID")
    sp.add_argument("--settings", required=True, help="the settings JSON that the session got")
    sp = leaf(i, "round", cmd_item_round, "print the round of a work order: 1, plus each reopen (a read command; exit "
              "2 when the work order has no row)")
    sp.add_argument("--id", required=True)
    gated = " Gated: exit 3 when the gate of the station is on and this process is not the holder of its open attempt."
    cp = group("checkpoint", "the append-only checkpoints of a work order (PLAN-STORY-1000)")
    sp = leaf(cp, "write", cmd_checkpoint_write, "add 1 checkpoint row; IDs and closed words only." + gated)
    sp.add_argument("--work-order", dest="work_order", required=True)
    sp.add_argument("--session", required=True, help="your name (the station)")
    sp.add_argument("--step", required=True, help="1 to 40 characters of [a-z0-9-]")
    sp.add_argument("--result", help="ok, fail or none")
    sp.add_argument("--evidence", action="append", help="<kind>:<id>, at most 5")
    sp.add_argument("--next-step", dest="next_step")
    sp.add_argument("--child-work", dest="child_work", action="append", help="<kind>:<id>, at most 10")
    sp.add_argument("--recovery-count", dest="recovery_count", type=int, default=0)
    sp = leaf(cp, "show", cmd_checkpoint_show, "print the current checkpoint of a work order, or each with --all")
    sp.add_argument("--work-order", dest="work_order", required=True)
    sp.add_argument("--all", action="store_true")
    sp.add_argument("--json", action="store_true")
    ef = group("effect", "1 row for each external action of a work order (PLAN-STORY-1000, ADR-0048)")
    sp = leaf(ef, "begin", cmd_effect_begin, "open the effect before its action: prints begin (act), done (do not "
              "act), or check with exit 4 (run the read-only check of the kind first)." + gated)
    sp.add_argument("--request", required=True, help="the op: <work order>.r<round>.<kind>.<anchor>")
    sp.add_argument("--work-order", dest="work_order", required=True)
    sp.add_argument("--session", required=True)
    sp.add_argument("--kind", required=True, help=", ".join(EFFECT_KINDS))
    sp.add_argument("--target", required=True, help="<kind>:<id>")
    sp = leaf(ef, "end", cmd_effect_end, "record the outcome of an effect: done, not-done or uncertain; exit 2 for a "
              "change that the rules refuse." + gated)
    sp.add_argument("--request", required=True)
    sp.add_argument("--session", required=True)
    sp.add_argument("--outcome", required=True)
    sp.add_argument("--evidence", action="append", help="<kind>:<id>, at most 5")
    sp = leaf(ef, "open", cmd_effect_open, "print each effect with no outcome or with uncertain (a read command)")
    sp.add_argument("--session")
    sp.add_argument("--json", action="store_true")

    sp = leaf(top, "prune", cmd_prune, "remove heartbeats, messages and request keys older than N days, gate results older "
              "than the longer of 14 and N days, and the checkpoints, the ended effects and the closed attempts of closed work orders "
              "older than N days")
    sp.add_argument("--days", required=True, type=int)
    return p


LOCK_TRIES = 25


def run_with_retry(a):
    """Open the database and run the command. Try again when the database is locked.

    The busy timeout covers most waits. It does not cover the moment the file is
    created: until WAL is on, SQLite can return "locked" at once to avoid a
    deadlock between two connections in rollback mode. Each command commits only
    at its end, so a new try does not write a row twice.
    """
    if getattr(a, "read_only", False):
        run_read_only(a)
        return
    path = a.db_path = db_path(a.db)
    # A leaf may set lock_tries and locked (the output line of its stop): `snapshot take` and
    # the 4 leaves remove and rename of items and sessions make 1 try, so they stop at the first "database is locked"
    # error, after the busy timeout of open_db.
    tries = getattr(a, "lock_tries", LOCK_TRIES)
    for n in range(tries):
        try:
            con = open_db(path)
            try:
                a.func(con, a)
                return
            finally:
                con.close()
        except sqlite3.OperationalError as e:
            locked = "locked" in str(e) or "busy" in str(e)
            if not locked:
                raise
            if n == tries - 1:
                if getattr(a, "locked", None):
                    raise UsageError(a.locked) from None
                raise
            time.sleep(random.uniform(0.02, 0.1 * (n + 1)))


def main(argv=None):
    """Run one command. Return the exit code."""
    a = build_parser().parse_args(argv)
    if a.at is None:
        now = datetime.now(timezone.utc)
        a.at = now.strftime("%Y-%m-%dT%H:%M:%SZ")
        # The merge events keep the milliseconds, so 2 store events of 1 second get 2 keys (PLAN-STORY-972).
        a.event_at = now.strftime("%Y-%m-%dT%H:%M:%S.") + f"{now.microsecond // 1000:03d}Z"
    try:
        run_with_retry(a)
    except UsageError as e:
        if not isinstance(e, Quiet):
            print(f"sofa-state: {e}", file=sys.stderr)
        return e.code
    except subprocess.CalledProcessError:
        print("sofa-state: not in a git repository; give --db or set SOFA_STATE_DB", file=sys.stderr)
        return 1
    except (sqlite3.Error, OSError) as e:
        print(f"sofa-state: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
