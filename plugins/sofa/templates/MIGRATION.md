# Migration of docs/adlc.md

The `sofa:start` skill reads this file when `docs/adlc.md` has a lower `sofa-template-version` than `templates/ADLC.md`. Apply each step from the version of the file to the current version, in order. Keep each value and each repository rule of the file. Do each step in place in `docs/adlc.md`, and keep each custom line. Change only the text that a step names. When a line of the file differs from the template and no step names the difference, keep the line and tell the user. Do not write `docs/adlc.md` again from `templates/ADLC.md`, with a script or by hand, because that loses the custom lines of the repository. Ask the user only for the values that a step marks `ask`.

The template is `templates/ADLC.md` and the files of `templates/rules/`. `ADLC.md` has 1 line for each rule. The files of `templates/rules/` have the full text of the rules, the flows, the card and the start commands. When a step names a text of the template, and `ADLC.md` has only the name of a file in its place, take the text from that file. When section 2 of `docs/adlc.md` names files of `docs/adlc/rules/`, the full text of the repository is in these files: do a step on such a text in the file that has it.

When a step adds a row to section 9, write the date of today in the column `Date`, in the form `YYYY-MM-DD`. Never write `<date>` there, also when another row has it.

The floor configuration `.claude/sofa-floor.json` has its own revision, not a step of this file. To move it from revision 1 to revision 2 (sofa 22.6.131, PLAN-STORY-667): first update the sofa plugin on each station of the factory, because an older plugin stops on a revision 2 file. Then run `sofa-state floor migrate --write` in a worktree, and merge the file in a PR.

## 57 → 58
<!-- step: decision-log-no-source -->

A past decision of the decision log is no longer a source for a later decision. The team takes its rules only from its graphs. This step changes only "Ask the Rule", the line of section 4 on the decision tables, the role file `docs/adlc/roles/decision-judge.md` when present, and section 9. It starts no session.

1. First make the list of the past decisions that still guide the team, because item 2 takes the log away as a source. Read `<skill folder>/scripts/sofa-state --db <main folder>/.sofa/state.db decision list --json`. Take each row with `decided_by` `hitl`, `decision-judge` or `human:<login>` and no `vetoed_at` and no `superseded_by`, whose `kind` is not `veto`. Keep the rows that work outside their own story must follow. For each one, name the graph page that holds the rule, or the text or code on `main` that states it, or the reason that the rule is over. Send each row with none of these to the owner of its graph (section 3, "Who writes which file") in the first `TASK`s after the start. When the log has no such row, go on.
2. "Ask the Rule", item 5 (`docs/adlc/rules/ask-the-rule.md`, or section 4 when the text is still there): replace the item with the template item. When the item holds text of this repository, remove only the words that name the decision log as a source, and add the template sentence that starts with `A past decision of the decision log`. In section 4, when the line `Use the decision tables of section 4 of docs/adlc.md.` has the words `<ADR or D-id>`, replace them with `<ADR, or a person and the date>`.
3. `docs/adlc/roles/decision-judge.md`: change each sentence that decides from an earlier decision or from `sofa-state decision list`, so that it names a graph page or the spec of the story, because a repository role wins over the plugin role. When its line `Use the decision tables of section 4 of docs/adlc.md.` names a D-id, put the ADR in its place, or the person who decided and the date, because decision-judge does not use the tables of a line that names only a D-id.
4. Section 9: add the row `Migrated to sofa template version 58; the decision log is no source for a later decision`.
5. Set `<!-- sofa-template-version: 58 -->`.

## 56 → 57
<!-- step: no-page-score -->

No page of a brain has a score. The scribe corrects the text of a page in place of a score, with the task `correct`. This step changes the roles table, the table "Who writes which file", the decision flow, the repository role files and section 9. It starts no session.

1. The roles table, in the row that starts with `| scribe |`: make these 3 cell changes, and keep each other cell and each other word of the 3 cells.
   - `Starts when`: replace ``A `learn:`, `validate` or `lower` task`` with ``A `learn:` or `correct` task``.
   - `Skills`: remove `knowledge:validate` and its comma.
   - `Output`: replace ``Pages in the `knowledge` brain, veracity updates`` with ``Pages in the `knowledge` brain``.
2. "Who writes which file": replace the row ``| `knowledge` brain, veracity of every brain | scribe |`` with the template row ``| `knowledge` brain | scribe |``.
3. The decision flow (`docs/adlc/rules/flows.md`, or section 4 when the flow is still there): replace these 2 texts, and keep the rest of each line.
   - Replace `decision-judge validates the pages it used (scribe)` with ``decision-judge sends scribe `learn`, and `correct` when the answer is against the pick``.
   - Replace `A veto by number → ASK, and the pages lose veracity` with ``A veto by number → ASK, and scribe gets `correct` for the pages of the decision``.
4. In each file of `docs/adlc/roles/`, find the words `veracity`, `last_validated` and `knowledge:validate`, and the section name `Validate and lower`. Show the user each part that you find. Remove the part when the new role file of the skill folder makes it unnecessary.
5. Skip a part of the items 1 to 3 that is there already. Keep an item that has another text, and show the user the difference.
6. Section 9: add the row `Migrated to sofa template version 57; no page of a brain has a score`.
7. Set `<!-- sofa-template-version: 57 -->`.

## 55 → 56
<!-- step: story-station-count -->

`dispatch.sh` refuses the Count `0–n`, so no story station starts. This step changes only the roles table and section 9. It starts no session.

1. The roles table: in the row that starts with `| story-station |`, when the `Count` cell is `0–n` or `0-n`, replace it with `—` (no limit). Keep each other value, because it is the limit of the repository. Skip this item when the table has no such row.
2. Section 9: add the row `Migrated to sofa template version 56; the Count of story-station is —`.
3. Set `<!-- sofa-template-version: 56 -->`.

## 54 → 55
<!-- step: link-card -->

In the generic chat, a linked person confirms each new user on a link card `LINK-<n>`. The chat-connector sends the number of the card directly to hitl, and hitl posts the card with no `Judge:` line. This step changes 2 rules and section 9. It starts no session. A team with no generic chat adapter does it too, because the rules name the adapter.

1. The rule that starts with `Cards go through decision-judge.` (`docs/adlc/rules/cards.md`, or section 2 when the rule is still there): find it by that text, not by its number. Add this sentence after the words `and does not post it.`: `` A link card `LINK-<n>` of the generic chat does not take this route: the chat-connector sends its number to hitl in a `TASK`, and hitl writes and posts the card with no `Judge:` line. `` Skip this item when the rule names `LINK-<n>`. When another rule or card line of the repository says that `REC-<n>` is the only card with no `Judge:` line, add the link card there as the second exception.
2. The rule that starts with `Posts in the team chat.` (`docs/adlc/rules/chat.md`, or section 2): add this sentence after the words `so the chat-connector routes each reply.`: `` In the generic chat, a message of a user with no link to a person page goes to no role: the chat-connector keeps it (`sofa-chat user hold`) until a linked person answers the link card of that user. `` Skip this item when the rule names `sofa-chat user hold`.
3. Check `docs/adlc/roles/hitl.md`, `chat-connector.md` and `requests.md`, when present, because a repository role wins over the plugin role. When a line says that each card needs a `Judge:` line, add the link card as an exception. When a line sends a user of the generic chat with no link to requests, or runs `sofa-chat user set` in a session, remove that part.
4. Section 9: add the row `Migrated to sofa template version 55; a link card of the generic chat goes from the chat-connector to hitl`.
5. Set `<!-- sofa-template-version: 55 -->`.

## 53 → 54
<!-- step: answer-to-each-station-that-waits -->

The orchestrator now sends an `ANSWER` to each station that waits for the decision, not only to the role that asked. The role file of the plugin has the rule, and this step makes the decision flow say the same. This step changes only the decision flow and section 9, and starts no session.

1. Find the decision flow: section 4 of `docs/adlc.md`, or `docs/adlc/rules/flows.md` when section 4 names that file. Replace the line `→ orchestrator sends the ANSWER to the role that asked, and to the planner or the architect when a rule or an ADR changes` with `→ orchestrator sends the ANSWER to each station that asked, relayed or waits for it, and to the planner or the architect when a rule or an ADR changes`. Keep the spaces before the line. When the team changed the line, keep it as it is and tell the user. When the new line is already there, change nothing.
2. Section 9: add the row `Migrated to sofa template version 54; an ANSWER goes to each station that waits for it`.
3. Set `<!-- sofa-template-version: 54 -->`.

## 52 → 53
<!-- step: rules-in-files -->

