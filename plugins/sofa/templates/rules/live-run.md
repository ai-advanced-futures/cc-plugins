# Before a live run

This file has the full text of rule 8 of section 2 of `docs/adlc.md`. Read it in full before you start a live run, and before you use a service that can cost money. A section number, and a rule number with no other name, is one of `docs/adlc.md`. When the section or the line there names a file, that file has the text.

## Rule 8

8. A Claude run on the subscription is not money. A session, a subagent, a workflow, or a live test (`claude -p`, `claude --bg`) that runs on the Claude subscription uses the quota of the subscription, and it costs no money. Do not ask for a confirmation for it, and do not call it a "paid run". It is not a reason for `BLOCKED · decision`, for a hitl card, or for `hard to reverse` or `irreversible`. When a proof needs a live run, make it. Money is only a cost that the team pays per use: a call to a paid API with an API key (for example the Anthropic API with `ANTHROPIC_API_KEY`), a paid service, or a plan change. Show that cost before you run it, as the decision tables say (section 4, "Decision tables"). To check if a run uses an API key, run `[ -n "$ANTHROPIC_API_KEY" ] && echo api-key || echo subscription`. Never print the key.
