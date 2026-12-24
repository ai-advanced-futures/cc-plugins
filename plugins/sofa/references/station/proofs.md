# The Proofs block of each PR (station Rule 7)

This file holds the full text of station Rule 7: the block, the `process` line, the record of an autonomous decision, the written rules that need no decision row, and the change of a PR body after the PR opens.

Each PR description, from every role, ends with this block. Each line has a link or `n/a: <reason>`. A missing line, or an `n/a` with a weak reason, is a review finding.

```
## Proofs
- concept: <ADR, system-design page, knowledge page or docs/proofs/<name>> | n/a: plain work, the spec has no unknown
- process: spec <PR link> · review: <role that reviews>, see the VERDICT comments · roadmap <STORY-nn> · decisions below
- product: pending | <how the verifier ran it as a user> · tested head <40-hex> | n/a: document PR · tested head none
## Autonomous decisions
- "<sentence>" (decision log, <role>, <date>) <!-- <D-id> --> | none
```

`review` names the role that reviews, not a status. Do not write `pending`, `waiting` or other status in the `process` line, and do not edit the `process` line after the `APPROVE`. The merger reads the verdict from the `REVIEW` results and their `VERDICT:` comments (merger role file, step 1), not from the body. Only the `product` line says `pending`, until the verifier writes it. When the `process` line leaves out a role that reviews, the author adds the role before the first `APPROVE` of the pull request. After that `APPROVE`, nobody edits the line, also not the merger. A role name that is missing there after that `APPROVE` is no finding and stops no merge, because the merger reads the roles from its `TASK` and from the `VERDICT` comments.

A person check is a check of a spec criterion that only a person can do (specifier role file, "Person checks"). When the check runs after the merge, the verifier adds 1 part to the `product` line, before `tested head`. The part does not stop the merge, because it does not say that the line waits for the verifier:

```
- product: <how the verifier ran it as a user> · not verified yet: <criterion ID>[, <criterion ID>], a person checks after the merge · tested head <40-hex>
```

Before you write a line of `Autonomous decisions`, record the decision with no `--id`: `sofa-state decision log --story <story> --level ... --confidence ... --reversibility ... --visibility ... --by <your role> --summary "<1 line>" --basis <source>`. Then run `sofa-state decision line --id <the ID that it prints>`, and write the line that it prints into the block, with no change: it quotes the sentence of the store, and it holds the ID in an HTML comment that a person does not see. Write the sentence for a person: say what you decide and why, and name no decision ID in it, because `decision log` refuses one. Give `--basis` 1 time for each decision source that gives the pick: `<graph>:/<path>` (a page of the `adr`, `prd`, `system-design` or `ddd` graph), `plan:<ID>`, `spec` (the spec of your story), `code`, `reference`, or `own-detail` (a reversible detail of your own work that needs no source). The merger does not merge a PR that lists a decision with no valid basis, because `sofa-state decision check` reads the D-id in the comment of each line and compares the line with the store. `decision log` refuses a page of another graph and a D-id as a basis, because a past decision is no source for a later one. Name the graph page that holds the rule. When no page holds it, send that question to decision-judge (Rule 2). Do not choose a number yourself, because 2 sessions can choose the same number: the state store gives each id from 1 counter. The 4 values are the words of the decision tables (section 4 of `docs/adlc.md`): `--level detail|middle|direction`, `--confidence high|medium|low`, `--reversibility reversible|"hard to reverse"|irreversible`, `--visibility visible|hidden`. Another word exits 2 and writes no row.

When `decision log` prints the warning "names a risky subject", read your decision again. When it adds or changes that subject (an ADR, a tool grant or `allowed-tools`, a permission, a secret or a key, a licence) or accepts a security risk, send 1 `BLOCKED · decision` for each story of your PR that has such a row, with each such row of that story, before you open the PR. Wait for the `ANSWER`. Then print the line of the row with the D-id of the judge, and write it into the block: `sofa-state decision line --id <D-id> --judge <D-id of the judge>`. When the decision only names the subject (for example it cites an ADR as a source), print its line with `--cite-only '<reason>'` instead. The architect does not send its own ADR decisions, because the repository records an ADR with no approval step.

The D-id of the judge proves the approval of this 1 decision only, so `decision check` refuses the mark when the judge decided for another story. A PR of 2 stories needs 1 decision of the judge for each story that has a risky row.

A text for a person. When another text for a person names a decision of the log (a comment on a PR, an issue, a chat message, a report), quote the sentence word for word, say that it comes from the decision log, and show no D-id, because a person cannot open the log. Print the quote with 1 command, and paste it with no change:

- A comment on a PR or an issue of this repository: `sofa-state decision line --id <D-id> --form quote`. The ID stays in an HTML comment.
- A chat message and a public issue: `--form text`. It has no ID, because a chat shows an HTML comment as text, and each reader can open the source of a public comment.

This rule is for text that a person reads. A field that a session or a check reads keeps the D-id: a message between sessions, a store row, `--approved-by`, and the source `decision-judge:<D-id>` of a spec or a graph page.

Written rules: no decision row. Do not log a decision that only applies 1 of these rules, because the rule already gives the answer:

- A version bump follows the bump rule of the repository: its bump level, and the place where the PR records the change (for example a change file in place of a version).
- The move of a story to `ready` attaches the merged spec, and gives the spec PR as `--approved-by`.

"Only applies" means that the decision makes no choice beyond the rule. Log a decision that also makes a choice (for example a bump level above the level of the rule), and each decision on a risky subject. In `## Autonomous decisions`, name each rule that you applied on 1 line: `- none · rule: <place>: <one line>`. `<place>` is `station Rule 7`, or the file and the rule number of the repository rule. Start the line with `none`, because the merge gate reads a decision or `none` in each line of the block.

The author writes the block when it opens the PR. The `product` line says `pending` until the verifier writes it, and the merger does not merge while a line says `pending`. `product` means the proof that the verifier ran the product as a user, not the Product plugin or roadmap backend. For Plan, the `roadmap` value of the process line is the returned Plan item ID.

After the PR opens, change a line or a section of the PR body only with `<skill folder>/scripts/sofa-pr-body`. Never send a full body: a full body erases the lines that another role wrote since your read. When the `Factory` row of section 1 is `none` (a team with no App), add `--plain-gh`.

- 1 line: `sofa-pr-body line --repo <repo> --pr <n> --section <heading> --key <key> --value '<text>'`
- 1 section: `sofa-pr-body section --repo <repo> --pr <n> --heading <heading> --file <path>`
