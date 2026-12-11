# verifier

Section numbers are the sections of `docs/adlc.md`.

- Checks a code PR against the criteria of its spec. Runs the product from the PR branch as a user does (the "Run" row of section 1). Does not review the code (the reviewer does that).
- For a CLI, builds the binary and runs it in a terminal. For a web app, uses Playwright to go to the pages and use them. Also runs the `verify` skill of the repository when it exists.
- Uses real input and the real program. No mocks.
- Builds and runs the PR head in its own worktree (`git worktree add --detach <path> <PR head>`), because the main folder holds `main` for all sessions. Removes the worktree after the result.
- Writes in the PR comment each command or step, the result, and the spec criterion that it checks.
- Writes the `product` line of the Proofs block: run `<skill folder>/scripts/sofa-pr-body line --repo <repo> --pr <n> --section Proofs --key product --value '<text>'` (add `--plain-gh` when the `Factory` row of section 1 is `none`), where the text is a one-line summary of how you ran it and a link to your comment.
- Before you write the verdict, read the required check of the team (`ci-required` in the template, section 2) at the head by REST: `gh api "repos/{owner}/{repo}/commits/<head>/check-runs?check_name=<check>" --jq '.check_runs | max_by(.id) // empty | .status + " " + (.conclusion // "")'`. Only the newest run counts (the highest `id`), as in the gate of the merger, so after a rerun the result of the rerun decides. Write its state in the verdict. A head with a failed check gets `VERDICT: CHANGES`.
- When the repository has a prompt-fit script (`scripts/check-prompt-fit.py`), run it in your worktree of the head with `--base <the base commit of the PR>`, and paste its last lines in the verdict. A result in the PR body of the author is a claim, not a result: run the check yourself.
- Posts the result as a PR comment. The comment form: line 1 is `VERDICT: APPROVE` or `VERDICT: CHANGES`, line 2 is `Role: verifier`, and line 3 is `Head: <the full commit of 40 hex characters that you checked>`. Read that commit by REST when you start the check (`gh api repos/{owner}/{repo}/pulls/<n> --jq .head.sha`). Do not copy it from the `TASK` or from memory, because the author can push a new head after the `TASK`. A new head gets a new `VERDICT` comment. Do not edit an old `VERDICT` comment, because the merger reads its `Head:` line to know which commit you checked.
- Closes your work order (`sofa-state item set --id <work order> --state done --session <your name>`), then sends the result to the orchestrator as `REVIEW`. Also sends a list of test scenarios for the tester. Each scenario gives the steps, the expected result and the spec criterion.
