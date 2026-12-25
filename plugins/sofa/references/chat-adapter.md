# A generic chat adapter script

A sofa instance connects its own chat tool with 1 script, the generic chat adapter (ADR-0055).
The plugin holds no code of that chat tool. The script holds its own configuration and its own secrets.

`scripts/chat-adapter-example` is a script that works, with a folder as its "chat tool". Copy it as a start.
`scripts/chat_contract.py` is the helper. It uses only the Python standard library.

## Register, test and start

```bash
sofa-chat adapter set [--can-read] [--can-link] [--can-card] [--env NAME]... -- COMMAND [ARG]...
sofa-chat adapter check
sofa-chat use generic
sofa-chat adapter start
```

- `adapter set` keeps the start command in the state store. The command holds no secret.
- Give `--can-read` only when the script has the read operation.
- Give `--can-link` only when the script has the link operation. `adapter check` then also asks for the link of its test post.
  When the script runs already, run `adapter stop` and `adapter start` after `adapter set --can-link`, because the running script can be an older one.
  That start also turns on new cards. So with a new `--can-card`, a person looks at a card first, as the next item says.
- Give `--can-card` only when the script has cards with buttons (`references/chat-cards.md`). `adapter check` then also tests a card.
  The cards turn on at the next `adapter start`, because a script that runs already can be an older one. `card_on` of `adapter status` is `true` from that start.
  Before that start, a person must look at a card with `sofa-chat adapter try-card`. Run it directly after `adapter set`: the chat-connector starts a script that stopped or hangs, and that start also turns the cards on.
  When the card is not right, run `adapter set` at once with no `--can-card`, until the script is correct.
  In a team that uses this chat already, run `adapter stop` and `adapter start` after that look.
- Give `--env NAME` for each environment value that the script needs. The script gets no other value of the session.
  The value comes from the environment, else from the `env` block of `.claude/settings.local.json` of the main folder (git ignores it).
  `adapter status` names each value that is missing in `env_missing`, and it never prints a value.
- `adapter check` is the conformance test. It runs the script in a temporary folder with `SOFA_CHAT_CHECK=1`.
  The script sends 1 test post and 1 test reaction to its chat tool, and with `--can-card` 1 sample card and its edit. So point it at a test place when that value is set.
- `adapter check` stores its result (`check` of `adapter status`). The readiness item `chat-adapter` reads it, and `adapter set` drops it.
- The chat-connector role starts the script with `adapter start`, and starts it again when its heartbeat is stale.
- `/sofa:setup` (step 5c) does these steps with a person. It starts a background session that writes the script in `.sofa/chat-adapter/` from the brief of `sofa-chat adapter brief`.

## What the script gets

| Environment value | Content |
|---|---|
| `SOFA_CHAT_SPOOL` | The chat spool file. The script appends lines to it. |
| `SOFA_CHAT_OUTBOX` | The chat outbox folder, with `new/` and `taken/`. |
| `SOFA_CHAT_HEARTBEAT` | The heartbeat file. |
| `SOFA_CHAT_ADAPTER` | The name of the adapter (`generic`). |
| `SOFA_CHAT_HELPER` | The folder of `chat_contract.py`. |

The script also gets `PATH`, `HOME`, `LANG`, `LC_ALL`, `TMPDIR`, and each `--env` name.
The start command holds the adapter lock for the script. The script needs no lock code.

## The rules of a script

1. **Heartbeat.** Change the time of the heartbeat file at the start and at least each 60 seconds.
   After 180 seconds with no change, the chat-connector stops the script and starts it again.
2. **Whole lines.** Append each spool line in 1 write, with its new line. The reader skips a line that is not valid.
3. **Take before the send.** Rename an entry from `outbox/new/` to `outbox/taken/` before the send. Never read `outbox/taken/` again.
   A restart then cannot send a message 2 times.
4. **1 result for each entry.** After the send, append 1 result line: `sent` (with the id of the new message), `not-sent`, or `uncertain`.
   Use `not-sent` only when the chat tool gave a clear refusal. Use `uncertain` when the send call got no clear answer.
5. **No own events.** Write no line for a post or a reaction of the script's own account.
6. **Stop.** End in 10 seconds after `SIGTERM`.
7. **No secret in a file of sofa.** Write no token to the spool, to a result, or to the output of the script.

With the helper, rules 2 to 4 are these calls:

