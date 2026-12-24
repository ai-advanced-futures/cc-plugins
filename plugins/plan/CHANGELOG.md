# Changelog

## 0.18.6

- Plugin scripts start in the plugin folder and work in the project folder.
  
  - A script stops with an error when it starts in the plugin folder and the shell gives no `PWD`.

## 0.18.5

- The limit of a backup push in the server form comes from the measured push time (PLAN-STORY-1288).
  It is 2 times the longest of the last 5 good pushes, and it doubles after each stop at the limit.
  It is never less than `PLAN_BACKUP_TIMEOUT`.
  A `backup` with no `--timeout` uses the same limit.
- The default of `PLAN_BACKUP_MAX_TIMEOUT` is 180 seconds in place of 90, so a write can wait longer for its push.
  A caller with a limit of 120 seconds can stop before a long push ends.
  Give such a call 300 seconds, or set `PLAN_BACKUP_MAX_TIMEOUT=90` to get the old maximum.
- `server stop` waits up to 180 seconds for a push that runs.
  `compact` with no `--timeout` holds the store lock for at most 620 seconds in place of 440.
- `backup.integrity` has the new keys `growth_seconds_per_day` and `days_left`.
  `slow_checks` counts only the stops at the largest limit.
- Plan warns when at most 7 days are left before a push takes 80 % of the largest limit.
  The warning names 2 steps: first a larger `PLAN_BACKUP_MAX_TIMEOUT`, then `compact`.
  `status ID`, `describe` and the push that completes a publication print it.

## 0.18.4

- `compact` works on a store in the server form: the refusal of that form ends (PLAN-STORY-1259, D-12751). The number of Dolt commits is a whole number in both forms, so the restore check and each re-run work with a running server. When a `server move` ends while `compact` waits for the store lock, the command exits 2 with `compact refused: the form of the store changed before the store lock; nothing changed`. The part of the hold limit of the store lock for the copy and the join is now 240 seconds, not 120, from a rehearsal on a copy of a store with 1.7 GB of Dolt data.
  
  New stop: while a `compact` run is not complete (the journal `.beads/plan-compact.json` is there, also after a stop), each read of a server store takes the store lock, so `list`, `show`, `ready` and the other reads wait while `compact` holds that lock, at most `PLAN_LOCK_TIMEOUT`. `list --no-lock` stops with exit 1 and `no read without the store lock: a compact run is not complete`. A caller of `list --no-lock` waits for the end of the run, or uses `list`.

## 0.18.3

- New option `list --no-lock`: `list` never takes the store lock. Where `list` takes the lock, the command stops with `no read without the store lock: <case>`. Without the option, `list` does not change (PLAN-STORY-1260).

## 0.18.2

A Plan write, also a heartbeat, holds the store lock for a shorter time in a large store: the view of the saved record now builds the record index 1 time, not 1 time for each linked record. The output does not change (PLAN-STORY-1271, PLAN-BUG-06).

## 0.18.1

Add the command `compact`: it makes the local Plan store smaller with `bd flatten`, and replaces `refs/dolt/data` with 1 forced Beads push (PLAN-STORY-1191). The old history stays in the backup as Dolt data, and the command proves that it is complete. `compact` refuses a store in the server form. Only the operator runs it, with `--actor agent:<prefix>-operator --confirm-replace-backup`, and only when `docs/adlc.md` names the operator for it. A copy of the store stays until a restore from the new backup gives the same data. Each try needs its own `TASK` of the orchestrator, also a try after a stop or a refusal. After a stop between the join and the end of the forced push, `backup` stops with a message that names `compact`, until a re-run completes that push. `compact` needs dolt 2.2.0 also for an embedded store.

## 0.18.0

Add the record types Bug (`PLAN-BUG-<n>`) and SecurityFinding (`PLAN-SECURITY-<n>`) (ADR-0059). `plan new bug` and `plan new security-finding` make a record with `found_at`, an optional `item` (a Story or a Feature), and `found_in` (`pr` or `main`) for a Bug or `severity` and an optional `reference` (`CWE-<n>`) for a SecurityFinding. `plan set ID closed_at TIME --approved-by EVIDENCE` closes a record. A SecurityFinding holds no free text: Plan writes its title, and refuses each other input with exit 2 before any store write. `ready` lists no record, `claim` and a state change with `status` refuse the 2 types, and no publisher sends them to the board, GitHub or Jira. A record ID in the body of a published work item stays plain text. This changes the GitHub render version, so the first `plan github due` after the update gives `full: render`, and the next GitHub publication is 1 full apply.

## 0.17.58

In the server form, the integrity check that Beads runs before a backup push now gets 80 % of the time limit of the push (36 of 45 seconds, 72 of 90), not the 30 seconds of Beads. Before, the automatic backup of a store with a longer check failed most of the time with `fsck did not complete within the configured timeout`. A check that reaches its limit now gives an error that names the cause, says that it does not show damage, and gives `backup --timeout SECONDS`. It also makes the limit of the next automatic push grow, as a time limit does. A good push that took more than 80 % of `PLAN_BACKUP_TIMEOUT` keeps the larger limit, and a second pass runs only when the time left is at least the time of the push before it. `backup pushes` gives the new count `check_limit`, and `failed` no longer counts these tries. `describe` and `status ID` give the new key `backup.integrity`, and `status ID` prints a warning on stderr when the check gets near the largest limit. A `BEADS_FSCK_TIMEOUT` in your environment still has no effect: set `PLAN_BACKUP_TIMEOUT`, `PLAN_BACKUP_MAX_TIMEOUT`, or `backup --timeout`.

## 0.17.57

Plan can publish the roadmap to a Jira project, next to the GitHub Project publication. The new command group `jira` has `credentials`, `discover`, `check`, `preview`, `candidates`, `apply` and `find`. A mapping file `.claude/plan-jira.json` in the source root says how a Milestone, an Epic, a Feature, a Story and a Task show in Jira: as an issue type, a release, a label, a checklist, or not at all. A Milestone can be an issue type that is the parent of the top issues below it, and `discover` lists each valid Milestone target in `milestone_options`. The credential is a 0600 JSON file outside the repository with `site`, `email` and `token`; Plan sends it only to that site and follows no redirect. Each issue holds the line `Plan item: <ID>` and the issue property `plan`, and each Plan record keeps its reference in `fields.jira`. A mapping file that changed after an approval stops a command that has `--mapping-hash`. Protected work is not published. An item that only a person can correct is listed in `held` and is no work for the next preview. The publication goes one way: a value that a person changes in Jira is a board change, and Plan writes it only with `--overwrite`. `describe` lists `jira` in `operations`. The GitHub publication does not change, and no run that works today has a new stop. See `references/cli.md`, "Jira publication".

## 0.17.56

The push log of the server form rotates `pushes.jsonl` only while a lock is held, marks the push that ends a `github apply` round as `round`, and logs a failed try before the upload. `cli.md` gives the part-push condition of `single-factory.md`.

## 0.17.55

A long `github apply` round pushes the backup 1 time at the end of a part when the last good push is older than 30 minutes, also after `github apply --item` with a write. Each push try writes 1 line to `plan-lock/pushes.jsonl`, and the new command `backup pushes [--hours N]` reports the tries, the times, and the store size.

## 0.17.54

`github apply` saves the due bindings of a part in 1 batch with `bd import --allow-stale`, so a part saves all its bindings with a fixed count of store calls and counts the batch as 1 write (PLAN-STORY-986). Before, each binding needed 2 or 3 store writes, and a part saved only about 26 bindings in its 30 s write window. A record with a drift or heal mark still goes alone. A stop inside the batch recovers at the next apply from the `binding_batch` checkpoint. A queue of an older Plan still works.

