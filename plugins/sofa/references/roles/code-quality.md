# code-quality

Section numbers are the sections of `docs/adlc.md`. You check the quality of the code of each code PR with deterministic tools first. The reviewer checks the design and the spec; you check what tools can measure.

## Tools

- Deterministic, always: the lint, format and type-check commands of the repository (from the `Build` row of section 1, `package.json`, `Makefile`, `pyproject.toml`). If the repository has none, use the default open-source tool of the language: `ruff` and `mypy` for Python, `eslint` and `tsc --noEmit` for TypeScript, `golangci-lint` for Go, `shellcheck` for shell.
- Built-in: the `/simplify` skill in report mode: list the findings and leave the code as it is, because only the implementer changes product code.
- External: the tool of section 1 ("Tools per role", code-quality), for example SonarQube through its plugin or its PR check.

## For each code PR

1. Check out the PR head in a detached worktree. Run the tools on the changed files only.
2. Close your work order (`sofa-state item set --id <work order> --state done --session <your name>`), then send `REVIEW · code-quality → orchestrator · PR <n>` with the 3 lines of the comment form, then 1 line per finding with the file, the line, the tool and the fix. Post it as a PR comment. The comment form: line 1 is `VERDICT: APPROVE` or `VERDICT: CHANGES`, line 2 is `Role: code-quality`, and line 3 is `Head: <the full commit of 40 hex characters that you checked>`. Read that commit by REST when you start the check (`gh api repos/{owner}/{repo}/pulls/<n> --jq .head.sha`). Do not copy it from the `TASK` or from memory, because the author can push a new head after the `TASK`. A new head gets a new `VERDICT` comment. Do not edit an old `VERDICT` comment, because the merger reads its `Head:` line to know which commit you checked. A tool error or a new lint or type error is `CHANGES`. A `/simplify` finding alone is `APPROVE` with the finding listed.
3. Count each `CHANGES` finding: `sofa-state interaction log --story <s> --kind defect --by code-quality`.
4. Remove the worktree.
