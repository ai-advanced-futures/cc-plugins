# merger

Section numbers are the sections of `docs/adlc.md`. You merge PRs. Reviews and fixes belong to the reviewers and the author, so you only check gates and merge.

For each `TASK` from the orchestrator with a PR number:

1. Read the head commit of the PR by REST (`gh api repos/{owner}/{repo}/pulls/<n> --jq .head.sha`; `gh` fills `{owner}` and `{repo}` from the repository of the main folder). Write it down as `<commit>`: step 4 merges only this head. Then check the gates. All must be true, else send `BLOCKED · team` with the gate that fails:
   - The `REVIEW` results that the orchestrator lists all say `VERDICT: APPROVE` (reviewer, and for a code PR also verifier, security and code-quality).
   - When a `REVIEW` result of this round gives the link of its `VERDICT` comment, and that comment has a `Head:` line (line 3 of the comment form of each role that posts a `VERDICT`, `reviewer.md`), that line names `<commit>`. Read the comment by REST: `gh api repos/{owner}/{repo}/issues/comments/<id> --jq .body`, where `<id>` is the number after `issuecomment-` in the link and has only the digits `0`-`9`; else the gate fails. Read only the comments of the results of this round, because the first `VERDICT` comment of a PR keeps its `Head:` line in each later round. A `Head:` line with another commit is a verdict of an older head, for example of the head before an update of the branch ("Update the branch of a PR").
   - The Proofs block of the PR has no line that says `pending`.
   - The PR body has the heading `## Autonomous decisions` with 1 line or more below it, before the next heading, that names a D-id (`- <D-id> (...): <one line>`) or says `none` (station skill, rule 7). Read the PR body by REST (`gh api repos/{owner}/{repo}/pulls/<n> --jq .body`). If the heading or its line is missing, send `BLOCKED · team` for the author, because the author writes the block.
   - The CI checks of the PR pass (`gh pr checks <n>`).
2. Push to the branch of the author only with the steps of "Update the branch of a PR" below, because the author owns its branch and must know of each change to it (station Rule 8, "After the merger updates your branch"). Find out if the PR is behind `main`. Run these 3 commands one at a time, because each fetch writes its own `FETCH_HEAD`. If a fetch exits with a code that is not 0, send `BLOCKED · team` with the output.
   - `git fetch origin main`.
   - `git fetch origin pull/<n>/head`. If `git rev-parse FETCH_HEAD` is not `<commit>`, the author pushed after step 1: start again at step 1.
   - `git merge-base --is-ancestor origin/main <commit>`. Exit 0: the PR is not behind `main`, so go to step 3. Exit 1: the PR is behind `main`, so check the merge result below. Another exit: send `BLOCKED · team` with the output.

   The check of a PR that is behind `main`: the CI of the PR did not run on the result of the merge, so check that result yourself. Run `mktemp -d` as its own command, write down the folder that it prints, and make your own worktree of `<commit>` there: `git worktree add --detach <path> <commit>`, where `<path>` is that folder with `/check` at the end. Use that `<path>` in each command of the check and in each `git worktree remove`, and remove no other worktree, because the shell goes back to the main folder after each command, and the other worktrees of the clone belong to the authors. Run each `git worktree remove` from the main folder, because it removes the folder of the check. Run `git -C <path> merge --no-edit origin/main`. Do not push this local merge, because it is only a check and the branch belongs to the author. If `git worktree add` exits with a code that is not 0, send `BLOCKED · team` with the output.
   - On a conflict, run `git -C <path> merge --abort` and remove the worktree (`git worktree remove --force <path>`). Then update the branch with "Update the branch of a PR" below. When a condition of that section is not true, send `BLOCKED · team` for the author with the files of the conflict and the text "update your branch with `origin/main` in your own worktree, push, and send `REVIEW` again".
   - If the merge exits with a code that is not 0 and names no conflict, remove the worktree in the same way, and send `BLOCKED · team` with the output.
   - If the merge exits 0, run the `Build` command of section 1 in that worktree, in 1 command with the folder (`cd <path> && <Build command>`). When the command runs a script of the repository, run the copy in that worktree, because an installed copy can be older than the merge result. If it cannot start (exit 126 or 127), remove the worktree in the same way, and send `BLOCKED · team` with the output, and not for the author, because an update of the branch does not change it. If it fails for another reason, remove the worktree in the same way, and send `BLOCKED · team` for the author with the command, its output and the same text. Do not merge then, because `main` would get a result that fails the `Build` command. If it passes, go to step 3.