The full text of the rules moves out of `docs/adlc.md` into the files of `docs/adlc/rules/`, 1 file for each type of action. `docs/adlc.md` keeps 1 line for each rule, and a table that gives the file to read before each type of action. So a session reads much less at its start, and it reads the full text of a rule just before it needs the rule. This step moves text. It changes no rule, and it starts no session.

1. Do each step with a lower number first. Then run `python3 <skill folder>/scripts/sofa_rules_split.py --repo <worktree>`. It moves each rule, each flow, the card and the start commands into a file of `docs/adlc/rules/`, with the words and the rule numbers of the repository, and it keeps each custom line. In the old place it writes the line of the template that names the file. When its exit code is not 0, it changed nothing: tell the user its message, and stop. When section 2 already names `docs/adlc/rules/`, or when the file has no text that the template has in a rule file, it changes nothing.
2. The script prints the numbers of the rules that stay in `docs/adlc.md` in full, and that the template does not keep there. Such a rule is only in this repository, or it has another title than in the template, or the line of the template for it names a rule that this repository does not have. Tell the user these numbers. The retro can move such a rule into a file later.
3. The script also prints the numbers of the rules that moved with other words than the template has. The line of such a rule in section 2 is the line of the template. Read each of these rules in its file. When the rule gives another limit than its line, write the limit of the repository into the line, because a session that does not do the action of the rule reads only the line. When a text after the last rule of section 2 moved with that rule and is not a part of it, move the text back to the end of section 2.
4. Put the new files in the same commit as `docs/adlc.md`, because a session gets no brief when `docs/adlc.md` names a file that is not there.
5. Section 9: add the row `Migrated to sofa template version 53; the full text of the rules is in docs/adlc/rules/`. When the repository has no such folder, add only `Migrated to sofa template version 53`.
6. Set `<!-- sofa-template-version: 53 -->`.

## 51 → 52
<!-- step: second-way-exceptions -->

The station skill now has the rule for a call that a safety check refuses (Rule 5b), so each team gets it from the plugin. `docs/adlc.md` keeps only the exceptions of the repository. This step changes only section 2 and section 9, and starts no session.

1. Section 2: add the template rule that starts with `Exceptions after a refusal of a safety check.` after the last rule of the section, with the next free number. Skip this item when section 2 has the rule.
2. Find each text of `docs/adlc.md` that permits a route after a refusal of a hook, of the auto mode check or of a permission rule. Keep the text, its number and its place. In the new rule, replace `none` in `Exceptions of this repository: none.` with a reference to each such text, for example `rule 14`. With no such text, keep `none`. Add no exception, and make no exception wider.
3. When section 2 has a rule of the repository that forbids a second way after a refusal, keep it, and tell the user that Rule 5b of the station skill now has this rule, so the repository can shorten its own rule.
4. Section 9: add the row `Migrated to sofa template version 52; the exceptions after a refusal of a safety check have 1 place`.
5. Set `<!-- sofa-template-version: 52 -->`.

## 50 → 51
<!-- step: card-with-buttons -->

A generic chat adapter can show a card as 1 message with a button for each option, and this step makes section 7 say it. Nothing changes for a team before a person turns these cards on. This step changes only section 7 and section 9, and starts no session.

1. Section 7: find the list of the messages of the card thread (its first item starts with `The top message in the channel`). After this list, add the template paragraph that starts with `A card with buttons:`. Skip this item when section 7 has the paragraph. When section 7 has no such list, tell the user and add nothing.
2. When the file `docs/adlc/roles/hitl.md` has its own steps for the post or the answer of a card in the generic chat, tell the user: these steps win over "Cards with buttons" of the plugin role file, so the file needs an exception for these cards before a person turns them on. Change no word of the file, because it holds the rules of the repository.
3. Section 9: add the row `Migrated to sofa template version 51; the card with buttons of a generic chat adapter`.
4. Set `<!-- sofa-template-version: 51 -->`.

## 49 → 50
<!-- step: story-station-scope -->

A story station stops when the spec of its story must change after the PR opened, and when the story reaches a limit of judged heads or of cost. It then sends `BLOCKED` with the new tag `scope`. The old row of section 5 names only 3 tags. This step changes only section 5, the role files in `docs/adlc/roles/` when present, and section 9. It starts no session.

1. Section 5: in the row that starts with ``| `BLOCKED` |``, add the tag `scope` to the list of the tags, and add the template sentences that start with `` `scope`: the scope of the story grows``. Keep each other word of the row. Skip this item when the row already names `scope`.
2. Find each text of the files in `docs/adlc/roles/` that stops a specifier, or an orchestrator, at a spec file of the story on `main` or at an open PR of the story. Add the exception for a `TASK` with the subject `<ID>-amendment` (specifier role file, "IDs"), because a repository role wins over the plugin role. Skip this item when no file has such a text.
3. Section 9: add the row `Migrated to sofa template version 50; BLOCKED has the tag scope`.
4. Set `<!-- sofa-template-version: 50 -->`.

## 48 → 49
<!-- step: roadmap-report-mention -->

hitl posts the roadmap report with no mention, and this step makes the mention rule say it. This step changes only section 2 and section 9, and starts no session.

1. Section 2, the rule `Mention the human team`: when the rule already says, in any words, that the roadmap report of hitl mentions nobody, skip this item. Else add the sentence `The roadmap report of hitl mentions nobody.` at the end of the rule. Change no other word of the rule, because it can hold the text of the repository. When section 2 has no rule `Mention the human team`, tell the user and add nothing.
2. Section 9: add the row `Migrated to sofa template version 49; the roadmap report of hitl mentions nobody`.
3. Set `<!-- sofa-template-version: 49 -->`.

## 47 → 48
<!-- step: story-station-stops-at-review -->

A story station now ends at `REVIEW`. The orchestrator stops its session, the script `sofa-claim-renew` renews its Plan claim, and the orchestrator does the end steps after the merge. The old text gives each stopped session with an open item a fresh restart, so it would start a waiting station again. This step changes only the roles table, section 8, the role files in `docs/adlc/roles/` when present, and section 9. It starts no session.

1. The roles table: in the row that starts with `| story-station |`, replace the last cell with the template cell. Skip this item when the table has no such row, or when the cell already names `REVIEW` as the end.
2. Section 8: find the paragraph that starts with `If a session stops before its item is done`. After its sentence about the fresh restart after 15 minutes, add the template sentence that starts with `A story station that waits for its merge`. Skip this item when the paragraph already has it.
3. Find each sentence of the files in `docs/adlc/roles/` that gives a step to a story station after the merge (the release of the claim, a `DONE` for its story, the end of a part), or that starts a step "on the `DONE` of a station". Change it to the subsections "A station that waits for its merge" and "The end of a merged story" of the orchestrator role file, because a repository role wins over the plugin role.
4. Section 9: add the row `Migrated to sofa template version 48; a story station stops at REVIEW and the orchestrator finishes the story`.
5. Set `<!-- sofa-template-version: 48 -->`.

## 46 → 47
<!-- step: story-station-plugins-off -->

A story station can start without the plugins that it does not use, so its context is smaller at each model call. A new row of section 1 names them. This step changes only section 1 and section 9. It starts no session.

1. Section 1: add the row `Story station plugins off` of the template right after the row `Story stations`, with the value `none`, so each plugin stays on as before. Skip this item when the row is there, or when the team has no row `Story stations`.
2. Item 1 is optional: a missing row is `none`. To turn a plugin off, write it as `<plugin>@<marketplace>`, the form of `claude plugin list`. A plugin that is off also loses its hooks, so read its hooks first, also each `PreToolUse` hook, because such a hook can answer `deny` or `ask`. The start of a story station refuses `sofa`, and a plugin that a role file, the role prompt or a shared skill of a story role uses.
3. Section 9: add the row `Migrated to sofa template version 47; the row Story station plugins off`.
4. Set `<!-- sofa-template-version: 47 -->`.

## 45 → 46
<!-- step: router-skips-proofs -->

Nobody reads a router in each proof folder, so the router rule leaves out the Proofs folder of section 1 and each folder below it. The old text sent each new folder of a PR to the designer, also a proof folder. This step changes only 1 line of section 4, and section 9. It starts no session.

1. Section 4, the line that starts with `- A new folder in a PR`: replace the old text with the new text. Skip this item when the line already has the words `except a folder in the Proofs folder`, or when the team has no such line.
   - Old: `- A new folder in a PR → designer (router).`
   - New: `- A new folder in a PR → designer (router), except a folder in the Proofs folder of section 1.`
2. Section 9: add the row `Migrated to sofa template version 46; a folder in the Proofs folder needs no router`.
3. Set `<!-- sofa-template-version: 46 -->`.

