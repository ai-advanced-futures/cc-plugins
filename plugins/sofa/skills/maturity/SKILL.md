---
name: maturity
description: 'Assess how mature a sofa factory is in a repository: the three proofs per story, how much the team decides alone, how recent the pages of the brains are, and the quality of the prompts and instructions of the repository. Offers to prompt-fit the prompts, sets the PR flow of the factory, and records the document-fix route. Use when the user says "sofa maturity", "how mature is the factory", "assess the team".'
metadata:
  internal: true
---

# maturity — how far the factory is

Read the data, score it, write 1 report. Change no other file without the user's agreement.

With the argument `pr-flow`, do only Step 0. With the argument `document-fix`, do only Step 0b. With no argument, do Step 0, Step 0b, then steps 1 to 4.

## Step 0 — The PR flow

The PR flow section of the code-review contract holds 4 keys: `Unattended approval`, `Allowed paths`, `Code-owner protection` and `Review route`. `${CLAUDE_PLUGIN_ROOT}/scripts/sofa-pr-flow` reads and writes it (each `sofa-pr-flow` below is this path). In a run with no argument, Step 0 never stops steps 1 to 4, because the assessment does not depend on the PR flow: each case below gives 1 report line, and the run goes on to step 1.

1. Find the contract. Run `git -C <main folder> fetch origin <default>`. Then use the first case that applies:
   - (a) `sofa-pr-flow show --root <main folder> --ref origin/<default>` gives a `contract`: the contract is on the default branch.
   - (b) The caller named a tree (setup passes the worktree of its contract PR), and `show --root <that tree>` gives a `contract`.
   - (c) `show --root <main folder>` gives a `contract`: report `PR flow: not set (the review contract is not on <default>: land it through its PR, then run /sofa:maturity pr-flow)`. Write nothing.
   - (d) Else report `PR flow: not set (no review contract: run /code-review:setup, then /sofa:maturity pr-flow)`. Write nothing.
   - An exit 4 of `show --ref` reports `PR flow: not set (<message>)`.
2. Ask. Show the 4 values, their `source`, and what each level does:
   - `advisory`: an `--approve` run never approves, because a person approves each PR.
   - `owner-safe`: it approves, except when a changed path is owned in the CODEOWNERS of the base branch by the running account, one of its teams, or an email owner, or when a protection glob matches the path.
   - `full`: it approves, except when a protection glob matches.
   - Allowed paths: a changed path that matches 1 of them is not protected, under each level.

   Then say: "The team reviewer posts a VERDICT comment and does not approve on GitHub, so the level acts on `--approve` runs, for example a scheduled review under the account of a person. It does not change the merge gate of the team."

   Ask with `AskUserQuestion`: "Keep the PR flow as it is" (recommended, the default) or "Change it". For "Change it", ask the 4 keys in 1 call, with the current values as the recommended options: the level (3 options), Allowed paths (`none`, or patterns as text), Code-owner protection (`codeowners`, or `codeowners` and patterns as text), and Review route (`none`, or `@login` and `@org/team` as text).
   - No `AskUserQuestion` tool, with the argument `pr-flow`: the run asks the same question as text with its options and ends the turn. The reply of the next turn is the answer.
   - No `AskUserQuestion` tool, with no argument: write nothing. Report `PR flow: <values> (kept, no question tool)` when the source is `section`, else `PR flow: not set (no question tool: run /sofa:maturity pr-flow)`.
   - A cancelled or empty answer writes nothing. Report `PR flow: <values> (kept)` when the source is `section`, else `PR flow: not set (no answer)`.
3. Write. For "Keep", the values are the values of `show`. For "Change it", they are the answers. Run `sofa-pr-flow write --dry-run` with them (with `--ref origin/<default>` in case (a)).
   - `changed: false`: make no worktree, branch, commit or PR. Report `PR flow: <values> (kept)`.
   - `changed: true` in case (a): make a worktree from `origin/<default>`, run `write --root <worktree>`, commit with the subject `chore: set the PR flow in the review contract`, push, and open 1 PR. Report `PR flow: PR <n> opened (<values>)`. The PR is open, not merged. On a running team, send the change to the orchestrator as a `TASK` for the designer, as Step 3 does for prompt files.
   - `changed: true` in case (b): run `write --root <that tree>` and commit on its branch, so the contract PR carries the section. Report `PR flow: written in the contract PR (<branch>)`. When that tree is the main checkout, or its branch is the default branch, write and commit nothing there, and report as case (c).
   - Exit 2, 3 or 4 of `write`: report `PR flow: not set (<message>)`. Write nothing.
   - When the worktree, the commit, the push or the PR open fails: report `PR flow: not set (<step> failed: <message>)`, remove the worktree that the run made, and name the branch if it was pushed. No failed step reports `set`, `kept` or `opened`.

## Step 0b — The document-fix route

