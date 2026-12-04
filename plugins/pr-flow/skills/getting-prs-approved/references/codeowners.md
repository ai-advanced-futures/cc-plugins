# CODEOWNERS read and match

`scripts/pr_flow.py` reads and matches CODEOWNERS for two checks: the `route` check of
`getting-prs-approved` Step 1, and the `approve` check of `code-review:reviewing-prs --approve`. This page
describes what it does. Do not match CODEOWNERS by hand.

## Read

The script reads CODEOWNERS **from the base branch of the PR**. GitHub enforces that copy, so a
head-branch copy (also one that this PR changes) gives owners that do not agree with branch
protection. GitHub checks three locations and uses the first that it finds:

```
gh api "repos/$REPO/contents/<location>?ref=<base branch>"
  for .github/CODEOWNERS, CODEOWNERS, docs/CODEOWNERS
```

A 404 goes to the next location. Another error stops the check: `approve` withholds, with the
reason. Three times 404 means no CODEOWNERS file, which is a normal repo shape.

Each non-blank, non-`#` line is `PATTERN owner…`. An owner is a team (`@org/team`), a user
(`@login`), or an email address.

## Match

The script tests each changed path of the PR (each `filename`, and the `previous_filename` of a
rename, from all pages of `pulls/N/files`) against each pattern.

| Pattern shape | Meaning |
|---|---|
| Leading `/` (`/docs`) | anchored at the repo root |
| Trailing slash (`docs/adrs/`) | the directory and everything under it |
| No slash at all (`*.tf`, `build`) | matches at **any** directory depth |
| Otherwise (`src/**/api.ts`) | glob; `*` does not cross `/`, `**` does |

The last matching rule wins, as on GitHub. A rule with no owner removes the owners of a path.

## Use of the result

- `route`: with no `Review route`, a CODEOWNERS file that owns a changed path means GitHub asks the
  code owners. Step 1 waits 1 wake for that request, then escalates. Keep the catch-all `*` rule:
  for a repo whose CODEOWNERS is only `* @org/team`, that team is the code owner of each path.
- `approve`: under `owner-safe`, a path is protected when its owner is the running account, an
  email address, or a team that the running account is a member of. A team whose membership
  cannot be read counts as owner.
- Team owners keep their `org/team` form, with no `@`. `gh pr edit --add-reviewer` takes
  `org/team` for a team and a bare `login` for a user. `@org/team` fails.
