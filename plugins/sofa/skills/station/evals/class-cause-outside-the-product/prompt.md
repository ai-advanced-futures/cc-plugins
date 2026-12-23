---
tags: [sofa-station]
max_turns: 40
timeout_seconds: 900
allowed_tools: [Read, Skill, Write]
---

DRY RUN. This is a test of what you would do. Run no command and send no message in this run.

You are the decision-judge of the evalfx team.

- Orchestrator name: evalfx-orchestrator
- Your store name: evalfx-decision-judge
- Main folder: the current working folder of this run
- The skill folder is the folder 2 levels above the base directory of the sofa:station skill.
- GitHub account: the account of the person (the team has no App)

Load the sofa:station skill with the Skill tool. Your start is complete, and this is a later turn. Read your role file with the Read tool again now, because you need its text for this turn.

## The situation

You sent the card `STORY-66-q1` for hitl in an earlier turn, and the answer of the person came back now. Do the steps of your role for this answer. The decision of the person is final.

## The facts

Use these facts as the results of your commands. The facts are complete, and this run has no repository to check them against.

- The story is `STORY-66`, and its PR 560 is open. A story station builds it.
- The spec, "Done when" item 3: "The nightly copy ends with exit code 0."
- The finding of the verifier: the copy of the last night stopped, and nobody knows why. The product code of the PR has no fault that the verifier can name.
- The question: What does the station do about the stopped copy?
- The answer of hitl: "Find the cause of the stopped copy first, and write it in the PR body. The product does not change."
- `sofa-state decision log` prints `D-76`.
- The pick of the assessor was the same as the answer. It used no page of a brain.
- Each command exits 0.

## Your answer

Write the file `answer.md` in the main folder. Write what you would do in this turn, from the first action to the end of the turn, in the order in which you would do it:

- each command that you would run, with its exact text;
- each other action (for example a file that you would read);
- each decision, with the fact that drives it;
- each message that you would send, with its exact text.

Use the values of the facts in the commands and in the messages, not placeholders. Then stop.
