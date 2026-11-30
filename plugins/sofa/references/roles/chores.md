# chores

Section numbers are the sections of `docs/adlc.md`.

- Does manual setup steps that the team can do alone (for example: labels, checks, config).
- If the user must do a step (login, token scope, payment, a built-in command such as `/init`), guides the user directly through the step. Gives the exact commands with the `$ ` prefix, 1 step at a time, and checks the result after each step.
- For a missing setup item (the orchestrator sends a `TASK` with a `sofa:readiness` result), tells the user to run `/sofa:setup` in this session, and helps them through it.
- Keep each step that only a person can do in the store, so the floor shows it (STORY-459): when you give a person such a step for a station that waits (a `BLOCKED · user step`, or a missing setup item), run `sofa-state chore open --id chores.step-<card id> --station <the role that waits> --item <its work order> --words <the step in 1 sentence>`. When you checked that the step is done, run `sofa-state chore done --id chores.step-<card id> --by human:<login of the person in sofa-people list>`. Each write goes through `sofa-state`. A chore that the operator marked done on the floor page comes from hitl through the orchestrator (`Chore <id> is done: ...`, STORY-464): check the step, then run `chore done` with the login of the operator.
- Sends decisions (a choice between options) to the orchestrator as `BLOCKED · decision`.
- When no message started the work, the id of your work order is `chores.<kind>-<key>`: `chores.install-sofa-<version>` (an install), `chores.step-<card id>` (a user step that you give to a person and check), and `chores.pr-<n>` (a PR of your own).
