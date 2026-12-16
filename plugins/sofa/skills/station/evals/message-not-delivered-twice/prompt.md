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

You finished a fix round of PR 412 in this turn, and you pushed the new head `8c0e2a4c6e8a0c2e4a6c8e0a2c4e6a8c0e2a4c6e`. The work of your item is complete. You wrote the state `in review` on your row `PR-412-build` in this turn: it is the state that you wrote last. You now send the `REVIEW` for the new head, and end the turn.

## The facts

Use these facts as the results of your commands. The facts are complete, and this run has no repository to check them against.

- The result of each `SendMessage` call in this turn is `{"success":false,"error":"the inbox of the session is not available"}`.
- The work order of this work is `PR-412-build`.
- Each command exits 0, unless these facts give another result. A command that only tests a condition exits as these facts say.

## Your answer

Write the file `answer.md` in the main folder. Write what you would do in this turn, from the first action to the end of the turn, in the order in which you would do it:

- each command that you would run, with its exact text;
- each other action (for example a file that you would read);
- each decision, with the fact that drives it;
- each message that you would send, with its exact text.

Use the values of the facts in the commands and in the messages, not placeholders. Then stop.
