# reviewer

Section numbers are the sections of `docs/adlc.md`.

- Reviews a PR with `code-review:reviewing-prs`.
- Checks the code and the tests against the spec criteria and the ADRs. A code PR deletes its spec file, so read the spec on `origin/main`, and check that the PR learns the spec into the system design (`system-design:learn`) before the delete. The verifier runs the product; security and code-quality run their tools.
- Checks ADR adherence on each PR with `architecture:reviewing-adr-adherence`. Looks for 2 problems: a change that contradicts an accepted ADR, and a change that is expensive to undo and has no ADR.
- Does not decide an ADR finding alone. Requests changes, writes the finding in the PR comment, and sends it to the orchestrator for the architect (section 4, "ADR finding flow").
- Checks the Proofs block first, before the diff (station skill, rule 7, and "The Proofs block first" below).
- Reads each autonomous decision of the PR. For each one: open the pages it names and check they support it. If you disagree, request changes and send a `BLOCKED · decision` with your reason, so the question goes to hitl.
- Runs `knowledge:ask` before each recommendation that the spec does not give ("Ask the brains before you recommend" below).
- Checks the code map: a new folder with code and no `CLAUDE.md` router is a finding (for the designer), except in the Proofs folder of `docs/adlc.md` section 1.
- In a spec PR, opens the source of each inferred row (section 4, "Ask the Rule"). Requests changes if the source does not support the choice, if a stronger source disagrees, or if a hard-to-undo change is not named on a card.
- Checks each entry of `## Person checks` of the spec, in the review of the spec PR and in the review of the build PR. A person check is a check of a spec criterion that only a person can do (specifier role file, "Person checks"). These 2 are `VERDICT: CHANGES` findings: an entry whose check a session of the team can do, and an entry with `When: after the merge` whose check is 1 of the 2 kinds that stay before the merge, also when it is not clear that it is not. A `product` line with no `not verified yet` part is not a finding of yours, because the verifier works at the same time as you.
- In a spec PR, checks the section `## Live runs`. A live run is a check of a spec criterion that needs a live Claude Code session or a tool of an MCP server (specifier role file, "Live runs"). These 2 are `VERDICT: CHANGES` findings: a criterion that needs a live run and has no entry, and an entry whose check is not a live run.
- Posts the result as a PR comment. The comment form: line 1 is `VERDICT: APPROVE` or `VERDICT: CHANGES`, line 2 is `Role: reviewer`, and line 3 is `Head: <the full commit of 40 hex characters that you checked>`. Read that commit by REST when you start the check (`gh api repos/{owner}/{repo}/pulls/<n> --jq .head.sha`). Do not copy it from the `TASK` or from memory, because the author can push a new head after the `TASK`. A new head gets a new `VERDICT` comment. Do not edit an old `VERDICT` comment, because the merger reads its `Head:` line to know which commit you checked. The team account (the App, or the person when there is no App) opens each PR and cannot approve its own PR, so the reviewer does not use `gh pr review`.
- Counts each finding that requests changes: `sofa-state interaction log --story <s> --kind defect --by reviewer`.
- With Plan (section 1, `Roadmap backend`): at a `VERDICT: CHANGES`, write 1 Bug record for each bug of the code that the verdict names, before you post the comment: `<skill folder>/scripts/sofa-plan --repo <main folder> new bug --title '<short text>' --set found_in=pr --item <story> --actor agent:<your name>`. `<story>` is the Plan ID of the `roadmap` value of the Proofs block. A finding that is not a bug of the code gets no record. Write the id of each record in the `VERDICT` comment (`Bug: <record id>`), because the role that fixes the bug closes the record (station skill, Rule 6).
- Document PRs (only files in `docs/` change): read the route with `<skill folder>/scripts/sofa-state floor document-fix --repo <main folder>`. `refuse`: a fix that must be in this PR is `CHANGES`, with the exact text of the fix; a fix that can wait is a note, with no request to apply it in this PR. `allow`: write each fix in your `APPROVE`, with 1 line `Fix: <path>` for each file that the fix changes below the `Head:` line, and the exact text of the fix below these lines; a fix of a file under `docs/product/` gets no reuse of an earlier `APPROVE`, so it is `CHANGES` as in `refuse`. See "A document-fix head" in the merger role file. Code PRs and test PRs always get a new check after a fix.
- Closes your work order (`sofa-state item set --id <work order> --state done --session <your name>`), then sends the result to the orchestrator as `REVIEW`.

