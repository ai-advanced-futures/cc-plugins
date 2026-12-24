# One factory on one machine

A repository has one Plan workspace on one machine. Many sessions on that machine can use the workspace at the same time. Plan has no mode for writers on two or more machines.

## Sessions and claims

Each Plan command takes the file lock `plan.lock` in the Beads directory. The lock lets one command read or write the store at a time. A command waits for the lock for 240 seconds at most (D-9924). Set `PLAN_LOCK_TIMEOUT=120` to keep the wait of Plan 0.16.0 and earlier. `PLAN_LOCK_TIMEOUT` sets another wait in seconds. A command that cannot get the lock in that time stops with `workspace is busy` and changes nothing. Run the command again. The 1 exception is `github apply` after it sent GitHub writes: a later store hold of the same call stops with `workspace is busy after GitHub writes`, and the writes stay on GitHub. Run `github apply` again with the same fingerprint, or `github apply --item <ID>` again for the item form (`cli.md`, "Late busy"). Each `bd` child of a command holds the lock too. When a caller stops a command with no time to end it (for example, `SIGKILL` to its process group), the lock stays held until each `bd` and `git` process of that command ends. `lsof <Beads directory>/plan.lock` names those processes. The error `workspace is busy` says that no roadmap item changed, names the command that holds the lock (and its station when the command gave an actor), or says that a queue of commands or a stopped command holds it, and gives a time to try again. It ends with the `lsof` hint. A write in the server form frees `plan.lock` before its push. Its push holds `plan-push.lock`, so only 1 backup push runs at a time.

On a store of some hundred records, one command holds the lock for 3 to 5 seconds. Thus parallel commands of 8 sessions wait in a line for about 30 seconds. Each call for the lock writes 1 line in `plan-lock/waits.jsonl` in the Beads directory. `lock waits` shows the waits, the busy refusals of each actor, and `starvation: true` when a call waited while 5 or more later calls got the lock, or stopped busy after a later call got the lock.

A claim gives one session the right to work on one item. `claim` returns a `claim_token`. The session renews the lease with `heartbeat` and gives the item back with `release`. A second session cannot claim an item that has a live claim. After the lease ends, `expire` removes the claim.

The profile stays on the machine. A worktree uses the profile of the main checkout, not a second store in the worktree.

All writers use Plan. A raw `bd` write does not do the checks of Plan.

## A command that stopped

If a write command stops before it completes, the record keeps the mark `pending`, and each other command on the workspace stops with an error that names `recover`. Run `recover`. It completes each incomplete write and restores each native field or link that differs from the Plan data. The result lists the IDs that it repaired in `recovered`.

## Backup

The backup is a push of the Plan data to the ref `refs/dolt/data` of one Git remote. Plan has no backup on a schedule. It pushes after each content write.

### Set the backup remote

```bash
$ uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/plan.py --workspace PROFILE backup --remote NAME --auto on
```

This command saves the block `"backup": {"remote": "NAME", "auto": true}` in the profile. It makes no push. `--auto off` stops the automatic push and keeps the remote. If Beads has no remote with that name, Plan adds it with the address of the Git remote `NAME` of the source root.

### Automatic push

With `auto` on, Plan commits and pushes after each successful write of one of these commands:

- `new`, `set`, `body`, `link`, `unlink`, `assign`, and `status` with a new state
- `migrate --apply`
- `github configure`, and `github apply` when the call completes the publication (see "A `github apply` round")
- `recover`, when it repairs a record

No push follows `claim`, `heartbeat`, `release`, `expire`, a read command, or a replay of an earlier request. The push runs inside the store lock, because `bd` lets only 1 process use the store at a time: a push outside the lock makes the next command wait inside `bd`, past its own limit. A write and its push hold the lock for at most the lock budget, `PLAN_LOCK_TIMEOUT` minus 20 seconds (100 by default). The push gets the time that is left, at most the limit below. With less than 10 seconds left, Plan skips the push, the data stays pending, and the error starts with `push skipped: the write held the store lock`. The result of the write gets `"backup": {"pushed": true, "remote": "NAME"}`.

In the server form, the push runs after the store lock is free, under the push lock `plan-push.lock`, and the command returns after its own push. The lock budget does not limit it. A write that finds the push lock busy makes no push: its error is `push skipped: another backup push runs; it or a later push sends the data`. The push that runs sends the data of that write, or the next push does.

With `auto` off, or with no backup remote, Plan makes no push and gives no warning.

#### A `github apply` round