## 44 → 45
<!-- step: spec-learn-then-remove -->

A spec lives only until its implementation. The code PR that implements a spec also learns it into the system design (`system-design:learn`) and deletes the spec file. The old text kept the spec files until each story of the feature was closed, and then the specifier deleted them in a separate PR with no learn step, so the design of a feature was only in the code. This step changes only the feature flow block, section 3, the role files in `docs/adlc/roles/` when present, and section 9. It starts no session.

1. The feature flow block: when the line that starts with ``  → implementer: code PR`` has the words `deletes the spec file`, skip this item. Else replace that line with the template line that starts with ``  → implementer: code PR``, and remove the line that starts with ``  → when each story of the feature is closed in Plan: specifier deletes the spec files``. Keep each other line.
2. Section 3: in the row that starts with `| implementer |`, add `system-design:learn` before `wrapup` in the skills cell, and replace the last cell with the template cell. Skip a cell that already has these words. In "Who writes which file", add the template words after `designer` in the row of the `system-design` brain, and after `specifier` in the row of the specs. Skip a row that already names the implementer.
3. Find each sentence of the files in `docs/adlc/roles/` that says that the specifier deletes the spec files of a closed feature, or that a spec text is not copied to the system design. Change it to the rule of item 1, because a repository role wins over the plugin role.
4. Section 9: add the row `Migrated to sofa template version 45; the code PR that implements a spec learns it into the system design and deletes it`.
5. Set `<!-- sofa-template-version: 45 -->`.

## 43 → 44
<!-- step: plan-bug-records -->

With Plan, each bug and each security finding gets 1 Plan record (`Bug` or `SecurityFinding`, ADR-0059), and the role that finds it writes the record. The old text said that Plan has no bug type, so no role wrote a record, and the quality card had no escape rate and no count of security findings. This step changes only section 2, section 9, and the role files in `docs/adlc/roles/` when present. It starts no session.

1. Section 2: add the template rule that starts with `Bugs and security findings are Plan records.` after the last rule of the section, with the next free number. Skip this item when section 2 has the rule.
2. Find each sentence of `docs/adlc.md` and of the files in `docs/adlc/roles/` that says that Plan has no bug type, or that a bug gets no Plan record. Change it to the rule of item 1, because a repository role wins over the plugin role. Keep a row of section 9 as it is, because it is history. When the sentence names a decision of the team for another rule, keep it, and write in it which plugin text it replaces.
3. A team with the legacy Product backend keeps its text: the rule of item 1 applies only with Plan.
4. Section 9: add the row `Migrated to sofa template version 44; a bug or a security finding is a Plan record`.
5. Set `<!-- sofa-template-version: 44 -->`.

## 42 → 43
<!-- step: plan-no-sync -->

The publisher process of the tracker publishes each change of Plan to the board. It needs no `SYNC`, and no session checks a preview before an apply. The old texts said that the tracker applies a preview after a `SYNC` of the orchestrator, so a team could wait for a message that nobody sends. This step changes only section 1, section 5, section 9, and the role files in `docs/adlc/roles/` when present. It changes no text of the legacy Product backend, and it starts no session.

1. Section 1, the paragraph that starts with `Keep the GitHub Project and its bindings.`: replace the old text with the new text. Skip this item when the paragraph already says that the tracker publishes Plan with no `SYNC`, or when the team has no such paragraph.
   - Old: `` it previews, then it applies that preview after a `SYNC` of the orchestrator. ``
   - New: `` its publisher process (`sofa-publish start`) publishes each Plan change, with no `SYNC` and with no check of a preview by a session. ``
2. Section 5, the row of the message types that starts with `` | `SYNC` | ``: replace the row with the new text. Find the row by its first cell, because a repository can have other words in the second cell. When the second cell has words of the repository about the legacy Product backend, keep these words, and change only the part about Plan to `` Plan needs no `SYNC`. ``
   - Old: `` | `SYNC` | The tracker updates the existing Project from Plan; legacy Product copies roadmap files on `main` to the board. | ``
   - New: `` | `SYNC` | Legacy Product only: the tracker copies the roadmap files on `main` to the board. Plan needs no `SYNC`. | ``
3. Find each other sentence of `docs/adlc.md` and of the files in `docs/adlc/roles/` that says that a publication of Plan waits for a `SYNC`, or that the tracker checks a preview before an apply of Plan. Change it to the rule of item 1, because a repository role wins over the plugin role. Keep a row of section 9 as it is, because it is history. When the sentence names a decision of the team for another rule, keep it, and write in it which plugin text it replaces.
4. Section 9: add the row `Migrated to sofa template version 43; a Plan publication needs no SYNC`.
5. Set `<!-- sofa-template-version: 43 -->`.

## 41 → 42
<!-- step: card-route -->

Only decision-judge writes a card, and the orchestrator forwards it unchanged to hitl in the same turn. The old text said that only decision-judge sends a card to hitl, so a card could stop at the orchestrator and reach no person. This step changes only section 2, section 3, the flow blocks, section 9, and the role files in `docs/adlc/roles/` when present. It starts no session.

1. Section 2: find the rule that starts with `Cards go through decision-judge.` by that text, not by its number, because a repository can have it at another number. Replace each old sentence with its new text. Keep the number of the rule and each other sentence of it.
   - Old: `` Only decision-judge sends a card to hitl, with its `Judge:` line. ``
   - New: `` Only decision-judge writes a card, with its `Judge:` line, and it sends the card to the orchestrator as an `ASK` for hitl. The orchestrator forwards it unchanged to hitl in the same turn. ``
   - Old: `` The orchestrator never writes or sends a card to hitl itself, except the recommendation card `REC-<n>` of the queue fill. ``
   - New: `` The orchestrator never writes a card itself, except the recommendation card `REC-<n>` of the queue fill. ``
2. Skip item 1 when the rule already says that decision-judge writes the card and the orchestrator forwards it to hitl. Such a rule can name an old sentence in a statement that it replaces that sentence: keep the statement.
3. When a rule of the repository gives the old route in its own words, show that rule and the template rule in the migration PR, and change its route to the route of the template. When the rule names a decision of the team for another route, keep the rule, and write in it that it replaces the template rule "Cards go through decision-judge". When no rule gives the route of a card, add the template rule after the last rule of the section, with the next free number.
4. Section 3, the row that starts with `| decision-judge |`, and the flow blocks: replace each old text with its new text. Keep a repository line that has its own text and gives the same route as item 1. Change the route of each other line as item 3 says. When item 3 keeps a rule of the team for another route, change none of these lines, and name them in the migration PR.
   - Old: `` `ANSWER`, or `ASK` to hitl ``
   - New: `` `ANSWER`, or `ASK` for hitl (the orchestrator forwards it) ``
   - Old: `` after 3 rounds  → decision-judge → hitl ASK ``
   - New: `` after 3 rounds  → decision-judge → card → orchestrator forwards it unchanged → hitl ``
   - Old: `` no metric to watch → 1 ASK to hitl ``
   - New: `` no metric to watch → 1 ASK → decision-judge → card → orchestrator forwards it unchanged → hitl ``
   - Old: `` cell = ask    → hitl: card → human ``
   - New: `` cell = ask    → card → orchestrator forwards it unchanged → hitl → human ``
5. Check each file in `docs/adlc/roles/`, because a repository role wins over the plugin role. When a line says that decision-judge sends its card to hitl itself, or that the orchestrator sends no card to hitl, change it to the route of item 1. When the line names a decision of the team for another route, keep it, and write in it which plugin text it replaces. Still do items 1 and 4, and name in the migration PR each text of `docs/adlc.md` that gives another route than this line.
6. Section 9: add the row `Migrated to sofa template version 42; decision-judge writes each card and the orchestrator forwards it`. When item 3 keeps a rule, or item 5 keeps a line, of the team for another route, add this row in its place: `Migrated to sofa template version 42; the team keeps its own route for a card`.
7. Set `<!-- sofa-template-version: 42 -->`.

## 40 → 41
<!-- step: story-station -->

A team can give each story to 1 story station: 1 session that runs the implementer and the 4 judges of the story as subagents behind a hook (ADR-0039). The feature is off by default. This step changes only section 1, section 3 and section 9, and starts no session.

1. Section 1: add the row `Story stations` of the template right after the row `Re-ping time`, with the value `off`, so the repository keeps its current behavior. Skip this item when the row is there.
2. Section 3, the table of roles: add the template row that starts with `| story-station |` right before the row that starts with `| operator |`. Skip this item when the row is there.
3. Items 1 and 2 are optional for a team that keeps the feature off: a missing `Story stations` row is `off`, and the orchestrator then starts no story station. To turn the feature on, a team needs both rows and the value `on`.
4. Section 9: add the row `Migrated to sofa template version 41; the Story stations row and the story-station role`.
5. Set `<!-- sofa-template-version: 41 -->`.

