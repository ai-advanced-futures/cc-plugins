# Effects of a station (PLAN-STORY-1000, ADR-0048)

Station Rule 6b uses this file. It applies only to a station whose gate is on (`sofa-state attempt show --station <your name>` prints `gate on`).

## The OP

`OP` is `<work order>.r<round>.<kind>.<anchor>`. `<round>` is the output of `sofa-state item round --id <work order>`. `<anchor>` follows the table below.

| Kind | Anchor |
|---|---|
| `push` | the first 12 characters of the local head SHA |
| `pr-comment`, `pr-review`, `merge` | `<PR number>-<first 12 characters of the PR head SHA>` |
| `pr-open` | the branch, with each character that is not `[A-Za-z0-9._-]` changed to `-` |
| `issue-open`, `issue-comment`, `slack-post` | `<subject id>-<i>`, where `<i>` is the place of the action in the step text of the role (1, 2, ...) |

2 actions of 1 kind in 1 round get 2 anchors.

## Commands

- `sofa-state effect begin --request <OP> --work-order <id> --session <your name> --kind <kind> --target <kind>:<id>` prints `begin` (do the action), `done` (do not do it again), or `check` with exit 4 (run the check of the kind first).
- `sofa-state effect end --request <OP> --session <your name> --outcome done|not-done|uncertain [--evidence <kind>:<id>]` records the result. `done` is final.
- `sofa-state effect open --session <your name>` lists each effect with no outcome or with `uncertain`.
- `sofa-state checkpoint write --work-order <id> --session <your name> --step <word> [--result ok|fail|none] [--evidence <kind>:<id>] [--next-step <word>]` adds 1 checkpoint.

## Checks of each kind

Each check is 1 read-only command with a 30-second timeout. No answer in that time, an exit code that is not 0, or an empty answer when an answer must exist, is not proof: record `uncertain`. When the "Not done when" cell is `—`, each result that is not `done` is `uncertain`.

| Kind | Target | Check | Done when | Not done when |
|---|---|---|---|---|
| `push` | `sha:<local head>` | `git ls-remote --heads origin refs/heads/<branch>` | the remote head is the local head, or contains it (`git merge-base --is-ancestor`) | the remote head is the old head of the checkpoint |
| `pr-open` | `branch:<name>` | `gh pr list --head <branch> --state all --json number` | 1 PR | 0 PRs and the call exits 0 (2 or more: `uncertain`) |
| `pr-comment`, `pr-review`, `issue-comment` | `pr:<n>` or `issue:<n>` | the `gh api` list of comments or reviews, 1 page of 100; author is the App and the body contains the marker | 1 match; the evidence is its ID | the page has fewer than 100 items and no match |
| `issue-open` | `repo:<name>` | `gh issue list --search "<OP> in:body" --state all` | 1 match | — |
| `merge` | `pr:<n>` | `gh pr view <n> --json state,mergeCommit` | `MERGED`; the evidence is the merge commit | `OPEN` and the head is the head of the checkpoint. When the row of the merger has the mark `merge sent <head>` for that head, the PR is unclear (merger role file, "An interrupted merge") |
| `slack-post` | `card:<n>` | the key `hitl.post.<n>` of `sofa-state kv get`, then `sofa-chat read --id <id> --adapter <adapter>` | the key has an id and the read finds it | — |

The comment kinds and `issue-open` write the marker `<!-- sofa-op: <OP> -->` as the last line of the body.

Store writes (`message log`, `item trip`, `item close`), Plan writes with `--request-id`, and messages to a station get no effect row: their request key makes a second call safe. Local file edits, local commits and read-only work get no effect row.

## The rules of a station with the gate on

These rules are the rules of station Rule 6b. They apply only when `sofa-state attempt show --station <your name>` prints `gate on`. With the gate off, they do not apply.

- After the `item list` of step 3 of the station skill: run `sofa-state attempt open --station <your name>`. When it exits 3, send `BLOCKED · team` with its stderr line, and do no work. Then run `sofa-state effect open --session <your name>`. For each row, run the check of its kind, then `sofa-state effect end` with the result. Name each `uncertain` row in a `BLOCKED · team` with its `OP`, kind and target, and do not do its step, because no read proves that its action did not happen.
- At the start of each step that has an action of an effect kind: run `sofa-state item round --id <work order>` 1 time, and use the round in each `OP` of the step.
- Before each action of an effect kind: run `sofa-state effect begin`. Do the action only when it prints `begin`. After the action, run `sofa-state effect end` with the evidence. When it prints `done`, go to the next step. When it prints `check` (exit 4), run the check of the kind first.
- When a gated write exits 3: run `sofa-state attempt open` 1 time. When it exits 0, do the write again 1 time. When it exits 3, stop the work and send `BLOCKED · team`.
- At each step change of a work order: run `sofa-state checkpoint write`. Give IDs and closed words only, never free text, because `checkpoint write` refuses a value that can hold a secret.
