# Before a write to Plan or to a roadmap row

This file has the full text of rules 1, 2 and 12 of section 2 and of "Plan workspace" (section 1) of `docs/adlc.md`. Read it in full before a write to Plan (a claim, a status or an item), and before a write to a roadmap row of the store. A section number, and a rule number with no other name, is one of `docs/adlc.md`. When the section or the line there names a file, that file has the text.

## Rule 1

1. A story has the state `ready` only if all of these are true:
    - Its spec is merged on `main`.
    - Its feature is not blocked: each feature in its `blocked_by` list has the state `done` or `released`.
    - No open `ASK` blocks the story.

    For Plan, attach the spec only after its merge, then request promotion with the real actor and actual `--approved-by` evidence. Plan returns `ready` or `blocked` from its blocker rules; report that state. A missing spec, proof, approval, or open decision keeps unpromoted work in `backlog`. Do not override blockers with a Product helper or a raw-store write, because Plan owns promotion and blocker state. A blocker that closes needs a fresh Plan read and a supported transition, not a Markdown state change.
    For legacy Product, if a condition is false, the story stays in `backlog`. A role checks the rule in the same PR as its state change. An `ANSWER` can allow stories of a blocked feature to become `ready`; keep `blocked_by` and name the `ANSWER` in `log.md`. When a feature becomes `done`, the same PR promotes stories that waited only for it and have a merged spec.

## Rule 2

2. Work states use the selected backend. Plan supports `backlog`, `ready`, `claimed`, `in_progress`, `in_review`, `blocked`, `done`, `released`, and `cancelled`; Sofa projections map these as the planning contract states. Legacy Product uses its page states. Only monitoring requests `released` (section 4, "Release flow"). A parent needs its own approved transition after its children close.

## Rule 12

12. Bugs and security findings are Plan records. With Plan, each bug and each security finding gets 1 Plan record (`Bug` or `SecurityFinding`), and the fix is a roadmap story, and its work order has `--type bug`. The role that finds it writes the record (station skill, Rule 6, and the role files of reviewer, verifier, security and monitoring), and the role that fixes it sets `closed_at` with the PR of the fix. A SecurityFinding holds no detail. A GitHub issue is only a link in a Bug. Legacy Product has no such record.

## Plan workspace

Follow `<skill folder>/references/planning.md` for the selected backend and each Plan operation. The Plan profile and its store are in the main checkout of the factory machine, never in a worktree. Run Plan through `<skill folder>/scripts/sofa-plan --repo <main folder> <Plan command args>`, because the wrapper resolves the installed Plan and binds the absolute profile. A Plan claim tells the sessions of the team which station holds an item. A claim of another station blocks the affected work: do not take it over, and run no raw `bd` command.

Keep the GitHub Project and its bindings. Publication is optional: `/sofa:setup` verifies the target and records local approval as `references/publication.md` specifies. The board rows alone do not enable writes. Only the tracker writes the board, as the factory App: its publisher process (`sofa-publish start`) publishes each Plan change, with no `SYNC` and with no check of a preview by a session. Disabled or failed publication does not stop local Plan work.

This template prefers Plan for a new factory. An existing factory with no backend row stays legacy Product; explicit `product` also selects legacy Product. A template update does not import or activate Plan, because the conversion is a separate change that the user approves (`references/planning.md`, "Conversion of a legacy Product factory"). After a conversion, the Product roadmap files are historical input, not a second live plan.