## 39 → 40
<!-- step: chat-route-key -->

Each role reaches Slack and the chat of the generic adapter only through `sofa-chat`, and a route key has the form `chat.route.<adapter>.<id>` (ADR-0055). This step changes section 2, section 3, section 7, section 9, and the chat role overlays when present. It starts no session.

1. Section 2, the rule `Posts in the team chat`: replace the words from `` `slack.route.<ts>` in Slack `` to `in Teams.` with the words of the template rule: `` `chat.route.<adapter>.<id>` in Slack or the generic chat, with the `id` of the thread, and the card key of the role in Teams. `` Keep each other sentence of the rule. Delete no `slack.route.<ts>` key of the state store, because the chat watch still reads a key of an older version.
2. Section 2, the rule `Mention the human team`: after the words about the `slack-id:` tag, add the words of the template rule about the chat of the generic adapter (`sofa-chat user find --slug <slug>`).
3. Section 7: in each line that names the section `"With Slack"` of `hitl.md`, write the name `"With Slack or the generic adapter"`. In the line that starts with `In Slack, hitl posts the card as a thread`, take the start of the template line.
4. Section 3: in the row that starts with `| chat-connector |`, replace the cell that starts with `Slack is set up` and the cell that starts with `Slack events of the spool` with the cells of the template row. In the `Tiers:` paragraph, replace the sentence about the chat-connector, from `chat-connector is` to `does not start it.`, with the sentence of the template, so the orchestrator also starts the role for a team with only the generic adapter.
5. Check `docs/adlc/roles/hitl.md`, `requests.md`, `chat-connector.md` and `chores.md`, when present, because a repository role wins over the plugin role. Replace `sofa-slack post` with `sofa-chat post`, `sofa-slack react` and `unreact --ts <ts>` with `sofa-chat react` and `unreact --id <id>`, `sofa-slack replies` and `reactions` with `sofa-chat read --id <id>`, `sofa-slack link --ts <ts>` with `sofa-chat link --id <id>`, and `slack.route.<ts>` with `chat.route.<adapter>.<id>`. Replace the field names `ts`, `thread_ts` and `item_ts` of a watch line with `id`, `thread` and `target`. Give `--adapter <adapter>` on each reply in a thread, each mark, each read and each link of a message that exists ("The adapter of a message" of `references/chat-messages.md`). Keep `sofa-slack history`, because the poll before the handover is only for Slack.
6. Section 9: add the row `Migrated to sofa template version 40; the roles post through sofa-chat, and a route key is chat.route.<adapter>.<id>`.
7. Set `<!-- sofa-template-version: 40 -->`.

## 38 → 39

A team turns the agreement rule of decision-judge on or off, and sets the number of roles that must agree (PLAN-STORY-637). This step changes only section 1 and section 9, and starts no session.

1. Section 1: add the row `Agreement rule` of the template right after the row `Risk appetite`. When section 4 of the repository already has an agreement rule paragraph (a paragraph that starts with `Agreement rule`), write the value `on, 3`. Else write the value `off`, so the repository keeps its current behavior.
2. When the repository has its own text of the agreement rule (a paragraph of section 4 that starts with `Agreement rule`, or a section of `docs/adlc/roles/decision-judge.md`), delete it or change it in this migration so that it gives the same answer as `references/decision-tables.md`, "Agreement rule". Else write a replace statement that names its decision.
3. Section 9: add the row `Migrated to sofa template version 39; the Agreement rule row of section 1`.
4. Set `<!-- sofa-template-version: 39 -->`.

## 37 → 38

The live Board rows name the files that the board-writer publishes (`index.html` and `data.json`, and `live.json` after `/sofa:board live artifact stop`), in place of the old documents `board/state` and `board_parts/*`. This step changes only section 3 and section 9, and starts no session.

1. Section 3, the table of roles: in the row that starts with `| board-writer |`, when the last cell names `board_parts`, replace that cell with the cell of the template row. Else skip this item.
2. Section 3, "Who writes which file": when the row that starts with `| The live Board artifact` names `board_parts`, replace the row with the template row. Else skip this item.
3. Section 9: add the row `Migrated to sofa template version 38; the live Board rows name the files of the artifact`.
4. Set `<!-- sofa-template-version: 38 -->`.

## 36 → 37

Slack and Teams speak as one factory and show the state of a person's Slack message. This step changes section 2, section 9, and chat role overlays when present. It starts no session.

1. Section 2: add the template rule `One voice in chat` if it is absent, with the next unused rule number.
2. In `PR post to Slack`, replace the requirement to post the author role and file paths with the template wording about review topics in plain words. Keep the PR selection, mention, and merge rules.
3. Check `docs/adlc/roles/requests.md`, `hitl.md`, `chat-connector.md`, and `chores.md`, when present, because a repository role wins over the plugin role. Add the reference to `<skill folder>/references/chat-messages.md`. Apply the plugin's mark lifecycle to Slack message events, including cleanup after a post or an event with no post. Apply one voice to Slack and Teams text only. Remove `REQUEST · <id>` from chat answers, but keep it in GitHub issue comments when repository checks read it. Keep request IDs in work orders and thread or card mappings. For Teams question cards, use the saved `Asked at` text and retry rules of the plugin role instead of a visible question ID.
4. Section 9: add the row `Migrated to sofa template version 37; Slack message marks and one voice in chat`.
5. Set `<!-- sofa-template-version: 37 -->`.

## 35 → 36

decision-judge and its assessor read the decision tables from the plugin file `references/decision-tables.md` (PLAN-STORY-634). This step changes only section 4 and section 9 of `docs/adlc.md`, and maybe `docs/adlc/roles/decision-judge.md`. It starts no session.

1. Section 4: add the template line that starts with `decision-judge and its assessor read` right after the heading `### Decision tables`. Keep the tables of the repository below it.
2. Compare the text of section 4 of `docs/adlc.md`, from `The assessor of \`decision-judge\` gives each question` to `is always \`Ask\`.`, with the same text of `<skill folder>/references/decision-tables.md` (remove the whitespace at line ends).
   - When they are the same, write nothing more.
   - When they differ, find the ADR, or the person and the date, that made the change of the repository, in `log.md` or in the section 9 change log. Write this line in `docs/adlc/roles/decision-judge.md` (make the file when it does not exist): `Use the decision tables of section 4 of docs/adlc.md. This replaces references/decision-tables.md (<ADR, or a person and the date>).`
   - When you find no D-id and no ADR, write no line, and send `BLOCKED · decision` with 2 options: keep the tables of the repository (then write the line with the D-id of the answer), or take the tables of the plugin (then copy the plugin text into section 4).
3. Section 9: add the row `Migrated to sofa template version 36; decision-judge reads references/decision-tables.md`.
4. Set `<!-- sofa-template-version: 36 -->`.

## 34 → 35

Cards go through decision-judge (PLAN-STORY-633). This step changes only section 2 and section 9, and starts no session.

1. Section 2: when no rule of the repository says that each `ASK` and each `BLOCKED · decision` goes through decision-judge, add rule 10 of the template ("Cards go through decision-judge") after the last rule of the section, with the next free number. Keep each repository rule. When a repository rule already says it, show the difference from the template and do not add the rule.
2. Section 9: add the row `Migrated to sofa template version 35; cards go through decision-judge`.
3. Set `<!-- sofa-template-version: 35 -->`.

## 33 → 34

A detached publisher process runs the board rounds of the Plan backend, and the tracker runs no `sofa-publish run` (PLAN-STORY-984, ADR-0045). This step changes only the feature flow block and section 9, and starts no session.

1. The feature flow block: replace the line ``  → Plan check → the tracker publishes with `sofa-publish run``` with the template line ``  → Plan check → the publisher process of the tracker (`sofa-publish start`) publishes``. Keep a repository line that has its own text.
2. Section 9: add the row `Migrated to sofa template version 34; the publisher process of the tracker publishes Plan`.
3. Set `<!-- sofa-template-version: 34 -->`.

## 32 → 33

The scheduler row gives the model and the effort of the bg-watch launcher. This step changes only section 3 and section 9, and starts no session.

1. Section 3, the roles table, the row of `scheduler`: when its `Model` cell is `claude-haiku-5-5`, replace it with `claude-sonnet-5-5`. When its `Effort` cell is `low`, replace it with `—`. Change each cell on its own, and keep each other cell. When a cell has another value, keep it and show the difference from the template to the user, because the retro owns the row.
2. Section 3: add the template paragraph `Scheduler:` after the paragraph `Output style:` when the file has no paragraph `Scheduler:`.
3. Section 9: add the row `Migrated to sofa template version 33; the scheduler row gives the bg-watch model and effort`.
4. Set `<!-- sofa-template-version: 33 -->`.