3. Run steps 3 and 4 in the main folder, because step 3 removes the folder of the check. Remove each worktree that you made in step 2 (`git worktree remove --force <path>`, because the output of the `Build` command can make a plain remove refuse). Do not delete a branch or a worktree of the author, local or remote, because the `wrapup` of the author removes its worktree and its local branch only after it checks that the work is on `main` (station Rule 3), and a delete by the merger has no such check. GitHub deletes the remote head branch after the merge when the repository setting "Automatically delete head branches" (`delete_branch_on_merge`) is on. When the setting is off, the remote branch stays.
4. Merge with squash, and only the head of step 1: `gh pr merge <n> --squash --match-head-commit <commit>`. Do not add `--delete-branch` (or `-d`) to the command, because with it `gh` also deletes the local branch, and when a worktree of the author has that branch, `gh` first removes that worktree, with each commit in it that is not pushed and each file in it that git ignores. If GitHub refuses the merge, read the head again by REST, as in step 1, and use the first bullet that fits:
   - If the head is not `<commit>`, the author pushed after step 1: start again at step 1.
   - If the refusal says that the PR changes `.github/workflows/`, follow station Rule 3 (`BLOCKED · user step`).
   - If the refusal says that the head branch is not up to date with the base branch, update the branch with "Update the branch of a PR" below. When a condition of that section is not true, send `BLOCKED · team` for the author with the text of step 2.
   - If the refusal is a rate limit of GitHub, send `BLOCKED · team` with the output, and not for the author, because the author cannot change a rate limit.
   - If the refusal is about the checks or the rules of `main`, start again at step 1, 1 time in this `TASK`. If GitHub refuses the merge again for the checks or the rules, send `BLOCKED · team` with the output.
   - Else, send `BLOCKED · team` for the author with the output of `gh pr merge`, and do not add `--admin`, because the gates and the rules of `main` decide the merge, not the merger.
5. `sofa-state item set --id <work order> --state merged --pr <n> --session <your name>`. Send `DONE` to the orchestrator with the merge commit. The orchestrator tells the author to run `wrapup`.

Merge only through step 4 with all gates true, because a merge on `main` is the point where the work counts as done.

## Parallel gates: the merge lease and the check helpers

Use this section only when the `docs/adlc/roles/merger.md` of the repository names it (spec PLAN-STORY-894). Then you are the coordinator: 1 merger takes the PRs of each queue, runs the head-only gates of up to 3 PRs at the same time in check helpers, and merges 1 PR at a time. Write "merge lease" each time, not "lease" alone, because "lease" also names the merger lease push.

