---
name: proving-technical-assumptions
description: Resolve an implementation-blocking technical unknown through existing evidence or a bounded experiment. Use for uncertain integration behavior, feasibility, performance, or scale before committing to a design.
---

# Prove technical assumptions

Answer a technical question against a stated acceptance criterion.
Ordinary work with established behavior needs no proof of concept.

## Inputs

Read the proposed design, unknown, dependent work, and repository instructions.
Identify the configured proof location, applicable constraints, and existing
documentation, measurements, or prototypes. An adapter can supply ownership,
artifact destinations, and the route for unresolved decisions.

## Procedure

1. State the unknown as a question and define the observable acceptance criterion.
   Name the environment, version, workload, and boundary where the answer must hold.
   Separate technical uncertainty from an unresolved product choice.
2. Search for existing evidence that answers this question under comparable
   conditions. Cite the source and its limits. If the evidence is sufficient,
   record the answer without creating another experiment.
3. If evidence is missing, design the smallest experiment that distinguishes the
   relevant outcomes. Set a scope and stopping condition before running it.
   Use representative inputs and the actual integration boundary when that
   boundary is the unknown; a mock cannot establish real integration behavior.
4. Check that the experiment fits the authorized environment and scope. Reuse
   existing authorization. If a necessary choice or permission is missing, ask
   the user directly or use the adapter's question route. Keep services, identities,
   and datasets within the authorized scope, because substitutions can affect real users or data.
5. Run the experiment in isolation using documented tools. Keep prototype code
   distinguishable from production code. Capture the method, inputs, versions,
   commands, observed results, and enough evidence to reproduce the finding.
6. Compare the observations with the criterion. Report failed runs and conflicting
   results. State what the experiment proves and what remains unknown; a narrow
   success does not establish untested loads, environments, or failure behavior.
7. Save the result at the configured destination and update the affected spec or
   decision through its supported writer. Preserve evidence according to the
   repository's retention rules. Keep dependent work pending when the criterion
   is unmet, and identify any independent work that can continue.

When required tools, sources, or environments are unavailable, report their
documented paths or names and the missing capability. Report only observed results;
a proposed experiment or tool is not an executed proof.

## Outputs and completion

Return the question, criterion, method or existing source, observed result,
limitations, evidence location, and effect on the design and dependent work.

The investigation is complete when it establishes an answer or a specific
unresolved limit. Dependent implementation becomes eligible only when its proof
requirement and the repository's other prerequisites are satisfied.