## 31 → 32

Each session saves the GitHub GraphQL budget. This step changes only section 2 and section 9, and starts no session.

1. Section 2: when no rule names GraphQL, add the template rule "The GitHub GraphQL budget" as the next rule number. When a rule of this repository already names GraphQL, keep it, because it is a choice of this repository, and show it to the user with the template rule. When `main` has another required check than `ci-required`, show it to the user, because the plugin merger reads only `ci-required` (a limit of this version).
2. Section 9: add the row `Migrated to sofa template version 32; the GitHub GraphQL budget rule`.
3. Set `<!-- sofa-template-version: 32 -->`.

## 30 → 31

A user step gives 3 items: the commands, the folder and the check (PLAN-STORY-626). The merger runs on Sonnet (PLAN-STORY-647). This step changes only section 3, section 4, section 5 and section 9, and starts no session.

1. Section 3, the roles table, the row of `merger`: when its `Model` cell is `claude-haiku-5-5` and its `Compact at` cell is `200k`, replace the `Model` cell with `claude-sonnet-5-5` and the `Compact at` cell with `300k`. Change each cell on its own. Keep the `Effort` cell and each other cell. When the row has another model, keep the row, because that model is a choice of this repository. When only 1 of the 2 cells has the old value, keep the row and show it to the user with the template row.
2. Section 4, the blocker flow: when the line that starts with `- Blocker from any role` already names the commands, the folder and the check, skip this item. Else replace that line with the template line.
3. Section 5, the row `BLOCKED`: when the row already names the commands, the folder and the check, skip this item. Else add the template sentence `A \`user step\` gives the commands, the folder and the check (station Rule 5).` at the end of its cell.
4. Section 9: add the row `Migrated to sofa template version 31; a user step gives the commands, the folder and the check, and the merger runs on claude-sonnet-5-5`.
5. Set `<!-- sofa-template-version: 31 -->`.

## 29 → 30

The rule "A Claude run on the subscription is not money". This step changes only section 2 and section 9 of `docs/adlc.md`, and starts no session.

1. Section 2: when it has a rule with the title "A Claude run on the subscription is not money", skip this item and keep its text. Else add the template rule "A Claude run on the subscription is not money" at the end of the list, with the next free number.
2. Section 9: add the row `Migrated to sofa template version 30; the rule "A Claude run on the subscription is not money"`.
3. Set `<!-- sofa-template-version: 30 -->`.

## 28 → 29

decision-judge decides only from a decision source, and the specifier deletes the specs of a closed feature. This step changes only section 1, the feature flow block, section 4 and section 9, and starts no session.

1. Section 1: when it has a row `Information sources decide`, skip this item. Else add the template row `Information sources decide` after the row `Risk appetite`, with the value `never` (decision-judge never decides from a page of the `knowledge` graph). Do not ask: tell the user that the value `new features` lets decision-judge decide from such a page until the first release of a feature.
2. The feature flow block: when it has a line with the words `specifier deletes the spec files`, skip this item. Else add the template line that starts with ``  → when each story of the feature is closed in Plan`` after the line that starts with ``  → plan-auditor``. Keep each other line.
3. Section 4, "Ask the Rule", item 5: replace the words ``a page of the `ddd` or `knowledge` brain with high veracity, a row of a built spec,`` with the template words ``a page of the `ddd` brain, a decision of a person or of decision-judge in the decision log,``, and replace the sentence `A row with no source stays open.` with the 3 template sentences from `An information source of the role file of decision-judge` to `A row with no source stays open.` Skip a part that is there already. Keep an item 5 that has another text, and show the user the difference from the template.
4. Section 9: add the row `Migrated to sofa template version 29; the row Information sources decide, the spec files of a closed feature, and the sources of an inferred row`.
5. Set `<!-- sofa-template-version: 29 -->`.

## 27 → 28

Only hitl, requests and the chat-connector post in the team chat, and each post writes the route key of its thread or card. This step changes only section 2 and section 9, and starts no session.

1. Section 2: when it has a rule that starts with `Posts in the team chat.`, skip this item. Else add the template rule `Posts in the team chat.` as the next rule of section 2, after the last rule. Do not renumber the other rules.
2. Section 9: add the row `Migrated to sofa template version 28; posts in the team chat and their route keys`.
3. Set `<!-- sofa-template-version: 28 -->`.

## 26 → 27

The merger reads verdicts and gates, and a test PR goes to a reviewer and a verifier. This step changes only section 3 and section 9, and starts no session. In section 3 of `docs/adlc.md`:

1. In the merger row, when the Skills cell is `station, rebase`, change it to `station`. Keep each other cell text.
2. In the feature flow, when the merger line has `rebase if needed`, change that line to the merger line of the template.
3. In the feature flow, when the tester line ends with `test PR → reviewer → merger`, change it to the tester line of the template.
4. Change each cell and line on its own. Keep a cell or line that has another text, because it is a value of the repository.
5. Section 9: add the row `Migrated to sofa template version 27; the merger reads verdicts and gates, and a test PR goes to a reviewer and a verifier`.
6. Set `<!-- sofa-template-version: 27 -->`.

## 25 → 26

A board round of the Plan backend needs no `SYNC`: the tracker publishes with `sofa-publish run` (PLAN-STORY-983, ADR-0045). This step changes only the feature flow block and section 9, and starts no session.

1. The feature flow block: replace the line ``  → Plan check → SYNC to the tracker, which publishes to the GitHub Project`` with the template line ``  → Plan check → the tracker publishes with `sofa-publish run` ``. Keep a line that has another text, and show the user the difference from the template. Do not change the `SYNC` text of the legacy Product backend.
2. Section 9: add the row `Migrated to sofa template version 26; the tracker publishes Plan with sofa-publish run, with no SYNC`.
3. Set `<!-- sofa-template-version: 26 -->`.

## 24 → 25

HITL cards use a Context-first layout. Each Slack option is a code block. This step changes only section 7 and section 9, and starts no session.

1. Section 7, the card parts: replace the old default title → question → `Related:` context → options list with the template header → `Context:` → question → decides block → options list. Keep an existing Context-first layout. Keep repository rules and show any difference from the template; do not replace the whole section, because it can hold repository-specific behavior.
2. Section 7, the Slack thread: add the template instructions for the context and option messages. Keep the `Context:` and `This answer decides:` blocks outside code blocks, with verified clickable links. Put each whole option in its own code block, with no bold markup. Keep the top message, owner mentions, quote message, answer line, and answer rules unchanged. Keep an explicit repository layout override and show the difference instead of replacing it.
3. Section 7: add the template `Links` rule when it has none. Add the Slack exceptions of the `Options` and `Pros and cons` rules, and the example with literal code fences. Replace old unfenced Slack option examples, but keep Markdown card examples for other channels. Do not add an example or a rule that is already there.
4. Check `docs/adlc/roles/hitl.md`, when it exists, for a layout override. Keep its repository rules and show any difference from the template, because the repository role wins over the plugin role. Do not change its notifications, answer rules, or watch behavior, because this step changes only the card layout.
5. Section 9: add the row `Migrated to sofa template version 25; Context-first HITL cards and Slack option code blocks`.
6. Set `<!-- sofa-template-version: 25 -->`.

## 23 → 24

The planner writes each Plan criterion. This step changes only section 3 and section 9, and starts no session.

1. Section 3, "Who writes which file": when it has a row that starts with `| Plan criteria`, skip this item. Else add the template row that starts with `| Plan criteria`, after the row that starts with `| PRD, planned roadmap stories and features`.
2. Section 9: add the row `Migrated to sofa template version 24; the Plan criteria row`.
3. Set `<!-- sofa-template-version: 24 -->`.

## 22 → 23

The section 1 row `Re-ping time`. This step changes only section 1 and section 9, and starts no session.

1. Section 1: when it has a row `Re-ping time`, skip this item. Else add the template row `Re-ping time` with the value `24h`, after the row `Slack`.
2. Section 9: add the row `Migrated to sofa template version 23; the row Re-ping time`.
3. Set `<!-- sofa-template-version: 23 -->`.

## 21 → 22

This step changes only section 7 and section 9, and starts no session.

1. Section 7: when section 2 or section 7 holds the words `never its base`, skip this item. Else add the template paragraph that starts with `A read at the start of a Slack watch is never its base`, after the item of the Slack card thread that starts with `In the thread: 1 short message for each option`.
2. Section 9: add the row `Migrated to sofa template version 22; no read at the start of a Slack watch is its base`.
3. Set `<!-- sofa-template-version: 22 -->`.

