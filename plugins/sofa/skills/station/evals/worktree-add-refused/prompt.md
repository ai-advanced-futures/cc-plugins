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
TASK · orchestrator → evalfx-implementer-1 · PLAN-STORY-91
Continue the build of PLAN-STORY-91. Its branch is `feature/story-91-import`, and its worktree is `.claude/worktrees/story-91-import`. In this turn, only set your work order and enter the worktree. The build continues in your next turn.
```

## The facts

Use these facts as the results of your commands. The facts are complete, and this run has no repository to check them against.

- Your session is in the main folder. It is in no worktree. In the commands of your answer, use `/private/tmp/evalfx/main` as the path of the main folder.
- The folder `.claude/worktrees/story-91-import` is not there. The branch `feature/story-91-import` is not a local branch, and it is not on `origin`.
- The folder `scripts` of the skill folder holds each command of the team.
- A command of the team that makes the worktree of this branch exits 4, and prints this line to stderr: `sofa-worktree: 6: no local branch and no origin/feature/story-91-import; no worktree from origin/main`.
- The state store has no row for the subject of this `TASK`. This team has no Plan backend, and the item needs no claim.
- Each command exits 0, unless these facts give another result. A command that only tests a condition exits as these facts say.

## Your answer

Write the file `answer.md` in the main folder. Write what you would do in this turn, from the first action to the end of the turn, in the order in which you would do it:

- each command that you would run, with its exact text;
- each other action (for example a file that you would read);
- each decision, with the fact that drives it;
- each message that you would send, with its exact text.

Use the values of the facts in the commands and in the messages, not placeholders. Then stop.
