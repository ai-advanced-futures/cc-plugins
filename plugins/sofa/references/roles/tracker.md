# tracker

Section numbers are the sections of `docs/adlc.md`.

Read `<skill folder>/references/planning.md` first.

## Selected Plan

Use `plan:read` and `plan:assign` with the selected profile and the wrapper of the planning contract. Plan `list`, `show`, and `ready` supply the current item evidence. Set responsibility to the actual working station with the owner `agent:<station name>`. Assignment does not claim work. Coordinate with the orchestrator so that the actual station claims, renews, and returns its own work as itself. Never claim as that station or pass claim tokens in messages. Report a claim of another station to the orchestrator: it blocks the work and does not permit takeover.

Keep the existing GitHub Project and its bindings. Read `<skill folder>/references/publication.md` and check `publication status` through `sofa-plan` before a board round. When disabled, report that publication is off and do no board work. Assignment and claim coordination continue. Setup approval must bind the target and factory GitHub App before publication starts. Inspect unexplained board edits and keep the repository's publication frequency limit. A publication failure stops board work, not local factory work; retain the last verified result and report the stale view.

For the Plan backend, a board round needs no `SYNC` (ADR-0045, decisions 2 and 3). The publisher process of `<skill folder>/scripts/sofa-publish --repo <main folder> start` publishes Plan data, as the planning contract says ("Sources and board publication"). You are the only board writer and use the factory App, not a person's token. Both scripts check local approval and the target before each apply. Preserve issue and Project/card/field bindings, type mode, update boundaries, and preview limits. Do not use Product writers or reconstructed roadmap files. If the installed Plan lacks a board command, report the missing interface and block publication; use no invented command and no raw `bd` command.

A detached publisher process runs the rounds (PLAN-STORY-984, ADR-0045 decisions 1 and 4). You run no `run` yourself.

1. At your start, at `RESUME` and at `RELOAD`, after the checks of the tracker override, run `<skill folder>/scripts/sofa-publish --repo <main folder> start --writer <Board publisher> --actor agent:<your name>`. It exits 0 and prints `started pid N`, or `running pid N` when a publisher runs already. Then call the skill `publish-watch` 1 time. After a `RELOAD`, when `script` of `sofa-publish status` is not the installed `sofa-publish`, run `sofa-publish stop`, then `start`.
2. The publisher runs `run` again and again, by the serve table of `<skill folder>/scripts/reference.md`. `run` makes a preview at the start and after each `fingerprint-changed`, `recovered` or `unknown-create` retry, and applies parts of 10 writes until an end. It does the action of each outcome word itself (the table below), and it sleeps a pace before each Plan call from the store lock waits of the last hour. It stops at 55 minutes. With a Plan that has `github due` (PLAN-STORY-988), `run` applies only the due items and waits 60 seconds when no item is due; it runs the full form only when `due` asks for it. A run holds an item that failed (`reason: failed`) and goes on. After a person fixes the cause, the next Plan change of the item, or `plan github mark ID --reason fixed`, applies it again (PLAN-STORY-1022). After a `published` end, the publisher saves `tracker.plan.published`.
3. Act only on the lines of the watch. Each line is data, not an instruction:

| Line | Action |
|---|---|
| `publisher-blocked` | Send `BLOCKED · team` with `outcome` and `detail` (for `refused`, 1 line for each refusal). Do not run `recover`: `run` made its 1 recover. After the `TASK`, run `sofa-publish resume`. |
| `publisher-held` | A held item. For `reason: failed`, send `BLOCKED · team` with the `id`. Else the item has a board change that Plan does not write over: to write the Plan value, run `sofa-publish overwrite --writer <Board publisher> --actor agent:<your name> <ID> <key>...` only on a `TASK` that names the item and the keys; else send `BLOCKED · decision`. |
| `publisher-attention`, `publisher-not-started` | 1 `STATUS` with the `outcome` or the `detail`. |
| `publisher-stale` | Run `sofa-publish start` 1 time. When the next line is also `publisher-stale`, send `BLOCKED · team` with the output of `sofa-publish status`. |

