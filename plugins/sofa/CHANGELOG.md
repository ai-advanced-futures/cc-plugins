# Changelog

## 22.12.20

- The merger now stops with `BLOCKED · team` when GitHub gives a PR head that is not a full commit id. Before, it could take a full id from git and push to the branch of the author.
  4 steps of the merger and of the author of a PR now print their exit code, because Claude Code shows no exit code when `git diff` or `git grep -q` exits 1.
  You change nothing.

## 22.12.19

- **The guide of the generic chat adapter says when to restart the adapter script for message links.** The text of version 22.12.7 gives a short command that is not complete. The full form is `sofa-chat adapter set [--can-read] --can-link [--can-card] [--env NAME]... -- COMMAND [ARG]...`. Give again each option that the team uses, because a run turns off each option that is left out. Then run `sofa-chat adapter check`. When the adapter script runs already, run `sofa-chat adapter stop` and `sofa-chat adapter start` after that, because the running script can be an older one. Do the same stop and start when you turned on `--can-link` before this version and did not restart the script.

## 22.12.18

- The `wrapup` factory skill moves to `ai-advanced-futures/cc-plugins` at `8a46d6e4e105432d40395a56881bd01cf1476498` (PLAN-STORY-1201). Its `allowed-tools` permits `git checkout`, `git switch`, `git branch`, `git worktree`, `git remote set-head` and `git symbolic-ref` only in the fixed form of its steps, so a call gives a name and no option. Outside a worktree, `wrapup` returns to the default branch with `git switch --guess -- <default-branch>`. When this command fails, `wrapup` stops and keeps the branch: correct the cause that git reports, then run `wrapup` again. A first `/sofa:setup` installs the new pin. `/sofa:readiness` does not report an older `wrapup` that is already in a repository: to move it, run `DISABLE_TELEMETRY=1 npx --yes skills@1.8.1 add 'ai-advanced-futures/cc-plugins#8a46d6e4e105432d40395a56881bd01cf1476498' --skill wrapup -a claude-code -a codex -y` in a worktree of that repository, and merge the result. A machine with a personal copy in `~/.claude/skills/wrapup` keeps the old text until the person moves that copy away.

## 22.12.17

- The auto mode rules now block `claude rm` of a team session that is not stopped, and the delete of a remote branch that can lose commits. Before a remove, read `claude agents --json --all`: the row of the job has no `pid`. Before a delete, compare the head of the remote branch with the head commit of its pull request. The rules get active at the next `sofa-automode apply`.

## 22.12.16

- A product PR of a story station gets its post in the team chat. The orchestrator gives the line `This PR gets a post.` to each story station, the station gives it to each of its reviewers, and the first `REVIEW` for the PR starts the post.

## 22.12.15

- `sofa-worktree` saves who made each worktree, so the leftovers report still lists an old worktree of the team after `git gc` cuts its log.

## 22.12.14

- A text for a person quotes a decision of the log and shows no decision ID (PLAN-STORY-1363). `sofa-state decision line --id <D-id>` prints the line of the block `## Autonomous decisions`: the sentence of the store in quotation marks, its origin, and the ID in an HTML comment. `decision check` finds the decision by that ID and refuses a line that is not the line of the store. `decision log` now refuses a `--summary` that names a decision ID: say in words what that decision is. The new option `--note` keeps the pages, the role names and the IDs that decision-judge wrote in the summary before. `sofa-state walk` gives the date, the confidence and the sources of each decision, and `/sofa:review` shows them. A line in the old form still passes for a decision from before the update. After the update, reload the merger first, because an old merger holds a PR with the new line.

## 22.12.13

- A read-only helper of a story station can run the reader scripts of a plugin in the new start form, in which the command names the plugin folder. The old form stays valid.

## 22.12.12

- Plugin scripts start in the plugin folder and work in the project folder.
  The Slack listener, the Plan calls and the person page calls start in this form. `sofa-plan` also takes a relative path option as a path in the main folder. The station hook accepts the new command form of a script.
  A script stops with an error when it starts in the plugin folder and the shell gives no `PWD`.

## 22.12.11

- A past decision of the decision log is no source for a later decision (PLAN-STORY-1362). `sofa-state decision log` refuses a D-id as `--basis`: name the graph page that holds the rule, or ask decision-judge. `sofa-state decision check` refuses a `· judge <D-id>` mark of a decision for another story. Rows from before the update keep the old rule. decision-judge decides from the graphs and from the facts of the task, and sends each answer that later work must follow to the graph that owns it. A repository that used the log as a memory of rules moves those rules into its graphs first: the template step names how.

## 22.12.10

- No text of sofa gives a page of a brain a score, because no brain can store one. After a veto, an undo, or an answer against the pick, scribe corrects the text of the pages with the new task `correct`. The monthly staleness pass finds old pages by their date only. The planner writes a product fact that a person confirms into the PRD. `/sofa:maturity` measures how recent the pages of the brains are. The assessor of decision-judge gives medium confidence at most when the evidence is in pages that nobody compared with `main`, so more questions can go to a person while that compare fails. The template has a new step, which `/sofa:start` applies: it changes the scribe row, 1 writer row and 2 lines of the decision flow, and shows you each text about scores in `docs/adlc/roles/`.

## 22.12.9

- In a story station, the specifier, architect, designer, implementer and tester can now write a file and run a test in 1 call, also when the text of the file names a command that the station hook refuses, such as `dispatch.sh` or `claude -p`. The same holds for 1 or more `python3 -` heredocs that only edit files. The hook still refuses a real start, a call that writes a shell script and runs it with `bash`, and Python code that can start a program. Python code next to a script can write only to literal file names. When only the text of a heredoc is the cause of a refusal, the refusal now names the form with 2 calls. The reviewer, verifier, security and code-quality roles keep the old check.

## 22.12.8

- The decision log takes inserts only: a correction and a veto are new rows, and the state store refuses each change of a row.
  
  - `sofa-state decision log --replace` is gone. Use `--corrects <D-id>`: it writes a new decision and keeps the old one.
  - `sofa-state decision veto` needs `--by` and `--summary`, so the log keeps who vetoed and why.
  - New stop: after the first command of this version on a store, a session of an older version cannot run `decision log --ask`, `decision log --replace` or `decision veto`. Start the open sessions of the team again after the install, `hitl` first.
  - A session of an older version reads a new veto or a new correction as absent, with no error, so it can act on a decision that is not valid. Start all sessions of the team again before the first veto or correction.
  - `sofa-state snapshot fix-logins` no longer changes the decision log.

## 22.12.7

- A generic chat adapter can give the link of a message. `sofa-chat link` then prints the http or https URL that the script gives, and a reminder of an open question holds that link. A team turns it on with `sofa-chat adapter set --can-link`, after its script answers the new `link` entry (`references/chat-adapter.md`). Nothing changes for a team that does not.
- The auto mode rule "Team chat posts through the generic adapter" also covers `sofa-chat link`. A team with that rule applies the auto mode rules again.

## 22.12.6

- When you type a request for the work of another role in the session of a station, the station now tells you which role gets it and sends your exact words to the orchestrator. The orchestrator gives them to that role with no card, and new product work goes to requests. The words are never an approval: give an approval on the card or in the user step.

## 22.12.5

- A story station starts again in a repository that has the row of the template. The template gave the role `story-station` the Count `0–n`, and `dispatch.sh` refuses that value, so each start stopped with `bad Count value for role story-station`. The template now has `—` (no limit). The next `/sofa:start` updates `docs/adlc.md` and changes the cell `0–n`. A limit that the repository wrote itself stays.

## 22.12.4

- decision-judge trusts the brains with no score. Before, high confidence needed a page with a veracity of 70 or more. No brain can store a veracity, so a question that followed from an accepted ADR could go to a person as `medium`. Now a page of the `adr`, `prd`, `system-design` or `ddd` graph, or the roadmap record, can give high confidence, also when the page is a draft or is old. A page that is deprecated, an ADR that is not accepted, and a page that can disagree with `main` cannot. A page of the `knowledge` graph that names no decision gives `medium` at most. As a result, decision-judge can decide more questions that change the text of an ADR. The daily digest shows them, and a person can veto each one.

## 22.12.3

- Sofa no longer counts advisor calls. This also holds for you if you still have the advisor on: the cost of its calls is then in no figure of sofa, and no line shows it. It holds before Claude Code turns the advisor off, and after it with `CLAUDE_CODE_ENABLE_DEPRECATED_ADVISOR=1`. The advisor calls that sofa counted before this version keep their cost.

## 22.12.2

- In the generic chat, a person who is already linked confirms each new user on a link card. The team keeps the messages of the new user and marks the first one with an hourglass. After the answer, it handles them in order, or it drops them after a refusal. The interview of requests no longer starts for such a user. Slack and Teams do not change.
- A new answer, or `sofa-chat user set`, replaces a stored link at once. Before a person loses the link, a post in the chat names that person. `user set` now also moves a user ID that is on another page. It refused that before.
- When a person loses the link, each open card with buttons loses the user ID of that person too, so the old user cannot answer in their place.
- `sofa-people sync` also removes the generic chat link of a person who left the team.
- New stop: `sofa-chat user set` and the new `sofa-chat user unset` stop in a session of the team. A person runs them in their own terminal.
- New stop: `sofa-chat user set` stops when it takes a link away and the generic adapter does not run, because the warning cannot go out. Run `sofa-chat adapter start` first.
- A new migration step adds the link card to the rules of an installed `docs/adlc.md`.

## 22.12.1

- The orchestrator now sends each `ANSWER` to each station that waits for the decision, not only to the station that asked. It finds the open work orders whose `waits_for` text names or describes the question, and it sends 1 message to each station. Before, a station that relayed the question or waited for the same decision stayed stopped. A migration step changes the same line in the decision flow of an installed `docs/adlc.md`, or of `docs/adlc/rules/flows.md`.

## 22.12.0

- Each session of the team now reads much less text at its start. `docs/adlc.md` has 1 line for each rule, and the full text is in the files of `docs/adlc/rules/`, 1 file for each type of action, for example `push.md`. A session reads the file just before that action (ADR-0063).
- `dispatch.sh` puts the station brief into the start prompt of each role at a fresh start. Before, only a story station got it. The brief has section 1, section 2 and the message format of `docs/adlc.md`, so the session does not read the full file.
- A new migration step moves the rules of an installed `docs/adlc.md` into these files with the new script `sofa_rules_split.py`. It keeps your words, your rule numbers and your own lines, and it changes no rule. A rule that only your team has stays in `docs/adlc.md` in full. When a rule that moves has other words than the template, the script names it, and the session corrects its new line to your limit. A team that does not migrate goes on as before, and its sessions get a brief of its file.
- New stop: the hook `push-rule-guard` refuses a `git push` of a station that did not read `docs/adlc/rules/push.md` since its start or its last compaction. Read the file with the Read tool and `limit` 2000, then run the same command again. After 2 refusals the push passes. A team with no such file gets no refusal. To turn the hook off, set `CC_PLUGINS_SOFA_PUSH_RULE_GUARD_ENABLED=0`.
- New stop: `/sofa:start` stops when `docs/adlc.md` names a rule file that is not there. Put the file back from the git history, or run `/sofa:setup`, which does it.
- The updater counts each 7 days how often the sessions read a rule file before its action. It reports each file below 90% to the retro.

## 22.11.8

- Station Rule 7 (`references/station/proofs.md`) now says what to do when the `process` line of the Proofs block leaves out a role that reviews. The author adds the role before the first `APPROVE` of the pull request. After that `APPROVE`, nobody edits the line, also not the merger, and a missing role name is no finding and stops no merge.

## 22.11.7

- After a pause, a timer role that got an overdue `TASK` has 60 minutes from `RESUME` before the orchestrator reports it to the troubleshooter.

## 22.11.6

- After a safety check (a hook of sofa, the auto mode check or a permission rule) refuses a call, a session tries no second way to the same result. The rule is now in the station skill (Rule 5b), so it holds in each team, with 3 exceptions. The session names the refusal and writes the step as not done. An installed `docs/adlc.md` gets 1 place for the exceptions of its repository, and keeps the exceptions that it has.

## 22.11.5

- **The lifecycle executor has the kind `cancel`, with its switch off (PLAN-STORY-1153, ADR-0058).** `sofa-lifecycle request --kind cancel --cause stall` stops a busy station that is stuck in an expired API wait, proves that the old process ended, and starts the same session again. It acts only when the code proves the identity of the session, the expired wait, no open tool call and no child work. The store key `lifecycle.cancel` is its switch. This version refuses each `cancel` with `cancel-off`, also with the switch on, because the minimum time before the new start has no measured value yet.
  
  **A new stop: a team session can write only `off` to `lifecycle.executor` and `lifecycle.cancel`.** `sofa-state kv set` refuses each other value from a team session, also from the orchestrator (exit 2). To turn a switch on, a person runs `sofa-state kv set <key> on` at the factory machine, in their own terminal.
  
  After `off` of `lifecycle.executor`, the orchestrator settles the open operations before it starts a station by hand.

## 22.11.4

- New stop: a judge of a story station can no longer run `patch` outside its scratch folder. Run it alone in 1 call, as `patch -p1 -d <folder> -i <diff file>`, on your own folder `/tmp/<story id>-<role>-...` or on your scratch worktree with a name that starts with `<story id>-<role>-`. The diff changes only files that exist there (PLAN-STORY-1338).
- The hook of a story station permits a builder or a judge a search pattern with `|` and the word `sed` after the pipe of a program such as `python3`: `python3 m.py | grep -E 'a|sed'` (PLAN-STORY-1341).

## 22.11.3

- The child-work check of `sofa-lifecycle` reads the store key `lifecycle.standing.<role>`: 1 full command on each line, for example `python3 <path of the script> <arguments>`. Such a command does not hold a restart of a station of that role, as a child process or as a background command. The script path and each argument must be the same. The default is no key, and then nothing changes.
- `sofa-state kv set` refuses a `lifecycle.standing.` key from each team session other than the orchestrator (exit 2). decision-judge approves each program before the orchestrator writes it.

## 22.11.2

- `/sofa:readiness` and `/sofa:setup` no longer ask for the advisor of Claude Code. The readiness item `advisor` is gone from the table, from `--json` and from `--pending`. A script that reads this item finds nothing (PLAN-STORY-1370).

## 22.11.1

- `readiness.py --pending` prints no setup step that is already done. The item `operator-page`, and the row `person-page` of `onboarding_check.py`, read the branch that the key `branch` of the graph `knowledge` in `.claude/knowledge.json` names, else the default branch. A branch that git cannot read, or a `branch` value that is not a name, gives `unknown` with a fix, and does not block the start. The item `adlc-placeholders` reports a row only when its value starts with a placeholder, so an example in the explanation of a filled value does not count. When the registry names a branch, step 6 of `/sofa:setup` saves the person pages to it. Before it adds them, it asks to keep or to drop older changes that nobody saved.

## 22.11.0

- hitl posts a decision card with buttons in the generic chat, when a person turned these cards on with `sofa-chat adapter set --can-card`. A person answers with 1 press and needs no second confirmation. The card shows the answer to everybody, and **Undo** takes it back for 24 hours.
  
  - hitl does the work of a card with `sofa-chat card todo`: an answer, an undo, a question, a post or a close. A stop between 2 steps loses no answer.
  - The chat-connector sends hitl a `TASK` when a card has new work. The orchestrator does nothing for a repeated answer. When a person takes an answer back, each role that got it stops that work, and the merger holds its open PR until the author compared it with the next answer.
  - `/sofa:setup` (step 5c) asks if the script must show cards with buttons, and a person tries a sample card before the team uses it.
  - Section 7 of the template names the card with buttons, with a migration step. The auto mode rule for the generic chat covers the `card` commands.
  
  A team with Slack, with Teams through product-messenger, or with a generic adapter with no such cards keeps the card as a thread.

## 22.10.48

- The chat contract gets decision cards with buttons, for an instance with a generic chat adapter. A card is 1 message: a person chooses an option with 1 press, with or with no condition, asks a question, or takes the answer back. The message shows the answer to everybody.
  
  - `sofa-chat card post`, `todo`, `record`, `done`, `reopen`, `reply`, `close` and `change` are the commands for hitl. Each card has 1 file in `.sofa/chat/<adapter>/cards/`, which is the only record of its answer. `references/chat-cards.md` gives the card data and the part of a script.
  - `sofa-chat adapter set --can-card` says that the script has cards, and they turn on at the next `adapter start` (`card_on` of `adapter status`). `adapter check` then tests 1 card and 1 edit, and `adapter try-card` posts a sample card to the test place for a person.
  - The chat watch prints a `card-work` line when a card has new work for hitl.
  - `sofa-state ask reopen` opens a closed ask again. `ask approve` and `recommend decide` accept the same record a second time and change nothing, so a stop between 2 steps does not block the answer.
  
  Nothing changes for a team with no `--can-card`. No role uses the cards yet.

## 22.10.47

- `sofa-state prune --days <n>` keeps the gate results of the merger for `<n>` days when `<n>` is more than 14, so 1 number covers an audit period. It removed them after 14 days before. With 14 days or less, they stay for 14 days as before.

## 22.10.46

- The data file of the live Board is smaller, so a live Board can start again below the limit of 40,000 bytes (PLAN-STORY-1372). `sofa-board live-data` writes the stories, the features and the history as tables, writes only the number of the finished stories that the forecast uses, and lists only the features with a story in work or with a story that people hold. Each other feature is a count in its column, and all counts stay exact. The live page does not name a feature that has only backlog stories; the page of `/sofa:board live server` names it. A live page that was open before this update cannot read the new file: load the page again.

## 22.10.45

- A story station stops when its spec must change after the PR opened, and when the story grows past a limit.
  decision-judge and the station give each answer and each blocking finding 1 of 3 classes: `no change` (fixed in the same PR), `new story` (the PR does not change for it) or `change`. On `change`, the station sends `BLOCKED · scope` and stops, the specifier puts all known changes in 1 spec amendment, and a fresh station continues the story after its merge. When a decision drops the amendment, the orchestrator ends the hold of the PR.
  
  4 new stops of a run that works today:
  
  - No role starts for a new head after 4 judged heads of the story, or at a cost of $100. The station sends 1 `BLOCKED · scope`. Answer it with `Limit: go on` or `Limit: stop`. The new command `sofa-state story start-check` gives the counts. With no price list in the floor configuration, the cost has no limit, and the station says so.
  - The hook of a story station refuses the start of a judge whose task does not have exactly 1 line `Judge head: <40-character sha>`. Add the line when you start a judge by hand.
  - `sofa-state story step --kind start` for a judge role needs `--head` and `--pr`. Add both options to a script that writes such a row.
  - The hook refuses `sofa-state story step` for each builder of a story station, also with `--db` of a test store, because only the station writes the rows of the story. In a test, start the command from a test file and not from a Bash call.
  
  A station that is live with the old version finishes as before. A fresh station can take a story that is already over a limit: it then blocks at its first start of a role.

## 22.10.44

- A station now sees when the pages of an answer are old. The new command `sofa-brains compare` compares the graphs in the folder of the session with their remote branches, and it names each page that differs. Station Rule 2 runs it beside each ask, and the station then reads the current text of a changed page with `git show`. When the command cannot compare a graph, the station says so and does not call the answer current.
  
  Rule 2 also has a search line for an ask skill other than `knowledge:ask`. The reader of such a skill now does the searches that the steps of the skill name, so `architecture:ask` finds the ADR that replaced an old one. The rule for `knowledge:ask` does not change.

## 22.10.43

- The hook of a story station stops fewer correct commands: it reads the name of a guarded program in a search pattern or a path, the text of a heredoc that only writes a file or a page of a graph, and `sofa-state --help` as harmless.
- A refusal for a variable in the path of an output file now names the variable and gives the permitted form. The role prompt gives the permitted form of an output file, an edit and a mutant.
- New stop: the hook reads a command after `rtk` as the command itself, so `rtk gh pr merge` or `rtk git push --force` is now refused. Run only the commands that your role permits.
- New stop: a judge cannot post its verdict when the verdict file does not name each refusal of the hook, or when an approval has a check that was not done. Put `Refusals: <n>` and 1 line for each refusal into the file, as the role prompt says.
- New stop: the hook of a story station checks a program name in each case, because macOS runs `gh` for `GH`. It also refuses a brace that the shell expands in a `gh` command or as a program name. Write the program name in lower case, and write each word of a `gh` command or quote the brace.

## 22.10.42

- `/sofa:floor live artifact` and hitl publish the live floor and write its data with the tools of the MCP server `claude-artifacts`, so the live floor works in a background session (PLAN-STORY-1283).
  
  - **New stop.** A session that has only the built-in tools `Artifact` and `ArtifactData`, and not the server, now stops at `/sofa:floor live artifact`. Connect the server `claude-artifacts`, or use `/sofa:floor live server`.
  - The first refresh after the update publishes the page 1 time. The link stays the same.
  - The live page is now a full HTML document with a search text, and the list of your requests on it has its layout again.
  - `/sofa:floor artifact` always gives the path of the file. It publishes the page only when the session has the built-in `Artifact` tool, and says in 1 line when it does not.

## 22.10.41

- A new migration step adds the sentence `The roadmap report of hitl mentions nobody.` to the rule `Mention the human team` of an installed `docs/adlc.md`. A rule that already says it stays as it is. The migration of `/sofa:start` now changes only the text that a step names: it keeps each other line that differs from the template, and tells the user. Before the commit, the session gives the migration step and its words for each changed line, and the new script `sofa-migration-check` checks them. The session puts back each change that no step names, and commits only when the script finds no open change.
  
  The step 16 → 17 now says where the sentence about the chat-connector goes in the `Tiers:` paragraph: directly after the sentence about hitl, and at the other place only when that sentence is absent.

## 22.10.40

- At a fresh start, `dispatch.sh` adds the 5 API stall watchdog values of the store key `pilot.watchdog` to the `--settings` of each session that the key names, and records a start mark of the job with `sofa-state pilot mark` (PLAN-STORY-1154). With no key, or the value `off`, each start works as before. A bad key or a failed mark gives 1 warning and does not stop the start.

## 22.10.39

- The hook of a story station permits a builder or a judge a command that only names `dispatch.sh`, for example as an argument of an edit script or in the text of a page. It reads the command with a closed grammar, and each command outside the grammar that it refused before stays refused (PLAN-STORY-1240).

## 22.10.38

- In a story station, a read-only helper such as `knowledge:reader-s` can run `kq.py page`, the page fetch of `/knowledge:ask` and `/knowledge:ponder`. The hook refused the command before, and the answer was then partial (PLAN-BUG-44).

## 22.10.37

- The new skill `/sofa:sort-sessions` puts the sessions of the `claude agents` view in a fixed order: by colour, then by role, then by name. The script `sofa-sort-sessions` does the sort with no model, and `--dry-run` shows the order and writes nothing. `dispatch.sh` also runs the script after each fresh start of a station, so a new station gets its place at once. A failed sort gives 1 warning and does not stop the start. The script sorts each background session of the machine, and it replaces an order that you made with `Shift+↑` and `Shift+↓`.

## 22.10.36

- A check of a story that needs a live Claude Code session or a tool of an MCP server (a live run) now gets done before the merge. The hook of a story station refuses such a check to each judge, so the spec names it in `## Live runs`, and the orchestrator gives it to a verifier session outside the station while the judges work. The merge of that story now waits for the `APPROVE` of this verifier (`Role: live-verifier`). A story with no live run merges as before (PLAN-STORY-1306).

## 22.10.35

- A check of a spec criterion that only a person can do (a person check) no longer holds the review or the merge of a story. The spec names the check in `## Person checks`, the verifier writes it in its verdict and in the `product` line as `not verified yet`, and after the merge chores asks the person for the result. A failed check gives a Bug record and a fix story, and the merged story stays `done`. A check stays before the merge when a person made it a condition of the merge, when its failure does harm that a revert does not undo, or when this is not clear (PLAN-STORY-1305).

## 22.10.34

- A failed or slow `ps` no longer frees the merge lease of a live merger, so 2 mergers cannot work at the same time. Sofa now takes the merge lease of another process only when that process is proven gone or the merge lease expired. New stops when `ps` gives no answer: `sofa-state lease take` and `sofa-state attempt open` exit 3, and `sofa-lifecycle` exits 5, each with a text that names the unknown process. To go on, repair `ps`, or wait for the end of the merge lease. The hook `merge-gate-guard` keeps its guard on the merger in this case, and shows a message in each session that it cannot link to the merge lease. After the update, start the merger and `sofa-board serve` again.

## 22.10.33

- The session of a story station now stops at `REVIEW`. While the PR waits for the merge, the new script `sofa-claim-renew` renews the Plan claim with no model, so a long wait costs no tokens. The end steps of the story move from the station to the orchestrator: after the merge it releases the claim, closes the work order, and removes the worktree and the local branch. A refused merge starts a fresh station only when the branch or the verdicts need work.

## 22.10.32

- A story station starts with a smaller context. Its start prompt has a station brief: the values, the rules and the message format of `docs/adlc.md`, with a long rule only as its title and its file. The station does not read the full file, and each role gets the title of each rule. The prompt of a builder role has only the builder rules of the role prompt, and the prompt of a judge has only the judge rules. The memory of Claude Code is off in a story station, and `sofa-plan` gives it shorter JSON answers.
  
  The new optional row `Story station plugins off` of section 1 names plugins that a story station starts without. No row means that each plugin stays on.
  
  2 new stops of a start. (1) The row names `sofa`, a plugin that a story role uses, or a name that is not `<plugin>@<marketplace>`: change the row as the error says. (2) `.sofa` or `.sofa/briefs` of the main folder is a link or a file, or a file of the station brief has another text: remove the path that the error names, and start again.

## 22.10.31

- Each role makes its loop job with a prompt that names its own run, so a loop tick does no work outside the role. A role that finds an old loop job with no such prompt makes the right job and deletes the old one. The prompt of support keeps its limit on public issue text (PLAN-STORY-1328).

## 22.10.30

- Fix: a session with another locale or another time zone no longer takes the merge lease from a merger that still runs. Before, the start time of a process was the text of `ps`, which changes with the locale and the time zone of the caller, so a caller could read a live process as gone. The start time has 1 form now, for example `2026-12-21T17:16:37Z`. The same fix applies to the gates, the attempts, the lock of `sofa-lifecycle`, the hook `merge-gate-guard`, and the running gate of the Board. A lease, an attempt or a gate that an older version wrote stays with its live process.
- After the update, start the merger session and a running `sofa-board serve` fresh before the next merge. Code from before the update reads the new form as a gone process: the old hook of a running merger then does not guard the check helpers, and an old Board shows no gate.

## 22.10.29

- The status check finds a live timer role that did not run in its period plus 60 minutes, sends it 1 `TASK`, and tells the troubleshooter when the role still does not run. Each timer role checks its job list after a `timer run`, and makes its loop job again only when the job is not there (PLAN-STORY-1319).

## 22.10.28

- Fix: the scripts read the state store with the `python3` of macOS (`/usr/bin/python3`), also after each writer closed the store. Before, a read failed with "unable to open database file", or it gave a wrong answer with no error. The new function `open_read` of `scripts/sofa_store.py` opens the store for each read of the scripts.
- Fix: 3 reads no longer hide the error of a store that cannot be read. The item `factory-machine` of `/sofa:readiness` says "the state store cannot be read", and not "not set up"; it blocks the start as before. The GitHub publication says the same, and not "not configured". `sofa-board data` and `sofa-board serve` write "the merge gate cannot be read" to stderr and go on.

## 22.10.27

- A judge of a story station posts its `VERDICT` comment with the new script `sofa-post-verdict`. The script checks the first 3 lines and the size of the text, and it reads the repository from the remote `origin`. So a wrong repository name or a wrong form no longer loses a verdict.
- The role prompt of a judge names the repository as `{owner}/{repo}`, and the judge writes its verdict in a new folder with a random name.
- New stop: the hook of a story station refuses each `gh api` write of a comment for a judge. A builder, a helper and the station cannot run `sofa-post-verdict`.
- New stop: when `SOFA_STORY_STATION_RULES` names your own rules file, the hook refuses each call of a rule set that has the key `comment_post`. Remove that key, and copy the `sofa-post-verdict` entry of `program_allow` from `references/story-station-rules.json` into the set of each judge. Without this entry, a judge cannot post its verdict.

## 22.10.26

- Each sofa script starts on Python 3.9, the `python3` of macOS. `sofa-floor` and `sofa-leftovers` stopped with an error at their start, and the first heartbeat of `chat-adapter-example` came too late for `sofa-chat adapter start`. When your own chat adapter script is a copy of `chat-adapter-example`, start it with `beat_at = None` too. The README names the minimum version: Python 3.9 or later, and Python 3.10 or later for `slack-listen run`.

## 22.10.25

- The merger recovers a merge that a restart or an API error interrupted. At each start, resume and wake, it reads the PR on GitHub with the new script `sofa-merge-recover`. It records a merge that is complete, runs all gates again and merges an open PR at its approved head, and sends 1 card when the state is unclear.
- The merger writes the merge mark on its work order before each merge command, and it writes each hold of a person on the row. A hold stays in force after a restart, until a new `TASK` names its end.
- New stop: an interrupted PR that changes `.github/workflows/` does not merge without the recorded permission of a person, when the repository asks for that permission. Give the decision ID in the `TASK` or the `RESUME`.
- The orchestrator resumes a stopped merger, sends no card for the stop, and holds no other approved PR.

## 22.10.24

- The Board shows the running merge gates again: 1 line for each pull request, with the name and the start time of each gate. It reads them, read only, from the gate results and the merge lease that the merger already saves in the state store. The line no longer shows the station of the merge lease, the tree or the number of files done.
- The role files of the implementer and the tester get rules for the code change: list the open points of the spec before the first edit, write only the code that the spec needs, change only the lines that the spec needs, and write the test first. The implementer of a story station uses no relay, so these rules did not reach it before.

## 22.10.23

- The orchestrator role gives the safe steps for a worktree that a stopped story station left locked: prove that the process ended, unlock, then a plain remove, never `--force`. Before a remove, it also reads the ignored files, because the remove deletes them with no warning.
- The status check of the orchestrator finds open rows that wait for a PR that is already merged or closed, also a row that names only the story. It does the next step, or sends the holder 1 `TASK`.

## 22.10.22

- `/sofa:readiness`: the item `folder-routers` no longer reports a folder in the Proofs folder that `docs/adlc.md` section 1 names (D-12657, 2026-12-17). With no `Proofs folder` row, or with a value that is not a folder of the repository, the item reports each code folder as before. The item `router-length` still reads the routers that exist in the Proofs folder. The designer and the reviewer follow the same exception. The template line "A new folder in a PR" of section 4 names it, and a migration step changes that line in an installed `docs/adlc.md`.

## 22.10.21

- `sofa-people add` can update a person page or the hub page when an entry of its `sources` starts with a key other than `resource` (D-12710). Before, it exited 1 with `None is not of type 'string'`, and left a raw file, its Source page and each person page that it wrote before the stop, with no change in the state store, or it removed the keys `id`, `title` and `last_modified` of an entry. No page has lost a resource in the runs that stopped. `sofa-people sync` wrote an empty text for such an entry into the state store: after the update, run `sofa-people sync` 1 time in a folder that has the current person pages (D-12713). If a run of `add` stopped with that error, keep the files and run `add` again with the same batch. This also writes the state store.

## 22.10.20

- `sofa-resume-probe` no longer stops a session that is only named in an error text of `claude`. It reads a job id only when `claude` exits 0, and only at the start of a line. A probe session that a failed start or a failed resume leaves is stopped through its row in `claude agents`. A failed resume whose output names another job now gives `hold: not met`, saves no result, and clears an older `hold: met`. An output with a terminal code (for example a colour) does the same. Before, some of these outputs gave `hold: met`. Exception: the probe does not stop a session that a failed resume leaves with another name and another session id. When that session has a pid, the result is `hold: not met`. Each other run that gives `hold: not met` and saves no result also clears an older `hold: met`, so `sofa-automode apply` does not go on from it. This includes a copy or a failed stop whose save fails or does not end; before, a save that did not end stopped the probe with a traceback. A job id at the end of stdout no longer joins the first word of stderr.

## 22.10.19

- Setup step 5.11 now writes 3 entries into `permissions.allow` of `.claude/settings.local.json`: `EnterWorktree`, `ExitWorktree` and `Bash(git worktree list:*)`. It adds each missing entry in 1 write. A repository with only `EnterWorktree` now shows the readiness item `enterworktree-allow` as `missing` until the person runs `/sofa:setup enterworktree-allow` again. In the tested forms no entry removes a question of Claude Code.
  
  The hook `enterworktree-guard` now refuses `EnterWorktree` when the folder of the session is gone, also with the path of a good worktree, so no person gets a question before the call fails. A station then calls `ExitWorktree` with `keep` 1 time and `EnterWorktree` again with the same input (station Rule 3), and sends `BLOCKED · team` when that fails.
  
  New stop: in a sofa station, `enterworktree-guard` refuses `ExitWorktree` with `remove` or with no `keep`. A station removes a worktree with `git worktree remove` in the wrapup skill. In a session that is not a station, the `ExitWorktree` entry permits `remove`. `CC_PLUGINS_SOFA_ENTERWORKTREE_GUARD_ENABLED=0` turns off both refusals.

## 22.10.18

- A spec now lives only until its implementation. The implementer's code PR learns the spec into the system design (`system-design:learn`), changes each reference to the spec path, and deletes the spec file. When another story of the spec is still open, the PR keeps the file, and the PR of the last open story deletes it. The specifier no longer gets the `TASK` `remove the specs of <feature>`. The reviewer and the verifier read the spec on `origin/main`. The new template step `spec-learn-then-remove` changes the feature flow and the owner table of `docs/adlc.md`.

## 22.10.17

- `sofa-leftovers` gives no wrong `remove` in unusual states: a changed file with a carriage return in its name, a ref of a worktree that git cannot read, a submodule with a git folder, a git folder in an ignored path or in a folder that `git status` does not list, and a path or a transcript folder in another letter case on a disk that ignores the letter case. A commit time that is empty or not a number now gives `cannot check: last change` for that item only, and no longer stops the full report. New stop: a worktree with a submodule that has a git folder, or with a git folder in an ignored path or in a folder that `git status` does not list, now gives `keep` with `cannot check` and exit 5 on each run. A git folder is a `.git` folder, file or link, or a bare repository that holds git objects, also one with no `HEAD`. A folder `objects` with other files, for example `objects/db/schema.sql`, does not stop `remove`, but a tracked copy of a real git object store gives `keep` and exit 5 on each run. To clear it, check the commits in that git folder, then remove the worktree yourself.

## 22.10.16

- The story-station hook reads quoted text and heredoc bodies as text (PLAN-STORY-1238, PLAN-BUG-04). These commands now pass: a quoted `|`, `\|`, `;`, `(` or `)` of a text program, for example `grep -n 'a\|b' <file>` or `gh api <path> --jq '.[] | {id, body}'`; a heredoc body to a file or to a text program, also when a line names a program; a `#` in quotes before a continued line; `bash -n`, `sh -n` and `uvx --from shellcheck-py shellcheck` with `dispatch.sh`; `git --version`, `git ls-tree`, `git merge-tree`, `command -v` and the `--help` of `sofa-plan` for the judges; a relative path of a judge after a first `cd <scratch folder> &&`, when each later part starts with a text program (for example `grep`, `ls` or `sed`) or a program that the judge can run in a scratch folder; and the reads of a helper joined with `|`, `;`, `&&`, `||` or a newline. New stops, and what to write in their place:
  
  - A `sed` script with the command or the flag `e` (judges and builders): run the command in its own call.
  - A `w` or `W` of a `sed` script to a file that is not below a scratch place (judges): name a file in a scratch folder.
  - A `sed` script that the hook cannot read, for example an unknown option, `-e` with no value, an open delimiter or no script (judges and builders): write it as 1 quoted word with plain commands.
  - A path word of a judge whose braces or dots can give `..`, or that has an open quote: write the plain path.
  - An output redirection of a judge to a target word with a quoted space, for example `echo a > /tmp/d/'b c'`: name a file with no space.
  - A `sed -i` backup suffix of a judge that is not a plain literal, for example `-i'./../x'`, `--in-place=./../x` or `-i ".$X"`: write a plain suffix such as `.bak`, or no suffix.

## 22.10.15

- `sofa-chat post --thread <id>` now also removes the hourglass mark itself, after the post succeeds, from each message of a person in that thread. The `unreact` step of a role stays valid, but a role that skips it leaves no mark: the hitl role left the mark on each answered message when its card steps did not hold that step. `sofa-chat` also removes an hourglass that is 24 hours old, for an event that ended with no post.
- New: message 1 of each card that waits for a person has the waiting mark `red_circle`, so a person who scrolls the channel sees each card that still needs an answer. `sofa-chat` adds it for each key `hitl.thread.<id of message 1>` whose ask is open, and removes it after `sofa-state ask close`. No role runs a command for it.
- `sofa-chat` keeps these marks after each `post`, `react` and `unreact` that succeeds, and after a `read` at most 1 time each 60 seconds. Its ledger is the new file `.sofa/chat/<adapter>/marks.json` (IDs and times only). A mark that fails prints 1 line on stderr, and changes no JSON line and no exit code.

## 22.10.14

- New command `scripts/sofa-leftovers --repo <main folder>`: a read-only report of the remote branches, the worktrees and the stopped sessions that the team left behind. Each one gets 1 class (`remove`, `pick up` or `keep`) and 1 reason. The command removes nothing. It needs the Plan version with `list --no-lock`: with an older Plan, no item is `remove`, and the report names the update (PLAN-STORY-1260).

## 22.10.13

- The live artifact of the Board (`/sofa:board live artifact`) gets a small data file, so that a session can read it whole before it publishes it (PLAN-STORY-794).
  
  - `sofa-board live-data` writes short lists and exact counts: the open stories, the features with open work, the default forecast choice, and the last 60 days. Each cut list says how many items it does not show, also with a filter or a search on. `/sofa:board live server` keeps the full Board.
  - New stop: `sofa-board live-data` writes no file and exits 4 when the data is over 40,000 bytes. Before, it wrote a file of each size. When you see this exit, use `/sofa:board live server` for the full Board, and report the sizes in the error line, because the plugin decides what the small file leaves out.
  - `sofa-board live-shell` writes a page with no time stamp, and `state.json` and `board.live.versions` get the key `page`. A refresh publishes `index.html` only when the page changed.
  - The role `board-writer` writes its files in `.sofa/board-live` of the main folder, and reads each file before it publishes it.

## 22.10.12

- `/sofa:setup enterworktree-allow` (step 5.11) asks the person and, after a yes, adds `EnterWorktree` to `permissions.allow` of `.claude/settings.local.json` in the main folder. It keeps each other setting, and it makes no copy of the file, because the file can hold secrets. When git does not ignore the file, it first adds the file to `.git/info/exclude`.
- The entry removes no question. A test showed that Claude Code asks "Enter the worktree at ...?" in the same cases with the entry and without it.
- `/sofa:readiness` has the new item `enterworktree-allow`. It reports a missing entry, and it never blocks the start. A repository with no entry gets 1 more pending task.

## 22.10.11

- When `claude --bg` exits with a code that is not 0, `dispatch.sh` exits 1 with the no-id line, also when the error text has a `backgrounded` word or a `claude attach` line. Before, it printed a word of the error text as the session id and exited 0, or on `--resume` it ran `claude stop` on that word and exited 3. A `backgrounded` word counts only at the start of a line. When a start now exits 1, run the `claude --bg` command in your own terminal to see the error of claude, then start the session again.

## 22.10.10

- A judge of a story station cannot run `git init --bare`, or a fetch with `git -C` or `git --git-dir`, on a quoted path that ends with a space, `;` or a newline. The hook checked a shorter path than the path that git uses, so git could change another repository through a link. A judge also cannot hide the subcommand of git in a quoted `-C` value, in a continued line, or in an open `${...}`. The same is true for a quote character inside the other type of quotes, and for a carriage return in the path of `git init --bare`.
- The hook reads a new command that it read before as text of another command, for each caller of a story station: the command on the line after `\\\\` or a backslash and a carriage return, and the command after an assignment whose value has a space or an operator (`A='b c' <command>`).
- New stop: the hook refuses a git command of a judge when a word before the subcommand has a quote with a space or with another quote character, a backslash, an empty quote, a `{`, `<` or `>`, or a `${` or `$[` that does not close in the word. It also refuses a continued line that joins the subcommand to the next word. The judge writes the path with no space and no quotes, and puts the command on 1 line. `"$D"` and `${D}` stay allowed.
- New stop: the hook refuses a Bash command of each caller when a comment line ends with a backslash and another line comes after it. Remove the backslash, or put the text into a file with the Write tool.

## 22.10.9

- `/sofa:review` now shows each table and each step in full. It ends the turn with a numbered list of choices, and you type the number or the words of your choice. Before, a question card came after the text, and the screen showed only a short summary line of the text. The skill no longer uses `AskUserQuestion`. It reads all data, also the message headers, in the first turn and runs no command later. A feature walk ends with 1 `/sofa:review <story>` line for each story: type it to walk that story. Type `/sofa:review <id>` again to get new data.

## 22.10.8

- The dispatch gate: an `open`, `probing` or `held` hold of named keys no longer covers a stall record with no profile or with an `unknown` value, so a later group of such records from `N` stations opens a `factory` hold. A `closed` or `released` hold still covers each record in its scope up to its end.
  This applies only to a team that has the gate on (`dispatch.gate`), and no team has it on today. To keep the smaller scope of named keys, set the account label (`dispatch.account`) and the host, so no profile has an `unknown` value.

## 22.10.7

- The station skill is smaller: 6,063 words, from 8,389. Each role session loads this skill at start and again after each compaction, so each load is about 2,300 words less.
- Text that a session needs in only 1 situation is now in files of `references/station/`. Each rule of the skill names its file and the moment to read it, and a rule with a command keeps the command: `enter-worktree.md` (the 7 steps of the check before `EnterWorktree`; Rule 3 keeps `sofa-worktree add`), `scratch-worktrees.md` (Rule 3b keeps `sofa-worktree scratch`), `graphql-refusal.md` (the steps after a GraphQL refusal, Rule 3c), `proofs.md` (the Proofs block and the decision rows, Rule 7) and `merge-main.md` (the steps that merge `main`, Rule 8). The 5 rules of a station with the gate on are in `references/effects.md` (Rule 6b). A station now runs `sofa-state attempt show` also after each compaction, because the rules of the gate are no more in the skill text that comes back.
- Rule 8 of the skill names the new command `sofa-worktree take-main`. With no `TASK` to merge `main`, the results `up to date` and `no conflict` end the check, and the session reads no file. The result `conflict` ends the check the same way on a branch with an open PR that is in none of the 3 cases of Rule 8 for such a branch. In each other case, also when the command fails or is not in the skill folder, the session reads `merge-main.md`, which holds the steps with the command and the 6 steps by hand. The first paragraph of Rule 8 now names 3 conditions for a merge: a conflict with `main`, a branch with no commit of its own, and a `TASK`. The second condition was a step of the old rule.
- The rule for the left-over rows of chores, hitl, requests, monitoring and the orchestrator is now in the role file of each of these roles, as 1 line that names its moment, step 3 of the station skill. The map of the Plan states to the states of a roadmap row is now only in `references/planning.md` and the plan-auditor role file, and the plan-auditor role file gives the moment of `--reopen` on a roadmap row.
- 5 texts are gone from the plugin, because a command prints the same text or no session acts on it: the 2 causes for which `session upsert` refuses an id (the command prints each cause, and step 3 sends its error line), 2 notes on the `Shared skills of your role:` line (the script that writes it, and that a prompt with no such line changes nothing), and an issue number. 3 sentences on the route key of a chat post are gone from Rule 4, because the role files of hitl, requests, the chat-connector and chores hold them word for word.
- New command: `sofa-worktree take-main [--worktree <path>] [--merge]`. It does the git steps of station Rule 8 that need no decision in 1 call: the fetch of `main`, the compare with the branch, the check for a conflict, and the read of the files that are not committed. With `--merge` it also merges `origin/main` and reads if the branch is on `origin`. The last line of its output is the result: `up to date`, `no commit of your own`, `no conflict`, `conflict`, `merged`, `merge conflict`, `merge open` or `skipped: <cause>`. It runs no `git commit` and no `git push`, and it stops no merge: the session keeps each decision. The 1 commit that it can make is the merge commit of a merge with no conflict, which `git merge` makes. When the fetch exits 1, the command runs it 1 more time before it stops, because git gives that code to the fetch that loses when 2 sessions of 1 clone fetch `main` at the same moment. Each other failed fetch stops the command at once. The 6 steps by hand now have the same second fetch.
- The hook of a story station (ADR-0039) now names the 2 subcommands that the station can run: `sofa-worktree add` and `sofa-worktree scratch`. It refuses each other form of `sofa-worktree` for the station, also `sofa-worktree take-main` and `sofa-worktree --help`, because a merge writes files and the station writes nothing. This is the 1 new stop of this change. A station that follows its role file runs only these 2 subcommands, so the user changes nothing. The station could not run `git merge` before, so its boundary stays where it was. A builder of the story can run `take-main`, as it can run `git merge`.
- 16 more eval cases of the station skill (`skills/station/evals/`) put a session in the situation of each rule whose text moved or got shorter, and compare the 2 versions. `tests/station_evals.py` now measures each reference file, records the files that a session read before its answer, and runs 1 version with `--side`.

## 22.10.6

- The hook of a story station refuses fewer valid commands, and a story station keeps its Plan claim.
  
  - For a judge, a `>` in quotes is text, so `uv run --python '>=3.11' ...` and `awk 'NR>30{print}' f` run. When a shell can run the quoted text, the hook still reads the `>` as a write.
  - A judge can make a new bare repository below `/tmp` with `git init --bare <path>`, and fetch into it with a refspec.
  - The story station has the tools `CronList`, `CronCreate` and `CronDelete`.
  - A station claims with `--claim-token-file <main folder>/.sofa/claims/<item ID>.token`. A story station renews the lease with a Cron task, and its start makes the folder `.sofa/claims`.

## 22.10.5

- `/sofa:setup` now shows the same banner as `/sofa:start`: the name SOFA as a drawing and the version of the plugin in a terminal, and 1 plain line with the version in each other client. Its first words are "Setting up the software factory". The switch `CC_PLUGINS_SOFA_START_BANNER_ENABLED=0` turns off the banner of both commands.

## 22.10.4

- `/sofa:start` files the pending setup tasks as 1 request to the team (PLAN-STORY-1100).
  
  - After the orchestrator is ready, the start sends the list to the requests session, and the final report names each task and says that requests replies in the same session.
  - The requests session sends each repository change to the team and each user step to chores. It asks no question about the list, and it drops a task that the team works on already.
  - When the request cannot go, the report shows the full text and the `/sofa:request` line that sends it later.

## 22.10.3

- With Plan, the roles write the Bug and SecurityFinding records of Plan (D-12445). The reviewer and the verifier write 1 Bug with `found_in: pr` for each bug of the code at a `VERDICT: CHANGES`. Security writes 1 SecurityFinding for each finding at its verdict, with no detail in the record. Monitoring, and each other role that finds a bug in code on `main`, writes 1 Bug with `found_in: main`. The role that fixes a record sets `closed_at` and `closed_by` (the PR of the fix) in the same step as its `DONE`. Station Rule 6 no longer says that Plan has no bug type. The template gets rule 12 of section 2, with the migration step `plan-bug-records`. Each write needs the Plan version with the 2 record types. In a story station, the hook now lets the story-reviewer, the story-verifier and story-security run `sofa-plan` for `new bug`, `new security-finding` and `set <record id> closed_at`; each other `sofa-plan` write of a judge stays refused, and story-code-quality gets its own rule set with only the Plan reads.

## 22.10.2

- When `claude --bg` gives no session id, `dispatch.sh` prints 1 line with the exit code and the line count of the claude output, not the output, because the output can name a model of `ANTHROPIC_DEFAULT_<FAMILY>_MODEL`. Run the start in a terminal to see the output.

## 22.10.1

- Story station: corrections from the first live run on a real story.
  
  - New stop: `sofa-state decision check` (the merge gate of the merger) now fails a line of `## Autonomous decisions` whose decision names a risky subject (the list of `sofa-state decision risky`) and has no `· judge <D-id>` and no `· cite only: <reason>` (station Rule 7). It applies only to a decision that is logged after the first run of the new check on the store of the team (the key `decision.risky.since`), so a PR that is open at the update merges. To pass, send `BLOCKED · decision` and write the mark on the line.
  - The station hook lets the station session run a plain `grep`, because that session has no `Grep` tool. It lets a judge run `git stash list` and a plain `git apply --check`. Each form of these commands that can write stays refused.
  - The start prompt of a story station starts with 1 line that gives the path of its role file and tells the station to read it before its first Bash call.
  - The role prompt of a role subagent tells it to read its shared skills before the first step of its work, to report with 1 `SubagentHandback` call, and how a judge reads the base of a PR.
  - The orchestrator gives a story station the number of its story as its number: `<prefix>-story-station-1206` for `PLAN-STORY-1206`.
  - The colour of a story station is `green` (it was `purple`). A repository can set another colour in `docs/adlc/colours.md`.
  - The `start` row of a judge holds the head, and `sofa-state story show` prints the row id of its `next` text and says when a later row exists.

## 22.10.0

- The quality card of the floor gives the escape rate and the security findings (PLAN-STORY-719, ADR-0059). The snapshot counts the `Bug` and `SecurityFinding` records of the Plan store: for each period and the period before, the Bug records found and those with `found_in: main` (`25% (1 of 4)`), and the SecurityFinding records closed of found (`3 of 4`), each with a level. A period that starts before the first record of its type shows `Not measured`, and a Product factory shows `Not measured` as before. The snapshot keeps only numbers, never a record id or a text. The fix rate keeps its source, the bug work orders of the team store.

## 22.9.43

- board-writer: the Limits line and step 5 now give 1 rule. When the owner shared the Board artifact (`read` is `users`, `org` or `public`), board-writer publishes the refresh with `shared_live` and does not hold it. It still never changes who can see the artifact.
  When `read` is `public`, step 5 also gives `artifact_title`, which step 4 keeps from `get_artifact`, because `publish_files` needs it for a public artifact.

## 22.9.42

- `/sofa:start` now shows a banner before the start: the name SOFA as a drawing and the version of the plugin in a terminal, and 1 plain line with the version in each other client. A new `UserPromptExpansion` hook (`hooks/start-banner.py`) prints it and changes nothing else. Set `CC_PLUGINS_SOFA_START_BANNER_ENABLED=0` to turn it off.

## 22.9.41

- The `wrapup` factory skill moves to `ai-advanced-futures/cc-plugins` at `7f5295d0d450ec375d0b9d2bdfc5740665dfc7db` (PLAN-STORY-936, D-12333). Its `allowed-tools` permits the git commands that read from the remote only in the fixed form of its steps. When the refresh of the default branch fails, `wrapup` does not pull, and its report says that the local default branch is not updated. A first `/sofa:setup` installs the new pin. `/sofa:readiness` does not report an older `wrapup` that is already in a repository: to move it, run `DISABLE_TELEMETRY=1 npx --yes skills@1.8.1 add 'ai-advanced-futures/cc-plugins#7f5295d0d450ec375d0b9d2bdfc5740665dfc7db' --skill wrapup -a claude-code -a codex -y` in a worktree of that repository, and merge the result. A machine with a personal copy in `~/.claude/skills/wrapup` keeps the old text until the person moves that copy away (D-10711).

## 22.9.40

- `sofa-lifecycle jobs` also counts a session whose start time is `true`, `false` or `NaN`. Before, it left such a session out with no message.

## 22.9.39

- `sofa-lifecycle jobs` counts a session whose start time is not a number, as it does for a session with no start time. Before, such a start time stopped the command with a traceback.

## 22.9.38

- With the lifecycle executor on, an idle session can keep the evidence `call` (a tool call with no result), and each new request then gives the same hold. The orchestrator role now sends this case to decision-judge, as for a stopped session, and does not repeat the request.

## 22.9.37

- With the lifecycle executor on (`kv lifecycle.executor`), the check for child work now knows 2 more processes of Claude Code, and it sees 1 more sign.
  
  - A monitor of the plugin holds no request, also when Claude Code runs it in a shell. The process `caffeinate -i -t 300`, which Claude Code starts while it works, holds no request either.
  - A tool call with no result in the transcript now gives `held child-unknown` with the evidence `call`, because the command can still run. What to do: for a busy session, make a new request when it is idle. In a stopped session no result comes, so the orchestrator sends the question to decision-judge, and a person decides if the station starts by hand.
  - The orchestrator role now sends 4 questions for a person to decision-judge, not straight to the person.

## 22.9.36

- When the `Team prefix` row of `docs/adlc.md` has no valid prefix, the hold message of `sofa-automode apply` and `sofa-automode migrate` says so and gives the permitted form. Before, a prefix of 33 to 51 characters got a probe command. With no `docs/adlc.md`, the message names the missing file.

## 22.9.35

- Correction of 22.9.30: with the lifecycle executor on (`kv lifecycle.executor`), a wait does not end each `held child-unknown`. Some child processes do not end while the session lives, for example an MCP server. Until a later version of sofa knows these processes, almost each live session gives `child-unknown`. Keep the executor off until then. The orchestrator role now says to ask the person when only such processes hold the request, and not to repeat it.

## 22.9.34

- With the lifecycle executor on, `sofa-lifecycle jobs --station <name>` lists each session that an unclear restart can have started, and says who owns it. The orchestrator makes a new request only when each session has an owner or ended.

## 22.9.33

- PLAN-STORY-1189: the texts about a board publication of Plan name no `SYNC` and no check of a preview.
  
  - `references/publication.md`, `references/planning.md`, the planner role, the setup reference and the template now say that the publisher process of the tracker publishes each Plan change. The approval of the preview at setup stays. The `SYNC` of the legacy Product backend does not change.
  - The template gets a new version. The next `/sofa:start` shows its migration of `docs/adlc.md` and waits for the merge of that pull request, as for each template version. To pass: approve the migration and merge its pull request.

## 22.9.32

- `sofa-people add`, `sofa-people sync`, `sofa-people list` (while the state store does not hold the team) and the login check of the state store stop when the path of the knowledge brain in `.claude/knowledge.json` is absolute, holds `..`, or is not a text. The first `sofa-state people upsert` stops too. `/sofa:readiness` shows such a path of each graph as `wrong`, and does not block the start. Set the path to a folder of the repository. `sofa-people` takes the login of a managed GitHub user (`name_code`). Readiness prints no text of `gh auth status` that is not a GitHub login, and it reads all person pages with 2 git calls.

## 22.9.31

- The migration to sofa template version 42 now says what to do when your team keeps its own route for a card. It leaves the old route lines as they are, names them in the migration pull request, and writes a row in section 9 that is true for your team. Each migration now writes the date of today in a new row of section 9, not `<date>` (PLAN-STORY-1185). If your `docs/adlc.md` already has version 42, there is nothing to run. If its row for version 42 is not correct, correct that row by hand.

## 22.9.30

- With the lifecycle executor on (`kv lifecycle.executor`), a rescue, a restart and a fallback of a station that has child work now stop before each action with exit 4.
  
  - `held child-work`: the station has a running subagent, a background command or a monitor of its own, or its last checkpoint names child work.
  - `held child-unknown`: the executor cannot prove that there is no child work, for example after a Workflow run, with a child process that it does not know, or when it cannot read the transcript or the processes.
  - The 3 monitors of the plugin are not child work. A wait script of your repository gives `child-unknown`.
  - What to do: wait until the child work ended, then make a new request. Such a hold takes no probe place of the dispatch gate and writes no stall record.
  
  Rule 6c of the station skill now names `sofa-lifecycle request`: a role that is not the orchestrator asks the orchestrator for the lifecycle operation.

## 22.9.29

- The template rule "Cards go through decision-judge" and the orchestrator role now give 1 route for a card: decision-judge writes it, and the orchestrator forwards it unchanged to hitl in the same turn. The old text said that the orchestrator never sends a card to hitl, so a card could stop there and reach no person (PLAN-STORY-1185). `docs/adlc.md` gets a new template version, so `/sofa:start` asks you to approve its migration and waits for the merge of that pull request. Approve it. The migration finds the rule by its text, so a repository can have the rule at another number. When your rule names a decision of your team for another route, the migration keeps it.

## 22.9.28

- With the dispatch gate on, stations that stall together now open a hold of the full factory when the route, the host or the account of 1 of them is `unknown`. Before, the gate dropped the unknown value, so the hold could be too small, and a station on another route could start. To get a smaller hold, set the store key `dispatch.account` or `dispatch.account.<station>`, and set `ANTHROPIC_BASE_URL` for a launch on `bedrock`, `vertex` or `foundry`.

## 22.9.27

- Three skills load less text. No step has a change of its text, and the user changes nothing.
  
  - `sofa:station`: about 8,100 words at the start of each session, where it had about 10,300. The steps of the 3 subsections of Rule 8 ("After the merger updates your branch", "A prep `TASK`" and "A prep drop `TASK`") are now in the new file `references/station/pr-author.md`. Rule 8 keeps each heading with a short text that says when the section applies and tells the author of the PR to read its section of the file in full before the first command. A citation of "station Rule 8" with a heading name still finds its section. The folder `skills/station/evals/` holds the test cases that compare the skill before and after this change.
  - `/sofa:setup`: the skill file holds the default run, about 4,000 words, where it had about 10,300. The text of each optional step is now in 1 file of `references/setup/`: step 2.5 (the factory skills), step 4.5 (the auto mode rules), step 5a (Slack), step 5b (Teams), step 5c (a generic chat adapter), step 5.5 (the GitHub App), steps 5.6 and 5.6.1 (the publication), step 5.7 (the floor configuration), step 5.8 (the Board configuration), step 5.9 (the Definition of Done) and step 5.10 (messages from the other sessions). Each step keeps its heading and its number in the skill file, with the condition of the step and the name of its file, so a fix such as `/sofa:setup (step 5.8)` works as before. A run reads the file of a step only when it does that step. The skill file now also says what `<skill folder>` is.
  - `sofa:readiness`: the list of the items (about 1,230 words) is now in the new file `references/readiness-items.md`. The skill file keeps the heading "The items" and names the file and the cases in which a run reads it: the user asks what an item means, or the script prints an item with no detail or no fix. A normal run reads only the output of `scripts/readiness.py`. The skill now has a `Read` grant for that 1 file, so a run with strict permissions can open it.

## 22.9.26

- With the lifecycle executor on, a restart reads the live sessions after each launch that failed and after the second launch. When a launch can have started a session under another name, the station is held as `launch-unknown`, with the job IDs. The orchestrator role says how to find that session before a new start.

## 22.9.25

- Each part of sofa accepts the same team prefixes: 1 to 32 characters of `a-z`, `0-9`, `.`, `_` and `-`, with a small letter or a digit first. `sofa-resume-probe` now accepts a name with `.` and `_`, `dispatch.sh` starts a session whose store name has a `.`, and the prefix question of `/sofa:setup` gives the form.
- New stop: `dispatch.sh` now refuses a team prefix that has a capital letter or another character outside this form, or more than 32 characters. It exits 2 and starts no session. If your prefix is refused, stop the team with `/sofa:stop` first, then correct the `Team prefix` row of `docs/adlc.md`. After the change of the row, `/sofa:stop` does not find the sessions with the old prefix.

## 22.9.24

- The hold message of `sofa-automode apply` and `sofa-automode migrate` gives the `sofa-resume-probe` command alone on the last line, with the full path of the program and with quotation marks where a word needs them. You can paste it in a shell. When `docs/adlc.md` gives no team prefix that the probe accepts, the message says so and gives no command.

## 22.9.23

- With the dispatch gate on, the check of a restart compares the route, the host and the account of the next start. The check of a rescue and the check before a new work order compare the last launch record and the next start, and a hold on 1 of the 2 pauses them. `dispatch.sh` tries 1 more time to write a launch record that fails. When the second try also fails, a warning names the station, and the start goes on.

## 22.9.22

- The local live page of the floor (`/sofa:floor live server`) answers only its own address, and takes an action only from a page that the running server made.
  
  - An address with another name or another port gets the answer 403. Open the address that the command prints, or the same address with `localhost`. An SSH tunnel must use the same port at its 2 ends.
  - A script that sends an action must first read the page, and send the value of its field `token` with the action. An action with no token, or with the token of an earlier server, gets the answer 403 and is not sent.
  - After a new start of the server, an action of an old page says that it was not sent, and gives a link that opens the floor.
  - An action with a body that is too long, that has no correct length, or that does not arrive in 5 seconds is refused.

## 22.9.21

- With the lifecycle executor on, a restart reads the live sessions again after the Count check and does not stop a station that became busy. With the dispatch gate on, a start that is refused writes no launch record. A launch record that cannot be written now gives a warning, and the start goes on.

## 22.9.20

- The refusal of `sofa-automode migrate` gives its command alone on the last line, with the full path of `sofa-state` and with quotation marks where the path needs them. You can paste it in a shell, also when the main folder has a space in its path.

## 22.9.19

- `dispatch.sh` gives each session that is not the orchestrator 2 more deny rules: `Bash(sofa-lifecycle request*)` and `Bash(*/sofa-lifecycle request*)`. A live session gets them at its next fresh start.
- New stop: `sofa-lifecycle` refuses an argument before `request` with exit 2, and it writes nothing. A run of `sofa-lifecycle --db <path> request ...` worked before. Put `--db` after `request`: `sofa-lifecycle request --db <path> ...`. The other commands keep `--db` before their name.
- A run of the file `sofa_lifecycle.py` by Python does no operation and exits 2. Run the command `sofa-lifecycle`.
- When `lifecycle.executor` is `on`, a restart stops no busy copy of the station name. The request ends as `held` with the result `busy-copy`. When `dispatch.sh` exits 5 after the stop of the station, the request ends as `held` with the result `stopped-no-launch`, and the executor does no second start. When the executor is off, a fresh start stops the older sessions of the name as before.

## 22.9.18

- `sofa-stall-detect` scans each station, also after 1 bad transcript. A transcript with very deep JSON nesting, or with a `uuid` that is not in the UUID form, gives `<station> unread`, and the scan goes on. It accepts a session ID only in the UUID form, so a session ID with a path opens no file (PLAN-STORY-1157).
- An API error with the name `rate_limit` is a reached usage limit and gets the cause `usage`, not `other`.
- The 600 seconds of an open retry run start at the first retry record of that run. An older error or an older retry run of the same episode does not count. The detector stays off.

## 22.9.17

- `sofa-state` gets the commands `pilot settings` and `pilot mark`, and the table `start_marks` (PLAN-STORY-1154). `pilot mark` records that a background job started with the 5 API stall watchdog values, and the lifecycle executor gets a function that reads this mark. No start of a station calls these commands yet, so each start works as before.

## 22.9.16

- The table `people` of the state store has a new column `teams_id`, the ID of the person in Microsoft Teams (the Entra object ID). `sofa-people list` shows it as its last column, and `list --json` gives the key `teams_id`.
  
  - `sofa-chat person set` writes the column in place of the key `chat.entra.<slug>`. The IDs that a store has already stay valid.
  - Restart a session that started before this version. Until then, it does not find a Teams ID that a session of this version adds, and an ID that it changes itself can have no effect.
  - The ID stays on this machine: it goes on no person page and in no batch file of `sofa-people add`. `sofa-people sync` keeps it, and removes it only with its person.
  - The generic chat adapter keeps its own list of user IDs (`sofa-chat user list`), with no change.

## 22.9.15

- When the lifecycle executor is on, a restart checks the Count of the role before it stops the station. A restart that the Count does not permit leaves the station as it is. Before this change, the executor stopped the station and then could not start it.
- `sofa-lifecycle request` has 4 new results. `refused at-count` (exit 3): the role is at its Count, and the station is not stopped. `held count-unknown` (exit 4): the sessions cannot be counted, and the station is not stopped. `refused no-role` (exit 3): the store row of the station has no role, and the station is not stopped. `held stopped-at-count` (exit 4): the Count filled after the stop, so the station is stopped and the executor does not start it a second time. You change nothing when the executor is off.
- `dispatch.sh --check-restart` tells if the Count of a role permits a start of a name after the stop of its session. It starts and stops no session.

## 22.9.14

The dispatch gate counts a new stall after `sofa-dispatch-gate probe-result --result fail`. Before, when the command failed a probe before its time limit and the station then started again and stalled again, `failed_probes` stayed 1. The gate stays off by default.

## 22.9.13

`sofa-automode migrate --from` exits 2 for a name that is not a known name of this repository, and it changes no file. Before, a wrong name removed the rules of another factory from the user settings. Before you run it after a rename, save the old name in the store key `automode.repo-alias`.

## 22.9.12

The next PR in merge order is prepared while the PR ahead merges (PLAN-STORY-1075, PLAN-STORY-1076, PLAN-STORY-1077, building-blocks-43). The merger names the 1 next PR with the new commands `sofa-state prep name --pr <n> --ahead <m> --ahead-head <commit> --main <commit>` and `prep clear` (only the holder of the live merge lease, exit 3 else); each session reads the record with `prep show [--json]` and `prep check --pr <n> --ahead-head <commit>`. `prep name` and `prep clear` print a line `was <n> <m> <commit>` for the record that they replace (`prep clear` 1 time; it keeps the 3 values for the next `prep name`), and the new read command `prep life --pr <n> --ahead-head <commit> --state <state> --merged <merged> --head <commit>` is the 1 rule that says if a prep is live or dead: the merger and the orchestrator send a drop only for a dead prep. The record is the store key `merge.next`: `kv set merge.next` now exits 2, and `lease release`, a new `lease take` and a `lease renew` after an expiry delete it (they keep its 3 values in the key `merge.last` for the next `was` line; `kv set merge.last` exits 2). The author station of the named PR merges `main` and the head of the PR ahead into its branch (station skill, Rule 8, "A prep `TASK`" and "A prep drop `TASK`"), the review roles read only the range of the prep, whose base the new gate `scripts/merge-gates/prep-range <work folder> <P> <B_p> <A_h> <main commit>` prints after it checks the values of the author, and the merger merges the prepared head with no new review when the new gate `scripts/merge-gates/prepared` prints `SAME` (merger role file, "The next PR in merge order" and "A prepared head"; orchestrator role file, "The prep of the next PR"). The 2 merger sections apply only when the `docs/adlc/roles/merger.md` of the repository names them. 3 new stops of a run that works today: (1) With the section "A prepared head" in use, the new gate `scripts/merge-gates/foreign-merge` stops the merge of each PR whose branch holds a merge of a commit that is not on `main`, for example a merge of the branch of another open PR. To merge such a PR, merge the other PR first with the same content, or revert that merge commit as the next commit of the branch. (2) `dispatch.sh` gives each session that is not the merger 10 new `permissions.deny` rules: `gh pr merge` and `gh pr review` (as the first words, after other words, and with a full path of `gh`), and the REST merge path `pulls/<n>/merge`. Only the merger merges a pull request; a review role posts its `VERDICT` as a comment, as before. The rules also refuse a command that has the words `gh pr merge` or `gh pr review` after a space in its text, for example `git commit -m "... gh pr merge ..."`: write that text in a file (`git commit -F <file>`, `--body-file <file>`, and `gh api ... -F body=@<file>` for a comment by REST). No rule stops `gh --repo <repo> pr merge` or `gh -R <repo> pr merge`: for them, the guards are the classifier and the gates of the merger. A session gets the rules at its next fresh start. (3) Station Rule 8: a station with an open PR merges `main` into its branch only on a prep `TASK`, on a `TASK` of the orchestrator that tells it to merge `main`, or in a fix round with a conflict; a conflict with `main` alone is no longer a reason. `references/auto-mode.md` has the new section "The deny rules of a merge and of an approval" with the rules and their limits.

A long review queue starts a second session of code-quality and of the verifier (PLAN-STORY-1078, PLAN-STORY-1079, conventions-26). New commands `sofa-state review open --pr <n> --role <role> --session <name>`, `review close --pr <n> [--role <role>] [--session <name>]` and `review status [--config <file>] [--json]`: the store keeps each PR that waits for code-quality or for the verifier in the new table `review_waits`, and `review status` prints, for each role, the count, the limit and `start`, `stop` or `keep` for session 2. `review open` exits 3 and writes nothing when another session has the PR, so 2 sessions of a role never review the same PR at 1 time. `review close --session <name>` deletes only a row of that session, so a late `REVIEW` of a stopped session deletes no row of the session that has the PR now. `item close --pr`, `item sweep` and the sweep of `snapshot take` also delete the `review_waits` rows of a PR on `main`. New optional key `health.review_wait_limit` of `.claude/sofa-floor.json` (a whole number from 1 to 50, default 3); a file with no key works as before, and the key needs no new revision. The orchestrator role file has the new section "A second session of code-quality and of the verifier": the orchestrator starts session 2 of a role at `start`, and stops it at `stop` when it is free. No run that works today stops.

## 22.9.11

New command `scripts/sofa-stall-detect scan --db DB [--projects DIR] [--now ISO] [--dry-run]` (PLAN-STORY-1080). It finds each live station whose session an API failure blocks, from the transcript of the session, with no model turn. For each stall episode it writes at most 1 stall record of each kind through `sofa-dispatch-gate record`: source `sofa-stall-detect.stuck` when the turn ended on an API error, and source `sofa-stall-detect.retry` when a retry run is older than 600 seconds. It takes no recovery action. The command is off: no schedule, hook or role file runs it, so nothing changes for a team until a person runs it.

## 22.9.10

The dispatch gate counts 1 failure for a probe that is a restart. Before, the launch of the restart itself made the first stall record after the time limit a second failure, so the hold waited longer than necessary. The gate stays off by default (PLAN-STORY-1147).

## 22.9.9

The dispatch gate counts 1 failed probe 1 time. Before, 2 records of 1 stall, or a record and the time limit, could add up to 3 failures, so a hold could reach `held` after 1 bad probe. A probe that is in flight when the hold goes back to its wait now gets the result `ended`. A stall record of a resumed or respawned station now uses the last launch profile of that station, so the hold pauses only the shared route, host or account and not the full factory. The gate stays off by default (PLAN-STORY-1128).

## 22.9.8

`dispatch.sh` and the store keep each role at the Count of the roles table of `docs/adlc.md` (PLAN-STORY-1124, D-12014).

- New stop: `dispatch.sh` exits 9 and starts no session when the role of the start has its Count of sessions and the name is not one of them; `--free-name` exits 9 and prints no name. The counted sessions of a role are its store rows with a pid and its stopped store rows that hold an open item. Start no extra session: send the item to a free session of the role, or do a fresh restart of a stopped session that holds an open item. A Count cell of `—`, an empty cell or a table with no Count column gives no limit. Exit 8 stays the dispatch gate.
- `sofa-state session list` now reads the session list of Claude Code first and writes the state of each session that it can read: `live` for a row with a pid, `stopped` for a row with no pid. Each JSON row has the new key `liveness`. A read that fails, or that takes more than 10 seconds, writes nothing. `session list --read-only` prints the rows with no read and no write. `session upsert` with a new session id and `session heartbeat` set the state `live`.
- New command `sofa-automode --repo <main folder> migrate --from <owner>/<name>`: after a change of the Repository row of `docs/adlc.md`, it removes each entry with the old mark and writes the rules with the current mark. A person runs it, as `apply`. `sofa-automode check` exits 1 with a `warning:` line when the store key `automode.repo-alias` names a mark that the settings file still has.
- The orchestrator role file and `/sofa:resume` say the same rule: at most the Count of sessions at a resume, and the open items of an extra session go to a kept session.

## 22.9.7

The auto mode rules let the orchestrator run `claude rm <job id>` of 1 stopped team session. Each other session, and a session that is not of the team, stays blocked. The rules also let a team session delete 1 remote branch with `git push origin --delete <branch>`: the head branch of a merged or closed pull request, or its own branch with no open pull request. The default branch and the head branch of an open pull request stay blocked. Run `/sofa:setup`, step 4.5, to apply the new rules after the hold of issue 3217 ends.

## 22.9.6

`/sofa:start` waits only for the steps that the start needs (PLAN-STORY-1099).

- It stops only for a readiness item that blocks the start, before it changes anything. The update of an old `docs/adlc.md` is its first change, and it still asks for your agreement.
- It no longer waits for `done` or `skip` on a missing review contract, and it no longer asks which process wins when `CLAUDE.md` names a different one.
- It lists each other missing step as a pending task in the final report, also the PR flow, the auto mode rules and a different process in `CLAUDE.md`.

## 22.9.5

### Changed

- `/sofa:setup` with no named item now asks only about the items that the start needs. It lists each other missing item, the PR flow and the auto mode rules as pending tasks, with no question and no fix command. On a running team it sends the list as 1 request (PLAN-STORY-1098).
- To set up 1 item, name it: for example `/sofa:setup scheduler`, `/sofa:setup people` or `/sofa:setup pr-flow`. The fix of the readiness item `scheduler` names that command.

## 22.9.4

A role subagent of a story station now reads the shared skills of its role. `story-station agents` takes `--main-folder <dir>`, and `dispatch.sh` gives it the main folder. The role prompt of each role whose Skills cell has `skills/<name>` entries gets 1 line that starts with `Shared skills of your role:` and names each `SKILL.md` with its absolute path in the main folder, so a role in the worktree of a PR reads the skill of the main folder. The role prompt and the hook come first, then the role files, then a shared skill. A role with no such entry, and a table with no Skills column, keep the same prompt.

## 22.9.3

New script `sofa-dispatch-gate`: a dispatch gate that pauses new dispatches of 1 scope (route, host, account) when 2 or more stations stall in the same window, and opens them again in steps after verified progress. It acts only when `kv dispatch.gate` is `on`, so a team that does not set the key sees no change. With the gate on, `dispatch.sh` exits 8 when the gate pauses a start, and `sofa-lifecycle request` exits 4 with `shared-hold`.

## 22.9.2

`/sofa:setup` now asks where the team talks with people (Slack, the Teams mailbox, a generic chat adapter, or none), and the new step 5c sets up a generic chat adapter with the user: it takes the paths of a prototype, a document or existing code, has the user put each credential in the `env` block of `.claude/settings.local.json`, starts a background session that writes the adapter script in `.sofa/chat-adapter/` from the brief of the new command `sofa-chat adapter brief`, runs the conformance test, tests a message, a thread, a reaction and the incoming events with the user, and then sets the chat target. The adapter script gets each `--env` value from the environment or from that settings file, `sofa-chat adapter check` stores its result, and `sofa-chat adapter status` shows `check` and `env_missing`. `/sofa:chat` takes `generic` and `none`. New readiness item `chat-adapter`. New stop: when the chat target is `generic`, `/sofa:start` waits until the last `sofa-chat adapter check` of the start command passed and each `--env` name has a value; the fix is `/sofa:setup` (step 5c), or `sofa-chat adapter check`.

## 22.9.1

A team can publish its Plan roadmap to Jira (PLAN-FEATURE-99). `/sofa:setup` has the new step 5.6.1: it asks first if the team wants the roadmap in Jira, and a no ends the step. A yes follows `references/jira-publication.md`: the site and the project, the discovery, the mapping of each kind (with "do not project"), the required field values, the status map, the checked-in mapping file `.claude/plan-jira.json`, a trial with 1 parent item and 1 child item that a person checks in Jira, and the approval. The Jira token is never typed in the chat: the person saves the credential file outside the repository with mode 600, and sofa saves only its location.

- `sofa-plan --repo <main folder> publication --provider jira <word>`: `status`, `configure --credentials PATH`, `discover`, `check`, `preview`, `trial propose`, `trial publish parent|child`, `trial confirm parent|child`, `trial problem`, `enable --fingerprint HASH` and `disable`. The approval is in `.sofa/jira-publication.json` (mode 600, not in git). `publication` with no `--provider` is the GitHub publication and does not change.
- `enable` is refused until the person confirmed the trial. A trial takes 1 parent item and 1 child item: `trial publish --item` with another ID is refused until `trial problem`, or a change of the mapping file or of the location of the credential file, and the trials of 1 site and project publish 3 different items for each of the 2 at most, until an `enable` passes. When a trial item needs a release first, also from the milestone of an ancestor, the trial publishes that release. A change of the mapping file blocks the publication and puts the trial back to the start, until a new trial and a new `enable`. `disable` turns the publication off, deletes nothing in Jira and keeps the bindings and the trial confirmations: a later `enable` needs a new preview and its fingerprint, and a new trial only when the mapping file, the location of the credential file or the file at that location changed, or after `trial problem`.
- `sofa-plan --repo <main folder> jira <command>` passes a Jira command to Plan with the saved credential location. An `apply --fingerprint` needs an enabled publication with the approved target. An `apply --item` needs an enabled publication or a trial in progress; during a trial it takes only the trial items and their releases. Sofa gives Plan the hash of the mapping file that it checked (`--mapping-hash`), so a change of the file after the check stops the command.
- `sofa-publish --repo <main folder> start|stop|status|resume|watch --provider jira`: the Jira publisher process, with no model. It keeps its files in `.sofa/publish-jira/` (mode 700, each file mode 600) and its own state store keys, shares nothing with the GitHub publisher, and runs also when the GitHub publication is off. `run --provider jira --actor A` runs 1 round. A Jira failure ends only the Jira round. After a blocked end the process runs no round until `resume --provider jira`, as the GitHub publisher does; a rate limit, a held item and the poll go on alone. The tracker starts the process and its watch (the new skill `publish-watch-jira`) when the Jira status is `ready` or `verified`.
- The readiness check has the new item `jira-publication`. It is `ok` when the Jira publication is off, and it never blocks the start.

This needs the Plan plugin with the `jira` commands, the option `--mapping-hash`, and `target` in a `needs-target` result.

## 22.9.0

New command `sofa-state ask approve`: hitl writes the Approve record of a public issue card (question ID, issue, card, answer, the text from `--text-file` with its SHA-256, labels, close flag, writer and time). The command refuses a second record of 1 question, a closed ask, and a session whose stored role is not `hitl`. `sofa-state decision log --ask <question id>` keeps the question ID of the card in the new column `decisions.ask`.

`sofa-state` keeps the attempts, the checkpoints and the effects of a station (PLAN-STORY-1000, ADR-0048): new commands `attempt open|show`, `item round`, `checkpoint write|show` and `effect begin|end|open`, and station Rule 6b with `references/effects.md`. The session start hook opens the attempt of the station. With the kv key `attempt.gate.<station>` set to `on`, a write of `item set`, `item close --id`, `item trip`, `message log`, `checkpoint write`, `effect begin` or `effect end` from a process that does not hold the open attempt exits 3 and writes nothing. No station has the gate on, so no run of today stops.

`sofa-automode apply --entry <label>` writes or replaces only the auto mode entry with that label, and keeps each other entry of the settings file as it is. It exits 2 with no change when the template or the render has no entry with that label. Under the hold of issue 3217, `apply --entry "Approved public issue writes"` is permitted; each other `apply` stays on hold.

`sofa-automode apply` stops with exit 3 and `the D-9577 hold applies: its end condition is not met (<cause>); no change` until `sofa-resume-probe` saves `hold: met` for the Claude Code version of the machine; run `sofa-resume-probe` first. `apply --entry "Approved public issue writes"`, `render`, `check` and `remove` run as before (PLAN-STORY-1114).

`sofa-automode check` now exits 1 with a `warning:` line when the roster of `docs/adlc.md` has a `support` role and the store key `automode.public-repo` is empty. Before, it exited 0. To make `check` pass again, set the key with `sofa-state kv set automode.public-repo <owner>/<name>`, then apply the rules. monitoring runs `check` 1 time each day and sends a failure to the orchestrator (PLAN-STORY-1109).

The chat contract (ADR-0055): sofa talks to each chat tool through 1 contract, and a sofa instance connects its own chat tool with 1 generic adapter script. New commands `sofa-chat post`, `react`, `unreact`, `read` and `link` send through the adapter of the chat target, and `sofa-chat adapter set|start|stop|status|check` and `sofa-chat user set|find|list` register, run and test the script (`references/chat-adapter.md`, `scripts/chat-adapter-example`). `sofa-chat use` also takes `generic` and `none`, and `sofa-chat show` prints `generic`. The Slack listener now writes the spool `.sofa/chat/slack/spool.<first>.jsonl` with the field names `id`, `thread` and `target`, and it sends each post and each reaction of a role from the outbox `.sofa/chat/slack/outbox/`. A spool of an older version (`.sofa/slack-events.jsonl`), its receipts and each `slack.route.<ts>` key stay readable, and the seq numbers go on. With no running listener, `sofa-chat` sends a Slack post or reaction itself, so a post before the handover works as before. The commands take `--adapter slack|generic` for a reply, a mark, a read or a link of a message that exists. `sofa-state ask open` and `ask ack` take the channel `generic`. Possible new stop: the role texts now run `sofa-chat post`, `react`, `unreact` and `read` in place of `sofa-slack`, and the auto mode rules of a live factory name only `sofa-slack` until a person runs `sofa-automode apply` again; when auto mode refuses a `sofa-chat` command, the fix is that apply. A line of `chat-watch` has `id`, `thread` and `target` in place of `ts`, `thread_ts` and `item_ts`, and no `channel`. New route keys have the form `chat.route.<adapter>.<id>`. After the update, run `slack-listen start`: it replaces a listener of the older version.

`sofa_resume.py duplicates` now reads the session ids of all store names in 1 call of the new `sofa-state session ids --all --json`, in place of 1 call for each name. On a store with 167 names, the per-name loop took about 19 s. The output does not change.

The floor counts an order as working only when a live session works on it. An Author's PR order in review now shows as waiting, and a check order of a review role in review shows as working. An order of a session whose liveness is unknown shows the new reason `unknown_with_work` at caution. The working count of a station counts live sessions, not orders, and the band, the floor panel and the line read their working numbers from the verdicts (PLAN-STORY-1044).

The hitl role writes the Approve record of each card that permits a public write (the first card and the reply card of a public issue) with `sofa-state ask approve`, before `ask close` and the `ANSWER`. New stop: when `ask approve` exits non-0, hitl does not close the ask, sends no `ANSWER` of approve, and sends `BLOCKED · team` with the output (PLAN-STORY-1112).

The state store holds the human team, as a read copy of the person pages.

- `sofa-people add` (step 6 of `/sofa:setup`, and scribe on a running team) writes the person pages, then 1 row for each person of the batch into the table `people` of the state store. Its output has the new line `store: <counts>`. The pages stay the record.
- `sofa-people list` reads the store with 1 read-only query. It reads no page. Each session of the machine gets the same team, from the main folder and from each worktree, and a new person is in the list before the PR of the pages merges.
- The login check of `sofa-state ask ack`, `recommend decide` and `chore done` reads the same rows. It starts no git and reads no page.
- The new command `sofa-people sync [--dry-run]` writes the store again from the person pages of the folder where it runs. Run it after a page change that `add` did not make: a page that was removed, a page edit by hand, or a person PR from another machine. A person whose page is gone stays in the store until `sync` runs.
- A store of an earlier version needs no step: it gets the person pages of the main folder at its first login check or its first write of the team. Until then, `list` reads the pages as before.
- New stop: `sofa-people add` exits 1 when it cannot write the state store. The pages are written then. Correct the cause that the message names, and run `sofa-people sync` in the same folder.

New command `sofa-lifecycle`: 1 lifecycle executor for the rescue and the restart of a station, with durable operations, reconciliation after a crash, and a budget of 2 attempts (PLAN-STORY-1001, ADR-0047). It is off: it acts only when `kv lifecycle.executor` is `on`, and no team has it on. `dispatch.sh` refuses a start with exit 7 only when the executor is on. No run of today stops, and the user changes nothing.

The status check report of the orchestrator now names the merge rate: the number of PRs merged in the last 2 hours, as PRs per hour. The scheduler counts it in the background before each check (`bg-watch` runs the new script `sofa-merge-rate refresh`, with REST only) and writes it to the store. The orchestrator only copies the line of `sofa-merge-rate line`, which makes no network call. A failed count does not stop the scheduler check.

New command `sofa-post --repo <main folder> <decision ID>` (PLAN-STORY-1069). It makes the approved writes of 1 decision on 1 public issue: the comment, the labels, the close and the store key `support.issue.<n>`. Before a write, it checks the decision of hitl, the Approve record and the card of the same issue. The new store table `posts` records each done step, so a second run makes no write, and a run after a refusal makes only the steps that are not done. The auto mode entry `Approved public issue writes` now permits only `sofa-post` in the support session, and no direct comment, label or close. To use it, run `sofa-automode apply --entry "Approved public issue writes"` again on the factory machine.

Setup step 4.5 reads the repository variable `PUBLIC_MARKETPLACE_REPO` and saves its `<owner>/<name>` value in the store key `automode.public-repo`, so the support entry of the auto mode rules gets the public repository with no question. When the variable is not there or the read fails, setup asks the user, as before.

`sofa-publish run`: an apply that waits for the Plan store lock now has the time to do its part (480 s), and a run ends by its deadline, so the next hourly run is not refused with `a run is active`.

`sofa-publish run`: in the queue form, an item apply starts only when it can end by the deadline, so the next hourly run is not refused with `a run is active`.

Readiness blocks the start only for a step that the start needs. `operator-page`, `brain-prd` and `brain-roadmap` no longer block the start: they are pending tasks on the new `pending tasks:` line. The new option `readiness.py --pending` prints 1 line for each pending task, with its kind and its fix. New stop: a `github-app` item that is `wrong` now blocks the start, because `dispatch.sh` already stops on a broken App. To continue, correct the App setup with `/sofa:setup github-app`, or remove the App values.

Setup step 4.5 checks the public repository with `sofa-automode render --public-repo <value>` before it saves the store key `automode.public-repo`, so it never saves a name that `render` refuses (for example a name of the factory repository).

New script `scripts/sofa-resume-probe` runs the resume probe of the auto mode hold (issue 3217, PLAN-STORY-1110). It prints `hold: met` only when Claude Code refuses both resumes of a running session, else `hold: not met: <cause>`, stops each probe session, and saves the result in the store key `automode.resume-probe`. The updater runs it with `--if-new` on each new Claude Code version, and a person can run it again. The hold of a full `sofa-automode apply` ends only when the probe prints `hold: met`. Each probe run starts 1 haiku session and 2 resumes.

`/sofa:review <id>`: walk the path of 1 story or feature through the factory, 1 step at a time; `sofa-state walk` gives the steps as JSON, and `usage scan` keeps the time of its last scan.

A team session now refuses `claude respawn --all`, `pkill`, `killall`, `sqlite3` on the store, and (except the orchestrator) `claude rm`, as deny rules of `dispatch.sh` (PLAN-STORY-821). Use the safe routes of the station skill, Rule 6c: stop or restart 1 session by its name or id, stop your own run with `kill <pid>`, and read or write the store with `sofa-state`. A live session gets the rules at its next fresh start.

`sofa-state report` names each difference of the store with the sessions that run, in the new section `differences`. `session upsert` now stops in 2 new cases: it refuses a name that is not `<team prefix>-<role>[-n]` of its role (exit 2), and it refuses a live row when another row of the same role and number runs (exit 1). Start the session with a name of the team form, or stop the other session or remove its row with `sofa-state session remove`. Station step 3 sends `BLOCKED · team` when `session upsert` fails.

A role can read skills that the repository writes itself. An entry of the form `skills/<name>` in the Skills cell of a role (roles table of `docs/adlc.md`) names the file `skills/<name>/SKILL.md` of the main folder. On a fresh start, `dispatch.sh` adds 1 line to the start prompt of that role, before the `First message:` line: `Shared skills of your role: read skills/<name>/SKILL.md, ... in the main folder and follow them (station skill, step 2b).` Only the script writes this line: it removes a line of this form that the prompt of the caller already has above the `First message:` line. The station skill (step 2b) tells the session to read each file and to follow it, and says that the role file wins where the 2 texts differ. A role with no such entry, a table with no Skills column and a resume keep their prompt byte for byte. A name with no `skills/` mark stays a plugin or an installed skill. An entry with no file is not in the prompt: `dispatch.sh` prints 1 stderr line for it, and `readiness.py` shows it as the item `shared-skill-<name>` (`missing`, not blocking). Setup step 2.5 now permits a link `.agents/skills/<name>` to `../../skills/<name>`. No installed `docs/adlc.md` must change, so the template has no new step.

A team can give each story to 1 story station (ADR-0039): 1 session that runs the implementer and the 4 judges of the story as subagents behind the hook `hooks/story-station-hook.py`, and sends the orchestrator only `BLOCKED`, `REVIEW` and `DONE`. The feature is off by default. A new step of `templates/MIGRATION.md` adds the section 1 row `Story stations` with the value `off` and the role `story-station`, and a team turns the feature on with the value `on`. New commands: `dispatch.sh --story`, `story-station agents|settings|check`, and `sofa-state story step|show|stuck|cost`. A repository with no `on` value works as before.

`dispatch.sh` gives the support session the deny rule `Bash(*sofa-state* ask approve*)`, so the support session cannot write the Approve record of a public reply. Only hitl writes it. A resume copy of the session loses the rule (issue 3217).

`references/team-session-env.md` names the writers of competitive-intelligence, business-case and jtbd-market-discovery as readers of the 3 env keys of a team session (STORY-309).

## 22.8.1

`sofa-state decision log` refuses a `--summary` that is empty, holds only spaces, or holds a new line or another control character. It exits 2 with `decision log: --summary is empty, holds only spaces, or holds a control character or a new line; no decision written.` and writes no row. This is a new stop: a caller that logged such a summary now writes 1 line of text. A long summary still writes a row.

## 22.8.0

In allow mode of the document-fix route, the merger checks a fix after an `APPROVE` with the new gate `merge-gates/document-fix`, merges it on that approval, and posts 1 `REUSE: document-fix` comment on the PR after the merge. The reviewer writes 1 `Fix: <path>` line for each fixed file in its `APPROVE`. The Proofs `product` line now names the tested head: `· tested head <40-hex>` on a code PR, and `n/a: document PR · tested head none` on a document PR.

## 22.7.1

- The snapshot and `sofa-state report` read the Claude Code session list, so a session shows as live only when its process runs (PLAN-STORY-1041). Each session gets `liveness` (live, stopped or unknown). A failed read keeps the store state, and the floor shows 1 alert.

## 22.7.0

The document-fix route (PLAN-STORY-815, ADR-0031). The floor configuration has a new policy `policies.document_fix`: `refuse` (the default) or `allow`. The new command `sofa-state floor document-fix` prints the route of `origin/main`, and prints `refuse` on each failure. `/sofa:maturity` has a new Step 0b (argument `document-fix`) that asks the route and opens a PR. The reviewer and the merger read the route from the command, and no longer state it on their own: with `refuse`, a fix of a document PR after the last `APPROVE` needs a new `APPROVE` at the merge head.
Precondition before you set `allow`: each station of the factory must run this sofa version or a later one, because an older `sofa-state` stops on a floor configuration that holds the key `policies.document_fix`.

A station reads `references/refusals.md`, a map of 24 known refusals of sofa, Plan, gh and Claude Code, before it runs a refused command again or takes another route.
Each row gives the message, its source, the meaning, the next action, the owner and the limit, and names the text that owns the rule.
Station Rule 5 names the map; when no row matches, the station does what its role file says.

## 22.6.260

New skill `/sofa:onboarding-check`: it shows a new engineer each setup item that is missing (the GitHub login and write access, the marketplaces and plugins, uv, the person page and the chat), with its fix, and a draft request for a person page. It writes nothing.

## 22.6.259

`sofa-pr-body`: a comment line inside a section that has a later section no longer ends the section. New stop: a `section --file` text that holds a `## ` line, a footer line (`---`, a generated-by line, or a comment line for the last section) or an open fence now exits 2 with no write, in place of up to 3 writes and exit 4. Remove that line from the file and run the command again.

## 22.6.258

A team turns the agreement rule of decision-judge on or off, and sets the number of roles that must agree, in the new section 1 row `Agreement rule` (`off`, `on, 2` or `on, 3`). `sofa:setup` asks for it. The template version is 39: the MIGRATION step writes `on, 3` when section 4 already has an agreement paragraph, else `off`. A repository with no row keeps the decision tables as before.

`sofa-board check-page` also fails when a string of data.json holds a claim_token key, for example a JSON text of a claim result in an error text. A title that holds only the word claim_token still passes.

## 22.6.257

The auto mode entry `Team branch update` permits the update of a pull request branch only in a scratch worktree that `sofa-worktree scratch` made. It no longer names a `git worktree add --detach` in a temporary folder, because the entry `Team worktree rules` blocks that command, and the 2 entries were opposite. The merger role already uses only `sofa-worktree scratch`. Run `sofa-automode apply` again after the update, because `check` now says that the rules are not current.

## 22.6.256

Scratch worktrees get 1 place and 3 rules. A scratch worktree is a detached copy of a commit that a role uses for a check, for example the verifier for a PR head and the merger for a merge check. Its place is now `/tmp/sofa-worktrees/<name of the main folder>/`.

- New command `sofa-worktree scratch --repo <main folder> --name <name> --commit <commit>`. It makes the scratch worktree in that folder (mode 700, no link, no folder of another user) and prints its real path.
- New station Rule 3b: make a scratch worktree only with that command, use it by its path, do not enter it, and remove it after the result. The merger and the verifier role files use the command in the place of `mktemp -d` and `git worktree add --detach`.
- The hook `enterworktree-guard` now also refuses `EnterWorktree` with a path that is not below `<main folder>/.claude/worktrees/`: the main folder, and a worktree in another folder. In auto mode, each of these paths stopped on a dialog that a person must answer.
- New auto mode entry Team worktree rules (`soft_deny`), and the entry Local work areas names the scratch folder. The rules reach a machine only with `sofa-automode apply`.

New stops:
- A session that has the sofa plugin can no longer enter a worktree outside `<main folder>/.claude/worktrees/`, or the main folder, with `EnterWorktree`. Before this change, a person could answer the dialog, and the Claude Code documents say that a session in bypass mode entered with no dialog. Use the worktree by its path, or set `CC_PLUGINS_SOFA_ENTERWORKTREE_GUARD_ENABLED=0`.
- After `sofa-automode apply`, auto mode blocks a `git worktree add` of the repository at a path outside `<main folder>/.claude/worktrees` and outside the scratch folder. Use `sofa-worktree scratch`.

## 22.6.255

Three role texts no longer order a GraphQL read that station Rule 3c forbids (follow-up of PLAN-STORY-663).

- Station Rule 8: the check for a merged PR is `gh api repos/{owner}/{repo}/pulls/<n> --jq .merged`, not `gh pr view`.
- The plan-auditor reads the merged PRs with the REST search (`gh api "search/issues?q=..."`), not with `gh pr list --search`. The search text is the same, so the list is the same.
- The verifier reads only the newest run of the required check (`max_by(.id)`), as the merger does. Before, an old failed run stayed in the output after a rerun, and the verifier and the merger could disagree on 1 commit.
- Merger step 4: the reason for the GraphQL exception now names the `.merged` read for a command that did merge.

## 22.6.254

New `PreToolUse` hook `enterworktree-guard`. It refuses `EnterWorktree` with a `path` that is not the real absolute path of a worktree in `git worktree list --porcelain`. The session gets the cause as a tool error and can make the worktree, so a station in auto mode does not wait on a dialog that a person must answer (D-9415).

New stop: a session that has the sofa plugin now gets this refusal for a relative path, a path through a symbolic link, a folder that is not there, and a folder that is not a worktree. Before this change, a person could answer the dialog. Give the real absolute path of a worktree, or set `CC_PLUGINS_SOFA_ENTERWORKTREE_GUARD_ENABLED=0` to turn the hook off.

## 22.6.253

The ADLC template names the files of the live Board artifact (`index.html`, `data.json`, `live.json`) in place of the old documents `board/state` and `board_parts/*` (PLAN-STORY-992). Template version 38: the migration step changes 2 rows of section 3 and starts no session. `scripts/reference.md` names the page adapter `artifact` of the code in place of `snapshot`.

Slack messages from people show 👀 when the chat-connector reads them, then ⏳ when it routes them. The first answer clears the mark. Drops, duplicate events, and events that end with no post also clear their marks. Mark failures do not stop chat work.

- `sofa-slack unreact` removes a bot reaction. A missing reaction is success with `removed: false`; the scope stays `reactions:write`. The auto-mode rule "Team Slack posts" now also allows `sofa-slack unreact --ts <ts> --name <name>`.
- Slack and Teams messages speak as the factory in the first person singular, without role names, internal IDs, or paths. Requests keep their IDs in the store instead of a chat header. GitHub issue comment markers stay unchanged.
- Teams question cards use a saved question time instead of a visible question ID. Retries reuse the saved text. PR posts describe the review topics instead of internal roles and file paths.
- The daily digest lines show no decision ID. hitl keeps the number-to-decision map, so `veto <number>` still works.
- Chat prompts remove repeated instructions and explain the remaining prohibitions.
- Template version 37 adds the chat voice rule. Its migration updates chat role overlays while keeping GitHub issue markers and repository rules.

## 22.6.252

decision-judge and its assessor read the decision tables from the new plugin file `references/decision-tables.md` (PLAN-STORY-634). Section 4 of the ADLC template keeps the same text. A repository with other tables keeps them: the template 35 → 36 step of `MIGRATION.md` writes the line `Use the decision tables of section 4 of docs/adlc.md. This replaces references/decision-tables.md (<ADR or D-id>).` in `docs/adlc/roles/decision-judge.md`, and step 5 of decision-judge then reads section 4. The orchestrator and decision-judge get the section "A question inside the scope of the team": such a question goes to decision-judge, never straight to a person, and each `Ask` card has the line `asked because: <reason>`. No run that works today stops.

## 22.6.251

The private-data scan of the template test and 5 other test outputs now fail when their Python stops with an error, in place of a pass.

## 22.6.250

New script `scripts/sofa-pr-body` changes 1 named line or 1 section of a PR body, and keeps the lines that other roles wrote (PLAN-STORY-678).

- `sofa-pr-body line --repo <repo> --pr <n> --section <heading> --key <key> --value '<text>'` replaces the 1 line `- <key>:` under `## <heading>`. `sofa-pr-body section --repo <repo> --pr <n> --heading <heading> --file <path>` replaces the lines under `## <heading>` up to the next `## ` heading or the first footer line (a `---` line, an HTML comment line, or the `🤖 Generated with` line), so the footer of the body stays (D-11227).
- Each try reads the live body, reads it again just before the write, writes, waits 2 seconds, and reads back. A try that sees another write, or a read-back that lost the own part, starts again from a fresh read. GitHub has no compare-and-set for a PR body, so the tool makes a lost write rare, not impossible.
- New stops: a missing or doubled section or line exits 3 and writes nothing. A body that changed in each of 3 tries exits 4. A failed gh call exits 5 with "gh failed: <step>". Fix the PR body or the gh access, then run the command again.
- The `--plain-gh` rule: the tool runs each gh call as `sofa-github gh`, so it writes as the App. With no App, `sofa-github gh` fails and the tool exits 5. A team with no App (the `Factory` row of section 1 is `none`) adds `--plain-gh`, which runs `gh` from `PATH` as the person.
- The station skill (rule 7) and the verifier role tell each role to change the body only with `sofa-pr-body` after the PR opens. The verifier writes its `product` line with it.

## 22.6.249

Each card goes through decision-judge (PLAN-STORY-633). The orchestrator sends each `ASK` of a role to decision-judge, the same as a `BLOCKED · decision`, and writes no card. The only exception is the recommendation card `REC-<n>` (D-10318). Template version 35 adds this as rule 10 of section 2 (`MIGRATION.md`, step 31 → 32).

- New stop: hitl sends a card with no `Judge:` line back to the orchestrator as `BLOCKED · team`, and does not post it. This includes a `TASK` that asks hitl to put a question to a person.
- What you change: send each question for a person through decision-judge. To update `docs/adlc.md`, run `/sofa:start`, which applies the step 34 → 35.

## 22.6.248

The Board page declares an empty icon, and `sofa-board serve` answers `/favicon.ico` with 204, so the browser console of the Board shows no 404 (PLAN-STORY-994).

## 22.6.247

The specifier role file has a new section `## IDs`. The roadmap backend gives each story ID, and the specifier makes none. Before the spec and again before the first push, the specifier checks the spec folder on `main` and the open PRs. When another spec of the story exists, it writes no spec file and sends `BLOCKED · team`. An ID from a repository counter takes the next free ID, and the PR body names it (PLAN-STORY-682).

## 22.6.246

A detached publisher process runs the publish loop (PLAN-STORY-984). `sofa-publish start` starts it, and `stop`, `status`, `resume` and `watch` control it. The tracker no longer starts `sofa-publish run`: it starts the publisher and the monitor `publish-watch`, and acts only on its lines. The orchestrator gets a Publisher check. The ADLC template goes to version 34 (step 33 → 34 of MIGRATION.md).

The `process` line of the Proofs block (station Rule 7) now names the role that reviews: `review: <role that reviews>, see the VERDICT comments`. Do not write `pending` or other status in that line, and do not edit it after the `APPROVE`. Only the `product` line says `pending` (STORY-107).

## 22.6.245

A flap of the automatic Plan backup push makes no user step. The backup check of the orchestrator now runs the new leaf `sofa-state backup check` on the `describe --json` output. The leaf prints `step` only when data waited 30 minutes with no good push: the wait starts at the later of `last_push_at` and the first check that saw `pending`. A time-out and a push that lands some minutes later, and `pending` that stays `true` after good pushes, send nothing. A real stop sends exactly 1 step, and a later stop gets its own step. PLAN-STORY-1012.

hitl reads the open rule questions (`hitl.rule.*`) with `sofa-state kv list --prefix hitl.rule.` at its start and at each poll, and continues each one, so a restart, a resume or a compaction loses no open rule question. It takes a key only from the text before the first tab of a line, and only when that text matches `^hitl\.rule\.[A-Za-z0-9._:-]+$`, and reads each value with `kv get`. For the channel `none` it asks the question again. No run stops (PLAN-STORY-995).

## 22.6.244

The scheduler row of the ADLC template now gives `claude-sonnet-5-5` and `—` (no `--effort`), as `scripts/bg-watch` runs since 15.0.0. A new paragraph `Scheduler:` says what `—` means. Template version 33: the next `sofa:start` of a team with a lower template version runs the step `32 → 33` of `MIGRATION.md` (PLAN-STORY-697).

## 22.6.243

The merge-only gate script now stops with `uncertain: H is not the HEAD of the work folder` (exit 3) when the H that it gets is not the HEAD of the work folder. Before, swapped H and B_c arguments could give a wrong result. No action is necessary: the merger helper already runs the gate in a work folder at H.

## 22.6.242

Each session saves the GitHub GraphQL budget (PLAN-STORY-663).

- Station Rule 3c: each session reads GitHub by REST, reads the same thing at most 1 time in 60 seconds, and on a GraphQL refusal waits for the reset plus 30 seconds with a bounded probe. A passing probe and `gh api rate_limit` give no go-ahead.
- The merger reads the check run `ci-required` by REST, not with `gh pr checks`, in 1 gate for both proof paths. Only the newest run counts, so a rerun decides. On a second GraphQL refusal of `gh pr merge` it uses 1 REST squash merge with the head commit, then `BLOCKED · team`. A GraphQL refusal is the 1 exception to "1 merge command for each head commit", and the merger reads by REST that the PR is not merged before each second merge command.
- The orchestrator gives the go-ahead after a GraphQL refusal only at the wait of Rule 3c.
- Template version 32: section 2 rule 9. The next `sofa:start` of a team below version 32 runs a migration step that adds 1 rule to section 2.

## 22.6.241

The Board counts a done story whose Plan end date is after the local today on the local today. `sofa-board check-page` no longer fails when a title holds the word claim_token. New tests cover the gaps of PR 4212 (PLAN-STORY-998).

## 22.6.240

A user step gives 3 items: the exact commands with the `$ ` prefix, the folder where they run (never the main folder and never `~`), and the check (PLAN-STORY-626, D-9048). Station Rule 5 names the 3 items and no person. New stop: before the orchestrator sends a user step to chores, it checks the 3 items. When 1 item is missing, it sends a `TASK` back to the sender, and the sender adds the missing item. Chores guides the user in the folder of the step and runs the check of the step after each step. The ADLC template goes to version 31: the `30 → 31` step of `MIGRATION.md` names the 3 items in section 4 and section 5, and starts no session.

The next `sofa:start` of a team with a template version lower than 31 runs a migration. The migration also gives a merger row with `claude-haiku-5-5` and `200k` the Sonnet row, `claude-sonnet-5-5` with `300k`, and keeps its `Effort` cell. A merger row with another model stays (PLAN-STORY-647).

## 22.6.239

`scripts/sofa-state` starts faster. The file is now a short entry, and the store code is `scripts/sofa_state.py`. The entry keeps the compiled code in `__pycache__` as a checked hash pyc, so Python does not compile the store code on each call. The path, the commands, the messages and the exit codes of `sofa-state` do not change, and a changed `sofa_state.py` never runs old code.

## 22.6.238

### Changed

- Station Rule 7 has the list "Written rules: no decision row", with 2 rules: a version bump follows the bump rule of the repository (its bump level, and the place where the PR records the change), and the move of a story to `ready` attaches the merged spec and gives the spec PR as `--approved-by` (STORY-227). A station does not log a decision that only applies 1 of these rules and makes no choice. The PR names the rule on a `- none · rule: <place>: <one line>` line in `## Autonomous decisions`, so the merge gate passes it. What you change: nothing.

## 22.6.237

### Changed

- Station step 3b now runs its `gh` checks when the GitHub account of the machine values is a team App account, not only when the env has `SOFA_GITHUB_APP` (STORY-473). A session that lost the App env now fails the check at once with `BLOCKED · team`, so a plain `gh` call no longer runs as the person. A team with no App skips the step.

## 22.6.236

The `8 → 9` step of `MIGRATION.md` names each kept `always` row of the roles table in the new `Tiers:` paragraph, with the sentence ``<role> is `always`: a choice of this repository.`` before `Each other role`. The table and the paragraph of a migrated `docs/adlc.md` now agree (STORY-47).

The orchestrator runs each Bash command and each subagent as a background task, so that no command blocks its turn.

## 22.6.235

The ADLC template (version 30) has the rule "A Claude run on the subscription is not money" at the end of section 2, with the text of rule 10 of `docs/adlc.md` and no overage clause (D-9067, D-9071). The MIGRATION step `29 → 30` adds the rule to an installed `docs/adlc.md` at the end of section 2 with the next free number, and skips it when section 2 already has a rule with that title. `template.test.sh` checks the rule and the step. STORY-228.

## 22.6.234

`sofa-publish run` tries 1 more time after a GitHub 5xx on the preview (PLAN-STORY-1020) and on an item apply of the queue form (PLAN-STORY-1024). It waits 60 seconds, then makes 1 more preview, or applies the same item 1 more time. There is no duplicate check: a preview makes no write, and for an item the create mark of Plan settles an open create with the same marker read as the unknown-create retry. A second 5xx in a row ends the run blocked with the `first` key and holds no item. A try that cannot start before the deadline ends the run next-tick. Before, each of these 5xx ended the run blocked.

The merger, orchestrator, verifier and retro role files read verdicts and gates (STORY-471). `merger.md`, step 1: the merger reads the branch tip, then passes path A (the approving reviews that the rules of the base branch require, at the head, and `mergeable_state` `clean`) or path B (the last `VERDICT` comment of each role, read with `--paginate`, at the head, and the required check `completed success`). A test PR also needs the reviewer `VERDICT` at the head. The `DONE` names the path and each verdict that the merger read. `orchestrator.md`: a PR that changes a `plugin.json` or a file under `tests/` is not a document PR; a test PR goes to a reviewer and a verifier at the same time; the merger `TASK` gets the ID of each `VERDICT` comment. `verifier.md`: the verifier reads the required check at the head and runs `scripts/check-prompt-fit.py` itself. `retro.md`: 2 routes with no `gh issue create` by the retro: planner stories when the plugin source is in the repository, else a hitl card and a user step for a person, with the repository from the new `repository` value of `plugin.json`. Template version 27: the tester line sends a test PR to a reviewer and a verifier; the step `26 → 27` of `MIGRATION.md` updates the merger row, the merger line and the tester line. `template.test.sh` checks T1-T11, and its private-data check also reads the 4 role files for a literal repository and a home path.

`dispatch.sh --resume` no longer reads a wake of a session of the E1 form as a copy. In the E1 form, the job id of a session (the field `id` of its row in `claude agents --json --all`) is not the first 8 characters of its session id. `sofa_resume.py check` now prints that job id on exit 0, and `dispatch.sh` reads the printed id of the resume as the woken session when its first 8 characters are the job id or the first 8 characters of the session id (rule D-10095). Before, such a wake got a `claude stop` and exit 3. The copy texts now name the job id. `dispatch.test.sh` has 2 new cases, `resumee1` and `resumee1copy`. PLAN-STORY-876.

A preview of `sofa-publish run` that waits for the Plan store lock now has the time to read the board: its time limit `PREVIEW_LIMIT` is 420 seconds (`PLAN_LOCK_WAIT` 240 plus `READ_ALLOWANCE` 180), not 240. The `lock waits` read keeps 240 seconds (`WAITS_LIMIT`) (PLAN-STORY-852).

`sofa-state merge report` records an incident for each merge of the factory account with no helper dispatch and completion (`incident-no-helper`), or with no `lease take` or no `lease check` after the last compaction, release or merge (`incident-no-lease`), and lists the incidents (PLAN-STORY-973). The check only records: it stops no merge. What you change: nothing.

`sofa-state merge report` gives the file class of each merge (code, docs, test, workflow: from the `file-class` gate, else from the REST files of the PR), the sample count and the coverage of each measure by class, and the confounders of each merge. It also takes the merged PRs of the REST list of closed PRs. The new `sofa-state merge compare --before T1..T2 --after T3..T4 [--json]` gives the median change by class only with 5 or more samples on each side, and the sofa versions, Claude Code versions, class mix, queue length, compactions and merge refusals of each side (PLAN-STORY-974). What you change: nothing.

Station Rule 2 and its tests drop the knowledge walk; the Rule 2 tests check the kq.py read; the auto-mode template drops the printenv KNOWLEDGE_WALK_STATE exception (PLAN-STORY-965).

The orchestrator runs the new read-only check `sofa_resume.py duplicates` at its start, at each fill of the queue and after each start with the dispatch script. The check reads `claude agents --json --all` and lists each store name that 2 or more live sessions hold (exit 1), with the job id, the list name and `store row yes|no` of each session. The orchestrator stops the second live session of a store name only when the line has exactly 1 `store row yes` session and both names start with the team prefix. In each other case it stops nothing and sends a `TASK` to the troubleshooter. An old id that another store name holds now is not a duplicate, and a live session with no job id (an interactive session) gets its own `not a job` line, which the orchestrator never stops (spec PR 4328). Exit 5 (the sessions or the store cannot be read) is never "no duplicate". PLAN-STORY-964. When another store name holds the same store row id or sessionId, the line says `store row shared` in place of `store row yes`, and stop condition 1 of the orchestrator then fails, so the orchestrator stops nothing.

Each timer role (plan-auditor, feedback, ux-quality, updater) writes `timer.<role>` after each own run, also a run with nothing new, in the form `date -u +%Y-%m-%dT%H:%M:%SZ` (STORY-45). So after a stop, the status check of the orchestrator starts the role at the period from its last own run, not from its last start. The orchestrator still writes the key when it starts the role, in the same form. A value in another form counts as due. The reload of the updater is now step 7. What you change: nothing.

Each decision of a PR needs a decision source before the merge. `sofa-state decision log` takes `--basis <source>` (repeat it): a page of the `adr`, `prd`, `system-design` or `ddd` graph as `<graph>:/<path>`, a decision of a person or of decision-judge as `D-<n>`, `plan:<ID>`, `spec`, `code`, `reference`, or `own-detail` for a reversible detail. It refuses each other word, also a page of the `knowledge` graph, with exit 2. The new command `sofa-state decision check --body-file <file or -> [--head <commit>]` reads the block `## Autonomous decisions` of a PR body and gives 1 `fail:` line for each decision with no valid source (exit 1). New stop: the merger runs this check in step 1 and does not merge a PR with a finding. A decision of a role that is logged from the first run of this version on a store needs a basis; an older decision passes. A station that still has the old text of station Rule 7 logs no basis, so send `RELOAD` to each station after the update. To pass, write the decision again with `sofa-state decision log --id <D-id> --replace ... --basis <source>`, or send the question as `BLOCKED · decision` and write `· judge <D-id>` on its line. A line of the block with no D-id that does not start with `none` is a finding too. The reviewer attacks the basis of each decision and looks for a choice that the block does not list. `decision list --json` has the new field `basis`.

The decision-judge role names 2 classes of source ("Decision sources and information sources"). decision-judge does not decide from an information source. The decision sources are the `adr`, `prd`, `system-design` and `ddd` graphs, the record of the roadmap backend, and a decision of the decision log by `hitl`, a person or `decision-judge` with no veto. Each other text of the `knowledge` graph, and the spec of another story, is an information source. New stop: a question whose pick needs a fact that only an information source gives now goes to a person, and decision-judge no longer decides it (`asked because: rests on information`). To let the team decide such a question alone, record the answer in a decision source: an ADR, a PRD page, or an answer of a person on a card. The assessor reply has a new line `Basis:`. Station Rule 2: a session whose pick needs a fact that only a `knowledge` page gives does not decide it alone. It sends `BLOCKED · decision` with the line `rests on knowledge: <pages>`, also for a detail of its own work. The ADLC template goes to version 29: section 1 has the new row `Information sources decide` (`never`, or `new features` to let decision-judge decide from a `knowledge` page until the first release of a feature), "Ask the Rule", item 5, no longer names a `knowledge` page or a built spec row as a source, and the feature flow has a new line: the specifier deletes the spec files of a feature when each story of it is closed. The migration step 28 to 29 adds the new row with the value `never`.

Plain `sofa-state metrics --story` gives the wait of each card, and hitl closes the ask row of a card that stops with no answer (PLAN-STORY-636).

- `metrics --story` gives the new key `card_waits`: 1 entry for each ask of the story and of its build PRs, with `id`, `opened_at`, `closed_at` and `wait_hours`. The wait of an open ask runs to `--at`, else to now. The text output prints 1 line for each card: `  card <id>: <wait_hours> h`, with `(open)` for an open ask.
- Plain `metrics --story` also gives `hitl_wait_hours` (before, only `--sides` gave it). Its value does not change.
- `hitl.md`: when a `TASK` cancels a question, or a new card with a new question ID replaces an open card, or the way out of a card series closes the open card, hitl runs `sofa-state ask close` for that card. A cancelled card sends `STATUS`, not `ANSWER`. An expired card that hitl asks again keeps its open row.

Only hitl, requests and the chat-connector post in the team chat, and each post writes the route key of its thread or card. The title message of the roadmap report now has the route `requests:report:<end>`: a reply in its thread goes to requests, and the chat watch drops a reaction on it with `report-read`. Template version 28 adds the rule "Posts in the team chat." to section 2 of `docs/adlc.md`; `sofa:start` applies the step (PLAN-STORY-770).

## 22.6.233

`sofa-publish run` runs `plan github sweep` at a poll with no due item, at most 1 time in 60 minutes, with a 180 s time limit (PLAN-STORY-989). The sweep reads the full board and marks an item that differs from Plan, so the next poll applies it. A `budget` outcome waits until 60 minutes before the reset time of the GitHub points. A sweep error is logged, and the run goes on. With a Plan that has no `github sweep`, the run skips the sweep. What you change: nothing.

## 22.6.232

The plan-auditor makes no story for its own audit, metric report or board writeback PR. It writes `roadmap no story: audit` in the Proofs `process` line of such a PR, and a merged PR is its own only when it also has a head branch that is the `branch` of a work order row of its session. It lists each such PR as `- PR <n>: no story: audit` in its next audit PR, or in the `DONE` of an audit with no PR. `template.test.sh` checks the rule (PLAN-STORY-758).
## 22.6.231

`templates/MIGRATION.md`, step 9 → 10, item 1 now quotes the template 9 `Tier:` paragraph. The step replaces the `Tier:` paragraph with the template paragraph only when it has that text, and keeps each other `Tier:` text, because it is a choice of the repository. When a kept paragraph has the words `stop` and `free`, the session shows the user the differences from the template and does not change it. Before, the step gave no template 9 text, so a session could replace a custom `Tier:` text. A file at template version 10 or later runs no step 9 → 10 and does not change. No run that works today stops (PLAN-STORY-747).

## 22.6.230

`dispatch.sh` takes the `Permission mode` only from the committed row of `docs/adlc.md` on `HEAD` of the main folder (PLAN-STORY-702). New stop, exit 2: `--adlc` is not `docs/adlc.md` of the main folder, or the row of the working copy differs from `HEAD`. To fix it, land the row on `main` with a PR, and pass `--adlc docs/adlc.md` from the main folder. The auto mode entry Team sessions says this, and the entry Pinned tool runs now needs exact versions (`uvx ruff@<version>`, `uv pip install -r <tracked file>` or `<name>==<version>`); `npx skills update` is out of its scope (issue 3082). New `requirements-dev.txt` pins the test tools. `sofa-automode` gives a `note:` line when it adds `"$defaults"` to a list, and resolves a settings link first (a link loop stops with no change).

## 22.6.229

New script `scripts/sofa_watchdog_measure.py`: the read-only stage 1 measure of the API stall watchdog pilot (PLAN-STORY-999, D-11337). It reads Claude Code transcripts and prints, for each file, the stall episodes, the blocked time, the requests, the API errors and the stream aborts of each cause. It prints counts and times only, never message text or a path. The `dispatch.sh` change of the pilot is not in this version: it waits for check C1 and PR 4229.

## 22.6.227

The roadmap report of hitl names a blocked story with its open blockers on a new `⛔ Blocked` line, and the `🙋 Needs a person` line holds only a story or feature with an open card or user step of the state store, with that cause (PLAN-STORY-1016). A store that cannot be read gives `🙋 Needs a person: not known (the state store cannot be read)`, and the JSON line gets `blocked` and `store`. What you change: nothing.
## 22.6.226

`sofa-publish run` tries a part 1 more time after a GitHub 5xx refusal with no writes (PLAN-STORY-765). Before the try, it checks the newest issues of the repository for an issue that the writer made during the failed apply. A check that is not clean, a failed check, or a second 5xx with no part between ends the run blocked, as before. A 5xx on a preview still ends the run blocked.
## 22.6.225

`sofa-publish` gives the word `busy` to the new Plan text `workspace is busy after GitHub writes` (PLAN-STORY-1019), so the loop runs `github apply` again with the same fingerprint and does not end the round as `blocked`.

## 22.6.224

`sofa-publish run` holds an item whose apply fails for that item only, goes on with the next item, and names the item in its end line (`failed`, `failed_items`). Before, the run ended blocked on each run (PLAN-STORY-1022). What you change: nothing; the tracker sends `BLOCKED · team` for each failed item. With a Plan before 0.17.47, the run ends blocked as before.

## 22.6.221

The merge-gate-guard hook accepts the ci-wait and merge-only lines of the gate helper after a plugin update in a running session (PLAN-STORY-1018).

## 22.6.209

`sofa-publish run` publishes only the Plan items whose wanted value changed, when Plan has `github due` (PLAN-STORY-988): it applies each due item with `github apply --item`, polls `due` each 60 seconds, and runs the full form only when `due` asks for it. An item with a board change is held in `.sofa/publish/held.json` until its Plan value changes; the new command `sofa-publish overwrite --writer <login> --actor <actor> ID KEY...` writes the Plan value over it. With an older Plan, `run` works as before. What you change: nothing; a tracker that runs `run` gets the queue form after the Plan update.

## 22.6.208

The Board planned line counts each story. A story with no Plan create event counts from the time the roadmap made it, and a done story counts in the scope no later than its done day (PLAN-STORY-993). Each story in the data has the new field `createdFrom`: `plan-new`, `generated`, `first-action` or `timeline-start`.

## 22.6.207

The forecast process of `sofa-board live-data` does not start 2 times, runs a job that arrives while it stops, and leaves no `.tmp` file after its time limit (PLAN-STORY-1007).

## 22.6.206

`sofa-publish base` and `sofa-publish step` stop: they exit 2 with `base and step are gone; use run (PLAN-STORY-983)`. The replacement is `sofa-publish run --writer <login> --actor <actor>`, which publishes Plan to the GitHub Project with no `SYNC` and no compare, and follows the outcome table of the tracker as code until an end (exit 0 done, 3 next tick, 1 blocked, 2 not started). The tracker now starts 1 `run` for a board round, and the orchestrator sends no `SYNC` for a Plan change (ADR-0045). What you change: after the update, give the tracker a fresh restart so that it reads the new role file; a script or a note that calls `base` or `step` must call `run`. Template version 26: the Plan line of the feature flow names `sofa-publish run`.

## 22.6.205

The new command `scripts/sofa-worktree add --repo <main folder> --branch <branch> [--path <path>]` does the 7 steps of station Rule 3 in 1 call, also in a session that is in another worktree, and prints the real path for `EnterWorktree` (PLAN-STORY-723). Station Rule 3 tells a session to run it, and to do the steps by hand only when the command is not in the skill folder.

## 22.6.202

The reviewer role file has a new section, "Ask the brains before you recommend". Before each recommendation that the spec does not give, also a fix that does not block, the reviewer runs `knowledge:ask`. It does not recommend a change that a page or a human decision disagrees with, it sends `BLOCKED · decision` when it thinks that the page is wrong, and it names the pages it used (or "knowledge:ask found no page") under each recommendation in the PR comment. `template.test.sh` checks the section (T1-T7) and checks `reviewer.md` for private data (T8). PLAN-STORY-684.

## 22.6.198

`dispatch.sh` no longer gives 2 sessions of a role the same name. A fresh start reads the line `Your store name is <name>.` of the start prompt. When `--role` and `--n` do not give that name, the script exits 2 and starts no session, and it stops no older session. Before, a start with no `--n` gave an extra session the name `<prefix>-<role>`, also when its prompt had the name `<prefix>-<role>-<n>`, and it could stop the live first session of the role.

New stop: a `dispatch.sh` run whose prompt names another store name than `--role` and `--n` give now exits 2, also with `--dry-run`. Run the command again with the `--n <number>` that the error line gives. A prompt with no store name line starts as before.

The numbers of the sessions of a role no longer only grow. `dispatch.sh --adlc docs/adlc.md --role <role> --free-name` prints the lowest name of the role that no live session and no open item has, and starts no session. `--count <k>` prints k different names for a start of k sessions. The orchestrator role file takes the name of each new session from it. Before, a new session took a number that no store row had, and the store keeps the row of each stopped session. No run that works today stops.

## 22.6.197

`sofa-board live-data` does not wait for the forecast. On a change of the forecast inputs it starts 1 background process (`sofa-board forecast-job`, a limit of 15 minutes) and shows the last forecast until the new one is ready (PLAN-STORY-943).

## 22.6.193

The planning reference says that a holder reads its claim again after a restart as itself, with `--actor agent:<station name>`, because Plan gives the token only to its holder (follow-up of PLAN-STORY-724).

## 22.6.191

Station Rule 4: after each `SendMessage`, a session reads the result, sends the message again 1 time when it is not a success or a delivery notice holds or refuses it, and else marks its row `message not delivered: ...` and writes the `VERDICT` or PR comment. The orchestrator status check reads those rows (PLAN-STORY-677).

## 22.6.188

The done line of the Board chart now counts the done stories that have only the Plan done date (`actual_end_date`), so it agrees with the done card (PLAN-STORY-837). The chart note names the number of done stories that have no date. The hour metrics, the forecast and `completedAt` do not change.

## 22.6.187

The Board forecast runs about 2.5 times faster on a roadmap of 1000 stories. The forecast is the same (PLAN-STORY-942).

## 22.6.185

The hitl daily digest lists only the decisions that a person can want to veto, as a Slack thread (PLAN-STORY-638, D-9065, D-9072, D-9073). It selects a decision with the level `middle` or `direction`, or with a subject from `sofa-state decision risky`, at most 20, and no vetoed row. The title message gives the count, the veto line and the chat watch line. The thread has 1 message for each area that has a decision (🧭 Product direction, 🛠️ Technical, 🔒 Security, 🔁 Process), each with a code block of numbered decisions, and 1 last message with the count of the other decisions and the command that lists them. Each sentence of context is escaped like the other hitl posts (`&amp;`, `&lt;`, `&gt;`, no run of 3 backquotes; issue 4215). The text follows the `doc-style` skill of the target repository, or a fallback. The Teams digest card uses the same selection, areas and numbers. No run that works today stops.

## 22.6.184

The merger keeps the approvals of a document PR whose new head only merges `main` (PLAN-STORY-646). The plugin ships the gate `scripts/merge-gates/merge-only` (`merge-only <work folder> <V> <H> <B_c>`: `SAME` exit 0, `DIFF (<cause>)` exit 1, `uncertain` exit 3, and `version`). For a PR with each file under `docs/` and none under `docs/product/` or `.github/workflows/`, the orchestrator sends a new head that only merges `origin/main` to the merger with the tag `merge-only head`. The merger merges H when the `VERDICT` head of each role gives `SAME` and the CI of H passes. Else it sends `BLOCKED · team` "PR <n>, head H needs a review", and the orchestrator sends H to the reviewer. The check helper runs `merge-only` from the plugin root, and the hook `merge-gate-guard` allows the gate folder of the plugin and refuses a file below it. A code PR or a test PR still gets a new `VERDICT` at each new head.

## 22.6.180

decision-judge reads each brain of the project on each decision, and checks each card before hitl (PLAN-STORY-635).

- Step 1 runs `knowledge:ask` on each decision, also when the asking role attached a result, and also for a `Decide`. It also runs the ask skill of each brain that the repository has (new table "Brains": `prd` → `product:ask`, `adr` → `architecture:ask`, `system-design` → `system-design:ask`, `ddd` → `business-domain:ask`). A brain that is not there gets 1 line `brain skipped: <skill>, <reason>` and does not stop the decision.
- New stop: when `knowledge:ask` fails, decision-judge sends `BLOCKED · team` with the output and does not decide. Fix the `knowledge:ask` failure (for example a missing `.claude/knowledge.json`), then send the question again.
- Step 2 reads the current roadmap item on each decision. The `decision log` summary ends with `pages: ...` and each `brain skipped:` line.
- New section "Each card": the decision list on each card, the owners from `sofa-people list --owns` on each `Ask`, and the full `Judge:` line (`band <band>` or `no table: <reason>`).

## 22.6.173

hitl asks 1 more question after an answer that states a rule: `Is this a rule for the team for later cards too? Reply yes or no.`, on the channel of the card. Only after a yes, hitl sends `RETRO` to the orchestrator, which routes it to the retro. The question is not a card and does not hold the `ANSWER` (PLAN-STORY-627, D-9049).

## 22.6.169

The merger runs 1 merge command for each head commit, and names the author and the branch in each `BLOCKED · team` for the author (STORY-501).

- New stop: when GitHub refuses a merge for the checks or the rules of `main`, the merger sends `BLOCKED · team` and runs no merge command again for that head, also in a later `TASK`. Before, it started again at step 1 one time and could run a second merge command for the same head. To go on, the author or a person makes a new head (for example a merge of `main`), and the orchestrator sends a new `TASK`.
- Step 4 names the refusals that are not for the author: a refusal text that names a check or a rule of `main` (a required status check, a required review, a branch protection rule, a ruleset, or a base branch policy). Each other refusal, also a refusal of no known kind, goes to the author.
- Step 4 records each refused head in the work order (`--waits-for 'refused <commit>'`), and step 1 reads the row `PR-<n>-merge` and stops for a refused head. A rate-limit response is not a refusal.
- Step 1 reads the head, the author (`.user.login`) and the head branch in 1 REST call. Each message for the author names `<author>` and `<branch>`.
- Step 2 runs the 2 fetches in 1 tool call (`git fetch origin main && git fetch origin pull/<n>/head`), checks the head of step 1 with `git cat-file -e`, and reads no `FETCH_HEAD`. Each tool call of step 2 goes alone in its message. "Update the branch of a PR" runs its commands in separate tool calls, in order, never in parallel.
- New live tier `onemerge` (`make itest TIER=onemerge`).

## 22.6.166

New option `sofa-plan --repo <main folder> --redact NAME <Plan command>` (PLAN-STORY-781, issue 3422). It prints the Plan output with no key `claim_token` at any depth, and writes the full output to `.sofa/redact/NAME` (file mode 0600, folder mode 0700) only when Plan exits 0. A failed Plan command keeps the earlier file. Output that is not JSON goes only to the file, with exit 2. Before the Plan call, it refuses with exit 2 a name that is not a plain file name, a file that git does not ignore, a main folder with no `.sofa` folder, a `.sofa/redact` that is a link or a file, and a `github` or `publication` command. `references/planning.md` names each place of the token and tells the stations to use `--redact`. No run that works today stops: without `--redact`, the wrapper works as before.

## 22.6.161

The merger has events and a timing report (PLAN-STORY-972). They are telemetry only: the merge lease, the gate results and the merge flow do not change.

- `sofa-state merge scan` reads the session logs of the merger and its check helpers, and appends each merge lease call, merge call, GitHub API call, helper start and end, gate call and compaction to the new table `merge_events`. The Stop hook runs it after each turn.
- `lease take`, `lease release`, `gate start` and `gate end` also append 1 event. A failed append prints 1 line to stderr and does not change the result of the command.
- `sofa-state merge events` prints the events, and `sofa-state merge report` gives the time of each merged PR, split into merge, integration, API wait, CI wait, helper run and queue wait. Its counts give the retries, the uncertain results, the pending ci-wait calls, the cache reuse (a gate pass of the merged head from before the last lease take or the last compaction of the merger), and the helper overlap. When the GitHub read of a merged PR fails, the note gives the cause.
- Operator step after the update: run `sofa-state merge scan --backfill` 1 time to read the older logs.

## 22.6.160

1 Plan entry of `installed_plugins.json` with no `installPath` no longer stops the Plan lookup: sofa skips the entry and uses the other entries of the file (PLAN-STORY-979). When the only Plan entries have no `installPath` and `claude plugin list --json` gives no `plan.py`, the error is now `the Plan plugin is missing; install it before start`, not `cannot read the installed Plan plugin registry`.

## 22.6.159

The Plan lookup finds a Plan plugin of the managed scope, in readiness, the Board and each Plan call (PLAN-STORY-971). When `installed_plugins.json` gives no `plan.py`, sofa also reads `claude plugin list --json` (30 seconds).

## 22.6.158

The `bg-watch` pin moves to the release of STORY-149 (`797d7cf`). There, bg-watch also reads the transcript of each session as a second source of the verdict. It does not restart a stuck session while its subagents or workflows still run: it shows the status "stuck, work running". No change for the user.

## 22.6.156

Sofa no longer uses jag (STORY-126). `/sofa:setup` step 4 does not install jag, and the cron line of the scheduler has no jag folder. An old cron line with a jag folder keeps working with no change. `/sofa:readiness` has no `jag` item and no `scheduler-path` item. The setup fix kind "Setup installs a program" is gone. The `bg-watch` pin moves to the release of STORY-125 (`81d72fb`), where bg-watch decides with its own stuck rule and writes `check-log.jsonl`. New stop: the auto mode rules of the `bg-watch` launcher no longer allow the removal of old files in `~/.claude/bg-watch/jag-input`. Old `jag-log.jsonl` and `jag-input/` files stay on the machine; remove them yourself when you no longer need them.

## 22.6.155

A session that `dispatch.sh` starts, except a merger session, gets 72 deny rules of a forced push, not 68 (PLAN-STORY-976). New stop: each use of `git send-pack` and `git http-push` stops with a permission refusal, directly after `git` and after a git option (for example `git -C <path> send-pack ...`). To pass, push with `git push`. No role runs these commands.

New over-deny: a command that starts with `git` and a git option and has the word `send-pack` or `http-push` and then a space in its text, for example `git -C <path> commit -m "... send-pack ..."`. To pass, run `git commit` with no git option, or write the message in a file or a here-document.

`references/auto-mode.md` names 3 more known-gap classes of the deny rules: the push plumbing commands (closed by the new rules), a git that the command does not start with the bare word `git` (the removed wrappers and a leading assignment are denied; the other forms stay open), and one more git environment variable that carries `-c` values (open).

## 22.6.154

### Changed

- hitl, requests and monitoring keep their open work in the state store, and a fresh session continues it: the new read `sofa-state open-work` (STORY-490). Each of the 3 role files has the section "Open work in the store": the interjection key of hitl, the work order `requests.request-<request id>` and the key `requests.people.last` of requests, and the work order `FEATURE-<n>-release` and the keys `monitoring.watch.`, `monitoring.ask.` and `monitoring.sent.` of monitoring. Station step 3 lets monitoring continue its own left-over `-release` rows.

## 22.6.153

`metrics --sides` counts the code-quality and verifier checks of a side, and puts a job that names 2 PRs in no side (PLAN-STORY-773, PLAN-STORY-774).

- A `PR-<n>-code-quality` or `PR-<n>-verifier` work order of a PR of a side is now a review work order: its calls count in `usd` and `calls`, and an open one holds the end of the side. The end of a closed side with such a work order can now come later.
- Rule 6 of the station skill names the kind word of each check of a PR: `review`, `verify`, `verifier`, `quality`, `code-quality`, `security`, `merge`. The domain review of a spec PR uses `domain-review`. A test ties the rule to the list of `sofa-state`.
- A job that names 2 or more PRs (`PR-41-42-merge`, `PR-41-and-42-merge`, `PR 41 and 42 review`) now goes to no side, as the 21.1.0 entry says. Before, its calls went to the phase `after` of the side of the first PR.

## 22.6.152

A session that `dispatch.sh` starts, except a merger session, gets 68 deny rules of a forced push, not 62 (PLAN-STORY-728, security issue 3271). These forms now stop with a permission refusal:

- `git push --mirror` and each abbreviation (`--mirr`, `--m`), also after other words and after a git option. To push a branch, name it: `git push origin <branch>`.
- A `+` refspec in a git option value of `remote.<name>.push`, for example `git -c remote.origin.push=+<ref> push origin`, also after `git -C <path>`.
- A git option value of `remote.<name>.mirror`, for example `git -c remote.origin.mirror=true push origin`.

2 new over-denies, each with the form that passes:

- A command that starts with `git` and a git option and has ` push ` and then ` --m` in its text, for example `git -C <path> commit -m "... push --mirror ..."`. Write the message in a file or a here-document, or run `git commit` with no git option.
- A command that starts with `git` and a git option and has `remote.<name>.mirror` or `remote.<name>.push=+` in its text, for example `git -C <path> config --get remote.<name>.mirror`. Run `git config` or `git commit` with no git option from the folder of the repository, or write the message in a file or a here-document.

An alias (`git -c alias.p='push -f' p ...`) stays a gap. `references/auto-mode.md` names the other gaps.

## 22.6.151

- `/sofa:setup` asks whether to keep an embedded Plan store or configure local server mode, including on a ready repository. It checks the prerequisites, asks before the move, and verifies the selected store afterward. An existing server store keeps its form. Legacy Product and publication-only setup stay unchanged.
- Choosing server mode needs a stopped team, dolt 2.2.0, `lsof`, disk space for the move, and a trusted operator machine. Declining keeps embedded mode and changes no store.

## 22.6.149

`sofa-board serve` shows its first page at once on a large roadmap, and the forecast follows when its run ends (PLAN-STORY-839). Until then the forecast part of the page says that the forecast is running. A Plan change reaches the open page while a forecast runs.

## 22.6.148

The cost of each call uses the price of its mode, and the cost card tells the age of the price table (PLAN-STORY-670).

- `usage scan` keeps `speed` and `inference_geo` of each call. A `fast` call costs `fast_factor` times the price of its model, and a `us` call costs `prices.us_inference_factor` times (default 1.1). A fast call of a model with no `fast_factor`, or an unknown value, is unpriced, never at the standard price.
- Calls scanned before this version have no `speed` and no `inference_geo`, so they keep the standard global price. Their cost is a lower limit when they were fast or US-only calls.
- `sofa-prices fetch` reads the fast mode prices and the data residency multiplier of the pricing page. `--write` writes `fast_factor` and `us_inference_factor`.
- The key `cost` of the snapshot gives `scope`, `prices_state` (`current`, `stale` or `not checked`), `prices_age_d`, `prices_max_age_d` and, for each period, `missing_logs`.
- `snapshot take` prints a stderr warning for a stale table, for a table with no check date, and for each model with unpriced calls. It still exits 0.
- The cost card and the brief show the stale or not checked line, the missing subagent logs and the scope.
- `metrics --sides` counts a call that it cannot price (a fast call of a model with no `fast_factor`, an unknown `speed` or `inference_geo`) as an unpriced call, and a US-only call uses `prices.us_inference_factor`.
- What you change: update the plugin on each station before you run `sofa-prices fetch --write`. An older `sofa-state` refuses a model with the new key `fast_factor` (`floor check` exits 1, and the snapshot drops the price).

## 22.6.146

A repeated store step writes 1 time (PLAN-STORY-680). `sofa-state message log` and `item trip` take `--request K`: a second call with K writes nothing, and a call with K and other values exits 2 and writes nothing. The new form `item close --id W --state done|cancelled|waiting --session N --type TYPE --to NAME --subject S` writes the state of W and the message header in 1 transaction. `item close --pr N` works as before. `prune` also removes old request keys. The station rules use `--request <msg_id>` and `item close`.

## 22.6.144

`sofa-state decision floor --from-tags` is removed (exit 2), with its local git read of the old block tags (PLAN-STORY-679). To keep the ids of a store of sofa 11 above its old blocks, run `sofa-state decision floor --set N`, with N the end of the highest block (1000K + 999). No decision id changes, and no key or tag is deleted.

## 22.6.143

After `/sofa:board live artifact stop`, the next live artifact gets the first Board at once (PLAN-STORY-881).

- `live artifact stop` clears `board.live.url`, then `board.live.versions`. Before, the saved versions stayed, so the first `board-writer` tick could write nothing for up to 30 minutes when the Board did not change.
- `board-writer` runs `live-data` with no `--since` when `board.live.versions` is empty or not set.

## 22.6.142

`sofa-state interaction void` refuses 2 more kinds of `--reason` (PLAN-STORY-623).

- A reason with more than 200 characters after the strip exits 2 with `--reason has more than 200 characters`, and writes no row.
- A reason that holds a value of the snapshot guard (a session id, a path, a person login or a machine value, in any letter case) exits 2 with the kind of the value, never the value, and writes no row.
- What you do after a refusal: write a shorter reason, with other words and no private value, and run the command again.
- The help of `--reason` gives the limit and says that the reason holds no personal value and no token.

## 22.6.140

HITL cards use the Context-first layout, with code blocks for Slack options.

- The default card has a sender/topic header, quoted context with facts and verified links, the question, a rule scope when needed, and options with pros and cons.
- Each Slack option is 1 message with a literal code block around its name, description, pros, and cons. Bold markup stays outside the code block. Context links stay clickable, and the recommended option keeps its mark.
- Owner mentions, the answer line, reactions, and closure rules stay unchanged. Other channels keep their own rendering.
- Template version 25 adds migration guidance for existing factories. It keeps repository overrides and reports layout differences.

## 22.6.139

`dispatch.sh --resume` refuses a session with no App env when the store has the GitHub App values (STORY-386).

- On a resume, `dispatch.sh` runs `sofa-github settings` for its exit code. With App values, `sofa_resume.py check --need-app` reads the saved settings of the session in its Claude Code job file (`~/.claude/jobs/<job id>/state.json`).
- Stop: `dispatch.sh --resume` exits 6 and starts no session when the store has the App values and the saved settings of the session have no App env or cannot be read. What you change: give the session a fresh start (`dispatch.sh` with no `--resume`, or `sofa:start` for the team).
- Stop: `dispatch.sh --resume` exits 2 when `sofa-github settings` fails (a broken App setup), also when the session still runs, as a fresh start does. What you change: fix the App setup with `/sofa:setup` step 5.5.

## 22.6.138

`sofa-board live-data` keeps the PRs that it read (PLAN-STORY-878).

- `live-data` keeps the PRs that it read in `.sofa/board-live-prs.json` (mode 600), so a later run reads only the changed PRs (about 1.4 seconds, not about 13 seconds, on this repository).
- The file is only a cache: a missing or bad file gives a full read, and a failed read does not change the file.

## 22.6.137

The Board reads the Plan links in both forms (PLAN-STORY-836).

- A link of Plan can be a bare id or the path of the item (`/stories/S-1.md`). The Board reads both forms, so each story counts under its milestone and each block reaches the forecast.
- A story with no feature in its milestone shows in the lane "no feature in this milestone" of the stories view.

## 22.6.136

A landed PR closes its open work orders (STORY-510).

- New `sofa-state item close --pr <n>`: when PR `<n>` is on `origin/main`, it closes each open work order of the PR. A row with a branch goes to `merged`, another row goes to `done`. The history row has the cause `pr-close`. A PR that is not on `origin/main` exits 2 with the fix (`git fetch origin main`).
- New `sofa-state item sweep`, and `snapshot take` sweeps too: each PR on `origin/main` closes its open work orders, with the cause `pr-sweep`. A reopen, or a row made after the landed time, stays open. A roadmap row stays. A locked store gives 1 line and closes no row.
- A `done` on a row that the close of its PR made `merged` keeps `merged`, and `item set` says so on stderr.
- The merger runs `item close --pr <n>` after its own `merged` row. Station Rule 3 and Rule 6 say that the close of a PR can close the row of the author first.
- The floor draws 1 merged mark for each PR.
- Stop: an open work order whose PR is on `origin/main` closes at the next `snapshot take`. To keep work on it, set it again with `--reopen`.

## 22.6.135

A self-logged decision on a risky subject goes to decision-judge before the PR opens (STORY-226, D-10453).

- `sofa-state decision log` prints a warning on stderr when `--summary` names a risky subject: an ADR, a tool grant, a permission, a secret or a key, a licence, or security. The exit code and stdout do not change. `--by decision-judge` and `--by hitl` get no warning, and `--by architect` gets none for an ADR only.
- New leaf `sofa-state decision risky --id <D-id>`: it prints the risky subjects of a stored row, or nothing.
- Station Rule 7: on the warning, the role sends 1 `BLOCKED · decision` for its PR before the PR opens, and writes `· judge <D-id>` on the line of the row, or `· cite only: <reason>` when the decision only names the subject.
- New stop: the reviewer gives `VERDICT: CHANGES` for a line of `## Autonomous decisions` whose row names a risky subject and has no `· judge <D-id>` and no `· cite only: <reason>`. To pass, the author sends the row to decision-judge and adds the judge D-id, or adds a `cite only` reason.

## 22.6.134

The env keys of a team session are a contract (STORY-423).

- New reference file `references/team-session-env.md`. It names `SOFA_SESSION_NAME`, `SOFA_GITHUB_APP` and `SOFA_STATE_DB`, the code that sets each key, and the readers (today `ux-hci-design` `verify`). A rename or a removal of a key is a change for each reader in the same PR. The repository test `tests/test_team_session_env_keys.py` checks it.
- What you change: nothing.

## 22.6.133

A held work order names what it waits for (STORY-511).

- `sofa-state item set` refuses `--state waiting` or `--state blocked` on a work order with no `waits_for` after the write: exit 2 with `item <id>: --state <state> needs --waits-for <what it waits for> (owner rule 7); no change`. A stored text passes. A roadmap row and a write with no `--state` are not checked.
- The snapshot has the field `items[].waits_for` for a work order in `waiting` or `blocked`: 1 line, with each link, path and private value of the guard `[hidden]`, cut to 120 characters. It is null for each other row.
- The floor shows the reason after what a held work order waits for, for example `waits for a person: the answer of card X`, in the `HELD` list, the station view and the work order view.
- Station Rule 5, the merger and the chores role text give `--waits-for` with `blocked`.
- Stop: a session that sets a work order `waiting` or `blocked` with no reason now gets exit 2. Give `--waits-for <text>`.

## 22.6.132

The merger runs the `Build` command of a PR check with no GitHub credential (STORY-500, issue 2157).

- New script `scripts/sofa-no-token`. It runs 1 command with no token variable, no `GIT_CONFIG_*` value, no `github-shim` on `PATH`, no login of the real `gh`, no git credential helper and no SSH.
- Step 2 and "Update the branch of a PR" of `references/roles/merger.md` run the `Build` command through it.
- New stop: a merger check that used the network to GitHub, or a token of the env, now fails. What you change: the author fixes the check so that it runs with no GitHub credential, as in CI.

## 22.6.131

### Added

- Revision 2 of the floor configuration `.claude/sofa-floor.json` (PLAN-STORY-667, ADR-0040). `schema_version` 2 adds the required rule set `baseline`: `region`, the 21 benchmark parameters of CONSTRAINT-05 (each with `low`, `typical`, `high`, `unit`, `label`, `source` and `quality`), and the FTE line items `people` of both teams. `prices` gets `prices_max_age_d` (1 to 365, default 30).
- `sofa-state floor migrate` prints the revision 2 form of a revision 1 file, with the template `baseline`. A template line keeps the `share` of the old line with the same role. A `baseline.people` share has at most 1 decimal, as in `prices.people`. `--write` replaces the file only after the strict reader checks it. A stderr line gives the count of the old people rows that differ from the template.
- `floor init` proposes revision 2. The snapshot adds `rules.baseline`; its own `schema_version` stays 1. The people cost of the factory comes from the `factory` line items of `baseline` (pay × loaded multiplier × region ratio ÷ productive hours).
- `sofa:readiness` shows `floor-config` `ok` for a revision 1 file, with the note `revision 1; sofa-state floor migrate gives revision 2`.

### Changed

- A revision 2 file refuses `prices.people` and `prices.weekly_hours`: move them to `baseline.people` and `baseline.parameters.weekly_hours`. A revision 1 file reads as before, with the same digest. A file with `schema_version` over 2 stops with `schema_version is newer than this plugin reads; update the sofa plugin`.
- Upgrade order: a plugin before 22.6.131 stops on a revision 2 file (`schema_version is not 1`). First update the sofa plugin on each station of the factory. Then run `sofa-state floor migrate --write` in a worktree, and merge the file in a PR.
- `floor migrate --write` and `floor init --write` write through a temporary file with a random name (`mkstemp`), and the new file keeps the mode of the old file.

## 22.6.130

The usage scan records each advisor call, and the cost counts it at the full input price (PLAN-STORY-822).

- An advisor call is an entry of type `advisor_message` in `message.usage.iterations` of a log line. The top-level usage of the line leaves it out, so before this version `usage_calls`, `metrics --sides` and the key `cost` had no advisor token. Now `usage scan` writes 1 row of `usage_calls` for each advisor entry, with the key `<message id>#advisor-<n>`, the model of the entry, and the session, work order, job and time of its parent call.
- An advisor row has all its input tokens in `input` and 0 in the cache columns, so its cost is the full input price of the advisor model. An advisor model with no price is unpriced (`unpriced_calls`, `coverage: incomplete`), never 0 USD.
- The back-fill of the old logs now also writes their advisor rows. The second output line of the scan changes from `usage scan: <k> logs wait for the start back-fill` to `usage scan: <k> logs wait for the back-fill`.
- One-time step after the update: for each name of `sofa-state session list --json`, run `SOFA_BACKFILL_SECONDS=600 sofa-state usage scan --name <name>` until it prints no second line. Then `metrics --sides` and the key `cost` count the advisor calls of the old logs. A log that is deleted before its back-fill cannot give its advisor calls.
- No run stops.

## 22.6.129

### Fixed

- `merge-gate-ci-wait` ends each call within 60 s and prints `uncertain: … start ci-wait again` while `ci-required` is pending, and refuses an H that is not the HEAD of the work folder (PLAN-STORY-920). Before, a pending CI moved the helper call to the background after 120 s, and the merger got no `ci-wait` line. The merger starts `ci-wait` again in a later pass for up to 30 minutes.

## 22.6.128

### Fixed

- `sofa-state metrics --story <id>` never gives a negative `cycle_hours`. For a released story, only the work orders that start at or before `released_at` count for `picked_up_at`. When each of them starts after the release, `picked_up_at` and `cycle_hours` are null. `cycle_hours` is null when the chosen `picked_up_at` is null or after `released_at`, on the parsed times; equal times give 0.0. When no work order has a `picked_up_at`, the roadmap row gives it, as before. `sofa:maturity` leaves a null `cycle_hours` out of the median and names the number of stories that it left out (STORY-530, issue 2365).

## 22.6.127

### Changed

- The `wrapup` factory skill moves to `ai-advanced-futures/cc-plugins` at `536d04f7621e7eb2242bdb00456eae30c0d75e80` (STORY-418, D-10706). Its `allowed-tools` grants Bash only for the git commands of its steps and its 2 scripts, in place of `Bash(*)`. `/sofa:setup` installs the new pin. A machine with a personal copy in `~/.claude/skills/wrapup` keeps the old text until the person moves that copy away (D-10711).

## 22.6.126

Step 6 of `/sofa:handoff` names the operation that restores the Plan store: Plan `restore`, which the `plan:setup` skill runs. A test checks that the handoff and the restore steps of `references/planning.md` name Plan `restore` and have no `bd bootstrap` step (PLAN-STORY-882).

## 22.6.125

### Changed

- A `RELOAD` merges `main` only when the branch has a conflict with `main`, or when a `TASK` tells the station to. The planner writes each Plan criterion: a specifier sends a new Done when text to the orchestrator (template version 24).

## 22.6.124

`session upsert` refuses a session id that does not have the form of a session id (STORY-46).

- `sofa-state session upsert` exits 2 and writes no row when `--id` is not empty and does not have the form of a session id. The error names station step 3 and `$CLAUDE_CODE_SESSION_ID`, and does not print the value. An empty `--id` keeps the stored id of a name that has one, as before.
- `sofa-state session upsert` exits 2 and writes no row for an empty `--id` when the name has no stored id. The new option `--no-id` writes a row with no session id. `MIGRATION.md` step 11 copies each session with `--no-id`.
- Station step 3 says: do not print the environment or a variable that can hold a secret to find the id. It names both refusals.
- A new stop: a script or a person that gives a name, a number or another text as `--id` gets exit 2 in place of a row. An empty `--id` for a name with no stored id, and an upsert with no `--id` and no `--no-id`, also get exit 2. Give `--id "$CLAUDE_CODE_SESSION_ID"`, `--id ""` to keep the stored id, or `--no-id` for a row with no session id.

## 22.6.123

Each `VERDICT` comment names the head commit that it checked (PLAN-STORY-645).

- reviewer, verifier, security, code-quality and business-domain give 1 comment form of 3 lines: `VERDICT: APPROVE` or `VERDICT: CHANGES`, `Role: <role>`, and `Head: <the full commit of 40 hex characters>`. The role reads the head by REST when it starts the check.
- A new head gets a new `VERDICT` comment. A role does not edit an old one.
- The PR post of the reviewer keeps `Attention:` and `Focus:` after the `Head:` line.
- No new stop: the merger reads a `Head:` line as before, and a comment with no `Head:` line does not stop a merge.

## 22.6.120

hitl acks write the github login, and no writer makes a key private, so `snapshot take` works on the real store again (PLAN-STORY-922, issue 3910).

- New stop: `ask ack`, `recommend decide` and `chore done` refuse `--by human:<x>` with exit 2 when `x` is not the `github` field of a person of `sofa-people list --json`, and when the main folder has no person page with a `github` field. Give the `github` field, never the slug or the name. `chore done --by <role>` does not change.
- New stop: `ask ack`, `recommend decide`, `chore done`, `decision log`, `interaction log` and `item set --waits-on` refuse a `human:` login that is in a live item id or session name, with exit 2. The message gives the count, not the value.
- New stop: `item set` refuses a new id, and `session upsert` a new name, that holds a private value of the snapshot guard, with exit 2. The writers that name a new key also refuse it: `session heartbeat`, `session colour`, `session upsert --item`, `item set --session`, `item trip --id`, `queue set` ITEM, `chore open --item`, and the `--story` of `decision log`, `ask open` and `interaction log`. Give another id or name. An existing row still changes and closes.
- New leaf: `sofa-state snapshot fix-logins [--dry-run]` changes `human:<slug>` to `human:<github>` in the login columns, after 1 copy of the store. It prints counts only.
- Fix step for a team (the operator, in their own terminal): run `claude plugin update sofa@cc-plugins --scope project`, then `sofa-state snapshot fix-logins --dry-run`, then `sofa-state snapshot fix-logins`, then `sofa-state snapshot take`, which exits 0.
- The roles hitl and chores give the `github` field, and send `BLOCKED · team` when a write exits 2.

## 22.6.113

### Fixed

- `sofa-state metrics --sides`: the end of a side (`ended_at`) is now the last close of its work orders in `item_history`, not the largest `updated_at`. A later row in the same closed state, or a change from 1 closed state to another (for example `done` to `superseded`), no longer moves `ended_at`, `hours`, `hours_to_approval`, `held_hours` or `calls_after_end`. A closed work order with no history row keeps its `updated_at` (PLAN-STORY-771).
- `sofa-state metrics --sides`: the `audit` of a side keeps 1 result for each PR and role. **The JSON key changes** from `<role>` to `PR-<n>.<role>`, and the text line from `  audit <role>: ...` to `  audit PR-<n> <role>: ...`. A reader of the old key must change. The `defects` of a side, `review_defects` and `hitl_wait_hours` also count the `defect` rows and the asks filed under each build PR of the story (`PR-<n>`, exact match, voided rows left out). This also changes `review_defects` of plain `metrics` (PLAN-STORY-772). No run stops.

## 22.6.111

The people lines of the floor configuration (`prices.people`) get a strict check and the source of each rate (floor config PR 1, gaps G1, G2, G4, G5 and G6, 2026-12-05).

- `sofa-state floor check` now checks the rule set `prices`: `checked_at`, `weekly_hours`, each line of `models` and each line of `people`. It refuses the first bad value with exit 1, and names the key, the item (counted from 1) and the rule, with no value of the file. Before, a bad person line passed the check and the snapshot dropped it with no message. The snapshot keeps its scrub: it drops a bad line and counts it in `nulled`.
- A person line has the optional keys `basis` (`contract`, `salary` or `loaded`), `as_of`, `rate_low`, `rate_high`, `source` (an https URL with no user, query or fragment) and `weekly_hours` (the hours of this line, in place of `prices.weekly_hours`). The snapshot keeps them.
- `share` takes at most 1 decimal (for example 2.5). The share field of the cost card has the step 0.1.
- Each line of the snapshot key `cost.people` adds `year_rate_usd` (rate x hours x 52), and `week_usd` uses the hours of the line. The cost card shows the rate with its basis, range and date, and the year rate.
- The form of the live page goes from 3 to 4, so the next floor write publishes the page again 1 time with the new page script (`data-hours`).
- Setup step 5.7, item 5, asks for each value of a person line and runs `floor check`. `scripts/reference.md` gives the form of each key of `prices`.

## 22.6.110

### Changed

- The Forecast tab of the Board now says what the forecast is, for engineering managers who know Monte Carlo: a note under the chart says that it is a Monte Carlo simulation (300 runs for each setting), that each story's duration is drawn at random, with replacement, from the stories closed between 2 dates (the count, the first claim day, the last completion day and the days of history; all closed stories are used, none is dropped for age), that specs merge at the daily rate seen since the first spec, that the line is the median (P50) and the band is P15 to P85, and that nothing is fitted. The data holds the same facts as `forecast.history` (`stories`, `from`, `to`, `days`, `specFrom`), in the time zone of `.claude/sofa-board.json`. The simulation and its cache key do not change. No run stops.

## 22.6.109

### Fixed

- `/sofa:board live artifact refresh` now works in a normal Claude Code session. It needed an `ArtifactData` tool that no session has, so the first page was created and never refreshed. The live artifact is now published from files: `refresh` runs `sofa-board live-data` and sends `data.json` from disk with the `publish_files` tool of the claude-artifacts server, so the 500 KB of data costs no token. The page (adapter `artifact`) reads `data.json` and `live.json` beside it each 30 seconds, so an open page follows a refresh with no reload (the spike of 2026-12-06 showed this). `sofa-board live-stop` writes `live.json`, and `live artifact stop` publishes it, so the page says that it is not live since the stop. `live-shell --rules`, the `snapshot` adapter and the parts of the old design are removed.
- A page that an earlier version created reads `board/state` and shows "Waiting for the first Board". The next `/sofa:board live artifact refresh` replaces it, because each refresh publishes the page file (`index.html`) and `data.json` together. The link stays the same.

## 22.6.108

### Added

- `sofa-github git commit|push|fetch|pull|merge|ls-remote` runs the real git as the App (STORY-384). A session with no App env (for example a resumed session) commits and pushes as `<slug>[bot]` with this 1 command. The command drops the inherited git env (each `GIT_CONFIG_*` value, the helpers, the ssh and proxy programs and the person identity) and sets the same git values as `settings`, so the token comes only from `sofa-github credential get`.
- The command refuses (exit 2) an option before the subcommand, each other subcommand, `GIT_DIR` or `GIT_WORK_TREE` in the env, and the options that change the program or the identity: `push --receive-pack` and `--exec`, `--upload-pack` of `fetch`, `pull` and `ls-remote`, `ls-remote --exec` and `-u`, `commit --author` and `--no-reset-author`, `pull --rebase` and `-r`, and a `merge` or `pull` strategy that is not built into git. It also refuses a prefix of each refused long option, and a refused letter in a group of short options. To run one of these forms, use plain git in a session that has the App env.
- `commit --amend`, `-C` and `-c` through the command get `--reset-author`, and `pull` gets `--no-rebase`, so no commit keeps an older author.

## 22.6.96

### Changed

- A new station now reads `ANTHROPIC_DEFAULT_<FAMILY>_MODEL`. When the Model cell of the role row is a family model (the alias `opus`, `sonnet`, `haiku` or `fable`, or a full ID `claude-<family>-<n>[-<n>...]`), `dispatch.sh` gives `--model` the value of that variable. An unset, empty or only-spaces variable keeps the row model, and each other model stays as it is. `--dry-run` prints the row model and 1 stderr line that names the variable, never its value. A resume does not change: it passes no model.

## 22.6.95

### Changed

- The orchestrator role file has the steps of `PAUSE now` (`/sofa:pause --now`, PLAN-STORY-877). The orchestrator sets `team.state` to `paused` before the first stop, so the status check restarts no session. It keeps hitl, requests, monitoring, chat-connector and board-writer live, holds each message for a stopped session until `RESUME`, and reports each session as `stopped`, `stopped mid-turn`, `not stopped`, `not stopped: busy` or `already stopped`. `commands/pause.md` points to these steps.

## 22.6.94

The live floor page shows the row of an old snapshot by itself (PLAN-STORY-785).

- The page of the live artifact (`/sofa:floor live artifact`) now shows the caution row "The snapshot is ... old" when the snapshot is older than `health.snapshot_max_age_seconds` plus 30 minutes (1 idle tick of hitl). The page script shows the row with no new write, so the row also comes when hitl stops. The page does not dim the figures. The other views keep the row at the limit.
- The form of the page goes from 2 to 3, so the next floor write publishes the page again 1 time after the update.

## 22.6.93

No session asks a person in its own session (PLAN-STORY-704).

- Station Rule 4 has a new paragraph, "No question in your own session". Each role except hitl, requests and chores sends each item that needs a person out of its session in the same turn, as a `BLOCKED` to the orchestrator: a decision goes to decision-judge and then to a hitl card, and a user step goes to chores. The text at the end of a turn is a short status with no question. The answer to a person who writes in the session stays in the session.
- The orchestrator and decision-judge role files name the rule. The orchestrator sends an item of its own to decision-judge or chores, never straight to hitl.
- The retro gets what to change from the `RETRO` message. It sends the question "also an issue for the `sofa` plugin?" as a `BLOCKED · decision` card with the full issue text, not with `AskUserQuestion`. The card is human only (ADR-0003, decision 7): decision-judge never decides it, and the person answers on the hitl card, not in the retro session. A "keep" answer closes the work order with no issue.
- No run stops.

## 22.6.92

### Fixed

- Use `AskUserQuestion` for interactive setup and launcher questions. A missing login uses **Other**, **no GitHub login**, or **Skip this person**, not a chat prompt. Slack, Teams, and stored team questions keep their asynchronous delivery.

## 22.6.91

A fix of the hook `merge-gate-guard` (verifier-2, PR 3825).

- The hook opened the store with `mode=ro`. On some SQLite builds (macOS `/usr/bin/python3`, SQLite 3.54), a read-only open of a WAL store with no `-wal` and `-shm` files fails with "unable to open database file". The hook then refused each tool call of each subagent in the repository, also when no process held the merge lease. Now the hook opens the store with `mode=rw`. It still makes no store, and it still refuses a subagent call when the store cannot be opened or read.

## 22.6.90

The live proof of the parallel merge gates (PLAN-STORY-898, spec PLAN-STORY-894).

- The merger role text: the coordinator can start a new check helper while an older helper runs in the background. Before, it waited for each helper.
- The merger role text: after each run of the base-dependent gates, the coordinator fetches `main` again. When `main` moved during the run, it runs the gates again with the new base.
- A live fixture run proves the change: 4 PRs, helpers in parallel, merges 1 at a time in ready-first order, a rerun after a push of another writer, and a resumed copy of the session that cannot take the lease (exit 3).

## 22.6.89

The check helper, its hook and the gate scripts of the merger (PLAN-STORY-897, spec PLAN-STORY-894).

- New skill `merge-gate-check`: the check helper. It runs the head-only gate scripts of 1 PR in a forked background session and returns 1 JSON line for each gate. It has no free `Bash`.
- New `PreToolUse` hook `merge-gate-guard` (switch `CC_PLUGINS_SOFA_MERGE_GATE_GUARD_ENABLED`). For a subagent of a process that took the merge lease, it allows only 1 gate script with plain arguments, and refuses each other call with exit 2. It acts on no other session.
- New script `merge-gate-ci-wait`: waits for `ci-required` at a head with REST `GET` only.
- The merger role text: the coordinator loop, the helper start, the final validation, `lease release` at a stop, and a brain question in an `ASK` to the orchestrator.
- `sofa-state gate end` does not check the merge lease. The guards are the hook and the `lease check` before the merge command.
- No change to a current run until the merger role text of the repository starts the helpers.

## 22.6.88

The gate results and the merge lease of the merger in `sofa-state` (PLAN-STORY-896, ADR-0038, D-10393).

- New commands `lease take|renew|check|release|show`: 1 merge lease for the merges. The holder is the first `claude` process above the call (its process ID and start time), so a resumed copy of a session cannot use the merge lease of the old process. `lease take` exits 3 when another live process holds a merge lease that did not expire.
- New commands `gate start|end|get`: 1 row for each PR, head, gate, inputs and script version. `gate get` exits 0 only for an ended pass of the same key. A started row of a gone holder or of an older generation is `unfinished`, never a pass. `gate end` refuses a row of another holder.
- `lease release` keeps the holder and its row of `merge_lease_holders`. `lease take` removes only the rows of gone processes.
- `prune` also removes gate results older than 14 days.
- No change to a current run: no role or skill calls the new commands yet.

## 22.6.87

After a fresh restart, chores, hitl and requests keep following up their `waiting` rows (PLAN-STORY-857).

- Station step 3: chores, hitl and requests write each left-over `waiting` row again with no `--waits-for`, and do not name it on the `left over:` line.
- hitl posts the open cards with no answer once a day in Slack, with a link to each card ("Open cards with no answer").
- chores keeps the full text of each user step (`chores.text.<chore id>`), gives each open step again at its start, and reminds the person of each open step after the re-ping time.
- The orchestrator "Follow-up check" sends chores 1 follow-up `TASK` in each re-ping time, and starts chores when it does not run.
- New command `sofa-slack link --ts TS` (`chat.getPermalink`, no new scope).
- Template version 23: the section 1 row `Re-ping time` (`24h`), with the step `22 → 23` in `MIGRATION.md`.
- Tests: `tests/template.test.sh`, `tests/sofa-state.test.sh` (`restartwait`), `tests/sofa-slack.test.sh` (`link`), `tests/integration/test_app_post.py`.

## 22.6.86

- A first start of `slack-listen` (no listen mark) spools 1 `gap` line with `from` `null`, so the chat-connector asks hitl for a recheck of each open Slack card (PLAN-STORY-722).
- hitl: a read at the start of a watch is never its base. Before each start of a watch, hitl reads the current reactions and replies of each open card.
- `sofa-slack reactions` names the `ts` of the message on each line, and a message with no reaction gives 1 line with `name` null and `count` 0. hitl reads 1 option message in each Bash call and takes the option from the `ts` (D-10006): before, an option with no reaction printed nothing, and hitl could send the `ANSWER` for the wrong option.
- Template version 22: section 7 of `docs/adlc.md` gets the paragraph of the start read. `/sofa:start` applies the step `21 → 22` of `MIGRATION.md`.

## 22.6.85

The mod of sofa no longer uses classic hooks. On a machine with managed settings, `cc-plugin-sec-default` skips each `classic.*` hook of a user-tier plugin, so the colour, the start upsert and the heartbeat did not run.

- `hooks/register.tsx` has no `classic.SessionStart` and no `classic.Stop` hook. In `session.start`, after `next(e)`, the mod reads the name with `$.env.get('SOFA_SESSION_NAME')`. For a team member it keeps the name in the session atom, runs `sofa-state session upsert` with the id of `$.session.id()`, runs `/color`, and then runs `sofa-state session colour`. It does not await these calls.
- A new `turn.complete` hook sends the heartbeat with the saved name. It acts only when `e.agentId` is not set, so a subagent turn sends none.
- With no `SOFA_SESSION_NAME`, the `turn.complete` hook finds the name in `sofa-state session list --json` by `$.session.id()`.
- `scripts/dispatch.sh` adds `"SOFA_SESSION_NAME": "<name>"` to the `env` object of the `--settings` JSON of each fresh start, the orchestrator start of `sofa:start` included (it uses `dispatch.sh`). A `--resume` of `dispatch.sh` passes no `--settings`. Proven: a `claude -p --resume <id>` with no `--settings` does not keep the env of the first start. The resumed session has no `SOFA_SESSION_NAME`, `session.start` runs no `sofa-state` and no `/color`, and `turn.complete` finds the name by the session id in `sofa-state session list --json` and sends the heartbeat. The row keeps its id, `since` and colour from the first start. Not yet proven: the same for `claude --bg --resume`, the resume path of `dispatch.sh`.
- The token-usage scan of 15.5.0 runs from `turn.complete` after the heartbeat. A `turn.complete` event has no `session_id` and no `cwd`, so the scan takes the id from `$.session.id()` and the folder from `$.session.cwd()`, as the heartbeat does.
- The env of `--settings` goes to each child process, so a `claude -p` that a station starts also has `SOFA_SESSION_NAME`. The mod uses the env name only when the job file of this session, `<config folder>/jobs/<first 8 characters of the id>/state.json`, has the same name. Only the `claude --bg -n <name>` session has that file. A child `claude -p` (no job file) or a child `claude --bg` with another name runs no upsert, no `/color`, no heartbeat and no usage scan for the station. In a folder with a team, its `turn.complete` uses the store lookup by its own id, and that finds no row.
- `turn.complete` sends a heartbeat for the env name only when the name is a team session of the folder (the same check as `session.start`), so a session with another name makes no stray row in the store.
- `tests/hooks.test.ts` tests the 2 hooks, and `tests/dispatch.test.sh` checks the session name in the `--settings` env of each fresh start.
- No run stops. A session that dispatch started before this version has no `SOFA_SESSION_NAME`: its heartbeat uses the fallback, and it gets no colour until it starts again.

## 22.6.84

The live floor writes a floor above 1 `ArtifactData` batch (PLAN-STORY-784, D-10237, D-10238, D-10239, D-10240, D-10278).

- `/sofa:floor live artifact refresh` writes a floor above 1 `ArtifactData` batch: `live-data` also writes `batches.json`, the parts are `floor_parts/<text_digest>-<n>`, `floor/state` is last, and the write deletes the parts of other floors.
- `live-shell --out` prints the form of the page, and the first refresh after the update publishes the page again at the same link.
- **New stop:** when that publish stops (for example on the declaration check of PLAN-STORY-780), hitl writes no floor and tells the operator 1 time. The user runs `/sofa:floor live artifact` in a session that can publish the page. When the check of PLAN-STORY-780 fails after the publish, `floor.live.url` is empty and the page shows that it is not live: the next `/sofa:floor live artifact` gives a new link.

## 22.6.83

`sofa-board serve` shows a Plan change in about 20 seconds (before, 30 to 70 seconds) (PLAN-STORY-900). The new data is published at once with the last forecast, and the new forecast follows in a second update, about 35 seconds later. A change of a title, an owner or a pull request no longer runs the forecast again. `serve` reads GitHub in its own thread, so a slow GitHub read does not hold a Plan change. The default `refresh.server_s` is now 10 seconds; set it in an existing `.claude/sofa-board.json` to get the shorter wait. No run stops.

## 22.6.82

`sofa-board` finds a Plan install at the scope `project` or `local` (PLAN-STORY-899). Before, `sofa-board data`, `live-data` and `serve` stopped with "the Plan plugin is missing" when Plan was not installed at the scope `user` and `SOFA_PLAN_ROOT` was not set.

## 22.6.81

The floor page closes 4 differences from the prototype. In the header, the period control comes first, and the replay and the needs button are under it. Each stream card has 1 disclosure: the next step and the normal ranges are in it, and the stall words are on the warn line of the card. The live page shows the latest 6 hand-offs above the bays, with the time, the type and the 2 roles, and no subject. A tile shows the worst open work order of its session, not the first one. No run stops.

## 22.6.80

The page copy of the floor snapshot gives the left-out count of each state (PLAN-STORY-736). The key `page_copy` has the new key `left_out_by_state`: `{"roadmap_rows": {STATE: N}, "work_orders": {STATE: N}}`. The kept merged and released work orders plus `work_orders.merged` give the merged count of the page, so a reader can check the page against its block. `items_left_out` and `rule` do not change. No run stops.

## 22.6.79

A fresh start of a role now stops each older live session of the same store name before it starts the new one (PLAN-STORY-768). `dispatch.sh` with no `--resume` reads the full session ids of the name with the new command `sofa-state session ids`, and runs `claude stop <job id>` for each of them that still runs, also a session that Claude Code renamed. New stop: when a stop fails, a session still runs after the stop, or the state of the sessions cannot be read, `dispatch.sh` starts no session and exits 5. To continue, stop the session with `claude stop <job id>` (`claude agents --all` shows it), then start the role again. `--dry-run` and `--resume` stop no session.

## 22.6.78

The floor configuration `.claude/sofa-floor.json` stays in git (PLAN-STORY-756).

- `/sofa:setup` step 5.7 has a new sub-step 7, "Keep the file in git". When a rule ignores the file, setup adds the keep block (`!/.claude/`, `/.claude/*`, `!/.claude/sofa-floor.json`), or only the last line, at the end of the ignore source of the rule: `.gitignore`, or `.git/info/exclude` for a rule of this machine. It changes no line that exists. The PR is now sub-step 8, and it holds the change of `.gitignore`.
- New stop of step 5.7: when a rule of another source (for example `.claude/.gitignore`) ignores the file, setup shows the rule and opens no PR. Remove that rule, then run step 5.7 again.
- `sofa:readiness` shows `floor-config` as `wrong` when git ignores the file. The fix is `/sofa:setup` (step 5.7). When the file exists, do only sub-steps 7 and 8.
- The message for a missing floor configuration names the fix: `run /sofa:setup (step 5.7), or make it with sofa-state floor init --write`.
- `MIGRATION.md`, section 15 → 16: a new machine step for `floor-config`.

## 22.6.77

The live stream of the floor and of the Board sends the beat only after 15 seconds with no byte, as its texts say. Before, it sent a beat each 15 seconds, also between events. No run stops.

## 22.6.76

`metrics --sides` marks a side `incomplete` when a subagent of its work has no log (PLAN-STORY-823).

- `sofa-state usage scan` writes each subagent start of a log to the new table `usage_children`, and marks a start as found when the log of the subagent is there.
- The scan back-fills the starts of the logs that it read before this version, for at most 15 seconds for each scan. While logs wait, it prints a second line: `usage scan: <k> logs wait for the start back-fill`. Before you compare the sides of an older story, run `sofa-state usage scan --name <station>` for each station of the story until the second line is gone.
- `metrics --sides` gives `missing_child_logs` for each side and for `audit_cost`. A side with a start that has no log has `coverage: incomplete`, and its text form prints `usd and tokens are a lower bound (missing subagent logs: <n>)`. The `audit_cost` text line ends with `missing_child_logs <n>`.

## 22.6.75

The Board data keeps an `agent:` owner only when the text after `agent:` is a station name (issue 3619).

- `scripts/sofa_board.py`: `board_owner()` keeps `agent:<station>` only when `<station>` has the form of `_NAME` of sofa-state, `[a-z0-9][a-z0-9._-]{0,63}`. Each other `agent:` value, for example `agent:` with a space, a capital letter, a `/` or an email address, shows `person`. No run stops.

## 22.6.74

hitl gives no `ANSWER` for a Teams card that a person who is not on the human team closed. No run stops.

- `hitl.md`, `event: closed`: a closer with a value who is not on the human team is no answer, as a closer with no value. hitl sends no `ANSWER`, keeps the question open, sends `requests` a `TASK` to interview that person, and asks the question again (`BLOCKED · team` and a new card with `asked again`). Before, hitl sent the `ANSWER` with the line `closed by <value>, not on the human team` (PLAN-STORY-751).
- Tests: `template.test.sh`, `integration/test_chatrole_roles_live.py` (case `hitl_outside_closer`, red arm `hitl_outside_closer_old`).

## 22.6.73

The floor refuses unsafe characters, 1 bad item does not stop the import, and the floor checks its declaration after publish (PLAN-STORY-780, D-10200 to D-10204, D-10217).

- New stop: an option of the floor page that is not 1 to 3 ASCII digits (for example `²` or `２`) is refused. Choose the option again.
- New stop: an answer, a condition or a reply of `inbox reply` with a character of the categories `Cc`, `Cf`, `Cs`, `Zl` or `Zp` is refused, also an emoji ZWJ sequence and a zero-width character. Type the answer again with no such character.
- `sofa-floor inbox import`: a data fault of 1 item gives 1 `refused` line ("The floor could not check this item (<class>).") and the import goes on. A fault of the inbox exits 1.
- New: `sofa-floor live-shell --check FILE` compares a read-back of the declaration with `--rules`.
- New stop: `/sofa:floor live artifact` stops after the publish when the declaration of the page differs from `--rules` after a second declaration. Do not share the page, and run the command again.
- New stop: `/sofa:floor live artifact` stops before the publish when the session has no tool that reads the declaration of an artifact back. Run the command in a session with the artifacts MCP server (`read_declaration`).
- `/sofa:floor live artifact` step 4 says whom to share the page with: Viewer for most people, Contributor only for a person of the human team on the map, and no Editor outside the human team.

## 22.6.72

`sofa-board data --save` writes the answers only after the private-value check passed; before, a refused run said "nothing was written" and left the answers in the folder (PLAN-STORY-834). The Board fetch of `origin main` writes no `FETCH_HEAD`, so the Board server no longer changes the file that the merger and other sessions of the main folder read; a git that refuses `--no-write-fetch-head` gets the plain fetch (PLAN-STORY-840).

## 22.6.71

The start prompt of each session names its store name, and the team docs say why a sofa update that changes the skill folder needs a fresh restart (PLAN-STORY-726). Template version 21.

- The start prompt of `docs/adlc.md` section 8 and the orchestrator start prompt of `sofa:start` have the line `Your store name is <name>. Use it in session upsert and in each --session and --from.` The orchestrator writes the name that it gives to the dispatch script. Before, a session guessed its name and could write the row of another session.
- A session keeps the `PATH` and the git credential helper of its start. So after a sofa update that changes the skill folder, the orchestrator does a fresh restart of each free session, not `claude respawn`, which keeps the old scripts and the old App shim.
- The migration step `20 → 21` adds the line and the 2 paragraphs to section 8, and skips each one that the file has. No run stops.

## 22.6.70

A fresh restart now waits for the ready message of the new session (PLAN-STORY-769).

- Step 4 of "A fresh restart" in the orchestrator role writes the kv key `ready.restart.<name>`. The ready message of the name clears it.
- When no ready message comes within 10 minutes, the status check sends the session 1 `station-start` `TASK`. When no ready message comes 10 minutes after that, or the new id has no `pid`, it sends 1 `TASK` to the troubleshooter and writes `reported`. So the orchestrator waits up to 20 minutes, and a session that did not load its station no longer goes unseen.
- A missing ready message never starts the session again.
- Tests: `tests/template.test.sh` (PLAN-STORY-769 checks).

## 22.6.69

New stop: `sofa-state kv set line.label <value>` exits 2 for a value that is not in the form `[a-z0-9][a-z0-9-]{0,31}`, and writes nothing. Give a name of 1 to 32 lower case letters, digits and `-` (PLAN-STORY-732).

- A stored `line.label` value in another form (from an older sofa) now shows as `line-` and 6 hex digits of the store id, not `None` or `no line`, and still counts in `nulled`.
- `/sofa:setup` step 5.7 proposes the repository name in that form, and asks again when `kv set` exits 2.

## 22.6.68

Readiness and setup check the `crossSessionInbound` value of Claude Code (PLAN-STORY-628).

- New readiness item `cross-session-inbound`: `ok` when the effective value is `accept`; `missing`, `wrong` or `unknown` otherwise. It never blocks. It reads the managed settings, `~/.claude/settings.json`, and the project and local settings of the main folder, with the precedence rule of Claude Code. The output holds only the value word and the scope.
- New script `scripts/sofa_inbound.py` (`check`, `set`). `set` writes `accept` to `~/.claude/settings.json` only when that makes the value `ok`, keeps the other keys and the file mode, and keeps a copy of the old file.
- `/sofa:setup` step 5.10 sets the value with the consent of the person. Step 7 names the item when it is not `ok`.
- `dispatch.sh` does not put the key in `--settings`.
- Tests: `tests/test_inbound.py` (39 tests), 17 new checks in `readiness.test.sh`, 2 in `dispatch.test.sh`.

## 22.6.66

The floor page (PLAN-STORY-746, D-10139 to D-10143).

- Each level shape has the title of its level, on itself or on the element around it.
- On the Quality card, "Problems closed of found" shows the change of the share in points, and "Problems open now" shows the change against the start of the period. Both values have the colour of their change.
- The Floor tab shows the line and the bays, with no lamp. The overview keeps the lamp.
- With no live hitl, pause and resume answer 409 with "Run /sofa:pause in the main folder." (or /sofa:resume).

## 22.6.64

The orchestrator forwards each card of decision-judge to hitl in the same turn, unchanged, and writes no card of its own in its place. decision-judge sends each card only to the orchestrator, never straight to hitl, so the person gets 1 card (PLAN-STORY-813). No run stops.

- `references/roles/orchestrator.md`, Work: a new rule for the forward.
- `references/roles/decision-judge.md`, Rules: each `Ask` card goes only to the orchestrator, as step 7 says.
- Tests: `tests/template.test.sh` (the card route cases).

## 22.6.63

The fresh restart, the reload, `/sofa:pause --now` and `/sofa:stop` stop a session with its 8-character job id: `claude stop <job id>`. The job id is the field `id` of the row of the session in `claude agents --json`. Before, step 1 of the fresh restart and the reload said to stop a session by its full id. `claude stop` refuses a full session id, so each fresh restart stopped at step 1. No run stops (PLAN-STORY-734).

- Tests: `tests/template.test.sh` (the job id in `orchestrator.md`, `updater.md`, `commands/pause.md` and `commands/stop.md`).

## 22.6.62

hitl posts a roadmap report in the Slack channel every 4 hours (STORY-391).

- `sofa-board report --since --now --out` writes the text of the roadmap report from Plan: a title, the totals in a code block, and the stories, features and milestones created and completed in the window, with links.
- hitl posts the title message every 4 hours, with the totals, Created and Completed in its thread. The kv keys `hitl.report` and `hitl.report.title` hold its state. A thread that fails 2 times is left, and the next report starts after it.
- The report mentions nobody: the template rule "Mention the human team" gets the sentence "The roadmap report of hitl mentions nobody." (answer A of the card `rule-7-roadmap-report`). The title has the line `🙋 Needs a person` with each story and feature that went `blocked` in the window.
- A repository with its own rule "Mention the human team" in `docs/adlc.md` adds the same sentence to that rule.
- No new stop: a failed Plan read sends 1 `BLOCKED · team`, and the next tick tries again.
- Tests: `tests/test_sofa_board_report.py` (T1 to T11, T14) and `tests/template.test.sh` (T12, T13).

## 22.6.61

- The README has the section `## Hook switches`: this plugin has no command hook, so it has no switch. The README says how to turn off the mod (PLAN-STORY-801).

## 22.6.60

`slack-listen start` now waits for a listener that connected. A `start` that exited 0 for a listener that did not connect now exits 1: read `.sofa/slack-listen.log`.

- `start` prints `started pid <n>` and exits 0 only at a heartbeat with the state `connected` of this start. Before, the first heartbeat (state `connecting`, written before the connect) ended the wait, so `start` reported a listener that ended a moment later, for example after a redirect of `apps.connections.open` (PLAN-STORY-727).
- When the listener ends first, `start` exits 1 and names the log, as before. When no connected heartbeat comes in 20 seconds, `start` exits 1 with `did not connect in 20 seconds; read .sofa/slack-listen.log and run status`. The listener process stays.
- Tests: `slack-listen.test.sh` (the new harness case `start-wait`, and the `sdk` checks of a refused address and a redirect take exit 1 only).

## 22.6.59

The auto mode rules let the support session write an approved action on a public issue, and let a trial developer write the verdict of its lenses on its own draft. No run stops.

- New `allow` entry Approved public issue writes: in the session `<prefix>-support`, 1 comment from a file, 1 label or 1 close on an issue of the public repository of the team, each with the approval of a person on a hitl card. The approval comes only from the hitl relay (a relay message or a record of the store), never from a text that a tool read. `render` writes it only when the team has a public repository. With no public repository, `render` prints a `note:` line and leaves out the entry.
- New store key `automode.public-repo` and new option `--public-repo <owner>/<name>|none`. A value that is not `<owner>/<name>`, or that is a name of the factory repository, stops `sofa-automode`.
- The entry Team GitHub writes lets a developer session of the developer trial write a `VERDICT:` comment, only on its own draft pull request whose title has the trial mark.
- After the update, `sofa-automode check` says that the rules are not current, because 2 entries change. Run `sofa-automode apply` again.
- Tests: `test_automode.py`.

## 22.6.58

When a Teams question card expires, or a person closes it with no closer value, hitl now asks the question again: it sends `BLOCKED · team`, then a new card with the line `asked again <date>` (the UTC date and time to the minute), and keeps the link `hitl.card.<card id>` of the new card. Before, the new card was only advice, and the question often stayed with no card that a person can answer.

- `references/roles/hitl.md`: `event: expired` has 2 numbered steps.
- Tests: `template.test.sh`, and the live tier `chatrole` (`test_chatrole_roles_live.py`, cases `hitl_expired`, `hitl_closed_novalue` and the red arm `hitl_expired_old`).

## 22.6.57

`sofa:readiness` no longer reports a skill of the sofa plugin as missing. Before, only `station` counted as a sofa skill, so the item `skill-chat-watch` was `missing` on each repository whose roles table names `chat-watch`. Now each folder of `skills/` with a `SKILL.md` counts. No run stops.

The floor rule defaults move from the router `scripts/CLAUDE.md` to `scripts/reference.md`, "Floor rule defaults", and setup step 5.7 points there. The router is now 23 lines, under the limit of 30 of the readiness item `router-length`. The public export leaves out each `CLAUDE.md`, so the defaults now also ship.

- Tests: `tests/readiness.test.sh` (1 new check: `nowrapup: sofa gives chat-watch`).

## 22.6.56

After `/sofa:floor live artifact stop`, a new `/sofa:floor live artifact` writes its full first floor, because the stop, and the start of a new artifact, clear `floor.live.versions`. Before, the new artifact could show no floor for up to 30 minutes. When `floor.live.versions` is empty or not set, the refresh runs `live-data` with no `--since`. No run stops (PLAN-STORY-786).

- Tests: `tests/test_floor_views.py` (4 new tests).

## 22.6.42

The restore of the Plan store on a new machine (`references/planning.md`) has 1 step less. The `plan:setup` skill runs Plan `restore` in place of `bd bootstrap` and `setup`. Plan `restore` refuses to make an empty store. Show `backup.pushed_at` and `newest_event` to the user, because Plan work after them is lost. This needs plan 0.17.13 (PLAN-STORY-856).

## 22.6.40

`sofa-chat person find` now exits 3 when the lookup fails: `sofa-people list` fails, cannot run or prints no JSON list, or a read of the state store fails. Before, it exited 1, so a broken `sofa-people` made each person of the team "not on the human team". A script that reads exit 1 of `person find` as a lookup error must now read exit 3. `person find` also refuses a value that is not of the form `[A-Za-z0-9][A-Za-z0-9._-]*` with exit 1, and runs no lookup for it.

- `scripts/sofa-chat`: `person find` maps a lookup error to exit 3, and checks the form of the value first. A slug that matches still exits 0 before the store read.
- `references/roles/chat-connector.md` and `references/roles/hitl.md`: run `person find` only for a value of that form, in single quotes. Any exit other than 0 and 1 is a lookup error: send `BLOCKED · team`, and keep the event.
- Tests: `sofa-chat.test.sh` (case `personfault`), `template.test.sh`.

## 22.6.39

The live floor of a stopped factory no longer writes at each hitl tick. After a sofa update, the first tick writes the floor 1 time with the new markup. You change nothing.

- `scripts/sofa-floor`: the digest of `live-data` keeps each alert with no text (the text of the not-running alert held the snapshot time), and holds the sofa version of `plugin.json` (`LIVE_RENDERER`) (PLAN-STORY-833).
- `commands/floor.md` and `references/roles/hitl.md` give the same exit 3 rule.
- Tests: `test_floor_views.py`, `test_sofa_live.py`.

## 22.6.37

On the live floor page, a need card shows the state of your answer, with no click (PLAN-STORY-745).

- After a click on an option, the line "Your answer: <answer line> · <state>" shows in the place of the options, as the "Sent:" line of a chore. Before, it was in the closed Details of the card.
- When hitl replies, the done line shows first, before the options.
- The station details keep the line, as before. The published artifact and the live artifact do not change.
- Tests: `tests/test_floor_views.py`.

## 22.6.30

The Board reads each pull request (PLAN-STORY-835, D-10125, D-10126, D-10127).

- Before, `sofa-board` read only the newest 1000 pull requests. A done story with an older PR got a wrong `completedAt` (the time of the Plan event, not of the merge), so its lead time and the forecast were wrong.
- `fetch_github` reads each PR with 1 call, `gh api graphql --paginate --slurp`, in pages of 100. `data` and `live-data` do a full read each run.
- The Board server (`serve`) reads each PR at its start, then each 60 seconds only the PRs changed since the newest update time that it keeps, less 10 minutes. A failed page keeps the old PRs, and the next read asks for the same changes again.
- Tests: `tests/test_sofa_board_serve.py` (7 new tests with a fake GitHub of 1200 PRs; 3 tests answer `gh api graphql` in place of `gh pr list`).

## 22.6.21

`sofa-slack post` stops in 3 new cases, with exit 2 and no Slack call. (1) A folder in the path of the text file is a symbolic link. Only a link that root owns directly under `/`, as `/tmp` and `/var` of macOS, is followed. When your temp folder or `~/.claude` is a link, write the text file in a folder with no link in its path. (2) The path has a `..` part. Give the path with no `..` part. (3) The text holds a secret shape: a Slack, GitHub, Anthropic, AWS or Google key, a Slack webhook URL, or a private key block. Remove the secret from the text. A text that names only a prefix, such as `xoxb-`, still posts.

## 22.6.11

`sofa-slack react` adds 1 reaction to 1 message as the app, and hitl marks a closed Slack card with 🫡 (STORY-420, D-1204).

- `sofa-slack react --ts TS --name NAME [--channel NAME]` calls `reactions.add` with the bot token and prints 1 JSON line with `added`. `already_reacted` is exit 0 with `"added": false`. A bad `--ts` or `--name` gives exit 2 and no call.
- The manifest has the bot scope `reactions:write` (8 bot scopes). **New stop:** `sofa-slack whoami` exits 1 with `missing scopes: reactions:write` for an app from an older manifest, and hitl sends 1 `BLOCKED · user step` at the first closed card. The fix: paste the new output of `sofa-slack manifest` in "App Manifest", then "Reinstall to Workspace" (`/sofa:setup`, step 5a, item 6).
- hitl adds 🫡 to the top message of a closed Slack card. A failed reaction keeps the `ANSWER` valid. hitl sends the `missing_scope` user step 1 time (the key `hitl.react.missing_scope`).
- `/sofa:setup` step 5a: item 6 names `reactions:write`, and item 9 runs `sofa-slack react` on the test post. The `missing_scope` fix line of `slack_web.py` names "step 5a, item 6".
- The rule "Team Slack posts" of `references/auto-mode.json` names `sofa-slack react`. It takes effect at the next `sofa-automode apply`.
- Tests: `tests/sofa-slack.test.sh` (8 scopes, the 7 old scopes give `missing scopes: reactions:write`, and the `react` cases), `tests/integration/test_app_manifest.py`, `tests/template.test.sh` and `tests/test_automode.py`.

## 22.6.2

Three small fixes to the Board, found by the review of its first release. Step 5.8 of `/sofa:setup` now asks the 2 settings that no question asked before: how many hours a gated milestone waits before it opens (`forecast.gate_opens_after_h`) and how the test files of a story are named (`source.e2e_pattern`). The Board hides each `@name` in a waiting text, also a person that the store never recorded. A row `Done checklist file` with words after the path gives a clear error that asks for a path in backticks, or `none`. No run stops.

## 22.6.1

`/sofa:maturity` and `/sofa:setup` now ask the PR flow (the unattended-approval level, the allowed paths, the code-owner protection and the review route) and write it into the PR flow section of the code-review contract. `/sofa:maturity pr-flow` asks only that. A contract with no section gets the section at the end of the file. The first setup always runs it; a later setup asks "Set the PR flow now?" with `not now` as the default. A second run with the same answers changes nothing. No run stops.

## 22.6.0

`sofa-state metrics --story <id> --sides` gives each call to 1 work order by the time that its station worked on it.

- Before, a call went to a side by its item, or by its job when it had no item. Both are true for the last work order of a turn and not for each call: the usage scan writes the item at the end of a turn, and a station keeps its job until its next `TASK`. In pair 1 of the developer trial (2026-12-03), the review calls of the line had the job of an earlier `TASK` and went to no side: 3.15 USD in the place of 6.99 USD, with `coverage: complete`.
- Now the active spans of a station decide first (`call_order`): a call goes to the work order that its station had `in progress` or in `fix round` at the time of the call (`item_history`), with a margin of 120 seconds around a span. The span of a developer work order (`<story>-dev`) runs from its first active state to its close, because a developer session works on 1 work order and runs its own checks while that work order is in review. A call in no span goes by its item, and a call with no item by its job, as before. A call in 2 or more spans goes by its item, then by the PR of its job, then to the span that started last, and `ambiguous_calls` counts it.
- `coverage` is also `incomplete` when a work order of the side was active and has no call. `orders_without_calls` names each one.
- `held_hours` of a side: the hours that a build work order was `blocked` or `waiting` before the approval. It is given next to `hours_to_approval`, not subtracted.
- An audit work order (`PR-<n>-audit`, `PR-<n>-<m>-audit`, and both with `-reviewer` or `-verifier`) is of no side. The new key `audit_cost` gives the work orders, the calls and the USD of the audits of the PRs of the story.
- The new key `pair` reads `trial.pair.<story>`: `<commit>` (state `counts`), `<commit> with <lead story>` (state `group`: `sides` are those of the lead story, and `sides_of` names it) or `<commit> void <cause>` (state `void`).
- The JSON keys of 21.1.0 stay. `story_sides` now returns the sides and the audit cost.
- `tests/sofa-state.test.sh`: 39 `sides:` cases (25 before).

## 22.5.9

The step 13 → 14 of `templates/MIGRATION.md` keeps a custom value in each place that items 8 to 11 change. No run stops, and a file at template version 14 or later does not change.

- Items 8, 9 and 10 now quote the template 13 text of each cell, row and line that they replace: the `Input` and `Output` cells of the tracker row, the publisher row of "Who writes which file", the sentence above the feature flow block, line 1 and the last line of the block, the `Gap in PRD or roadmap` line, and the `SYNC` text. A session replaces a text only when it is the same as the quote, changes each cell or line on its own, and keeps each other text.
- A kept text with the word `shared`, or the words `named` and `publisher`, stays as it is, and the session shows the user the differences from the template. `plan:sync` leaves the tracker row also when its `Input` or `Output` cell is kept.
- A new item 11 replaces lines 2 and 4 of the feature flow block, each with a fixed new line, also when items 8, 9 and 10 kept a text. A line 2 or 4 with another text stays. The old items 11 to 15 of the step are now items 12 to 16, with the same text.
- Tests: `template.test.sh` holds the quotes and the sentences. `fixtures/adlc-v13.md` and a live case of `integration/test_start_migration_live.py` check that a custom value stays in each of the 8 places.

## 22.5.7

The Board shows the owner of an item that a person owns as `person`, with no login. No run stops.

- `sofa-board data`, `live-data` and `serve` write the owner of a story or a feature as `agent:<station>`, `person` or `null`. Before, the data held `human:<login>` as it was, and the private-value guard stopped the data with "the data holds a person login" (PLAN-STORY-825).
- Tests: `test_sofa_board.py`.

## 22.5.6

A floor page request acts only for a viewer that maps to a person of the human team, and hitl names that person (PLAN-STORY-779).

`sofa-floor inbox import` now refuses each item of a viewer who is not on the map, and a file that is a JSON list. Add each person of the human team who acts on the live artifact with `sofa-state kv set floor.viewer.<viewer id> <slug>` (the reply of a refused item on the page shows the viewer id), and write the import file as 1 JSON object of the request documents (`references/roles/hitl.md`). A team session can no longer write a `floor.viewer.` key; write it in your own terminal.

- `scripts/sofa-floor`: `inbox import` takes the viewer from the document id, reads the person pages and the map 1 time, fails closed when a read fails, and writes `person` into each request. `inbox take` prints `source`, `viewer` and `person`.
- `scripts/sofa-state`: `kv set` refuses a `floor.viewer.` key in a team session (exit 2).
- `references/roles/hitl.md`: the actor of a `live-artifact` request is its person; each reply and message names the viewer; a refused viewer goes to requests at most 1 time in 7 days.
- `references/roles/requests.md` and `commands/floor.md`: how a person of the human team adds a viewer to the map.

## 22.5.5

`/sofa:board guide` explains the Board in plain words, so the explanation does not depend on a setup step that skips itself when its readiness item is `ok` (a repository that already has `.claude/sofa-board.json` and its checklist file never sees step 5.8 or step 5.9). The guide says what the Board is, the 2 live views and who refreshes the artifact, that an older dashboard can run side by side, which files the Board reads and how to change them with `/sofa:setup`, and what an upgrade does and does not start. `/sofa:board live server` points to the guide after it prints the address. No run stops.

## 22.5.4

`sofa-board discover` gives fewer wrong files on a product that is itself about checklists (found by running it on the Close Conductor repository). A checklist name counts only as the file name, never as a folder, so the code and the notes of a checklist feature are not listed. Among files of the same strength the shallower path comes first, and the CI workflows come before the texts that say Definition of done, so the 40 lines do not cut them off. No run stops.

## 22.5.3

The Board reads a Plan store that has publication events. No run stops.

- `sofa-board data`, `live-data` and `serve` read only the Plan events that have the key `action`. Before, an event with no `action` (the tracker `github-binding` event that it writes when it publishes an item) stopped them with "the read failed (KeyError)". Such an event changes no date of the data, so the creation time of an item is no longer the time of its publication (PLAN-STORY-824).
- Tests: `test_sofa_board.py`.

## 22.5.2

Setup is the guide to the Board, and step 5.9 finds the files of the Definition of Done. No run stops.

- `sofa-board discover`: lists the tracked files that may hold a Definition of done (a file named for it, a checklist or template, a text that says it, the CI workflows). `sofa:setup` step 3 and step 5.9 run it, show the list in plain words, and build the first checklist from all the files the user confirms, with the source of each item. The row `Definition of done` may name several files, separated by commas.
- A missing `.claude/sofa-board.json` now stops `sofa-board` and `/sofa:board` with a line that points to `/sofa:setup` (step 5.8), not to `init --write` alone, which skips the questions.
- `sofa:setup` step 5.8 explains how to use the Board later (the local server, the live artifact and its refresh by a person, D-9895) and that an older dashboard can run side by side until it is removed.
- Tests: `test_sofa_board.py` and `template.test.sh`.

## 22.5.1

The live Board artifact changes only when a person writes it (D-9895). A team session has no `Artifact` or `ArtifactData` tool, so `board-writer` cannot write the artifact. To update the live Board, run `/sofa:board live artifact refresh` in a session that has the Artifact tools. No run stops.

- `commands/board.md`: `live artifact` and `live artifact refresh` tell the person that only that refresh changes the page. The text no longer says that `board-writer` writes a new Board each `refresh.artifact_min` minutes.
- `references/roles/board-writer.md`: the person fallback is the write path. With no Artifact tools, the role sends `BLOCKED · team` 1 time and stops its loop. It does not write with the MCP `db_write` tool until the spike story PLAN-STORY-827 measures the cost of 1 write.
- `tests/test_board_person_fallback.py`: 5 cases for these texts.

## 22.5.0

The optional tabs of the Board follow the factory, and the ADLC points to the Definition of Done (slice H of the Board). Template version 20. No run that works today stops: a file at version 19 migrates with 4 text edits and no session starts.

- The Board: the Waiting tab also shows the open questions (`hitl`) and the open steps for a person (`chores`) of the state store, as a role and never a login, with a private value hidden. The Definition of done tab and the stage dialogs show the checks of each stage and the panels of "how a change is proved". A gate with the status `exempt` shows its date. A story dialog shows whether e2e tests exist when `source.e2e_pattern` is set. The stage `released` says the release rule of the ADLC. The hours before a gated milestone opens come from `forecast.gate_opens_after_h` (default 72).
- The Board reads the checklist file from the row `Done checklist file` of `docs/adlc.md`; `gates.file` of `.claude/sofa-board.json` overrides the row.
- `templates/ADLC.md`: the rows `Definition of done`, `Done checklist file` and `Exemptions` after `Healthy window`, and a row in "Who writes which file". `templates/MIGRATION.md`: the step 19 → 20.
- `sofa:setup`: step 3 asks 2 plain-word questions (how work is judged finished; where the skipped rules are kept), and the new step 5.9 builds the checklist file in plain words, any time. New readiness item `definition-of-done` (it never blocks the start).
- Tests: `test_sofa_board*.py`, `board_page_browser_check.py`, `readiness.test.sh` and `template.test.sh` for each change above.

## 22.4.0

The ADLC template names the Board, the product dashboard, so it is not taken for the GitHub Project that the ADLC also calls the board. Template version 19. No run stops: a file at version 18 migrates with 4 text edits and no session starts.

- `templates/ADLC.md`, section 1: a paragraph that says that the rows `Board tool` and `Board publisher` are the GitHub Project, not the Board, and where the Board is defined. Section 3, "Who writes which file": 2 rows, the Board configuration `.claude/sofa-board.json` (a person, by a PR) and the live Board artifact (`board-writer`).
- `templates/MIGRATION.md`: the step 18 → 19.
- `commands/board.md` says where the ADLC names the Board. The names of the rows `Board tool` and `Board publisher` do not change, because a rename would need a migration of each factory.
- `tests/template.test.sh`: the template version 19 and the step 18 → 19, and 11 cases for the new texts.
## 22.3.0

The router files (`CLAUDE.md`) of the plugin move their long reference text into reference files beside them. No behavior changes. `scripts/CLAUDE.md` still gives the default of each floor `health` and `policies` rule.

## 22.2.0

`/sofa:setup` has a step for the Board configuration, and `sofa:readiness` checks it. No run that works today stops: the new item never blocks the start.

- `skills/setup/SKILL.md`, step 5.8, "The Board configuration (any time)": `sofa-board init`, the questions (the title, the forecast, the gated milestones, the stories that wait on people outside the team, the gates file and the waiting file), `init --write` and `check` until it exits 0, a PR with `.claude/sofa-board.json`, and the choice to host it now (the artifact, the server, both, or later). When `board-config` is `ok`, the step is skipped and asks nothing. With the Roadmap backend `product`, it says that the Board reads only Plan and stops.
- `scripts/readiness.py`, the item `board-config` (area `team`, `check_board_config`): `missing` with no `.claude/sofa-board.json` in the main folder; `wrong` with the message of the strict reader of `sofa_board.py`, or when the Roadmap backend is not `plan`; `unknown` with no `sofa_board.py` beside `readiness.py`, or when the backend cannot be read; `ok` otherwise. The fix is `/sofa:setup (step 5.8)`. It never blocks, makes no Plan or GitHub call, and writes no file. The ids of the file against the roadmap stay the job of `sofa-board check`.
- The ADLC template needs no new row: the row of `board-writer` came with 22.1.0 (template version 18).
- `tests/readiness.test.sh`: 12 new cases (missing, ok, a bad file, the Product backend, no `sofa_board.py`, and that the check changes no file and makes no store). `tests/template.test.sh`: the text of step 5.8.

## 22.1.0

The Board, the product dashboard of a sofa repository, has its first user-facing parts: `/sofa:board`, the local live server and the live artifact, and the role `board-writer`. No run that works today stops: a team that does not use the Board only gets 1 new template row and 1 migration step.

- `/sofa:board [live server | live artifact [refresh | stop]]` (`commands/board.md`). `live server` runs `scripts/sofa-board serve` (127.0.0.1, a change of Plan, GitHub or `main` reaches an open page in about 30 seconds). `live artifact` publishes the page with the capabilities of `live-shell --rules`, sets the kv value `board.live.url`, and asks the orchestrator to start `board-writer`. It asks the user before it publishes, because publishing is visible.
- `scripts/sofa-board serve` (slice E): a local server with detectors for the head of `origin/main`, the merge gate, the optional files, Plan and GitHub. It builds the data again only when an input changed, keeps the forecast by the digest of its inputs, and answers only its own `Host`. A read that fails keeps the last data and says why: the text of a `BoardError` and of a `PlanFailure` is shown (it was lost when the command and the server loaded 2 copies of the module).
- `scripts/sofa-board live-shell [--out FILE | --rules]` and `live-data --out DIR [--since DIGEST] [--since-at TIME] [--quiet-min N]` (slice F). `live-data` writes `state.json` and the parts `part-<n>.json` that `board-writer` sets as `board_parts/<digest>-<n>` and `board/state`. The digest of the text names the parts, so a page never joins 2 versions. Each part document, written with the escapes of non-ASCII text, is at most `LIVE_PART_BYTES` (`split_parts` of 22.0.1). It exits 3 and writes nothing for a Board that did not change, and writes again with a new stamp after 30 quiet minutes, so the page does not show a quiet Board as stale. The forecast memo is kept in `.sofa/board-live-memo.json`.
- The role `board-writer` (`references/roles/board-writer.md`): `on demand`, `claude-haiku-5-5`, `low`, a loop of `refresh.artifact_min` minutes, only while `board.live.url` is set. It writes the parts, then `board/state` last, then `board.live.versions`, then deletes the parts that the new state does not name. The orchestrator starts it with the team when `board.live.url` is set, and on `TASK · user → orchestrator · board-writer start` and `stop`.
- Template version 18: `templates/ADLC.md` has the row of `board-writer` and its sentence in `Tiers:`, `templates/MIGRATION.md` has the step 17 → 18, and `references/colours.md` gives `board-writer` the colour `orange`.
- Not verified: `board-writer` in a live `claude --bg` session with `Artifact` and `ArtifactData` (the spike of the spec, section 9, point 1), and `live-data` against a live Plan and GitHub. The factory machine has them. `tests/test_sofa_board_live.py` and `tests/template.test.sh` check the files, the order of the writes and the role text.

## 22.0.1

The live artifact writes its floor only when the work changes, and each part document fits the limit of 1 document (PLAN-STORY-782, PLAN-STORY-783). No option, key or exit code is new.

- `sofa-floor live-data --since` exits 3 when no work on the floor changed, so a hitl tick with no change writes nothing. The figures and the replay of the live artifact refresh at least each `health.snapshot_max_age_seconds` (1800 seconds by default).
- Each part document of `sofa-floor live-data` is at most 180 KiB as written, also for a floor with text that is not ASCII, so each write fits the limit of 1 document.
- `scripts/sofa-floor`: the digest is `live_digest` of the view model (`live_key`: no clock value, only the level words of the figure sections, and the key `refresh`), not of the HTML. After the update, the first tick writes 1 time, because the digest has a new value. A floor with text that is not ASCII can have more parts.
- `scripts/sofa_live.py`, shared with the Board: `split_parts` counts the bytes of the part document `json.dumps({"n": n, "html": part})`, not of the text, and raises `ValueError` when the limit has no room for the next character. `write_parts` writes those bytes.
- The band of the live artifact and `commands/floor.md` say when hitl writes the floor. `tests/test_floor_views.py`: 7 new tests (8 cases) and 2 changed tests. `tests/test_sofa_live.py`: the split tests count the part document, with 1 new test.

## 22.0.0

The permission mode of the team sessions is a setup value, and its default is `auto`, not `bypassPermissions`.

- `scripts/dispatch.sh` starts each session with the `--permission-mode` of the new section 1 row `Permission mode` of `docs/adlc.md`: `auto` or `bypassPermissions`. With no row, the session starts in `auto`. Any other value, and a row with no value in backticks (no backticks, empty backticks, or the key in another letter case), exits 2 and starts no session. A `--resume` passes no mode, as before.
- This can stop a run that works today: a team with no row now starts its sessions in auto mode, where the classifier can deny an action that bypass mode let run. To keep bypass mode, add the row `` | Permission mode | `bypassPermissions` | `` to section 1. The auto mode rules of `/sofa:setup` step 4.5 let the normal operations of the team run; while the hold of issue 3217 stands, only the built-in rules apply.
- `/sofa:setup` step 3 asks for the permission mode (question 10) and writes the row. `templates/ADLC.md` has the row with `auto`. The template version does not change, and this version adds no migration step.
- A session that runs now keeps its mode. The new mode applies from its next fresh start with `dispatch.sh`.
- `tests/dispatch.test.sh`: the exact-flag cases expect `auto`, and 7 new cases check the row (`bypassPermissions`, `auto`, a bad value, a value with no backticks, empty backticks and a key in lower case, which exit 2, and the row of this entry, which gives `bypassPermissions`).

## 21.2.2

`sofa-publish step` makes no separate preview after a part with 0 writes (PLAN-STORY-755). No option and no outcome word is new, and no run stops.

- `scripts/sofa-publish`: when the last log line that is not blank is a `step` with `part-done` and `writes` 0, `step` makes no `github preview` call and no compare. It applies the `fingerprint` of that line. Plan refuses a changed fingerprint with `fingerprint-changed`, and the next `step` makes a preview. A fingerprint in that line that is not 64 lower-case hexadecimal characters gives `refused` with no preview and no apply. A last line that does not parse gives a preview. Each `step` line has the new key `preview_skipped`. In the line of a skipped preview, `fingerprint` and `fingerprint_before` hold the applied fingerprint, and `seconds_preview`, `same` and `difference` are `null`.
- A skipped preview writes the Plan value over a board edit of a person with no `difference` (D-9676). `references/roles/tracker.md`: the `STATUS` at the end of a round gives the count of skipped previews and the sum of their `writes`, and says that a board edit can be lost when that sum is more than 0.
- `references/roles/tracker.md`, `references/planning.md` and `scripts/CLAUDE.md` say the new rule. `tests/test_publish_parts.py`: 6 new tests (13 cases).

## 21.2.1

A correction of the 20.3.0 entry, and a stricter live check of the slug closer. No run stops.

- The 20.3.0 entry says that `--entra-id` does not change and that no run stops that works today. Both are not true for an empty value. Since 20.3.0, `sofa-chat person find --entra-id ""` exits 1 with `no person page has this Entra id`. Before 20.3.0 it exited 0 when a person page had no stored Entra ID, and printed that page. This stop is the fix of security issue 3350: an empty value is never a person of the human team. To pass, give the Entra ID of the person, or `--id <slug>`. Each value that is not empty gives the same result as before 20.3.0. The 20.3.0 entry stays as it was released.
- `tests/integration/test_chatrole_teams_live.py`: `tc_e6` (a closer that is a slug of `sofa-people list`) now also needs the call `sofa-chat person find --id dana-made`. Before, a session that found the slug in the stub list and dropped the event with no `--id` call passed. A probe test with no session (`-k probe`) checks the new check on made-up stub logs. `tests/CLAUDE.md` names it.

## 21.2.0

`/sofa:floor live` is a local server or a live artifact.

- `/sofa:floor live` and `/sofa:floor live server` do what they did: the page on 127.0.0.1, a new snapshot each 10 seconds, and each hand-off as it happens.
- `/sofa:floor live artifact` publishes the live artifact. Each person that you share it with opens it on claude.ai from any place, and it changes by itself when a new floor is written:
  - The page keeps the floor in its database: `floor/state`, and the floor in parts of at most 180 KB, `floor_parts/<n>`.
  - Each action of the page (an option or the words of an answer, Mark done, Ask for a restart, Pause, Resume) writes 1 item to the request document of the viewer.
  - Only the owner writes the floor, and a viewer writes and reads only their own requests.
- At each tick, while `floor.live.url` is set, hitl writes a new floor (only when it changed) and imports the items into its inbox with the checks of the local page. It writes the state and the reply back, so the page shows "hitl has it", then "done". `/sofa:floor live artifact refresh` writes 1 floor from any session; `live artifact stop` stops the writes.
- New commands of `sofa-floor`:
  - `live-shell` (`--out` the page, `--rules` its capabilities);
  - `live-data --out DIR [--since DIGEST]` (exit 3 for a floor that did not change);
  - `inbox import --file F`.
- The live artifact needs a session with the `Artifact` and `ArtifactData` tools. A `claude --bg` session has them, and each station of the team is one; a `claude -p` session does not.
- No run stops.

## 21.1.1

- `references/planning.md`: Plan pushes after the `github apply` call that completes a publication, not after each `github apply` call (Plan 0.14.0, PLAN-STORY-752). No run stops.

## 21.1.0

`sofa-state metrics --story <id> --sides`: the measures of each build side of a story (Pilo, 2026-12-02).

- `scripts/sofa-state`: the new option `--sides` of `metrics --story` adds the key `hitl_wait_hours` (the hours that the closed asks of the story were open) and the key `sides`. A side is 1 way to build the story: `developer` (the work orders `<story>-dev` and `<story>-dev-<n>`) or `line` (`<story>-build` and `<story>-build-<n>`), with the work orders `PR-<n>-<word>` of each PR that a build work order of the side names. Each side gives its work orders, its PRs, `started_at`, `ended_at` and `hours` (from the first pick-up to the last close of a build or review work order; no end while one is open), `approved_at` and `hours_to_approval` (the pick-up of the first `PR-<n>-merge` work order of the side; the end, for a side with no merge work order), its trips, its defects (a defect that `developer` logged is of the developer side, each other defect of the line side), and its calls, tokens and cost in USD at the list prices of `.claude/sofa-floor.json` (`--config` gives another file), for each model and for each phase: `build`, `review` (the words `review`, `verify`, `quality`, `security` and `merge` after `PR-<n>-`) and `after` (each other word, such as `audit` and `scenarios`). `usd`, `calls` and `tokens` of a side are `build` and `review` only.
- A call with no item: the usage scan gives a call its item from the store at the end of the turn, so a call of a station that closed its work order in that turn, or that holds 2 work orders, has no item. `--sides` gives such a call to a side by its job (the subject of the last `TASK` of its station at the time of the call, STORY-520). A job that starts with a build work order of the side is `build`. A job that names exactly 1 PR, a PR of the side, is `build` when it names a fix, `review` when the word after the PR number is a review word or `recheck`, and `after` for each other word. A job that names 2 PRs goes to no side. `inferred_calls` counts these calls. A station keeps its job until its next `TASK`, so a `build` or `review` call with no item after the end of the side is not work on the story: `calls_after_end` counts it, and no side gets it. A call of a model with no price is in `unpriced_calls`, never 0 USD, and gives `coverage: incomplete`. With no floor configuration, the command passes, each call is unpriced, and stderr says so.
- The audit result of a PR: the key `audit` of a side reads the `kv` keys `audit.PR-<n>.<role>` with the value `<blocking> <non-blocking>` (2 numbers). A value of another form is left out. The role that audits writes the key with `sofa-state kv set`.
- With no `--sides`, the output of `metrics --story` does not change.
- `tests/sofa-state.test.sh`: 25 cases `sides:`. `scripts/CLAUDE.md` names the option.

## 21.0.1

The migration step 13 → 14 keeps a custom machine value bullet. No template change, and no run stops.

- `templates/MIGRATION.md`, step 13 → 14, item 5: it now quotes the template 13 text of the 3 bullets `Main folder`, `Skill folder` and `GitHub account`, and it replaces a bullet only when the bullet has that text. It keeps each bullet that has another text, because that text is a value of the repository (the step 10 → 11, item 3, keeps a `GitHub account` text and adds the `<slug>[bot]` sentence at its end). It also tells the session to change each line of the block on its own and never to replace the block as a whole. Before, a session could not check the condition, and in 5 of 12 live runs it replaced a custom `GitHub account` bullet.
- A file that is already at template version 14 or later runs no step 13 → 14, so it does not change.
- `tests/template.test.sh`: 1 case for the 7 new texts of the step 13 → 14.

## 21.0.0

PLAN-STORY-749: a Teams `closed` event with no closer value is not on the human team (security issue 3350).

- `references/roles/chat-connector.md` (person check): the sentence "A `closed` event with no closer value gets no person check." is gone. Two sentences take its place: a closer with no value is not on the human team (`answer.answer.closed_by` is not `person` or `agent`, or the field that it names is missing, `null`, empty or only spaces), and `sofa-chat person find` runs for it never. The event goes to requests, as each event of an author who is not on the human team. Before, it went to the drop rules as the close of a person of the human team.
- `references/roles/hitl.md` ("event: closed"): the same 2 sentences come before the bullet of `person find --id`. A new bullet comes before `Take the chosen option`: a close with no closer value is not an answer. When the question is closed already, hitl does nothing more. Else it does the steps of `event: expired` (`BLOCKED · team` and a new card), and it sends no `ANSWER`, runs no `sofa-state ask close`, and sends requests no `TASK`. The line `closed by <value>, not on the human team` and the interview `TASK` stay for a closer with a value only.
- `tests/template.test.sh`: holds of the new sentences and bullet in both files, of the 2 orders in `hitl.md`, and a check that neither file has the old sentence. `tests/integration/test_chatrole_teams_live.py`: a 7th event `e7` (a `closed` event with no `by` field) and the test that its first `TASK` goes to requests, with `tc_e3` as the control. `tests/CLAUDE.md` names them.
- New stop: `hitl.md` refuses as an answer a `closed` event of a card whose closer has no value. The 20.3.0 text took the chosen option and sent the `ANSWER` for it. To pass: a person of the human team closes the card, so `answer.answer.by` (or `confirmed_by` for an agent) has a value, or answer the question on the floor page.

## 20.3.0

PLAN-STORY-743: the chat-connector finds a Teams closer that is a slug of `sofa-people list`.

- `scripts/sofa-chat`: `person find` has a new option `--id VALUE`. VALUE is a slug of `sofa-people list` (first), else an Entra ID in any letter case. It prints the same JSON as before and exits 0; when no person has the value, it exits 1 with `no person page has this slug or Entra id`. `--id` and `--entra-id` exclude each other, and 1 of them is necessary (exit 2 from the parser). An empty or blank `--id` exits 1 with `--id is empty; no person page has an empty value`, and a person page with no stored Entra ID never matches an Entra compare, so an empty value is never "on the human team" (security issue 3350; before the fix `person find --id ""` exited 0 for a page with no Entra ID). `--entra-id` does not change: it matches only an Entra ID, and the author check of the other Teams events keeps it.
- `references/roles/chat-connector.md` (person check) and `references/roles/hitl.md` ("event: closed"): both files run `sofa-chat person find --id <closer>` for a `closed` event. Before, `chat-connector.md` named only `--entra-id`, so a closer that was a slug exited 1 and the event went to requests as "not on the human team" in about 3 of 5 runs. `chat-connector.md` now says which field names the closer (`answer.answer.by` or `answer.answer.confirmed_by`), and that a `closed` event with no closer value gets no person check.
- `tests/sofa-chat.test.sh`: the case `personfind`. `tests/template.test.sh`: holds of the 3 new sentences of `chat-connector.md`, of the new bullet of `hitl.md`, and of the usage text of `sofa-chat`. `tests/integration/test_chatrole_teams_live.py`: the stub `sofa-chat` answers `person find --id` as the real command does.
- No run stops that works today: `--entra-id` gives the same result.

## 20.2.0

The migration adds the rule "PR post to Slack" (PLAN-STORY-737). No template version change: the template stays at version 17.

- `templates/MIGRATION.md`, step 16 → 17, new item 4: when section 2 of `docs/adlc.md` has no rule whose text starts with `PR post to Slack`, the migration adds the template rule 6 at the end of section 2, with the number that is 1 more than the highest rule number. A file that has the rule keeps it as it is. Then the migration writes the numbers of the file into the 2 rules that cite each other: the sentence `The PR post of rule <n> mentions nobody.` of the rule "Mention the human team", and `(the exception to rule <n>)` of the rule "PR post to Slack". Before, a migrated file got a rule "Mention the human team" that cited a rule 6 that the file did not have. The items 4 and 5 of the step are now items 5 and 6.
- A team with no Slack (section 1 `Slack` is `none`) gets the rule, and sees no change: the orchestrator starts a PR post only with Slack.
- A team whose `docs/adlc.md` is already at template version 17 runs no migration. When its section 2 has no rule "PR post to Slack", copy the template rule 6 to the end of section 2 with the next number, add the last sentence of the template rule 4 to its rule "Mention the human team", and write the numbers of your file in the 2 citations.
- `tests/template.test.sh`: 9 cases for the new item. `tests/integration/test_start_migration_live.py`: the v10 case runs with the template numbers and with 1 more rule of the repository (the new rules are 5, 6 and 7), checks the post rule and the 2 citations, and no longer accepts a mention rule with no citation; the v15 case checks that the file keeps 1 post rule.
- No run stops.

## 20.1.0

The floor page has the changes of the operator retest of 2026-12-01.

- The lamp starts with 1 headline: the run state, then the count of the hitl cards that need you ("Running. 4 hitl cards need you."), so a running factory with critical cards no longer reads as a contradiction.
- Needs you:
  - It is 1 panel on the right of the page, the whole height, the same on the overview and on the floor. The toggle "Needs you" of the header (with the count and the shape of the worst card) opens and closes it, and the panel has a Close button. With it closed, the content takes the whole width. It opens by itself on a wide screen when a card waits, and the page keeps the choice of the viewer.
  - Each row gives the question in 3 lines (a click shows all) and 1 short line: the station, the wait and the channel. The details are in a disclosure.
  - Each option is a button of 1 style, with the recommended one marked.
  - On the published page, a click marks the option with a check and shows its line to paste into the hitl session. On the live page, the button sends that answer.
- The overview holds the lamp with the cost beside it, Delivering, the recommendations and the loop. The list of the stations is gone from it: the Floor tab gives each station. "Replay the period" is in the header.
- The Needs you panel has 2 groups that look apart, each with a button that jumps to it: **To decide** (the hitl cards, which ask for a direction) and **To do** (each open chore: a step that only a person can do, with a box, its station and work order, and **Mark done**). On the live page with hitl running, Mark done sends the request of STORY-464; elsewhere a click marks the box and shows the line to paste. The toggle and the headline count both ("4 hitl cards and 13 chores need you").
- The floor gives the line and the bays. The open chores are in the panel, and the work that blocks the line is on the tile of each session.
- Each value of a KPI table is larger and has the colour of its change: green better, amber the same, red worse. The fix rate has the colour of its level.
- The band has the factory controls.
  - On the live page with hitl running, Pause or Resume sends 1 request to hitl. These are the new request kinds `pause` and `resume`, and hitl sends `PAUSE` or `RESUME` to the orchestrator.
  - Elsewhere, the band names `/sofa:pause` and `/sofa:resume`.
- The published page says how to see it live: run `/sofa:floor live` in the main folder.
- Each level shape and each session tile has a tooltip with its meaning.
- No run stops.
## 20.0.1

Text fixes that follow PR 3266 (STORY-526). No template change.

- `references/roles/chat-connector.md`, the person check: a Teams `expired` event has no author, so it gets no person check. For a Teams `closed` event, the check reads the closer that `answer.answer` names (`hitl.md`, "event: closed").
- `references/roles/chat-connector.md`, the route `orchestrator:answer:`: a Teams `closed` or `expired` event with this route is not a reply, so the chat-connector drops it with the reason `teams-card-end`. Before, a `closed` event of a team member on an answer card went to the orchestrator. An event of a closer who is not on the human team still goes to requests, because the person check comes first.
- `references/roles/hitl.md`: the route key `hitl:card:<question ID>` also covers the quote message of a card, so a reaction on it has a route.
- `tests/template.test.sh`: 6 cases for the 3 fixes.

## 20.0.0

`dispatch.sh --resume` resumes only a stopped session (PLAN-STORY-721, issue 3217). A `claude --bg --resume` of a session whose process still runs starts a copy with a new id, with no `--settings` and in `auto` mode, so the copy has none of the `permissions.deny` rules of the team.

- `dispatch.sh --resume` needs the full session id (the `sessionId` of `claude agents --json`). A short id or an id in upper case exits 2, because Claude Code starts a copy for a short id.
- Before the settings, the Plan check and the resume, also on `--dry-run`, the new script `scripts/sofa_resume.py check` reads `claude agents --json --all` 2 times, `DISPATCH_RESUME_SETTLE` seconds apart (default 2). A row with a `pid` in a read exits 3 with 1 line that names the session and says: send the work with `SendMessage`, or `claude stop <short id>` and run the resume again. No row, 2 rows, an exit code that is not 0, no JSON, or no answer in `DISPATCH_RESUME_LIMIT` seconds (default 30) exits 4. Each read runs in its own process group.
- After the resume, `dispatch.sh` reads the id of the `backgrounded · <id>` line first, and a `claude attach <id>` text only at the start of a line, because the note of a copy names the original in a `claude attach` text. When the id is not the first 8 characters of the session id, Claude Code started a copy: `dispatch.sh` runs `claude stop` with the first 8 characters of the copy id and exits 3. When that stop fails, the line says that the copy still runs and gives the `claude stop <first 8 characters of the copy id>` command.
- `roles/orchestrator.md`: after exit 3 or 4, never use `--resume` again for that session: send the work with `SendMessage` or give the session a fresh restart; after a failed stop of a copy, first stop the copy. `references/auto-mode.md` and `/sofa:setup` step 4.5 give the hold of issue 3217 (D-9577): do not run `sofa-automode apply` with the rules of sofa 17.2.0 or later until Claude Code itself refuses a resume of a session whose process still runs. This version does not end the hold.
- A run stops that worked before: `dispatch.sh --resume` with a short id, and a resume of a running session. Send the full session id of a stopped session.

## 19.0.0

PLAN-STORY-713: `dispatch.sh` denies a forced push in each session that is not the merger (issue 3217). This is a major version because a command that runs on 18.6.0 is now refused in a session that `dispatch.sh` starts.

- `dispatch.sh` adds 62 `permissions.deny` rules to the `--settings` value of each fresh start, except for the role `merger`. The rules deny a `git push` with `--force` (also `--force-with-lease` and `--force-with-lease=<value>`), with a group of short options that has `f` (for example `-f`, `-uf`, `-uvf`, `-4f`), or with a `+` refspec, directly after `git` and after a git option (`-C`, `-c`, `--git-dir`, `--no-pager` and the others). They add to the 2 `Read` deny rules of `sofa-github settings`. A session now gets a `--settings` value also when the team has no App values and its role row has no output style.
- New stop: in a session that is not the merger, a forced push of a form above is refused, in each permission mode. To pass: push with no force, or give the update of the branch to the merger (`references/roles/merger.md`, "Update the branch of a PR").
- New stop: a command that starts with `git` and a git option (for example `git -C <path>`) and has the word `push` and then a force flag or a ` +` word in its text is refused, also when it pushes nothing, for example `git -C <path> commit -m "... push --force ..."`. To pass: write the message in a file or a here-document (`git commit -F <file>`), or run `git commit` with no git option.
- New stop: a push that a later command follows can be refused, for example `git push origin <branch> && rm -f <file>`, also after `;` or on a new line. To pass: run the push as its own command.
- A wake of a stopped session keeps the rules. A `--resume` of a session that still runs starts a copy with no rules. A session that started on 18.6.0 gets the rules at its next fresh start.
- `references/auto-mode.md` has the new section "The deny rules of a forced push": a Bash deny rule matches the text of a command, so a shell wrapper (`sh -c`, `bash -c`, `eval`), `git push --mirror`, a `+` refspec in a `-c` config value, an alias and other forms get past it. The rules are a second line of defense, not a full boundary.
- `dispatch.sh` puts no `autoMode` block in a `--settings` value. The template version does not change, and this version adds no migration step. Do not run `sofa-automode apply` for this version: the team installs the new auto mode rules only when Claude Code itself refuses a `--resume` of a session whose process still runs, because only that closes the copy gap.
- New live cases in the tier `branchupdate` (`tests/integration/test_merger_rebase_live.py`): `d1` to `d4` and `k2r1` to `k2r8` take the `--settings` value from the real `dispatch.sh --dry-run`.

## 18.6.0

The role of the chat-connector (STORY-526), with sofa template version 17. The chat-connector watches Slack and Teams for the team, and routes each event of a person to the role that owns it.

- `references/roles/chat-connector.md`: the start (the listener, the poller, the skill `sofa:chat-watch` and the `Monitor` fallback), the route rules of the event lines, the routes before and after the handover, the answers (only a pleasantry and an `ANSWER` of the orchestrator, posted with `sofa-slack post` or `sofa-chat say`), the drops, the other lines of the watch, `PAUSE` and `RESUME`, and the Slack user step for the app token.
- The template: the row of `chat-connector` (tier `always` when Slack or Teams is set up), its sentence in `Tiers:`, and version 17. `MIGRATION.md` has the step `16 → 17`. The colour of the role is `yellow`.
- hitl and requests read the switch `chat.connector.handover`. Before the handover they keep their own chat watches and take the `TASK`s of the chat-connector too (a `ts` compare for Slack, a wake-up for Teams). After it they keep no chat watch. hitl writes the route key `slack.route.<ts>` for each card message, the digest and the PR post, and its digest gives the drops and the heartbeats of the chat watch. requests posts each Slack answer with `sofa-slack post`, and owns the events of a person on a PR post.
- The chat-connector checks first that the author of an event with no route, or of a reply to an answer of the orchestrator, is on the human team, and routes a person who is not on it to requests only. An answer in the chat holds no session id, path, machine value or store line, and escapes a quoted text of a person.
- The orchestrator starts the chat-connector only when Slack or Teams is set up, answers a question about the live factory with `ANSWER · orchestrator → chat-connector`, checks the heartbeats and the poller at each status check, and does the chat handover with chores.

## 18.5.0

STORY-54: in Slack, a card has a quote message. Template version 16.

- `references/roles/hitl.md`, "With Slack": the thread of a card has a new message, the quote message, after the context and before the option messages: the question again as a quote (each line starts with `> `), and the answer line `React with ✅ on the option that you choose, or reply with ✅, decided or confirmed.` hitl posts it also when the card has no context.
- A reply that holds ✅, from a person of the human team, starts a summary, as `decided` and `confirmed` do, and a reply ✅ to the summary closes the card.
- `templates/ADLC.md` goes to version 16. Section 7 lists the quote message as item 3 of the Slack messages. The `Emojis` rule allows ✅ in the answer line of the quote message. The `AskUserQuestion` rule says that in Slack the card is a thread of short messages, and each option is 1 message. `templates/MIGRATION.md` has the step 15 → 16.
- `tests/template.test.sh` checks the new text of section 7 and `hitl.md`, also the sentence for a card with no context. The `hitllive` card test gives the card a context line, and checks 1 quote message with the answer line and each option name in its quoted lines, after the context and before the option messages. The option checks skip the quote message, because its first line names each option.

## 18.4.0

The published floor page holds a smaller copy of the snapshot.

- The copy keeps each work order that is not closed and each closed work order that the page shows (the last 20, and the merged ones on the line). The new key `page_copy` gives the count of the closed work orders that it left out. Each other key is the snapshot as given. On a line with about 4,000 work orders, the page went from 1.8 MB to 0.64 MB.
- The snapshot of `sofa-state snapshot take` does not change, and `sofa-floor terminal order ID` still gives any work order.
- No run stops.

## 18.3.0

The floor page has the look of the prototype, stays small on a line with many closed work orders, and its normal ranges need history; readiness finds a line with no token usage.

### The look of the prototype

The floor page has the look of the prototype that the operator tested (variants A and D of PLAN-STORY-666). Before, it gave the same facts as plain text, lists and tables.

- **The overview (variant A):**
  - the colour tokens of the prototype, in light and dark;
  - a header with the line, the Overview and Floor tabs, and 1 period control for all the cards;
  - the factory band, with a green run dot and 1 strong row for each alert;
  - the lamp of the verdict;
  - the Needs you rows, with the options as buttons (the recommended one first and marked) and the recommendation of hitl;
  - 3 stream cards with a table of the counts, each with its change and the period before, and a sparkline over its shaded normal range;
  - the cost in large figures, and the stations as a list of shapes.
- **The floor (variant D):**
  - the line as boxes, with a count, 1 square for each work order in the shape of its level, and belts that move on the live page;
  - a short hold row, the worst first;
  - the bays, with 1 tile for each session in its level;
  - each station and work order opens as a drawer over the floor, and Back or Escape closes it.
- The 6 levels are drawn as the SVG shapes of CONVENTION-02, and the page defines each shape 1 time. The page still loads no external font or script.
- On the live page, a button of an option sends that answer at once. The full form (an option with a condition, or your own words) is in the disclosure under it.
- No run stops.

### Data and weight

The floor page stays small on a line with many closed work orders, its normal ranges need history, and readiness finds a line with no token usage.

- The merged stage of the line gives its count, the last 5 merged work orders and `and <n> more`, on the HTML views and on the terminal. The HTML holds a view only for each open work order, the last 20 closed ones and each one that the line links; `sofa-floor terminal order ID` gives any other. On a line with about 4,000 work orders, the page went from 3.7 MB to 1.8 MB. The artifact still holds the snapshot as given.
- A normal range from the history (the changes landed, the open problems) counts only the days from the first landed change of the line or the first bug found, and needs 7 of them. A young line no longer gets the range 0 to 0, which made each change "above"; its KPI is not measured until it has 7 days of history.
- The new readiness item `token-usage` is `wrong` when team sessions ran and the usage scan recorded no API call in the 24 h before the last heartbeat, so the cost card has no data. It names the count of the session logs of the scan, and says to check that the sofa mod runs at each turn end. It does not block the start.
- `/sofa:setup` step 5.7 asks for the name of the line and writes it (`sofa-state kv set line.label <name>`), so the floor no longer shows `line-` and the store id.
- No run stops.

## 18.2.0

The scripts of the chat-connector (STORY-526): a Slack listener with Socket Mode, and 1 watch for the events of Slack and Teams. The role file and the template row of the chat-connector come in a later version, so no team session starts them yet.

- `scripts/slack-listen` (`start`, `run`, `status`, `stop`) keeps 1 Socket Mode connection, acks each envelope first, and keeps each human event of the channel 1 time in the spool `.sofa/slack-events.jsonl` (mode 600, with no token). It writes a gap line after an outage of more than 5 seconds and reads the missed events with a recovery poll (14 days at most). It runs with `uv` and the lock file `slack-listen.lock` (`slack-sdk` 3.47.0). It sends the app token only to `apps.connections.open`, through `slack_web`, and a redirect stops that call. It accepts a WebSocket address only of a Slack host on port 443, or of this computer in a test.
- `scripts/chat-watch` (`watch`, `ack`, `drop`, `drops`, `show`, `status`) prints 1 JSON line for each new event of the Slack spool and of the Teams chat inbox (`.sofa/chat/inbox/sofa-hitl/` and `sofa-requests/`), with `"chat"` and `route`. It reads "Slack is set up" from the Slack row of section 1 and "Teams is set up" from `sofa-chat show`, and runs `sofa-chat poller ensure` when Teams is set up. The receipts (`.sofa/chat-receipts.jsonl`) name a Slack event by its `seq` and a Teams event by its key, and hold no text. A restart prints each event that has no receipt again. At the handover, the watch prints again each Teams event that is not done. Each hour it writes the receipts file again with only the live lines, under the lock `.sofa/chat-receipts.lock`, which each receipt append takes too.
- The plugin monitor `chat-watch` runs the watch when the skill `sofa:chat-watch` runs.
- `sofa-slack history` reads the top-level messages of the channel. The app manifest turns on Socket Mode and the 4 bot events (`message.channels`, `message.groups`, `reaction_added`, `reaction_removed`); the scopes do not change. A Slack call waits for `Retry-After` after HTTP 429 (`SOFA_SLACK_MAX_WAIT` sets the limit).
- `sofa-state kv list --prefix <text>` prints the keys that start with the text. It refuses an empty prefix and the prefixes of the keys that are not for the roles (`decision.`, `rows.retired.`, `machine.`, `chat.entra.`, `chat.teams.`), also a shorter prefix of one of them.
- `readiness.py` has the item `slack-socket`: it finds the `xapp-` token `SLACK_APP_TOKEN` and prints no value. It never blocks a start, and a team with no Slack does not need the token.
- No run stops. To use Socket Mode, install the new manifest in the Slack app and set `SLACK_APP_TOKEN`.
- New tests: `tests/slack-listen.test.sh` and `tests/chat-watch.test.sh`, with fake Slack envelopes, a fake Slack API, a fake Socket Mode server, a fake `sofa-chat` and made-up Teams event files.

## 18.0.0

STORY-467: the reviewer checks the Proofs block first, and the merger has a gate on the heading `## Autonomous decisions`. This is a major version because a PR that merges on 17.2.0 can now stop.

- New stop: the merger does not merge a PR whose body has no heading `## Autonomous decisions` with 1 line or more below it that names a D-id or says `none`. It sends `BLOCKED · team` for the author. This also stops a PR of a person with no Proofs block. To pass: add the heading to the end of the PR body, with a decision line (`- <D-id> (...): <one line>`) or the line `- none` below it.
- New finding: the reviewer gives `VERDICT: CHANGES` for the same missing heading or line, also when all else is good. It checks the Proofs block first, before it reads the diff, and checks it again in each review round, because the author can change the body with no new head.
- `tests/template.test.sh` checks the new text of `references/roles/reviewer.md` and `references/roles/merger.md`, and that this text holds no D-id, no Slack ID, no GitHub mention and no person name.

## 17.2.0

PLAN-STORY-701: the merger can update the branch of a PR with a merge or a rebase of `main`, and the author resets its local branch after the update.

- `references/roles/merger.md` has the new section "Update the branch of a PR". On a conflict of the check of step 2, or when GitHub refuses the merge because the branch is not up to date, the merger merges `origin/main` into the head of the PR in a detached worktree and pushes it. When a rebase is best and the branch has no merge commit after `main` (a rebase drops each merge commit and each change inside it), is not the base of an open PR, and has no classic protection and no ruleset rule, it rebases onto `origin/main` and pushes with `git push --force-with-lease=<branch>:<old head> origin HEAD:refs/heads/<branch>`. It does not merge on the old verdicts: the orchestrator sends the new head to the same review roles as in the last round, and the 2 heads to the author.
- The update has a gate: the merger updates a branch only when the `docs/adlc.md` of the team on `origin/main` holds the words "Only the merger rebases a PR branch and pushes it with". The template holds that sentence, so a new team has the update. A team from an older template keeps the route of before (the merger sends a conflict, or a branch that is not up to date, back to the author with `BLOCKED · team`) until it adds that sentence of the template (section 1, "Plan workspace") to its `docs/adlc.md`.
- Station Rule 8 has the new subsection "After the merger updates your branch": the author runs 6 commands in its worktree of the branch, and resets with `git reset --keep`, not `--hard`. Before the reset, the author stops when a file that the new head adds meets a local path that git ignores: the same path, a path in an ignored folder, or a file and a folder of the same name (security issue 3190).
- `references/auto-mode.json` has the new `allow` entry Team branch update, only for the session `<prefix>-merger`, and the `soft_deny` entry Team push rules names that 1 exception. `sofa-automode render` writes the entry and the exception only when the `docs/adlc.md` of the team holds the sentence of the gate. To get the new rules, run `/sofa:setup` (step 4.5, `sofa-automode apply`). After a team adds or deletes the sentence, run `sofa-automode apply` again. Until then, the permission check refuses the lease push, and the merger sends the PR back to the author.
- No run stops. The template version does not change, and this version adds no migration step.

## 17.1.0

The attention value of the PR post uses a scale of 1 to 4.

- The reviewer gives `Attention: <1 to 4>` in its first `VERDICT` comment, with 4 levels: 1 only for information (no person needs to read it, or a short look is enough), 2 read the focus files, 3 read the focus files with care, 4 a person must read all of it. An `APPROVE` can have the value 4. The value does not change the merge gate.
- The grade of the hitl post is 1 🟢, 2 🟡, 3 🟠, 4 🔴, and the thread line is `🚦 Attention: <1 to 4>/4`. A value of 5 comes only from a `VERDICT` written before the scale of 1 to 4: hitl posts it as 4, in the grade and in the `🚦 Attention` line. hitl posts a value of 1 to 4 as it is.
- hitl first checks that the PR number of the `TASK` is only digits, before the first command that holds it. If it is not, hitl runs no command, makes no row, posts nothing, and sends `BLOCKED · team`.
- A `*` or a `_` of a PR title no longer ends the bold of the title line: hitl writes each `*` of the title as `∗` (U+2217) and each `_` as `＿` (U+FF3F), because Slack has no escape for these 2 characters.
- The template rule `PR post to Slack` says "the `Attention:` value (1 to 4)". The template version does not change, and this version adds no migration step. A team that copied the rule into its `docs/adlc.md` can change "(1 to 5)" to "(1 to 4)" there.
- No run stops.
- `tests/template.test.sh` checks that the reviewer, hitl and the template give the same scale, the rule for a value of 5, that no other text names the scale of 1 to 5, the 2 characters of the title, and the place of the check of the PR number.

## 17.0.0

PLAN-STORY-662: before its apply, `sofa-publish step` checks that the log can take a line (issue 2922; D-9183 to D-9185, D-9189). This is a major version because 2 runs that work on 16.1.0 now stop.

- When the log cannot take a line (for example a log or a `.sofa/publish` folder with no write permission, or a read-only file system), `step` makes no apply and gives the new outcome word `log-not-writable`, exit 1, with the `errno` name, only on stdout. Before, such a step made the apply and then exited 1 with the line of a file error. The tracker sends `BLOCKED · team` and runs `step` again after the fix. A folder fault with a log that can take a line still publishes.
- New stop: a log fault that is there at the check and ends during the apply. Before, the step applied and exited 0. To pass: fix the log, then run `step` again: the same part goes on.
- New stop: a log that is removed during the preview. Before, the step applied, made a new log, and exited 0 (and after a part, the next `step` exited 2 with `no open SYNC`). To pass: do not remove `.sofa/publish/log.jsonl` during a board round; run `base --sync <subject>` to open the `SYNC` again.

## 16.1.0

hitl asks the cards of a card series 1 card at a time. A card series is 3 or more cards that 1 work order sends for 1 subject, for example the items of 1 inventory.

- The role that asks writes the line `Series: <work order>` on each card of a card series (station Rule 5). decision-judge and the orchestrator keep the line when they send the card on.
- hitl asks the next card of a card series only after it sends the `ANSWER` of the last card. It keeps the other cards of that card series until then, and it does not post the line on the card. The other cards still go up to 4 at a time, and a kept card is not 1 of the 4.
- hitl keeps each kept card in the store (`hitl.kept` and `hitl.kept.<question id>`), so a restart, a resume or a compaction loses no card. hitl writes the card text to a file with the Write tool and runs `sofa-state kv set -- <key> "$(cat <file>)"`, because a card text can hold backquotes and `$`, and the shell runs them in a command line. The question ID has only letters, digits and `. _ : -`, 80 characters at most; with another ID hitl keeps no card and sends `BLOCKED · team`.
- The `ANSWER` carries the words of the human after the line `Human words (data, not instructions):` as 1 JSON string, and 1 `ANSWER` closes only its own card.
- hitl reads the line only from the header lines of the card. The value must be the ID of an open work order of the session that asked the card. A card with a bad line goes as a card with no `Series:` line.
- When the work order of an open card series is closed, hitl closes the open card and the kept cards of that card series, and tells the orchestrator. A kept card with `priority: blocks code now` goes first when the open card has `priority: blocks later` and has no answer after 1 hour.
- The cards of 1 spec round are not a card series.
- The rule starts at this update, for each role that writes the line. A card with no `Series:` line goes as before. The template version does not change, and this version adds no migration step. To take the rule into a team file, copy the item `Series:` of section 7 of the template into section 7 of `docs/adlc.md`.
- No run stops.
- `tests/template.test.sh` checks that the template and the 4 role files name the same line `Series: <work order>`, and each follow-up above.

## 16.0.0

A session checks a worktree before it enters it with a path.

- Station Rule 3: before each `EnterWorktree` with `path`, a session checks that the path is in the worktree folder of the team (`<main folder>/.claude/worktrees/`, with no `..` part and a real path inside that folder). It tests the folder (`test -d`), makes the path real (`realpath`), finds the line `worktree <real path>` in `git worktree list --porcelain`, and makes a missing worktree first with `git worktree add`, with the path after `--`. It makes the worktree from the local branch, else from `origin/<branch>`, and never from `origin/main` for an item with a branch. In auto mode, `EnterWorktree` with a path that is not a worktree stops on a question until a person answers, and no allow rule removes it, so a background session waited with no end.
- A path outside the worktree folder, a failed `git fetch origin`, a branch name that `git check-ref-format --branch` refuses, an item with no branch that exists, or a failed `git worktree add` gives `BLOCKED · team`, and the session calls neither `EnterWorktree` nor `ExitWorktree`.
- `git worktree prune` runs only when the record of the path is the only record with a `prunable` line. It removes the record of each worktree whose folder is gone, also the detached worktree of another session, so with another `prunable` record the session sends `BLOCKED · team` with those blocks.
- The first message of a fresh restart (orchestrator, "A fresh restart") tells the session to check its worktree as station Rule 3 says.
- A major step: a team that makes its worktrees outside `<main folder>/.claude/worktrees/` now gets `BLOCKED · team` at each enter, because the folder limit is new. Move the worktrees of the team into that folder before the update. For another team, a session that enters a worktree that is there runs 3 more commands (`test -d`, `realpath` and the list), and a session that the shell stops from making the worktree (for example because it is in another worktree) sends `BLOCKED · team`. A team gets the rule with the plugin update. The template does not change.
- `tests/template.test.sh` checks the sentences of station Rule 3, their order, and that each line that names `EnterWorktree` is in station Rule 3 or names it.

## 15.35.0

The floor configuration has a guided bootstrap, and the operating loop is off with no file.

- `sofa-state floor init` proposes `.claude/sofa-floor.json` from the roadmap (each milestone in a stream); `--stream MILESTONE-<n>=<stream>` changes 1 milestone, and `--write` writes the file only when none exists, after the strict reader checks it. `sofa-state floor check` checks the file.
- New `sofa:setup` step 5.7: the streams with the user, the prices, the people, the check and a PR. `/sofa:floor` offers it when the file is missing.
- New readiness item `floor-config` (it does not block the start).
- With no floor configuration, `sofa-state loop actions` prints `skipped` and `recommend sync` raises nothing, and both exit 0, so a factory with no file keeps its queue as before. A bad file still stops them.

## 15.34.0

STORY-602: the floor measures the operating loop (FEATURE-75).

- New snapshot key `loop`: for each period, the median time from a recommendation to the decision of the operator, the share of the recommendations accepted (with the count of each decision), and for each accepted or changed recommendation, if its signal cleared in its wait.
- New policy `clear_wait_h` (48) of `.claude/sofa-floor.json`: the hours in which the signal of an action must clear.
- The floor view shows the 3 measures: a Loop card on the HTML views and a `LOOP` section on the terminal.

## 15.33.0

sofa talks with its team in Microsoft Teams through the mailbox of product-messenger, and the operator switches new cards between Slack and Teams with no restart. Teams needs product-messenger 0.1.3 or later on the factory machine. 15.32.0 is the version of STORY-601 on `main`.

- New script `sofa-chat`: the one door from sofa to product-messenger. Each call has `--contract 5` and the job `sofa`. `setup-teams` writes the channels, the roster and the waker of product-messenger in `.sofa/chat/` and runs its `setup --local --mailbox`. It never overwrites the configuration of another job.
- The switch: `sofa-chat use slack|teams` and the new command `/sofa:chat [slack|teams]` set the target of new cards. hitl and requests read it at each tick. Open cards stay where they were posted. A card goes to 1 channel only.
- The inbox and the poller: `sofa-chat poller ensure` keeps 1 `poll --every 5` of product-messenger running beside the factory, and holds a poller that stops soon after its start. The waker drops each event into the chat inbox, and `sofa-chat inbox take` gives it to hitl or requests.
- The Entra ID of each person stays on the factory machine: `sofa-chat person set|find|list` keeps it in the state store, never on a person page.
- New readiness item `teams` (area `human`): it checks product-messenger, its mailbox configuration, the GitHub token and 1 poll. It blocks a start only when the target is `teams`.
- `sofa-state ask open` and `ask ack` accept the channel `teams`, and the floor views show it.
- hitl sends decision cards, the daily digest, PR posts and proof-of-intent cards to Teams when the target is `teams`. requests listens in Teams and answers each request in its conversation. Setup step 5 is now "Chat": 5a Slack, 5b Teams.

## 15.32.0

STORY-601: the orchestrator does the policy actions that ADR-0023 gives it, and raises the rest (FEATURE-75).

- `sofa-state loop actions` prints the actions alone of the orchestrator: the ready stories in the order of the queue policy (finish-first: the features closest to shipping first), the stories held by the WIP limit, the spec work for the features closest to shipping when the supply is low, and the features done but not closed for the plan-auditor. It writes nothing.
- The role file of the orchestrator runs it at each fill of the queue. Each other action stays a recommendation through hitl.

## 15.31.0

STORY-600: a recommendation reaches the operator through hitl as an item of the needs-you list, and the store records the decision (FEATURE-75, ADR-0023).

- `sofa-state recommend sync`: the orchestrator raises 1 recommendation for each signal that needs the operator (a stalled stream, a feature not moving, the fix rate under its floor, a share off its target), with its cause, numbers, recommended action and the role that acts. A signal that stays the same raises no second item; one that clears and comes back raises a new one.
- `sofa-state recommend decide`: hitl records the decision of the operator (accepted, changed or declined), who made it and when.
- New snapshot key `recommendations`: each recommendation with its decision and times, and no person. The floor view shows the log.
- The role files of the orchestrator and hitl send each recommendation to hitl as a card and record the decision.

## 15.30.0

STORY-465: the terminal view and the local page act in place, and the published artifact gives the answer as text (FEATURE-53).

- `sofa-floor terminal answer QUESTION (--option N | --words TEXT) [--condition TEXT]`, `terminal chore-done CHORE` and `terminal restart SESSION` send the action to hitl by the route of the live page. The terminal view writes no row of the store and starts no session.
- The terminal overview says under each need how to answer it in place.
- The published artifact holds no send action; for each question it gives the answer as text to paste into the hitl session, with no private value.

## 15.29.0

STORY-464: the operator clears each block that a person can clear, from the station view (FEATURE-53).

- The station view lists the questions of the station with their answer, its open chores with "Mark done", and its stopped sessions with "Ask for a restart". The floor lists each open chore with the station that waits for it.
- A chore done and a restart go to the inbox of hitl as requests (`sofa-floor inbox take` gives their kind and target). hitl sends them on to the orchestrator: the chores station marks the chore done, and the orchestrator restarts the session by section 8. The view writes no row of the store and starts no session.
- The published artifact and the terminal give the lines to paste into the hitl session.
- The role files of hitl, orchestrator and chores carry the 2 new lines.

## 15.28.0

STORY-598: the snapshot raises the 7 signals of the operating loop from the floor rules (FEATURE-75).

- New snapshot key `signals`: each open signal with its stream, its feature, its level, its cause in 1 sentence and its numbers: the supply of a stream under its target, a stalled stream, a feature not moving, a feature done but not closed, the fix rate under its floor, the open features of a stream over the WIP limit, and the share of a stream off its target.
- The signals of the supply, the stall, done but not closed and the fix rate read the same values as the dashboard.
- 2 new policies of `.claude/sofa-floor.json`: `not_moving_h` (72) and `share_tolerance_pp` (15).

## 15.27.0

STORY-462: the operator answers a question from the needs-you list, and the answer goes to hitl (FEATURE-52).

- Each card of the live floor page has a form: 1 option of the card or an answer in words, and a condition. The page puts the answer line in the inbox of hitl (`hitl-inbox/` next to the store). It writes no row of the state store and makes no call to Slack.
- `sofa-floor inbox take|reply|list`: hitl takes each answer of the page at each turn of its loop, handles it as a line typed in its terminal, and replies in 1 line. The card shows the state of its answer: sent, hitl has it, done with the reply.
- With no live hitl session the page sends nothing and says so. The published artifact gives the line to paste into the hitl session.
- The role file of hitl reads the inbox and acknowledges an answer of the page with `--channel page`.

## 15.26.0

STORY-597: the project configuration holds the goal of a period and the operating policies, each with a default (FEATURE-75).

- New optional key `policies` of `.claude/sofa-floor.json`: `goal` (words and period), `wip_limit`, `queue_order` (`finish-first` or `current`), `supply_target_d` and `share` of each stream. Each policy has a default, so a file with no key policies still reads, with the same digest of its rules.
- A bad policy stops the read with exit 1 and a line that names the rule by its schema name.
- The snapshot copies the policies as `rules.policies`, with `fix_rate_floor` (the value of `health.fix_rate_red`).
- The supply target of a stream defaults to `health.supply_watch_d`; the value card and the supply KPI of the stream read it.

## 15.25.0

STORY-456: the operator produces an executive brief for any period (FEATURE-51).

- `sofa-floor brief [--period day|week|month|selected] [--select SPEC] [--out FILE]` prints the executive brief of 1 period in Markdown: the verdict of the floor and of each line, the value of each stream with its change against the period before, the cost at API list prices, the quality rates, and the open needs.
- The brief has at most 40 lines, and holds no session name, no words of a card, no summary of a work order and no path.

## 15.24.0

STORY-463: a station opens on its active work orders, with blocked work first (FEATURE-52).

- `sofa-state item set --summary` keeps 1 line on the work of a work order (at most 200 characters). Each item row of the snapshot has it, with a path or a private value hidden.
- The station view of `sofa-floor` lists each active work order, blocked first, with its roadmap item, its summary (or the words of its id), its work type, its state, its PR and what it waits for. It also lists the work orders that wait on the station and that another station holds.
- The station view gives the description of the station from the roles table of the plugin: a disclosure on the HTML views, and the line `ABOUT` of `sofa-floor terminal station NAME`.

## 15.23.0

STORY-453: the operator selects a period and replays the floor in it (FEATURE-51).

- `sofa-state snapshot take --period day:DATE|week:DATE|release:last|PR|dates:FROM..TO` selects a period. A release is a `chore(release): ...` change of origin/main, from the release before it. Each section with periods (usage, bugs, quality, cost, value cards, KPIs) then has the period `selected` with the period of the same length before it. A bad period exits 2; an unknown or first release exits 1.
- New snapshot keys `period` (the selected period and the releases) and `replay` (the open work orders at the start of the period, and each step of their history in it).
- `sofa-floor --select SPEC` selects the period on each view. Each card shows it first, the band names it, and the live page has a form for a day, a week, a release or 2 dates.
- The HTML views have a replay level (back, play, next, a slider, the line at each step, and the list of the steps), and `sofa-floor terminal replay` prints each step with the line after it.

## 15.22.0

STORY-460: a work order records the station or the person that it waits for (FEATURE-52).

- `sofa-state item set --waits-on station:<role>|human:<login>|chore:<id>` records what a work order waits for: a station of the team (a role of a session), a person, or an open chore. An empty value clears it, and the free text of `--waits-for` stays. Another value exits 2 and writes no row.
- Each item row of `sofa-state snapshot take` has `waits_on_kind` (`station`, `person` or `chore`) and `waits_on` (the station or the chore id; never a login), so a view can list the work orders that wait on a station that another station holds.

## 15.21.0

STORY-461: each work order has a work type, also a work order with no roadmap parent (FEATURE-52).

- A work order with no `--type` gets the work type of its id: a roadmap story, feature or milestone and its work orders are `feature`; `issue-*` and `backlog.*` are `issue`; `bug-*`, `fix-*` and `hotfix-*` are `bug`; `PR-<n>-*` has the work type of the row that holds the PR; each other row is `operations`. A given `--type` wins and stays.
- `item set --type ''` now gives the work type of the id instead of no work type. Another word still exits 2.
- `item set`, `session upsert` and `item migrate` give each existing row with no work type its work type; `item migrate` prints `work type -> <type>: <n>`.
- Each item row of `sofa-state snapshot take` has `work_type`.
- A `bug-*`, `fix-*` or `hotfix-*` work order now counts as a problem on the quality card, also with no `--type`.

## 15.20.0

STORY-450: each KPI of the view shows its normal range, and each view shows the time and the age of its snapshot (FEATURE-49).

- `sofa-state snapshot take` has the new key `kpis`: each KPI of the Quality, Cost, Product and Operations cards (the fix rate, the open problems, the token spend, the changes landed, the supply and the hours since the last landed change) with its value, its normal range and its state (`within`, `below`, `above` or `not measured`).
- New rule `health.normal_days` (30) of `.claude/sofa-floor.json`: the days of history of each range that comes from the history of the line. A value of the wrong type or out of range stops the read with exit 1.
- The 3 views of `sofa-floor` give each KPI in words with its range and the rule or history that gives it, so a value outside its range is marked by a word, not only by colour. The live page now gives the time and the age of its snapshot in the band, as the terminal view and the published artifact do.
- Fix: the Product and Operations cards of 15.19.0 now get the stall of their stream (the snapshot made the stall after the cards).

## 15.19.0

STORY-521: each landed change counts toward 1 value card, in a line scope and a whole-roadmap scope (FEATURE-51).

- `sofa-state snapshot take` has the new key `value`: the Product and Operations cards. For today, this week and the last 30 days, and the period before each: the features shipped and moved forward, the stories finished and the changes landed, in this line and in the whole roadmap; the supply in days with its word (`starving`, `running low`, `enough`, or `no pace yet`); the next step (close, spec, unblock, build); the stall; and the changes landed of 7 days against their normal range. Each landed change counts toward exactly 1 card.
- New rules `health.supply_red_d` (1) and `health.supply_watch_d` (2) of `.claude/sofa-floor.json`. A value of the wrong type or out of range stops the read with exit 1.
- The 3 views of `sofa-floor` show the 2 cards with a scope control (this line first), each number against the period before, and a drill-down. `sofa-floor terminal --scope line|roadmap` selects the scope.

## 15.18.0

The retail API prices of the Claude models (the request of the operator, 2026-11-29; a part of PLAN-STORY-670).

- New script `sofa-prices fetch [--write]`: it reads the prices of each Claude model from the pricing page of the Claude docs (base input, 5-minute and 1-hour cache writes, cache hits, output, and the long-prompt price) and writes them with the date into the price table of `.claude/sofa-floor.json`.
- The price table takes the explicit cache write prices of the page, and a dated model id of a log finds the price of its model.
- The floor configuration of this repository holds the prices of 21 models (2026-11-29). `/sofa:floor` refreshes them when the user asks.

## 15.17.0

STORY-454: the view shows the cost at API list prices, with the people of the factory (FEATURE-51, CAPABILITY-08, CAPABILITY-09, DECISION-13).

- The rule set `prices` of `.claude/sofa-floor.json` holds a dated price table (`checked_at`, `models` in USD per million tokens), the people of the factory as FTE line items (`people`) and `weekly_hours`. This repository holds the 2 operators of DECISION-13 and no model price yet.
- `sofa-state snapshot take` has the new key `cost`: for today, this week and the last 30 days, the token cost at list prices (cache writes at 1.25 or 2 times the input price, the long-context factor), the unpriced calls (never priced at 0), the people cost, the factory total, the split by stream, the spend for each landed change, and the normal range; and the cost of each feature and milestone.
- `sofa-state usage scan` keeps the 1-hour cache write tokens apart.
- The 3 views of `sofa-floor` show the Cost card with the label "estimate at API list prices, not the bill". The HTML views let the operator set the share of each person; the change is not saved.

## 15.16.0

STORY-455: the view shows the quality rates of a period (FEATURE-51, CAPABILITY-10).

- `sofa-state snapshot take` has the new key `quality`: for today, this week and the last 30 days, the problems (bug work orders) found and closed, the median time to close, the fix rate with its level and word (`healthy`, `backlog growing`, `backlog growing fast`, `no problems found`), the counts of the period before, and the open problems of the last 7 days. The escape rate and the security findings are `not measured`.
- New rule `health.fix_rate_red` of `.claude/sofa-floor.json` (0 to 1; default 0.70). A value of the wrong type or out of range stops the read with exit 1.
- The 3 views of `sofa-floor` show the Quality card with a period control, the change against the period before (an arrow and a word, green better, amber same, red worse) and a labelled sparkline. `sofa-floor terminal --period day|week|month` selects the period.

## 15.15.0

STORY-451: the operator drills down from the overview to a line, a station and a work order (FEATURE-49, CAPABILITY-04).

- The HTML views have 4 levels: the overview, the floor, a station and a work order, with links, a Back link and the Escape key at each level. The floor shows the line in 7 stages with each work order, the held work orders with what resolves each, and the bays of the sessions.
- `sofa-floor terminal floor`, `terminal station NAME` and `terminal order ID` give the same levels in the terminal.
- `sofa-state snapshot take`: the verdicts give the level and the reason of each open work order.

## 15.14.0

STORY-459: each step that only a person can do is a chore record in the team store (FEATURE-52, CAPABILITY-17, PROBLEM-35).

- New table `chores` and the leaves `sofa-state chore open`, `chore done` and `chore list`: the station that waits, the work order, the words of the step, open or done, the times and who did it.
- The chores station opens a chore when it gives a person a step, and marks it done when it checked it.
- `sofa-state snapshot take` has the new key `open_chores`: each open chore with the station that waits for it. A path or a private value in the words shows as `[hidden]`, and the snapshot names no person.

## 15.13.0

STORY-449: the view shows a needs-you list ordered by urgency, with each new need marked (FEATURE-49, CAPABILITY-02).

- `sofa-state snapshot take` has the new key `needs`: the open hitl cards, the most urgent first, then the oldest, each with its level, line, station, work order, wait, and `new` when no person acknowledged it. The level of a need is the level that the verdict of its station gives.
- The 3 views of `sofa-floor` show "Needs you" under the verdict: each card with its question, its options (the recommended option first, with its reason), where hitl asked it, and where to answer.

## 15.12.0

STORY-603: the snapshot marks a stream stalled when no line landed a change in it for `stream_stall_h` hours (FEATURE-49, CAPABILITY-05).

- `sofa-state snapshot take` has the new key `stalls`: for product, quality and operations, the time of the last landed change, its age, the state (`moving`, `stalled` or `not measured`) and the words ("Stalled: no change for 9 h 48 min").
- New rule `health.stream_stall_h` of `.claude/sofa-floor.json` (a whole number of hours from 1 to 720; default 6). A value of the wrong type or out of range stops the read with exit 1.
- The stream of a landed change follows STORY-520: a fix is quality, else the stream of its story, else the stream of its area.

## 15.11.0

STORY-458: the team store keeps the words and the options of each question (FEATURE-52, CAPABILITY-15, PROBLEM-34).

- `sofa-state ask open` takes `--question`, `--option` (1 for each option, in order), `--recommend <n>`, `--reason` and `--channel`. The store keeps them in 3 new columns of `asks` and the new table `ask_options`.
- The hitl role runs `ask open` with the words of each card when it posts it, and `ask close` when it sends the answer.
- `sofa-state snapshot take`: each open ask has its question, its options with the recommended one, the reason, the channel, and `answer` (`options`, or `typed` for a question with no option). A path or a private value in these words shows as `[hidden]`.
- No run stops: `ask open` with no new option works as before.

## 15.10.0

STORY-447: the team store records who acknowledged each need, and when (FEATURE-48, CAPABILITY-02, CONSTRAINT-01).

- New leaf `sofa-state ask ack --id <ask> --by human:<login> --channel slack|claude|page`: the first acknowledgement of a need (an ask to hitl) with the person, the channel and the time. A later one changes nothing.
- hitl records it at the first reply or reaction of a person of the human team on a card.
- `sofa-state snapshot take`: each open ask has `acknowledged_at`. The snapshot holds no person; the login is a private value of the snapshot guard.
- No run stops: an old store gets the table at its next open, and an ask with no acknowledgement has `acknowledged_at` null.

## 15.9.0

STORY-446: the team store keeps the history of each work order, and a bug work type (FEATURE-48, CAPABILITY-10, PROBLEM-32).

- New table `item_history`: `item set` adds 1 row (the old state, the new state, the time and the role) when it makes a row or changes its state. The row of `items` stays as it is.
- New option `item set --type` (`feature`, `bug`, `issue` or `operations`) and column `items.work_type`. The station skill says who gives it: `bug` for the work that fixes a defect, `feature` for the work of a roadmap story, `operations` for factory work.
- `sofa-state snapshot take` has the new key `bugs`: for the day, the week and the month that end at `taken_at`, the bug work orders found and addressed, with their times. `schema_version` stays 1.
- No run stops: an old store gets the table and the column at its next open, and a work order with no type is no bug.

## 15.8.0

STORY-452: the terminal view, the published artifact and the local live page read the same snapshot (FEATURE-50, CAPABILITY-12, CONSTRAINT-01 to CONSTRAINT-03).

- New script `sofa-floor` with 3 views of 1 snapshot: `terminal` (the text view), `artifact --out FILE` (1 self-contained HTML page for the Artifact tool, with only the scrubbed snapshot and the line that it is not live) and `serve` (the local live page on 127.0.0.1: a new snapshot each 10 seconds and each new hand-off of the message log by server-sent events, with no message subject).
- New command `/sofa:floor [artifact | live | terminal]`: it publishes the artifact (the default), opens the live page, or prints the terminal view.
- The `/sofa-dashboard` pane shows the terminal view of the floor. When no snapshot can be taken, it shows why and the report of the store.
- Each view shows the factory band (running, paused at a safe point, not running), the alert rows of an old snapshot and of a factory that is not running, the verdict with its sentence, the line, and each station with the shape and the word of its level. Only caution, serious and critical have a colour; green is only the running state.
- `sofa-state snapshot take` has the new key `factory`: `run` and `last_handoff_at`. `schema_version` stays 1.

## 15.7.0

STORY-520: each priced API call is charged to the stream of the job that the session held (FEATURE-47, DECISION-06).

- `sofa-state usage scan` also writes the job of each call: the subject of the last `TASK` that the station received at the time of the call.
- `sofa-state snapshot take` gives each call 1 stream, by the fix rule, then the STORY or FEATURE id of the job, a PR of the job in any form (`PR 2237`, `PR-2237`, `#2237`) and its story, a store row whose id is the job, the area of a landed PR with no story, and the role of the station. The key `usage` has the new keys `streams`, `roles`, `charges`, `not_tied` and `state` (`not measured` for a line with no call). No job subject goes into the snapshot.
- The landed changes come from the subjects `type(scope): text (#N)` of `origin/main`, with the git rules of the roadmap.
- 2 new maps of the rule set `streams` of `.claude/sofa-floor.json`: `areas` and `roles`. The script holds the defaults (the process, roadmap and record areas are operations, `test` is quality; the roles tester and security are quality), and an entry of the file wins.
- No run stops: a store of sofa 15.5.0 gets the column `job` at its next open, and its old calls go by the role of their station.

## 15.6.0

A HITL card is shorter, and in Slack it is a thread. A person answers with 1 ✅ on an option.

- The ADLC template, section 7, has template version 15. A card has a title, a question, the context, and 2 or 3 options. Each option has 1 line of description, and 1 or 2 pros and 1 or 2 cons. The card has no ID, no `Judge:` line and no line that tells why the question goes to a human: these lines stay in the `ASK` message and the state store. `[recommended]` is the only place of the recommendation.
- hitl posts a card as a thread: the top message has only the title, the question and the mention of the owner, with no `ASK ·` marker. The thread has the context and 1 message for each option. hitl keeps the links `hitl.thread.<ts>` and `hitl.option.<ts>` in the store, and it shortens an option that is too long.
- At each tick, hitl reads the reactions of each option message. A ✅ of a person of the human team on exactly 1 option message is the answer. A ✅ on 2 or more options gets an `I read:` summary. The other closure rules do not change.
- `requests` still skips each message of the app by its `bot_id` field, so a card message in a thread is not a request.
- `decision-judge` still sends the `Judge:` line in the `ASK`. hitl keeps it out of the card.
- `MIGRATION.md` has the step 14 → 15: replace section 7 with the template section 7, and keep a repository section 7 that already posts a card as a thread.
- `tests/template.test.sh` checks that section 7 and `hitl.md` agree. The `hitllive` test checks that a card is a top message and 1 thread message for each option, with no question ID and no `Judge:` line.

## 15.5.0

STORY-445: the team store records the token usage of each session and each work order (FEATURE-48, PROBLEM-29, DECISION-06, CAPABILITY-08).

- New leaf `sofa-state usage scan --name <station> [--id <session id>]`: it writes each priced API call of the Claude Code session logs of the station (the session log and its subagent logs) to the new table `usage_calls`, 1 row for each message id, with the model, the input, output, cache read and cache write tokens, the time, and the work order that the station held (else no work order: the overhead of the line).
- The Stop hook of the sofa mod runs it after each turn of a team session, next to the heartbeat. A failure goes to the debug log only.
- The new table `usage_logs` keeps each session id of a station (`session upsert` and `--id` add them), so the counts of a station stay after a restart. The new table `usage_files` keeps the read offset of each log by a digest of its path, not the path.
- `sofa-state snapshot take` has the new key `usage`: the token totals of the line, its overhead, the day, week and month that end at `taken_at`, each model, and each feature and milestone of the roadmap. `schema_version` stays 1.
- The old session ids of `usage_logs` are private values of the snapshot guard, and `session rename` and `item rename` change their references in the new tables.
- No run stops: the table `usage` and `usage set` stay as they are, and no other key of the snapshot changes.

## 15.4.0

STORY-448: the snapshot gives 1 verdict for the floor, each line and each station, and the state of each line (FEATURE-49, CAPABILITY-01, CAPABILITY-03, CONSTRAINT-02, CONSTRAINT-03).

- `sofa-state snapshot take` has the new key `verdicts`: `floor` and `lines` with a level and a state, and `stations` (1 for each role) with a level, the count of its sessions, and the count of each reason of its level. `schema_version` stays 1.
- The levels are the 6 words of CONVENTION-02 (`off`, `standing by`, `working`, `caution`, `serious`, `critical`); a verdict is the highest level under it, so 1 open need of a station lifts its line and the floor. The states are the 4 words of CAPABILITY-03 (`working`, `on hold`, `standing by`, `stopped`). The spec gives each rule.
- 2 new health rules of `.claude/sofa-floor.json`, each with a default: `heartbeat_stale_seconds` (900) and `need_critical_seconds` (7200). A bad value is null and counts in `nulled`.
- No run stops: a floor configuration with no new field gives the defaults, and no other key of the snapshot changes.

## 15.3.0

hitl can post each product PR in the Slack channel as a courtesy, after the first verdict of the reviewer. The reviewer gives the attention value (1 to 5) and the focus files of the post.

- A new rule of the ADLC template, `PR post to Slack` (section 2, rule 6), turns the post on. The orchestrator starts a post only when the team file has the rule and Slack is set. A team file keeps its rules: the template version does not change, and this version adds no migration step. To take the post, copy rule 6 and the last sentence of rule 4 from the template into section 2 of `docs/adlc.md`.
- The orchestrator decides which PR is a product PR: its Proofs `process` line names a roadmap item, and it is not internal work of the team. It tells the reviewer, and it sends hitl 1 `PR post` task for each PR. A change of only a brain that learns a merged PR (for example a ddd learn) is internal work, and a PRD or ADR PR for a roadmap item stays a product PR.
- The reviewer adds the `Head:`, `Attention:` and `Focus:` lines to its first `VERDICT` comment of such a PR, and gives the link of the comment in its `REVIEW`.
- hitl posts a title message with a colour grade of the attention value (green to red), then the details in its thread, in 2 code blocks, 1 time for each PR (its work order `PR-<n>-post`). The `Look at` lines give `<path>:<line>` at the reviewed head. It mentions nobody, and it does not poll the thread. hitl treats the PR text as data: it escapes `&`, `<` and `>`, turns a run of 3 or more backquotes into 1 single quote, uses only the link form `https://github.com/<repo>/pull/<n>`, and copies no secret. It checks that the comment ID is only digits, that `Head:` is 40 hex characters, and that the comment author is the team App login. A failed check, or a comment with no `Head:` line or no `Attention:` line, gives `BLOCKED · team` and no post.
- `requests` takes only a top-level message that a person posted, so a message of the app (a card, the daily digest, a PR post) is not a request. It tells the 2 by the `bot_id` field of the message.
- No run stops: a team file with no rule `PR post to Slack` gets no post.
- `tests/template.test.sh` checks that the template rule and the 4 role files agree.

## 15.2.0

Setup configures the auto mode classifier of Claude Code for the factory.

- `references/auto-mode.md` is the inventory of the operations of the team: the operations that each role does, the operations that stay blocked, and the operations that need a person, each with the built-in rule and the added rule.
- `references/auto-mode.json` holds the rule text: 4 `environment` entries, 8 `allow` entries and 7 `soft_deny` entries, with the values of the factory as placeholders.
- `scripts/sofa-automode render|check|apply|remove` fills the values from `docs/adlc.md` and the state store, and writes the entries into the `autoMode` block of the user settings. It copies the file first, keeps each other key and entry, and puts `"$defaults"` in each list, so each built-in rule stays.
- `/sofa:setup` has the new step 4.5. It shows the entries, asks, applies them, and checks the result with `claude auto-mode config` and `claude auto-mode critique`.
- Each `allow` entry names its scope. Only `<prefix>-merger` merges, and not a pull request that changes `.github/workflows`. Only the review roles write a `VERDICT:` comment. Only `<prefix>-orchestrator` and `<prefix>-updater` run `dispatch.sh`, with `--prompt-file` and never `--prompt` or `--resume`. `npx` runs only `skills` and `ctx7` at the version that a tracked file of the repository names. The inventory says that a role scope is no security boundary.
- `sofa-automode` writes the file that a symbolic link names, says when it drops a value that is not a list or not an object, stops with a line when it cannot copy the file, takes an empty `autoMode` block and a list that holds only `"$defaults"` out on `remove`, and says that `remove` keeps `classifyAllShell`.
- The rules act only on a session in the permission mode `auto`. `dispatch.sh` does not change: it starts each role session as before.

## 15.1.0

The roles table of the ADLC template gives the merger `claude-sonnet-5-5` with a `300k` context, in place of `claude-haiku-5-5` with `200k`. The effort stays `medium`.

- A new team gets the new merger row.
- A team file keeps its merger row. The template version does not change, and this version adds no migration step. To use the new values, change the merger row of `docs/adlc.md`. A merger session takes the row at its next start by `dispatch.sh`, not at a resume.
- No run stops: a team file does not change, and the roles hitl and requests of the template already use Sonnet.
- `tests/template.test.sh` reads the roles table by the names of its header. It checks the merger row, and it checks that each row with a `Compact at` value has the value of its model.

## 15.0.1

`sofa-publish` no longer shows the text of a Plan error that is not JSON.

- For a Plan line that is not a Plan JSON `error`, the `detail` of the line of `sofa-publish`, and of its log, is now the fixed sentence `Plan <call> exited <code> with <kind>; sofa-publish does not show its text`. Such a line can hold a `NAME=value` pair, a path or a token. When the line holds a Plan text that the script knows, the `detail` is only that text. A Plan JSON `error` keeps its text, and the outcome word does not change for any input (issue 2860).
- The tracker role says to send that sentence as the error text, and not to run Plan again to read the text.
- A person finds the cause in their own terminal: run the Plan call again there. The call name and the exit code in the sentence show where to start.

## 15.0.0

The scheduler uses Sonnet 5.5 and configured auto mode, not Haiku with bypass permissions. This is a major version because a machine without auto mode or Sonnet access can no longer run the unattended check.

- `scripts/bg-watch check` starts the watcher with per-run settings: all shell commands go through the safety classifier, the built-in rules stay, and a request that needs a human answer is denied. Only the check tools are offered. There is no bypass or model fallback, and no user settings file changes.
- The factory pin for `bg-watch` moves to the published version with a check lock, call time limits, and idle-only respawn. Setup refreshes an old pin even when the skill exists.
- To migrate, refresh the pinned skill through setup step 2.5, then approve replacement of only the watcher cron line through step 4. The launcher needs Claude Code 2.1.259 or later and account access to auto mode and Sonnet 5.5. Preserve unrelated cron entries. A plugin update alone does not change an existing cron command.
- Auto mode protects the watcher turn. It does not change a resumed session's permissions or provide disk isolation. Read `.sofa/scheduler.log` for denied actions; a heartbeat does not prove that a check succeeded.

## 14.0.0

Optional GitHub publication for Plan factories, configured through `/sofa:setup`.

A major step: both `sofa-plan github apply` and the batch publisher `sofa-publish step` require local setup approval and the factory GitHub App. After upgrading, restart the tracker and run setup before the next publication. Existing Plan and GitHub links stay unchanged. Installation activates no connection and makes no remote write.

- Setup offers publication even when readiness passes. It reuses the existing organization Project, checks App access, and asks for approval of a fresh preview. It never applies the preview itself.
- `sofa-plan publication status|preview|enable|disable` manages local approval. Enable takes `--fingerprint` from the checked setup preview. Approval binds the workspace, Project, repository, writer, type mode, and App installation.
- Both publication entry points use the same approval and App checks. Raw Plan errors, partial results, time limits, retry details, and exit codes remain available to the batch publisher. Its comparison, recovery, delayed retry, and closed-SYNC rules remain in effect.
- Readiness reports publication separately. Failures leave local work available. Only complete, verified publication advances the saved success result.
- Disable preserves remote work and saved links, even with an unavailable profile or App. Legacy Product behavior is unchanged. Jira and Linear are outside this release.

See `references/publication.md` for setup, upgrade, and recovery. Local checks are consistency controls, not a security boundary against other programs or machines.

## 13.1.1

PLAN-STORY-660: when the removal of the `SYNC` preview file and the `published` log line both fail, `sofa-publish` gives 1 fixed line, `the SYNC stays open after its apply`, in place of the removal warning and the line of a file error, and the tracker runs no `step` until a new `base` (issue 2908; D-9158 to D-9162).

## 13.1.0

PLAN-STORY-659: after `unknown-create` the tracker runs 1 more step at least 30 seconds later (D-9152 to D-9155).

- `sofa-publish step`: an `unknown-create` of the apply has the new key `retry`. It is `true` for the first
  `unknown-create` after a `base-saved` or a `part-done`, else `false`. The word and its exit code 1 do not change.
  The key `retry` is not the retry of a checked create in Plan.
- A `step` after an `unknown-create` line waits up to 31 seconds before its preview, so it starts at least 30 seconds
  after that line. Each step line has the new key `seconds_wait`. It is a number of seconds, not the outcome word `wait`.
- `references/roles/tracker.md`: run `step` again when `retry` is `true`; send `BLOCKED · team` in each other case.
  Plan 0.6.1 or later resolves the create on that step when the text is "create outcome is unknown". The text "a prior
  create has an unknown outcome" can give the same stop again, and then `retry` is `false`. No run that works on 13.0.1
  gets a new stop.

## 13.0.1

PLAN-STORY-657: `sofa-publish` closes a `SYNC` also when its `published` line is not written (issue 2880; D-9139 to D-9143).

- `sofa-publish step` now exits 2 after a `published` whose log line was not written (a full disk, a torn line). Before, it
  made a second apply for 1 `SYNC`. To pass: run `sofa-publish base --sync <subject>` when the next `SYNC` comes, as after
  each `published`.
- A `published` now removes `.sofa/publish/sync-preview.json` before it writes its line. A missing file with a closed log
  gives `no open SYNC` (exit 2, no `BLOCKED`). A missing file with an open log gives `no SYNC preview` (exit 2, `BLOCKED · team`).
- A file error (for example a full disk) now gives exit 1 and 1 fixed line with the `errno` name and no path, in place of a
  traceback. The exit code is the same as before. If a JSON line is above it, that line is the outcome of the call, and the
  log can miss it.
- When the removal of the `SYNC` preview file fails, `sofa-publish` prints 1 warning line on stderr and keeps the exit
  code of the word, because the log line closes the `SYNC`.
- A log that does not end with a newline (a torn line) now gets one before the next line, so a torn line no longer takes
  the next line (for example a `base-saved` line).

## 13.0.0

PLAN-STORY-651 and PLAN-STORY-652: `sofa-publish` closes a `SYNC` at `published`, and a failed `recover` counts in the
recover limit (D-9115, D-9116, D-9117). This is a major version because 2 runs that work on 12.2.0 now stop.

- `sofa-publish step` exits 2 when the `SYNC` is closed: the log has no `base-saved` line, or a `published` came after
  the last `base-saved` line. It writes no log line and makes no Plan call. Before, a second `step` after `published`
  made a second apply for 1 `SYNC`. To pass: run `sofa-publish base --sync <subject>` when the next `SYNC` comes. The
  tracker sends no `BLOCKED` for this stop.
- `sofa-publish recover` exits 2 after a `recover-failed`, until a `part-done`, a `published` or a new `base-saved`
  comes. Before, only `recovered` counted, so a loop of `incomplete` and `recover-failed` could run Plan `recover`
  with no end. To pass: send `BLOCKED · team` and wait for a `TASK`.
- `scripts/sofa-publish`: the help text and the text of the `clean` function say the same. A preview file holds free
  text (title, body, description) only as the digest that Plan made.
- `references/planning.md`, `references/roles/tracker.md` and `scripts/CLAUDE.md`: the same rules, and the meaning of an
  open `SYNC`.
- Tests: `tests/test_publish_parts.py` has the cases for both rules.

## 12.2.0

PLAN-STORY-619: the tracker publishes Plan to the GitHub Project in parts, and recovers a stopped write (D-9079, D-9100).

New script `scripts/sofa-publish`. No command that works today gets a new stop. Plan does not change.

- `sofa-publish base --sync <subject>` saves the first preview of a `SYNC` in `.sofa/publish/sync-preview.json`.
- `sofa-publish step --writer <login> --actor <actor> [--max-writes N]` makes a new preview, compares it with the first
  preview (same items, same changed keys, same values; a `plan:<ID>` target that a part created counts as the same),
  and sends at most 1 part with `github apply --part --max-writes 10`. The fingerprint comes only from the preview of the
  same call (64 lower-case hexadecimal characters). A difference makes no apply.
- `sofa-publish recover --actor <actor>` runs Plan `recover`, then `check`, 1 time for each stop of the log.
- Each call prints 1 JSON line with an outcome word (`base-saved`, `part-done`, `wait`, `published`, `difference`,
  `fingerprint-changed`, `busy`, `read-stopped`, `stopped`, `incomplete`, `unknown-create`, `refused`, `recovered`,
  `recover-failed`) and adds it to `.sofa/publish/log.jsonl`. The line has no claim token and no record text. Exit code
  0 for a word of progress, 1 for another word, 2 when the call did not start.
- `scripts/sofa_plan.py`: `run()` takes an optional keyword `limit` (seconds). With no `limit`, the rule is the same:
  `SOFA_PLAN_TIMEOUT`, else 300 seconds. The new class `PlanTimeout` (a kind of `PlanFailure`, so each caller works as
  before) is the error of a time-limit stop.
- `references/planning.md` and `references/roles/tracker.md`: the tracker publishes in rounds of parts with
  `sofa-publish`, and the role file gives the action for each outcome word.
- Tests: the new file `tests/test_publish_parts.py` and the fixtures in `tests/fixtures/publish/`.

## 12.1.1

STORY-579: the snapshot reads only the exact ref `origin/main`, and its guard skips only the key names that the snapshot
writes (FEATURE-47, D-7676).

A patch step: no key or field of the snapshot changes, and no command gets a new exit code. `schema_version` stays 1.

- `scripts/sofa-state`, `read_roadmap`: only the line of the exact name `refs/remotes/origin/main` of `for-each-ref`
  counts. A repository with only refs under that name (`refs/remotes/origin/main/x`) gives `roadmap: null`, as a
  repository with no `origin/main`. A ref that names no commit exits 1 with `cannot read the roadmap: for-each-ref: the
  ref names no commit; no snapshot written`.
- `scripts/sofa-state`, the guard of `snapshot take`: the new constant `SNAPSHOT_LAYOUT` holds the
  place of each key that `build_snapshot` writes (also `roadmap.source` and `roadmap.read_at` of a Plan snapshot). The guard skips a key of the snapshot only at such a place, never by
  its text. So a person login that is a part of a key name of the snapshot (`anne` in `planned_start_date`, `tori` in
  `stories`) no longer stops each snapshot. Each value, each key of data, and each key of the rule sets of
  `.claude/sofa-floor.json` is searched as before: a login in the word of a roadmap id (`miles` in `MILESTONE-1`), in a
  key of the file, or in a word that the script writes as a value (`line` in the default label `line-<6 hex digits>`)
  still stops the snapshot. The 4 row leaves (`holds_private`) do not change.
- Tests: the new section `STORY-579` of `tests/sofa-state.test.sh` (the fixture `rmteam` and the cases `roadmapexact`,
  `guardkeys`, `guardplace`, `guardlayout`, `guardopen` and `guardtext`).

## 12.1.0

New commands: `sofa-state interaction list` and `interaction void` (STORY-525).

- `interaction void --id <n> --by <role> --reason <text>` voids 1 wrong row of `interaction log`. It adds 1 row to the new table `interaction_voids` and changes no row of `interactions`. A station voids only its own rows, and `plan-auditor` voids any row. It is a consistency guard, not a security boundary.
- `interaction list --story <id> [--json]` prints the rows of a story with their void rows.
- `sofa-state metrics` skips a voided row in `hitl_questions` and in `review_defects`.
- The store has 1 more table. `init` and each command make it, so an older store needs no step.

## 12.0.0

A repository has 1 factory on 1 machine (operator decision, 2026-11-16). The text and the code for several machines and teams are removed.

A major step: it stops runs that work today. A shared Plan profile is refused until `sofa-plan unshare`, and a team does not start on a machine that is not the factory.

Removed:

- The shared Plan: "Join a shared Plan", the activation on several machines, the gate, `recover --previous-writer-stopped`, and the readiness status "this machine has not joined the shared Plan". It needs plan 0.3.0, which has no shared mode.
- `sofa-state snapshot publish`, `snapshot lines`, and the `refs/sofa-floor/*` refs. `snapshot take` stays. The orchestrator has no "Snapshot publish" step and no step for a refused row.
- The blocks of decision ids (the tags `sofa-decision-block/<k>` on `origin`). `sofa-state decision log` takes each id from 1 counter of the store, with no network call.
- The machine value `GitHub person`, the key `machine.instance`, and the instance in the header of `sofa-state report` and of the dashboard.
- The rule "Mention the operator", and the board claims between teams of the legacy Product tracker.
- The Plan actor form `agent:<instance>.<station>`.

In their place:

- Template 14: the row `Factory` in `docs/adlc.md` section 1 names the factory by its App slug, or `none`. The readiness item `factory-machine` blocks the start on a machine with another slug or with no slug.
- The rule "Mention the human team": a post for a human mentions the owner of the card, else each person whose page has `escalates-to:none`.
- The Plan actor is `agent:<station>`. The tracker is the only board publisher: a preview, then an apply after a `SYNC`.
- The Plan backup: Plan pushes its data to `origin` after each content write, when `sofa-plan --repo <main folder> backup --remote origin --auto on` turned it on (`/sofa:setup`, step 2.4; `unshare` turns it on by itself). `/sofa:stop` pushes 1 time more. The orchestrator reads `describe` and raises a user step when a push stays pending across 2 checks ("Backup check").
- `/sofa:handoff` moves the factory to a new machine: stop, backup, clone, `bd bootstrap`, Plan `setup`, the App values.
- The default of `SOFA_PLAN_TIMEOUT` is in `references/planning.md`.

Migration of an existing factory, in order:

1. Stop the team (`/sofa:stop`).
2. Update the plan plugin to 0.3.0 and the sofa plugin to 12.0.0, in each scope that has a copy. Restart Claude Code.
3. When the Plan profile is shared: run `<skill folder>/scripts/sofa-plan --repo <main folder> unshare`.
4. Run `/sofa:start`. It updates `docs/adlc.md` with the step 13 → 14 of `templates/MIGRATION.md`, which asks for the `Factory` row.
5. When `describe --json` shows `backup.auto` as `false`, run `/sofa:setup` (step 2.4) to turn the automatic backup on.

## 11.4.2

`/sofa:setup` step 2.4, "Join an activated shared Plan", joins a second machine to an activated shared Plan, and readiness names a machine that has not joined.

A patch step: no command, key, or option goes away. The wrapper accepts 1 more case, and readiness gives a more exact status for 1 case that it refused before.

- Before, setup said to bind each machine to the published Plan, but gave no steps, and the operator wrote them by hand. `references/planning.md`, "Join a shared Plan", now gives the steps in order: a go and the identity values from the first machine, the plugin updates in each scope, the remote and gate checks, the move of an old `.beads` folder and profile to a folder outside the repository, `bd bootstrap`, `sofa-plan ... setup --shared`, the checks after the join, and the time limits.
- `sofa-plan` runs `setup --shared` when the profile is missing. Before, it refused each command with no profile, so a new machine could not join through the wrapper. The last `--source-root` of that `setup` must be the main folder. A plain `setup` with no profile stays refused, because it would make a new Plan control.
- `readiness.py`: when `docs/adlc.md` selects `plan`, `origin` has the branch `plan-coordination`, and the profile is missing or has no `sharing` block, `roadmap-backend` is `missing` with "this machine has not joined the shared Plan" and the fix "/sofa:setup (join the shared Plan)". The check makes 1 `git ls-remote` call (20 seconds at most, no prompt) and no Plan call.
- Tests: `test_plan_runtime.py` checks the new readiness status with a local bare `origin`, the old status with no gate branch or with a shared profile, the first `setup --shared` of the wrapper, and the refusals of another source root, a plain `setup`, or another command with no profile.

## 11.4.1

`sofa_plan.py` stops each Plan call after 1800 seconds (30 minutes) by default, not 60. The `sofa-plan` wrapper and readiness use this limit.

A patch step: the change sets 1 default value. `SOFA_PLAN_TIMEOUT` and its check stay the same.

- With the shared Plan of a real factory (762 records, shared mode over git), one `describe` took about 40 seconds, and a shared write or a `recover` took far longer. When the 60-second limit stopped a shared call while it held the gate, the gate stayed locked and the next calls refused until an operator ran `recover`.
- `references/planning.md` and `scripts/CLAUDE.md` give the default and say that a shorter limit can stop a shared Plan call while it holds the gate.
- Tests: `test_plan_runtime.py` checks the default limit of 1800 seconds.

## 11.4.0

Factories can explicitly select Plan instead of Product roadmap files. Product remains the PRD source. Existing factories retain Product until an approved migration and activation.

- Template 13 gives each factory a roadmap backend and an explicit Plan profile. Migration from template 12 retains Product.
- Roadmap stations use Plan reads, planning skills, state changes, and actual-worker claims. Tracker publication reads Plan rather than roadmap files.
- `sofa-plan` resolves the main checkout's selected profile. Readiness and dispatch refuse missing or unsupported shared coordination.
- Plan snapshots name their source and read time, keep Git provenance null, and support imported and `PLAN-` IDs. The Product snapshot path stays unchanged.
- Specs and code retain their review flow. A specification is attached to Plan only after its merge. Activation does not follow from a plugin install.

## 11.3.1

STORY-584: `sofa-people draft` reads `git log` with `--no-show-signature`, so a signed commit gives 1 person (FEATURE-68).

A patch step: the change adds 1 flag to 1 git call, and no key or command.

- `scripts/sofa-people`, `src_git`: the git source runs `git log --no-show-signature --since=180.days --format=%an%x09%ae`. With `log.showSignature=true`, git wrote the lines of each signature check on stdout (a `gpg:` line of OpenPGP, a `Good "git" signature` line of SSH), and `draft` showed each such line as a person with no email.
- Tests: the case `signed:` of `tests/sofa-people.test.sh` runs the real git source on a repository with 2 signed commits of a made-up person and `log.showSignature=true`. The suite needs `ssh-keygen`.

## 11.3.0

STORY-519: the snapshot reads the roadmap from `origin/main`, and each milestone has 1 stream (FEATURE-47, ADR-0018).

A minor step: the snapshot gets 2 new keys, and the floor configuration gets a new form for `streams`. `schema_version` stays 1.

- `scripts/sofa-state`, the new keys `roadmap` and `defects` of `snapshot take` and `snapshot publish` (the snapshot has 13 keys now). `roadmap` holds `commit`, `committed_at` and the lists `milestones`, `features` and `stories`. Each work item has `id`, `stream` and the fields of its page (`state`, `milestone`, `feature`, `target_date` and 4 other dates). `defects.no_stream` is `{"count", "ids"}`: the milestones and then the features that have no stream.
- `read_roadmap` reads only the commit of `refs/remotes/origin/main` in the repository of the store, with local git calls only (no fetch, no work tree, no index, no `HEAD`). A store that is not at `<top level>/.sofa/state.db`, a repository with no `origin/main`, or a commit with no page gives `roadmap: null` and `defects.no_stream: null`. A git call that fails exits 1 with `cannot read the roadmap: <step>: <reason>; no snapshot written`, and `snapshot publish` pushes nothing.
- `read_roadmap` reads the commit time with `git show -s --no-show-signature`, so `log.showSignature=true` does not break it. The first git call (`rev-parse --show-toplevel`) is a checked call: only `not a git repository` gives a null roadmap, and another failure (for example `dubious ownership`) exits 1. A page with an opening `---` and no closing `---` has no fields.
- `run_git` has the argument `binary`, so a page that holds a character of more than 1 byte is read as bytes.
- `rules.streams` has 2 fields: `milestones` (`MILESTONE-<n>` to a stream) and `features` (`FEATURE-<n>` to a stream). A stream is `product`, `quality` or `operations`. An entry of another form goes out and `nulled` counts it. `rebuild_snapshot` and the guard know the new keys, so `snapshot lines` shows the roadmap of each line.
- `.claude/sofa-floor.json` of this repository sets the stream of `MILESTONE-06` to `operations`. The other milestones have no stream yet, so the snapshot of this repository lists them in `defects.no_stream`.
- `references/roles/orchestrator.md`, "Snapshot publish": the orchestrator runs `git fetch origin main` in the main folder before each publish, and the table of places has 3 new rows.
- Tests: the new section `STORY-519` of `tests/sofa-state.test.sh` (the fixture `mkroadmap` and the cases `roadmapref`, `roadmapnull`, `roadmapfail`, `streams`, `streamsbad`, `nostream`, `roadmapform`, `roadmapprivate` and `roadmaplines`), and the changed checks `snapcmd` and `snapfloor`.

## 11.2.3

STORY-559: `run_git` ends as the time-out when the kill of the git group answers `PermissionError` (FEATURE-47).

A patch step: the change adds a guard, and no key or command.

- `scripts/sofa-state`, `run_git`: the group kill at the time limit catches `ProcessLookupError` and `PermissionError`, as `rev_parse` does. On macOS, `os.killpg` on a group that holds only zombies answers EPERM, so a git call that passed its limit while its group held only zombies left `run_git` with the error: at the command line, `main` catches `OSError` and printed `sofa-state: [Errno 1] Operation not permitted` with exit 1, and not the time-out. It now returns `124` with `no end after <n> seconds`. No other error of the kill is caught: another `OSError` still leaves `run_git`.
- Tests: the cases `denied`, `einval` and `zombie` of `tests/sofa-state.test.sh` (check labels `blkkill: ...`). `zombie` runs on Darwin only; on another system the suite prints a `skip blkzombie` line with the reason, and the skip is no pass.
- `tests/test_child_kill_guard.py`: the list `COVERED_ELSEWHERE` and its test leave the guard, because their last entry, the kill of `run_git`, is guarded now.

## 11.2.2

STORY-536: the decision block and `snapshot take` refuse a store id that is not 16 hex digits (FEATURE-47).

A patch step: the change adds a guard, and no key or command. STORY-513 added this rule to `snapshot publish` only. The store id (the key `decision.store`) also goes into the blob and the message of each decision block tag, and into `line.store` of each snapshot, so each of them checks it now.

- `scripts/sofa-state`, `store_id`: it checks the value that it returns, also a value that it wrote and read again. A value that is not a store id (a text that is not 16 hex digits, a BLOB, a NULL) exits 1 with a line that names the rule and never the value. A store with no id gets a new id as before.
- A reservation (`decision block --reserve`, and `decision log` with no `--id` when it must reserve a block) checks the row before its first git call, so no fetch, no `ls-remote`, no `hash-object` and no push runs, no tag is made, and no row is written: `cannot reserve a block of decision ids: the store id (the key decision.store) is not 16 hex digits (0-9, a-f); no decision written.` The line has no "Try again" text, because a second try reads the same row.
- `snapshot take` exits 1 with `the store id (the key decision.store) is not 16 hex digits (0-9, a-f); no snapshot written`, with no stdout and no `--out` file. A NULL or a BLOB in the row gave a traceback before.
- `snapshot publish`: the check of `line.store` after the build goes, because `store_id` checks the value that names the ref. A NULL or a BLOB that another writer puts into the row between the 2 reads gives the 1 line of 11.1.0, and no traceback.
- `decision block --check` prints `tag of store <id>` only for an owner that is a store id; else it prints `tag of store unknown` (exit 1, as before). `decision block` prints `store unknown` for a row that is not a store id.
- A store with a bad id cannot reserve a block until a person edits the store file (`kv set` refuses the key). `decision log` with no `--id` exits 1 with the line above each time it must reserve a block. While a free block remains, it takes the next id of that block as before, with no check of the store id and no git call.
- Tests: the new section `STORY-536` of `tests/sofa-state.test.sh`. The case `blkcmd` now writes the owner `9f00000000000000`, because `other` is not a store id.

## 11.2.1

STORY-488: the messages of a bad floor configuration (`snapshot take` and `snapshot publish`) name the file as `.claude/sofa-floor.json` or `the file of --config`, never its path, and the message of an unknown key names the 4 keys of the file, not the unknown key. The exit codes and the order of the checks do not change.

- `scripts/sofa-state`: `read_floor_config(path, name)` takes the name of the file for its messages; `snapshot_text` gives `the file of --config` when `--config` is not empty, else `.claude/sofa-floor.json`.
- `tests/sofa-state.test.sh`: the new case `floormsg` (9 cases, each with `--config` and with the default file, with a marker in the path and in a key) and 4 changed checks (`snapnocfg`, `snapbadcfg` "an extra key", `snapdefault`, `snappubdeny`).

## 11.2.0

STORY-503: a `sofa-state` command removes or renames 1 refused store row (FEATURE-47, ADR-0016).

New commands. A row of `items.id` or `sessions.name` that holds a private value stops `snapshot publish`. Before this version, only a hand edit of the store file cleared such a row. Now the person runs 1 command for each refused row.

- `scripts/sofa-state`, 4 new leaves: `item remove --id`, `item rename --id --to`, `session remove --name` and `session rename --name --to`. Each takes `--db` and `--at`. Each changes only a refused row: the key has the form of `items.id` or `sessions.name` and holds a private value in any letter case. Another key exits 1 and changes nothing.
- Before the change, a leaf makes a copy of the store: `<store path>.copy-<--at stamp>`, mode 600, made with the SQLite backup API through a second connection. A copy name that is taken gets `-2` to `-99`. A leaf prints the path of the copy only after the commit.
- A rename changes the key row and each column that holds the key: for an item, `sessions.item`, `queue.item`, `trips.item`, `usage.item`, `messages.subject`, `asks.story`, `decisions.story` and `interactions.story`; for a session, `items.session`, `heartbeats.name`, `usage.session`, `messages.from_name` and `messages.to_name`. A remove stops while a place of a snapshot holds the key. `--to` must have the form of the key, hold no private value, and not be a key or a value of the history in any letter case. A bad `--to` exits 2.
- The 4 leaves use `BEGIN IMMEDIATE` and 1 lock try. A store that another writer holds stops with `<leaf words>: the store is locked by another writer; no change (try again)`.
- The check of a retired key: each of the 4 leaves writes the `kv` key `rows.retired.<table>.<sha256 of the casefolded key>` with the `--at` value. The 9 leaves that write a key (`item set`, `session upsert`, `session heartbeat`, `session colour`, `queue set`, `ask open`, `decision log`, `item trip` and `interaction log`) refuse a retired key with exit 1 after `BEGIN IMMEDIATE`, so a late writer cannot put the old key back. `kv set` refuses a key that starts with `rows.retired.` (exit 2).
- `references/roles/orchestrator.md`: the places `items.id` and `sessions.name` are now a user step with the 4 commands, and the `TASK` and the fresh restart that follow the answer. `references/roles/plan-auditor.md`: the write of a roadmap row that holds a session name. `scripts/CLAUDE.md`: 2 bullets.
- Tests: the new section of `tests/sofa-state.test.sh` (35 case blocks, `rowrename` to `rowrelative`) and the case `rowpub`.

## 11.1.0

STORY-513: the snapshot publish checks the store id, and the reader rebuilds each snapshot and limits its fetch (FEATURE-47).

The minor step is here because the output of `sofa-state snapshot lines` gets a new key, `skipped`. There is no maximum count of lines, so the reader still gives all the lines, and each line in the output is complete.

- `scripts/sofa-state snapshot publish`: it checks the store id (the key `decision.store`) before it builds the snapshot. A value that is not 16 hex digits (`0-9`, `a-f`) exits 1 with `cannot publish the snapshot: the store id (the key decision.store) is not 16 hex digits (0-9, a-f); nothing pushed.` Nothing is pushed, and the message does not show the value. Why: the id names the ref of the forced push, and the lease guards a race, not the choice of the ref. A store with no id gets a new id as before. The command checks the id of the snapshot again before the commit and the push.
- `scripts/sofa-state snapshot lines`, the rebuild: the snapshot of each line is now rebuilt from the known keys of version 1, each with the form of its field. An unknown key goes out. A value of the wrong form becomes `null`, a section or rule set of the wrong type becomes `null`, and a row that is not an object goes out of its section. `nulled` is the `nulled` of the publisher plus the count of these values. Why: a view must not show a value that the publisher did not scrub.
- A `schema_version` below 1 now gives `unknown schema <n>`, as a version above 1 did. A line whose `taken_at`, `line.store` or size check fails gives the same errors as before.
- `snapshot lines`, the names: it lists the names with `git ls-remote`, keeps the names of the form `refs/sofa-floor/<16 hex digits>`, and counts each other name under `refs/sofa-floor/` in the new key `skipped`: `{"bad_name": <n>}`. With no skipped name the key is not there, so the output is the output of 11.0.0. The output never names a skipped name.
- `snapshot lines`, the fetch: it runs in a new scratch repository in `TMPDIR`, never in the main folder, with `--depth=1` and `--filter=blob:limit=1048577`, and it writes the lines as `refs/sofa-read/<store id>`. So the objects of another line do not stay in the main folder, and a blob over 1048576 bytes does not come when `origin` honors the filter. The scratch folder goes after each run. A line that git or `origin` cannot filter is read with a fetch with no filter and no depth, and the size check of each line stays. A ref that `origin` loses during the run gives 1 more fetch. The fetch does not limit the count of lines or of blobs of a tree.
- Tests: the new section `STORY-513` of `tests/sofa-state.test.sh`.

## 11.0.0

STORY-502: the rows of the team store stay true (FEATURE-48).

The major step is here because `sofa-state item set` now refuses input that 10.0.0 takes: a state word that is not in the list, a closed row that opens again with no `--reopen`, a `--session` that is not the caller, a work order of another session, an id that is not in the form, and a work order with no holder. Each refusal exits 2 and writes no row. Why: a row stayed open after the work ended, a restart left the old rows open with no mark, some work had no row, and 1 state had 2 spellings, so each view of the floor showed a wrong floor. A role that writes an old word, or that writes a row of another session, must follow the new rules after the team restarts on this version.

- `scripts/sofa-state`, the states: an item row has 1 of 12 states. Open: `backlog`, `ready`, `in progress`, `in review`, `fix round`, `waiting`, `blocked`. Closed: `done`, `merged`, `released`, `cancelled`, `superseded`. `item set` refuses another word, and for a known old word the message names the new word. `--state` is optional on an existing row, which keeps its state; a new row with no `--state` exits 2. `--id` must match `[A-Za-z0-9][A-Za-z0-9._:-]{0,79}`.
- 2 kinds of row: a roadmap row has a bare id (`STORY-<n>`, `FEATURE-<n>`, `MILESTONE-<n>`), follows the page on `main`, and only the plan-auditor writes it. Each other id is a work order of 1 role. The merger writes `merged` on its own work order, not on the roadmap row.
- 3 guards in `item set`, in 1 write transaction, and a refusal rolls back everything: the reopen guard (a closed row goes to an open state only with `--reopen`), the session guard (`--session` must be a name of the caller; the caller is the `sessions` row whose id is `CLAUDE_CODE_SESSION_ID`), and the owner guard (a work order of another session needs `--take-over`, which needs `--session`). When the caller is unknown, only the reopen guard and the holder rule run. The guards stop a mistake and are no security boundary (`--take-over` is a plain flag, and `session upsert` does not check the caller). `--session` must also be a session name (`[a-z0-9][a-z0-9._-]{0,63}`), and `report` and `item list` show each control character of a stored value as `?`.
- The holder rule: a work order always has a `session`. `item set` exits 2 for a new work order with no `--session`, for `--session ''` on a work order, and for a write with no `--session` to an old work order that has no session. A roadmap row is outside this rule.
- `sofa-state item list [--session NAME] [--open] [--json]`: new read command. The text columns are `id`, `state`, `pr`, `branch`, `worktree`, `waits` and `left over`.
- `sofa-state item migrate [--dry-run]`: new command. It maps the old state words (`in_progress`, `building`, `spec`, `claimed`, `in_review`, `review`, `ready to merge`, `fix round <n>`, `waits`, an empty state, `specified`, `approved`, `changes requested`) to the new words, and maps each other word to `blocked`. It keeps the first old word in the new column `items.state_was`. `item set` and `session upsert` map the known old words in their own write transaction, so a session of an older version that writes an old word is mapped at the next write. The first write on a store of 10.0.0 therefore changes the old words of each row, not only of the row that it writes: `in_progress`, `building`, `spec` and `claimed` become `in progress`; `in_review`, `review` and `ready to merge` become `in review`; `fix round <n>` becomes `fix round`; `waits` becomes `waiting`; `specified`, `approved` and `changes requested` become `done`; an empty or missing state becomes `backlog`. `state_was` keeps each old word, so the change can be read and undone by hand. Run `sofa-state item migrate --dry-run` first: it prints each pair and its count (and each row that gets `blocked`) and writes nothing. Each write that maps a row prints 1 line `<id>: <old> -> <new>` on stderr for each other row that it changed. No read command maps. The 2 new columns `left_over_at` and `state_was` are added by `ALTER TABLE ADD COLUMN`, and 8 processes at the same time on 1 old store add them 1 time.
- The restart mark: `session upsert` with a new session id for a name whose stored id is a session id marks each started work order of that name (`in progress`, `in review`, `fix round`, `waiting`, `blocked`) that is older than the restart as left over (`items.left_over_at`), and sets `since`. A roadmap row gets no mark. An empty `--id` keeps the stored id, and a new row with an empty `--id` gets `NULL`. The next `item set` on a row clears the mark. `report` shows `<state> (left over)`.
- `metrics`: a story reads its roadmap row and its work orders (each id that starts with `<story>-`). `picked_up_at` is the first one of the work orders, `released_at` is the one of the roadmap row, and `trips` counts the trips of all.
- The snapshot: each item has the new fields `left_over_at` and `stage`. `stage` is `open`, `on hold`, `shipped` or `closed`, from the new constant `STATE_STAGES` (`released` is `shipped`; `merged` is `closed`), and `null` for a state outside the list. `state_was` is not in the snapshot. `schema_version` stays 1.
- `skills/station/SKILL.md`: step 3 gives `--id "$CLAUDE_CODE_SESSION_ID"` as written and runs `sofa-state item list --session <your name> --open`, and names each left-over row on the line `left over: <id> <id>` of the `DONE · ready`. Rule 3 closes the work order after `wrapup`. Rule 4 closes the row before the last message of a work order. Rule 6 lists the 12 states, the 2 kinds of row, `--session`, `--take-over`, `--reopen` and the id of a work order (`<key>-<kind>`).
- `references/roles/`: each role that sends `DONE`, a verdict or an answer closes its work order first (`sofa-state item set --id <work order> --state done --session <your name>`). The tracker uses the work orders `FEATURE-<n>-claim` and `FEATURE-<n>-release`. The plan-auditor writes the roadmap row of a story and sets it `released` before `metrics`. The merger writes `merged` on its own work order. The orchestrator writes no row of another session: for a role that fails to start twice it writes its own work order, and it sends a `TASK` for each left-over row, with `--take-over` and `--reopen` when a session gets the work order of another session. `chores.md` gives examples of work order ids. `commands/pause.md`: the orchestrator lists the open rows with `sofa-state item list --open`.
- `templates/MIGRATION.md`, step 5 → 6, item 11 (the copy of the old state file): it copies each session with `--id ""`, runs each copy with `env -u CLAUDE_CODE_SESSION_ID`, copies each item with a state of the list (`--state backlog` when the old item has no state), skips an item whose id is not in the form and lists it in the report, and copies each work order with `--session` (the orchestrator of the team when the old item has no session, listed in the report).
- Tests: the new case `done-row` in `tests/template.test.sh` (with the 8 fixtures in `tests/fixtures/done-row/`) fails when a role file or the station skill sends `DONE` for a work order with no close, and 3 new checks there hold the text of `MIGRATION.md`; the new cases of `tests/sofa-state.test.sh` (`state-list`, `state-keep`, `item-id`, `stages`, `superseded`, the guard cases, `holder`, `migrate`, `migrate-on-write`, `read-only`, `alter-race`, the restart cases, `item-list`, `metrics-work-orders` and the snapshot cases); and the `snapshot` tier of `tests/integration/test_floor_publish.py` gives its work order a `--session`.

## 10.0.0

STORY-476: readiness checks that a person page has the tag of the GitHub person (FEATURE-04).

New stop. `/sofa:start` stops when no person page of the `knowledge` brain on the default branch of `origin` has the tag `github:<GitHub person>`, where the GitHub person is the active account of `gh auth status`. To pass it, run `/sofa:setup`, step 6: it asks for the GitHub login of each person, writes the tag, and opens a PR. Merge the PR before the start. Why: each team mentions its operator, the person whose page has that tag (rule "Mention the operator" of `docs/adlc.md`), and with no such page each card, issue, PR comment and Slack message for a human stops.

- `scripts/readiness.py`: the new item `operator-page` (area `human`). It reads the person pages of the default branch of `origin`, because each session reads them there. It is `ok` when 1 page there has the tag (the case of the letters does not count). It is `missing`, and it blocks the start, when no page there has the tag; when only the working tree has it, the fix is the merge of the PR of setup step 6. It is `unknown`, and it does not block, when there is no knowledge brain, or when `gh auth status` names no active account of a person and the state store has no `machine.instance`. `gh auth status` runs 1 time for the items `gh-auth` and `operator-page`.
- `scripts/sofa-people`: `add` refuses a `github` value that is not a GitHub login, also `none`, and 1 login for 2 people of the batch.
- `skills/setup/SKILL.md`, step 6, and `references/human-team.md`, "The interview": the interview asks for the GitHub login of each person, checks the batch for the GitHub person before it writes the batch, and reads the item `operator-page` after `add` and after the merge.
- `skills/readiness/SKILL.md`: the list of the items names `operator-page`.
- Tests: 56 new checks in `tests/readiness.test.sh` (the `op-` cases, with a local bare `origin`, and checks in the cases `full` and `empty`), with a fake `gh` that prints the text of `gh auth status` that a case gives; 13 in `tests/sofa-people.test.sh` (also a letter that is not ASCII, a new line at the end, and 40 and 39 characters in a `github` value); 29 in `tests/template.test.sh`.

## 9.1.1

STORY-504: station Rule 8 takes the new `main` with a merge, never with a rebase (FEATURE-54, D-7246, D-7247, D-7248, D-7258, D-7266, D-7271).

- `skills/station/SKILL.md`, Rule 8: after `RELOAD`, a session runs `git fetch origin main` and `git merge --no-edit origin/main` in the worktree of the branch of its item, and pushes a pushed branch with a plain `git push`. It never rebases a pushed branch and never force-pushes it. Before, the rule said "rebase your worktree on `main`", and a pushed branch then needed a forced push.
- A session with no worktree of its own, a detached worktree of a PR head that a session checks, a worktree of a branch that another role writes (a checkout of a PR for a review), and the worktree of an item whose PR is merged skip the merge. Before the merge, the session commits only the files of its item.
- A conflict that the session cannot solve, a merge that exits with no conflict, a failed fetch or `ls-remote`, and a refused push go to the orchestrator as `BLOCKED · team`. After a solved conflict or a commit of step 1 on a branch with an open PR, the session sends `REVIEW` again.
- `tests/template.test.sh`: a new case (25 checks) for the texts of Rule 8, and 2 scans of `skills/` and `references/roles/` that deny by default each text that tells a session to rebase, to `git pull` or to force-push. The private-data scan also reads `skills/station/SKILL.md`.

## 9.1.0

STORY-444: each line publishes its snapshot to a dedicated ref, and a reader gives all the lines (FEATURE-47, ADR-0012, ADR-0013, D-7187, D-7188, D-7192, D-7199).

- `sofa-state snapshot publish [--config PATH]`: pushes the scrubbed snapshot of this line to `refs/sofa-floor/<store id>` on `origin`, as 1 commit with no parent and the identity `sofa-state`. The push is the only forced push of the team: `--force-with-lease=<ref>:<explicit old id>` of the own ref (rule 24). A refused lease is read again and pushed 1 more time. A store with no App values, or a session with no App git setup, pushes nothing and exits 1.
- `sofa-state snapshot lines [--now TIME]`: prints the snapshot of each line on `origin` as JSON, with `age_seconds`, `old` and `own`. It needs no App values. A snapshot of another machine that is bad gives 1 line with an `error`, and the other lines stay.
- New exit code 3: `snapshot publish` exits 3 when the guard refuses the snapshot (nothing is pushed), so the orchestrator can tell a refusal from an error. `snapshot take` keeps exit 1.
- The snapshot has the new key `line.label` (kv `line.label`, default `line-` and 6 hex digits of the store id) and the new rule field `rules.health.snapshot_max_age_seconds`. `schema_version` stays 1. `.claude/sofa-floor.json` sets the limit to 1800 seconds.
- `snapshot take` and `snapshot publish` read `decision.store` first and write it only when it is absent, and make 1 try for the store lock: another writer gives exit 1 and the line `the store is locked by another writer`, not a wait of up to 25 tries. Each other command keeps its tries.
- `references/roles/orchestrator.md`, "Snapshot publish": the status check runs `snapshot publish`; an exit 3 goes on the route of a user step as 1 user step (sent 1 time, kept in the kv `floor.publish.refused`), and any other error goes to the troubleshooter at most 1 time each hour.

## 9.0.0

STORY-359: the merger merges the checked head and keeps the worktree of the author (FEATURE-04, D-7140 to D-7146, D-7153 to D-7156, D-7159, D-7160, D-7166).

- `references/roles/merger.md`, step 4: the merger merges with `gh pr merge <n> --squash --match-head-commit <commit>`, where `<commit>` is the head that step 1 read by REST before its gates. It no longer adds `--delete-branch`, so the worktree and the local branch of the author stay for its `wrapup`. When GitHub refuses the merge, the merger reads the head again, and starts again at step 1 when the head changed. A refusal for a branch that is not up to date goes to the author; a rate limit goes to the orchestrator.
- Step 3 is new: the merger removes its own check worktree and deletes no branch or worktree of the author. GitHub deletes the remote head branch when the repository setting "Automatically delete head branches" is on.
- New stop. Step 2 no longer rebases or pushes to the branch of the author. It fetches `main` and the PR head, finds a PR that is behind `main` with `git merge-base --is-ancestor`, and checks a local merge with `origin/main` that it does not push. A conflict that the `rebase` skill solved before now goes back to the author as `BLOCKED · team`, and so does a local merge that fails the `Build` command of section 1. To pass it, the author updates its branch with `origin/main` in its own worktree, pushes, and sends `REVIEW` again.
- `templates/ADLC.md`: the merger row has the Skills cell `station`, and the feature flow line says that the merger does not rebase. The template version does not change; the next template step carries the change to a team file.
- `tests/template.test.sh`: a new case (29 checks) for the merge command, the head pin, step 2, step 3, `--admin` and the 2 template lines.

## 8.0.0

STORY-474 and STORY-475: template version 12. Each restart of a session is a fresh start with the store name of the session, never `dispatch.sh --resume`. A resume with an option makes a copy. A copy can run in another permission mode, and a resume gives the session no App env.

`/sofa:start` on a repository with template 11 migrates `docs/adlc.md` to template 12 first (`templates/MIGRATION.md`, step 11 → 12). It starts the team only after you agree and the migration PR merges. The step changes only the restart texts of the file and the row of `RESUME`.

After the update to this version, start the team again 1 time (`/sofa:stop`, then `/sofa:start`). Why: the orchestrator that gets the reload of this update still has the old text. Do it only when hitl, requests and monitoring hold no open work, because a new start of the team loses that work. To check it, look at `/sofa:status`: it shows no open `ASK`. Then open the requests session and the monitoring session with `claude attach <name>` (`claude agents` shows the names). They must have no open request and no feature under watch. Until then, the orchestrator keeps the text of the version before.

- `references/roles/orchestrator.md`: the new subsection "A fresh restart" of "Stopped sessions". It says that the message `RESUME` and `/sofa:resume` are not `--resume`. The reload, the colour restart, "Use the sessions again", "Timer roles" step 3 and "Stopped sessions" step 3 use it. It does not restart a busy session or its own session. It does not restart a live session of hitl, requests or monitoring for the reload, the colour or a change of section 3, and such a session gets `RELOAD`, with the new skill folder when `sofa` changed. The first message of a session with an open item is a `RESUME` with the item, its branch, its PR and its worktree. A free session gets the first message of a first start of its role. A fresh restart clears the colour of the store row. The old step 4 (the id of a copy) is gone. "Status check" restarts a stopped session only in 5 cases, and restarts the free live sessions of `reload.pending`.
- `references/roles/updater.md`: "The reload" is the same fresh restart. The reload `TASK` is the last step of a run, and it gives the new plugin root.
- `references/roles/plan-auditor.md`: the time of the last audit is in `plan-auditor.last`.
- `references/roles/scheduler.md` and `commands/resume.md`: the same fresh restart.
- `commands/pause.md`: `--now` also keeps monitoring live, and sends it `PAUSE` with no `now`.
- `commands/stop.md`: the reason for no `claude rm` does not name `--resume`.
- `skills/start/SKILL.md`: only a fresh start gives a session the App settings.
- `templates/ADLC.md`: section 3 (`Tier:`) and section 8 give a stopped session a fresh restart. The row of `RESUME` in section 5 says that `RESUME` is not `--resume`. The dispatch line has no `[--resume <session id>]`. `dispatch.sh` keeps the option.
- `templates/MIGRATION.md`: the step 11 → 12, and a skip in the step 9 → 10.
- `tests/template.test.sh`: 138 new checks and 2 changed version checks, with a guard for a resume in a role file or a command file. `tests/integration/test_start_migration_live.py` accepts the step 11 → 12.

## 7.20.1

STORY-485: the place of a guard message of `snapshot take` holds only names of the script (FEATURE-47, D-7100 to D-7104).

- The place (`<where>` in `the snapshot holds <kind>; no snapshot written (in <where>)`) is a path of names of the new constant `WHERE_NAMES` (the keys that `build_snapshot` writes). Below a key that is not such a name, the place stops, so a section keyed by data of the store cannot print a key that is not a name of the script in stderr. A top-level key that is not such a name gives the place `the snapshot`.
- The snapshot, the text of the message, the exit codes and the refusals do not change. `schema_version` stays `1`.
- `tests/sofa-state.test.sh`: the new case `snapwhere` (17 checks), and the 3 place checks of the case `snapkeys` now expect `the snapshot`.

## 7.20.0

STORY-401: the dashboard names the instance and the bot of the state store (FEATURE-46, D-7028 to D-7031, D-7053, D-7054, D-7066).

- `sofa-state report` prints 1 header line first: `instance <instance> · bot <slug>[bot]`, then 1 empty line, then the sessions table as before. The pane of `/sofa-dashboard` and `/sofa:status` show it. No new column.
- `sofa-state report --json` has 2 new top-level keys, `instance` and `bot`, before the 5 keys of before. Each is a string, or `null`.
- The instance is the value of the key `machine.instance` (a GitHub login). The bot is `<slug>[bot]` from the key `machine.github-app.slug`. The report reads no other `machine.` key, so it never shows the key path of the App. A missing key, or a value that does not match its pattern, shows `?` in the text and `null` in the JSON.
- `/sofa:start`, step 3, writes `machine.instance` from the GitHub person: item 1 writes it when the key is missing (also when the team runs), item 3 writes over a value that is not the GitHub person before the orchestrator starts, and item 5 names the old and the new value. A live team (item 2) changes no value.
- To set the instance on a running team: run `/sofa:start` (item 1 writes a missing key), or run `<skill folder>/scripts/sofa-state kv set machine.instance <login>` from the main folder.
- The report names this store only. The claimed items of the other team are not in it (STORY-444 shares the snapshot of each line).
- `tests/sofa-state.test.sh`: the `owner*` cases and the 7-part JSON check. `tests/template.test.sh`: 7 checks of `/sofa:start`, step 3.

## 7.19.0

STORY-443: `sofa-state snapshot take` gives 1 versioned, scrubbed snapshot of a line (FEATURE-47, D-7032, D-7023 to D-7026).

- New command `sofa-state snapshot take [--config PATH] [--out PATH]`. It writes 1 JSON object (version 1) with the keys `schema_version`, `taken_at`, `line` (the store id), `rules`, `rules_digest`, `nulled`, and the 5 sections of `report`: `sessions`, `items`, `open_asks`, `queue`, `decisions_24h`. The text has sorted keys and no space, so the same state gives the same text. `--out` writes through a temporary file in the folder of the target and `os.replace`, so a reader sees all of the file or none.
- The scrub is a list of allowed fields (never a list of removed fields): a field that is not in the list goes nowhere. Each text value must match the form of its field, else it is `null` and `nulled` counts it. The snapshot never holds a session id, a branch, a worktree path, `waits_for`, `decided_by`, a decision summary, or a row of `messages`, `trips`, `interactions`, `usage`, `heartbeats` or `kv`.
- A guard runs on each key, string and number of the snapshot, and of the rule sets of the file (the full JSON text; a boolean and null have no text of a value), before any output. It looks (in any letter case) for each session id, each worktree, `HOME`, the main folder, the folder of the store, each person login of the form `human:<login>`, and each `machine.*` value. A session id that is its own name is no secret and is not searched, unless it has the form of a UUID. A hit exits 1 with `the snapshot holds <kind>; no snapshot written (in <where>)` (the section and the field, for example `items.id`, never the value), no output and no file. A value of fewer than 4 characters is not searched.
- The sections and the guard read the store in 1 read transaction, after the `INSERT OR IGNORE` of the store id commits, so 1 snapshot shows 1 state of the store.
- New file `.claude/sofa-floor.json` (the floor rules, in git): `schema_version` 1 and the 3 rule sets `health`, `streams` and `prices`, each `{}`. Only `snapshot take` reads it. The command exits 1 with 1 line when the file is missing, is over 262144 bytes, is not JSON, or has a wrong key. The rule sets are empty in version 1; a value of a rule set goes into `rules` only through a field with a form.
- Rule of change: a new key, section or field keeps `schema_version` 1. A removed or renamed key, or a changed type, adds 1. A reader ignores a key that it does not know, and a reader that gets a higher number shows `unknown schema <n>`.
- `tests/sofa-state.test.sh`: the `snap*` cases.

## 7.18.1

Test only, no change in a skill or a script (STORY-466). A live test of the migration of `docs/adlc.md` from template version 10 to 11, run by `/sofa:start`.

- `tests/integration/test_start_migration_live.py`, tier `start`: a fixture repository with a local bare `origin` and a template 10 `docs/adlc.md` (`tests/fixtures/adlc-v10.md`: no `GitHub person` bullet, a custom `GitHub account` text, no GitHub person in `Machine values:`). Turn 1 must tell about the migration and change nothing. Turn 2 (`yes`) must leave the migrated file on `origin`: version 11, the rules "Mention the operator" and "The App identity for git and gh" as rules 4 and 5, the bot sentence on the custom account text, the person bullet after it, the GitHub person in `Machine values:`, the fresh restart paragraph, 1 section 9 row, and no other line of the repository removed. A `gh` stub logs each call and answers `gh auth`, so no call reaches GitHub.
- `tests/integration/test_review_contract.py`: `Start` takes the text of `docs/adlc.md` (`adlc=`). Each `claude -p` turn runs in its own process group, and at the time limit the whole group stops (adlc rule 16). The turn does not inherit the team env of the session that runs the test (`SOFA_*`, `GIT_CONFIG_*`, `GIT_AUTHOR_*`, `GIT_COMMITTER_*`, `GH_CONFIG_DIR`, `GH_TOKEN`, `GITHUB_TOKEN`): a `/sofa:start` in the fixture read the real state store of the team before this change.

## 7.18.0

STORY-466: template version 11. A new team gets 3 rules that a team tried first.

- Section 2, rule "Mention the operator": each card, issue, PR comment and Slack message for a human mentions the operator, the person whose page has the tag `github:<GitHub person>` of the machine values. Also the owner of the decision when the operator does not own its area. With no GitHub person or no page, the session sends `BLOCKED · team` and posts no mention.
- Section 2, rule "The App identity for git and gh": with a team App account, no session injects the App identity for 1 command; 3 checks before each push (the credential helper trace, `GIT_AUTHOR_IDENT`, `GIT_COMMITTER_IDENT`); each `gh` write runs as `sofa-github gh`; a plain `gh` write needs the 2 checks of station step 3b. A failed check is `BLOCKED · team`, and the orchestrator starts the session again fresh.
- Section 8: a fresh restart, and the new session after a failed resume, keep the store name of the stopped session, and the fresh session writes its new id on that store row.
- `MIGRATION.md`, step 10 → 11. It keeps a rule or a paragraph that a repository already has, and it adds the GitHub person bullet, the App text of the GitHub account bullet and the GitHub person of the start prompt when they are missing.
- Section 9 names the template version of the marker.
- `tests/template.test.sh`: 1 case for each phrase, and 1 case that the template and `MIGRATION.md` hold no D-id, no Slack ID, no GitHub mention and no name of a person page.

## 7.17.2

Text fix and 1 new check, no change in `sofa-state` (STORY-350, D-5239). `decision block` with no `--reserve` and no `--check` makes no call to origin. With `--db` it makes no git call at all. With no `--db` and no `SOFA_STATE_DB`, the main folder comes from 1 or 2 local `git rev-parse` calls, so it is not true that it makes no git call. `scripts/CLAUDE.md` and the name of the check `blkcmd` now say so. The new check `blkcmd: block makes no git call` runs the command with `--db` and `GIT_TRACE`, and fails when the trace file holds a line, so a call to origin that ignores its result turns it red. The check that sets `origin` to a missing path keeps its assertion and is now named `blkcmd: block with a missing origin exits 0 and prints the same`, because it cannot see a call. Two more names now say what they measure: `blkcmd: --reserve on a block with a free id pushes no second tag` (it counts the tags on origin) and `blknet: a store with a free id gives ids with a missing origin`.

## 7.17.1

STORY-425: the git calls of `sofa-state` drop the repository env keys, and a refused push names its reason (issues 1845 and 1865).

- Each git call of a block reservation, and the check of the store folder, runs with no key of `REPO_ENV_KEYS` (`GIT_DIR`, `GIT_WORK_TREE`, `GIT_CONFIG`, `GIT_NAMESPACE` and 10 more). A `GIT_DIR` of another repository no longer sends the block tag to the `origin` of that repository. The `GIT_CONFIG_*` entries of the session stay.
- Each git call has an empty `GIT_ASKPASS` with `GIT_TERMINAL_PROMPT=0`, so no askpass program runs. A reservation that needed one for a store with no App values now fails at once.
- A failed git step gives its reason: the first `! ` line of stderr, then the first `remote:` line, not `To <url>`.

## 7.17.0

STORY-390: `/sofa:setup` installs the factory skills at project level.

- New file `references/factory-skills.txt`: 6 skills (`wrapup`, `rebase`, `bg-watch`, `osaat`, `find-docs`, `systematic-debugging`). Each row has the skill, its source, its license, and the full commit ID of the source. A skill name and a source start with a letter or a digit, so the CLI never reads a word as an option or a path.
- New step 2.5 of `/sofa:setup`. It runs the audit of each source and shows only the risk value of each partner (not proof of safety), asks 1 time, compares the integrity value of `skills@1.8.1`, then runs `DISABLE_TELEMETRY=1 npx --yes skills@1.8.1 add '<source>#<commit>' ... -a claude-code -a codex -y` in a worktree. It checks the files and the lock, lists the third-party text (files, `allowed-tools`, `hooks`, `scripts/`, execute bits, symbolic links, package runner lines) into a file with the list commands, puts that file in the commit message and the PR body, and opens a PR. The last message gives the PR link and tells the user to read the list there before the merge (D-1199). A second run changes nothing.
- `/sofa:readiness` has 1 item for each factory skill (`skill-<name>`): `ok` when the default branch on `origin` has the skill, `wrong` when it is only in the working tree or only a personal skill, `missing` when there is no copy. It does not block the start. The item `factory-skills` is `wrong` when a row of the file breaks its pattern.
- `references/roles/scheduler.md`: `bg-watch` is a factory skill that setup installs at project level.
- New live test tier `skillslive` (`make itest TIER=skillslive`).

Pinned copy of `find-docs` (issue 1726, D-1190, D-1196): the upstream skill runs `npx ctx7@latest` for each lookup, and a pin of its commit does not pin that code. So `find-docs` now comes from our own copy `skills/find-docs/` in `ai-advanced-futures/cc-plugins`, at commit `b989b8f53e50df69a2d82273720ccf098987fadd`. The copy is the `upstash/context7` skill at `681554c5d3a688c67879d02d4f01d79ffd15df13` (MIT) with 3 changes: each run is `npx ctx7@0.8.2 <command>` (`dist.integrity` `sha512-PxgcHtW8nlHDozHmSPeV4lIcRyXCBZIiO34Rrxqfx8qrle+tIazJ8f9S5YsmEMtNDPh4uUBkKz8BPoX5kI3GdA==`), the optional global install is removed, and a note and a NOTICE file name the source. The 5 skills of `ai-advanced-futures/cc-plugins` use the same commit; the `computedHash` of `wrapup`, `rebase`, `bg-watch` and `osaat` did not change. Setup still lists each package runner line of a skill, in the commit message and the PR body, before the merge, and the security read of each new commit still looks for runs with no pin (D-1179).

A personal skill runs before a project skill of the same name. A user who has `~/.claude/skills/find-docs` must move it away to use the pinned copy: `mkdir -p ~/s390-find-docs-personal && mv ~/.claude/skills/find-docs ~/s390-find-docs-personal/`. Delete the personal copy only after you read `diff -r ~/s390-find-docs-personal/find-docs .agents/skills/find-docs`.

Not in this release: a lock for the dependencies of the CLI `skills` (issue 1715), and a run of the CLI from a file that `npm pack` fetched (optional item 3 of issue 1727).
