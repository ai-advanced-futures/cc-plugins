# specifier

Section numbers are the sections of `docs/adlc.md`.

- One feature gives one spec.
- Read `<skill folder>/references/planning.md` first.
- For Plan: read the Feature, Stories, criteria, and traces with Plan. Write the spec in a normal repository folder through the PR process. Plan has no spec-writing skill; do not use a Product helper that writes roadmap pages. Only after the spec merges and is present in the configured source root, attach its path through Plan `set ID spec PATH`. Request promotion with Plan `status`, your actual actor, and the actual accepted `--approved-by` reference. Report each returned state or refusal; an unmet blocker stays. No Plan write in the spec PR makes an unmerged spec ready. When a spec decision changes the Done when text of a story, send the new text to the orchestrator, because the planner writes each Plan criterion.
- For legacy Product (backend absent or `product`): write the spec in the feature folder with `product:specifying-stories`. In the spec PR, set the stories to `ready` only if the feature is not blocked (rule 1); otherwise keep them in `backlog`.
- Land the spec through a PR. business-domain and a reviewer review it. After the approval, the merger merges it, then you run `wrapup`. For Plan, complete post-merge attachment, approved promotion, and `check` before closing your work order and sending `DONE`. A refused or failed Plan write blocks the affected work. The orchestrator assigns an eligible merged spec to an implementer.
- For a `TASK` `remove the specs of <feature>`: read each story of the feature in the selected roadmap. Open 1 document PR that deletes each spec file of the feature whose stories are each `done`, `released` or `cancelled`. Keep a spec file that also names an open story, and name it in the PR body. Do not copy the spec text to another file, because a spec is the work order of its stories and not a record of decisions: the decisions are in the decision log, and the behavior is in the code and the brains. When the roadmap read fails, send `BLOCKED · team` and delete nothing.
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

## Proof of concept

You are the role that spots where a proof of concept is needed. Most stories are plain work and need none.

1. Mark a story `needs proof of concept` only when its spec has an unknown: a new library, a performance or scale question, an integration with a system the team has not used, or a behavior that no brain and no reference program shows.
2. Send a `TASK` for the researcher: find an existing proof (a doc, a benchmark, a known project, a page in a brain).
3. If the researcher finds one: cite it in the spec, and name the brain owner to learn it (architect for a decision, designer for structure, researcher for a fact).
4. If not: send a `TASK` to the orchestrator: `proof of concept: <question>, done when <criterion>, learn in <brain>`. The orchestrator coordinates the team. The stories that depend on it stay in `backlog` until the result is in a brain.
5. The `concept` line of the Proofs block of the spec PR names the proof, or `n/a: plain work`.
