# Changelog

## 1.4.8

- Setup writes its block only into the real `CLAUDE.md` of the project, or into the `AGENTS.md` or other `CLAUDE.md` of the project that `CLAUDE.md` links to. For each other link, setup stops this step and names the file. Put the real file in its place and run setup again. `REVIEW.md` must be the real file, not a link.

## 1.4.7

- Plugin scripts start in the plugin folder and work in the project folder.
  A script stops with an error when it starts in the plugin folder and the shell gives no `PWD`.

## 1.4.6

- The skills `getting-prs-green`, `getting-prs-approved` and `getting-prs-merged` are removed from code-review. Only the pr-flow plugin holds them now. To drive a PR to green, approved or merged, install the pr-flow plugin and call `pr-flow:getting-prs-green`, `pr-flow:getting-prs-approved` or `pr-flow:getting-prs-merged`. The names `code-review:getting-prs-<x>` do not exist. code-review does not install pr-flow for you.
- `references/loop-engine.md`, `references/base-sync.md` and `scripts/base_strict.py` are removed with the 3 skills, because no other part of code-review reads them. The pr-flow plugin holds them.
- The texts of code-review that name the 3 skills now use the `pr-flow:` names and say that the pr-flow plugin gives them.
- The description of `code-review:reviewing-prs` is shorter (636 characters, was 1,030, above the limit of 1,024). The skill does the same steps.
- The description of `code-review:reviewing-goal-achievement` now says that only `code-review:reviewing-prs` calls it.

## 1.4.5

- `getting-prs-green` Step 0 now checks for uncommitted changes to tracked files before it moves to the PR branch, and stops with the `tracked-changes` line. Before, it moved to the PR branch and ran `git reset --hard`, which deleted the changes. To continue, commit or stash the changes, then run the skill again (PLAN-STORY-830).
- Step 0 moves the local PR branch with `git merge --ff-only`, not `git reset --hard`. When the local branch has commits that are not on the PR branch, the fast-forward is refused and the skill stops. Before, the reset deleted those commits. To continue, push the commits, or move them to another branch.
- After the fast-forward, Step 0 stops with the `unpushed-commits` line when the local PR branch has commits that are not on the PR branch. Before, the reset deleted them. Without this stop, the push of Step 4 would publish them. To continue, push the commits yourself, or move them to another branch.

## 1.4.4

- The README has the section `## Hook switches`: this plugin has no command hook, so it has no switch. The README says how to turn off the mod (PLAN-STORY-801).

## 1.4.3

- `scripts/base_strict.py` reads each page of the rules of the base branch (100 rules for each page, at most 10 pages). Before, it read only the first 30 rules, so a strict rule after rule 30 did not count, and a branch that was behind was not updated. A later page that cannot be read, or more than 10 pages, gives `unknown`: the branch is updated and the report names the cause.

## 1.4.1

- With no `Review route`, `getting-prs-approved` step 1 no longer counts a review or a review request of a bot account (type `Bot`, or a login that ends in `[bot]`, such as Copilot or a review App) as a person asked. A PR that only a bot reviewed or was asked to review no longer goes to the review loop: step 1 now stops and reports (escalate), or waits 1 wake when CODEOWNERS owns a changed path. To keep the loop, name the reviewers in `Review route`, or add a CODEOWNERS file. A bot named in `Review route` is still asked only 1 time.

## 1.4.0

- `getting-prs-approved` asks only the reviewers of the `Review route` of the PR flow section of the contract. With no route, it waits 1 wake for the review request of GitHub, then stops and reports. It never asks each collaborator with write access, and it stops on a draft PR. To get review requests, name the reviewers in `Review route`.
- `reviewing-prs --approve` reads the PR flow section (`references/pr-flow.md`). With no section, it comments and does not approve when the running account, one of its teams, or an email owner owns a changed path in the CODEOWNERS file of the base branch. To approve such PRs, set `Unattended approval: full`, or add the paths to `Allowed paths`.
- `/code-review:setup` writes the PR flow section (section 5 of the contract) and asks for the level and the review route.
- The new script `scripts/pr_flow.py` reads the section, the PR, and the CODEOWNERS file, and gives the approve decision and the route action.

## 1.3.0

- The base sync of `getting-prs-green` and `getting-prs-merged` merges the base into a conflicted PR branch in a temporary worktree (`git merge --no-ff --no-commit`), and no longer rebases it. A semantic conflict or a red gate aborts the merge and pushes nothing.
- Each push of these skills is a plain push (`git push origin "HEAD:refs/heads/$HEAD_REF"`). When GitHub refuses the push, the skill stops and reports. It does not retry and never forces a push.
- The new script `scripts/base_strict.py` reads the strict rule of the base branch (the rulesets, then the classic branch protection). A branch that is behind a base with no strict rule is not updated, and the skills do not count it as base drift. When the rule cannot be read, the skills update the branch and report the cause.
- After a sync, the local checkout moves to the PR branch with a fast-forward only. When the fast-forward is refused, the skill stops and reports.
