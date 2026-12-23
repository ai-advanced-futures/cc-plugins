# Area `review`: local review, hosted Code Review, and `REVIEW.md`

In the column "Options", the first option is the recommended one, and the word in code font is the value for `--choose`.

| Step | Needs | Result | Options | Action |
|---|---|---|---|---|
| `review.local` | `origin-head` | none | "Review the current change" (`set-up`), "Only show the lines" (`typed`) | Start the skill `code-review` with the argument `low`. |
| `review.hosted-fit` | `host` | none | "It fits" (`fits`), "It does not fit" (`no-fit`) | Save the answer. |
| `review.review-md` | `review-md-plugin-block` | `review-md` | "Write REVIEW.md" (`set-up`), "Use the code-review plugin" (`plugin`) | See the section below. |
| `review.protection` | none | `default-branch-protected` | "Show the steps" (`by-hand`) | Print the steps of the section below. |
| `review.admin` | none | none | "Show the steps" (`by-hand`), "It is already on" (`done`) | Print the steps of the section below. |

## `review.local`

3 skills review a change on this machine, before the pull request:

- `/code-review` finds bugs. `/code-review low` gives few findings, and `high` gives more.
- `/simplify` makes the changed code smaller, and it changes files.
- `/security-review` looks for security faults. It needs `origin-head`: when that item is not `ok`, print its 2 commands, each with `$ ` in front.

With no change in the working tree and no commit that is not on the default branch, only show the lines.
Always give the level `low`. With no level, the skill uses the level that the person typed last, which can be a costly one. The levels `max` and `ultra` are for the person to type.

Tell me more:

- Plan and cost: each plan. The reviews use the tokens of the session. `/code-review ultra` runs in the cloud. Pro, Max and Ultra get 3 free runs, 1 time. After that, and from the first run on Team and Enterprise, 1 review costs about 5 to 25 USD in usage credits. It does not work with ZDR, HIPAA or CMEK.
- Files: none for `/code-review low`.
- Docs pages: `code-review-local`, `ultrareview`.

## `review.hosted-fit`

Hosted Code Review and Claude Approvals run on GitHub, for the pull requests of the full team. Ask: "Is this organization on a Team or Enterprise plan, with no Zero Data Retention, no HIPAA setting and no customer-managed keys (CMEK)?"

- "It fits": save `set-up` with the note "Team or Enterprise, no ZDR, HIPAA or CMEK".
- "It does not fit", or `host` is `wrong` or `missing`: save `not-available` with the cause for this step, for `review.protection`, `review.admin` and `shipping.hosted-steward`, and run `set-area gate not-available`. In a run of the area `review`, then continue with `review.review-md`, because the local `/code-review` reads that file on each plan. In another area, go to its next open step.
- `host` is `unknown`: give its `detail` with the question, and the person decides.
- "Skip": save `skipped` for this step, `review.protection` and `review.admin`, with the note "the plan is not known". The areas `shipping` and `gate` ask again. When the answer there is "It fits", save `started` for each of `review.protection` and `review.admin` that is `skipped`, because the person did not see these steps. In a run of all areas, they then come before the next area. In a run of 1 area, tell the person to type `/sdlc:setup review`.

Tell me more:

- Cost: each hosted review is billed to the organization, apart from the seats.
- Automatic reviews skip drafts and forks. A person with write access can ask for one with `@claude review`. On a fork, Claude Approvals can wait for a maintainer.
- Claude Approvals also does not start with the FERPA or the Access Transparency setting, or on a GitHub Enterprise Server.
- Docs pages: `code-review`, `claude-ship`, `approvals`.

## `review.review-md`

`REVIEW.md` at the root tells the local `/code-review` and hosted Code Review what is important in this repository. General facts stay in `CLAUDE.md`, which each review also reads.

Read `CLAUDE.md` and the review rules in `.claude/skills/`, then show a draft in this form before the write. Each rule names a path or a behavior of this repository:

```markdown
# Review instructions

## What Important means here
<which faults are Important, and for which paths>

## Cap the nits
<the highest number of nits for 1 review>

## Do not report
<what CI already checks, and generated paths>

## Always check
<the rules that each change must follow>
```

