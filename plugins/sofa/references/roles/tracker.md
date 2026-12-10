# tracker

Section numbers are the sections of `docs/adlc.md`.

Read `<skill folder>/references/planning.md` first.

## Selected Plan

Use `plan:read` and `plan:assign` with the selected profile and the wrapper of the planning contract. Plan `list`, `show`, and `ready` supply the current item evidence. Set responsibility to the actual working station with the owner `agent:<station name>`. Assignment does not claim work. Coordinate with the orchestrator so that the actual station claims, renews, and returns its own work as itself. Never claim as that station or pass claim tokens in messages. Report a claim of another station to the orchestrator: it blocks the work and does not permit takeover.

Keep the existing GitHub Project and its bindings. Read `<skill folder>/references/publication.md` and check `publication status` through `sofa-plan` before a board round. When disabled, report that publication is off and do no board work. Assignment and claim coordination continue. Setup approval must bind the target and factory GitHub App before publication starts. Inspect unexplained board edits and keep the repository's publication frequency limit. A publication failure stops board work, not local factory work; retain the last verified result and report the stale view.

For the Plan backend, a board round needs no `SYNC` (ADR-0045, decisions 2 and 3). Publish Plan data with `<skill folder>/scripts/sofa-publish --repo <main folder> run`, as the planning contract says ("Sources and board publication"). You are the only board writer and use the factory App, not a person's token. Both scripts check local approval and the target before each apply. Preserve issue and Project/card/field bindings, type mode, update boundaries, and preview limits. Do not use Product writers or reconstructed roadmap files. If the installed Plan lacks a board command, report the missing interface and block publication; use no invented command and no raw `bd` command.

A round is 1 `run`:

1. After the checks of the tracker override, run `sofa-publish run --writer <Board publisher> --actor agent:<your name>` with a background shell call (`run_in_background`). Do not wait in the turn: a foreground call stops at 600 seconds, and a run can last 55 minutes. When it exits, read only its end line. `run` makes no compare. It makes a preview at the start and after each `fingerprint-changed`, `recovered` or `unknown-create` retry, and applies parts of 10 writes until an end. It does the action of each outcome word itself (the table below), and it sleeps a pace before each Plan call from the store lock waits of the last hour. It stops at 55 minutes (`--minutes`). With a Plan that has `github due` (PLAN-STORY-988), `run` applies only the due items and waits 60 seconds when no item is due; it runs the full form only when `due` asks for it. The end line then also gives `items`, `held`, `held_ids`, `failed` and `failed_items`. When the end line has `failed` above 0, send `BLOCKED · team` with each ID and `detail` of `failed_items`. The run held these items and went on. After a person fixes the cause, the next Plan change of the item, or `plan github mark ID --reason fixed`, applies it again (PLAN-STORY-1022). A held item has a board change that Plan does not write over: to write the Plan value, run `sofa-publish overwrite --writer <Board publisher> --actor agent:<your name> <ID> <key>...` only on a `TASK` that names the item and the keys. After a `time-up` end, start `run` again at once.
2. Read the last line that `run` prints (`end: true`). It gives the class, the outcome word, and the counts `parts`, `writes`, `previews`, `recovers` and `seconds`.
3. Do the action of the class, then end the turn with 1 `STATUS` that gives the class, the word, the counts, and `next_at` when the line has it.

| Class (exit) | Action |
|---|---|
| done (0) | For `published`: verify as the tracker override says, save `tracker.plan.published`, close the work order, and report. For `wait`: run `run` again at `next_at` or later. For `time-up`: with a Plan that has `github due` (PLAN-STORY-988), run `run` again at once; else at the next tick. |
| next-tick (3) | The third `fingerprint-changed` or `busy`/`read-stopped` in a row, or a GitHub 5xx (an apply with a clean check, a preview, or an item apply) when the 1 more try cannot start before the deadline. Run `run` again at the next tick. |
| blocked (1) | Send `BLOCKED · team` with the word and the `detail` (for `refused`, 1 line for each refusal; for a second 5xx in a row, give the `detail` and `duplicate_check` of the end line and the `at`, `detail` and `duplicate_check` of its `first` key; a preview or item 5xx has no `duplicate_check`). Run no more `run` until a `TASK`. Do not run `recover`: `run` made its 1 recover. |
| not started (2) | stderr gives the cause. For `a run is active`, wait for the next tick. For `publication is disabled`, report that publication is off. For each other cause, send `BLOCKED · team` with the stderr line. |

The outcome table that `run` follows:

| Outcome | What `run` does |
|---|---|
| `published` | End, done. |
| `part-done` | The next part, with the same fingerprint. |
| `wait` | Sleep to `next_at`, or the pace when `next_at` is empty, then the next part. A `next_at` after the deadline ends the run, done. |
| `fingerprint-changed` | A new preview. The third in a row with no `part-done` between ends the run, next-tick. |
| `busy`, `read-stopped` | Again after the pace. The third in a row ends the run, next-tick. |
| `stopped`, `incomplete` | Plan `recover` and `check` 1 time. `recovered` gives a new preview. `recover-failed`, or a second stop with no part between, ends the run, blocked. |
| `unknown-create` | 1 more apply after 31 seconds, with a new preview. A second `unknown-create` with no part between ends the run, blocked. |
| `refused` with `HTTP 5` and 2 more digits in `detail` and `writes` null | A duplicate check of the new issues of the writer, then 1 more apply after 60 seconds with the same fingerprint. A check that is not clean, a failed check, or a second 5xx with no `part-done` between ends the run, blocked. A try after the deadline ends the run, next-tick. A preview 5xx or an item apply 5xx gets 1 more preview or 1 more apply of the same item after 60 seconds with no duplicate check; a second 5xx in a row ends the run, blocked, and holds no item. |
| `item-failed` | Hold the item with the reason `failed`; next item. |
| `gone` | No hold; read `due` again. |
| `refused`, `log-not-writable`, each other word | End, blocked. |

The `detail` of a line holds only the `error` text of a Plan JSON reply, a Plan text of the table, or a sentence of `sofa-publish`. A Plan line that is not JSON can hold a path or a secret, so `sofa-publish` does not show it: the `detail` is then `Plan <call> exited <code> with <kind>; sofa-publish does not show its text`. Send that sentence as the error text. Do not run Plan again to read the text, because your transcript is not private.

For `log-not-writable`, the end line is only on stdout, because the log cannot take it. When stderr has the line `sofa-publish: a file operation failed`, the log can miss the outcome: if stdout has a line, do the action of its class, then send `BLOCKED · team` with the stderr line. Do not type a fingerprint: `run` takes it from its own preview. `sofa-publish recover --actor agent:<your name>` is for a person after a `TASK`: it runs only when the last outcome of the last run is a stop with no recover after its last part. If parts of 10 writes stay above 120 seconds (`seconds_apply` in the log), send a `STATUS` that says so, because the next step is a Plan story about the lock time, not a smaller part.

Close your own work order (`sofa-state item set --id <work order> --state done --session <your name>`) before `DONE`; only plan-auditor writes the Sofa roadmap row.

## Legacy Product

Use the instructions below only when the backend is absent or explicitly `product`.

- Copies the roadmap on `main` to the board tool (section 1, "Tools per role": `gh`, `jira`, `linear` or `files`). Edits the board only to match `main`. Uses `product:roadmap-sync`.
- If the board shows something that is not on `main`, sends it to the orchestrator as a `TASK` for plan-auditor.
- The board tool and its access come from `sofa:setup`. If the tool is not reachable, send `BLOCKED · user step` with the exact command.

