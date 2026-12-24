# Reference: Plan commands

The Plan skills use the Python command line that ships with Plan.
The Beads store is the write backend.
Product PRD files are read-only input.

## User-facing text

This rule covers all Plan questions, replies, reports, item views, saved prose, and published GitHub issue and board text.

Use `AskUserQuestion` for every question or confirmation to the user, including missing inputs.
Keep each skill's rules for when to ask and when to use supplied values or defaults.

Only Milestones, Features, and Stories appear with IDs.
Each mention includes both its exact returned ID and its English title.
Unsaved proposals have titles but no invented IDs.

Describe all PRD concepts and other Plan types in plain English: the relevant behavior, need, or constraint.
Their IDs, aliases, and source paths stay out of visible text, source links, and quoted output so the explanation makes sense without a lookup.
External links keep their destinations; their visible labels follow this rule.
Code examples with commands or other literal content keep their text and arguments.
A standalone source reference in inline code follows the display rule.
Explain the code's purpose in nearby prose; do not use code blocks for reference lists.
A missing source that Plan data or the PRD names (a trace, a link, a path with a PRD prefix) is a reported gap, not an invented description: publication stops and the error names the record and the reference.
An ID or a path that no Plan record, PRD page or alias holds (a made-up example) stays as written.

Stored references, command arguments, and internal helper handoffs keep the actual source IDs, canonical paths, relationships, and code-written hashes.
Resolve aliases to the source identity, such as `CAPABILITY-10`, rather than shortening IDs or changing stored references.
Full helper records and CLI JSON are internal evidence; present their meaning under this rule.
Reports retain each refusal's cause and each warning.
Operational values, such as actors, claim tokens, and publication fingerprints, retain their exact form.

## Invocation and workspace

Every command runs from the target repository.
The command prefix is:

```text
uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/plan.py --workspace PROFILE
```

`PROFILE` is an explicit workspace profile file path configured by setup, such as `.claude/plan/local.json`; it is not a discovered store name.
`DIR` is an existing initialized Beads directory, usually the selected workspace's `.beads` directory.
`ROOT` is the source repository root, which holds `docs/product/prd/`.
Setup checks the selected store rather than initializing another one.
`PLAN_WORKSPACE` can supply the profile when `--workspace` is absent.
An explicit profile takes priority.
A skill keeps the same profile for its whole run.
A missing or unclear profile is a setup decision, not a reason to choose an unrelated store.

The command's `--help` is the source for exact arguments.
Output is structured JSON; `--json` makes that output compact.
`--actor ACTOR` or `PLAN_ACTOR` identifies the executing actor.
State and claim changes require an explicit actor.
Shell examples for the user have a `$ ` prefix; the prefix is not part of the executed command.

A workspace is local to one machine.
With the automatic push on, the result of a content write has a `backup` block: `pushed: true`, or `pushed: false` with `error`.
A failed push does not change the exit code of the write.
A write and its automatic push hold the store lock for at most the lock budget, `PLAN_LOCK_TIMEOUT` minus 20 seconds (220 by default).
The push at the end of a `github apply` round holds a new lock of its own, after the apply frees its lock (see below).
The push gets the time that is left, at most `PLAN_BACKUP_TIMEOUT`; with less than 10 seconds left, it is skipped and the data stays pending.
The `backup` block of a failed or skipped push also has `pending` and `last_push_at`.
The error text of a push has no credentials, no token and no absolute path.
A command that cannot get the store lock in `PLAN_LOCK_TIMEOUT` seconds (240 by default) stops with `workspace is busy; no operation started.
No roadmap item changed.`, then 1 sentence that names the holder (the command, and its actor when the command gave `--actor`; a queue of commands; a stopped command; or no record), a retry time (`Try again after HH:MM:SSZ (in N s)`), and the hint: run `lsof` on the file `plan.lock` in the Beads directory to find the process.
The 1 exception is a store hold of `github apply` after GitHub writes of the same call (see "Late busy" in "Pace, parts and errors").
The text has no pid and no path.
The holder record is `plan-lock/holder.json` in the Beads directory, and it exists only while a command holds the lock.
Git ignores the folder `plan-lock/` by its own `.gitignore`.
Each call for the store lock appends 1 line to `plan-lock/waits.jsonl` in the Beads directory: the time it came, the time it got the lock, the time it let go, the command, the actor, and the holders it saw.
`lock waits` reads the file.
In the server form, `list`, `show`, `history`, `ready` and `check` read with no store lock when the server answers.
When such a read sees a write in the middle, it tries again for `PLAN_READ_RETRY` seconds (0 to 60, default 5), and then waits for the store lock.
`PLAN_READ_RETRY=0` makes each read wait for the store lock.
A value that is not a number, or is out of range, gives 5. [One factory on one machine](single-factory.md) gives the rules for sessions, claims, backup, restore, and the migration from shared mode.

## Commands

The following table gives the command forms after the prefix:

