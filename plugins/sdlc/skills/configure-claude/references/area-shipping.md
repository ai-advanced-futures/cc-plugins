# Area `shipping`: `/ship`, `/steward`, and hosted PR Steward

In the column "Options", the first option is the recommended one, and the word in code font is the value for `--choose`.

| Step | Needs | Result | Options | Action |
|---|---|---|---|---|
| `shipping.ship` | `ship-host`, `claude-version`, `git-version`, `gh-login` | none | "Show the line" (`typed`) | Print the line `/ship`. Save `typed`. |
| `shipping.steward` | the same items | none | "Show the line" (`typed`) | Print the line `/steward`. Save `typed`. |
| `shipping.hosted-steward` | `host` | none | "Show the steps" (`by-hand`) | Print the steps of the section below. |

## `shipping.ship`

`/ship` commits and pushes the work, opens a pull request, reviews the change, corrects real problems, and watches the pull request until it is merged or closed. The person types it when a change is ready.

With the line, always print these 3 warnings:

- Run `git status` first. `/ship` can commit all changes, also new files, and it looks for secrets only in the names of files.
- Use a watch only where you trust each person who can push to the branch or merge into the base branch, because they can start programs on your computer.
- Claude is told not to merge, but the watch uses your sign-ins. Require an approval of another person, and turn auto-merge off for the pull request, or a merge is still possible.

Tell me more:

- In a public repository, `/ship` does not commit. Commit on a branch yourself, then type `/ship`.
- During the watch, keep the session open, the computer awake, and the branch checked out. The watch stops after 7 days. `/ship stop` ends it earlier.
- No watch starts in plan mode, in the mode `bypassPermissions`, or in a background session. Auto mode is the mode for a watch with no person.
- Plan and cost: it uses the tokens of the session. The review runs at the level `high`. `/ship low` costs less.
- On GitLab, Bitbucket and Azure DevOps, git needs a saved sign-in or a token, and `/ship` does not push with an API key, a cloud provider or HIPAA. On Windows, a watch needs Git for Windows and Claude Code v2.1.339 or later.
- Docs page: `ship-command`.

## `shipping.steward`

`/steward` watches a pull request that is already open. It handles conflicts, failed checks and review comments, with no review first. It commits corrections, and a commit can include your open changes. The pull request must be yours, with its branch checked out. The 3 warnings of `/ship` are also true here, and `/steward stop` ends it.

Tell me more:

- Plan and cost: it uses the tokens of the session.
- Docs page: `ship-command`.

## `shipping.hosted-steward`

Hosted PR Steward does the same work on the servers of Anthropic, with no open session. It is a public beta, and its design is not to approve or merge.

Read `choices.py get review.hosted-fit` first. For `not-available`, save `not-available` with no question. For `none` or `skipped`, ask the question of `review.hosted-fit` from the file of the area `review`, and save that answer.

The steps need an Owner of the Claude organization. A person with the permission Claude Ship Admin can do steps 3, 4 and 6. An owner of the GitHub organization must have installed and linked the Claude GitHub App, and steps 2 and 3 need admin rights and push access on the repository.

1. Add usage credits, and turn on the GitHub connector in **Organization settings > Connectors**.
2. Require 1 approval or more on the default branch, dismiss stale approvals, and keep the Claude GitHub App out of the bypass list. On a private repository, GitHub needs a paid GitHub plan for this.
3. Open `https://claude.ai/admin-settings/claude-ship`. When the repository is already in the table, go to step 4. If not, click **Add** and select it. When a dialog asks what Claude does on it, click **Not now**. When no dialog opens, Code Review starts at every push and is billed: click **Edit**, and change **Review runs** or turn **Code review** off.
4. Under the switch **Steward**, set **Runs for** to **Listed users only** and give the GitHub names of a few people. Then turn on the switch, and click **Turn on**.
5. Set a monthly limit at `https://claude.ai/admin-settings/usage`, under **Services**, in the row **PR Steward**. It has no limit until an Owner sets one.
6. In **Edit** of the repository, set **Steward** to **Manual (@claude steward)** for the first weeks. Click **Change** beside **Steward spend cap**, and enter the cap for 1 pull request.
7. Comment `@claude steward` on a test pull request of a person from step 4 who has write access. `@claude stop` ends the work.

Tell me more:

- Plan and cost: Team or Enterprise. Each run uses usage credits, and billing continues when a person turns usage credits off. To stop it, remove the label `claude-pr-steward-watching` from the open pull requests, and then turn off **Steward**.
- Files: none.
- Docs pages: `pr-steward`, `pr-steward-setup`.