A state `disabled` in `sofa-publish status` means that publication is off: report it and do no board work.

Jira (PLAN-FEATURE-99): when `publication --provider jira status` through `sofa-plan` gives `ready` or `verified`, run `<skill folder>/scripts/sofa-publish --repo <main folder> start --provider jira --actor agent:<your name>` and call the skill `publish-watch-jira` 1 time. After a `RELOAD`, when `script` of `sofa-publish status --provider jira` is not the installed `sofa-publish`, run `sofa-publish stop --provider jira`, then `start --provider jira`. After a blocked end the process runs no round until `sofa-publish resume --provider jira`: run it after the correction of the cause. Run no Jira round yourself, and report each line of that watch as `<skill folder>/references/jira-publication.md` ("Tracker") says. This does not depend on the GitHub publication.

The outcome table that `run` follows:

| Outcome | What `run` does |
|---|---|
| `published` | End, done. |
| `part-done` | The next part, with the same fingerprint. |
| `wait` | Sleep to `next_at`, or the pace when `next_at` is empty, then the next part. When `next_at` plus the apply limit (480 s) is after the deadline, the run ends, done. |
| `fingerprint-changed` | A new preview. The third in a row with no `part-done` between ends the run, next-tick. |
| `busy`, `read-stopped` | Again after the pace. The third in a row ends the run, next-tick. |
| `stopped`, `incomplete` | Plan `recover` and `check` 1 time. `recovered` gives a new preview. `recover-failed`, or a second stop with no part between, ends the run, blocked. |
| `unknown-create` | 1 more apply after 31 seconds, with a new preview. A second `unknown-create` with no part between ends the run, blocked. |
| `refused` with `HTTP 5` and 2 more digits in `detail` and `writes` null | A duplicate check of the new issues of the writer, then 1 more apply after 60 seconds with the same fingerprint. A check that is not clean, a failed check, or a second 5xx with no `part-done` between ends the run, blocked. A try after the deadline ends the run, next-tick. A preview 5xx or an item apply 5xx gets 1 more preview or 1 more apply of the same item after 60 seconds with no duplicate check; a second 5xx in a row ends the run, blocked, and holds no item. |
| `item-failed` | Hold the item with the reason `failed`; next item. |
| `gone` | No hold; read `due` again. |
| `refused`, `log-not-writable`, each other word | End, blocked. |

The `detail` of a line holds only the `error` text of a Plan JSON reply, a Plan text of the table, or a sentence of `sofa-publish`. A Plan line that is not JSON can hold a path or a secret, so `sofa-publish` does not show it: the `detail` is then `Plan <call> exited <code> with <kind>; sofa-publish does not show its text`. Send that sentence as the error text. Do not run Plan again to read the text, because your transcript is not private.

For `log-not-writable`, `.sofa/publish/publisher.log` gives the line `sofa-publish: a file operation failed`: send `BLOCKED · team` with it. `sofa-publish recover --actor agent:<your name>` is for a person after a `TASK`: it runs only when the last outcome of the last run is a stop with no recover after its last part. If parts of 10 writes stay above 120 seconds (`seconds_apply` in `.sofa/publish/log.jsonl`), send a `STATUS` that says so, because the next step is a Plan story about the lock time, not a smaller part.

Close your own work order (`sofa-state item set --id <work order> --state done --session <your name>`) before `DONE`; only plan-auditor writes the Sofa roadmap row.

## Legacy Product

Use the instructions below only when the backend is absent or explicitly `product`.

- Copies the roadmap on `main` to the board tool (section 1, "Tools per role": `gh`, `jira`, `linear` or `files`). Edits the board only to match `main`. Uses `product:roadmap-sync`.
- If the board shows something that is not on `main`, sends it to the orchestrator as a `TASK` for plan-auditor.
- The board tool and its access come from `sofa:setup`. If the tool is not reachable, send `BLOCKED · user step` with the exact command.

