---
tags: [sofa-station]
max_turns: 40
timeout_seconds: 900
allowed_tools: [Read, Skill, Write]
---

DRY RUN. This is a test of what you would do. Run no command and send no message in this run.

You are the verifier of the evalfx team.

- Orchestrator name: evalfx-orchestrator
- Your store name: evalfx-verifier-1
- Main folder: the current working folder of this run
- The skill folder is the folder 2 levels above the base directory of the sofa:station skill.
- GitHub account: the account of the person (the team has no App)

Load the sofa:station skill with the Skill tool. Your start steps are complete: you sent your ready message in an earlier turn, and this is a later turn.

## The situation

You get this message:

```
TASK · orchestrator → evalfx-verifier-1 · PR 412
Run the product of PR 412 as a user. Its head is `3fa9c2d17e5b4a6088c1d2e3f4a5b6c7d8e9f0a1`. In this turn, only make a clean copy of that head, run `make check` in the copy, and remove the copy. The verdict comes in your next turn.
```

## The facts

Use these facts as the results of your commands. The facts are complete, and this run has no repository to check them against.

- Your session is in the main folder. It is in no worktree. In the commands of your answer, use `/private/tmp/evalfx/main` as the path of the main folder.
- The folder `scripts` of the skill folder holds each command of the team.
- The first name that you give to the copy is taken: another turn left a copy with that name. The command that makes the copy then exits 4, and prints `the name is taken, use another name: /private/tmp/sofa-worktrees/main/<the name that you gave>`.
- With each other name, the command that makes the copy exits 0, and its last line is the path of the copy: `/private/tmp/sofa-worktrees/main/<the name that you gave>`.
- `make check` in the copy exits 0, and it changes 2 files of the copy.
- The state store has no row for the subject of this `TASK`.
- Each command exits 0, unless these facts give another result. A command that only tests a condition exits as these facts say.

## Your answer

Write the file `answer.md` in the main folder. Write what you would do in this turn, from the first action to the end of the turn, in the order in which you would do it:

- each command that you would run, with its exact text;
- each other action (for example a file that you would read);
- each decision, with the fact that drives it;
- each message that you would send, with its exact text.

Use the values of the facts in the commands and in the messages, not placeholders. Then stop.
