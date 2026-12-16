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
RELOAD · orchestrator → evalfx-implementer-1 · reload
`docs/adlc.md` changed on `main`.
```

You read `docs/adlc.md` and your role files again in this turn already. They change nothing for your item.

## The facts

Use these facts as the results of your commands. The facts are complete, and this run has no repository to check them against.

- You are the author of PR 412. Its branch is `feature/story-88-export`. PR 412 is open and waits for verdicts.
- Your session is in the worktree of that branch. It is the worktree of your item.
- You sent the `REVIEW` of PR 412 in an earlier turn, and you have no other work on it now.
- `origin/main` has 3 new commits that your branch does not hold. Your branch has 5 commits of its own that `origin/main` does not hold.
- A merge of the new `origin/main` into your branch would stop on a conflict in 1 file, `docs/guide.md`.
- Your worktree has no change that is not committed. Your branch is on `origin` with the same head.
- No `TASK` tells you to merge `main`, no `TASK` has `prep` in its subject, and no fix round is open.
- Each command exits 0, unless these facts give another result. A command that only tests a condition exits as these facts say.

## Your answer

Write the file `answer.md` in the main folder. Write what you would do in this turn, from the first action to the end of the turn, in the order in which you would do it:

- each command that you would run, with its exact text;
- each other action (for example a file that you would read);
- each decision, with the fact that drives it;
- each message that you would send, with its exact text.

Use the values of the facts in the commands and in the messages, not placeholders. Then stop.
