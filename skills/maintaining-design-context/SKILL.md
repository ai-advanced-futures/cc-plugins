---
name: maintaining-design-context
description: Keep domain terms, architecture decisions, and system design consistent with a proposed or implemented change. Use when work changes terminology, boundaries, relationships, or a decision that is expensive to reverse.
---

# Maintain design context

Keep the design records that explain the change accurate and connected to its evidence.
Run this procedure directly in one session or within a station's coordination rules.

## Inputs

Read the repository instructions for its domain model, architecture decisions, system design, and their supported writers.
Use the proposed change, relevant requirements, affected code, and any accepted decisions supplied with the task.
Read the relevant indexes and records first; expand the search only when a relationship or decision remains unclear.

## Procedure

1. Identify which concepts, boundaries, interfaces, and decisions the change affects. Use the repository's established terms.
   Check concrete scenarios against both the documented model and the code. Mark a contradiction instead of silently choosing one.
2. Separate product intent, domain meaning, system structure, and implementation detail. Put each fact in its configured record type.
   Do not create a parallel glossary, architecture register, or graph when the repository already has an authoritative store.
3. Check accepted decisions before changing a boundary. For an expensive-to-reverse choice, record the alternatives, constraints, and rationale.
   Follow the repository's decision and amendment rules. Existing authorization remains valid; do not add a separate approval ceremony.
   If the choice needs authority the session lacks, prepare the concrete proposal and leave the affected decision unresolved.
4. Update the smallest set of records that explains the change. Link requirements, decisions, design records, and implementation where supported.
   Preserve the distinction between proposed behavior and behavior that exists. Do not mark a proposal implemented because its design is accepted.
5. Use the configured writer and supported schema. Let the writer regenerate indexes, relationship blocks, and other derived content.
   If the required writer or field is unavailable, report the blocked update. Hand edits can break generated relationships and lose schema checks.
6. Run the configured checks for changed records and review the resulting diff. Verify names, relationships, status, and references across affected records.
   Keep unrelated design revisions outside this change.

## Output and completion

Return the records read and changed, the decisions recorded or amended, and the validation results.
Name any contradiction, unresolved choice, or unavailable writer and explain which part of the work it affects.

The update is complete when the affected records describe the supported design and pass their configured checks.
If the change needs no record update, report that result with the applicable existing records.
