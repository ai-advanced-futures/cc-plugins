# setup step 5b — Teams

A run of the setup skill reads this file when the user selects Microsoft Teams through the mailbox of product-messenger in step 5, or when the run fixes the readiness item `teams`. A step number in this file (step 2, step 4.5, step 7) is a step of the setup skill, and an item number is an item of this file. `<skill folder>` and `<main folder>` are the values of the setup skill.

The team talks in Teams through the mailbox of product-messenger: product-messenger's card service posts in the channel, and the factory sends it requests and reads its answers through 2 GitHub repositories. Do these in order. The script `<skill folder>/scripts/sofa-chat` does each call and each check.

1. The user installs product-messenger from its marketplace, version 0.1.3 or later, and starts a new session, because the hook of product-messenger sets `PRODUCT_MESSENGER_ROOT`. If `sofa-chat check` prints `product-messenger is not installed`, do this item again.
2. The user sets the GitHub token of the mailbox. Show this command with the `$ ` prefix: `python3 $PRODUCT_MESSENGER_ROOT/scripts/set_credentials.py MESSENGER_GITHUB_TOKEN --from-clipboard`. The user copies the token, then runs the command. Never ask for the token in the chat, because transcripts are not private. Wait for the user to say it is done.
3. Ask the user for 4 values: the channel key, the requests repository, the answers repository, and the GitHub login of the card service. Product Operations gives them. They are not in this repository and must not go into a file of it. Tell the user to ask Product Operations to add the GitHub login of the token to the `senders` and the `listeners` of the channel. Without this, the card service refuses each request of the factory (`request-refused` in the poller log).
4. For each person of the human team (`sofa-people list`), ask the user for the Entra object ID of that person, then run `sofa-chat person set --slug <slug> --entra-id <id>`. The ID stays in the state store of this machine. It never goes on a person page, because a person page is in the repository. Exit code 2: the ID is not a GUID; show the line and ask again. Exit code 1: no person page has the slug, or another person has the ID; show the line and ask again. The user can skip a person and add the ID later.
5. Run these 4 commands in this order:
   1. `sofa-chat setup-teams --channel <key> --requests-repo <owner/name> --answers-repo <owner/name> --service-login <login>`
   2. `sofa-chat listen`
   3. `sofa-chat poller ensure`
   4. `sofa-chat check`

   If a command exits with code 1 and `belongs to another job`, stop and show the line, because sofa does not overwrite the configuration of another job. If a command exits with code 3, do item 1 or item 2 again. Each line of `check` must start with `ok`. For a `FAIL` line, show its fix, do the fix, and run `sofa-chat check` again.
6. Ask the user whether new cards go to Teams now. If yes, run `sofa-chat use teams`. The team uses the new target at its next tick, with no restart. The readiness item `teams` blocks a start only when the target is `teams`.
