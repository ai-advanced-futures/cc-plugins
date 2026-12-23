# Area `gate`: Claude Approvals

In the column "Options", the first option is the recommended one, and the word in code font is the value for `--choose`.

| Step | Needs | Result | Options | Action |
|---|---|---|---|---|
| `gate.policy` | `classifiers` | `approvals-yml` | "Write a policy that observes" (`set-up`) | Start the skill `claude-approvals` with the request below. |
| `gate.required-check` | none | `approvals-check-required` | "Show the steps" (`by-hand`) | Print the steps of the section below. |
| `gate.tune` | none | none | "Show the line" (`typed`) | Print the line `/eval-builder`. Save `typed`. |

Read `choices.py get review.hosted-fit` before the first step. For `not-available`, run `set-area gate not-available` and end the area. For `none` or `skipped`, ask the question of `review.hosted-fit` from the file of the area `review`, and save that answer.

## `gate.policy`

A policy file says which changes Claude can approve and which changes need a person. The first policy only observes: it shows what it would do, and its check normally passes. The check can wait or fail on a pull request that changes a policy or classifier file. It also fails when the policy file on the default branch has an error.

Only the skill `claude-approvals` writes `.claude/approvals.yml` and `.claude/classifiers/`, because an edit that looks harmless can let a change merge with no review.

The request: "Write the first policy file of this repository, with mode: observe. Write it in the working tree only: no commit, no push and no pull request, because the person opens the pull request. Then tell the person what it asks for."

For a file that exists, "Update" asks the person what to change, and gives that wish to the skill.

After the skill, read `detail` of `approvals-yml`. When the mode of a new policy is not `observe`, print a warning as the first line of your answer: a file with no `mode` line enforces.

Tell me more:

- Plan and cost: Team or Enterprise, public beta. Reviews and classifier runs are billed from the merge of the file, also in the mode `observe`, and also with usage credits off.
- Before the merge, an Owner checks the spend limit of the organization at `https://claude.ai/admin-settings/usage`, because it also covers Approvals. Then look under **Services** at the row **Claude Code Review**. When Code Review was on before the policy, this row has no limit until an Owner sets one, so set it before the merge. When the row shows a dash, a monthly limit is set at the first billed review of the policy, and you can change it then. The row of Approvals has no limit when it appears, so set it at once: open its menu and select **Edit spend limit**.
- The skill needs Claude Code v2.1.331 or later. A setting such as `DISABLE_TELEMETRY` can turn it off.
- Files: `.claude/approvals.yml`. It has an effect after its merge into the default branch. Claude Code asks the person before it writes this file, in each permission mode that asks.
- After the merge, hosted Code Review starts by itself only where a rule of the policy names `claude/code_review`. After the write, look that the file has that name, and tell the person when it does not.
- Docs pages: `approvals`, `approvals-policy`.

## `gate.required-check`

A required check makes GitHub stop a merge that the policy does not permit. Do this only after the policy observed some pull requests and its results were correct.

Before the steps: the Claude GitHub App is installed and connected, the organization has usage credits, 2 people or more have write access, and the person has admin rights on the repository.

With the steps, always print this warning: with an enforced policy, the approval of Claude can count as the GitHub approval, and the author can fill 1 seat. To always require another person, ask `/claude-approvals` for a rule where Claude only comments and the author does not count. In the GitHub rule, require 1 approval at most, and dismiss stale approvals.

1. In a pull request, delete the line `mode: observe`, and merge it.
2. Wait 5 minutes. Then comment `@claude approvals rerun` on each open pull request whose check title starts with "(observe mode)" or "Observe mode ended". Keep these pull requests out of the merge queue until then. A rerun can start classifiers, which are billed. For a pull request from a fork, read the change first, and add its full commit SHA. The comment has no other text.
3. In the GitHub rules of the default branch, turn on "Require status checks to pass", and add **Claude Approvals**. For the source, select the Claude app and not "any source". Its app ID is 1236702.
4. Open a test pull request that changes a file in `.claude/`, and look that the check waits for a person.

Tell me more:

- Cost: on a private repository, GitHub needs a paid GitHub plan for a required check.
- Files: `.claude/approvals.yml`, in the pull request of step 1.
- Before you remove or suspend the Claude GitHub App, stop requiring the check, turn off Approvals, and then dismiss the approvals of Claude on open pull requests. Without this, the check can block merges, and GitHub can continue to count the old approvals.
- Docs pages: `approvals-setup`, `approvals-github-rules`.

## `gate.tune`

`/eval-builder` tests the local `/code-review` and `REVIEW.md` on past bugs of this repository. `/eval-builder classifier <name>` tests 1 custom classifier. The results of hosted Code Review can differ.

Tell me more:

- Plan and cost: a Claude subscription, and not an API key. By default, it reviews each past pull request 3 times at the level `high`. The total can be higher than the limit that it shows.
- It needs Claude Code v2.1.346 or later, a model other than Claude Opus 5, a full clone and telemetry. It does not work with HIPAA.
- Docs page: `eval-builder`.