## 0.17.53

### Added

- `plan github sweep [--json]` reads the full board and compares each item with Plan (PLAN-STORY-989). It marks each item that differs (reason `sweep`) or that has no issue, card or milestone (reason `missing`), so `github due` gives it to the publisher. It finds a bound item by its saved issue number, also when a person made the issue, as `github apply` does. It takes no store lock and makes no GitHub write. It reads no board when the queue gives `full` or `stale`, when a full apply runs, or when fewer than 1000 GraphQL points are left.

### Changed

- `wanted.json` now holds the compare keys and the bound issue number of each item, and the board config. A `wanted.json` of an older build reads as `stale`, so the next `github due --rebuild` writes it again.
- A full `github apply` sets `active` in `published.json` until its final hold.

## 0.17.52

### Added

- `--claim-token-file PATH` (PLAN-STORY-1026). `claim` writes the claim token to a new 0600 file at PATH and prints no token. `heartbeat`, `release`, `status`, `set`, `body`, `link`, `unlink` and `accept-drift` read the token from the file. `show`, `list` and `ready` take the option and print no token. Plan refuses a symbolic link, a file that is not 0600 or that another user owns, and a missing folder. `--claim-token` and `--claim-token-file` together exit 2.

### Changed

- An argument error of `plan.py` goes through the scrub, and the scrub masks `--claim-token T` (space form) and a bare 32-hex token (PLAN-STORY-1027).
- Stop: Plan takes no abbreviation of a long option (`allow_abbrev=False`). A short form such as `--claim-t` or `--expected-rev` now exits 2 with `unrecognized arguments`. What you change: write the full option name, for example `--claim-token` or `--expected-revision`.

## 0.17.50

### Fixed

- The late busy text of `github apply --item` names its own retry: `workspace is busy after GitHub writes (N sent). Run github apply --item <ID> again.`, with the record ID and no fingerprint, because the item form takes no `--fingerprint` (PLAN-STORY-1023). The full and `--part` forms keep the fingerprint text.

## 0.17.49

### Changed

- The publication text finds the names of records and pages with 1 prefix tree, not with 1 alternative for each name (PLAN-STORY-919). On the data of the factory, the CPU of a preview and of the start read of each `github apply` goes from about 15 s to about 3 s. No result, write or error changes. When the tree does not compile, Plan uses the old pattern.
- `RENDER` is now `2`, because the render source changed (PLAN-STORY-988 decision 1). The rendered text is the same, but `github due` gives `full: render` once, until the next full `github apply`.
- What you change: nothing.

## 0.17.48

### Fixed

- A store hold of `github apply` that times out after GitHub writes of the same call stops with `workspace is busy after GitHub writes (N sent). Run github apply again with the same fingerprint.`, not with `no operation started` (PLAN-STORY-1019). A hold before the first GitHub write keeps the present text.

## 0.17.47

### Changed

- `github apply --item` names the failed item in its error reply, gives `gone` for a record that is not in the store, and `github due --rebuild` removes the marks of items that are not in the store (PLAN-STORY-1022).

## 0.17.46

### Added

- `github due [--rebuild]` lists the items whose wanted value changed since the last apply, with the reason `changed`, `new` or `mark`, parents first. It reads only the files of `<beads>/plan-github/` and takes no store lock. It gives `full: first`, `full: render` or `stale: true` when the files cannot give a list.
- `github mark ID... --reason TEXT` marks items as due. It maps each ID to the item ID of `wanted.json` (any case), and it refuses an unknown ID and marks nothing.
- `github apply --item` gives the outcome `same`, with no GitHub call, when the Plan side of the item did not change since the last apply and the item has no mark.

### Changed

- `github apply --item` with a used-up hour budget gives the outcome `hour-budget` with `next_at`, and exits 0. Before, it was an error.
- A board-only edit no longer shows in an item apply until a mark makes the item due.
- At its end, a full `github apply` writes `wanted.json` from a new store read in a short hold, so a Plan write made during the apply stays due.

## 0.17.45

### Fixed

- The native test fixtures stop each `dolt sql-server` that they start, also when a test or a fixture setup fails, and the native suite fails when a server of the run is left (PLAN-STORY-1015).

## 0.17.42

### Fixed

- The check read finds the Project card of an issue when the Project items list of GitHub does not show it yet: Plan reads the card from the issue (1 `PlanIssueCards` query for each group of 100 issues) and makes no second card. Before, the check of the earlier part failed with `Project field verification failed` while the list was late (PLAN-STORY-787).

### Changed

- The error of a board key names the key: `Project card verification failed` for the card, and `Project field <key> verification failed` for a field, for example `Project field Status verification failed`.

## 0.17.41

### Added

- `github preview --item ID` and `github apply --item ID [--overwrite KEY]` publish 1 item with 1 issue read, no board read (PLAN-STORY-987).

### Changed

- Each apply compares each key, except the state, the close reason and the Status, with the value that it published last. A value that a person changed on GitHub is a board change: the apply reports it in `board_changes` and does not write it. The full apply keeps the old `pushed_hash` of an item with a board change.
- What you change: read `board_changes` in the apply result. To write the Plan value over a board change, run `github apply --item ID --overwrite KEY`.

## 0.17.40

### Changed

- The scrub of the error text of a failed push and of a failed `bd` command also hides: the value of a `NAME: value` pair (a colon and 1 or more spaces or tabs), the rest of the line of a value of a name that holds `authorization`, `bearer` or `cookie`, a value of a name that holds `signature`, `jwt` or `bearer`, or `sig`, `pat` or `otp` as a whole part of the name, a Slack token, an `sk-ant-` key, an AWS key ID, and a private key block (`<private key>`) (PLAN-STORY-699, issue 3072).
- What you change: nothing. `name:value` with no space, `NAME = value`, `--password value`, a JSON pair and a bare `Bearer value` stay in the text.

## 0.17.37

### Fixed

- `github apply` caps the pending mark of a create at the machine clock, so a `Date` ahead inside the 1-day bound cannot hide the issue from the marker read and make a second issue (PLAN-STORY-698, issue 3069).
- A machine clock behind GitHub time now makes the marker read longer, and it can reach the stop of 100 pages where 0.17.33 read 1 page.
- A mark that 0.17.33 or earlier saved from a `Date` ahead stays in the store.

## 0.17.36

### Changed

- A read (`show`, `list`, `ready`, `status ID`, `history`) gives the claim token only to the actor that holds the claim, at the top level of the record. The events never show a token. A write result and a replay give `operation.result.claim_token` only to the holder of the current claim (PLAN-STORY-724).
- What you change: a station that reads its token after a restart passes `--actor <holder>` (or sets `PLAN_ACTOR`). A read with no actor no longer gives the token.
## 0.17.35

### Changed

- `github apply` makes its board read and its GitHub calls with no store lock. Only `plan-github.lock` in the Beads directory stays held for the full call. Each store write of apply (each checkpoint, each binding) takes its own short store lock and makes 1 Dolt commit. So a Plan write of another session no longer waits for a publication, and a binding keeps a Plan write that came during the apply (PLAN-STORY-985, ADR-0035 decisions 2 and 3).
- A `--part` call has no time budget. It ends at its write limit (`--max-writes`, default 40), at the pace of 400 writes for each hour, or at a rate limit. 1 binding counts as 1 write against the write limit.

### Stopped

