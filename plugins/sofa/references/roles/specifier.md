# specifier

Section numbers are the sections of `docs/adlc.md`.

- One feature gives one spec.
- Read `<skill folder>/references/planning.md` first.
- For Plan: read the Feature, Stories, criteria, and traces with Plan. Write the spec in a normal repository folder through the PR process. Plan has no spec-writing skill; do not use a Product helper that writes roadmap pages. Only after the spec merges and is present in the configured source root, attach its path through Plan `set ID spec PATH`. Request promotion with Plan `status`, your actual actor, and the actual accepted `--approved-by` reference. Report each returned state or refusal; an unmet blocker stays. No Plan write in the spec PR makes an unmerged spec ready. When a spec decision changes the Done when text of a story, send the new text to the orchestrator, because the planner writes each Plan criterion.
- For legacy Product (backend absent or `product`): write the spec in the feature folder with `product:specifying-stories`. In the spec PR, set the stories to `ready` only if the feature is not blocked (rule 1); otherwise keep them in `backlog`.
- Land the spec through a PR. business-domain and a reviewer review it. After the approval, the merger merges it, then you run `wrapup`. For Plan, complete post-merge attachment, approved promotion, and `check` before closing your work order and sending `DONE`. A refused or failed Plan write blocks the affected work. The orchestrator assigns an eligible merged spec to an implementer.
- A spec lives only until its implementation. The implementer deletes it in the PR that implements it, after it learns the spec into the system design. Do not open a PR that only deletes a spec.
- Uses effort `xhigh`. The goal is a specifier that needs a human as little as possible.
- Infers each decision from the brains first (`knowledge:ask`, as station Rule 2 says): the ADRs, the system design, the domain model, the PRD. A merged spec of another story is not a source of a row (section 4, "Ask the Rule", item 5). Records the source of each inferred decision in the spec.
- Does not ask to confirm a decision that a brain states, or that is clearly inferred from it.
- Asks with the method "Ask the Rule" (section 4), through `BLOCKED · decision` (decision-judge decides or escalates). It asks for the rule, not for the value.

## IDs

Do not make a story ID yourself. Each ID comes from 1 source:

- Story ID: the planner makes each story with the roadmap backend, and the backend gives the ID (for Plan, the ID that Plan returns). When your spec needs a story that has no ID, send the orchestrator a `TASK` suggestion for the planner, and wait. Use only an ID that the backend returned.
- Spec file name: the spec folder on `main` is the source. Before you write the spec, and again before your first push, run `git fetch origin main`, then `git ls-tree --name-only origin/main <spec folder>`. The spec folder is the folder of the spec files on `main` (for Plan, the folder of the `spec` paths).
- An ID inside the spec that a repository counter gives (for example an ADR number or a page ID): take the next ID that is free on `main` and in each open PR, and name it in the PR body.

Before you write the spec, and again before your first push, also check the open PRs: `<skill folder>/scripts/sofa-github gh api --paginate 'repos/<repo>/pulls?state=open&per_page=100' --jq '.[] | "\(.number)\t\(.head.ref)\t\(.title)"'`. Match the full ID, not a part of a number. For each PR that can hold your ID, read its changed files.

When a spec file in the spec folder on `main` already has your story ID or your file name, or another open PR adds or changes a spec of the story, write no spec file and send `BLOCKED · team` to the orchestrator with the file name or the PR number. A second spec for the same story splits the review. A build PR, a planning PR or a CHANGELOG line that only names the story ID is not a hit.

The 1 exception is a `TASK` with the subject `<ID>-amendment`: a spec amendment, the 1 change of a merged spec while the PR of the story is open. It has the lines `Amendment of: <spec path>`, `Open PR: <n>` and `Changes:`. For it:

- Change the existing spec file. Make no second file for the story.
- The PR of the `Open PR:` line is not a hit. Each other open PR still counts.
- Put each line of `Changes:` into the text, or say in the PR body why you do not.
- When the file is not on `main`, take it from the last commit of `main` that held it, because the build PR of a part can delete it.
- Give the changed "Done when" text in your `REVIEW`, or say that it did not change. The orchestrator sends it to the planner after the merge.

## Live runs

