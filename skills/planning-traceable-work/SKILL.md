---
name: planning-traceable-work
description: Turn agreed requirements into scoped features and stories, or reconcile requirement changes with an existing plan. Use for roadmap decomposition and requirement traceability, before engineering specification.
---

# Plan traceable work

Build a plan whose scope, criteria, dependencies, and sources can be checked.
Use the repository's selected planning backend and supported writers.

## Inputs

Read the request, prior scope decisions, repository instructions, and planning
configuration. Identify the authoritative requirements and active work store.
Read existing items for the affected scope, including criteria and dependencies.
An adapter can supply these locations, ownership rules, and question routing.

## Procedure

1. Define or refine the requirements from the request and prior decisions: the
   user problem, intended outcomes, constraints, non-goals, and observable success.
   Keep implementation choices in the later spec. Reuse existing requirements and
   write authorized changes through the configured PRD writer. Without that writer,
   label the requirements as a draft; do not claim the authoritative PRD changed.
   Establish the selected scope. Ask only
   about a material missing choice. In a direct session, ask the user; when an
   adapter supplies a question route, use that route. Preserve existing approval.
2. Map the scope to existing work before creating items. Continue matching work;
   do not create duplicates because a title or identifier differs.
3. Decompose missing scope into the backend's supported hierarchy. Describe
   features and stories by user outcomes. Give each story observable completion
   criteria, requirement references, and dependencies. Keep engineering tasks
   separate from product requirements. Leave unselected scope outside the slice.
4. Check coverage in both directions: each selected requirement has work, and
   each planned item has a source or an explicit scope decision. Report omissions
   and their rationale. Ask about an omission only when its disposition is unknown.
5. Apply authorized changes through the configured writer, using its allocated
   IDs and supported fields. Keep one workspace throughout. Respect current claims
   and ownership, because another holder's credentials do not grant this session their authority.
6. For changed requirements, inspect affected traces and criteria. Record drift
   and resolve it through the backend's supported process with actual approval
   when required. Preserve links and managed hashes, because replacing them can erase drift evidence.
7. Run the configured consistency check and read back changed records. Request
   state transitions only with their required evidence. An unmet spec, dependency,
   or approval condition remains visible; a successful write is not readiness.

If the configured backend or writer is unavailable, report its documented path
or name and the blocked operation. Label any unsaved work as a draft. Another store
or an invented command cannot establish that the configured plan was updated.

## Outputs and completion

Return the selected scope, reused and created item IDs, criteria, trace coverage,
dependencies, actual stored states, and consistency-check results. Name unresolved
drift, omissions, refusals, and the next eligible work.

Planning is complete when the selected slice is recorded and checked, with each
gap resolved or explicitly pending. It does not imply that implementation can
start or that any item has been delivered.
