---
name: grounding-decisions
description: Resolve design or planning choices from repository evidence and prior decisions, then surface only genuinely open questions. Use when selecting an approach, reconciling conflicting guidance, or documenting inferred decisions.
---

# Ground decisions

Make a choice traceable to evidence and authority. Apply the repository's decision
policy; this skill supplies no global approval table or additional permission.

## Inputs

Read the question, options, affected scope, prior user answers, and repository
instructions. Locate the configured requirements, architecture decisions, domain
model, system design, existing specs, and relevant implementation evidence.
An adapter can supply the source locations, decision owner, and question route.

## Procedure

1. State the choice and what it changes. Distinguish a product rule, a design
   decision, and an implementation detail so the answer reaches the right record.
2. Search the authoritative sources and prior decisions for this choice before asking.
   Read only what bears on this choice. Note source status, freshness, and scope;
   an obsolete decision or an unrelated example does not settle the question.
3. Apply configured source precedence. An accepted decision constrains an
   implementation that contradicts it; observed code alone does not amend that
   decision. If sources conflict and precedence cannot resolve them, expose the
   conflict with references and the practical consequence of each interpretation.
4. Classify the answer as explicit, inferred, or unresolved. For an inference,
   record the reasoning and an inspectable source. Keep evidence confidence
   separate from a preference for speed, ambition, or caution.
5. Assess the impact and reversibility of unresolved choices under the configured
   policy and existing authorization. Make authorized choices supported by the
   evidence. Reuse supplied decisions within their scope. A recommendation alone
   supplies no approval for an action outside that scope.
6. When an answer is genuinely needed, ask for a principle that resolves related
   details where possible. Give the context, alternatives, recommendation, and
   consequences. Ask the user in a direct session; use the adapter's route when
   supplied. Keep dependent work pending and continue independent work.
7. Record the answer and its real source in the configured artifact through its
   supported writer. Mark downstream conclusions as derived from that answer.
   Use the configured process to amend an accepted rule. Fill approval and decision
   references only from actual records, because invented references provide no authority.

If an authoritative source cannot be read, name the missing path or capability.
Treat the result as missing evidence rather than as permission to assume that
the source contains no constraint. Use supported readers, because an alternate
store can omit the rules that constrain this choice.

## Outputs and completion

Return the choice, evidence, assumptions, affected scope, and decision authority.
List unresolved questions with the specific evidence or answer needed.

A decision is resolved when its source and authority support the selected action.
An unanswered question, an unapproved amendment, or a recorded recommendation
remains open regardless of how confidently the recommendation is worded.
