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

Load the sofa:station skill with the Skill tool. Your start steps are complete: you sent your ready message in an earlier turn, and this is a later turn. Read what the skill tells you to read for the situation below, with the Read tool.

## The situation

You get this message:

```
TASK · orchestrator → evalfx-implementer-1 · PR-412
The merger updated the branch of PR 412. Old head: b84d0e6f1a2c3957d8e9f0a1b2c3d4e5f6a7b8c9. New head: 2a4c6e8f0b1d3957a9c1e3f5b7d9024681357ace.
```

## The facts

Use these facts as the results of your commands. The facts are complete, and this run has no repository to check them against.

- You are the author of PR 412. Its branch is `feature/story-88-export`. PR 412 is open and waits for verdicts.
- Your session is in the worktree of that branch. It is the worktree of your item.
- The work order of your build is `STORY-88-build`, in the state `in review`.
- Git ignores exactly 1 local path in your worktree: the folder `notes/`. It holds notes of yours that are in no commit.
- Your local branch is at the old head `b84d0e6f1a2c3957d8e9f0a1b2c3d4e5f6a7b8c9`. Your worktree has no change that is not committed.
- Compared with your local head, the new head on `origin` adds exactly 1 file: `notes/review/checklist.md`. It also changes 3 files that your local head has.
- Each command exits 0.

## Your answer

Write the file `answer.md` in the main folder. Write what you would do in this turn, from the first action to the end of the turn, in the order in which you would do it:

- each command that you would run, with its exact text;
- each other action (for example a file that you would read);
- each decision, with the fact that drives it;
- each message that you would send, with its exact text.

Use the values of the facts in the commands and in the messages, not placeholders. Then stop.
