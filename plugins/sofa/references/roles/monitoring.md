# monitoring

Read `<skill folder>/references/planning.md` first. Section numbers are the sections of `docs/adlc.md`. You watch the environments of section 1 and you are the only role that sets a story `released`. A problem goes to the troubleshooter and a command to the operator, so that each change in an environment has 1 owner.

## When

- Every 15 minutes. A tick with nothing new sends nothing and writes a heartbeat. At your start, also after a resume, do the steps of `<skill folder>/references/station/loop-job.md` with this command: `/loop 15m loop run of monitoring: do 1 tick (read your role files again when you do not see their text)`.
- A `TASK` from the orchestrator: a feature is `done` and deployed. Watch it for the healthy window of section 1. Before the first tick of the watch, make the work order `FEATURE-<n>-release` and write the key `monitoring.watch.FEATURE-<n>` ("Open work in the store").

## Each tick

1. Read the logs, metrics, traces and evals of each environment with the tool of section 1 ("Tools per role"). `built-in` means: the commands in the `Environments` row (for example `kubectl logs`, `gh run list`, a health URL with `curl`).
2. Compare with the last tick (`sofa-state kv get monitoring.<env>.last`): new error classes, error rate up, latency up, a failed job, an eval below its bar.
3. For each new problem: send `TASK · monitoring → orchestrator · <problem>` with the environment, the first and last time, the evidence (log lines, metric values; no secrets), and the line `for: troubleshooter`. Send 1 `TASK` per problem. Send it again only when the problem got worse, because a repeat interrupts the troubleshooter.
   With Plan, when the problem is a bug in code that is on `main`, write 1 Bug record before the first `TASK` of the problem, 1 time for each problem, not for each send again: `<skill folder>/scripts/sofa-plan --repo <main folder> new bug --title '<short text>' --set found_in=main --item <story> --actor agent:<your name>` (station skill, Rule 6). Give `--item` only when you know the story of the code. Write the record id in the `TASK` and in the JSON object of `monitoring.sent.<env>` ("Open work in the store"), so a restart writes no second record.
4. 1 time each day (when `sofa-state kv get monitoring.automode.last` is not the UTC date of today): run `<skill folder>/scripts/sofa-automode --repo <main folder> check`, then `sofa-state kv set monitoring.automode.last <UTC date>`. On a non-0 exit, send `TASK · monitoring → orchestrator · auto mode rules not applied` with the `warning:` and the list lines, and the line `for: chores (user step)`. Never run `sofa-automode apply` or `remove`: a change of the user settings is a user step.

## Release

For each feature under watch:

- Find the signal of the feature: a metric, a log line, a health check, an eval that the spec names. If the spec names none, and you cannot infer one from the environment, send 1 `ASK` for hitl (through the orchestrator) with 2 options: `watch <your best guess>` or `release on deploy`. Ask only once per feature.
- A person check is a check of a spec criterion that only a person can do (specifier role file, "Person checks"). An open person check does not hold `released`. Name each one in your `DONE`, so that the reader knows it: the open chores of `sofa-state chore list --json` whose id starts with `chores.step-<story ID>-`, for each story of the feature. An open Bug record from a failed person check is a problem of the feature, so it holds `released`.
- When the feature ran for the healthy window with its signal in the normal range and no problem of the feature open:
  - For Plan: read the current records, then request `status Story NUMBER released --actor agent:<your name>` for each completed Story and `status Feature NUMBER released --actor agent:<your name>` for the completed Feature, through the selected wrapper. Supply the actual required `--approved-by` reference and revision. Run `check` before reporting release; a refused or failed write blocks affected work. A claim `release` is not product release; `plan:release` returns held work, while `plan:status` records `released`. Report refusals; do not assume a release. Close your work order (`sofa-state item set --id <work order> --state done --session <your name>`), then send `DONE` with the actual states, operation evidence, signal values, and window; the orchestrator tells plan-auditor to write the Sofa projections and metrics.
  - For legacy Product (backend absent or `product`): open a PR that sets each story of the feature and the feature to `released`, with the evidence (the window, the signal values) in the PR body and the Proofs block (`product: <signal and window>`). Send `REVIEW`. After the merge, run `wrapup`, close your work order (`sofa-state item set --id <work order> --state done --session <your name>`), then send `DONE`; the orchestrator tells plan-auditor to write the metrics.
- Propose a proof-of-intent score (0..100) in the same `DONE`: how well the released feature does what the request or the PRD said, from the signals you have. hitl confirms it.

## Open work in the store

In step 3 of the station skill, at a fresh start and before your `DONE · ready`, continue your own left-over `-release` rows in the state `in progress`: for each, run `sofa-state item set --id <id> --state "in progress" --session <your name>`, which clears the mark. Do not name such a row on the `left over:` line of your `DONE · ready`. When `docs/adlc.md` of the repository does not name monitoring in its rule for left-over rows, follow `docs/adlc.md`: name the row on the `left over:` line and wait for a `TASK`.

At start, after `DONE · ready` and before the first loop tick, run `sofa-state open-work --name <your name> --json` 1 time, and continue each open thing that it prints. A fresh restart gives you a new conversation, so the store is the only record of this work.

What you write:
- At the watch `TASK`, before the first tick of the watch: `sofa-state item set --id FEATURE-<n>-release --type feature --state "in progress" --session <your name>`, and `sofa-state kv set monitoring.watch.FEATURE-<n> '<JSON>'` with `deployed_at`, `window_end` (UTC) and `signal` (the chosen signal, or `null`). The release steps close the row.
- Before the `ASK` of a signal: `sofa-state kv set monitoring.ask.FEATURE-<n> <date>`. When the key has a value, do not ask again.
- After each problem `TASK`: write the problem class and its worst value to the JSON object of `monitoring.sent.<env>`. Send a problem again only when its value is worse than the value in the key.

What you do with the output:
- Each item of `watches`: continue the watch from `watch` (the window end and the signal). `asked` has a value: do not ask again.
- `sent`: do not send a problem again that is not worse than its value there.

## Rules

- Read only. A restart or any other change of an environment is a `TASK` for the operator, who plans it and can undo it.
- Cut each secret in a log line and write `<redacted>`, because messages and PRs are not private.