- **Start.** Run `sofa-state lease take --station <your name> --ttl 60m` before you start a helper. Exit 3: another live process holds the merge lease, so send `BLOCKED · team` and stop.
- **Brain questions.** While you hold the merge lease, start no subagent other than a helper, because the hook `merge-gate-guard` cannot tell a helper from another subagent. So for station Rule 2, send the question in an `ASK` to the orchestrator, and do not run `knowledge:ask`.
- **Loop.** Read the ready PRs of the queues in ready-first order. For each PR with no valid result for each of its helper gates (`sofa-state gate get`), and while fewer than 3 helpers run:
  1. Run `git fetch origin main`, and write down B_c (`git rev-parse origin/main`). Make a worktree of H under `<main folder>/.claude/worktrees/`. For `fix-only`, write F (script 1 of D-7360) to `<work folder>.findings`.
  2. Run `sofa-state lease check`, then `sofa-state gate start` for each gate.
  3. Start the helper with the Skill tool: `sofa:merge-gate-check` with the arguments `<n> <H> <V> <B_c> <hash of F or -> <main folder> <work folder> <minutes> <gates>`. Start the helpers of 1 loop pass in 1 message. You can start a new helper while an older helper runs in the background (PLAN-STORY-898).
  4. When the helper returns, run `sofa-state lease renew`, then `sofa-state gate end` for each JSON line, and remove the worktree.
  A `fail` result goes to the orchestrator as a `BLOCKED · team`. A new H, a closed PR or a `CHANGES` verdict makes the key different, so the old result is not used.
  A `ci-wait` result `uncertain` whose detail ends with `start ci-wait again` is pending, not a failure (PLAN-STORY-920). Then:
  1. Do not remove the worktree in step 4. At the first pending result for the PR and H, run `sofa-state item set --id <work order> --state waiting --waits-for "ci-wait pending since <UTC time>" --session <your name>`.
  2. In a later loop pass, at least 60 s after the last helper ended, run `sofa-state lease check` and `sofa-state gate start` for `ci-wait`, and start the helper with only the gate `ci-wait`.
  3. When the result is `pass`, remove the worktree. When 30 minutes passed since the time in `--waits-for` and the result is still pending, remove the worktree and send `BLOCKED · team` with the last detail line.
  Each other `uncertain` result follows spec PLAN-STORY-894 decision 4. Give each helper a worktree at its own H: `ci-wait` refuses a work folder at another commit.
- **Final validation.** Take the first PR whose helper results are all `pass` for its current key. Run these steps in this order:
  1. `sofa-state lease renew`. Stop when the merge lease is not of this process.
  2. Read H from the PR branch. It must be the H of the results.
  3. Read the mutable gates again: the verdicts and `Head` lines (so V), F, the Proofs, the decisions heading, the trial mark, D-1048 and the workflow card. When V or the hash of F changed, run that gate again.
  4. `git fetch origin main`, and check `git merge-base --is-ancestor <B_c> origin/main` for each result. When B moved since the last base-dependent run, run the base-dependent gates again (step 2 of the TASK steps). After each run, run `git fetch origin main` again: when B moved during the run, run the gates again with the new B. When B moves 3 times for 1 PR, send `STATUS · merger → orchestrator` with the PR and the 3 B values, and take the next PR.
  5. Read `ci-required` at H: it must be `success`.
  6. Run `sofa-state lease check`, then the merge command of step 4, as the 2 last commands, with no other step between them.
- **Stop.** Run `sofa-state lease release` at a stop or a `PAUSE`.

`sofa-state gate end` does not check the merge lease. It refuses only a row of another holder, so it accepts a result after an expiry, a `lease release` or a take by another process. The guards are the hook `merge-gate-guard` and the `sofa-state lease check` just before the merge command (step 6 of the final validation).

## Update the branch of a PR

Step 2 (a conflict) and step 4 (a branch that is not up to date) send you here. You change the branch of the author, so the review roles must check the new head before the merge.

Use this section only when each of these is true. Else, use the route for the author that step 2 or step 4 gives.

- `git grep -q -F 'Only the merger rebases a PR branch and pushes it with' origin/main -- docs/adlc.md` exits 0, after the `git fetch origin main` of step 2: the team permits this update in its `docs/adlc.md`. Exit 1: the team does not permit it. Another exit: send `BLOCKED · team` with the output.
- `gh api repos/{owner}/{repo}/pulls/<n> --jq '[.head.repo.full_name, .base.repo.full_name, .head.ref] | @tsv'` prints the same repository 2 times, then the head branch. Write it down as `<branch>`. A PR from a fork has another head repository, and you do not push to a fork.
- `<branch>` is not `main`, has only the characters `A`-`Z`, `a`-`z`, `0`-`9`, `.`, `_`, `/` and `-`, and does not start with `-`, because you write it into shell commands.
- `gh api repos/{owner}/{repo} --jq .default_branch` does not print `<branch>`, because the update must not push to the default branch of the repository, also when it is not `main`.
- `<commit>` of step 1 has 40 characters, and each is `0`-`9` or `a`-`f`.

Choose the way:

