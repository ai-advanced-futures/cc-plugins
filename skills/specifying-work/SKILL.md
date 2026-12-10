---
name: specifying-work
description: Write an engineering specification from agreed features, stories, and acceptance criteria. Use before implementation when interfaces, behavior, migrations, or verification need a concrete design tied to the selected work.
---

# Specify work

Turn agreed scope into a design that an implementer can follow and a reviewer
can verify. Keep product scope in its authoritative store and spec text in the
repository's configured location.

## Inputs

Read repository instructions, the selected work and its criteria, requirement
traces, dependencies, applicable decisions, domain terms, existing specs, and
relevant code. Use the configured backend and supported readers. An adapter can
supply artifact locations, ownership rules, review gates, and question routing.

## Procedure

1. Confirm the assigned scope and eligibility for specification. Check existing
   specs and open changes for overlapping work before writing and before first
   publication. Reuse the intended artifact; report conflicting ownership. Use
   allocated work IDs and respect actual claims, including another executor's.
2. Resolve design choices from authoritative sources and record the evidence.
   Separate explicit decisions, inferences, and unknowns. Follow configured source
   precedence; surface contradictions instead of silently choosing weaker evidence.
3. Ask only for genuinely missing decisions that prevent a sound design. Reuse
   prior answers and authorization. Ask the user directly unless an adapter
   supplies a question route. Prefer a rule that settles related choices, and
   state which behaviors and existing decisions its answer would affect.
4. Identify technical unknowns that need evidence before implementation. Define
   the question and a measurable proof criterion. Keep dependent work pending
   until the evidence resolves the unknown; label any unaffected work separately.
5. Write the behavior, affected components and interfaces, data changes,
   compatibility or migration needs, failure behavior, and tests for each
   acceptance criterion. Match the detail to the change. List assumptions with
   sources, excluded scope, and stories that require no implementation.
6. Check domain terminology and rule ownership against the configured model.
   Check architectural boundaries against accepted decisions. Propose a change
   through the configured decision process when required, because silently rewriting
   an accepted decision hides a change to the governing design.
7. Review the spec against every criterion and land it through the repository's
   required review process. When readiness requires a merged spec, verify that
   merge and its existence in the configured source root before attachment or
   promotion. Use the supported writer, actual actor, and required approval
   evidence; read back the state and run the configured consistency check.

If a required reader, writer, or review capability is missing, report its
documented path or name and the affected step. A substitute store cannot establish
that the authoritative spec or work record passed its gates.

## Outputs and completion

Return the spec path, source work IDs, criterion-to-test mapping, decision sources,
proof results or unknowns, review evidence, and actual attachment and state results.
The spec is ready for implementation only when its required gates pass. Report a
draft or blocked transition as such; writing or merging a spec alone is insufficient.
