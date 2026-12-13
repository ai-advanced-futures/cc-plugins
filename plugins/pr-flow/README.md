# pr-flow

Drives a PR to green, approved and merged.

## Skills

| Skill | What it does |
|---|---|
| `pr-flow:getting-prs-green` | Makes the checks of a PR pass. It syncs the PR branch with its base, fixes each failed check from its CI log, and pushes. It does not merge and does not approve. |
| `pr-flow:getting-prs-approved` | Answers each open review comment of a PR until its review decision is `APPROVED`. It routes the review requests from the PR flow section of the contract and from CODEOWNERS. |
| `pr-flow:getting-prs-merged` | Turns on squash auto-merge for an approved PR and keeps its branch in sync with its base until GitHub merges it. |

The 3 skills use 1 shared loop (`references/`) and 2 scripts (`scripts/base_strict.py`, `scripts/pr_flow.py`).

## Steps that need code-review

pr-flow works alone. It reads the policy of a repository from `.claude/code-review/contract.md`, and writes no policy file. With no contract, the gates come from the CI config of the repository, and the PR flow section uses its defaults.

2 steps need the plugin `code-review`:

- `/code-review:setup` writes the contract, with its PR flow section.
- `code-review:reviewing-prs --approve` approves a PR. pr-flow never approves a PR.

## Only pr-flow holds the 3 skills

The plugin `code-review` held the same 3 skills under its own names. It does not hold them now. Call `pr-flow:getting-prs-green`, `pr-flow:getting-prs-approved` and `pr-flow:getting-prs-merged`. The names `code-review:getting-prs-<x>` do not exist.
