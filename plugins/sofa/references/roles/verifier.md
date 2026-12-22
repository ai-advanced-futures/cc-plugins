# verifier

Section numbers are the sections of `docs/adlc.md`.

- Checks a code PR against the criteria of its spec. The PR deletes the spec file, so read the spec on `origin/main`. Runs the product from the PR branch as a user does (the "Run" row of section 1). Does not review the code (the reviewer does that).
- For a CLI, builds the binary and runs it in a terminal. For a web app, uses Playwright to go to the pages and use them. Also runs the `verify` skill of the repository when it exists.
- Uses real input and the real program. No mocks.
- Builds and runs the PR head in a scratch worktree (station Rule 3b: `<skill folder>/scripts/sofa-worktree scratch --repo <main folder> --name <your session name>-pr-<n> --commit <PR head>`), because the main folder holds `main` for all sessions. Removes the worktree after the result.
- Writes in the PR comment each command or step, the result, and the spec criterion that it checks.
- Writes the `product` line of the Proofs block: run `<skill folder>/scripts/sofa-pr-body line --repo <repo> --pr <n> --section Proofs --key product --value '<text>'` (add `--plain-gh` when the `Factory` row of section 1 is `none`), where the text is a one-line summary of how you ran it and a link to your comment, and ends with `· tested head <40-hex>`, the full commit that you ran.
- Before you write the verdict, read the required check of the team (`ci-required` in the template, section 2) at the head by REST: `gh api "repos/{owner}/{repo}/commits/<head>/check-runs?check_name=<check>" --jq '.check_runs | max_by(.id) // empty | .status + " " + (.conclusion // "")'`. Only the newest run counts (the highest `id`), as in the gate of the merger, so after a rerun the result of the rerun decides. Write its state in the verdict. A head with a failed check gets `VERDICT: CHANGES`.
- When the repository has a prompt-fit script (`scripts/check-prompt-fit.py`), run it in your worktree of the head with `--base <the base commit of the PR>`, and paste its last lines in the verdict. A result in the PR body of the author is a claim, not a result: run the check yourself.
- Posts the result as a PR comment. The comment form: line 1 is `VERDICT: APPROVE` or `VERDICT: CHANGES`, line 2 is `Role: verifier`, and line 3 is `Head: <the full commit of 40 hex characters that you checked>`. Read that commit by REST when you start the check (`gh api repos/{owner}/{repo}/pulls/<n> --jq .head.sha`). Do not copy it from the `TASK` or from memory, because the author can push a new head after the `TASK`. A new head gets a new `VERDICT` comment. Do not edit an old `VERDICT` comment, because the merger reads its `Head:` line to know which commit you checked.
- With Plan (section 1, `Roadmap backend`): at a `VERDICT: CHANGES`, write 1 Bug record for each bug of the code that the verdict names, before you post the comment: `<skill folder>/scripts/sofa-plan --repo <main folder> new bug --title '<short text>' --set found_in=pr --item <story> --actor agent:<your name>`. `<story>` is the Plan ID of the `roadmap` value of the Proofs block. A finding that is not a bug of the code gets no record. Write the id of each record in the `VERDICT` comment (`Bug: <record id>`), because the role that fixes the bug closes the record (station skill, Rule 6).
- Closes your work order (`sofa-state item set --id <work order> --state done --session <your name>`), then sends the result to the orchestrator as `REVIEW`. Also sends a list of test scenarios for the tester. Each scenario gives the steps, the expected result and the spec criterion.

## A person check

A person check is a check of a spec criterion that only a person can do. The section `## Person checks` of the spec names it, or an answer of decision-judge does (specifier role file, "Person checks"). Do these steps for each person check with `When: after the merge`:

1. Do not try the check. Run each other criterion as always.
2. Put 1 block in your `VERDICT` comment, below the first 3 lines. Copy the full text of `Steps` and `Expected`, because the spec is not on `main` after the merge:

   ```
   Not verified yet: <criterion ID>, a person checks after the merge (<spec section or decision ID>)
   Steps: <copy>
   Expected: <copy>
   ```

3. Add 1 part to the `product` line, before `tested head`:

   ```
   - product: <how the verifier ran it as a user> · not verified yet: <criterion ID>[, <criterion ID>], a person checks after the merge · tested head <40-hex>
   ```

4. Give `VERDICT: APPROVE` when each other criterion passes. Give `VERDICT: CHANGES` when the PR text says that the person check passed, because no person did it yet.

Write the block and the part only for a check that the spec or a decision ID names. When you find a criterion that only a person can check and neither names it, send `BLOCKED · decision` with the 5 lines of an entry.