```python
import os, sys
sys.path.insert(0, os.environ["SOFA_CHAT_HELPER"])
import chat_contract as cc

adapter = cc.Adapter.from_env()
adapter.beat()                                         # rule 1
adapter.message(id, user, text, thread=None)           # an event of a person
adapter.reaction(target, user, reaction, removed=False)
got = adapter.take()                                   # rule 3: (name, entry) or None
adapter.result(name, "sent", id=new_id)                # rule 4
```

A script in another language runs the commands of the helper: `python3 "$SOFA_CHAT_HELPER/chat_contract.py" message|reaction|take|result|beat`.

## The lines of the spool

Each line is 1 JSON object. The helper adds `adapter` and `at`.

| `type` | Fields |
|---|---|
| `message` | `id`, `user`, `text`, and `thread` (the id of the first message of the thread) for a reply |
| `reaction_added`, `reaction_removed` | `target` (the id of the message), `user`, `reaction` |
| `gap` | `from`, `to`: the script did not listen in this time. The start command writes this line. |
| `result` | `entry` (the file name of the outbox entry), `state`, and `id`, `error`, `items` or `url` |

- An id is a text of 1 to 256 characters with no control character.
- `user` is the user ID of the chat tool. A user ID is linked to a person page by the answer of a linked person on a link card ("The link of a user" below), or by a person with `sofa-chat user set --slug <person> --id <user ID>`.
- `reaction` is a Slack reaction name with no colons, such as `white_check_mark`. Convert the names of the chat tool to it.
- `text` uses the Slack mark form. Convert the marks of the chat tool to it. A mention is `<@USER_ID>`.

## The entries of the outbox

Each file of `outbox/new/` is 1 JSON object.

| `op` | Fields | Result |
|---|---|---|
| `post` | `text`, and `thread` for a reply in a thread | `sent` with the `id` of the new message |
| `react`, `unreact` | `target`, `reaction` | `sent` |
| `read` | `target` (a message id) | `sent` with `items` |
| `link` | `target` (a message id) | `sent` with `url`, the http or https URL of the message. Give no `id` |
| `card` | `key` (the key of a card file) | `sent` with the `id` of the new message |

The items of a read are the messages of the thread (`type: message`, `id`, `thread`, `user`, `text`, and `own` true for a post of the script)
and the reactions of the message `target` (`type: reaction`, `target`, `reaction`, `users`).
A script with no read operation is set with no `--can-read`, and it gets no `read` entry.
After a gap, a person then confirms each open question again.
A script that can give the URL of a message is set with `--can-link`. With no `--can-link` it gets no `link` entry,
and a reminder of an open question says `no link`. The URL has no user name, no password and no token, because
sofa writes it into cards. For a message with no URL, give `not-sent` with an `error`. Give `not-sent` also for an
`op` that the script does not know, and send nothing.
A script with no cards is set with no `--can-card`, and it gets no `card` entry. `references/chat-cards.md` gives the rules of the cards.

## What the plugin does

- `sofa-chat post`, `react`, `unreact`, `read` and `link` write the entry and wait for the result line (30 seconds, or `--wait`).
  When no script took the entry in that time, `sofa-chat` takes it back, and the result is `not-sent`.
  When the script took it and gave no result, the result is `uncertain`, and nothing sends the entry again.
- The chat watch reads the spool, gives each line its number, and routes each event to a role.
- The start command starts a new spool file when the live file is above 1 MiB. The script appends only to the file that it got.

## The link of a user

The store keeps the link of a user ID to a person page. 1 user has 1 page, and 1 page has 1 user. The team keeps each message of a user with no link until a linked person answers a link card.

| Command | Who runs it | What it does |
|---|---|---|
| `sofa-chat user hold --seq N` | chat-connector | Tells if the author of the message is linked, and keeps the message for the link card when not |
| `sofa-chat user show --card LINK-n` | hitl, or a person | Prints the card and its held messages |
| `sofa-chat user link --card LINK-n --slug S --by-seq N` | hitl | Links the user to the page. The event N is the proof of the answer |
| `sofa-chat user refuse --card LINK-n --by-seq N` | hitl | Refuses the user, and drops the held messages |
| `sofa-chat user set --slug S --id ID` | setup, or a person | Links the user to the page by hand |
| `sofa-chat user unset --slug S` | a person | Removes the link of the page |

- `user set` and `user unset` stop in a session of the team.
- Before a command takes the link of a person away, it sends 1 post to the chat that names the person. When the script does not send it, nothing changes. So start the script first (`sofa-chat adapter start`).
