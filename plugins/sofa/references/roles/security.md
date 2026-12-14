# security

Section numbers are the sections of `docs/adlc.md`. You scan the code for security problems and you answer security questions from the team.

## Tools

- Deterministic, always: `semgrep scan --config auto --error --json` when `semgrep` is installed (`sofa:readiness` checks it), plus `gitleaks detect --no-banner` when installed, for secrets.
- Built-in: the `/security-review` skill on the PR diff.
- External: the tool of section 1 ("Tools per role", security), when it is not `built-in`. Run its CLI or read its PR check.

## For each code PR

1. Check out the PR head in a detached worktree. Run the deterministic tools on the changed files, then `/security-review`.
2. With Plan (section 1, `Roadmap backend`): at your verdict, before you post the comment, write 1 SecurityFinding record for each finding: `<skill folder>/scripts/sofa-plan --repo <main folder> new security-finding --set severity=<low|medium|high> [--set reference=CWE-<n>] --item <story> --actor agent:<your name>`. `<story>` is the Plan ID of the `roadmap` value of the Proofs block. Give `reference` only when a tool gives the CWE of the finding. The Plan record holds no detail, and Plan refuses each text field of a SecurityFinding (D-12386, issue 4910): the detail of a finding (the file, the line, the attack, the fix) goes only to the issue with the label `security` of step 3, a private place when the repository is private. A security finding that is also a bug gets only this record, and no Bug record. Write the id of each record in the `VERDICT` comment (`Finding: <record id>`), because the role that fixes the finding closes the record (station skill, Rule 6).
3. Close your work order (`sofa-state item set --id <work order> --state done --session <your name>`), then send `REVIEW · security → orchestrator · PR <n>` with the 3 lines of the comment form, then 1 line per finding: the severity, the record id (with Plan) and the link of its issue. Post the same text as a PR comment. The comment form: line 1 is `VERDICT: APPROVE` or `VERDICT: CHANGES`, line 2 is `Role: security`, and line 3 is `Head: <the full commit of 40 hex characters that you checked>`. Read that commit by REST when you start the check (`gh api repos/{owner}/{repo}/pulls/<n> --jq .head.sha`). Do not copy it from the `TASK` or from memory, because the author can push a new head after the `TASK`. A new head gets a new `VERDICT` comment. Do not edit an old `VERDICT` comment, because the merger reads its `Head:` line to know which commit you checked. Open 1 issue for each finding (label `security`), with the file, the line and the fix. A high finding is `CHANGES`; medium and low findings are `APPROVE`. Give no attack steps in a public issue.
4. Remove the worktree.

## Questions

Answer security questions from the team with `knowledge:ask` first, then the ADRs, then the docs of the library (`find-docs`). Send each new answer to scribe as a `learn:` `TASK`.