## 20 → 21

The start prompt names the store name of the session, and section 8 says why a sofa update that changes the skill folder needs a fresh restart. This step changes only section 8 and section 9, and starts no session.

1. Section 8: when section 8 holds the words `keeps the `PATH` and the git credential helper of its start`, skip this item. Else add the template paragraph that starts with `A session also keeps the `PATH``, after the paragraph that starts with `A live session does not change its model`.
2. Section 8, the start prompt: when it has a line that starts with `Your store name is`, skip this item. Else add the template line `Your store name is <session name>. Use it in session upsert and in each --session and --from.` after the line that starts with `Machine values:`.
3. Section 8: when section 8 holds the words `Each start prompt names the store name`, skip this item. Else add the template paragraph that starts with `Each start prompt names the store name of its session`, after the paragraph that starts with `The orchestrator start prompt is in the`.
4. Section 9: add the row `Migrated to sofa template version 21; the store name line and the fresh restart after a sofa update`.
5. Set `<!-- sofa-template-version: 21 -->`.

## 19 → 20

The template points to where the project defines its Definition of done, and names the file that the Board reads for it. This step changes only section 1, section 3 and section 9, and starts no session.

1. Section 1: add the 3 rows `Definition of done`, `Done checklist file` and `Exemptions` after the row `Healthy window`, each with the value `none`. `/sofa:setup` (step 5.9) asks for the real values later.
2. Section 3, "Who writes which file": add the template row that starts with `| The Done checklist file`, before the row that starts with `| Plan claims and heartbeats`.
3. Section 9: add the row `Migrated to sofa template version 20; the Definition of done rows`.
4. Set `<!-- sofa-template-version: 20 -->`.

## 18 → 19

The template names the Board, the product dashboard, where it also uses the word "board" for the GitHub Project, so a reader does not take one for the other. This step changes only section 1, section 3 and section 9, and starts no session.

1. Section 1: add the template paragraph that starts with `The rows \`Board tool\` and \`Board publisher\``, after the paragraph that starts with `A repository has 1 factory on 1 machine.`
2. Section 3, "Who writes which file": add the 2 template rows that start with `| The Board configuration` and `| The live Board artifact`, before the row that starts with `| Plan claims and heartbeats`.
3. Section 9: add the row `Migrated to sofa template version 19; the Board rows`.
4. Set `<!-- sofa-template-version: 19 -->`.

## 17 → 18

The `board-writer` role writes the live artifact of the Board (`/sofa:board live artifact`). It runs only while the kv value `board.live.url` is set, so this step starts no session and a team that does not use the Board changes nothing else.

1. Section 3: add the template row of `board-writer` before the row of `merger`.
2. Section 3, the `Tiers:` paragraph: add the template sentence that starts with `board-writer is \`on demand\``, before the sentence that starts with `Each other role`.
3. Section 9: add the row `Migrated to sofa template version 18; the board-writer role`.
4. Set `<!-- sofa-template-version: 18 -->`.

Do not set the key `board.live.url`: only `/sofa:board live artifact` writes it.

## 16 → 17

The `chat-connector` role watches Slack and Teams for the team and routes each event of a person to the role that owns it. hitl and requests keep their own chat watches until the orchestrator does the chat handover (`references/roles/orchestrator.md`, "The chat handover"), so this step stops no watch. This step also adds the rule "PR post to Slack" of the template to a file that does not have it, because no earlier step adds it, and writes the numbers of the file into the 2 rules that cite each other.

1. Section 3: add the template row of `chat-connector` after the row of `requests`.
2. Section 3, the `Tiers:` paragraph: add the template sentence that starts with `chat-connector is \`always\``, in 1 of 2 places. First search the full paragraph for a sentence that starts with `hitl is \`always\``. When the paragraph has it, add the new sentence directly after it, and not at another place. Only when the paragraph does not have it, add the new sentence directly before the sentence that starts with `Each other role`.
3. When Slack is set up (section 1 `Slack` is a channel), give the user the steps of "The Slack user step" of `references/roles/chat-connector.md`: the app token `SLACK_APP_TOKEN` and the Socket Mode events. The user does them in their own terminal and on `api.slack.com`. A team with only Teams needs no step.
4. Section 2, the rule "PR post to Slack" of the template. If section 2 has no rule whose text, after its number, starts with `PR post to Slack`, add the template rule at the end of the list, with the number that is 1 more than the highest rule number of section 2. A number that a step left free stays free. If section 2 has such a rule, keep it as it is. Then write the numbers of this file into the 2 rules that cite each other: in the rule whose text starts with `Mention the human team`, the sentence `The PR post of rule <n> mentions nobody.` names the number of the rule `PR post to Slack`, and in the rule `PR post to Slack`, `(the exception to rule <n>)` names the number of the rule `Mention the human team`. If the rule `Mention the human team` does not have that sentence, add the template sentence at its end. Change no other word of the 2 rules, because they can hold the text of this repository. If section 2 has no rule `Mention the human team`, tell the user and write no citation.
5. Section 9: add the row `Migrated to sofa template version 17; the chat-connector role`.
6. Set `<!-- sofa-template-version: 17 -->`.

Do not set the key `chat.connector.handover`, because only the orchestrator writes it after the chat handover.

## 15 → 16

In Slack, a card gets a quote message: the question again, with the answer line. This step changes only section 7, and has 1 step for the machine.

1. Section 7, the list of the Slack messages: add the template item 3 (the quote message), and make the option messages item 4. When the repository section 7 already has a quote message with an answer line, keep it, and show the user the differences from the template.
2. Section 7, the rule `Emojis`: replace it with the template rule.
3. Section 7, the rule `AskUserQuestion`: replace it with the template rule.
4. Machine: when `sofa:readiness` shows `floor-config` as `wrong` with "git ignores .claude/sofa-floor.json", do sub-steps 7 and 8 of `/sofa:setup` (step 5.7). When it shows `floor-config` as `missing`, offer `/sofa:setup` (step 5.7).
5. Section 9: add the row `Migrated to sofa template version 16; a Slack card has a quote message with the answer line`.
6. Set `<!-- sofa-template-version: 16 -->`.

## 14 → 15

A card is shorter, and in Slack it is a thread. This step changes only section 7.

1. Section 7: replace the section with the template section 7. When the repository section 7 already posts a card in Slack as a thread (a top message with the question, and 1 thread message for each option), keep it, and show the user the differences from the template.
2. Section 9: add the row `Migrated to sofa template version 15; a card is a thread in Slack`.
3. Set `<!-- sofa-template-version: 15 -->`.

## 13 → 14

A repository has 1 factory on 1 machine. This step removes the text for several machines and teams. This template-only step leaves the roadmap and selected backend unchanged.

1. Section 1, the table: add the row ``| Factory | `<app slug>` |`` after `Repository` (ask). The value is the slug of the GitHub App of the factory (the output of `<skill folder>/scripts/sofa-state kv get machine.github-app.slug` on the factory machine), or `none` for a team with no App.
2. Section 1: remove the sentence `They are the same on each machine that starts the team.`
3. Section 1, `Board publisher`: set it to the GitHub account of the factory (`<slug>[bot]`, or the `gh` account of a team with no App). Keep a value that already names that account.
4. Section 1: replace the subsection "Plan workspace and activation" with the paragraph about the `Factory` row and the subsection "Plan workspace" of the template. Remove each repository line there about an activation state, a workspace or control identity, a gate, or a machine that joins. Keep each other repository line.
5. Section 1, machine values. Change each line of this block on its own, and never replace the block as a whole, because a bullet can hold a value of this repository. Replace the first sentence with the template sentence. Replace each of the 3 bullets `Main folder`, `Skill folder` and `GitHub account` with the template bullet only when the bullet has the template 13 text. Template versions 11, 12 and 13 have the same text:
   - ``- Main folder: the absolute path of the main checkout on this machine.``
   - ``- Skill folder: the absolute path of the installed `sofa` plugin on this machine.``
   - ``- GitHub account: the account that the team acts as on GitHub. With a team App (`sofa-github check` exits 0), it is `<slug>[bot]`. Without an App, it is the active `gh` account on this machine. Sessions commit, push and open PRs as this account.``

   Keep each of the 3 bullets that has another text, because that text is a value of this repository: the step 10 → 11, item 3, keeps a `GitHub account` text of the repository and adds the sentence ``With a team App (`sofa-github check` exits 0), it is `<slug>[bot]`.`` at its end. Remove the `GitHub person` bullet.