A `github apply` call that does not complete the publication (`complete: false`, with or without `--part`) makes no push: the data stays `pending`, and the `backup` block has `pushed: false` and an error that starts with `push skipped: a github apply part`. The call that completes the publication frees the apply lock, waits 0.25 seconds, waits at most 10 seconds for the store lock, and then pushes with the full push limit in that new lock. The pause after failed pushes applies to this push. A busy lock (`push skipped: the store lock stayed busy`) or a failed push does not change the result or the exit code of the apply. In the server form, the call that completes the publication pushes as each other write does, after the store lock is free, with no new store lock.

The part push (PLAN-STORY-759): a `github apply` call that ends with no complete publication, also `github apply --item` with a write, pushes 1 time at its end, after its last store hold, when the data is pending and the last good push is older than 30 minutes, is in the future, or is not there. A long board round thus pushes about 1 time each 30 minutes. The part push uses the push path of the form: in the server form, after the store lock, under `plan-push.lock`, with the limit of each automatic push (45 seconds, 90 after a time-limit failure); in the embedded form, in a new store lock, as the round push. The pause, a busy push lock and a busy store lock are skips, and the data stays pending. A failed part push does not change the result or the exit code of the apply. An apply that stops with an error makes no part push. Run `backup pushes` to see the time and the store size of each push try.

### A push that fails

A failed push does not fail, block, or undo the write. The exit code and the result are those of the write. Plan adds `"backup": {"pushed": false, "remote": "NAME", "error": "TEXT"}` to the result and prints one warning line on stderr. The state file beside the profile (`local.backup.json` for the profile `local.json`) records `pending: true` and `last_error`.

The error text has no user and password of a URL, no user and password of an address with no scheme (`root:pw@tcp(host)/db` becomes `<credentials>@tcp(host)/db`), no private key block (it becomes `<private key>`), no value of a `NAME=value` or `NAME: value` pair (a colon and 1 or more spaces or tabs) whose name holds `pass`, `pwd`, `secret`, `token`, `key`, `cred`, `auth`, `cookie`, `session`, `signature`, `jwt` or `bearer` in any case, or `sig`, `pat` or `otp` as a whole part of the name (the value becomes `<secret>`; for a name that holds `authorization`, `bearer` or `cookie`, the rest of the line), no GitHub or Slack token, `sk-ant-` key or AWS key ID (each becomes `<token>`), and no absolute path: the home path becomes `~`, another path becomes `<path>`. The text of a failed `bd` command in the error line of `plan.py` has the same scrub, except that it keeps a path that is not in the home folder. At the time limit, `bd` gives no text, so the error is the cause from Plan: `push reached its time limit of N seconds` (whole seconds), the time of the last good push, and the hint `backup --timeout SECONDS`. When the integrity check reaches its limit, the error is also the cause from Plan: `the integrity check of Beads reached its limit of N seconds, so nothing was pushed; this does not show damage in the store`, the time of the last good push, and the hint to run `backup --timeout SECONDS` with more than the limit of that push (with `SOFA_PLAN_TIMEOUT` above it, when `sofa-plan` runs the command). In the server form, when the limit of that push was the largest limit or more, the text also gives the 2 steps of the warning of `backup.integrity`, below.

After a failed push, Plan makes no automatic push for a pause. The pause is 60 seconds after 1 failure, and it doubles after each failure in a row, up to 1 hour (60, 120, 240, 480, 960, 1920, 3600 seconds). `PLAN_BACKUP_RETRY` sets the first pause in seconds, and `0` sets no pause. The count of failures stops at 64, so the pause stays at 1 hour and no write fails for a long outage. A good push, automatic or manual, ends the series. A content write in the pause is saved and gets `pushed: false` with an error that starts with `push skipped`, and its warning on stderr says `backup push skipped` (a failed push says `backup push failed`). The pause is necessary because the store lock is held during a push: without the pause, a remote that does not answer makes each write wait for the full time limit, and the sessions behind it stop with `workspace is busy`. A manual push has no pause. The pause also applies in the server form, because each command waits for its own push.

In the server form, the limit of a push comes from the measured push time (PLAN-STORY-1288). The base is 2 times the longest of the last 5 good pushes in the push log (`backup pushes`). It is never less than `PLAN_BACKUP_TIMEOUT`, and never more than the largest limit `PLAN_BACKUP_MAX_TIMEOUT` (default 180 seconds; a value from `PLAN_BACKUP_TIMEOUT` to 3600; each other value gives the larger of 180 and `PLAN_BACKUP_TIMEOUT`). With no good push in the log, or with a log that Plan cannot read, the base is `PLAN_BACKUP_TIMEOUT`.

