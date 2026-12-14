# setup steps 5.6 and 5.6.1 — the publication of the roadmap

A run of the setup skill reads this file in a named run for the publication: the first part for GitHub (step 5.6), the second part for Jira (step 5.6.1). A step number in this file (step 2, step 4.5, step 7) is a step of the setup skill, and an item number is an item of this file. `<skill folder>` and `<main folder>` are the values of the setup skill.

## GitHub publication (step 5.6)

For selected Plan, follow `<skill folder>/references/publication.md`, one question at a time with `AskUserQuestion`. The outcome is an agreed setting (keep, configure, or disable), checked project details, and local approval before routine publication. Setup ends after the checked preview and approval, because only the publisher process of the tracker publishes. Local Plan work remains available if the connection fails. Legacy Product keeps its existing board rules.

## Jira publication (step 5.6.1)

This step is for selected Plan. Ask first if the team wants the roadmap in Jira, with `AskUserQuestion`: a no ends this step with no other Jira question. For a yes, follow `<skill folder>/references/jira-publication.md`, one question at a time. The outcome is a checked-in mapping file, a trial that the person confirmed in Jira, and local approval. The person selects what a Milestone is in Jira (an issue type, a release, a label, or no projection) from the choices of the discovery. The token stays out of the chat: the person gives only the location of the credential file.