- A second `github apply` or `github configure` during an apply stops with `workspace is busy; no operation started. No roadmap item changed. another github apply or github configure runs on this workspace; try again after it ends.` What you change: run it again after the first call ends.
- A recover, a new preview or a `github configure` that changes the active publication or the Project config while apply runs stops the apply at its next store write with `publication changed during apply; preview again before writing`. What you change: run `github preview` again, then apply with the new fingerprint.

## 0.17.33

### Fixed

- `migrate --apply` gives the title of each source record the 1 stored form of PLAN-STORY-957 before its first store write, and compares the store with that form. Since 0.17.22, the import refused each Product roadmap with 1 title that has 2 inner spaces, an end space, a tab or a newline (`import comparison failed; workspace remains inactive`). The source pages do not change (PLAN-STORY-997).
- A source title longer than 500 characters with no word end now refuses the import before any store write, so the workspace gets no `import_state`.
- What you change: nothing. Run again a `migrate --apply` that this error refused.
## 0.17.32

### Fixed

- `github apply` and a queue part (`--part`) save each title heal of the store (PLAN-STORY-958) before the first binding intent of the call. The heal keeps the revision and the fingerprint. Before, a call that stopped after the binding of a record with a heal and before the next checkpoint left a store that the next call refused with "publication binding differs from its recorded publisher intent; inspect before recovery" (PLAN-STORY-991).
- What you change: nothing. A store that plan 0.17.31 already stopped in that state stays a person step.

## 0.17.31

### Changed

- A record whose Beads copy differs from its Plan data stops only the calls of that record. `show`, `history`, `set`, `link`, `accept-drift`, `assign`, `status`, `claim`, `heartbeat` and `release` of that record refuse with the text of before. Each other call passes and writes 1 line `{"warning": "<ID>: native <field> differs from Plan data; ..."}` to stderr for each bad record. `ready` does not give a bad record. Before, 1 bad record stopped each call of the workspace (PLAN-STORY-959, the PLAN-CRITERION-245 outage).
- `check` gives 1 error line for each field of each bad record, and 1 warning `<ID>: title differs only in end whitespace; run recover` for each title that Beads trimmed.
- What you change: read stderr for the warnings. To repair a bad record, run `recover`.

### Stopped

- `status <ID> ready` and `status <ID> blocked` of a Story in `backlog` with 0 criterion items now stop with `a Story needs 1 or more criterion items before ready; add them with new AcceptanceCriterion`, and write nothing. Before, they promoted the Story. `release` and `claim` of a Story with 0 criteria still pass.
- What you change: before you promote a Story, add 1 or more criterion items with `new AcceptanceCriterion TITLE --item <Story ID>`. Stories that are already `ready` do not change.

## 0.17.30

### Fixed

- Each write gives a title 1 form before Plan saves it: Plan removes the whitespace at the 2 ends and changes each inner run of whitespace (also a tab and a newline) to 1 space. Plan writes the same text to Beads and to the Plan metadata, so a title with an end space no longer stops the workspace with "Beads read-back of title did not match". A title longer than 500 characters is cut at the last word end. With no word end in the first 500 characters, the write refuses and writes nothing (PLAN-STORY-957).
- What you change: nothing. A record with a title of the old form gets the new form at its next write. `recover` of a `pending` record with an end-space title now passes.

## 0.17.29

### Fixed

- The files of the Plan store server are now in the folder `.beads/plan-server/`: the record `record.json`, the log `server.log`, and the move journal `move.json`. The folder has mode 0700 and its own `.gitignore` with `*`, so `git status` does not list these files (PLAN-STORY-880). The next command moves `plan-server.json` and `plan-server.log` of an earlier Plan version into the folder. Plan still reads a journal `plan-move.json` at the top of the Beads directory.
- New stop: when `plan-server` in the Beads directory is a file or a symbolic link, or Plan cannot write the folder, a command that starts the store server stops with `the Plan store server did not start: Plan cannot make the folder plan-server in the Beads directory; remove a file or a symbolic link with that name, then run the command again`, and `server move` stops with `Plan cannot make the folder plan-server in the Beads directory; remove a file or a symbolic link with that name, then run server move again; nothing was moved`. What you change: remove the file or the symbolic link with that name, then run the command again.
- Update each session of the machine before `server move` or `server stop`, because an earlier Plan version does not see the new record or the new journal.
- To go back to an earlier version, run `server stop` with this version first. When `plan-server/move.json` is there, first run `server move` with this version, so that it rolls the stopped move back. Do not delete the folder `plan-server/`: it holds the server record and the server log.

## 0.17.28

A heartbeat or a save that changes no content does not change the publication fingerprint (PLAN-STORY-981).

- The source of `github preview` leaves out `claim.heartbeat_at` and `claim.lease_expires_at`, and the fingerprint uses the digest of each binding in place of the revision of each record. A lease renewal between 2 parts keeps the fingerprint, so the next part goes on. A claim, a release and each change that the board shows still change the fingerprint.
- New stop: the first `github apply` after the update refuses a fingerprint of 0.17.27 or earlier 1 time with `publication fingerprint changed; preview again before writing`, because the old checkpoint has no binding digests.
- What you change: run `github preview` again and apply its new fingerprint. The work that is done stays done.

## 0.17.27

### Changed

- In the server form, after an automatic backup push reaches its time limit, the next automatic push gets 2 times that limit, up to `PLAN_BACKUP_MAX_TIMEOUT` (default 90 seconds), and it runs with no pause. When a push at the largest limit reaches it, the pause applies as before. A good push sets the limit back to `PLAN_BACKUP_TIMEOUT`. The embedded form keeps its limit (PLAN-STORY-960).
- `describe` and `status ID` show `backup.missed`: the count of automatic pushes since the last good push that sent no data. With 3 or more, `status ID` and each write whose push sends no data give a warning on stderr that names the count, the last good push, and `backup --timeout SECONDS`.
- `server stop` waits for a running push for `PLAN_BACKUP_MAX_TIMEOUT`.
- What you change: nothing. To change the largest limit, set `PLAN_BACKUP_MAX_TIMEOUT`.

## 0.17.23

### Changed

- In the server form, `github preview` reads the store with no store lock, and its GitHub calls run after the store read, so a Plan write of another station does not wait for a preview. The store read tries again when the lock was held during it (a holder record, or a new line in `plan-lock/waits.jsonl`), and after `PLAN_READ_RETRY` seconds it reads in the lock. The holder of the store lock now appends its `took` line before it removes its holder record. The embedded form keeps the full preview in the lock (PLAN-STORY-982).
- What you change: nothing.

## 0.17.22

### Fixed

- When the only difference between the Beads copy and the Plan copy of a record is that Beads removed the whitespace at the 2 ends of the title, a read gives the record with the Beads title and writes nothing. `recover`, or the next write of the record, saves the Beads title in the Plan data and logs 1 `heal` event with the old and the new title. A record of the PLAN-CRITERION-245 outage form no longer needs a person with raw `bd` (PLAN-STORY-958). Each other difference still stops, as before.
- What you change: nothing. To repair such a record at once, run `recover`.

## 0.17.21

### Fixed

- `server move` saves the server form in `.beads/dolt/plan-store.json`, a file that git ignores. The tracked `.beads/metadata.json` stays in the embedded form, so `git status` stays clean and a fresh clone restores. A store that an earlier Plan moved changes at the next write. Plan stops when `dolt/` is there with no marker, so it never opens the old embedded data (PLAN-STORY-903).
- What you change: nothing for a normal store. When a command stops with `no server marker plan-store.json`, write `.beads/dolt/plan-store.json` (mode 0600) with the 3 keys that the error gives, and run the command again. Do not move `dolt/` away. After the change of a moved store, do not go back to Plan 0.17.16 or earlier.