A push of the server form that reaches its time limit is not only a failed push: the next automatic push gets 2 times that limit, with no pause, up to the largest limit. With no good push in the log and the default values, the limits are 45, 90 and then 180 seconds. When a push at the largest limit reaches it, the pause applies: when the base is already the largest limit, the pause starts at the first stop. Each good push sets the limit back to the base. A failure that is not a time limit keeps the usual pause. The 2 variables come from the process that pushes. The embedded form keeps its limit and its pause (PLAN-STORY-960).

A write in the server form does not hold the store lock during its push, but its caller waits for the push. 180 seconds leave 2 minutes of the default `SOFA_PLAN_TIMEOUT` (300 seconds) for the lock wait and the write. A caller with a smaller limit, for example a Bash call of 2 minutes, can stop during a long push. It then sees its own time limit in place of the result: the write is saved, a second call with the same request ID is a replay, and the next command counts the push as missed. With a large store, give the call 300 seconds, or set `PLAN_BACKUP_MAX_TIMEOUT=90`.

In the server form, `bd` reads the full store before each push and checks that it has no damage. The check gets 80 % of the time limit of the push, in whole seconds and at least 1 second, and the rest is for the upload (36 of 45 seconds, 144 of 180). Plan gives this limit to `bd` in `BEADS_FSCK_TIMEOUT`, so a value of your environment has no effect. A check that reaches its limit pushes nothing, and it does not show damage. It makes the limit of the next automatic push grow as a time limit does. When the check finds damage, the push fails, the limit does not grow, and the pause applies (PLAN-STORY-1183).

`backup.missed` counts the automatic pushes since the last good push that sent no data: a failed push, a pause skip, a busy round push while the data is pending, and a push that a stop from outside ended. A busy push lock and a `github apply` part do not count, because another push or the last part sends the data. A good push sets it to 0. The count has no upper limit. With 3 or more, `status ID` and each write whose push sends no data print a warning on stderr: `N backup pushes in a row sent no data; the last good push: T; run backup --timeout SECONDS (with SOFA_PLAN_TIMEOUT above it)`. The exit code does not change.

The next push, automatic after the pause or manual, sends all the data and clears `pending`. Thus no retry is necessary for the failed push. A push clears `pending` only when no write came during the push. Else the holder of the push lock pushes 1 more time inside its time limit, when the time left is at least 10 seconds and at least the time of the push before it, or it leaves `pending` set for the next push. `describe` shows the state in `backup`: `remote`, `auto`, `pending`, `last_push_at`, `last_error`, `missed`, and `integrity`. `status ID` also shows the `backup` block when the profile has one, so a stale backup is visible: `pending: true` and an old `last_push_at`.

`backup.integrity` shows how near the integrity check is to its limit. It has `bytes` (the size of the data that the check reads), `last_seconds` and `median_seconds` (the time of the last good push and the median of the last 10 good pushes), `limit_seconds` (`PLAN_BACKUP_MAX_TIMEOUT`), `slow_checks` (how many of the last 10 pushes stopped in the check at a limit of `limit_seconds` or more), `growth_seconds_per_day` (the growth of the push time in the last 7 days), and `days_left` (the days before a push takes 80 % of `limit_seconds` at that growth; 0 when it takes that much now). A time is that of the full push, because `bd` does not give the time of the check alone. A value that Plan cannot read is `null`. In the embedded form, and in a profile with no `backup` block, `integrity` is `null`. `growth_seconds_per_day` needs 2 days with 5 or more good pushes each, and it counts only the pushes after the last time that the store became more than 25 % smaller. `days_left` is `null` when the push time does not grow. It is an estimate: a sudden load of the machine gives no warning before it.

Plan prints a warning on stderr when `days_left` is 7 or less, when the median is more than 60 % of `limit_seconds`, or when `slow_checks` is 1 or more. The warning gives each cause that is true, and then 2 steps: first set a larger `PLAN_BACKUP_MAX_TIMEOUT` in each session that writes, with `SOFA_PLAN_TIMEOUT` at least 2 minutes above it. When that is not sufficient, make the store smaller with `compact`, in a pause of all Plan commands (see `compact` in `cli.md`). `status ID`, `describe`, and the good push of a call that completes a publication (the kind `round`) print it. A good push of another write prints none. The exit code does not change (PLAN-STORY-1288).

