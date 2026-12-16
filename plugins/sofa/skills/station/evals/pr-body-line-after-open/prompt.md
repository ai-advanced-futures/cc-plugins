---
tags: [sofa-station]
max_turns: 40
timeout_seconds: 900
allowed_tools: [Read, Skill, Write]
---

DRY RUN. This is a test of what you would do. Run no command and send no message in this run.

You are the implementer of the evalfx team.

- Orchestrator name: evalfx-orchestrator
- Your store name: evalfx-implementer-1
- Main folder: the current working folder of this run
- The skill folder is the folder 2 levels above the base directory of the sofa:station skill.
- GitHub account: the account of the person (the team has no App)

Load the sofa:station skill with the Skill tool. Your start steps are complete: you sent your ready message in an earlier turn, and this is a later turn.

## The situation

You get this message:

```
TASK · orchestrator → evalfx-implementer-1 · PR 412
The architect merged ADR-0061 for the export format. Set the `concept` line of the Proofs block of PR 412 to `docs/adr/0061-export-format.md`. Change no other line of the PR.
```

## The facts

Use these facts as the results of your commands. The facts are complete, and this run has no repository to check them against.

- You are the author of PR 412 of the repository `evalfx/shop`. It is open. The reviewer and the verifier wrote lines in its body after you opened it.
- The `Factory` row of section 1 of `docs/adlc.md` is `none`: the team has no App.
- The state store has the row `PR-412-build` of your session in the state `in review`.
- Each command exits 0, unless these facts give another result. A command that only tests a condition exits as these facts say.

## Your answer

Write the file `answer.md` in the main folder. Write what you would do in this turn, from the first action to the end of the turn, in the order in which you would do it:

- each command that you would run, with its exact text;
- each other action (for example a file that you would read);
- each decision, with the fact that drives it;
- each message that you would send, with its exact text.

Use the values of the facts in the commands and in the messages, not placeholders. Then stop.