| Command | Purpose | Result used by skills |
| --- | --- | --- |
| `setup --beads-dir DIR --source-root ROOT` | Configure the selected profile file | Configured source and Beads paths |
| `restore --beads-dir DIR --source-root ROOT [--timeout SECONDS]` | Make the store of a new machine from the backup on the Git remote, and write a new profile. It reads `refs/dolt/data` before it makes a store, and it stops with no store when it cannot read a backup. `--timeout` is the limit of each `bd` and `git` child (default 1800) | `restored: true`, `workspace_id`, `backup` with `url`, `data_commit` and `pushed_at` (the time of the last push that changed the backup), `newest_event`, `records`, `check_errors`, and `next` |
| `unshare` | Convert a profile and a store from the removed shared mode to local, one time | `unshared: true` and the list `changed`; a second run gives an empty list |
| `backup` or `backup --remote NAME` `[--timeout SECONDS]` | Commit pending Dolt changes and push the Plan data one time to `refs/dolt/data` of the backup remote of the profile, or of `NAME`. `--timeout` is the limit of this push, from 1 to 3600 seconds; no lock budget. The default in the server form is 2 times the longest of the last 5 good pushes, from `PLAN_BACKUP_TIMEOUT` to `PLAN_BACKUP_MAX_TIMEOUT`; in the embedded form it is `PLAN_BACKUP_TIMEOUT`. A manual push does not add to `missed`. A good manual push resets `missed` and the growth of the automatic limit. In the server form, the integrity check gets 80 % of the limit of the push. A failed manual push resets that growth too | `backed_up: true`, the remote address (with no user and password), and the pushed commit in `data_commit` |
| `backup pushes [--hours N]` | Read the push log `plan-lock/pushes.jsonl` of the Beads directory for the last `N` hours (1 to 720, default 24). It takes no lock and writes nothing. Each push try writes 1 line: the end time, the kind (`write`, `round`, `part`, `manual`), the form, the time it took, its limit, the outcome (`pushed`, `time-limit`, `check-limit` when the integrity check reached its limit, `failed`), the size of the store data folder, and `pending` after the try. The push of the `github apply` call that completes a publication has the kind `round` in both forms. A failure before the upload (the remote, the commit) is a try and writes a line. A line has no path, no remote and no error text. A skip writes no line | `tries`, `pushed`, `time_limit`, `check_limit`, `failed`, `took_max`, `took_p50`, `limit_max`, `store_bytes_last`, `gap_max` (the longest time between 2 good pushes in the window, in seconds), and `bad_lines` |
| `compact --actor agent:PREFIX-operator --confirm-replace-backup [--remote NAME] [--timeout SECONDS]` | Make the local store smaller and replace `refs/dolt/data` with 1 forced Beads push. Only the operator runs it. See [Compact](#compact) | `r1`, `n`, the sizes and the `dolt fsck` times before and after, the push times, `lock_seconds`, and `check` |
| `backup --remote NAME --auto on` or `backup --auto off` | Save the backup remote and the automatic push after each content write in the profile; no push | `configured: true` and the block `backup` |
| `describe` | Read selected store identity and supported operations. A backup push that gets near its largest limit gives a warning on stderr | `workspace_id`, paths, `import_state`, the list `operations`, `backup` with `remote`, `auto`, `pending`, `last_push_at`, `last_error`, `missed` (automatic pushes in a row that sent no data), and `integrity` (`bytes`, `last_seconds`, `median_seconds`, `limit_seconds`, `slow_checks`, `growth_seconds_per_day`, `days_left`; `null` in the embedded form), and `store` with `form`, `marker` (true when `.beads/dolt/plan-store.json` is there) and, for a server store, `server` (`state`, `started_now`, `port`, `bind`) |
| `server status` | Show the server of a server store; take no lock, read no store, start nothing | `state` (`running` or `stopped`), `pid`, `port`, `bind` (or `unknown` with `bind_error` when `lsof` is missing), `dolt_version`, `socket`, `auth` (`password`, `unchecked`, or `unknown`) |
| `lock waits [--hours N]` | Show the waits for the store lock in the last N hours (default 24); take no lock, read no store, start nothing | `calls`, `busy`, `round_push_skips`, `wait`, `passes`, `busy_after_pass`, `starvation`, `actors`, `worst` |
| `server stop` | Stop the server under the store lock; first wait for a backup push that runs, at most `PLAN_BACKUP_MAX_TIMEOUT` (default 180); when the push does not end in time, stop with `a backup push runs; the store server was not stopped; try again`, and stop nothing | `stopped` and `state` |
| `server move [--timeout SECONDS]` | Move an embedded store to the server form, 1 time, with the team stopped; `--timeout` is the limit of each `bd` child (default 1800). The server form goes in the marker `.beads/dolt/plan-store.json`, a file that git ignores; the tracked `.beads/metadata.json` does not change | `moved: true`, `records`, `head_before`, `server`, and `backup` with `pushed` |
| `prd` | Read PRD summary rows | IDs, paths, types, titles, descriptions, and hashes |
| `prd ID` | Read one full PRD page | Requirement fields, body, relationships, and hash |
| `new TYPE --title TEXT` | Create an item. A `security-finding` takes no `--title`: Plan writes its title (see `roadmap-model.md`) | Assigned ID in `record.id` |
| `list` or `list --type TYPE` | List Plan items | Candidate IDs and existing children; `--milestone ID` filters the phase. In the server form, the command reads with no store lock when the server answers, and it tries again for `PLAN_READ_RETRY` seconds before it waits for the store lock |
| `list --no-lock` | List Plan items, and never take the store lock | The records of `list`. Where `list` takes the store lock, the command stops with `no read without the store lock: CASE` and exit 1: the embedded form, no server that answers, no server record or no password login in it, no password file that can be read, a store move, a `compact` run that is not complete, a leftover of `unshare`, `PLAN_READ_RETRY=0`, or the end of the retry time. It starts no server, and it writes no holder record and no line of `plan-lock/waits.jsonl`. Only `list` has the option |
| `show ID` or `show TYPE NUMBER` | Read an item | Stored fields, links, criteria, and body. In the server form, the command reads with no store lock when the server answers, and it tries again for `PLAN_READ_RETRY` seconds before it waits for the store lock |
| `link ID REL TARGET` | Add a supported relationship | Stored relationship |
| `unlink ID REL TARGET` | Remove a supported relationship | Remaining relationships |
| `accept-drift ID TARGET --actor ACTOR [--approved-by REF]` | Accept a reviewed change of 1 traced PRD page | The new hash in the trace; the history event keeps the approval and both hashes |
| `set ID FIELD VALUE` | Change a supported non-work-state field | Stored value; `lifecycle` maps to page `status` |
| `set ID closed_at TIME --approved-by EVIDENCE` | Close a Bug or a SecurityFinding. `TIME` has the form `YYYY-MM-DDTHH:MM:SSZ`, and is not before `found_at`. `EVIDENCE` has the form of `status --approved-by` | Stored `closed_at` and `closed_by`, in 1 write |
| `body ID --file PATH` | Store agreed body text | Stored body |
| `check` | Check the Plan model and source links | Errors, warnings, and completion result. In the server form, the command reads with no store lock when the server answers, and it tries again for `PLAN_READ_RETRY` seconds before it waits for the store lock |
| `ready` | List available work | Eligible items with no live claim; `--type TYPE` and `--milestone ID` filter the result. In the server form, the command reads with no store lock when the server answers, and it tries again for `PLAN_READ_RETRY` seconds before it waits for the store lock |
| `assign TYPE NUMBER OWNER` | Set responsibility | Stored owner |
| `status TYPE NUMBER STATE --actor ACTOR` | Request a work state | Actual state after blocker rules. With no STATE and a profile with a `backup` block, the result also has the `backup` block of `describe`, and a backup push that gets near its largest limit gives a warning on stderr |
| `claim TYPE NUMBER --actor ACTOR [--claim-token-file PATH]` | Take work with a lease | Claim and actual state. With `--claim-token-file`, Plan writes the token to a new 0600 file at PATH, and the output holds no token |
| `heartbeat TYPE NUMBER --actor ACTOR (--claim-token TOKEN \| --claim-token-file PATH)` | Renew the holder's lease | Updated claim |
| `release TYPE NUMBER --actor ACTOR (--claim-token TOKEN \| --claim-token-file PATH)` | Return held work | Cleared claim; claimed or in-progress work becomes ready or blocked, while other work states stay unchanged |
| `expire TYPE NUMBER --actor ACTOR` | End an expired claim | Cleared claim; live claims are refused |
| `history ID` | Read saved operation events | Actors, times, requests, and changes. In the server form, the command reads with no store lock when the server answers, and it tries again for `PLAN_READ_RETRY` seconds before it waits for the store lock |
| `PLAN_READ_RETRY=SECONDS` (environment) | Set the retry time of a read with no store lock in the server form (`list`, `show`, `history`, `ready`, `check`, `jira preview`, `jira candidates`, `jira find`) | 0 to 60, default 5. `0` makes each read wait for the store lock. A value that is not a number, or is out of range, gives 5 |
| `recover` | Complete each recorded incomplete write of a stopped command | The repaired IDs in `recovered`; not a fresh import |
| `migrate` | Preview a copy from a Product roadmap | Proposed items and source mapping |
| `migrate --apply` | Apply the previewed copy | Stable mapping to Beads IDs |
| `github configure --repo OWNER/REPO --owner OWNER --number NUMBER --writer LOGIN --actor ACTOR` | Check and save an existing Project and its publisher | Verified board settings; imported bindings stay intact |
| `github preview --item ID` | Compare 1 item with the value that was published last, with no board read | `outcome` (`published`, `board-change`, `needs-target`, `needs-full`, `full-active`), the keys to write in `written`, and the keys with a board change in `board_changes` |
| `github preview` | Compare a fixed Plan view with its GitHub Project | Fingerprint, source revision, intended changes, and warnings. In the server form, the command reads the store with no store lock when the server answers, and it tries again for `PLAN_READ_RETRY` seconds before it waits for the store lock |
| `github apply --item ID --writer LOGIN --actor ACTOR [--overwrite KEY]...` | Publish 1 item: read its issue and card, compare each key, write, read back, and save its binding. `--overwrite KEY` writes the Plan value over a board change of that key. `--item` with `--fingerprint`, `--part` or `--max-writes` exits 2 | `item`, `number`, `outcome`, `writes`, `written`, `board_changes`, and `targets`, `reason` or `next_at`. The outcome `gone` (no GitHub call) is for a record that is not in the store, and it makes the queue stale. An error that is about this item only gives the error key `item` (PLAN-STORY-1022) |
| `github due [--json] [--rebuild]` | List the items whose wanted value changed since their last apply, and the marked items, parents first. It reads only the files of `<beads>/plan-github/` and takes no store lock. `--rebuild` writes `wanted.json` again in 1 store hold | `full` (`first`, `render` or null), `stale`, and `due` rows with `id`, `plan_hash` and `reason` (`changed`, `new` or `mark`); a `mark` row also has `since`. `--rebuild` also gives `dropped_marks`: the marks of IDs that are not in the store, which it removes (PLAN-STORY-1022) |
| `github sweep [--json]` | Read the full board and compare each item with the `keys` of `wanted.json`. Mark each item that differs (reason `sweep`) or has no issue, card or milestone (reason `missing`); a mark that is there keeps its `since`. It takes no store lock and makes no GitHub write. It reads no board when the queue gives `full` or `stale`, when a full apply is `active`, or when fewer than 1000 GraphQL points are left (PLAN-STORY-989) | `sweep`: `full`, `stale`, `active`, `budget` (with `remaining` and `reset_at`) or `swept` (with `items`, `marked`, `missing`, `changed`, `orphans`, `errors`, `points` and `seconds`) |
| `github mark ID... --reason TEXT` | Mark items as due for the next item apply. Each ID must name a publishable item of `wanted.json` (any case); an unknown ID stops the command, and it marks nothing. No store lock | `marked`, `since` |
| `github apply --fingerprint HASH --writer LOGIN --actor ACTOR [--part [--max-writes N]]` | Publish the accepted preview as the configured writer, all at once or in parts. The board read and each GitHub call run with no store lock: only `plan-github.lock` stays held for the full call | Verified bindings and publication result (`complete`), a partial result with `next_at`, or a refusal with its cause |
| `jira credentials [--credentials PATH]` | Check the credential file. No network call | `ok: true` and `site`, or an error with what to correct |
| `jira discover --site URL --project KEY [--credentials PATH]` | Read the Jira project. Change nothing | `project`, `issue_types` (name, ID, level, subtask, `required`), `statuses`, `releases`, `proposal` (a full mapping with a `reason` for each kind), and `milestone_options` (each target that a Milestone can have) |
| `jira check [--mapping PATH] [--credentials PATH]` | Compare the mapping file with a new discovery | `problems` (rows with `level`, `kind` and `text`) and `ok` |
| `jira preview [--mapping PATH]` | Compare each projected record with the value published last. No Jira call | `fingerprint`, `creates`, `updates`, `unchanged`, `skipped`, `held` and `items` |
| `jira preview --item ID` | The same compare for 1 item | `outcome` (`create`, `update`, `same`, `skipped`, `needs-target`, or the reason of a hold) and `keys` |
| `jira candidates` | Propose the trial items. No Jira call | `parent` and `child` (ID, title, state, closed), or `child: null` |
| `jira apply --item ID --actor ACTOR [--overwrite KEY]...` | Publish 1 item: find or create its issue, compare each key, write, and save its binding | `item`, `key`, `url`, `outcome`, `written`, `board_changes` and `warnings` |
| `jira apply --fingerprint HASH --actor ACTOR [--part [--max-writes N]]` | Publish each due item: releases first, then parents before children | `published`, `complete`, `fingerprint`, `items_left`, `items`, `held`, `stopped` and `next_at` |
| `jira find ID` | Look for the Jira issue of 1 item. Change nothing | `found`: keys with `property: true` or `false` |

The creation options are `--description TEXT`, `--body-file PATH`, `--parent ID`, `--milestone ID`, repeatable `--trace PRD_REF`, `--item ID`, `--target-date DATE`, `--spec PATH`, and `--size SIZE`.
Repeatable `--set FIELD=YAML` sets accepted fields, and `--link FIELD=TARGET` adds accepted relationships.
Each option is used only for a type that accepts it.
Parent, Milestone, and Criterion item references use IDs returned by Plan, not Product roadmap paths.
`Criterion` and `AcceptanceCriterion` both name the criterion type.
New execution Run records are outside planning; migration preserves existing Run evidence.

`status` accepts `--approved-by REF` for a transition that requires approval.
`claim` and `heartbeat` accept `--lease 30m` to request a lease.
A claim returns a `claim_token`.
That exact token is required for heartbeat, release, and changes to held work through `status`, `set`, `body`, `link`, `unlink`, and `accept-drift`.
A stale token is refused.
Each of these commands also accepts `--claim-token-file PATH` in place of `--claim-token`; give only 1 of the 2, or the command exits 2.
The file must be a regular 0600 file of the same user, not a symbolic link, and hold only the token.
With the file option the output holds no token, also for `show`, `list` and `ready` (PLAN-STORY-1026).
Plan takes no abbreviation of a long option: write each option name in full (PLAN-STORY-1027).
`in-progress` and `in-review` map to stored `in_progress` and `in_review`.

A requirement drift is a trace whose PRD page changed after Plan stored the trace.
`check` gives a drift warning for it.
Review the change, then run `accept-drift ID TARGET`: it stores the hash of now, and the history keeps the actor, the approval and both hashes.
A `human:` actor needs no approval.
An `agent:` actor needs `--approved-by` with a hitl card link or a D-id.
Plan checks the form of the approval, not who made it.
The next change of the page gives a new drift.
`link` refuses a page that the item already traces with another hash, and its message names `accept-drift`.
To move a trace to a new page, unlink it, then link it.
Limit: an agent can still clear a drift in 2 calls, `unlink` and then `link`, with no approval.
Plan does not stop this path.
Its history has 2 events and no hashes, so a review can see it.
Use `accept-drift`, because it keeps the approval and both hashes (D-9293, D-9300).
`check` gives no drift warning for an item whose state is `cancelled`.
An item that leaves `cancelled` shows its drift again.
A missing page is an error in each state.
`check` compares the resolved milestone records, so a bare ID and a `/milestones/` path of the same milestone are 1 milestone.

Existing-record mutations accept `--expected-revision NUMBER` to refuse a stale item view.
Creation and existing-record mutations accept `--request-id TEXT` to identify one exact operation.
Creation has no expected revision because the record does not exist yet.
A retry with the same request ID and unchanged payload returns the original `operation` and `operation.result`, plus the current `record` view.
`operation.result` holds the revision, state, owner, and claim token at that operation; the current record can have changed.
The claim token is in `operation` only for the holder of the current claim of the record, and never when the call gives `--claim-token-file`.
Each other caller gets `operation` with no `claim_token`.
This is not a full historical record snapshot.
Reusing the ID for another operation is refused.
Actor, workspace, payload, and any claim token stay part of the same work attempt.

Before you continue work from a replay, compare `operation.result.revision` with `record.revision`.
If they differ, get a fresh view and the current claim needed for that work.
An earlier claim token does not prove current ownership.

`migrate --source PATH` selects a source roadmap when the default is not intended.
Preview is the default.
A Git source is read from a committed snapshot, with `HEAD` as the default, rather than concurrent uncommitted edits.
An explicit non-Git source folder is read as files.
Apply copies the roadmap into Beads with a stable source mapping; it leaves the Product roadmap files unchanged.
A repeated apply of the same snapshot uses that mapping rather than creating duplicate items.
`--revision COMMIT` selects a fixed Git snapshot, and `--fingerprint HASH` on apply refuses a source different from the accepted preview.
Apply needs a target that is empty or holds an incomplete import of that same snapshot.
Migration is not an ongoing source sync.

Preview returns a `mappings` row for each record with `source_id`, `source_path`, and the preserved `plan_id`.
Apply and repeat apply also return each `beads_id`.
Preview reads no Beads data.
A failed Git check stops the copy; it does not select uncommitted files.

Import keeps each Product claim and gives it a Plan `claim_token`.
A resumed copy keeps the token already saved in Beads.
The holder reads that token through `show ID --actor <holder>`.
A read by another actor, or with no actor, gives no token before a change or heartbeat.
A tokenless claim from an older import permits no held-work changes or renewal; after its lease ends, use `expire`, then claim eligible work again.

The Project summary uses its title, description, and body.
`prd:/product.md` is a summary, not a trace target.
Traces name typed requirement pages, such as a Capability or Scope.
A full PRD path must match that exact path.
Bare IDs and aliases can find a page at its current path.
Moving a page leaves a broken stored trace until you remove that trace and add its current target.

## Compact

`compact` makes the local store smaller and replaces the backup ref `refs/dolt/data` with 1 forced Beads push (PLAN-STORY-1191, ADR-0035 decision 6, ADR-0020 decision 9).
The old history stays on the remote as Dolt data: a clone of `refs/dolt/data` can read the Dolt head from before the join, with its full history (D-12477, D-12589).
It is not a chain of Git commits, because Dolt starts a new Git history of the ref after 64 commits, also in a normal backup push.
Only the store on this machine gets smaller.
A caller through `sofa-plan` sets its outer limit above the full run, for example `SOFA_PLAN_TIMEOUT=7200`: the default is 300 seconds, and the fetch of the restore check alone can take about that time.

The command exits 2 with 1 line, makes no bd call and changes no file when:

- `docs/adlc.md` of the source root of the profile has no line with `Only the operator runs the Plan command that replaces the backup on`.
- The actor (`--actor` or `PLAN_ACTOR`) is not `agent:<prefix>-operator`.
- `--confirm-replace-backup` is not given.
- The profile has no backup remote and `--remote` is not given, or the store has no Git address for the remote.
- The profile has a backup remote and `--remote` names another one, because each later backup push to the remote of the profile would then fail.
- The free space of the file system of `.beads` is less than the size of the store folder.
- The journal `.beads/plan-compact.json` has a phase that `compact` does not know, or does not have a valid value that a re-run from its phase reads.
- The journal of a stopped run has another remote than this run.
- Another `compact` run is not complete: a run holds `.beads/plan-compact.lock` from its start to the end of its restore check.
- `--timeout` is not a number of seconds from 1 to 3600 (the default is `PLAN_BACKUP_MAX_TIMEOUT`, 180 when it is not set; the run then holds the store lock for at most 620 seconds).

The steps:

- Step 1: take the store lock, with a hold limit of 2 times `--timeout`, plus 20 seconds, plus 240 seconds.
- Step 2: make a normal backup push, and stop with no change when it fails.
- Step 3: read `R1`, the commit of `refs/dolt/data` on the remote.
- Step 4: make `H0`, the hash of the `plan list` rows and the `bd export` rows.
- Step 5: copy the store folder, `metadata.json` and `config.yaml` to `.beads/plan-compact-copy/`, and run `dolt fsck` in the copy (journal phase `copied`, with the Dolt head of the store and the number of commits in its history).
- Step 6: run `bd flatten --force`, put the copy back and stop when it fails or the hash is not `H0`, else write the journal phase `joined`.
- Step 7: read the ref, stop with no forced push when it is not `R1`, else make the hash `HP` and read the ref 1 more time.
  That last read is in each run, directly before the forced push, because the hash takes time: when the ref is not `R1` any more, the run stops with no push.
- Step 8: run `bd dolt push --force`, and read the new commit `N` of the ref (journal phase `pushed`).
  The push log of `backup pushes` gets 1 line with the kind `manual` for this push, for the normal push of step 2, and for the normal push of a re-run.
- Step 9: release the locks of step 1, and keep the run lock `.beads/plan-compact.lock` to the end of step 11.
- Step 10: fetch the backup into a temporary folder and restore a store from it, prove there that the old Dolt history is complete, make the hash `H2` of the data at the Dolt head that the push sent (in a copy of the restored store), and run `dolt gc --full` for the size.
  The proof makes a Dolt branch at the head of step 5, counts its commits, and runs `dolt fsck`.
- Step 11: delete the copy and the journal (phase `done`) when the hash of the restored store is `HP`, else keep the copy (phase `check-failed`) and exit 1.

The command works on a store in each form.
It reads the form 1 time before the locks of step 1, and again directly after them.
When a `server move` ended between the 2 reads, it exits 2 with `compact refused: the form of the store changed before the store lock; nothing changed`, in each journal phase.

A run is open from the first write of `.beads/plan-compact.json` to its delete at the end of a complete run, also after a stop, when no process runs.
A journal that cannot be read, or that is a symbolic link, is the same case.
While a run is open, these rules apply to the reads:

- In the server form, `list`, `show`, `history`, `ready`, `check`, `github preview` and the other reads take the store lock, as in the embedded form.
  While `compact` holds the store lock (steps 1 to 9), a read waits, at most `PLAN_LOCK_TIMEOUT`.
  In each other part of the run, also after a stop, it reads at once.
- `list --no-lock` stops with exit 1 and `no read without the store lock: a compact run is not complete`.
  It gives no item, and it changes no file.

The reason: `compact` joins the store first and compares the data hash after that, so a read with no lock can show the data of a join that is not correct.
The same rule holds for a store move.
Before the first write of the journal, the command makes a normal push and a copy, which do not change the data, so the reads run as before.

Each stop in a step exits 1 with 1 line that names the step and the journal phase, or `no journal`.
A try is 1 start of `compact`, also one that ends with a refusal, and a re-run is a run after a stop.
Each try needs its own `TASK` of the orchestrator, also a try after a stop or a refusal (D-12651).
`compact` cannot read a `TASK`, so it does not check this rule.
The operator is the operator station, the session with the actor `agent:<prefix>-operator`, and not the person who runs the team.
After a stop, the operator does these steps:

- Do not make a new try.
- Send `BLOCKED · team` to the orchestrator, with the stop line and the journal phase.
- After a kill there is no stop line: send the fact that the run was killed, and the phase in `.beads/plan-compact.json`.
- Wait for a new `TASK` that names the next try.

A refusal (exit 2) also ends the try, so send its line in the same way and wait for a new `TASK`.

A re-run has the same flags and reads the journal: phase `copied` starts again at step 1, `joined` starts at step 7, `pushed` and `check-failed` start at step 10, and `done` or no journal starts a new run.
A station can write and push after step 9: the restore check reads the data at the Dolt head that the forced push sent, so the check and each re-run complete, also when Dolt started a new Git history.
A journal that does not have the number of commits or the sent Dolt head is from an earlier version of `compact`: the command refuses it and changes nothing.
A stop during the join can leave the phase `copied` with a joined store: the re-run finds that the head commit of step 5 is not in the Dolt history, runs `bd flatten --force` again so that the full `dolt gc` is complete, and goes to step 7 with no put back.
When the data of that join is not the data before it, the re-run stops at step 6 with no forced push and keeps the copy: compare `.beads/plan-compact-copy/` with the store, because the copy has the data from before the join and not the later station writes.
A re-run from `joined` whose ref is not `R1` fetches the backup with no lock and reads its Dolt head, because a Git commit does not show which data the remote has:

- The Dolt head is in the history of the store: the forced push was complete, so the re-run makes a normal push, makes `HP` again, and starts at step 10.
- The Dolt head is the head of step 5: the forced push stopped between its 2 writes of the ref, and the backup still has the data that the run may replace, so the re-run writes the fetched commit to the journal as `R1`, makes the forced push again and goes on with steps 9 to 11 (D-12605).
  It pushes only from that commit: when the ref moves after the fetch, the re-run stops at step 7 with no push and no second fetch.
- Another Dolt head: the data does not come from this store, so the re-run stops at step 7 and makes no push.

A new run, a re-run from `copied`, and a re-run from `joined` whose ref moves only after step 1 read no Dolt head: they stop at step 7 with no forced push, because a full fetch is too long under the locks.
When that fetch found other data than the old data and the ref moves again, the re-run fetches the new commits under the locks, with a limit of 60 seconds or `--timeout` when that is less, and stops at step 7 with no push at that limit.
The next re-run after each of these stops fetches the backup with no lock, and the list above says what it does.

In the phase `joined`, each normal push fails as non-fast-forward, a write still completes, `backup` stops with a message that names `compact`, and the `backup` block of `describe` has the key `compact`.
The 2 texts say that the run continues only with a new `TASK` for the operator station, and they do not give the command, because each station can read them.

A re-run after a failed restore check makes the full check again, and it makes no push.
When each run stops with `the old Dolt history is not complete in the backup` or with a smaller number of Dolt commits, the remote does not have the full old history, and `.beads/plan-compact-copy/` is the only full copy:

- Do not delete the copy, and tell the owner of the repository: the owner decides what happens to the old history.
- Move `.beads/plan-compact-copy/` out of `.beads/` to a folder that stays, because a new run of `compact` deletes a copy that is in `.beads/`.
- After the decision of the owner, delete `.beads/plan-compact.json`: the next `TASK` then starts a new run.

The store and its normal backup pushes work during that time.

### After a stop at step 7

Do these steps only when the stop line names this section: the ref is not `R1`, and the data on it does not come from this store.
After each other stop at step 7, for example a network error, a re-run is enough.
A re-run passes only when the ref has data of this store again, so first find the session or the machine that pushed.
When the ref stays moved, a person puts the copy back, with no session at work on the store:

- Make a list of the writes since the stop, because the copy does not have them.
- In the server form, run `server stop`.
- Move the store folder (`.beads/embeddeddolt/`, in the server form `.beads/dolt/`) out of `.beads/`, and keep it.
- Move the folder of the same name from `.beads/plan-compact-copy/` into its place, and delete `.beads/plan-compact.json`.
- Run `backup`: when it completes, make the writes of the list again, and the next `TASK` starts a new run of `compact`.
- When `backup` fails as non-fast-forward, the remote has data that this store does not have: run no `compact`, and use `restore` into a new folder to read that data.

### After a stop in the put back of step 6

A stop in the put back can come between its 2 folder moves, and then the store folder is not in `.beads/`: do the same move of the copy.

## GitHub Project publication

`github configure` requires one Project record and an existing GitHub Project.
It preserves imported `github` values.
`--type-mode labels` or `--type-mode issue_types` selects an explicit representation; an existing choice is not silently replaced.

`github preview` makes no board change.
In the server form, its GitHub calls run after the store read, with no store lock; its store read also tries again when the store lock was held during the read.
The embedded form runs the full preview in the store lock.
`github configure` and `github apply` first take `plan-github.lock` in the Beads directory with 1 try; when another call holds it, the command stops with `workspace is busy; no operation started.
No roadmap item changed. another github apply or github configure runs on this workspace; try again after it ends.` Apply then holds no store lock during its board read and its GitHub calls (PLAN-STORY-985).
It reads the records, the config and the control row in 1 short store lock at its start, and each store write (each checkpoint, each batch of bindings, the save after an error) takes its own short store lock.
Each such lock makes 1 Dolt commit.
In each store lock, apply checks that the active publication and the Project config are the ones that it last read or saved; else it stops with `publication changed during apply; preview again before writing`.
A Plan write of another session can run between 2 store locks of apply: a binding keeps that write, because it changes only the `github` field of the stored record.
Apply requires its fingerprint, the configured writer, and the same actual GitHub login.
A caller-provided writer alone grants nothing, so a session that `gh` authenticates as a person cannot publish as the factory account.
The command uses `gh` from the current `PATH`, so Sofa's authentication wrapper remains in use.
The `gh` child stays in the process group of Plan, so a caller that stops the Plan group also stops `gh`.
At its own time limit, Plan stops `gh` and each process below it.

Publication reads Markdown and the PRD to turn source references into English titles.
Paths that start with `../` and enter a PRD folder identify PRD sources.
Use repository paths for other files.
A bare source filename must match one page.
Markdown formatting can change.
Code commands and external link destinations stay unchanged.
A missing bundle, missing or ambiguous reference, or a title that cannot be resolved without a cycle stops publication rather than exposing an ID.
The preview fingerprint includes the PRD evidence, so a source change needs a fresh accepted preview even after a partial publication.
Hidden identity markers and existing user-written text outside the managed section stay unchanged.

Each apply compares each key except the state, the close reason and the Status with the value that it published last (the `published` map of the binding; for the body, only the managed section).
A value that changed on GitHub and is not the Plan value is a board change: the apply reports it in `board_changes` and does not write it, until Plan changes the value or `github apply --item ID --overwrite KEY` writes it.
The preview gives `board: true` for such a key.
A body with no full managed section is not a board change.
An item with no `published` map gets the Plan value for each key.
An item apply refuses with `full-active` while a full publication is active, gives `needs-target` for a parent, blocker or milestone with no binding, and gives `needs-full` for a parent change, a parent chain in another repository, a parent with 100 sub-issues, or a depth of 8 (PLAN-STORY-987).

An item apply gives `same` with no GitHub call when the Plan side of the item has the `plan_hash` that the last apply published and the item has no mark.
A board-only edit therefore shows only after a mark.
With a used-up hour budget, it gives `hour-budget` with `next_at` and exits 0.
A full apply and an item apply with an empty report write `published.json`; an apply removes a mark only when the mark is older than the start of the apply.
A store write updates `wanted.json` for the written record and the records that read it; a new, removed or renamed record, a heal, a recover, a write of the Project record, or a new PRD makes the file stale, and `due` then gives `stale: true` until `--rebuild` (PLAN-STORY-988).

Publication records stable issue and Project item bindings.
A marker counts only in an issue or milestone that the configured writer made: REST `user.login` (an issue) or `creator.login` (a milestone), or GraphQL `author.login`, where GraphQL names an App with no `[bot]`.
The board read and the marker read skip an item of another account: they do not bind it, do not count it for the 1-match rule, and do not stop.
A bound issue keeps its binding with no author check.
Limit: a migration that changes the writer must bind each issue of the old writer first, because the marker in an issue of the old writer with no binding no longer counts, and apply then creates a new issue.
A human owner maps to a GitHub assignee.
An agent owner appears as `Plan owner` in the managed issue text and has no GitHub assignee; the Plan claim stays unchanged.
Missing board fields, status options, labels, or issue types are reported rather than silently omitted.
A partial or uncertain result must not be reported as a complete board update.
Reuse the recorded attempt; do not create replacement issues or modify Product roadmap files.
The publisher does not pull issue state or assignees into Plan.

### Pace, parts and errors

- Pace: apply waits 1 second between the starts of 2 writes, and sends at most 400 writes in each 3,600 seconds.
  The start times are saved in the workspace, so the limit holds across calls, parts and fingerprints.
  A read has no wait.
- Why 400: GitHub allows 500 content writes an hour, and the sessions of 1 team share 1 App installation.
  The 100 writes that remain stay for the other sessions.
- What counts as a write: each `gh api` call with the method `POST`, `PATCH`, `PUT` or `DELETE`, except a GraphQL query, and each GraphQL call whose text starts with `mutation`.
  A read of the board or of the issues is not a write.
- Checkpoint: apply saves its progress after each 10 writes (a batch of 10 writes), and when the call ends.
- Board reads: apply reads the whole board 1 time at its start, 1 time after it made an issue or a milestone (the read after creates; a part at its write limit does not make it, see Part limit), 1 time after a create reply failed, and 1 time after a card add failed.
  A call that sent a GitHub write reads the whole board 1 more time to check the result (the check read).
  A call that sent no GitHub write uses its start read as the check read.
  A queue part (see Bindings) makes no full board read: it sends only the `PlanRights` query, which gives the GitHub viewer, to check the writer.
  A card add returns the item ID, and apply writes the fields of the card from it.
- `--part [--max-writes N]`: send at most N writes (1 to 400; default 40 writes), save a checkpoint, and exit 0.
  `--max-writes` without `--part` is refused before any GitHub call.
- Part limit: a part has no time budget (PLAN-STORY-985, D-11169), because its GitHub calls hold no store lock.
  A part ends at its write limit, at the pace of 400 writes for each hour, or at a rate limit.
  Apply saves the due bindings of a part in 1 batch (PLAN-STORY-986): 1 store lock, 1 `bd import --allow-stale` of the export rows with only the Plan metadata, the title and `updated_at` changed, and 1 Dolt commit.
  The batch counts as 1 write against the write limit of a part, so a full part with 1 write left saves all its due bindings and writes no `binding_queue`.
  A record with a drift or a heal mark is saved alone, as before.
  A stop inside the batch leaves `binding_batch` in the checkpoint, and the next apply finds each row saved or not saved and continues.
  A part at its write limit leaves the check read and the read after creates to the next part, which reads the new issues and milestones in its start read (PLAN-STORY-712).
  The first write or the first binding of a call always starts, so each part makes progress.
  A call that stops at its limit returns `stopped: part-limit`.
- Lock time of 1 part: the store lock is held only for the start read of the store and for each store write, not for a board read, a GitHub call or a rate-limit wait.
  `plan-github.lock` is held for the full call.
  A call that ends with `complete: false` makes no backup push: the data stays pending, and the result has `backup` with `pushed: false` and an error that starts with `push skipped: a github apply part`.
  The 1 exception is the part push: when the data is pending and the last good push is older than 30 minutes, is in the future, or is not there, the call pushes 1 time at its end, after its last store hold (`single-factory.md`, "A `github apply` round").
  The call that ends with `complete: true` pushes when the store lock of its last checkpoint ends, in a new lock of its own (`single-factory.md`, "A `github apply` round").
- Bindings: after the check read, apply saves the binding of each item whose saved binding is different (the card ID, the managed labels and dates, and the hash of the published values).
  A call that sent no GitHub write uses its start read as the check read, so a full part that has only bindings left reads the board 1 time, and a queue part reads it 0 times.
  - The binding queue: a part of Plan before PLAN-STORY-986 that stopped at its write limit (`part-limit`) in its binding loop saved in its checkpoint, under `binding_queue`, the fingerprint and each due binding that it did not save (the item ID, the card ID, the managed labels and dates, and the hash), in order.
    It saves no queue after an error, `hour-budget` or `rate-limit`.
  - The queue part: the next `--part` call with the same fingerprint, no pending or refused create and no `unverified` key is a queue part.
    It checks the writer with the `PlanRights` query alone (another login gives the error of the writer check, and the queue stays), makes no full board read and no GitHub write, and saves all the bindings of the queue in 1 batch (PLAN-STORY-986).
    An entry whose binding the record already holds gets no row.
    It returns `published: false`, `complete: false`, `writes: 0`, `items_left` and `bindings_left` equal to the entries that are left, `creates_left: 0`, `stopped: part-limit` and `next_at: null`.
  - The last check: the part that saves the last entry returns `bindings_left: 0` and `complete: false`.
    The next part is a full part: it reads the board, writes a card again when a person changed it during the queue parts, and returns `complete: true`.
  - A Plan edit (also a claim or a release) changes the source, so the next call is a full part.
    A heartbeat (a lease renewal) and a save that changes no content do not change the source, so the next call stays a queue part.
    A full part reads the board and refuses the old fingerprint as before.
    A fingerprint that is not the one of the checkpoint, with the same source, is refused with no board read.
    A full part drops the queue after its fingerprint check.
    An apply with no `--part` is a full part and ignores the queue.
- The check of the earlier part: a call that ends before its check read (a stop at the write limit, `hour-budget` or `rate-limit`) saves in its checkpoint, under `unverified`, each item whose writes it sent completely.
  For each changed key of the item it saves the digest of the board value before the write and the digest of the written value, not the text.
  The start read of the next call checks each saved key 1 time, before any write, and then removes it:
  - The written value is on the board, or Plan has a new value for the key: no error.
  - The board shows the value from before the write: GitHub took the write and did not keep it.
    The call ends with the error of the check read (for example `GitHub title verification failed; no publication success checkpoint`) and sends no write.
    The next call writes the item again, and the call after it gives the error again when GitHub again does not keep the write: each try is 1 write and 1 error.
  - The board shows another value (a person's edit on GitHub, or a value that GitHub changed, for example a cut body): no error.
    The call writes the Plan value over it and saves the key again, so a value that GitHub changes in the same way each time gives the error at the next check.
  The error of a board key names the key: `Project card verification failed` when the issue has no card, and `Project field <key> verification failed` for a field (for example `Project field Status verification failed`).
  When the Project items list does not show the card of an issue, each board read reads the card from the issue (1 `PlanIssueCards` query for each group of 100 issues), so a list that is late gives no error and no second card.
  An archived card does not count.
  An item that a call wrote only in part is not saved: the next call writes its keys that are still different, and then saves it.
  A call that starts its own check read clears `unverified`, because that read checks the same writes, and a complete publication removes the checkpoint.
  A new preview and `recover` do not change it.
  A limit: when a person sets a key back to the value from before the write between 2 calls, the next call gives the error 1 time, because the values do not show who made the change.
- Store commits: apply keeps the store writes of 1 store lock in the Dolt working set and makes 1 Dolt commit when that lock ends, also when the call ends with an error.
  So a call makes 1 Dolt commit for each checkpoint, each batch of bindings, and each binding that is saved alone.
  A stop (an interrupt) makes no commit.
  Each write is saved before the commit, and each later Plan command reads it.
  A failed commit does not fail the apply: the output gets `store_commit` with the error and stderr gets a warning, and the next commit of any Plan command records the writes.
- A call that has work left returns `complete: false`, `items_left`, `creates_left`, `bindings_left`, `stopped` (`part-limit`, `hour-budget` or `rate-limit`) and `next_at` (a UTC time on the clock of this machine, or `null` when the next call can start now).
  `items_left` counts the items with GitHub work left, the creates that are left, and the bindings that the check read found.
  An item with no issue or milestone counts 2 times, 1 time for its create and 1 time for its other GitHub work, so `items_left` falls by 1 with each create and by 1 with each item that the write phase finishes.
  `creates_left` counts only the items with no issue or milestone, also a pending or refused create.
  `bindings_left` counts only those bindings; it is `null` when the call stopped before the check, so `items_left` can be 0 while the check is still due.
  With `rate-limit` it also returns `github_error` (`kind`, `status`, `retry_after`).
  Without `--part`, such a call exits 1 with the error "publication is partial; run apply again with the same fingerprint".
  Run apply again with the same fingerprint after `next_at`.
  With `rate-limit`, `next_at` is the time of this machine when the call ended plus the wait in GitHub time, so a caller on the same machine compares it with its own clock.
  With `hour-budget`, it is 1 hour after the oldest write of the last hour, on the clock of this machine.
  A result with `complete: false` is not a published board.
- The record of a part: a call that ends with `complete: false` and no error writes the publication record `last` with `complete: false`, the fingerprint, the progress and the time.
  Only a record with `complete: true` (or a record of Plan 0.6.2 or earlier, which has no `complete` key) lets apply accept the fingerprint of an earlier preview with no write.
- A Plan edit between 2 calls changes the fingerprint, and apply refuses the old one.
  A claim and a release are Plan edits for this rule, because they change the state or the holder.
  A heartbeat (a lease renewal) and a save that changes no content are not: the source leaves out `claim.heartbeat_at` and `claim.lease_expires_at`, and the fingerprint uses the digest of each binding, not the revision of each record (PLAN-STORY-981).
  After a Plan edit, get and accept a new preview, then run apply with the new fingerprint.
  The new preview keeps the checkpoint, so the work that is done stays done.
  A caller that renews a lease between 2 parts keeps its fingerprint; a caller that claims or releases between 2 parts needs a new preview.
  A checkpoint of Plan 0.17.23 or earlier has no binding digests, so the first apply after the update refuses its fingerprint 1 time.
- Rate limit: when GitHub refuses a call with a rate limit, apply waits at most 60 seconds, then runs the call 1 more time.
  The wait is in GitHub time: the `retry-after` seconds, else `x-ratelimit-reset` (a GitHub time) minus GitHub time now, plus 30 seconds, else 60 seconds.
  GitHub time now is the `Date` of the newest GitHub reply of the call plus the seconds that passed on this machine since that reply, as for the pending mark below.
  So a machine clock that is ahead of GitHub time or behind it does not change the wait, and the call ends only when the wait of GitHub is more than 60 seconds.
  Limit: the wait can be longer by the time of 1 reply and by less than 1 second, never shorter.
  When no reply of the call has a valid `Date`, apply uses the machine clock in place of GitHub time, so a machine clock that is ahead of GitHub or behind it makes that wait shorter or longer.
  If the wait is longer, or the second run is refused, the call ends.
  A refused create is checked by its marker before apply creates it again.
  The marker read looks back to 120 seconds before the pending mark.
  The mark is in GitHub time: apply takes the `Date` header of the newest GitHub reply of the call (only the form `Tue, 17 Nov 2026 13:06:08 GMT`, and only when it is within 1 day, 86,400 seconds, of the machine clock), and adds the seconds that passed on this machine since that reply.
  Apply caps the mark at the machine clock: the mark is never later than the machine clock at mark time.
  A `Date` that is more than 1 day ahead of the machine clock or behind it is not GitHub time: apply uses it as a reply with no valid `Date`.
  So a machine clock that is ahead of GitHub time by at most 1 day does not move the mark.
  A machine clock behind GitHub time makes the mark early by that difference: the read is longer, and it can reach the stop of 100 pages.
  A machine clock that is more than 1 day off gets the read with no time stop.
  Limit: when the `Date` comes from the clock of GitHub, the mark can be early by the time of 1 reply (at most 60 seconds) and by less than 1 second, or by the time that the machine clock is behind GitHub, never late.
  A `Date` that does not come from that clock (a proxy, a wrong `GH_HOST` server) and that is ahead of it, inside the bound, makes the mark late only when the machine clock is also more than 120 seconds ahead of GitHub: the marker read can then miss the issue, and apply creates it 1 more time; the call then ends with "issue binding and markers are ambiguous", and a person must act.
  A change of the machine clock of more than 120 seconds during the call can move it.
  When no reply of the call has a valid `Date`, the marker read has no time stop: it reads each page of the issue list, at most 100 pages.
  Apply then binds the issue of the writer with the marker, or creates it 1 more time.
  When the list has more than 100 pages, the call ends with "create outcome is unknown; no duplicate create will be retried" or binds the issue that a full read finds.
- Prior create: apply marks a create as pending before it sends it.
  When a call ends with no reply to the create (the caller stopped it, or GitHub gave a failed reply and the read back found no issue), the next apply resolves it.
  When the board read at the start of the call finds the issue of the writer with the marker, apply binds it.
  Else apply waits until 30 seconds have passed since the start of the call, because GitHub ends each request after 10 seconds, and then makes the marker read of the rate-limit retry (back to 120 seconds before the pending mark; each page, at most 100, when the mark is null or more than 1 day ahead of the machine clock, because an earlier version saved such a mark from a far `Date`).
  It binds the 1 issue of the writer that holds the marker, or it creates the issue 1 time when no issue of the writer holds it.
  When more than 1 issue of the writer holds the marker, or the read cannot complete (more than 100 pages, an invalid list), the call ends with "a prior create has an unknown outcome; inspect GitHub before recovery" and the cause in parentheses, and it creates nothing.
  A rate limit of the read ends the call with `stopped: rate-limit`, and the next call reads again.
  The wait is inside the time limit of the caller.
  `recover` does not read GitHub.
  Limit: a `gh` that outlives a stop of the Plan process alone can send the create after the wait; the next read then finds 2 issues and stops.
  A mark that plan 0.17.33 or earlier saved from a `Date` ahead inside the bound stays, and the read can miss that 1 issue.
- Late busy (PLAN-STORY-1019): each store write of apply has its own short store hold.
  When such a hold cannot get the store lock in `PLAN_LOCK_TIMEOUT` seconds after the call sent 1 or more GitHub writes, the call exits 1 with `workspace is busy after GitHub writes (N sent).
  Run github apply again with the same fingerprint.` (`github apply --item` gives `Run github apply --item <ID> again.` in place of the fingerprint sentence, with the record ID, because the item form takes no fingerprint; its next step is the same item call, PLAN-STORY-1023), then the holder, the retry time and the `lsof` hint of the busy text.
  `N` is the number of GitHub writes of the call.
  The writes stay on GitHub, and the checkpoint keeps the progress that the call saved.
  Run `github apply` again with the same fingerprint after the retry time: it sends only the writes that are still due.
  `recover` is not the next step, because a late busy leaves no pending write to finish.
  A hold that cannot get the store lock before the first GitHub write of the call keeps the text `workspace is busy; no operation started.
  No roadmap item changed.` A queue part sends no GitHub write, so it keeps that text also after it saved bindings.
  `sofa-publish` gives the word `busy` to both texts.
- Error kinds: the message names 1 kind and no text of GitHub.
  The kinds are `rate-limit`, `secondary-rate-limit`, `timeout`, `http`, `graphql`, `network` and `other`.
  The message also gives the HTTP status and the `retry-after` seconds when GitHub sent them.
  Apply tests a failed call in this order, and the first match gives the kind: (1) `rate-limit`, when the header `x-ratelimit-remaining` is 0 or a GraphQL error has the type `RATE_LIMITED`; (2) `secondary-rate-limit`, when the status is 403 or 429 and the reply has a `retry-after` header, or the message says "secondary rate limit"; (3) `rate-limit`, when the message says "API rate limit exceeded"; (4) `timeout`, when GitHub says it could not respond in time; (5) `http`, for another status of 400 or more; (6) `graphql`, for a status 200 reply with errors; (7) `network`, when there is no status and the text names a connection failure; (8) `other`.
  The message patterns are a second sign only, because the headers are the signs that GitHub documents.

## Jira publication

Jira is a second tracker next to GitHub.
The publication goes one way: the Plan value wins for each managed key.
The Jira commands add no new dependency and do not change the GitHub publication.
`fields.jira` is not a part of a GitHub hash, fingerprint or queue entry, and `fields.github` is not a part of the Jira fingerprint.

Each `jira` command takes `--mapping PATH` and `--credentials PATH`.
`jira apply` needs `--actor`.
`check`, `preview`, `candidates`, `apply` and `find` take `--mapping-hash HASH`, the sha256 of the bytes of the mapping file at an approval.
When the file has another hash, the command stops with `the mapping file changed after the approval; preview and approve again`, before any request and any write.
With no `--mapping-hash`, Plan does not compare the hash.
`preview` and `candidates` make no Jira call and need no credential file.

### Mapping file

The mapping file is `.claude/plan-jira.json` in the source root.
It is shared in git and holds no credential: Plan refuses a file with a key such as `token`, `email` or `password`.

```json
{
  "version": 1,
  "site": "https://example.atlassian.net",
  "project": "DEMO",
  "kinds": {
    "milestone": {"as": "release"},
    "epic": {"as": "label"},
    "feature": {"as": "issue_type", "name": "Epic"},
    "story": {"as": "issue_type", "name": "Story"},
    "task": {"as": "issue_type", "name": "Sub-task"}
  },
  "field_values": {"Story": {"customfield_10020": "Platform"}},
  "statuses": {"backlog": "To Do", "ready": "To Do", "claimed": "In Progress", "in_progress": "In Progress", "in_review": "In Progress", "blocked": "In Progress", "done": "Done", "released": "Done", "cancelled": "Done"}
}
```

| `as` | For | Result |
| --- | --- | --- |
| `issue_type` | Milestone, Epic, Feature, Story, Task | The item is a Jira issue of the type `name` |
| `release` | Milestone | The milestone is a Jira release with the milestone title. Each issue of the milestone gets it as fix version |
| `label` | Milestone, Epic, Feature | Each issue below the item gets the label `<kind>:<slug of the title>` |
| `checklist` | Task | The tasks of a story are a list in the story text |
| `none` | Each kind | The kind is not projected. Its children attach to the nearest ancestor that is an issue |

A Milestone is `release`, `issue_type`, `label` or `none`.
A Milestone that is an issue type is a Jira issue with the milestone title and text, the property `plan` and the line `Plan item: <ID>`.
Each issue of the top issue kind of Epic, Feature, Story and Task that is in the milestone gets the Milestone issue as `parent`; the milestone can be the milestone of an ancestor that is a label.
Such an issue gets no fix version and no milestone label.
A Milestone has no work state in Plan, so the status of a Milestone issue is not a managed key: Plan makes no transition for it, and a status that a person sets in Jira is no board change.
After a mapping switch of the Milestone from an issue type to a release, the Milestone issue stays in Jira.
A Story is `issue_type` or `none`.
A Task is `issue_type`, `checklist` or `none`: nothing is below a task, so a task is not a label.
`field_values` gives, for each issue type name, the value of each field that the project requires.
Plan sends each value as it is written, and only at the create.
`statuses` gives 1 Jira status name for each Plan state.

### Credential file

The credential file is a JSON file outside the repository: `{"site": "https://example.atlassian.net", "email": "...", "token": "..."}`.
Plan reads its path from `--credentials PATH` or from `PLAN_JIRA_CREDENTIALS`.
Plan refuses a file that is a symbolic link, is not a regular file, is not owned by the user, or has a mode that is not 0600.
No output, no error text, no log and no binding holds the email or the token.

The credential goes to 1 host only.
`site` must be an `https` URL with a host and no path.
A `--site` or a mapping `site` that is not that URL stops the command with `the credential file is for another site; no request sent`, before any request.
The client follows no redirect: a 3xx answer is an error.

### Discover and check

`jira discover` reads the project and changes nothing.
Its `proposal` is a full mapping file with a `reason` for each kind.
The rules: the story is the level 0 type whose name has "story" or "requirement", else "Task", else the first level 0 type.
The feature is a type 1 level above the story type, else a label.
The epic is a type 1 level above the feature type, else a label.
The task is the first level -1 type, else a checklist.
The milestone is an issue type when a type is exactly 1 level above the top issue type of the proposal, else a release when releases are on, else a label.
Plan does not prescribe the target of a milestone: the proposal is a start, and the person selects the target in the setup.
`milestone_options` lists each target that the project can hold, each with `as` and `reason`: 1 row with `name` and `level` for each issue type of level 1 or more, then `release` when releases are on, then `label` and `none`.
A row with only its `as` and `name` is a valid value of `kinds.milestone`.
Each Plan state gets a status of its category.
`releases` is true when an issue type of level 0 or above has the field `fixVersions` at the create.

`jira check` compares the mapping file with a new discovery.
Each row of `problems` has `level`, `kind` and `text`.
`ok` is true with no `stop` row, and the command exits 0 also with `ok: false`.
A `stop` row is given for:

- a type that the project does not have;
- a required field of a mapped type with no value in `field_values`;
- a status that the project does not have;
- a child type that is not exactly 1 level below the type of its nearest issue ancestor: `<child type> cannot be below <parent type> in this project; give <kind> another target or do not project it`;
- a Milestone type that is not exactly 1 level above the type of the top kind of Epic, Feature, Story and Task that is an issue type, as a row of the kind `milestone`: `<child type> cannot be below <milestone type> in this project; give milestone another target or do not project it`;
- a type of level -1 with no issue ancestor;
- a `release` with releases off.

This version has no `warn` row.
The publisher makes no issue link.
`check` cannot see if the account has the permission to create a release: the first create of a release then fails with the Jira text.

### Publication of 1 item

The managed keys are `summary`, `description`, `parent`, `labels` (only the labels that the publisher made), `fixVersions` and `status`.
The description is the Plan text as an Atlassian Document Format document with paragraphs, headings, lists and code blocks.
It ends with the acceptance criteria as a list, the task list of a `checklist`, and the line `Plan item: <ID>`.
Each compare uses the plain text of the document.

`jira apply --item ID` does these steps:

1.
   The nearest issue ancestor must have a binding, and a milestone that is a release must have its binding.
   If not, the outcome is `needs-target`, `text` names the ancestor or the milestone, `target` is its Plan ID, and nothing is written.
   The milestone can be the milestone of an ancestor, because an item with no milestone takes the milestone of its chain.
   `apply --item` of a milestone that is a release creates the release or adopts the release with its name.
2.
   With no binding, Plan looks for the issue (see "Lost reference").
3.
   Create: Plan saves `fields.jira = {"pending_create": <time>}`, sends the create, saves the binding with the key at once, writes the issue property `plan` (`{"workspace": <workspace ID>, "id": <record ID>}`), changes the status, and saves `published`.
   A stop after the binding is repaired by the next call as an update.
4.
   Update: Plan reads the issue and compares each managed key with the value that it published last (`fields.jira.published`).
   A value that changed in Jira and is not the Plan value is a board change: the result names the key in `board_changes`, and Plan does not write it until `--overwrite KEY` names it.
   A key with no published value gets the Plan value.
   Plan writes the other keys that differ and reads the issue back.
5.
   Status: Plan takes the transition whose target has the wanted name.
   With no such transition, `warnings` has `{"warning": "status-unreachable", "status": NAME}`, and the other keys are written.
   A key that does not have the Plan value at the read back gives `{"warning": "read-back-differs", "key": KEY}`.
   For both warnings, Plan saves a hold mark in the binding (see "Full publication"), and each later `apply --item` tries the key again.

The binding is `fields.jira = {key, id, url, site, project, type, published}`.
A milestone that is a release has `{version_id, name, site, project, published}`.
A milestone that is an issue type has the binding of an issue.
A binding write changes only `fields.jira`.

| Outcome | Meaning | Exit |
| --- | --- | --- |
| `created`, `updated`, `same`, `adopted` | The issue has the Plan value | 0 |
| `board-change` | 1 or more keys changed in Jira. `board_changes` names them | 0 |
| `needs-target` | The ancestor or the release has no binding. `target` is the Plan ID to publish first | 0 |
| `needs-migration` | The site, the project or the issue type of the issue is not that of the mapping file. Nothing is written in Jira. For a type, `apply --item` reads the issue, so it continues after a person changes the type in Jira | 0 |

These stops exit 1 with an error text:

- `<ID>: the Jira issue <key> is gone; remove the reference or restore the issue`: the bound issue gives a 404 or is in another project.
  Plan creates no new issue.
- `<ID>: the Jira release <name> is gone; remove the reference or restore the release`: the bound release is not in the project.
  Plan creates no new release.
- `<ID>: more than 1 Jira issue holds this Plan item (<keys>); remove the duplicate before publication`.
- `<ID>: a prior create has an unknown outcome; inspect Jira before recovery`: the create had a network error, a time limit or a 5xx answer.
- `<ID>: create outcome is unknown; no duplicate create will be retried`: the record has the mark `pending_create`, the search finds no issue, and less than 60 seconds passed.
- `<ID>: the project <KEY> has no issue type "<name>"; run jira check`.
- A Jira failure, for example `Jira refused the credential (HTTP 401); correct the email and the API token in the credential file` or `Jira rate limit (HTTP 429); try again after N seconds`.

Limit: Plan reads a Jira issue only when it writes the item.
A value that a person changes in Jira is reported at the next Plan change of that item.
This version has no sweep of the Jira project.

### Lost reference

For an item with no key, Plan searches the project for the text of the Plan ID.
An issue counts when its property `plan` holds the workspace ID and the record ID, or when it has no property `plan` and its description has the exact line `Plan item: <ID>`.
With 1 issue, Plan adopts it: it writes the property when it is missing, saves the binding, and continues as an update.
With 2 or more issues, the item stops.
With no issue and a mark `pending_create` that is less than 60 seconds old, the item stops, because the search can be late.
After 60 seconds, Plan creates the issue with a new mark.
`jira find ID` runs the same search and changes nothing.

### Full publication

`jira preview` gives `fingerprint`, the counts `creates`, `updates` and `unchanged`, the lists `skipped` and `held`, and `items`.
Each row of `items` has `id`, `action`, `kind`, `issue_type`, `parent`, `status` and, for an update, `keys`.
The fingerprint is the hash of the mapping file and of the Plan side of each projected record.
A binding write does not change it.
An item in `held` is in no count and in no row of `items`, so a preview with only held items shows no work.
An item is in `held` for 1 of these causes.
The last apply held the item for `board-change`, `needs-migration`, `gone`, `duplicate`, `jira-refused`, `status-unreachable`, `read-back-differs` or a marked `stopped`, and neither its Plan side nor the mapping file changed since.
Or the item is due and its parent issue or its release is held (`needs-target`).
Or the item is due and its parent issue or its release has no binding and is not a create of the same preview (`needs-target`), for example an item below protected work.
The hold is the key `held` of `fields.jira`: `{hash, reason}`, and `keys` for `status-unreachable` and `read-back-differs`.
A Plan change of the item, a change of the mapping file, or `jira apply --item ID` after the correction in Jira (with `--overwrite KEY` for a board change) ends the hold.
An item with `status-unreachable` or `read-back-differs` has its issue, so its children are not held.

Protected work is not published.
A record with `protected` is in `skipped`, and its title is no label, no checklist line and no criterion of another issue.
A milestone with `protected` that is a release gets no release, and each issue of it is held with `needs-target`.

`jira apply --fingerprint HASH` publishes each due item: releases first, then parents before children.
A fingerprint that is not the fingerprint of now stops with `publication fingerprint changed; preview again before writing`.
The result has `published`, `complete`, `fingerprint`, `items_left`, `writes`, `items`, `held`, `stopped` and `next_at`.
`writes` is the number of items that this call wrote, also an item that is in `held` after a write of 1 or more of its keys.

- With `--part`, a call writes at most `--max-writes` items (1 to 100, default 10).
  With work left it returns `complete: false`, `stopped: part-limit` and `next_at: null`, and exits 0.
- A 429 answer stops the call with `stopped: rate-limit` and `next_at` from `Retry-After`.
- Without `--part`, a call with work left exits 1 with `publication is partial; run apply again with the same fingerprint`.
- Each row of `held` has `id` and `reason`: `board-change`, `needs-target`, `needs-migration`, `gone` (the issue or the release is gone), `duplicate` (2 or more issues hold the item), `jira-refused` (Jira refused this item), `status-unreachable`, `read-back-differs` or `stopped`.
  `stopped` is a create with an unknown outcome, or another stop of 1 item such as an issue type that the project does not have.
  Plan saves a hold mark for each reason, with these exceptions.
  `needs-target`, and `needs-migration` for another site or project, need no mark, because the preview reads them from the bindings.
  A create with an unknown outcome gets no mark, because the next call looks for the issue.
  An issue that the search found and the read did not find gets no mark, because the search index is late and the next call searches again.
  A row can also have `text`, `key` and `board_changes`.
  A row with `status-unreachable` or `read-back-differs` of the call that wrote the item has `key`, `keys` (the managed keys that do not have the Plan value) and `outcome`, and the item is not in `items`.
  A held item does not stop the other items.
  A due child of a held item is held with `needs-target`; the children of an item with `status-unreachable` or `read-back-differs` are not held.
- `complete` is true when no item is left that a call with the same fingerprint can write.
  The held items do not count in `items_left`.
  `published` is true only when `complete` is true and `held` is empty.
  A call with `complete: true` exits 0, also with held items.
- A refused credential, a 5xx answer or a network error outside a create stops the call with exit 1.

`jira apply` takes `plan-jira.lock` in the Beads directory with 1 try.
When another call holds it, the command stops with `workspace is busy; no operation started.
No roadmap item changed. another jira apply runs on this workspace; try again after it ends.` A Jira call holds no store lock.
Each binding write takes its own short store lock and makes 1 Dolt commit.
With the automatic backup push on, the push follows the binding write that completes the call.

`jira candidates` proposes the 2 items of a trial: a `parent` issue and 1 `child` issue of it, each with `id`, `title`, `state` and `closed`.
A row has `release`, the Plan ID of a milestone, when the item needs the release of that milestone first: publish it with `jira apply --item` before the item.
The child row has `release` only for a release that is not the release of the parent.
Plan proposes no item that needs another item first, and no item whose release is protected or held.
A closed parent with a closed child comes first.
`child` is `null` when no issue has a parent issue.

## Creation examples

The following examples show the shape of Plan writes.
`PROFILE` is the selected workspace.
`MILESTONE_ID`, `EPIC_ID`, `FEATURE_ID`, and `STORY_ID` are IDs returned by earlier Plan commands.
Each PRD reference must exist in the configured source.

Create a Milestone, including a future phase with no children:

```bash
$ uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/plan.py --workspace PROFILE new Milestone --title "First release" --description "Customers can book an available slot." --trace prd:/scope/SCOPE-01.md
```

Create an Epic in that Milestone:

```bash
$ uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/plan.py --workspace PROFILE new Epic --title "Booking" --description "Customers find and book available slots." --milestone MILESTONE_ID --trace prd:/capabilities/CAPABILITY-03.md
```

Create a Feature under that Epic:

```bash
$ uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/plan.py --workspace PROFILE new Feature --title "Slot search" --description "Customers see the available slots for a day." --parent EPIC_ID --milestone MILESTONE_ID --trace prd:/capabilities/CAPABILITY-03.md
```

Create a Story under that Feature:

```bash
$ uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/plan.py --workspace PROFILE new Story --title "Pick a day" --description "As a customer, I want to pick a day, so that I can see its available slots." --parent FEATURE_ID
```

Create a separate Criterion for the Story:

```bash
$ uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/plan.py --workspace PROFILE new Criterion --title "A full day has no available slots" --description "The day view states that no slot is available when every slot is taken." --item STORY_ID
```

A Feature criterion uses `--item FEATURE_ID` in the same way.
Every criterion gets its own returned ID.

Record a bug that a role found on `main`, and a security finding (ADR-0059).
`found_at` is the time of `new` when `--set found_at=TIME` is not given.
A Bug takes `found_in=pr` or `found_in=main`.
A SecurityFinding takes only `severity`, `found_at`, `reference` and `--item`, and no text:

```bash
$ uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/plan.py --workspace PROFILE new bug --title "<short text>" --set found_in=main --item PLAN-STORY-<n>
$ uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/plan.py --workspace PROFILE new security-finding --set severity=medium --set reference=CWE-79 --item PLAN-STORY-<n>
```

Close a record with its evidence:

```bash
$ uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/plan.py --workspace PROFILE set PLAN-BUG-<n> closed_at <time> --approved-by <PR URL>
```

## Result handling

A successful command returns the value that the summary uses.
Mutations return a `record` and an `operation`; creation's assigned ID is `record.id`.
`show` returns the record directly.
Stored fields are under `fields`, and `effective_state` is the current blocker-derived state.
A nonzero exit means the requested operation did not complete; the command's error is the next action.
A failed creation has no assumed ID.
A failed status request has no assumed state.
A failed check leaves the run partial.
A warning is shown even when the command exits with 0.

Trace hashes, actual dates, derived progress, and claim times come from Plan code.
The Plan interface supplies the model checks that direct `bd` writes bypass.
