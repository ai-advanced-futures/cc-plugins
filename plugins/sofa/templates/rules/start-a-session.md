# Before you start, restart or stop a session (orchestrator, updater)

This file has the full text of section 8 and of the text about the columns of section 3 of `docs/adlc.md`. Read it in full before you start, restart or stop a session of the team. A section number, and a rule number with no other name, is one of `docs/adlc.md`. When the section or the line there names a file, that file has the text.

## The columns of the roles table (section 3)

Tiers: orchestrator is `always`, because it starts the team. requests is `always`, because a human can write a request at any time. hitl is `always`, because a human can answer a card or the digest at any time. chat-connector is `always` when Slack is set up (section 1 `Slack` is a channel; a missing token does not change this) or Teams or the generic adapter is set up (`sofa-chat show` prints `"teams": true` or `"generic": true`), because a human can write in a chat at any time. With none of them, the orchestrator does not start it. monitoring is `on demand`, but the orchestrator starts it with the team when section 1 `Environments` names logs or metrics, because a problem can start before the first feature. board-writer is `on demand`, but the orchestrator starts it only while the kv value `board.live.url` is set, and ends it when the value is cleared, because it writes the live artifact of the Board and has no other job. Each other role is `on demand`: the orchestrator starts it at its trigger.

Compact at: the size of the context window at which the session compacts its conversation by itself (`--autocompact`, section 8). The value comes from the model: `400k` for Opus, `300k` for Sonnet, `200k` for Haiku. A new row, or a row that changes its model, takes the value of its model.

Output style: a built-in style of Claude Code, passed with `--settings '{"outputStyle":"<style>"}'`. The names are `Proactive`, `Concise`, `Explanatory` and `Learning`, case-sensitive.

Scheduler: the row gives the model and the effort of `scripts/bg-watch check`, which the system cron starts. It is not a team session, so it has no `Compact at`, `Output style` or `Count` value. `—` in its `Effort` cell means that the launcher passes no `--effort`: Claude Code uses its default effort, or the effort of a user setting.

Colour: the session colour of each role is in `<skill folder>/references/colours.md`. A row in `docs/adlc/colours.md` (the retro writes it) wins for its role.

## Start commands (section 8)

The `sofa:start` skill starts the orchestrator. The orchestrator starts each other session with the dispatch script of the plugin, from the main folder:

```
<skill folder>/scripts/dispatch.sh --adlc docs/adlc.md --role <role> [--n <n>] --prompt-file <file>
```

The script reads the row of the role in section 3 and the `Permission mode` row of section 1, and runs:

```
claude --bg -n <prefix>-<role>[-n] --model <model> [--effort <effort>] --autocompact <compact at> --settings '{"outputStyle":"<output style>"}' --permission-mode <permission mode> "<start prompt>"
```

It prints the session id and the name. The orchestrator gives each session a name that no other session of this repository has, live or stopped (`claude agents --json --all`). The first session of a role has no number. The next sessions take the lowest free number, from `-2`.

Exception, a fresh restart: when the orchestrator stops a session and starts a fresh session in its place (not `--resume`), the fresh session takes the store name of the stopped session (its row in `sofa-state session list`), not the next number. This holds for each restart of a session. The restarts are the reload, a change of section 3, the colour, a failed identity check, and a session that Claude Code stopped. The orchestrator runs `dispatch.sh` with the `--n` of that store name (no `--n` for a name with no number), so a fresh `<prefix>-hitl` stays `<prefix>-hitl`, not `<prefix>-hitl-2`. The fresh session writes its new id on the store row of that name with `sofa-state session upsert` (station skill, step 3), so no store row keeps the id of the stopped session. The orchestrator stops the old session before it starts the fresh one, and it does not resume the old id again. Why: the orchestrator finds each session by the id on its store row. Claude Code can change the list name of a session, so the store row gives the name, not the list.

A live session does not change its model, effort, compact value or output style after `RELOAD`. If section 3 changes one of them, restart each session of that role when it has no work. The colour of each role is in `<skill folder>/references/colours.md`, not in this file. The orchestrator restarts a session that does not have the colour of its role (orchestrator role file, "Status check").

A session also keeps the `PATH` and the git credential helper of its start, with the skill folder of that time. `RELOAD` and `claude respawn` keep them as they are. So after a sofa update that changes the skill folder, the orchestrator does a fresh restart of each session when it has no work (the paragraph "Exception, a fresh restart"), not a respawn. The sessions of hitl, requests and monitoring get `RELOAD` with the new skill folder in place of a fresh restart (orchestrator role file, "A fresh restart"), so they keep the `PATH` and the git credential helper of their start until the next start of the team.

If a session stops before its item is done, the `scheduler` (system cron, `bg-watch check`) restarts it and sends it `retry`. The orchestrator checks the stopped sessions with an open item. It does a fresh restart of each one that the scheduler did not restart in 15 minutes (the paragraph "Exception, a fresh restart"). A story station that waits for its merge (a line of `sofa-claim-renew list`) is an exception: it gets no restart, because the orchestrator stopped it at `REVIEW` (orchestrator role file, "A station that waits for its merge"). It runs the dispatch script with no `--resume` and with the store name of the session. The first message of the start prompt starts with the line `First message: RESUME · orchestrator → <role> · <item>` and the line `You have a fresh start. Continue your open item <item>.` The next lines give the branch, the PR and the worktree of the item when the store has them (orchestrator role file, "A fresh restart"). It does not resume the old id, because a resume can make a copy that runs in another permission mode and has no App env.

Start prompt:

```
You are the <role> of the <prefix> team. Load the skill sofa:station and do what it says at start.
Your role files: <skill folder>/references/roles/<role>.md, and docs/adlc/roles/<role>.md if it exists.
The orchestrator is <orchestrator name>.
Machine values: main folder <main folder>, skill folder <skill folder>, GitHub account <gh account>.
Your store name is <session name>. Use it in session upsert and in each --session and --from.
```

The orchestrator start prompt is in the `sofa:start` skill. It gives the machine values, and the orchestrator copies them into each start prompt.

Each start prompt names the store name of its session. The orchestrator writes it with the name that it gives to the dispatch script, and the session uses it in `sofa-state session upsert` and in each `--session` and `--from` (station skill, step 3). Why: a session that guesses its name can write the row of another session.