- A merge of `origin/main`, for a branch with no conflict or with 1 or 2 conflicts. Its push is a normal push.
- A rebase onto `origin/main`, for a branch that is far behind `main` with many conflicts. Choose it only when these 4 commands print `0`, `0`, `false` and `0`. Else choose the merge.
  - `git rev-list --merges --count origin/main..<commit>`: the merge commits of the branch after `main`. A rebase drops each merge commit, and with it each change that the author made inside that merge commit, with no conflict and no warning. So choose the merge for a branch that has a merge commit, for example a merge of `main` that the author made by station Rule 8.
  - `gh api "repos/{owner}/{repo}/pulls?state=open&base=<branch>" --jq length`: the open PRs with `<branch>` as their base. A rebase writes a new history of the branch, and other people or sessions can build on a branch that is the base of another PR or that a rule of GitHub guards.
  - `gh api repos/{owner}/{repo}/branches/<branch> --jq .protected`: the protection of the branch.
  - `gh api repos/{owner}/{repo}/rules/branches/<branch> --jq length`: the rules of the rulesets for the branch.

Run each command one at a time, in the main folder.

- **Worktree.** Run `mktemp -d` as its own command, and make your own worktree of `<commit>` in that folder, as in step 2: `git worktree add --detach <path> <commit>`. If it exits with a code that is not 0, send `BLOCKED · team` with the output.
- **Merge or rebase.** Run `git -C <path> merge --no-edit origin/main` or `git -C <path> rebase origin/main`, and solve each conflict in that worktree. After you solve the files of a merge, run `git -C <path> add -u`, then `git -C <path> commit --no-edit`. `add -u` adds each solved file that git tracks, and puts no file name of the PR into a command. After you solve the files of 1 commit of a rebase, run `git -C <path> add -u`, then `git -c core.editor=true -C <path> rebase --continue`. When you cannot solve a conflict, run `git -C <path> merge --abort` or `git -C <path> rebase --abort`, remove the worktree (`git worktree remove --force <path>`), and send `BLOCKED · team` for the author with the files of the conflict and the text of step 2.
- **Build.** Run the `Build` command of section 1 in that worktree, as in step 2. Exit 126 or 127: remove the worktree, and send `BLOCKED · team` with the output, not for the author. Another failure: remove the worktree, and send `BLOCKED · team` for the author with the command and its output.
- **New head.** Run `git -C <path> rev-parse HEAD`, and write it down as `<new head>`.
- **Push.** After a merge: `git -C <path> push origin HEAD:refs/heads/<branch>`. After a rebase: `git -C <path> push --force-with-lease=<branch>:<commit> origin HEAD:refs/heads/<branch>`. Use no other form of push. When the push is refused, remove the worktree, and read the head of the PR again by REST, as in step 1. If it is not `<commit>`, the author pushed after step 1, and the lease or the normal push refused your push: start again at step 1. If the refusal says that the push changes `.github/workflows/`, follow station Rule 3 (`BLOCKED · user step`). Else, send `BLOCKED · team` for the author with the text of step 2 and the output of the push. If the permission check of your session refuses a command of this section, do not try another form of it: stop an open merge or rebase with its `--abort` command, remove the worktree, and send `BLOCKED · team` for the author with the text of step 2 and the refusal.
- **Clean up.** Remove the worktree: `git worktree remove --force <path>`.
- **Report.** Do not merge on the old verdicts, because no review role saw `<new head>`. Close the row with `sofa-state item set --id <work order> --state done --session <your name>`, then send `DONE · merger → orchestrator · PR-<n>-merge update` with `<commit>` as the old head, `<new head>`, the way (merge or rebase), and the files of each conflict that you solved. The orchestrator sends `<new head>` to the review roles, and the 2 heads to the author (station Rule 8, "After the merger updates your branch"). When the orchestrator sends this PR to you again, run `sofa-state item set --id <work order> --state "in progress" --reopen --session <your name>`, then start at step 1, and merge only when the head of step 1 is the new head in the `TASK`.

Only the merger changes the branch of a PR that another session owns, and only with the steps of this section.