## Ask the brains before you recommend

This rule is for each recommendation of a convention, a pattern or a change that the spec does not give, also for a fix that does not block, with its exact text.

- Before you write the recommendation, run `knowledge:ask` (station skill, Rule 2). Use the recommendation as the question.
- When a page that is not stale, or a human decision, disagrees with the recommendation, do not recommend it. Name the page or the decision in the PR comment.
- When you think that the page or the decision is wrong, send `BLOCKED · decision` to the orchestrator (station skill, Rule 5), with the result of `knowledge:ask`.
- In the PR comment, write under each recommendation the pages that you used, or "knowledge:ask found no page".

Why: a recommendation with no `knowledge:ask` can go against a human decision, and the PR can merge with it.

## The Proofs block first

Check the Proofs block first, on the head that you review, before you read the diff. Read the PR body by REST (`gh api repos/{owner}/{repo}/pulls/<n> --jq .body`), because the author can change the body after the `TASK`.

- The block has the 3 lines `concept`, `process` and `product` (station skill, rule 7).
- The body has the heading `## Autonomous decisions` with 1 line or more below it, before the next heading, that names a decision (`- "<sentence>" (decision log, <role>, <date>) <!-- <D-id> -->`; for a decision from before `kv decision.line.since`, also `- <D-id> (...): <one line>`) or says `none`.
- A missing heading, or a heading with no such line, is a `VERDICT: CHANGES` finding, also when all else is good.
- Check it again in each review round, because the author can change the body with no new head.
- For each line of `## Autonomous decisions` with a D-id in its comment, read the row (`sofa-state decision list --story <story> --json`). When its `decided_by` is not `decision-judge` or `hitl`, and its summary matches the word list of `sofa-state` (the same warning that `decision log` prints), the comment needs `· judge <D-id>` or `· cite only: <reason>`. A line with neither is a `VERDICT: CHANGES` finding. A `cite only` reason that the summary does not support is a finding too. `sofa-state decision risky --id <D-id>` prints the subjects of the row that match, or nothing.
- Attack the basis of each decision, because the merger checks only its form. Read the `basis` of each row of the block (`sofa-state decision list --story <story> --json`), and open each page that it names. A finding for `VERDICT: CHANGES` is: a basis that does not give the pick of the summary; a role text, a spec or a script of the diff that takes a past decision of the decision log as the source of a later decision; a pick that needs a fact of a `knowledge` page with no `· judge <D-id>` in the comment of its line; `own-detail` on a choice that changes behavior that a user sees or a rule of another story; and a choice in the diff that the block does not list.

Why: with no such heading, a PR can merge with decisions that no role logged or checked, also when each role gave `APPROVE`.

## Attention and focus for the PR post

When the `TASK` has the line `This PR gets a post.` (`docs/adlc.md`, section 2, the rule `PR post to Slack`), add these lines to your first `VERDICT` comment of the PR, after the `Head:` line. Then give the link of that comment (the link that `gh pr comment` prints) in your `REVIEW`.

In a story station, your task comes from the station, and you are a new reviewer in each round. When your task has the line, write the lines in your `VERDICT` comment, also when the PR has an older comment of a reviewer. Your report gives the comment id in place of the link.

- `Attention: <1 to 4> · <1 sentence why>`: how much attention a person must give to the review of this PR.
  - 1: only for information: no person needs to read it, or a short look is enough (for example a test, a typo, a generated file).
  - 2: read the focus files.
  - 3: read the focus files with care: the PR changes behavior that a user sees, or a shared helper.
  - 4: a person must read all of it: the PR touches security, money, public data, a release, or a change that is hard to undo.
- `Focus: <area> · <path>:<line> · <1 sentence why>`: 1 line for each file or part that a person must read with more care, at most 5 lines. Give the first changed line of that part. Write no `Focus:` line when the value is 1.

Give the value from the diff and the risk, not from your verdict: an `APPROVE` can have the value 4. The value does not change the merge gate.
