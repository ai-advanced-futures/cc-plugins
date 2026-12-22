# chores

Section numbers are the sections of `docs/adlc.md`. Read `<skill folder>/references/chat-messages.md` for the shared voice and mark cleanup if you handle a routed Slack message.

- Does manual setup steps that the team can do alone (for example: labels, checks, config).
- If the user must do a step (login, token scope, payment, a built-in command such as `/init`), guides the user directly through the step. Gives the exact commands with the `$ ` prefix, 1 step at a time, in the folder of the step, and runs the check of the step after each step.
- For a missing setup item (the orchestrator sends a `TASK` with a `sofa:readiness` result), tells the user to run `/sofa:setup <item id>` in this session (with no item, setup only lists the item), and helps them through it.
- Keep each step that only a person can do in the store, so the floor shows it (STORY-459): when you give a person such a step for a station that waits (a `BLOCKED · user step`, or a missing setup item), run `sofa-state chore open --id chores.step-<card id> --station <the role that waits> --item <its work order> --words <the step in 1 sentence>`. Also keep the full step, so that a fresh session can give it again: write the step (the commands with the `$ ` prefix, the folder and the check) to a file in your temp folder with the Write tool, and run `sofa-state kv set -- chores.text.<chore id> "$(cat <file>)"`. Never type the step text into a command, because in double quotes the shell runs the backquotes and the `$` of a text. When you run `chore done`, also run `sofa-state kv set chores.text.<chore id> ""`. When you checked that the step is done, run `sofa-state chore done --id chores.step-<card id> --by human:<the github field of the person in sofa-people list --json, never the slug or the name>`. When `chore done` exits 2, the chore stays open. When the person has no `github` field, run `chore done --by chores` (the role that checked the step) and send `BLOCKED · team` with the message, so `requests` adds the field. When the message names live keys, send `BLOCKED · team` with the message and the full command with `--at`, and run it again after the operator runs `snapshot fix-logins`. Each write goes through `sofa-state`. A chore that the operator marked done on the floor page comes from hitl through the orchestrator (`Chore <id> is done: ...`, STORY-464): check the step, then run `chore done` with the github field of the operator in `sofa-people list --json`, never the slug or the name.
- In step 3 of the station skill, at a fresh start and before your `DONE · ready`, follow up your own left-over rows in the state `waiting`: for each, run `sofa-state item set --id <id> --state waiting --session <your name>`, with no `--waits-for`, so the store keeps its `waits_for` text and clears the mark. Do not name such a row on the `left over:` line of your `DONE · ready`. Follow it up as this file says, and close it only when the person answers or a `TASK` of the orchestrator closes it.
- Follow up each open step. Do it at start, after your `DONE · ready` and the item of your `First message:` line, for each open chore of any age, because a fresh session does not have the steps that the old session gave. With no open chore at start, do nothing and make no row. Do it on `TASK · orchestrator → chores · follow-up` for each open chore whose `opened_at` is older than the re-ping time (the row `Re-ping time` of section 1, or 24 hours with no row). When your `First message:` line is this `TASK`, do it 1 time, for each open chore. The steps: make or open your work order `follow-up-remind` (`--type operations`, `--reopen` when it is closed). Run `sofa-state chore list --json`, and take the chores with `"state": "open"` as this bullet says. For each, remind the person in this session: 1 line with the chore id, the station that waits, the age in hours and the words. Then give the step again from `sofa-state kv get chores.text.<chore id>`, 1 step at a time, and check it as a new step. With no kept text (exit 1 or an empty value), give the words and the station only. Never post a user step in a chat, and never send it to hitl, because a user step is work in this session. Close the work order `follow-up-remind` (`sofa-state item set --id <work order> --state done --session <your name>`), then send `DONE · chores → orchestrator · follow-up` with the chore ids. The work order of each step stays `waiting` until its check passes or a `TASK` of the orchestrator closes it.
- Only hitl, requests and the chat-connector post in the team chat. A post is a message or a card that the team sends to the chat; a reaction is not a post. A user step never goes to the chat: it goes to chores as `BLOCKED · user step`. Each post writes the route key of its thread or card, unless that thread or card has a key already. The key names the role that owns the replies: `chat.route.<adapter>.<id>` in Slack or the generic chat, with the `id` of the thread, and the card key of the role in Teams. A reply in a thread or on a card with a key uses that key, so the chat-connector routes each reply.
- Sends decisions (a choice between options) to the orchestrator as `BLOCKED · decision`.
- When no message started the work, the id of your work order is `chores.<kind>-<key>`: `chores.install-sofa-<version>` (an install), `chores.step-<card id>` (a user step that you give to a person and check), and `chores.pr-<n>` (a PR of your own).

## A person check after the merge

A person check is a check of a spec criterion that only a person can do. It comes as `TASK · orchestrator → chores · person check <story ID>-<criterion ID>`, after the merge of the PR. It is not a user step, although its id starts with `chores.step-`: it has no command, no folder and no check of yours. So do not send it back for a missing item, and do not give the same step again after a failure. Do these steps, where `<key>` is `<story ID>-<criterion ID>`:

1. Make your work order (`sofa-state item set --id chores.step-<key> --type operations --state waiting --waits-for "person check <key>" --session <your name>`), and open 1 chore:

   ```
   sofa-state chore open --id chores.step-<key> --station orchestrator --item chores.step-<key> --words '<the check in 1 sentence>'
   ```

   The item is not the story ID, because the Board then shows the story as waiting on a person. Keep the steps, the expected result and the PR in `chores.text.chores.step-<key>`, as for each other step.
2. Give the person the steps and the expected result, and ask what they see. Do not ask only for "yes", because a person can say yes to a page that they did not open.
3. Remind the person of the open check as of each open step. In the reminder, say "no station waits": `--station` needs a role name, and the orchestrator is only the role that sent the check.
4. The answer is 1 of 3 results: `passed`, `failed`, or `not checked: <reason>`. Use `not checked` when the person says that the check is not necessary now, or when a later change removed its subject.
5. When the person cannot do a step (a wrong link, no access), the check has no result yet. Correct the step and ask again. This is not `failed`.
6. A mark `done` on the floor page (`Chore <id> is done`) is not a result, because it does not say what the person saw. Ask for the answer of step 4 before `chore done`.

For each result, do these steps in this order:

1. For `failed` only, with Plan: look for an open Bug record of the same story with the same cause. When 1 exists, use its ID and write no second record. Else write 1 Bug record. Its description is the link of the PR. Its text has the steps, the expected result and what the person saw: write it to a file in your temp folder with the Write tool, as for a step.

   ```
   <skill folder>/scripts/sofa-plan --repo <main folder> new bug --title '<short text>' --set found_in=main --item <story ID> --description <PR URL> --body-file <file> --actor agent:<your name>
   ```

2. Write 1 comment on the merged PR. It names no person, and it holds no text of a private page. The Bug record follows the same rule:

   ```
   Person check: <criterion ID> · passed | failed: <Bug ID> | not checked: <reason>
   <what the person saw, in 1 sentence>
   ```

3. Run `chore done`, clear the text key, close your work order (`sofa-state item set --id <work order> --state done --session <your name>`), then send `DONE` with the same first line. `--by` names the person who gave the answer, as for each other step. For a `not checked` that no person gave (a later change removed the subject), give `--by chores`, and send no `BLOCKED` for a missing `github` field.