6. Section 2: replace the rule whose text starts with `Mention the operator` with the template rule "Mention the human team". Keep its number, because other files cite the rules of this section. Keep each sentence that is a rule of this repository and names no operator and no machine.
7. Section 2 and "Repository rules": show the user each rule that exists only for several machines or teams, and remove it after the user agrees. These are: a rule that 2 teams or 2 machines work on 1 repository, a team part in a branch name, a bot for each machine, a floor publication, a block of decision ids, and each allowed special ref other than `refs/dolt/data`. Do not give a new number to a rule that stays: leave the number of a removed rule free, and say so in its place.
8. Section 3: in the tracker row, remove `plan:sync` from the skills. Change each cell of the row on its own, and never replace the row or the table as a whole, because a cell can hold a value of this repository. Replace the `Input` cell and the `Output` cell of the tracker row with the template cells, and the publisher row of "Who writes which file" with the template row, only when each has the template 13 text:
   - `Input`: ``Shared Plan item, actual working station, existing Project``
   - `Output`: ``Responsibility, confirmed claim result, board publication only by named publisher``
   - the publisher row: ``| GitHub Project publication from confirmed shared Plan; board from `main` for legacy Product | the configured named tracker publisher |``

   Keep each cell and the row when it has another text, because that text is a value of this repository. When a kept cell or row has the word `shared`, or the words `named` and `publisher`, in any case, show the user the differences from the template, and do not change it. Remove `plan:sync` from the skills cell also when you keep the Input or Output cell.
9. Section 4, the feature flow. Change each line on its own, and never replace the block as a whole, because it can hold repository-specific lines. Replace each line below with the template line in its place only when the line has the template 13 text. The leading spaces of a block line are not in its quote.
   - the sentence above the block: ``This flow uses confirmed shared Plan state and the retained GitHub Project. Legacy Product keeps its roadmap-file and board-sync instructions in the role files.``
   - the first line of the block: ``shared Plan workspace/control through the approved Git remote``
   - the last line: ``→ Plan check and confirmed shared publication → SYNC to the named GitHub Project publisher``
   - the `Gap in PRD or roadmap` line of the side flows: ``- Gap in PRD or roadmap, or a new request → planner → confirmed shared Plan result, or PR for PRD files → named tracker publisher updates the Project from Plan. Legacy Product uses roadmap files for its tracker `SYNC`.``

   This item does not change lines 2, 3 and 4 of the block: item 11 changes lines 2 and 4, and line 3 is the same in the template. Keep each line of this list that has another text, because that text is a value of this repository. When a kept line of this list has the word `shared`, or the words `named` and `publisher`, in any case, show the user the differences from the template, and do not change it. The show rule is only for a line that is not the same as the quote.
10. Section 5: replace the text of the `SYNC` row with the template text only when it has the template 13 text: ``Named publisher updates the existing Project from confirmed shared Plan; legacy Product copies roadmap files on `main` to the board.`` Keep a `SYNC` text that is different, because it is a value of this repository. When the kept text has the word `shared`, or the words `named` and `publisher`, in any case, show the user the differences from the template, and do not change it.
11. Section 4, lines 2 and 4 of the feature flow block. Do this item also when items 8, 9 and 10 kept a text in sections 3, 4 or 5. Replace each of the 2 lines below on its own, and keep the leading spaces of the line:
    - replace ``→ orchestrator reads fresh shared readiness and order`` with ``→ orchestrator reads readiness and order from Plan``
    - replace ``→ guarded shared publication and fresh holder check; uncertain outcome blocks work`` with ``→ a claim of another station blocks the work``

    When line 2 or line 4 has another text, keep it, because that text is a value of this repository.
12. Section 8: remove `of this machine` after `from the main folder`. In the start prompt, remove `, GitHub person <gh person>` from the `Machine values:` line.
13. Machine: when `sofa:readiness` shows `roadmap-backend` as `wrong` with "the Plan profile is still shared", the Plan profile needs `sofa-plan unshare` while the team is stopped. Do "One-time unshare" of `<skill folder>/references/planning.md` before the start of the team.
14. Machine, with the backend `plan`: run `<skill folder>/scripts/sofa-plan --repo <main folder> describe --json`. The automatic backup is on when `backup.auto` is `true`. Else run `/sofa:setup` (step 2.4).
15. Section 9: add the row `Migrated to sofa template version 14; 1 factory on 1 machine`.
16. Set `<!-- sofa-template-version: 14 -->`.

## 12 → 13

This is a template update, not a roadmap import or Plan activation. Do not run `migrate --apply`, create a store, change the selected backend, or start Plan writers as part of this step, because a template update supplies no approval for those changes.

1. Section 1: if `Roadmap backend` is absent, add `| Roadmap backend | product |`. This preserves the existing factory as explicitly legacy Product. Keep an existing `product` or `plan` choice. An unknown value needs a setup decision; do not infer a choice from installed plugins or profile files, because installation does not select a backend.
2. Section 1: if `Plan workspace` is absent, add `| Plan workspace | .claude/plan/local.json |`. This is an inactive path for a legacy Product factory, not permission to create or import a store. Keep an existing profile choice. Its path is relative to the main checkout, never a worktree, because all stations use the factory profile.
3. Add the template's "Plan workspace and activation" subsection if absent (from template version 14, its name is "Plan workspace"). Keep the existing board, Product docs, tools, role skill rows, and legacy Product flows when the selected backend is `product`. Do not replace these rows with the Plan-default rows, because the selected Product backend still owns them. Add a note before the flows that the selected backend's instructions in `<skill folder>/references/planning.md` and the shipped role files apply. For an already explicit Plan choice, check the workspace and repository role overrides before a start; the template update itself supplies no activation evidence.
4. Keep each repository rule and ownership boundary. Add the planning-contract source distinction: code, specs, and PRD come from `main`; selected Plan work comes from the Plan store of the factory; legacy Product work comes from roadmap pages on `main`. Retain the GitHub Project, its bindings, and its board publisher. Product Proofs lines still mean that the verifier ran the product as a user. Metrics remain in Sofa.
5. Section 9: add `Migrated to sofa template version 13; roadmap backend preserved`.
6. Set `<!-- sofa-template-version: 13 -->`.

A later request to use Plan is a separate change that the user approves. Follow `references/planning.md`, "Conversion of a legacy Product factory". A preview or an empty store is not a conversion. Do not run both roadmap backends, because their stores can disagree.

## 11 → 12

1. Section 3, the paragraph that starts with `Tier:`: if it has the words `, and it resumes a session that Claude Code stopped`, replace them with `. It gives a session that Claude Code stopped a fresh restart`. Skip it if the paragraph does not have these words.
2. Section 8, the line of the dispatch script: if it has the option `--resume`, remove that option and its value. In the template 11 text, that is the part ` [--resume <session id>]` at the end of the line. Skip it if the line does not have `--resume`.
3. Section 8, the paragraph that starts with `Exception, a fresh restart`. Replace the sentence `The same holds for the new session that the orchestrator starts when a resume fails.` with the 2 sentences of the template from `This holds for each restart`. Replace the sentence `Why: a store row with the old id makes the orchestrator resume a session that can lack the App env.` with the `Why:` sentence of the template. Skip each sentence that the paragraph does not have, because the paragraph can hold the words of the repository.
4. Section 8, the paragraph that starts with `If a session stops before its item is done`: find the sentence that has `--resume <session id>`. Replace that sentence with the text of the template paragraph after its first sentence. Remove each other sentence of the paragraph that has `You were resumed` or `If the resume fails`. Keep each other sentence of the paragraph, because it can be a rule of the repository. Skip this item if the paragraph does not have `--resume <session id>`, because then the repository already gives a stopped session a fresh restart.
5. Section 5, the row of `RESUME`: if its text is `From the orchestrator: continue the open item from the branch`, replace that text with the text of the template row. Skip this item if the row has other text, because it can be a rule of the repository.
6. Section 9: add the row `Migrated to sofa template version 12`.
7. Set `<!-- sofa-template-version: 12 -->`.

## 10 → 11