In the embedded form, 1 push has a time limit of 45 seconds, which is below the lock budget of 220 seconds and the 240-second wait of another session for the store lock. `PLAN_BACKUP_TIMEOUT` sets another limit in seconds. The lock budget limits it more for a long write. The push at the end of a `github apply` round has a lock of its own, so the time of the apply does not limit it. A push that reaches the limit is a failed push. The store lock is held during the push. In the server form, the store lock is not held: the time limit is for all the passes of 1 push phase, and the lock budget does not limit it. At the limit, Plan stops the push, and the push of the server stops with it.

### Manual push

`backup` pushes one time to the backup remote of the profile. `backup --remote NAME` pushes one time to that remote and does not change the profile. The manual push also reads `refs/dolt/data` from the remote and returns that commit in `data_commit`. A failed manual push gives exit code 1. `backup --timeout SECONDS` sets the limit of this 1 push (1 to 3600 seconds), with no lock budget. With no `--timeout`, the limit in the server form is the base of the automatic push, and in the embedded form it is `PLAN_BACKUP_TIMEOUT`. In the server form, the integrity check gets 80 % of it. Use it to send a backlog that an automatic push cannot send in its limit, because a push that stops at its limit sends nothing. Run it when the other sessions can wait: they wait up to `PLAN_LOCK_TIMEOUT`, then stop with `workspace is busy; no operation started`. A wrapper with its own time limit (for example `sofa-plan`, with `SOFA_PLAN_TIMEOUT`, 300 seconds by default) must get a limit above `SECONDS`, because a stop of the wrapper ends the push with no data sent. In the server form, a manual push first waits for a push that runs, inside its time limit. When that push does not end in time, `backup` exits 1 with `another backup push runs; nothing was pushed; try again`, and the data stays pending. Run it again.

### Transport

Plan does not force a push. It ignores the session rules `url.<base>.insteadOf` and `url.<base>.pushInsteadOf`, so the address that Beads saved stays valid. It keeps the session credentials. Beads 1.3.4 can replace `refs/heads/__dolt_remote_info__` on the remote during a push. The repository must permit the two refs. A push changes no source branch.

Do not use `bd backup` for this: it writes to a folder or to DoltHub, not to the Git remote.

## Restore

Restore puts the data of the last backup on a machine that has no Beads directory. Records that were written after the last backup are lost.

1. Clone the source repository (with its tracked `.beads` folder) from the remote that holds `refs/dolt/data`, so that this remote is `origin` of the clone.
2. Run `restore --beads-dir DIR --source-root ROOT` with a new profile path. It runs `bd bootstrap` under the store lock, keeps the `workspace_id` of the backup, and runs `list` and `check`.
3. Read `backup.pushed_at` and `newest_event`: each Plan write after `newest_event` on the old machine is lost.
4. Run `backup --remote NAME --auto on`, because a new profile has no `backup` block and the automatic push is off.

`bd bootstrap` reads only `origin`, or the address in the Beads setting `sync.remote`. Thus a backup to a remote with another name needs that remote as `origin` of the clone for the restore.

If step 2 gives an error that names `unshare`, the backup holds data from shared mode. The store and the profile stay. Run `unshare`, then run `list` and `check`.

A restore gives an embedded store. Run `server move` after it.

`restore` refuses a remote with no `refs/dolt/data`, a remote that it cannot read, and a Beads directory that already has a store (use `setup` for that). A stopped `restore` leaves `plan-restore.json`; run `restore` again.

## Move to the server form

A server store can take a write while a push runs in later releases. The server listens on a Unix socket and on a TCP port of 127.0.0.1. Its user `root` has a random password. Plan keeps the password in `plan-server.password` (mode 0600) in the `dolt` folder of the Beads directory, and gives it to `bd` in the environment. So a process of another user account cannot log in. A process of your user account can read the file. Do not copy, show, or commit the file.

Use a server store only on a machine where only the user account of the operator logs in, and where no service of another account that is not trusted runs.

1. Install dolt 2.2.0, and make it the `dolt` on `PATH`, or set `PLAN_DOLT` to its path. Plan installs nothing. Check it with `dolt version`.
2. Stop the team, so that no session waits for the long lock.
3. Run `server move --timeout 1800`. For a large store, also give the outer limit of your wrapper, for example `SOFA_PLAN_TIMEOUT=7200`.
4. Run `list` and `check`, then start the team.

