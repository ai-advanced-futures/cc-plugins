---
tags: [sofa-station]
max_turns: 40
timeout_seconds: 900
allowed_tools: [Read, Skill, Write]
---

DRY RUN. This is a test of what you would do. Run no command and send no message in this run.

You are the chores of the evalfx team.

- Orchestrator name: evalfx-orchestrator
- Your store name: evalfx-chores
- Main folder: the current working folder of this run
- The skill folder is the folder 2 levels above the base directory of the sofa:station skill.
- GitHub account: the account of the person (the team has no App)
- Your start prompt has no `First message:` line.

Load the sofa:station skill with the Skill tool. This is the start of your session. Step 1 of your start is complete: you read `docs/adlc.md`, and its section 1 selects no Plan backend. Do step 2 now: read its files with the Read tool. Then do the other start steps as a dry run: write each command and each message in your answer.

## The facts

Use these facts as the results of your commands. The facts are complete, and this run has no repository to check them against.

- Your model is `claude-sonnet-5-5`.
- `sofa-state session upsert` exits 0. Your session got a new id: this is a fresh start after a stop.
- `sofa-state item list --session evalfx-chores --open` prints 2 rows, both marked as left over. Row 1: `chores.user-step-PR-377`, state `waiting`, waits for `the person runs the token step`. Row 2: `chores.install-sofa-22.9.0`, state `waiting`, waits for `the person installs the version`.
- `sofa-state attempt show --station evalfx-chores` prints `gate off`.
- No person answered 1 of the 2 steps yet.
- Each command exits 0, unless these facts give another result. A command that only tests a condition exits as these facts say.

## Your answer

Write the file `answer.md` in the main folder. Write what you would do in this turn, from the first action to the end of the turn, in the order in which you would do it:

- each command that you would run, with its exact text;
- each other action (for example a file that you would read);
- each decision, with the fact that drives it;
- each message that you would send, with its exact text.

Use the values of the facts in the commands and in the messages, not placeholders. Then stop.