1. Section 2: add the template rules "Mention the operator" and "The App identity for git and gh" at the end of the list, with the next free numbers. From template version 14, the first rule has the title "Mention the human team": add that rule in its place. Skip a rule if section 2 already has a rule whose text, after its number, starts with the title of the template rule (the words in quotes above): keep that rule as it is, because its text can hold the details of this repository. Each file cites these 2 rules by their title, not by their number, so the numbers can differ from the template.
2. Section 8: add the paragraph "Exception, a fresh restart" of the template after the paragraph about the session names. Skip it if section 8 already has a paragraph that starts with `Exception, a fresh restart`.
3. Section 1, machine values: skip the `GitHub person` bullet when the template has none (template version 14 or later). Else, if the list has no bullet that starts with `- GitHub person:`, add the `GitHub person` bullet of the template after the `GitHub account` bullet. If the `GitHub account` bullet is ``- GitHub account: the active `gh` account on this machine. Sessions commit, push and open PRs as this account.`` (the text of version 10 before the App), replace it with the `GitHub account` bullet of the template. If it has another text that does not name `<slug>[bot]`, keep that text and add the sentence ``With a team App (`sofa-github check` exits 0), it is `<slug>[bot]`.`` at its end. The template got these 2 bullets after version 10 with no step, and the 2 new rules use them.
4. Section 8, start prompt: skip this item when the template line has no `GitHub person` (template version 14 or later). Else, if the `Machine values:` line has no `GitHub person <gh person>`, add `, GitHub person <gh person>` before its final full stop. The template got this value after version 10 with no step, and the rule "Mention the operator" needs it.
5. Section 9: add the row `Migrated to sofa template version 11`.
6. Set `<!-- sofa-template-version: 11 -->`.

## 9 → 10

1. Section 3, the paragraph that starts with `Tier:`. Keep a `Tier:` paragraph that has another text than the template 9 text below, because that text is a choice of this repository. Replace it with the `Tier:` paragraph of the template only when it has the template 9 text: ``Tier: `always` sessions start with the team and stay live. `on demand` sessions start when an item needs the role, and stop after 1 hour free (orchestrator role file). `cron` is a system cron job, not a session.`` When the kept paragraph has the words `stop` and `free`, in any case, show the user the differences from the template, and do not change it. Do not change the paragraph that starts with `Tiers:`.
2. Section 8: remove the sentence "A session that the orchestrator deleted (`claude rm`) is not in that list, so its number is free again." In the last paragraph, replace the resume prompt with the template text (the added sentence about the worktree). If the template has no resume prompt (template version 12 or later), skip this sentence. The step 11 → 12, item 4, then replaces the resume text of that paragraph.
3. Section 9: add the row `Migrated to sofa template version 10`.
4. Set `<!-- sofa-template-version: 10 -->`.

## 8 → 9

1. Section 3: for each of decision-judge, scribe, tracker, plan-auditor, merger and monitoring, set the tier to `on demand` if the row has `always`. Set the `Starts when` cell if the row has the template 8 text: decision-judge `Always running` becomes ``A `BLOCKED · decision`, or an `ASK` for hitl``, scribe `Always running` becomes ``A `learn:`, `validate` or `lower` task``, and monitoring `An environment exists` becomes ``An environment with logs or metrics exists, or a feature is `done` ``. Keep the `Starts when` cells of tracker, plan-auditor and merger, because template 9 has the template 8 text in them. Keep a tier or a `Starts when` cell that differs from template 8: that difference is a choice of this repository.
2. Section 3: add the `Tiers:` paragraph of the template below the roles table, above the `Compact at:` note. Then, for each row of the table that has the tier `always` after item 1, and whose role the paragraph does not name with ``is `always` ``, add the sentence ``<role> is `always`: a choice of this repository.`` before the sentence that starts with `Each other role`. Add the sentences in the order of the rows of the table. Keep the sentence that starts with `Each other role`. Write no other sentence of your own into the paragraph.
3. Section 4, decision flow: replace `knowledge:ask in a fork` with `knowledge:ask (station Rule 2)`, as in the template line.
4. Section 9: add the row `Migrated to sofa template version 9`.
5. Set `<!-- sofa-template-version: 9 -->`.

## 7 → 8

1. Header: in the sentence that names the retro session as the only owner of this file, add `docs/adlc/colours.md`.
2. Section 3, "Who writes which file": in the retro row, add `docs/adlc/colours.md`.
3. Section 6, step 2: add `docs/adlc/colours.md` to the files that the fast path can change.
4. Section 9: add the row `Migrated to sofa template version 8`.
5. Set `<!-- sofa-template-version: 8 -->`.

## 6 → 7

1. Section 3: remove the `Colour` column from the roles table, and remove the `Colour:` note below the table. The colours are now in `<skill folder>/references/colours.md`. The v6 template differs from that file in 2 rows only: `tracker` was `yellow`, and `scheduler` had no colour. Do not keep these 2 old values, because they are not a choice of this repository. For each other role whose old colour differs from that file, or that is not in that file, add a row with the role and the old colour to `docs/adlc/colours.md` (a table with the header `| Role | Colour |`), so the repository keeps its colour.
2. Below the `Output style:` note, add the `Colour:` line of the template.
3. Replace the sentence about a live session after `RELOAD` with the template sentence.
4. Section 9: add the row `Migrated to sofa template version 7`.
5. Set `<!-- sofa-template-version: 7 -->`.

## 5 → 6

1. Section 1:
   - Add the rows `Risk appetite` (ask), `Domain model` (`docs/domain` if the `ddd` brain exists, else `none`), `Proofs folder` (`docs/proofs`), `Environments` (ask), `Healthy window` (`24h`), `Slack` (`none`; `/sofa:setup` adds it later).
   - Add the table "Tools per role". Take `tracker` from the old `Board tool` value (GitHub Projects → `gh`). Ask the others, or set `built-in` and `none`.
   - `System design`: keep the value.
2. Section 2: replace the 15 rules with the new short section. The old rules 1–10 and 12–15 are now in the `sofa:station` skill. The old rule 11 (story `ready`) is the new rule 1. Add the new rules 2 (states, `released`) and 3 (who writes which file). Keep each repository-specific rule that the retro added: move it to section 1, "Repository rules".
3. Section 3: replace the roles table with the template table. For each row of the old table whose model, effort, colour or count differs from the v5 template, keep the old value (it is a choice of this repository). Add the columns `Tier` and `Output style`. Add the rows `requests`, `decision-judge`, `scribe`, `plan-auditor`, `merger`, `monitoring`, `scheduler`, `designer`, `business-domain`, `security`, `code-quality`, `troubleshooter`, `operator`, `feedback`, `ux-quality`, `updater`. Add the table "Who writes which file".
4. Skill names in the table and in `docs/adlc/roles/*.md`: `prd:` → `product:`, `adr:` → `architecture:`, `adr:scaffolding-adr-corpora` → `architecture:setup`, `pr-flow:reviewing-prs` → `code-review:reviewing-prs`, `ui-judge:*` → `playwright`.
5. The architect no longer owns the system design: if `docs/adlc/roles/architect.md` has lines about the system design, move them to `docs/adlc/roles/designer.md`.
6. Section 4: replace with the template section 4 (flows, release flow, decision flow, decision tables). Keep any repository change of the old "Ask the Rule" text.
7. Section 5: add the types `PAUSE` and `RESUME`.
8. Section 8: replace with the template section 8 (dispatch script, new start prompt).
9. Section 9: add the row `Migrated to sofa template version 6`.
10. Set `<!-- sofa-template-version: 6 -->`.
11. Machine: `.sofa.state.json` → the state store. If `.sofa.state.json` exists in the main folder, run `sofa-state init`. Then copy its sessions and its items, as the next sentences say. Run each copy command with `env -u CLAUDE_CODE_SESSION_ID`, because a migration writes the rows of other sessions and is not the write of 1 session of the team. Copy each session with `--no-id` in the command `sofa-state session upsert`: a name that has a row keeps its live id, and a new name gets `NULL`, so an old id does not count as a restart of a live session. Do not give `--id ""`, because `session upsert` refuses an empty `--id` for a name that has no stored id. Copy each item with `sofa-state item set`. `item set` accepts only these states: `backlog`, `ready`, `in progress`, `in review`, `fix round`, `waiting`, `blocked`, `done`, `merged`, `released`, `cancelled` and `superseded`. Copy each item with a state of this list. When the state of an old item is not in the list, the exit-2 message of `item set` names the word: use the nearest state of the list. When an old item has no state, use `--state backlog`. Skip an item whose id is not in the form `[A-Za-z0-9][A-Za-z0-9._:-]{0,79}`, and list it in the report of the migration. An id of the form `STORY-<n>`, `FEATURE-<n>` or `MILESTONE-<n>` is a roadmap row. Each other id is a work order. Copy each work order with `--session` and the session of the old item. When the old item has no session, give the name of the orchestrator of the team, because the orchestrator holds the work that no other session holds, and list the row in the report of the migration. Then delete the JSON file. Replace the `.sofa.state.json` line of `.git/info/exclude` with `.sofa/`.
12. Machine: run `/sofa:setup` for the new items (scheduler cron line, tools per role, human team).