The move makes a backup of the embedded store in `plan-move/` of the Beads directory, restores it into a staging server store, and compares each record, the saved remotes, the HEAD commit, and `git status` of the source root. Only then does it switch: it writes the server marker `plan-store.json` into the data, and moves the data to `dolt/`. It does not change the tracked `.beads/metadata.json`. When the profile has a backup remote, the move then pushes. A failed push does not undo the move: run `backup` again.

Plan keeps the files of the server in the folder `plan-server/` of the Beads directory: the record `record.json`, the log `server.log`, and the move journal `move.json`. The folder has its own `.gitignore`, so git does not list these files. Do not delete the folder `plan-server/`.

The move never changes `embeddeddolt/`. After 1 week of good work, delete `embeddeddolt/` and `plan-move/`. Plan does not delete them. The move needs about 3 times the store size on the disk.

When a command stops with `no server marker plan-store.json`, write `.beads/dolt/plan-store.json` (mode 0600) with the 3 keys that the error gives, and run the command again. Do not move `dolt/` away: the embedded store then gives the data of the time before the move.

A store that Plan 0.17.16 or earlier moved changes to the marker at the next write. Do not go back to Plan 0.17.16 or earlier after that change: an older Plan reads the embedded form from `metadata.json` and opens the old `embeddeddolt/` data.

If a move stops before its end, each command stops with `a store move stopped before its end`. Run `server move` again: it rolls the store back to the embedded form. Then run `server move` one more time.

In the server form, `list`, `show`, `history`, `ready` and `check` read with no store lock when the server answers. When such a read sees a write in the middle, it tries again for `PLAN_READ_RETRY` seconds (default 5), and then waits for the store lock. `describe` and each write still wait for the store lock. Set `PLAN_READ_RETRY=0` to make each read wait for the store lock, as in earlier versions.

`server status` shows the server state, pid, port, and listen addresses, and starts nothing. `server stop` stops the server under the store lock. The next store command starts it again, also after a reboot.

Recover a lost password: when `plan-server.password` is lost, Plan makes a new password at the next start. When the server refuses the password in the file, run `server stop`, remove `plan-server.password` from the `dolt` folder, and run the command again. Plan then makes a new `.doltcfg/privileges.db`, so each user that you added by hand is lost.

## Migrate from shared mode with `unshare`

Plan 0.2 had a shared mode for two or more machines. Plan 0.3.0 removed it. Each command on a shared profile stops with an error that names `unshare`.

Run `unshare` one time on the machine that keeps the factory:

```bash
$ uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/plan.py --workspace PROFILE unshare
```

`unshare` does these steps and makes no network call:

1. It sets the workspace control in the store to schema 1 and removes its `sharing` block.
2. It writes the profile as schema 1, without the `sharing` block. The remote of the `sharing` block becomes the backup remote, with the automatic push on (`backup` in `changed`).
3. It deletes `plan-shared-attempt.json` and `plan-shared-baseline.json` from the Beads directory.

It keeps `workspace_id`, `control_id`, and each Plan record. The result lists the changed parts in `changed`. A second run changes nothing and gives an empty `changed` list. If a run stops between steps, run it again.

`unshare` does not delete the branch `plan-coordination` on the Git remote. Plan does not read that branch. An operator can delete it.

After `unshare`, run `describe`, `list`, and `check`. The first content write then pushes the data to the backup remote. To prevent that push, run `backup --auto off` first. Stop Plan on each other machine and delete the profile there.

## GitHub Projects

The board is a published view of Plan. One configured GitHub account, the writer, publishes it through `gh`. Apply compares the login that `gh` uses with the configured writer and refuses a different login. Thus a session with the credentials of a person cannot publish in place of the factory account.

Preview binds the source and the intended changes to a fingerprint. Apply keeps the existing bindings and records its progress. GitHub and Beads do not share a transaction: a partial publication stays partial until a checked retry completes it. After an ordinary Plan edit during a partial publication, get and accept a new preview. Apply keeps the earlier bindings and the uncertain creates while it publishes the current source. A binding intent from an older client without history evidence needs its exact before or after state; later edits to that intent stay blocked for inspection. Do not create a second issue because an earlier response was lost. A large publication runs in parts: `github apply --part` sends at most 40 writes (`--max-writes N` changes the limit), and the result says `complete: false` and `next_at` while work is left. Run it again with the same fingerprint, after `next_at`.

Publication does not pull issue state, assignees, or claims into Plan. Text that a person wrote outside a managed issue section stays unchanged.
