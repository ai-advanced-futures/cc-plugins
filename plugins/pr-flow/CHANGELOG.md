# Changelog

## 0.1.2

- pr-flow is now the only plugin with the skills `pr-flow:getting-prs-green`, `pr-flow:getting-prs-approved` and `pr-flow:getting-prs-merged`. The code-review plugin does not hold them, so only 1 skill answers a request. The README says this.
- `references/pr-flow.md` names `pr-flow:getting-prs-approved` by its full name.

## 0.1.1

- `getting-prs-green` Step 0 now checks for uncommitted changes to tracked files before it moves to the PR branch, and stops with the `tracked-changes` line. Before, it moved to the PR branch and ran `git reset --hard`, which deleted the changes. To continue, commit or stash the changes, then run the skill again (PLAN-STORY-830).
- Step 0 moves the local PR branch with `git merge --ff-only`, not `git reset --hard`. When the local branch has commits that are not on the PR branch, the fast-forward is refused and the skill stops. Before, the reset deleted those commits. To continue, push the commits, or move them to another branch.
- After the fast-forward, Step 0 stops with the `unpushed-commits` line when the local PR branch has commits that are not on the PR branch. Before, the reset deleted them. Without this stop, the push of Step 4 would publish them. To continue, push the commits yourself, or move them to another branch.

## 0.1.0

- First version: the skills `pr-flow:getting-prs-green`, `pr-flow:getting-prs-approved` and `pr-flow:getting-prs-merged`, copied from `code-review` 1.4.1 with their references and scripts (PLAN-STORY-861).
- Two skills answer one request until FEATURE-84: when both `code-review` and `pr-flow` are installed, `code-review:getting-prs-<x>` and `pr-flow:getting-prs-<x>` both answer a request, and both run the same steps. Call the skill by its full name to get 1 answer.
