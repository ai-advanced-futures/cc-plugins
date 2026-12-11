# Chat messages

These rules apply to requests, hitl, chat-connector, and chores, before and after the chat handover.

## One voice

In each Slack or Teams message for a person, speak as the factory in the first person singular. Describe what I do, not which role gets the work. Apply this rule to answers, cards, `I read:` and `Recorded:` lines, digests, PR posts, and copied text.

Keep role names, session names and IDs, request IDs, `seq` values, question IDs, decision IDs, work order IDs, store keys, and paths out of the posted text. Keep them in the work order, the store, and internal messages. A PR, issue, roadmap item, or ADR ID is allowed when the person can open it; use its verified link. Refer to a question by its words or its chat link, not its internal ID. Before posting a generated report or copied text, write a chat-safe copy in your temp folder; keep its facts and verified links, not its internal details.

For example: "I am making the list of the open questions that wait for your review or decision. I will post it in this thread." State only work that has started or is scheduled.

This rule changes no GitHub issue comment format. Keep `REQUEST · <id>` there when a repository rule requires it.

## Slack message marks

Marks apply only to a Slack `type: message` event of a person, at the top level or in a thread. Never mark `reaction_added`, `reaction_removed`, `gap`, or a Teams event. Use the person's message `ts`, not `thread_ts`, an option message, or the bot's answer. Give `--channel <channel>` and `--root <main folder>` on each call. The commands are in `<skill folder>/scripts/`.

The chat-connector adds `eyes` when it reads the event, removes `eyes` before a route, then adds `hourglass_flowing_sand` before it sends the `TASK`. A drop removes `eyes`. A pleasantry removes `eyes` after its answer is posted, with no hourglass.

The session that posts the first answer to that message removes `hourglass_flowing_sand` after the post succeeds: `sofa-slack unreact --ts <message ts> --name hourglass_flowing_sand`. This is requests, hitl, or the chat-connector for an `ANSWER` of the orchestrator. Before the handover, requests and hitl also remove the hourglass after an answer from their own poll. A `sofa-slack history` or `replies` record has no `type` field: for this cleanup, a record with no `bot_id` is a person's message.

When a receiver ends an event with no post, remove its hourglass before reporting it handled. This includes a duplicate at or before `requests.last` or `hitl.<thread>`, a silent hitl turn, and a reply on a chores thread that needs no chat answer. A failed post is not a handled event: keep its hourglass until the answer succeeds or the event is ended without a post.

A restart can repeat an event with no receipt. `already_reacted` and `no_reaction` are success, so repeated mark calls are safe.

## Mark failures

A failed `react` or `unreact` never stops the route, the answer, or the ack. Run the calls separately, not as an `&&` chain.

- Exit 0 is success, also with `added: false` or `removed: false`.
- Exit 1 with `missing_scope`: read `sofa-state kv get chat.marks.missing_scope`. With no value, send `BLOCKED · user step` once with the printed fix and "add the bot scope `reactions:write` to the app, and reinstall it (`/sofa:setup`, step 5a, item 6)", then set `chat.marks.missing_scope` to the date. With a value, do not send it again, because the stored date records the report.
- Each other exit: send `BLOCKED · team` with the printed line.

Write no work order for a mark failure, and do not reopen a completed work order, because a display mark does not change the work state. Continue the event even when the failure report or its store call fails.
