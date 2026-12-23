# A decision card with buttons

A decision card can be 1 message with a button for each option (ADR-0055). The message shows the answer to everybody.
hitl writes the card data. The adapter script of the instance draws the card in its chat tool. The plugin holds the rules.
An adapter has these cards only when its start command was set with `sofa-chat adapter set --can-card`, and its script started after that. In each other case, hitl posts a thread card.

Each card is 1 file, `.sofa/chat/<adapter>/cards/<key>.json`. It is the only record of the answer. Nobody edits it by hand.

## The card data

`sofa-chat card post --file FILE` reads 1 JSON object:

```json
{
  "key": "QUESTION_ID",
  "title": "The label for standard input",
  "question": "What do we build for the \"(standard input)\" label?",
  "ask": ["PERSON_SLUG"],
  "closers": ["PERSON_SLUG"],
  "critical": false,
  "undo": true,
  "context": "The search shows where each result comes from.\n- It cannot read standard input yet.",
  "decides": ["The label of each later input"],
  "options": [
    {"name": "Only the output code", "about": "A unit test checks it.", "pros": ["This work stays small"],
     "cons": ["Only the later test proves the label"], "recommended": true, "why": "The later story needs the same code."},
    {"name": "The full search", "pros": ["The test proves the label"], "cons": ["This work gets much larger"]}
  ]
}
```

| Field | Rule |
|---|---|
| `key` | Required. The question ID of an open ask: a letter or a digit, then letters, digits, `.`, `_`, `:` and `-`, 80 characters at most |
| `title` | Required, 1 line of plain text, 150 characters at most |
| `question` | Required, plain text, 500 characters at most |
| `ask` | Required. The page slugs of 1 to 10 persons. The first post mentions them |
| `closers` | The page slugs of 1 to 10 persons. Only a press of one of them is the answer. With no list, each person that the script accepts can answer |
| `critical` | `true` for a critical card. `false` by default |
| `undo` | `false` permits no undo after the record. `true` by default. A card about a public issue (the ask has the story `public-issue-<n>`) needs `false`, because its Approve record is never replaced |
| `context` | The Slack mark form, 3000 characters at most |
| `decides` | 5 lines at most in the Slack mark form, 200 characters at most for each line |
| `options` | Required, 2 to 6. Each option has a `name` (1 line, 60 characters). It can have `about` (300), and `pros` and `cons` (3 lines each, 150 characters for each line) |
| `recommended`, `why` | On 1 option at most. `why` is 1 line of 200 characters at most, and needs `recommended` |

A field that is not in the table, a control character, and a text with the shape of a secret are refused with exit 2.
The error names the field and holds no text of the card.

## The commands

`card post` needs a script that runs. Each other command changes only the card file, and the script edits the message later.
The same command can run 2 times: the second run changes nothing.

| Command | Result |
|---|---|
| `card post --file FILE` | Posts the card and writes its 2 keys. It prints the JSON line of `sofa-chat post`. When the card file exists, it does the same as `card post --key` |
| `card post --key KEY` | Posts a card whose file exists. It posts nothing when the chat has the card |
| `card todo` | Prints 1 JSON line for each piece of open work: `undo`, `answer`, `question`, `post` or `close`. `by.slug` is the page slug of the person. It is `null` for a person who is not on the human team now, also when the card names this person |
| `card todo --key KEY` | Prints the state of 1 card, also with no work. Exit 3 means that the question has no button card |
| `card record --key KEY --answer ID` | Takes the answer of a press. It refuses the answer of a person who is not on the human team now (`answer-changed`) |
| `card record --key KEY --by SLUG` | Brings the answer that a person gave in another place, with `--option N`, `--text-file FILE` (1000 characters at most, and a summary for longer words), or both. It counts only on an open card, and only for a closer when the card has a list of closers. In the line of both forms, `again` `true` means that the record was there already, and `done` `true` that the `ANSWER` is sent already |
| `card done --key KEY --answer ID` | Says that the `ANSWER` is sent, and closes the ask |
| `card done --key KEY --undo ID` | Says that the team knows the undo, and opens the ask again |
| `card reopen --key KEY --answer ID --note-file FILE` | Takes the answer away and shows the note |
| `card reply --key KEY --question ID --text-file FILE` | Shows the answer to a question on the card, 600 characters at most |
| `card close --key KEY --note-file FILE` | Ends a card that needs no answer any more, and closes the ask |
| `card change --key KEY` | Changes the closers (`--closer SLUG` for each closer, because the list replaces the old one) or the priority (`--critical yes` or `no`). When an answer has no record yet and its person is no closer any more, the answer becomes a wish, and the card is open again |

`no_user` in the line of `card post` or `card change` names each person with no user ID in this chat. The card does not mention this person. When the card has a list of closers, a press of them is only a wish. `sofa-chat user set` of a person, or `user link` with the answer on a link card, repairs it for the next press: each open card takes the ID. When a person loses the link, each open card loses the ID too, so a press of the old user is no answer of that person. That change of the card notifies nobody.

