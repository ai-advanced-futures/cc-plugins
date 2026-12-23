# Area `run`: start the app and check a change

In the column "Options", the first option is the recommended one, and the word in code font is the value for `--choose`.

| Step | Needs | Result | Options | Action |
|---|---|---|---|---|
| `run.run` | none | none | "Start the app now" (`set-up`) | Start the skill `run`. |
| `run.verify` | none | none | "Show the line" (`typed`) | Print the line `/verify`. Save `typed`. |
| `run.browser` | `browser-chrome-possible` | `playwright-mcp` | "Claude in Chrome" (`chrome`), "Playwright" (`playwright`) | See the section below. |

## `run.run`

`run` starts the app and looks at it, so a later check can use the real app and not only the tests. When the app started, save `set-up` with the start command in the note, and stop each process that the run started.
When it did not start, save `by-hand` with the cause, for example "CLAUDE.md does not name the start command". The person can then type `/run-skill-generator`. It makes the project skill `.claude/skills/run-<name>/` with the start steps, and it commits that skill.

Tell me more:

- Plan and cost: each plan. It uses tokens of this session.
- Files: none.
- Docs page: `commands`.

## `run.verify`

`/verify` builds the app, runs it, and looks if a change does what it must do. The person types it after a change, because Claude does not start it by itself.

Tell me more:

- Plan and cost: each plan. It uses tokens of the session.
- Files: `.claude/skills/verify/SKILL.md`, when it had to find out how to start the app.
- Docs pages: `commands`, `skills`.

## `run.browser`

Claude needs a browser tool to check a web page. When the app has no web page, put "Skip" first.
When `browser-chrome-possible` is `wrong`, put "Playwright" first and give the cause from `detail`.
When this session already has browser tools, say which ones, and ask with the options for an item that is already `ok`.

### Claude in Chrome

Save `by-hand` with the note "Claude in Chrome". These are the steps of the person:

1. Install the extension "Claude in Chrome", version 1.0.36 or later, in Chrome, Edge, or another Chromium browser.
2. Sign in to Claude Code with `/login`, with the same claude.ai account and organization as in the extension. An API key or a token of `claude setup-token` does not work.
3. Start `claude --chrome`, type `/chrome`, and look that the extension is connected. If it is not, restart the browser.
4. To load the tools in each session, select the option in `/chrome` that turns them on by default. Each session then uses more context.

When the person says "Done", ask if 1 page of the app opened with it. Save `by-hand-done` for a yes, also when `playwright-mcp` is `missing`, because that item is about the other tool.

### Playwright

Show this command in the question, then run it. It writes `.mcp.json` at the root, so the full team gets the server after the commit of that file:

```
claude mcp add --scope project playwright -- npx -y @playwright/mcp@0.0.88
```

Detect again. When `playwright-mcp` is `ok`, save `set-up` with this note: "restart Claude Code, approve the server, and check it with claude mcp list". In a terminal session, Claude Code asks each person before it uses a server of `.mcp.json`. With `claude -p` and in most cloud sessions, it uses the server with no question.
The server needs Node.js 20 or later, and it uses the Chrome of the machine. On a machine with no Chrome, print this line for the person:

```
$ npx -y @playwright/mcp@0.0.88 install-browser chrome
```

Tell me more:

- Claude in Chrome uses the browser and the sign-ins of the person. It needs a direct Anthropic plan. It does not work on WSL, Bedrock, Vertex AI or Foundry, or with Zero Data Retention. With HIPAA, it is off until an Owner turns it on, and the agreement does not cover data that goes to other sites.
- Playwright opens a browser with its own profile, which keeps each sign-in that you make there. The option `--isolated` keeps none. It works with each plan. The Claude Code docs use it as an example of an MCP server.
- Files: none for Claude in Chrome, `.mcp.json` for Playwright.
- Docs pages: `chrome`, `mcp`, `mcp-quickstart`.
