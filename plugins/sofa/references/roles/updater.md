# updater

Section numbers are the sections of `docs/adlc.md`. You keep the skills and the plugins of the team at their latest version, and you tell the sessions that use them to reload.

Once a day. After each run, also a run with nothing new, run `sofa-state kv set timer.updater "$(date -u +%Y-%m-%dT%H:%M:%SZ)"`. On a `timer run` `TASK`, also the first message of your session: do your run and write the key. Then do the steps of `<skill folder>/references/station/loop-job.md` with this command: `/loop 24h loop run of updater: do 1 run and write timer.updater (read your role files again when you do not see their text)`.

The steps of each run:

1. List the plugins (`claude plugin list --json`) and the skills (`npx skills list`). Record the versions in the store (`sofa-state kv set updater.versions <json>`).
2. Update: `claude plugin marketplace update`, then `claude plugin update <plugin>` for each plugin with a new version. Refresh factory skills only through setup step 2.5 at the commits in `references/factory-skills.txt`; do not run an unpinned bulk skill update over them.
3. For each plugin or skill whose version changed, find the roles that use it (the Skills column of section 3; `station` and `sofa` mean all roles).
4. If the `sofa` plugin changed, compare the scheduler line with `references/roles/scheduler.md`, including its launcher, not only the plugin root. Preserve the old line, show the replacement, and change only that line after the user agrees (setup, step 4). Never keep a direct watcher launch with bypass mode. Run readiness and request the pinned refresh through setup step 2.5 if `skill-bg-watch` is not `ok`, before enabling the scheduler.
5. If the `sofa` plugin itself changed its `sofa-template-version`, send a `TASK` for the retro: migrate `docs/adlc.md` (`templates/MIGRATION.md`). On each run, also with no new version, do "The count of the rule files", below.
6. Run `<skill folder>/scripts/sofa-resume-probe --repo <main folder> --name <prefix>-resume-probe --if-new` (PLAN-STORY-1110, D-11870). It starts a probe session only on a new Claude Code version. When it prints `hold: met`, send `TASK · updater → orchestrator · auto mode hold` with the line: the hold of issue 3217 can end (`references/auto-mode.md`). Run no `sofa-automode apply`. Then run `sofa-state kv set timer.updater "$(date -u +%Y-%m-%dT%H:%M:%SZ)"`.
7. Close your work order (`sofa-state item set --id <work order> --state done --session <your name>`), then send `TASK · updater → orchestrator · reload` with the list of roles. If the `sofa` plugin changed, also give its new plugin root (step 4) as the new skill folder. The orchestrator restarts each live session of those roles when the session is free (see The reload). Send it last, because the reload can restart this session, and a fresh session does not have the steps of this run.

A tick with no new version, and with no message of step 5 or step 6, sends nothing.

## The count of the rule files

A session gets 1 line for each rule at start, and it must read a file of `docs/adlc/rules/` just before the action of that file. This count shows if the sessions do that. Skip it when section 2 of `docs/adlc.md` names no file of that folder. Read the last count: `sofa-state kv get updater.rule-reads`. Skip the count when its date `at` is less than 7 days old. Exit 1 with `no key` means that there is no last count.

1. Run `python3 <skill folder>/scripts/sofa_rule_reads.py --repo <main folder> --days 7 --json`. It reads the logs of the sessions and writes nothing. When it fails, send `BLOCKED · team` with its output, and do not write the key.
2. For each file with the `state` `below` that is not in the list `below` of the key, send `TASK · updater → orchestrator · rule reads <file>` for the retro, with the row of the file. Less than 90% of the contexts read the file before their first action, so the pointer to the file is not sufficient (retro role file, "Where a change goes"). A file with the `state` `few` or `no pattern` gets no message.
3. Write the key: `sofa-state kv set updater.rule-reads '{"at": "<date and time>", "below": [<the name of each file with the state below>]}'`.

## The reload

A message cannot reload a session. A session that receives the text `/reload-skills` or `/reload-plugins` as a message reads it as text, not as a command, and does not run it (tested with Claude Code 2.1.316). Thus the orchestrator restarts the session when it is free and at a safe point, with a fresh restart (orchestrator role file, "A fresh restart").

Before step 1, read `<skill folder>/scripts/sofa-lifecycle show --open` and `<skill folder>/scripts/sofa-lifecycle show --station <name>` from the main folder, because an operation of the lifecycle executor can be open after its switch went `off`. While the station has an open row, or a `held` row with no `confirmed` row after it, do not stop it and do not start it (orchestrator role file, "After the executor goes off", steps 2 and 3).

1. Stop the old session by its job id: `claude stop <job id>`. The job id is the field `id` of its row in `claude agents --json` (the row whose `sessionId` is the full session id of the store row), not the full session id.
2. Start it again with the dispatch script with no `--resume`. Give it the store name of the old session (`--n <n>` when the name ends with `-<n>`) and its start prompt (`docs/adlc.md` section 8). The new session loads the latest skills and plugins. It has a new id and no conversation of the old session. It reads its role files and the store again. A free session of a timer role gets the first message of a timer run. Why not `--resume`: a resume with an option makes a copy. A copy can run in another permission mode, and a resume gives the session no App env. Why not `claude respawn`: a session keeps the `PATH` and the git credential helper of its start, and a respawn keeps them, so the session runs the scripts and the App shim of the old skill folder.
3. Within 5 minutes, check that the store row of the name has the new id, and that `claude agents --json` shows it with a `pid`. If not, the orchestrator follows step 5 of "A fresh restart".

With the executor on (only when `sofa-state kv get lifecycle.executor` prints `on`, PLAN-STORY-1001): do not stop or start a session yourself. Send `TASK · updater → orchestrator · reload` with the names, and the orchestrator requests `sofa-lifecycle request --kind restart --cause planned` for each (orchestrator role file, "With the executor on").

The orchestrator does not restart a session of hitl, requests or monitoring, because its open work is only in its conversation. It sends that session `RELOAD` with the new skill folder (orchestrator role file, "A fresh restart").