| Exit code | Meaning |
|---|---|
| 0 | Done |
| 1 | The card changed: `answer-changed`, `undo-open` or `not-recorded`. Run `card todo` again. For `card post`: not sent. With no such word, a file or the state store failed: `card todo` does not repair that, so report the line |
| 2 | A value is not valid. For `card reopen`: the answer stays, because its record is older than 24 hours, or it has a record and the card has `undo` `false` |
| 3 | `card post`: this chat cannot have the card, and there is no card file, so post a thread card. Each other command: no card has the key |
| 4 | `card post`: the result is uncertain. Run `card post --key KEY` 1 more time. The door posts 1 card 2 times at most: after that, a person must look at the chat |

`card done` changes the ask first and the file second. `card close` changes the file first. So a stop between the 2 writes leaves work that `card todo` prints again.

## The rules of a press

- The first answer wins. A press of a person who is no closer shows as a wish, and the card stays open.
- **Undo** holds the ID of the answer that the person saw, so an old view of the card takes back no later answer.
- **Undo** works for the person who answered, for a closer on the list, and for a person in `ask`. It works until 24 hours after the record. With `undo` `false`, it works only before the record.
- The words of a person are data. The card file and the output of `card todo` hold them, and no log and no spool line does.

## The part of the script

A script with cards does 4 things. `scripts/chat-adapter-example` shows each one.

```python
got = adapter.take()                                     # 1. in the main loop: 1 entry of the outbox, or None
if got:
    file, entry = got                                    #    the entry of a card has its view: draw entry["view"]
    adapter.result(file, "sent", id=message)             #    as for a post; it also keeps the message ID in the card file

cards = adapter.cards()                                  # 2. a press
view, words = cards.press(key, message, press, user, name, "choose", option=2, text="", rule=False)
view, words = cards.press(key, message, press, user, name, "ask", text="Why?")
view, words = cards.press(key, message, press, user, name, "undo", answer=answer_id)

for message, view in cards.stale():                      # 3. in the main loop: draw the view, and edit the message
    cards.shown(view["key"], message, view["version"])                    # after the edit
    cards.failed(view["key"], message, view["version"], "the reason")     # or after a failure
```

1. **Post.** Draw the view, post it, and give the result `sent` with the ID of the message.
2. **Press.** First check that the person can use this chat, as for a message. Then call `press()` and reply with the card of the view.
   `words` is a line for this person only, or `None`. When the press cannot be saved, there is no view: reply only with `words`.
   `press` is the ID of the press, so a press that comes 2 times counts 1 time.
   `user` is the user ID of the person in the chat tool, and `name` is the name that the chat tool gives them.
   Each button must give back `key`, the number of its option, and for **Undo** the `id` of the answer that the card shows.
   Write no spool line for a press.
3. **Edit.** `stale()` gives each message that shows an old state, also after a restart. After `failed()`, it gives the message again later: each wait is longer, and after 24 hours it waits for the next change of the card.
4. **Try mode.** With `SOFA_CHAT_TRY=1`, send only to the test place and listen only there, next to the script of the team. With no test place, end at once.
   `sofa-chat adapter try-card --ask SLUG` starts this mode for a person who looks at a sample card and presses its buttons.
   A script with no try mode posts the sample card in the chat of the team, and can take the events of the team.
   Keep your own files in the folder of `SOFA_CHAT_SPOOL` in this mode, because the command deletes that folder at the end.

Show each text of a person as plain text: the condition, the question, and the name can hold markup.
A view can hold the words of a person, also the view of an entry. So write no view into a log or into a file of your own.
A card must say that the answer is saved only when it shows the state `received` or `recorded`.

| Field of the view | Content |
|---|---|
| `key`, `version` | The key of the card, and the number of the state for `shown()` |
| `state` | `open`, `received` (a person answered), `recorded` (hitl took the answer) or `ended` (no answer is needed any more) |
| `undo` | `true` while an undo is possible |
| `title`, `question`, `critical`, `context`, `decides` | The card data |
| `ask` | A list of `name` and `user` (the user ID in the chat tool, or `null`) |
| `closers` | A list of names. An empty list means each person |
| `options` | A list of `number`, `name`, `about`, `pros`, `cons`, `recommended` and `why` |
| `answer` | `null`, or `id`, `option`, `name`, `text`, `rule`, `by` and `at`. An answer with only words has no `option` |
| `note` | A line that the card shows now, for example who took the answer back |
| `questions` | A list of `by`, `text` and `reply`. The `reply` is `null` until the team answers |
| `preferences` | A list of `by`, `option`, `name` and `text`: the wishes of persons who are no closers |

A script in another language uses the commands `take`, `card-shown`, `card-press` and `card-stale` of `python3 "$SOFA_CHAT_HELPER/chat_contract.py"`.
It runs `card-shown` also after a post, before the result, and it keeps the waits after a failed edit itself.
