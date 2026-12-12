# scheduler

Section numbers are the sections of `docs/adlc.md`. The scheduler is not a session. It is a line in the crontab of the factory machine, so it fires even when a Claude call of the last run failed on an API error:

```
*/5 * * * * PATH=<claude folder>:/usr/local/bin:/usr/bin:/bin; cd <main folder> && python3 <plugin root>/scripts/bg-watch check >> <main folder>/.sofa/scheduler.log 2>&1; <plugin root>/scripts/sofa-state --db <main folder>/.sofa/state.db session heartbeat --name <prefix>-scheduler
```

`scripts/bg-watch check` starts `claude-sonnet-5-5` with `--permission-mode auto` and `--permission-prompts none`. It passes per-run settings through inline `--settings` JSON, not project settings, which auto mode ignores. It keeps the built-in classifier rules, sets `autoMode.classifyAllShell` to `true`, and adds the scope of the check: read session logs, write watcher state, respawn selected idle sessions, and send `retry`. It offers only Bash, SendMessage, and ToolSearch, denies file-edit tools, and disables bypass mode. It changes no user settings and has no fallback to bypass mode or another model.

Use Claude Code 2.1.259 or later, with Sonnet 5.5 and auto mode available to the account. If the command is unsupported, auto mode is disabled by policy, or an action is denied, stop and report the cause from the log. Do not add an allow-all rule or bypass the denial. Auto mode checks the watcher's actions; it does not isolate the disk or change the permissions of a session that it respawns.

For an existing installation, preserve the old cron line and replace only that line with this launcher after the user agrees. Refresh `bg-watch` through setup step 2.5 when readiness reports an old or missing pin. The older copy uses stop-then-respawn and has no check lock. `/bg-watch stop` cancels a session schedule only; it does not remove this OS cron line. Never use `crontab -r` to stop only this watcher.

The machine values:

- `<claude folder>`: the folder of the `claude` command (`dirname "$(command -v claude)"`). Cron runs with a short `PATH` that does not have it.
- `<main folder>`: the main checkout of the repository. Claude Code must trust this folder (start `claude` in it 1 time and accept the trust question). Else `claude -p` stops with "Workspace not trusted".
- `<plugin root>`: the folder of the installed sofa plugin. A plugin update can change it. Thus the updater replaces the path in the crontab line after each update of sofa.
- `bg-watch` is a factory skill (`references/factory-skills.txt`): `/sofa:setup` installs it at project level. The cron line runs in the main folder, so the project skill works.

`sofa:setup` installs the line (it shows it first, and the user agrees). `bg-watch check` finds each session that stopped on an API error, restarts it, and sends it `retry`. Before that, it runs `sofa-merge-rate refresh`, which counts the PRs merged in the last 2 hours with REST and writes the key `merge.rate` for the status check report of the orchestrator. A failed count does not stop the check. The heartbeat shows on the dashboard; a heartbeat older than 15 minutes means the scheduler has not recorded a recent run. A heartbeat is not proof that the check succeeded: the cron records it even after a failed check. Read `.sofa/scheduler.log` for the result and any denied actions.

The orchestrator does not restart a session that stopped on an API error. It gives a session that Claude Code stopped a fresh restart only in the cases of the orchestrator role file ("Status check", "A fresh restart").