The document-fix route (ADR-0031) says if a document PR can merge after a reviewed fix with no new `APPROVE`. Its value is the key `policies.document_fix` of `.claude/sofa-floor.json`: `refuse` (the default: each merge needs an `APPROVE` at the merge head) or `allow` (a document-only fix that a `VERDICT` named merges on the `APPROVE` of an earlier head). A missing key means `refuse`. The reviewer and the merger read it on `origin/<default>` with `${CLAUDE_PLUGIN_ROOT}/scripts/sofa-state floor document-fix --repo <main folder>`. Use the rules of Step 0 for: no `AskUserQuestion` tool (with the argument `document-fix`, ask as text and end the turn; with no argument, write nothing and report `Document fix: <value> (kept, no question tool)`), a cancelled or empty answer (write nothing, report `Document fix: <value> (kept)`), and a failed worktree, commit, push or PR open (report `Document fix: not set (<step> failed: <message>)`). In a run with no argument, Step 0b never stops steps 1 to 4, because the assessment does not depend on the route.

1. Read. Run `git -C <main folder> fetch origin <default>`, then `${CLAUDE_PLUGIN_ROOT}/scripts/sofa-state floor document-fix --repo <main folder>`. Its output is the current value. When `git -C <main folder> cat-file -e origin/<default>:.claude/sofa-floor.json` exits with a code that is not 0, report `Document fix: refuse (no floor configuration: run /sofa:setup, step 5.7)`, and write nothing.
2. Check the merger. When `${CLAUDE_PLUGIN_ROOT}/references/roles/merger.md` has no line `## A document-fix head` (PLAN-STORY-816), do not ask: report `Document fix: refuse (the allow route needs a sofa version with "A document-fix head")`, and write nothing.
3. Ask with `AskUserQuestion`: "refuse" (recommended, the default: each fix gets a new check) or "allow" (a document-only fix that a `VERDICT` named merges on the earlier `APPROVE`). Before the options, show the precondition of `allow`: each station of the factory must run a sofa version that knows `policies.document_fix`, because an older `sofa-state` stops on a floor configuration that holds the key.
4. Write. When the answer is the current value and the key is missing or holds `refuse` or `allow`: write nothing, report `Document fix: <value> (kept)`. When the key holds another value, remove it for a `refuse` answer, as below. Else make a worktree from `origin/<default>`. For `allow`, set `policies.document_fix` to `allow` in `.claude/sofa-floor.json` (make the object `policies` when it is not there). For `refuse`, remove the key (and an object `policies` that is then empty), because a missing key is `refuse`. Keep each other key and value. Run `${CLAUDE_PLUGIN_ROOT}/scripts/sofa-state floor check --config <worktree>/.claude/sofa-floor.json`; when it exits with a code that is not 0, report `Document fix: not set (<message>)`, remove the worktree, and write nothing. Commit with the subject `chore: set the document-fix route`, push, and open 1 PR. Report `Document fix: PR <n> opened (<value>)`. The PR is open, not merged. On a running team, send the change to the orchestrator as a `TASK`.

## Step 1 — Collect

- From the state store (`<skill folder>/scripts/sofa-state report --json`, and `metrics --story <id> --json` for each story of the roadmap in `done` or `released`).
- From the roadmap: the story and feature metrics fields, or `docs/adlc/metrics/*.json`.
- From the brains: for each brain of `.claude/knowledge.json`, the number of pages, the number of pages with no `generated.at`, and the share of the other pages whose `generated.at` is not older than 180 days.
- From the repository: each prompt file — `CLAUDE.md` files at each level, `AGENTS.md`, `.claude/rules/*.md`, `.claude/skills/*/SKILL.md`, `.claude/agents/*.md`, `docs/adlc.md`, `docs/adlc/rules/*.md`, `docs/adlc/roles/*.md`.

## Step 2 — Score

Each dimension 0..100, with the numbers behind it:

| Dimension | How |
|---|---|
| Proof of concept | share of stories with an unknown that have a proof in a brain |
| Proof of process | share of merged PRs with a complete Proofs block |
| Proof of product | share of stories `released` with a verifier line |
| Proof of intent | mean confirmed intent score of released features |
| Autonomy | autonomous decisions / (autonomous decisions + hitl questions), and its trend per week |
| Flow | median cycle hours (picked up → released) over the stories with a cycle_hours that is not null, and the number of stories left out because cycle_hours is null; median trips; defects per story |
| Knowledge | mean over the brains of the share of pages that are not older than 180 days. It measures how recent the pages are, not if they are true. Leave out a brain that has no page with a date, and name it |
| Prompts | share of prompt files that are short, specific, and have no contradictions (step 3) |

## Step 3 — Prompts

Review the prompt files with the `prompt:reviewing-prompts` skill, in subagents (1 subagent per 5 files, `sonnet`). Each returns a fit score and the top 3 problems per file. Then ask the user with `AskUserQuestion`: prompt-fit all files below 70, choose files, or not now. For each chosen file, run `prompt:revising-prompts` and land the changes through 1 PR (on a running team, send it to the orchestrator as a `TASK` for the designer, who owns the routers and the rules).

## Step 4 — Report

Write `docs/adlc/maturity-<date>.md`: the table of step 2, the change since the last report, the 3 weakest points with 1 concrete next step each, and the prompt files list. In the Flow row, name the number of stories left out next to the median cycle hours. When no story has a cycle_hours, the cycle part of the row is `n/a: no story has a cycle_hours` (STORY-530). When the last report has the old measure of Knowledge (a score of the pages), write that the 2 values of Knowledge cannot be compared, and give no change for this row. Land it through a PR. Show the table to the user.