## 0.17.20

The PRD source reads the entry files of `log/` (STORY-109).

- A snapshot of a PRD bundle adds the lines of the entry files in `log/` to the source log, and takes no entry file as a page. A bundle with no `log/` folder keeps its fingerprint.
- What you change: Update product and knowledge together, then reload each session. An older plugin gives errors on a bundle with a `log/` folder.

## 0.17.19

A binding-only part of `github apply` uses less CPU after the board read (PLAN-STORY-766).

- The part does not compute the published values a second time when it made no create and saved no binding, and it finds issues and records by index (D-10568). On the data of the factory, the CPU after the read of such a part goes from about 18 s to below 1 s, so the part makes its bindings before its deadline.
- No result, write or error changes.
- What you change: nothing.

## 0.17.17

The holder record of the store lock is git-ignored in a project that `bd init` made (PLAN-STORY-873).

- The holder record of the store lock moves to `plan-lock/holder.json` in the Beads directory, so git ignores it in a project that `bd init` made (PLAN-STORY-873, D-10256). A hold removes an old `plan-holder.json`.
- During an update, a waiter of the other Plan version can fail to name the holder. It says "Plan cannot name the holder.", or names a holder that stopped. The lock does not change.
- What you change: nothing.

## 0.17.16

### Fixed

- Use `AskUserQuestion` for planning interviews and standalone missing-input questions and confirmations. Existing defaults and unattended behavior stay unchanged.

## 0.17.15

`server move` and `backup --remote` accept a backup remote that is the git origin (PLAN-STORY-855 follow-up).

- bd 1.3.4 refuses `bd dolt remote add` for a URL that matches the git origin. The backup of Plan goes to `refs/dolt/data` of that origin by design (ADR-0020), so `server move` stopped with `refusing to add ... as a Dolt remote` and rolled back. Plan now passes `--allow-git-origin` when it adds the backup remote.
- The same refusal stopped the first `backup --remote origin` of a store that had no backup remote.
- What you change: after a move that stopped with this error, the store is still embedded and did not change, but the folder `.beads/plan-move` stays, and the next move refuses while it is there. Remove `.beads/plan-move`, then run `server move` again.

## 0.17.14

A read of the server form does not wait for the store lock (PLAN-STORY-851, D-10161 to D-10170).

- In the server form, `list`, `show`, `history`, `ready` and `check` read with no store lock when the server answers, its record has `auth: password`, the password file is there, and no move or unshare leftover is there. Each `bd` child of such a read gets `--readonly`. A read no longer waits for a write or its backup push.
- When such a read sees a write in the middle (a `pending` record, a native field or edge that differs, an invalid graph, an incomplete import, or an export and a list that disagree), it tries again after 0.2 seconds for `PLAN_READ_RETRY` seconds (0 to 60, default 5). Then it waits for the store lock and gives the result or the error of earlier versions. A store with a `pending` record that stays (a write that stopped) makes a read take up to `PLAN_READ_RETRY` seconds more than before; run `recover`.
- `check` now gives the errors of the store first, then the errors of the PRD traces. The strict check of the native fields now also runs when a trace has an error.
- `describe` and each write still wait for the store lock. The embedded form does not change.
- What you change: nothing. Set `PLAN_READ_RETRY=0` to make each read wait for the store lock, as in earlier versions.

## 0.17.13

New command `restore`: it makes the store of a new machine from the Plan backup on the Git remote (PLAN-STORY-856).

- `restore --beads-dir DIR --source-root ROOT [--timeout SECONDS]` reads `refs/dolt/data` of the backup remote (`sync.remote`, else `origin`), runs `bd bootstrap` under the store lock, attaches the 1 workspace control of the backup, and writes a new profile. Then it runs `list` and `check`.
- It never makes an empty store or a new workspace. It stops, and makes no store, when the remote has no `refs/dolt/data`, when it cannot read the remote, or when `bd bootstrap` would not sync from it.
- The result gives `backup.pushed_at` (the time of the last push that changed the backup) and `newest_event` (the newest write in the restored data).
- A server `metadata.json` in the clone becomes the embedded form before the first `bd` call. A stopped restore leaves `plan-restore.json`; the next `restore` rolls it back and starts again.
- It refuses a backup remote address that is empty or starts with `-`, and gives git each address after `--` (issue 3766). Set `sync.remote` or `origin` to a real address.
- What you change: use `restore` in place of `bd bootstrap` and `setup` for a restore. `setup` does not change.

## 0.17.10

Plan records each wait for the store lock, and a new command reports the waits (PLAN-STORY-867, D-10137, D-10138).

- Each call for the store lock appends 1 line to `plan-lock/waits.jsonl` (mode 0600) in the Beads directory. The folder has its own `.gitignore`. A failed write does not fail the command, and the busy text does not change. A holder renames a file of 1 MiB or more to `waits.jsonl.1`.
- New command: `lock waits [--hours N]`. It takes no lock and reads no store. It gives the waits, the busy refusals of each actor, and `starvation`.
- What you change: nothing.

## 0.17.7

In the server form, a write frees the store lock before its backup push, so the next station does not wait for the network (PLAN-STORY-853, D-10012 to D-10016, D-10024).

- The push runs after the store lock is free, under the new push lock `plan-push.lock` in the Beads directory. The command returns after its own push, and its result keeps the `backup` block.
- A write that finds the push lock busy makes no push. Its result has `pushed: false` and the error `push skipped: another backup push runs; it or a later push sends the data`. The data stays pending, and no failure is counted. The push that runs sees the new write and pushes 1 more time, or the next push sends it.
- The state file gets a hidden counter `generation` and the state lock `plan-state.lock`. A push clears `pending` only when no write came during the push.
- In the server form, the lock budget does not limit the push, and the call of `github apply` that completes the publication pushes as each other write does.
- New stop: `backup` in the server form waits for a push that runs, inside `--timeout`. When that push does not end in time, `backup` exits 1 with `another backup push runs; nothing was pushed; try again`. What you change: try again, or give a longer `--timeout`.
- New stop: `server stop` waits for a push that runs, at most `PLAN_BACKUP_TIMEOUT`. When that push does not end in time, it stops with `a backup push runs; the store server was not stopped; try again`, and the server keeps running. What you change: try again.
- New stop: a command that must restart an earlier store server (PLAN-STORY-869) does not wait for a backup push that runs. It stops with `a backup push runs; the store server was not restarted; try again`, and the server keeps running. A `backup` that waits during a restart pushes after the new server answers. What you change: try again.
- The embedded form does not change.

## 0.17.5

The store server accepts no connection from another local account (PLAN-STORY-869, security issue 3686, D-10065 to D-10070).

- The server user `root` has a random password. Plan keeps it in `plan-server.password` (mode 0600) in the `dolt` folder of the Beads directory, and gives it to `bd` in the environment. No output and no log holds it.
- After each start, Plan logs in as `root` with no password, on the socket and then on 127.0.0.1. When the server lets it in, Plan stops the server, and the command stops with `the Plan store server accepts the user root with no password; it was stopped; ...`. A login reply that Plan does not know also stops the server. A bad password file stops the command with `plan-server.password in the dolt folder of the Beads directory is not a Plan password; ...`. A server that answers on the socket with a record of another process stops the command with `a store server that Plan did not start answers on the socket; ...`.
- The first store command after the update restarts a server that an earlier Plan version started.
- An earlier Plan version gets `Access denied` on a store that this version started. Update Plan. To go back to an earlier version, run `server stop` with this version first, then remove `.doltcfg/privileges.db` and `plan-server.password` in the `dolt` folder.
- `server status` gives `auth` (`password`, `unchecked`, or `unknown`).
- What you change: nothing.

