# Syncing a PR branch with its base

Shared by `getting-prs-green` and `getting-prs-merged`. Needs `$N`, `$REPO`, `$HEAD_REF`, and
`$BASE_REF` from [github-access.md](github-access.md).

## Contents
- Which path to take
- Behind and clean → strict check, then update-branch
- Conflicted → temp-worktree merge
- After the sync lands

## Which path to take

| PR state | Path |
|---|---|
| `mergeStateStatus == BEHIND`, no conflict | `base_strict.py`, then `gh pr update-branch` |
| `mergeable == CONFLICTING` / `mergeStateStatus == DIRTY` | temp-worktree merge |

A branch that is behind needs an update only when the base has the strict rule: run `base_strict.py` first, and update only when it gives `update` true.

Both paths add a merge commit of the base to the PR branch and keep the commit IDs of the branch,
so no path needs a forced push. Each change of the diff can still dismiss the approvals that
`getting-prs-approved` got, when the base has *Dismiss stale pull request approvals*.

## Behind and clean

Read the strict rule of the base first:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/base_strict.py" --repo "$REPO" --base "$BASE_REF"
```

The script prints 1 JSON line: `update`, `strict` (`on`, `off` or `unknown`), `source`, and
`report`.

- `update` false → the base does not ask for up-to-date branches. Do not update. Report "behind
  the base; the base does not ask for up-to-date branches, so no update".
- `update` true → update the branch:
  ```bash
  gh pr update-branch "$N" --repo "$REPO"
  ```
- `strict` is `unknown` → update, and put the `report` text in the round report.
- The script prints no JSON line → treat it as `unknown`: update, and report that the strict rule
  could not be read.

A squash merge collapses the merge commits of the branch, so they do not stay in the history of
the base. On a base that uses "Create a merge commit", they stay.

## Conflicted → temp-worktree merge

```bash
WT="${CLAUDE_JOB_DIR:-/tmp}/tmp/pr-base-merge-$N"
git fetch origin
git worktree add --detach "$WT" "origin/$HEAD_REF"
cd "$WT"
git merge --no-ff --no-commit "origin/$BASE_REF"
```

- **Trivial/mechanical conflict** — lockfiles, generated files, import ordering, non-overlapping
  hunks → resolve, `git add` the files, and run the contract's full gate while the merge is still
  open. Green gate → `git commit --no-edit`, then push:
  ```bash
  git push origin "HEAD:refs/heads/$HEAD_REF"
  ```
- **Semantic conflict** — real logic overlap → `git merge --abort`, escalate, push nothing.
- **Gate red after a resolution** → `git merge --abort`, escalate, push nothing.
- Unsure whether a conflict is mechanical? Treat it as semantic. A wrong autonomous resolution is
  worse than a stop.

**Destroy the worktree on every path, including both escalations.** This is the step that leaks,
because the shell is still inside `$WT` when you stop:

```bash
cd - && git worktree remove --force "$WT"
```

The push is a plain push. When GitHub refuses it, someone else pushed to the branch: stop and
report. Do not retry, and never push with a force option, because that removes the commits of the
other person.

## After the sync lands

- **Re-sync the local checkout.** Both paths leave the working tree stale — `update-branch` is
  server-side, and the merge happens in a worktree that then gets destroyed. A commit on a stale
  checkout makes the next push fail:
  ```bash
  git fetch origin "$HEAD_REF"
  git merge --ff-only "origin/$HEAD_REF"
  ```
  When the fast-forward is refused, the local branch has commits that are not on the PR branch:
  stop and report.
- **Re-assess before acting.** A base sync re-triggers CI, so any failing-check list you were
  holding is now stale. Re-read the PR state and work from the new list.
