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
| `merge` | `pr:<n>` | `gh pr view <n> --json state,mergeCommit` | `MERGED`; the evidence is the merge commit | `OPEN` and the head is the head of the checkpoint |
| `slack-post` | `card:<n>` | the key `hitl.post.<n>` of `sofa-state kv get`, then `sofa-chat read --id <id> --adapter <adapter>` | the key has an id and the read finds it | — |

The comment kinds and `issue-open` write the marker `<!-- sofa-op: <OP> -->` as the last line of the body.

Store writes (`message log`, `item trip`, `item close`), Plan writes with `--request-id`, and messages to a station get no effect row: their request key makes a second call safe. Local file edits, local commits and read-only work get no effect row.
