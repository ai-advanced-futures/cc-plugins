# Chat messages

These rules apply to requests, hitl, chat-connector, and chores, before and after the chat handover.

## One voice

In each Slack or Teams message for a person, speak as the factory in the first person singular. Describe what I do, not which role gets the work. Apply this rule to answers, cards, `I read:` and `Recorded:` lines, digests, PR posts, and copied text.

Keep role names, session names and IDs, request IDs, `seq` values, question IDs, decision IDs, work order IDs, store keys, and paths out of the posted text. Keep them in the work order, the store, and internal messages. To name a decision, quote it with `sofa-state decision line --id <D-id> --form text`. A PR, issue, roadmap item, or ADR ID is allowed when the person can open it; use its verified link. Refer to a question by its words or its chat link, not its internal ID. Before posting a generated report or copied text, write a chat-safe copy in your temp folder; keep its facts and verified links, not its internal details.

For example: "I am making the list of the open questions that wait for your review or decision. I will post it in this thread." State only work that has started or is scheduled.

This rule changes no GitHub issue comment format. Keep `REQUEST · <id>` there when a repository rule requires it.

## The adapter of a message

`sofa-chat post`, `react`, `unreact`, `read` and `link` take `--adapter slack|generic`. A new card or a new top-level post uses the chat target: give no `--adapter`. A reply in a thread, a mark, a read and a link of a message that exists give `--adapter <adapter>`, because the target can change after the post of that message. `<adapter>` is the `chat` value of the watch line, or the adapter in the route key `chat.route.<adapter>.<id>`, or the `adapter` that `sofa-chat post` printed for that message.

## Slack message marks

Marks apply only to a `type: message` event of a person in Slack or in the generic chat, at the top level or in a thread. Never mark `reaction_added`, `reaction_removed`, `gap`, or a Teams event. Use the person's message `id`, not `thread`, an option message, or the bot's answer. Give `--root <main folder>` on each call. The commands are in `<skill folder>/scripts/`.

The chat-connector adds `eyes` when it reads the event, removes `eyes` before a route, then adds `hourglass_flowing_sand` before it sends the `TASK`. A drop removes `eyes`. A pleasantry removes `eyes` after its answer is posted, with no hourglass.

The session that posts the first answer to that message removes `hourglass_flowing_sand` after the post succeeds: `sofa-chat unreact --id <message id> --name hourglass_flowing_sand --adapter <adapter>`. This is requests, hitl, or the chat-connector for an `ANSWER` of the orchestrator. Before the handover, requests and hitl also remove the hourglass after an answer from their own poll. `sofa-chat post --thread <thread id>` also removes this mark itself after the post succeeds, from each message of a person in that thread, so a skipped step leaves no mark there. A top-level message of a person is its own thread. Your `unreact` stays valid: it exits 0 when the mark is gone already. It is the only removal when the answer is not a post in the thread of the message, and when the event ends with no post. A `sofa-slack history` record has no `type` field: for this cleanup, a record with no `bot_id` is a person's message. In a `message` line of `sofa-chat read`, `own` is `false` for a person's message.

When a receiver ends an event with no post, remove its hourglass before reporting it handled. This includes a duplicate at or before `requests.last` or `hitl.<thread>`, a silent hitl turn, and a reply on a chores thread that needs no chat answer. A failed post is not a handled event: keep its hourglass until the answer succeeds or the event is ended without a post.

A restart can repeat an event with no receipt. `already_reacted` and `no_reaction` are success, so repeated mark calls are safe.

## The marks that `sofa-chat` keeps

`sofa-chat` keeps 2 marks itself after each `post`, `react` and `unreact` that succeeds, and after a `read` at most 1 time each 60 seconds. Run no command for them.

- The waiting mark: message 1 of a card that waits for a person has `red_circle`, so a person who scrolls the channel sees each card that still needs an answer. The script finds a card by its key `hitl.thread.<id of message 1>` and its open ask row. It adds the mark while the ask is open, and it removes the mark after `sofa-state ask close`, for an answer, a cancelled card, and a card that a new card replaces. Only a card gets this mark: a digest, a report and a PR post have no ask row. A card with buttons gets no waiting mark and no 🫡, because the card shows its state. A `reaction` line of `sofa-chat read` with `red_circle` is this mark of the app, not an answer.
- An old hourglass: the script removes an hourglass that is 24 hours old, so an event that ended with no post and with no `unreact` leaves no mark.

When the script cannot change a mark, it prints 1 line on stderr that starts with `sofa-chat: the mark`, and tries again at its next call. When a mark fails 5 minutes or more after its first failure, the script lets that mark go. The JSON line and the exit code of your command do not change, so send no `BLOCKED` for that line.

## Mark failures

A failed `react` or `unreact` never stops the route, the answer, or the ack. Run the calls separately, not as an `&&` chain.

- Exit 0 is success, also when the mark was there already or was gone already.
- Exit 1 with `missing_scope`: read `sofa-state kv get chat.marks.missing_scope`. With no value, send `BLOCKED · user step` once with the printed fix and "add the bot scope `reactions:write` to the app, and reinstall it (`/sofa:setup`, step 5a, item 6)", then set `chat.marks.missing_scope` to the date. With a value, do not send it again, because the stored date records the report.
- Exit 4: the result is uncertain. When the adapter has the read operation, read the message 1 time with `sofa-chat read --id <message id> --adapter <adapter>`. Add the mark only when it is not there, and remove the mark only when it is still there. With no read operation (the read exits 3), send `BLOCKED · team` with the printed line.
- Each other exit: send `BLOCKED · team` with the printed line.

Write no work order for a mark failure, and do not reopen a completed work order, because a display mark does not change the work state. Continue the event even when the failure report or its store call fails.
