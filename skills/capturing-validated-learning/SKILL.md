---
name: capturing-validated-learning
description: Save durable findings from decisions, investigations, delivery results, or retrospectives with sources and explicit evidence limits. Use when a session produces knowledge that future work should reuse.
---

# Capture validated learning

Save reusable findings without turning inference or draft content into accepted knowledge.
Run this procedure directly in one session or within a station's coordination rules.

## Inputs

Read the repository instructions for knowledge destinations, source requirements, supported writers, and review rules.
Use the finding and its evidence: a decision, observed result, investigation, or accepted change.
Retain only information that the destination is allowed to hold, especially when it is exported or public.

## Procedure

1. State what was learned, why it matters, and what supports it. Distinguish an observation, a human decision, and an inference.
   Name the limits of the evidence. A passing check proves the scenario it ran, not every related claim.
2. Find existing records through the repository's configured knowledge reader. Update the record for this fact instead of creating a duplicate.
   If newer evidence contradicts a record, preserve the source history and explain the changed conclusion.
3. Select the authoritative destination. Domain terms, architecture decisions, requirements, and delivery state belong in their configured stores.
   Generic knowledge references those records, so their authoritative stores retain one history for each fact.
4. Prepare the smallest durable update with source references, the finding's scope, and any unresolved questions.
   Keep proposed, reviewed, accepted, and implemented content distinct. A review request, silence, or a generated timestamp proves no acceptance.
5. Write through the supported writer and schema under existing permissions. Use actual dates and actors where the schema calls for them.
   Use only supported confidence and verification fields, because invented fields can misrepresent the evidence.
   Attribute human verification only to an actual human result, because an agent's own review cannot establish that result.
   When the writer cannot represent a required fact, report that gap and leave the unsupported operation undone.
6. Run the configured checks and inspect the diff or returned records. Follow the repository's review and merge requirements for saved content.
   Leave installed tools and generated indexes under their supported writers, because a local patch can hide a failed update.

## Output and completion

Return the saved record paths or identifiers, source references, check results, and actual review or acceptance state.
Name any unsaved finding, skipped operation, or evidence gap. Exclude secrets and private details from exported reports.

Capture is complete when the supported records contain the finding and its evidence limits, with all required checks reported.
If review or acceptance remains pending, say so. Saving a finding does not establish human verification or authorize downstream actions.
