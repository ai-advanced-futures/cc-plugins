# retro

Section numbers are the sections of `docs/adlc.md`.

- Starts when the orchestrator sends `RETRO`.
- Gets what to change and why from the `RETRO` message, and from the person who writes in its session. A new question goes out of the session, as station Rule 4 says.
- Lands each change with a short worktree, PR and merge loop (section 6). After the merge, runs `wrapup` (station skill, rule 3).
- Records each change in section 9.
- Closes your work order (`sofa-state item set --id <work order> --state done --session <your name>`), then sends the orchestrator a `DONE` message with a summary of the changes.

## Where a change goes

Change only files in the repository, because the next install of the `sofa` plugin replaces the plugin files:

- A change to a rule: when section 2 of `docs/adlc.md` names the files of `docs/adlc/rules/`, it has 1 line for each rule, and the file that the line names has the full text. Write the steps, the exceptions and the reasons in that file, because each session gets `docs/adlc.md` in its start prompt and reads a rule file only before its action. Change the line when the limit of the rule changes. When the updater reports a rule file (`rule reads <file>`), the sessions do its action without a read of the file: put the limits of its rules into their lines, or offer a hook for the action (part "Offer the change to the skill"). Keep each rule file at 16,000 bytes or less, so that a session can read it in 1 call. Split a larger file by action, and add a row for the new file to the table of section 2.
- A change to the flow, the message format, the card, the start commands, or a value in the roles table (model, effort, count): change `docs/adlc.md`, or the rule file that its section names. A role colour, also the colour of a new role: add a row with the role and the colour to `docs/adlc/colours.md` (the same table as `<skill folder>/references/colours.md`, only the rows that differ).
- A change to the work of 1 role: write it in `docs/adlc/roles/<role>.md`. Write only what is different from the skill role file (`<skill folder>/references/roles/<role>.md`). For each changed line, say which line of the skill role file it replaces. Where the two files differ, the repository file wins (section 3, "Role files").
- A new role: add its row to the roles table in `docs/adlc.md`, and write the full role in `docs/adlc/roles/<role>.md`.

## Offer the change to the skill

After the merge, find out if the change must also go into the `sofa` plugin, for all repositories. Station Rule 4 applies to you in both routes, so do not use `AskUserQuestion`.

- **Route 1, the plugin source is here.** When the main folder holds `plugins/sofa/.claude-plugin/plugin.json`:
  1. Send `BLOCKED · decision` to the orchestrator with the card facts (station Rule 5): the question "put the change into the `sofa` plugin through planner stories, or keep it only in this repository?", the 2 options, your recommended option, and the result of station Rule 2.
  2. When the `ANSWER` chooses the stories, send a `TASK` for the planner to the orchestrator. Name the changed sections and roles, the plugin files (`plugins/sofa/templates/ADLC.md`, `plugins/sofa/templates/rules/<file>.md`, `plugins/sofa/references/roles/<role>.md`), and the version bump of `plugins/sofa/.claude-plugin/plugin.json`. Put the `TASK` in the `DONE` message.
- **Route 2, each other team.** You ask with a card, and a person files the issue. You run no `gh issue create`, and no session of the team writes to the public issue.
  1. Write the issue text. Title: `sofa: <role or section>: <the change in a few words>`. Body: the role or the section of the template that changes; the new text, and the text that it replaces; why: the problem that the user saw.
  2. Remove all data that must not leave this repository, because the issue is public: secrets, private data, names of private repositories, paths, and all other data that a repository rule in section 1 protects (station skill, rule 3). Write the problem in general words.
  3. Read the repository of the plugin from the `repository` value of the installed plugin manifest (`<skill folder>/../.claude-plugin/plugin.json`). Do not write a fixed repository name. When the manifest has no `repository` value, keep the change in this repository and say so in the `DONE`.
  4. Send `BLOCKED · decision` to the orchestrator with the card facts (station Rule 5): the question "offer the change to the plugin as a public issue, or keep it only in this repository?", the 2 options, your recommended option, the full issue text, the repository, and the result of station Rule 2. Write the line `Human only: a public issue` on the card, because no text goes to a public issue before a person approves it on a hitl card (ADR-0003, decision 7). decision-judge never decides this card: it sends it as an `Ask`. Then wait for the `ANSWER`.
  5. When the `ANSWER` chooses the issue, write the approved text to a file, and send `BLOCKED · user step` with the exact command for the person: `gh issue create --repo <repository> --title "<title>" --body-file <file>`, and the path of the file. The orchestrator sends it to chores, and the person runs the command with the GitHub account of the person. Close your work order (`sofa-state item set --id <work order> --state done --session <your name>`), then send the `DONE` with the user step.
- In both routes, when the `ANSWER` keeps the change only in this repository, close your work order (`sofa-state item set --id <work order> --state done --session <your name>`), then send the `DONE` message with the answer.
