---
name: onboarding-check
description: 'Show a new engineer of a sofa team each setup item that is missing, and its fix: the GitHub login and access, the plugins, uv, the person page and the chat. It writes nothing. Use when the user says "/sofa:onboarding-check", "am I set up for the sofa team", or "onboarding check".'
allowed-tools: Bash(python3 *) Bash(${CLAUDE_SKILL_DIR}/../../scripts/onboarding_check.py *)
metadata:
  internal: true
---

# onboarding-check — is your setup ready for the sofa team

This check writes nothing, posts nothing and installs nothing. It does not fetch. The person does each fix.

## Step 1 — Run the script

Run it from the folder of the repository:

```
python3 ${CLAUDE_SKILL_DIR}/../../scripts/onboarding_check.py --json
```

Exit 2: the folder is not a git repository, or it has no `docs/adlc.md`. Tell the person to run the check in the folder of the team repository, and stop.

Each line is 1 JSON object. A row has `id`, `area`, `status`, `detail` and `fix`. The object with the id `draft` is the draft request for a person page.

## Step 2 — Check the row chat-channel

The script gives `chat-channel` as `unknown`, with the Slack value in `detail`.

- Slack is `none` or a placeholder: set the row to `ok`. Do not check Teams: only the factory machine can read it.
- Slack is a channel and you have Slack tools: find the channel, and read the Slack ID in the key `slack_id` of the row `person-chat-id`. The person is a member: `ok`. Not a member: `missing`, with the fix "join the channel <channel>".
- Slack is a channel and you have no Slack tools, or the row `person-chat-id` has no `slack_id`: keep `unknown`, and say the cause.

Only read the channel, because the person decides what to post.

## Step 3 — Show the result

Print the table `| Item | Status | Fix |`. Put the `missing` and `wrong` rows first, then `unknown`, then `ok`.

When the `draft` object is there, show its `text` and say where to send it:

- `route` is `channel`: post `text` as a top-level message in `channel`. Keep the `batch` line out of the post, because it is for the session that writes the page.
- `route` is `request`: give `text` to the operator of the factory, who runs `/sofa:request` on the factory machine.

When 1 or more rows that are not `ok` have a fix with "(team request)", show that route too, also with no `draft` object.

Leave the person page to the team, because a person must confirm a page.