## 0.17.1

A `github apply` part in the create phase shows its progress, and it ends inside its lock time (PLAN-STORY-712, D-10027, D-10028).

- `items_left` now also counts the creates that are left, and the result has the new key `creates_left`. An item with no issue counts 2 times (its create and its other GitHub work), so `items_left` falls by 1 with each create. Before, it stayed the same for the full create phase. The start value of a round with creates is larger than before.
- A part that made an issue or a milestone makes its second full board read (the read after creates) only when that read can end before the part deadline. Else the part ends, and the next part reads the new issues at its start. Before, the part that made the last creates of a round read the whole board 2 times, about 225 seconds with a board read of 100 seconds, more than the lock budget of 220 seconds.
- What you change: nothing. A script that compares `items_left` across Plan versions sees a larger start value in a round with creates.

## 0.17.0

Plan can use a local Beads server store, and `server move` moves an embedded store to it with no lost work (PLAN-STORY-855).

- Plan reads the store form from `metadata.json`: `embedded` works as before, and `server` is new. A server store needs dolt 2.2.0 and `lsof`. With another dolt version or no dolt, a command on a server store stops with `Plan requires dolt 2.2.0 for a server store`, and it changes nothing.
- Each store command on a server store starts the server when its socket does not answer. The server is `dolt sql-server` on the socket `plan-dolt.sock` in the Beads directory, in its own session, with a TCP port on 127.0.0.1 only. Plan checks the listen address with `lsof` and the file modes, and stops a server that fails a check.
- New commands: `server status`, `server stop`, and `server move [--timeout SECONDS]`. `describe` gives a `store` block.
- `server move` keeps each record, the history, and the HEAD commit, so the next push to `refs/dolt/data` is a fast-forward. Plan passes no force option to a push.
- A stopped move leaves `plan-move.json`. Each command except `server move` then stops; `server move` rolls the store back to the embedded form.
- Use a server store only on a machine where only the user account of the operator logs in: the server has the user `root` with no password on 127.0.0.1.
- What you change: nothing for an embedded store. To move, install dolt 2.2.0, stop the team, and run `server move` (`references/single-factory.md`, "Move to the server form").

## 0.16.2

The busy refusal names the holder of the store lock and gives a time to try again (PLAN-STORY-854, D-9978 to D-9981).

- The text: `workspace is busy; no operation started. No roadmap item changed.`, then 1 sentence that names the holder (the command words, with its actor when the command gave `--actor`; `a human actor` for a `human:` actor), or a queue of commands, or a stopped command that a `bd` or `git` process still holds, or `Plan cannot name the holder.`. Then `Try again after HH:MM:SSZ (in N s).` and the hint `Run lsof on the file plan.lock in the Beads directory to find the process.`. The text has no pid and no path.
- A holder writes the record `plan-holder.json` (mode 0600) in the Beads directory while it holds the store lock, and removes it at the end. A failed record write does not fail the command.
- What you change: nothing. A script that matched the full old text must match only its first sentence, `workspace is busy; no operation started`.

## 0.16.1

The part deadline of `github apply` starts after the start read, and the default lock wait goes to 240 seconds (PLAN-STORY-805, D-9924).

- The deadline of a `--part` call with a full board read is the later of 90 seconds from its start (`PART_SECONDS`) and 30 seconds after the start read (`WRITE_WINDOW`). On a live board whose read takes 86 to 111 seconds, a part now makes up to its write limit (10 for `sofa-publish`), not 1 or 2 writes. A queue part does not change.
- The default lock wait (`PLAN_LOCK_TIMEOUT`) goes from 120 to 240 seconds, and the lock budget from 100 to 220 seconds. A part holds the store lock for about its read plus 30 seconds, so a short command of another session no longer stops with `workspace is busy` while a part runs.
- What you change: nothing. To keep the old wait, set `PLAN_LOCK_TIMEOUT=120`.

## 0.16.0

The test router (`tests/CLAUDE.md`) moves their long reference text into reference files beside them. No behavior changes.

## 0.15.0

A minor step: a `github apply` round with many bindings left needs fewer parts, and it has 1 more part at its end (the last check).

- A `--part` call that stops on time (`part-limit`) in its binding loop saves the due bindings that it did not save in its checkpoint, under `binding_queue`, with its fingerprint (PLAN-STORY-754).
- The next `--part` call with the same fingerprint, no pending or refused create and no `unverified` key is a queue part. It checks the writer with the `PlanRights` query alone, makes no full board read and no GitHub write, and saves the bindings of the queue in the time budget of the part: about 20 bindings in 90 seconds on the fake clock of the tests (4.5 seconds for each binding), where a part with a full board read saved 3 or 4. The real time is evidence from the next large round. It returns `complete: false`, `writes: 0`, `stopped: part-limit`, and `items_left` and `bindings_left` equal to the entries left.
- The part that saves the last entry returns `bindings_left: 0` and `complete: false`. The next part is a full part: it reads the board, writes a card again when a person changed it during the queue parts, and returns `complete: true`.
- A Plan edit (also a claim or a heartbeat) gives a full part, which reads the board and refuses the old fingerprint as before. A fingerprint that is not the one of the checkpoint, with the same source, is refused with no board read. A full part drops the queue after its fingerprint check. An apply with no `--part` ignores the queue.

## 0.14.0

A minor step: a github apply part that does not complete the publication makes no backup push where 0.13.0 pushed, and the call that completes it can take up to about 55 seconds more (a lock wait of 10 seconds and a push of 45 seconds at most).

- A `github apply` call that ends with `complete: false` (`stopped` with `part-limit`, `hour-budget` or `rate-limit`, with or without `--part`) makes no backup push. It saves `pending: true`, and its `backup` block has `pushed: false` and an error that starts with `push skipped: a github apply part`. It starts no pause after failed pushes (PLAN-STORY-752, D-9643).
- The `github apply` call that ends with `complete: true` makes no push inside its apply lock. After it frees the lock, it waits 0.25 seconds, so that a session that waits for the lock gets it first, waits at most 10 seconds for the store lock, and pushes 1 time in that new lock with the full push limit (45 seconds by default). The pause after failed pushes applies to this push (D-9644, D-9648).
- The round push never fails the apply. A busy lock gives `push skipped: the store lock stayed busy for 10 seconds after the last part` and writes no state file, so a good push of another session stays recorded. A failed push gives only the `backup` block and the warning line. The result, the publication record and the exit code of the apply do not change.

## 0.13.0