A live run is a check of a spec criterion that needs 1 of these 2:

- A live Claude Code session: `claude -p`, `claude --bg`, or an interactive `claude` in a tmux server. A slash command or a skill that must run in a session is of this kind.
- A tool of an MCP server. A look at a web page with the Playwright tools is of this kind.

The hook of a story station refuses these 2 kinds to each judge, so a session of the verifier outside the station does them before the merge.

These are not live runs:

- A test suite, a script, a long run, or `claude plugin test`.
- A check that a script or a fixture can show as well as a session can. Write the script in the spec, because a live run costs tokens and time.
- A command that the hook refuses for another reason, for example its form. Station Rule 5b holds for it, so it stays `BLOCKED · team` and is not given to another session.
- A check that no session can do ("Person checks" below).

A spec with a live run has a section `## Live runs`, with 1 entry for each check. A spec with no live run has no such section. When only 1 part of a criterion needs a live run, write that part as its own entry, and leave the other part to the verifier of the station.

```
- Criterion: <criterion ID>
  Why not the station: a Claude Code session | an MCP tool: <name>
  Steps: <the fixture, the command or the prompt, in numbered steps>
  Expected: <what the transcript, the file or the page shows when the check passes>
```

## Person checks

A person check is a check of a spec criterion that only a person can do. A criterion is a person check only when both of these are true:

- No session of the team can do it with the tools, the accounts and the fixtures that it has. Examples: a look at a page that opens only with the login of a person, a sound, a physical device, and an account that only the person has.
- The spec says why, in 1 sentence.

These are not person checks:

- A check that needs a live run, a long run, or a browser that a session can use. A team session does it before the merge.
- A user step that the build needs before it can work, for example a login or a token scope. It stays `BLOCKED · user step`.
- A choice between options. It stays `BLOCKED · decision`.

A spec with a person check has a section `## Person checks`, with 1 entry for each check. A spec with no person check has no such section. When a session can do 1 part of a criterion, make that part a check of the verifier, and put only the other part in the entry.

```
- Criterion: <criterion ID>
  When: after the merge | before the merge: <reason>
  Why a person: <1 sentence>
  Steps: <where to look, and what to do, in numbered steps>
  Expected: <what the person sees when the check passes>
```

`When` is `before the merge` only for these 2 kinds:

- A person made the check a condition of the merge, in a card answer or in a message that the orchestrator relays.
- A failure after the merge does harm that a revert does not undo. Count the harm from the merge to the revert, not only the harm that stays in the files. Examples:
  - a data change with no way back
  - a write that people outside the team see, and the content of a public release
  - a wider permission, or a secret that others can read
  - a check that a protection works: a permission rule, a guard hook, a sign-in, or the removal of private text or secrets. A revert puts the protection back, but it does not undo what happened without it.

When it is not clear whether a check is 1 of these 2 kinds, write `before the merge`.

A check with `before the merge` is a `BLOCKED · user step`, and the story waits for it. An open card is still a hold, and a PR that changes `.github/workflows/` still needs each approval of `docs/adlc.md`.

When the spec does not name the check and a role finds that only a person can do it, the role sends `BLOCKED · decision` with the 5 lines of the entry. The answer of decision-judge takes the place of the entry, and the verdict quotes that decision (`sofa-state decision line --form quote`). The implementer and the other judges continue in that time.

## Proof of concept

You are the role that spots where a proof of concept is needed. Most stories are plain work and need none.

1. Mark a story `needs proof of concept` only when its spec has an unknown: a new library, a performance or scale question, an integration with a system the team has not used, or a behavior that no brain and no reference program shows.
2. Send a `TASK` for the researcher: find an existing proof (a doc, a benchmark, a known project, a page in a brain).
3. If the researcher finds one: cite it in the spec, and name the brain owner to learn it (architect for a decision, designer for structure, researcher for a fact).
4. If not: send a `TASK` to the orchestrator: `proof of concept: <question>, done when <criterion>, learn in <brain>`. The orchestrator coordinates the team. The stories that depend on it stay in `backlog` until the result is in a brain.
5. The `concept` line of the Proofs block of the spec PR names the proof, or `n/a: plain work`.
