# The PR flow section of the contract

Section 5 of `.claude/code-review/contract.md` tells two skills what they can do with no person
present. `code-review:reviewing-prs --approve` reads it before it approves. `pr-flow:getting-prs-approved` Step 1 reads
it before it asks for a review. `scripts/pr_flow.py` is the only reader. For `approve` and `route`, it reads the contract from the
**base branch** of the PR, as GitHub reads CODEOWNERS. So a PR that changes section 5 does not
change the gate of its own approval: the new section applies after it merges.

## Format

```markdown
## 5. PR flow

- Unattended approval: owner-safe
- Allowed paths: none
- Code-owner protection: codeowners
- Review route: none
```

- The heading is the first line that matches `^##\s+(?:\d+\.\s*)?PR flow\s*$` (letter case
  ignored). The section ends at the next line that starts with `## `.
- Each setting is a bullet `- <key>: <value>`. The read removes HTML comments and backticks first.
  The 4 keys (letter case ignored) are below.
- `Unattended approval`: `advisory`, `owner-safe`, or `full`.
- The other 3 keys hold a comma-separated list. `none` or an empty value is an empty list.
- `Allowed paths`: CODEOWNERS patterns. A changed path that matches one is not protected.
- `Code-owner protection`: `codeowners`, CODEOWNERS patterns, or both. `codeowners` protects each
  path that the running account, one of its teams, or an email owner owns in the CODEOWNERS file of
  the base branch. A team whose membership cannot be read counts as owner.
- `Review route`: `@login` or `@org/team` entries. The review request passes `login` or
  `org/team`, with no `@`.

No contract file, no section, or a missing key gives the defaults above. An unknown level gives
`owner-safe`. An unknown key and a second line of a key are skipped. Each of these adds a note to
the JSON output of the script.

## The levels

When each other approve condition holds:

| Level | No protected changed path | 1 or more protected changed paths |
|---|---|---|
| `advisory` | comment: "PR flow is advisory" | comment: "PR flow is advisory" |
| `owner-safe` (also: no section) | approve | comment: "protected path: …" |
| `full` | approve | comment: "protected path: …" (only a pattern of Code-owner protection protects a path) |

A read error (the PR, its file list, the CODEOWNERS file) withholds the approval with the reason
`PR flow check failed: <cause>`. GitHub lists at most 3000 files of a PR, so a larger PR always
withholds when the script must read the file list.

## The review route

`pr-flow:getting-prs-approved` Step 1 asks the `Review route` entries. With no route, it waits 1 wake for
the review request that GitHub makes from CODEOWNERS, then escalates. It never asks other people,
and it stops on a draft PR. A review or a review request of a bot account does not count as a person asked.
