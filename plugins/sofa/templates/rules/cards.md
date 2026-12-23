# Before a question or a step for a person

This file has the full text of rule 10 of section 2 and of section 7 of `docs/adlc.md`. Read it in full before you send a decision or a user step for a person, and before you write or post a card. A section number, and a rule number with no other name, is one of `docs/adlc.md`. When the section or the line there names a file, that file has the text.

## Rule 10

10. Cards go through decision-judge. The orchestrator sends each `ASK` of a role and each `BLOCKED · decision` to decision-judge, also an item of its own. Only decision-judge writes a card, with its `Judge:` line, and it sends the card to the orchestrator as an `ASK` for hitl. The orchestrator forwards it unchanged to hitl in the same turn. The orchestrator never writes a card itself, except the recommendation card `REC-<n>` of the queue fill. hitl sends a card with no `Judge:` line back to the orchestrator as `BLOCKED · team`, also a `TASK` that asks hitl to put a question to a person, and does not post it. A link card `LINK-<n>` of the generic chat does not take this route: the chat-connector sends its number to hitl in a `TASK`, and hitl writes and posts the card with no `Judge:` line.

## HITL card (section 7)

A card has these parts, in this order:

1. The header: `from <role> → "<title>"`. The title tells the topic of the question in a few plain words.
2. The context block, only when the `ASK` gives context or links: the line `Context:`, then a quote (each line starts with `> `). Explain what the decision needs, then give the main facts as bullets. Explain each project idea in a few words. Link the story and its PR when they exist (rule "Links"). Do not make context from the options or the question.
3. The question, in 1 sentence.
4. The decides block, for a rule card only (section 4, "Ask the Rule"): the line `This answer decides:` and at most 5 lines below it.
5. The options: 2 or 3 options. Each option has a short bold name, 1 line of description, and 1 or 2 pros and 1 or 2 cons.

The card has no ID. These lines stay in the `ASK` message and the state store, and hitl keeps them out of the text that a human sees: the question ID, the routing line (the priority, the area, the owner names), the `Judge: <level>, <confidence>, <reversibility>, <visibility>, band <band>` line of `decision-judge`, and each line that tells why the question goes to a human.

In Slack, and in the chat of the generic adapter, hitl posts the card as a thread (`<skill folder>/references/roles/hitl.md`, "With Slack or the generic adapter"):

1. The top message in the channel: the title in bold, the question, and the mention of the owner. Nothing more.
2. In the thread: the `Context:` block only when the `ASK` gives context or links, then the `This answer decides:` block for a rule card. Omit this message when neither block applies. Keep both blocks outside code blocks, so their links stay clickable. In Slack a link is `<url|plain title>`.
3. In the thread: the quote message, the question again as a quote, and the answer line `React with ✅ on the option that you choose, or reply with ✅, decided or confirmed.`
4. In the thread: 1 short message for each option. Put the whole option in 1 code block: a line with 3 backticks before the name and a line with 3 backticks after the cons. Include the name, description, pros, and cons. Use no bold markup inside the code block. Keep `[recommended]` at the end of the description line. A ✅ reaction of a person of the human team on 1 option message is the answer.

A card with buttons: a generic adapter can show a card as 1 message with a button for each option, in place of the thread (`<skill folder>/references/roles/hitl.md`, "Cards with buttons"). A person who set up the adapter with `sofa-chat adapter set --can-card` turned these cards on. hitl posts each card with 2 to 6 options in this form, and the card also shows 1 sentence with the reason of the recommendation. A press on the button of an option is the answer, also with a condition, and needs no second confirmation. **Undo** takes the answer back, until 24 hours after hitl recorded it. The message shows the answer to everybody. The rules of this section for the option messages, the code blocks, the answer line and the emojis are for the thread only.

A read at the start of a Slack watch is never its base, because a person can give a reaction before that read. The first check of each watch reports each reaction on an option message of an open card as new, and before each start of a watch hitl reads the current reactions and replies of each open card (`<skill folder>/references/roles/hitl.md`, "With Slack or the generic adapter").

Example of the card before Slack formatting (markdown source):

```markdown
from specifier → "The label for standard input"

Context:
> The search command shows where each result comes from. Standard input is text that another command sends to the search. Its results need the label "(standard input)".
> - The search reads files, but cannot read standard input yet.
> - A later story adds standard input and a test of the full command.

What do we build for the "(standard input)" label?

- **Only the output code:** print "(standard input)" for a result from standard input, with a unit test. [recommended]
  - **Pros:** ✅
    - This work stays small
  - **Cons:** ❌
    - Only the later end-to-end test fully proves the label
- **The full standard input search:** read standard input and print the label, with an end-to-end test.
  - **Pros:** ✅
    - The label is fully proven
  - **Cons:** ❌
    - This work gets much larger
```

Example of 1 Slack option message, including the literal code fences:

````
```
Only the output code: print "(standard input)" for a result from standard input, with a unit test. [recommended]
Pros: ✅
  - This work stays small
Cons: ❌
  - Only the later end-to-end test fully proves the label
```
````

Rules:
- Plain words: Write the title, the question, the context and the options in plain English. Describe what a feature, story, decision, constraint, or criterion does instead of showing its ID, including in the title.
- Links: Use verified, clickable links for each story or PR that the context names, with plain titles. Get the URL from the selected roadmap backend or GitHub. When no issue URL exists, link a verified spec or related PR and name the missing issue. When no source URL is available for a source that the context names, say so; do not invent a URL.
- Question IDs: Hitl keeps the question ID for itself. It uses the ID in the `ANSWER` message and in the store, but not in the card.
- Options: Start each option with a short bold name and a colon, then 1 line of description, with no number in front. In a Slack code block, use a plain name instead. Do not use tables, because tables do not show correctly on a mobile screen or in Slack.
- Pros and cons: Write `**Pros:** ✅` and `**Cons:** ❌`. In a Slack code block, write `Pros: ✅` and `Cons: ❌` with no `*`. Give each option 1 or 2 pros and 1 or 2 cons, each on its own indented bullet.
- Recommended option: Put the text `[recommended]` at the end of the description line of the option. This is the only place of the recommendation: the card has no `Judge:` line and no other line that recommends an option.
- Emojis: In the card text, use only ✅ and ❌, and only on the Pros and Cons lines and in the answer line of the quote message.
- Number of options: Use 2 or 3 options.
- `AskUserQuestion`: In Slack, the card is a thread of short messages, and each option is 1 message. With no Slack, use the short bold name of each option as its label, and the description line as its description.
- Series: A card series is 3 or more cards that 1 work order sends for 1 subject (for example the items of 1 inventory). The role that asks writes the line `Series: <work order>` on each card of a card series, and each role keeps the line when it sends the card on. hitl asks the cards of 1 card series 1 card at a time: it asks the next card only after the answer of the last card. hitl does not post the line on the card. The cards of 1 spec round (section 4, "Ask the Rule") are not a card series, because their answers do not depend on each other.