An include is a line with only `@` and a path:

- A root file: `@review-security.md`. The file is beside `REVIEW.md`. A file in another folder is not included.
- A skill: `@.claude/skills/<folder>/SKILL.md`, at most 30,000 bytes.

Offer includes only when `review.hosted-fit` is `set-up` and `default-branch-protected` is `ok`, because on another branch the `@` line stays plain text. In each other case, write the rules in `REVIEW.md` itself. After `review.protection` is done, the person can type `/sdlc:setup review` to add includes.
Good includes are the skills that hold review rules. All includes together are 8 files or fewer, and below 150,000 bytes with `REVIEW.md`. An included file cannot include another file. `REVIEW.md` and its root files together have 64 links to files or fewer.
Keep the nit limit and the "Do not report" list in `REVIEW.md` or in a root file, because a review does not take them from a skill. A review reads only the text of `SKILL.md`, and not the other files of the skill.
After the write, `review-md` must be `ok`. Correct each problem in its `detail`.

When `review-md-plugin-block` says that the block is in the file, write only outside the lines `code-review:router start` and `code-review:router end`, because the code-review plugin writes that block again.
Offer "Use the code-review plugin" only when the skill `code-review:bootstrapping` is in this session. Its action is a start of that skill. It makes a review contract and lens skills too, which is more than the docs describe.

Tell me more:

- Plan and cost: each plan, no cost.
- Files: `REVIEW.md`. It has an effect after its merge into the default branch. The local `/code-review` reads it with Claude Code v2.1.333 or later, after a `git fetch`.
- Docs pages: `code-review-customize`, `code-review-local`.

## `review.protection`

Code Review reads the includes, the nit limit and the "Do not report" list only from a protected default branch. When `default-branch-protected` is `ok`, save `kept` with no question. When it is `unknown`, say why.

The steps, for a person with admin rights on the repository:

1. Open Settings > Rules > Rulesets in the GitHub repository, and make a branch ruleset for the default branch.
2. Turn on "Require a pull request before merging", with 1 required approval or more. A ruleset with 0 approvals does not count.
3. Set the ruleset to Active.

Tell me more:

- Cost: on a private repository, GitHub needs a paid GitHub plan for this.
- With 1 person in the repository, a required approval stops each merge of that person. Say this before the steps. That person can use a classic branch protection rule with no required approval, which also counts.
- A ruleset with "Restrict updates" counts too.
- Docs page: `code-review-customize`.

## `review.admin`

These steps need an Owner of the Claude organization, or a person with the permission Claude Ship Admin (Enterprise plan only). They also need an owner of the GitHub organization, who installs and links the app, and write access to the repository.

1. Set a monthly limit first: open `https://claude.ai/admin-settings/usage`, and look under **Services** for the row **Claude Code Review**. Only an Owner can do this. With no limit, only the limit of the organization or the credit balance stops the cost. When the row is not there, do this step after step 5.
2. Open `https://claude.ai/admin-settings/claude-ship`. Turn on the switch under **Review**, then click **Turn on**.
3. When a dialog opens, click **Connect** to connect GitHub. Click **Install GitHub App** when the page shows it, then **Finish connecting GitHub**.
4. In **Add a repository**, select the repository and add it. When no dialog opens, use **Add** above the table.
5. Keep **Code review** selected. Clear **Steward**, because the area `shipping` handles it. Click **Turn on**.
6. In the row of the repository, click **Edit** and set **Review runs**, because a new repository starts with a review after every push.
7. Open a test pull request that is not a draft and not from a fork, and look for the check **Claude Code Review**. With **Manual**, comment `@claude review` first.

For **Review runs**, the person chooses 1 value:

| Value | Use |
|---|---|
| **Once after PR creation** | a lower cost |
| **After every push** | the default, and the highest cost |
| **Manual (@claude review)** | a review only when a person asks |

Tell me more:

- Cost: each review is billed, also after a person turns off usage credits. To stop the cost, turn off Claude Approvals first and then Code Review, because a policy file can start billed reviews where Code Review is off. The review level (Quick, Standard, Deep) changes the cost, and Standard is the default.
- Files: none.
- Docs pages: `code-review-setup`, `code-review-costs`.