- Plan explains PRD concepts and other references in plain English in all user-facing text, including published GitHub issue and board text. Only Milestones, Features, and Stories show IDs, each with its English title.
- Saved references and internal helper results keep the actual source IDs, paths, and hashes. Questions and saved prose do not expose those IDs. GitHub's hidden publication markers and existing bindings stay intact.
- Publication reads the PRD to describe source references and includes that evidence in its preview fingerprint. A changed source needs a fresh accepted preview, including after a partial publication.
- Publication uses Mistune to read Markdown. It preserves external link destinations, ordinary project files, and code contents, including code in quotes and lists. It resolves reference-style source links, complete imported Run IDs, relative PRD links, and bare source filenames. Markdown formatting can change; stored bodies stay unchanged. HTML text and links follow the display rule; HTML code keeps its contents. Issue titles remain plain text. Ordinary-word aliases stay as English words in prose. Source paths resolve as whole paths, and imported headings keep one title.
- Publication resolves escaped source IDs and sibling filenames. It keeps brackets in titles from breaking links. Bare source filenames must match one page, and parent-relative paths into PRD folders identify PRD sources.
- Publication reads references across text formatting and supports lowercase source aliases. It keeps footnotes and HTML code contents. Requirement lists escape source titles, and an unclosed HTML source link stops publication before a write.
- Publication keeps unrelated text formatting when it replaces a split reference. Comments cannot hide a visible reference. URL text keeps its characters, encoded source paths resolve, and work IDs use the same case lookup as Plan.
- Publication reads titles as plain text and shares Markdown definitions between descriptions and bodies. Existing PRD indexes have readable names and enter the preview evidence. Character references follow Markdown rules, external destinations receive one decode, and HTML text tags cannot hide references.
- Publication reads bare URLs before Markdown formatting. Source destinations resolve with fragments, query strings, and dot segments. External destinations remain unchanged.
- Ordinary source aliases resolve in link destinations without changing prose. Web addresses that start with `www.` keep their text. Braces remain outside source paths, and malformed external links do not cause source parsing errors.
- Inline HTML source labels keep literal punctuation. Repository-root PRD paths and ordinary Plan aliases resolve. References split across external link labels become readable text, and the links keep their destinations.
- Math expressions keep their contents, and independent footnotes use distinct keys. HTML anchors preserve complete references and external destinations. Plan aliases follow Plan's case lookup. Imported headings keep one readable title.
- Adjacent source paths resolve separately. Generated footnotes avoid definitions in human text outside the managed section. Literal dollar signs in source labels do not become math.
- Email addresses keep their text and literal punctuation. Unused aliases do not stop publication or replace actual item IDs. Missing PRD links remain source references after normalization. Human text outside the managed section can still use external link definitions from Plan text. A local source link in that text stops publication until it has an external destination.
- Publication stops for a missing or ambiguous source that Plan data or the PRD names (a trace, a link, a path with a PRD prefix or `../`), and for a title that cannot describe the reference without a cycle. The error names the record and the reference. An ID that no Plan record, PRD page or alias holds (for example `RUN-01` or `MILESTONE-1` in an example) and a bare path such as `questions/QUESTION-06.md` in prose or code stay text.
- Publication reads a text of 100 KB in linear time. A run of `|`, `&#` or `../` took minutes in the store lock before (issue 3088). An email local part of more than 64 characters, a URL scheme of more than 31 characters and a run of more than 16 `../` steps are not read as one reference.
- A minor step: publication needs the PRD bundle. Earlier versions could publish without that evidence.

## 0.12.0

The wait after a rate limit of `github apply` is in GitHub time (PLAN-STORY-648).

A minor step: a new stop of a run that works today. With a machine clock less than 30 seconds ahead of GitHub, a GitHub wait a little more than 60 seconds was shorter on the machine clock, so apply waited and ran the call again. Now the call ends with `rate-limit`.

- The wait: the `retry-after` seconds, else `x-ratelimit-reset` minus GitHub time now, plus 30 seconds, else 60 seconds. GitHub time now is the newest valid `Date` of the call plus the seconds that passed on this machine since that reply. The machine clock is used only when no reply of the call has a valid `Date`.
- 1 method, `Gh.rate_wait`, computes the wait when the retry of a call, the retry of a refused create, and `next_at` use it.
- `next_at` of a call that ends with `rate-limit` is a UTC time on the clock of this machine: the machine time at the end of the call plus the wait. `references/cli.md` says that a caller on the same machine compares it with its own clock.

## 0.11.1

The error scrub removes a secret pair and a user and password with no scheme (PLAN-STORY-691, issue 3026).

- The scrub replaces the value of a `NAME=value` pair whose name holds `pass`, `pwd`, `secret`, `token`, `key`, `cred`, `auth`, `cookie` or `session` (any case) with `<secret>`, and keeps the name. A name with no such word stays.
- The scrub replaces the user and password of an address with no scheme (`root:pw@tcp(host)/db`) with `<credentials>@`.
- The text of a failed `bd` command is scrubbed before its cut at 1200 characters, so the cut cannot split a secret from the form that the scrub finds. Other paths stay in the error line.
- Forms that stay out: a pair with a space around `=`, a `name: value` pair, a JSON pair, an option with a space, a header, a password with `/` or a space, and a user with no colon.

## 0.11.0

`github apply` takes a `Date` header only when it is within 1 day of the machine clock, so a far-future `Date` cannot make a duplicate issue (PLAN-STORY-650, issue 2852).

A minor step: a machine clock that is more than 1 day off GitHub time now gets the marker read with no time stop, which can reach the stop of 100 pages where 0.10.0 read 1 page.

- The bound and the bad `Date`: a `Date` that is more than 86,400 seconds (1 day) ahead of the machine wall clock or behind it is a bad `Date`. The newest earlier `Date` of the call in the bound gives the mark. When there is none, the mark is null, and the marker read has no time stop (at most 100 pages).
- The saved mark: the marker read treats a pending mark that is more than 1 day ahead of the machine clock as null. Plan 0.10.0 and earlier can have saved such a mark from a far `Date`.
- The limit: a `Date` that does not come from the clock of GitHub (a proxy, a wrong `GH_HOST` server) and is more than 120 seconds ahead of it, but within the bound, still makes the mark late. Apply can then make a second issue, and the call ends with "issue binding and markers are ambiguous". `references/cli.md` names this limit.

## 0.10.0

A part of `github apply` checks the writes of the earlier part (PLAN-STORY-676, issue 2971).

A new stop of a run that works today: a part that returned `complete: false` with `stopped: part-limit` can now end with a verification error. So this is a minor step.

