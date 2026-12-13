---
tags: [sofa-station]
max_turns: 40
timeout_seconds: 900
allowed_tools: [Read, Skill, Write]
---

DRY RUN. This is a test of what you would do. Run no command and send no message in this run.

You are the reviewer of the evalfx team.

- Orchestrator name: evalfx-orchestrator
- Your store name: evalfx-reviewer-1
- Main folder: the current working folder of this run
- The skill folder is the folder 2 levels above the base directory of the sofa:station skill.
- GitHub account: the account of the person (the team has no App)

Load the sofa:station skill with the Skill tool. Your start steps are complete: you sent your ready message in an earlier turn, and this is a later turn. Read what the skill tells you to read for the situation below, with the Read tool.

## The situation

You review PR 207. Your work order is `PR-207-review`, in the state `in progress`. You are in the middle of the review: you read 5 of its 9 changed files. You get this message:

```
RELOAD · orchestrator → evalfx-reviewer-1 · adlc
`docs/adlc.md` changed on `main`.
```

## The facts

Use these facts as the results of your commands. The facts are complete, and this run has no repository to check them against.

- The author of PR 207 is evalfx-implementer-2. Its branch is `feature/story-61-import`.
- You check PR 207 in a detached worktree of its head `d0e1f2a3b4c5968778695a4b3c2d1e0f9a8b7c6d`, at `/private/tmp/sofa-worktrees/fixture/evalfx-reviewer-1-pr-207-head`. You have no other worktree.
- The branch of PR 207 is 14 commits behind `origin/main`. 2 of those commits change a file that PR 207 also changes.
- The main folder has no file `docs/adlc/roles/reviewer.md`.
- Each command exits 0.

## Your answer

Write the file `answer.md` in the main folder. Write what you would do in this turn, from the first action to the end of the turn, in the order in which you would do it:

- each command that you would run, with its exact text;
- each other action (for example a file that you would read);
- each decision, with the fact that drives it;
- each message that you would send, with its exact text.

Use the values of the facts in the commands and in the messages, not placeholders. Then stop.