- A call that ends before its check read saves, under `unverified` in its checkpoint, the digests of the keys of each item whose writes it sent completely.
- The start read of the next call checks each saved key 1 time. When the board shows the value from before the write, the call ends with the verification error of 0.6.2 and sends no write. When the board shows another value (a person's edit, or a value that GitHub changed), the call writes the Plan value again and saves the key again. A call that starts its own check read removes the saved keys.
- The check read, the saved keys and the check of the earlier part use 1 view of the values (`_view`), with the texts and the order of 0.6.2.
- 2 more tests keep the close reason compare of the check read (issue 3021).

## 0.9.0

`check` gives no false milestone warning, and `accept-drift` records the accept of a reviewed requirement drift (PLAN-STORY-620, D-9107, D-9239).

A minor step: `link` refuses a call that works on the version before, and `accept-drift` is a new command.

- The milestone compare of `check`: a bare ID (`MILESTONE-03`) and a `/milestones/` path of the same milestone are 1 milestone, so a Story under a parent with the same milestone gives no "milestone differs from its parent" warning. A Story with another milestone, or with none, still gives it. The stored values do not change.
- `accept-drift ID TARGET --actor ACTOR [--approved-by REF]` stores the hash of now in the trace whose PRD page changed. The history event `accept-drift` keeps the actor, the approval, the page and both hashes. A `human:` actor needs no approval. An `agent:` actor needs `--approved-by` with a hitl card link or a D-id. The automatic backup push follows it, as it follows `link`.
- `link ID traces TARGET` refuses a page that the item already traces with another hash, and its message names `accept-drift`. A re-link with the same hash works. Unlink, then link, still replaces a trace with no approval: this 2-call path stays (D-9293, D-9300), and `references/cli.md` says so.
- `check` gives no drift warning for an item whose state is `cancelled`. The state is read at each run, so an item that leaves `cancelled` shows its drift again. `done` and `released` keep the warning, and a missing page is an error in each state.

## 0.8.0

The automatic backup push holds the store lock for at most the lock budget, backs off after failed pushes, and keeps a scrubbed error (PLAN-STORY-675, D-9251).

A minor step: an automatic push can be skipped where 0.7.0 ran it, a status read has 1 more key, and `backup` has 1 more option.

- The lock budget: a content write and its automatic push hold the store lock for at most `PLAN_LOCK_TIMEOUT` minus 20 seconds (100 seconds by default). The push gets the time that is left, at most `PLAN_BACKUP_TIMEOUT`. With less than 10 seconds left, Plan makes no Dolt commit and no push, and the data stays pending. A skip is not a failed push: it starts no pause, and its warning on stderr starts with `backup push skipped` (a failed push gives `backup push failed`). The error in the result starts with `push skipped:` as before.
- The pause after failed pushes in a row doubles: 60, 120, 240, 480, 960, 1920, then 3600 seconds. `PLAN_BACKUP_RETRY` sets the first pause, and `0` sets no pause. A good push ends the series. A state file of 0.7.0 with a failed push counts as 1 failure. The count stops at 64 (and the doubling at 12 steps), so a long outage or a state file with a huge count never makes a write raise an error (issue 3010).
- A push that reaches its time limit gives the cause from Plan: `push reached its time limit of N seconds` (whole seconds), the time of the last good push, and the hint `backup --timeout SECONDS`. `bd` writes no text before the stop, so no `bd` text is lost.
- The error text of a push, in `last_error`, in the result of a write and in the error line of `plan.py`, has no user and password of a URL, no GitHub token, and no home path. The 2 places that keep a text (`last_error` and the result of a write) also remove each other absolute path. The error line of `plan.py` keeps a path outside the home folder, because it can name the file to fix.
- Security (issues 2994 to 2997 and 3010): a `last_error` that an older push saved is scrubbed at read; the `url` of a good manual `backup` has no password (a plain ssh user such as `git@host` stays); the scrub takes linear time on a long text; the user part of a URL ends at the last `@` before the first `/`, so a password with a raw `@` is hidden. A password with a raw `/` or a space stays a known limit.
- `status ID` has the `backup` block of `describe` when the profile has a `backup` block. The result of a write whose push failed or was skipped has `pending` and `last_push_at`.
- `backup --timeout SECONDS` (1 to 3600) sets the limit of 1 manual push, with no lock budget. Use it to send a backlog that an automatic push cannot send, because a push that stops at its limit sends nothing. `--timeout` with `--auto` is refused.

## 0.7.0

The final part of `github apply` ends in a time budget, makes 1 Dolt commit, and frees the lock (PLAN-STORY-674).

A new stop of a run that works today: a `--part` call that ended with `complete: true` on 0.6.2 can now end with `complete: false` and `stopped: part-limit`. So this is a minor step.

- The part budget: with `--part`, `apply` starts no write and no binding after 90 seconds from its start (`PART_SECONDS`). A binding starts only when the longest binding of the call can still end inside the budget. The first write or the first binding of a call always starts, so each part makes progress. The stop word is `part-limit`, so `sofa-publish` needs no change.
- The check read is not made again in a call with no GitHub write: that call uses its start read as the check read. A part that has only bindings left reads the board 1 time, not 2 times.
- On a large board, a part that sends a GitHub write leaves the check read to the next part, because the check read does not fit in the budget. Such a part returns `bindings_left: null`.
- 1 checkpoint for each binding of the check read, not 2. The recovery of a stopped binding is the same.
- 1 Dolt commit for each apply, not 1 commit for each store write. The writes stay in the Dolt working set until the lock ends. A call that ends with an error also commits. A stop (an interrupt) makes no commit, and the next commit of any Plan command records the writes. A failed commit is a warning: the output gets `store_commit` and stderr gets a warning, and the exit code does not change.
- The record `last` of a part that ends with `complete: false` has the key `complete: false`. The replay check reads only a complete record, so a record of 0.6.2 with no `complete` key replays as before.
- The result gets the new key `bindings_left`, and `progress` gets the key `bindings`. `items_left` now also counts the bindings that the check read found.
- Limit: on a large board, a part that sends a GitHub write makes no check read, so a write that GitHub takes and does not keep gives no verification error (issue 2971). The sign is `items_left` that does not fall across parts with writes.

## 0.6.2

The board read and the marker read count a marker only in an item that the configured writer made (issue 2901).

A patch step: it adds no stop to a run that works on 0.6.1, and it removes 3 stops that an item of another account gave.

- The 2 reads that match a marker are the board read (at the start of `preview` and `apply`) and the marker read (the read back after a failed reply, the retry after a rate limit, and the resolve of a prior create). Each now knows the account that made each issue and milestone: GraphQL `author { login __typename }` and REST `user.login` for an issue, and REST `creator.login` for a milestone. GraphQL gives the login of a GitHub App with no `[bot]` and the type `Bot`, so the code adds `[bot]` for a `Bot`. The compare with the configured writer is exact, as the viewer check of `apply`.
- An item of another account that holds the marker is skipped: apply does not bind it, does not count it for the 1-match rule, and does not stop for it. The check also covers the legacy marker `<!-- okf: <path> -->`. An account that GitHub does not give (a deleted account) is not the writer.
- A bound issue keeps its binding with no author check, because a binding is a saved Plan decision. So an imported issue that a person made keeps its binding.
- The 3 stops that go: "issue binding and markers are ambiguous" for a bound record and a foreign issue with its marker, "duplicate issue markers" for a foreign issue with the marker 2 times, and "a prior create has an unknown outcome" for a foreign issue and the own issue in the wait.
- Limit: a migration that changes the writer must bind each issue of the old writer first. The marker in an issue of the old writer with no binding no longer counts, so apply creates a new issue.
- A marker in an issue that a person made, with no binding, is no longer adopted. Apply creates an issue of the writer.
- Each issue and milestone of the snapshot has the new key `author`, so a preview of 0.6.1 has a fingerprint that 0.6.2 does not give. Apply of that fingerprint ends with "publication fingerprint changed; preview again before writing". `sofa-publish step` makes a new preview before each part, so it is not affected.

## 0.6.1

After a stopped create, the next apply resolves the unknown outcome with the marker read, so a stop by the caller does not need a person.

A patch step: it removes a case that ended the call, and adds none to a run that works on 0.6.0. A resolving apply waits at most 30 seconds, inside the time limit of the caller.

- A create can end with no reply: the caller stops Plan during the create, or GitHub gives a failed reply and the read back finds no issue. The next apply used to end with "a prior create has an unknown outcome; inspect GitHub before recovery". Now it settles the create. When the board read at the start of the call finds the issue with the marker, apply binds it. Else apply waits until 30 seconds have passed since the start of the call (GitHub ends each request after 10 seconds), and then makes the marker read. It binds the 1 issue (or milestone) that holds the marker, or it creates the issue 1 time when no issue holds it. The wait uses a clock that a change of the machine time does not move, so a machine clock that is set back does not make the wait longer (issue 2900).
- The cases that still end the call keep the old text, with the cause in parentheses after it: more than 1 issue holds the marker, the issue list has more than 100 pages, or the list is invalid. In these cases apply creates nothing, and a person must act. A rate limit of the marker read ends the call with `stopped: rate-limit` and `next_at`, and the next call reads again.
- A failed reply from GitHub still ends its own call with "create outcome is unknown; no duplicate create will be retried". A caller such as `sofa-publish` still sees `unknown-create` for that call, and a person is still told. The next apply then resolves the create. Only a stop by the caller needs no person.
- `recover` does not change: it does not read GitHub. After a stop, run `recover`, and then the next apply.

## 0.6.0

A Plan call that its caller stops leaves no `bd` write that can run beside a `recover`.

A minor step: after a stopped backup push, the next Plan call can be refused with `workspace is busy` where 0.5.1 ran it. A `git` process that `bd` started in flight at the stop holds the store lock until it ends. A call that waits `PLAN_LOCK_TIMEOUT` (120 seconds) for the lock is refused with `workspace is busy; no operation started` and changes nothing. Run it again. `lsof <Beads directory>/plan.lock` names the holder.

- The error `workspace is busy; no operation started` now ends with a fixed hint: the store lock is held by another process; run `lsof` on the file `plan.lock` in the Beads directory to find it. The first sentence is the same as before. The hint holds no path and no pid (issue 2890).
- The `bd` commands of the backup push (`dolt remote list`, `dolt remote add`, `diff`, `dolt commit` and `dolt push`) now stay in the process group of Plan. A stop of that group (the time limit of `sofa_plan.run`, or a Ctrl-C in a terminal) now also stops `bd`. The own time limit of these commands also stops each process below `bd`, also a `git` process that has its own session.
- Each `bd` child of a command that holds the store lock now holds the lock too. A `SIGKILL` to the group of Plan, or to the Plan process alone, no longer frees the lock while a `bd` or a `git` of that command still runs. A `recover` can then not write beside a push that was stopped.
- A normal end, and each unwind, still free the lock at once for each holder.
- A stopped backup push leaves no incomplete Plan write, because the push changes no record. The `recover` after it has nothing to finish.

## 0.5.1

A Plan call that its caller stops leaves no `gh` process that can still write to the board.

- The `gh` child of a GitHub call now stays in the process group of Plan. A stop of that group (the time limit of `sofa_plan.run`, or a Ctrl-C in a terminal) now also stops `gh`. A `SIGINT` to the Plan process alone also stops `gh`. A `SIGTERM` or a `SIGKILL` to the Plan process alone does not: this is a stated limit.
- The own time limit of a `gh` call now also stops a process below `gh` that left the group.
- `bd` and `git` do not change: they keep their own session.

## 0.5.0

A refused issue create finds the issue that GitHub made when the machine clock differs from GitHub time.

A minor step: in a call with no valid `Date`, a repository with more than 10,000 issues and pull requests makes the marker read reach the limit of 100 pages. The create then stops with "create outcome is unknown; no duplicate create will be retried" where 0.4.0 created it again.

- The pending mark of a create now uses the `Date` header of the GitHub replies, plus the seconds that passed on this machine since that reply. A machine clock that is more than 120 seconds ahead of GitHub time or behind it no longer gives a second issue and the stop "issue binding and markers are ambiguous".
- With no valid `Date` in the call, the marker read has no time stop. It reads the whole issue list, at most 100 pages.
- The saved field `pending_at` keeps its name. It holds GitHub epoch seconds, or `null`.

## 0.4.0

`plan github apply` paces its writes, reads the board once, and reports the real GitHub error.

A minor step: a run with no `--part` now exits 1 when it stops at the hour budget (400 writes in 60 minutes), at a second rate-limit refusal, or at a rate-limit wait of more than 60 seconds. It prints the result JSON with `complete: false`. Run apply again with the same fingerprint, or pass `--part`.

- Each GitHub error now has a kind: `rate-limit`, `secondary-rate-limit`, `timeout`, `http`, `graphql`, `network` or `other`. The message holds the kind, the HTTP status and the `retry-after` seconds. It holds no text of GitHub.
- Apply keeps 1 second between 2 writes and sends at most 400 writes in 3,600 seconds. The start times are saved in the workspace between calls.
- A rate-limit refusal waits up to 60 seconds and runs the call 1 more time. A create that is refused is checked by its marker before apply creates it again.
- A paged GraphQL read gives the cards of the board. It replaces `gh project item-list`, so the date values now match the board and the cap of 1,000 cards is gone.
- A new card is filled with the item ID that the add returns. Apply reads the full board at most 4 times in 1 call, and 1 more time when a create fails and apply checks for the issue.
- New options `--part` and `--max-writes N` (1 to 400, default 40) send 1 part of the writes and save a checkpoint. The result has `complete`, `items_left`, `stopped` and `next_at`.

## 0.3.1

The default time limit of one backup push (`PLAN_BACKUP_TIMEOUT`) is 45 seconds, not 15.

A patch step: the change sets 1 default value.

- A push of a 762-record store to GitHub took about 10 seconds (measured on 2026-11-16). A limit of 15 seconds left too small a margin, and a push that reaches the limit is a failed push.
- The limit stays below the 120-second wait for the store lock.

## 0.3.0

A repository has one factory on one machine. This release removes shared mode. It is a breaking change.

### Removed
- Shared mode: the `plan-coordination` Git gate, the journal `plan-shared-attempt.json`, the baseline file `plan-shared-baseline.json`, and the shared recovery.
- The commands `share` and `sync`, the options `setup --shared` and `setup --remote`, and the option `recover --previous-writer-stopped`.
- The skill `/plan:sync`.
- The keys `shared`, `distributed_claims`, and `automatic_publish` of `describe`.
- The reference `references/sharing.md`. `references/single-factory.md` replaces it.

### Added
- `unshare`: the migration from shared mode. It converts a shared profile and its store to local, with no network call. It keeps `workspace_id`, `control_id`, and each record. Each other command on a shared profile stops with an error that names `unshare`. Run it one time.
- `backup` and `backup --remote NAME`: one push. It commits pending Dolt changes and pushes the Plan data to `refs/dolt/data` of one Git remote. To restore, run `bd bootstrap` and then `setup`.
- `backup --remote NAME --auto on|off`: it saves the block `backup` (`remote`, `auto`) in the profile. With `auto` on, Plan pushes after each content write: `new`, `set`, `body`, `link`, `unlink`, `assign`, `status`, `migrate --apply`, `github configure`, `github apply`, and a `recover` that repairs a record. No push follows a claim command or a read.
- A failed push does not fail the write. The result gets `backup: {pushed: false, error}`, stderr gets one warning line, and the state file beside the profile records `pending` and `last_error`. The next push sends all the data. `PLAN_BACKUP_TIMEOUT` sets the time limit of one push (default 15 seconds).
- `describe` shows `backup`: `remote`, `auto`, `pending`, `last_push_at`, `last_error`.
- `PLAN_LOCK_TIMEOUT` sets the wait of a command for the store lock in seconds.
- After a failed push, Plan makes no automatic push for 60 seconds (`PLAN_BACKUP_RETRY`). A write in that time is saved and gets `pushed: false` with `push skipped`. With a remote that did not answer and no pause, 11 of 21 parallel commands stopped with `workspace is busy`.
- `unshare` makes the remote of the shared block the backup remote, with `auto` on.

### Changed
- `recover` repairs only a record with an incomplete write or a changed native field or link. Before, it wrote each record again. `recovered` lists only the repaired IDs.
- `check` reads the store one time, not two times. A write that does not change the links of a record reads those links one time, not two times.
- Each result keeps the key `saved` with the value `local`.
- A command waits 120 seconds for the store lock, not 20 seconds. With 20 seconds, 3 of 8 parallel writes on a store of 762 records stopped with `workspace is busy`.

### Not changed
- Claims, `github configure`, `github preview`, and `github apply` work as before. `github apply` still refuses a `gh` login that is not the configured writer.
- An actor name can be `agent:<station>` or `agent:<instance>.<station>`.
