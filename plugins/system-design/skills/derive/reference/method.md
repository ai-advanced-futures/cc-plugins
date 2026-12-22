# The method of derive

This file gives each stage of `/system-design:derive` in full. The first run of
the method read 730 specs of 1 repository. The record of that run is in the
proofs of the repository that holds this plugin. The rules below come from what
that run measured.

## The bar

The bar is in the files of this plugin. Each agent reads these files by path,
so the method holds no second copy of the criterion:

- `schema/system-design.yaml`: the description of each page type.
- `skills/explore/SKILL.md` and `skills/learn/SKILL.md`.
- The section "The bar" of the learn skill of the architecture plugin, because
  learn sends each expensive decision there. When the architecture plugin is not
  installed, leave this path out of `bar` and say so in the README, because an
  agent that cannot read a file of the bar returns empty lists. The table below
  quotes the sentences that the tests use.

## The tests

A fact goes into the graph only when it passes each test below, in this order.
The default answer is no. For most specs the right result is that nothing goes
into the graph, because the code and its tests hold the behavior.

| Test | Question | The plugin sentence that it applies |
|---|---|---|
| 0 | Does the code of today show the fact? A rule about each member of a set (each skill, each suite) is true only when each member shows it: the judge lists the members and counts them. | None. This method adds the test, because an old spec can describe a design that a later change replaced. A spec that is not built gives at most 1 open row or 1 Deferred page (explore: "Deferred or uncertain choices remain open, not accepted decisions."). |
| 1 | Does a record hold it already? | explore: "An accepted ADR settles its recorded choice." learn: "Existing pages and decision rows keep their identities; new IDs come from the script and new decision keys are unused." |
| 2 | Does it fit 1 page type exactly? | The description of each type in `schema/system-design.yaml`. |
| 3 | Must the author of a later spec, for another story, know the fact to keep a boundary, a contract, an owner or a rule intact? | The type descriptions, and architecture learn: "Record a decision when undoing it later would be expensive." |
| 4 | Will it stay true? | architecture learn: "Cheap to change your mind, no ADR." |

A decision row needs a real source: an accepted ADR, or a source that the spec
names (learn: "A row without an ADR uses the supplied source").

## A stopped run

The files of the work folder say what is done. Write each one as soon as its
stage gives it:

| File | Written by | What a new start does with it |
|---|---|---|
| `batches.json` | stage 1 | Use its batches. Make no new split, because the review files name the batches. When its `corpus` is another folder, stop and ask for another work folder. |
| `review-<n>.json` | stage 3 | Skip each batch that a file names, but for the 1 rerun of stage 3. Make `settled` again from the `kept` list of each file. |
| `plan.json` | stage 4: the judged write items of each cluster | Skip stage 4 for each cluster in it. |
| `saved.json` | stages 5 and 6: the name of each saved cluster, link-only item and late fact, 1 after each save | Skip each saved name. When a save has no name there, read the graph first, because the run can stop between the save and the file. |
| `ledger.tsv` | stages 5, 6 and 7 | Go on with stage 6. |

## When an agent gives no result

An agent can die, or return no usable result. Start it again 1 time with the same
input. When the second one gives no result too:

- Stage 3: a batch or a file stays in `not_run`, and a candidate stays in
  `unverified`. The ledger says so.
- Stage 4: write nothing of the cluster of a dead editor or judge, because no judge
  tested its text, and give the specs of its candidates `unverified`. A dead judge
  of the new pages (step 2) or of the whole plan (step 5) stops the run before
  stage 5.
- Stage 6: for a dead reader, name its specs in the README as not in the loss check.
  For a dead judge of step 4, the earlier drop stands, and the README names the fact
  as an unknown.

## Stage 1: inventory

1. List the specs of the folder. Order them newest first: by the date at the
   start of the file name, else by the date of the last commit of the file.
2. Split them into batches of 6 to 10 specs. A batch holds the specs of 1
   subsystem, so 1 extractor reads the code of 1 part of the repository.
3. Write the graph index: 1 line for each page (ID, type, title) and 1 line for
   each decision row (key, the first 20 words of binds). The agents compare each
   fact with it before they read a page.
4. Write `batches.json`:
   `{"corpus": "<specs folder>", "batches": [{"name": "<batch>", "files": ["<file name>"]}]}`.

## Stage 2: cost

Each batch takes 2 agents (1 extractor, 1 judge), and the synthesis takes about
1 agent for each 4 kept candidates. In the first run, after the fixes of its
first wave, 1 extractor used about 0.4 million weighted tokens, and 1 judge,
editor or loss reader about 0.5 to 0.6 million. Before those fixes, 1 agent used
1.5 million on average. Show the count of specs, batches and agents before the
first call. Run 4 agents at 1 time or less, because other
sessions of the same account share the usage limit.

## Stage 3: review

Run the Workflow tool with `script` set to the full text of
`derive-workflow.js`, unchanged, and these `args`:

| Key | Value |
|---|---|
| `corpus` | the specs folder, relative to the git root |
| `graph` | the `path` of the graph `system-design` in `.claude/knowledge.json` |
| `index` | the graph index of stage 1 |
| `bar` | the paths of the bar, above |
| `method` | the path of this file |
| `code` | the folders of the code |
| `records` | the `path` of the graphs `adr`, `ddd` and `prd` in `.claude/knowledge.json`, for each one that is there |
| `batches` | 6 batches or less, newest first |
| `settled` | `[{id, type, title}]` of each candidate that an earlier call kept |
| `width` | 4 |

The result has the keys `counts`, `kept`, `link_only`, `dropped`, `ledger`,
`unverified` and `not_run`. Before the next call, copy the output file that the
tool result names to `review-<n>.json` in the work folder. A batch or a file in
`not_run` runs again 1 time in the next call. A candidate in
`unverified` had no verdict, so it is not kept: its specs run again 1 time in
the next call, because the script has no step that runs only the judge.

A rerun is a new batch with the name `<batch>-r2` that holds only the files to run
again. The script makes each candidate id from the batch name, and it refuses the
name of a settled candidate. When 2 calls give an entry for 1 spec, the later entry
counts, and a candidate that the first call kept or gave `link-only` stays.

No candidate type is `QualityScenario`: its page needs a citation of the PRD and an
importance rating, and a spec has no source for them. The extractor gives such a fact
as an open-row of the area quality.

The extractor gives each spec 1 disposition: `candidate`, `in-system-design`,
`in-other-record`, `superseded`, `not-built` or `below-bar`. The judge gives each
candidate `keep`, `link-only` (a record holds the fact, and only a typed link is
missing) or `drop`, with the test that failed. A spec whose candidates the judge
does not keep gets the place of its fact when a link-only, or a drop by Test 1
or as a duplicate, names the record: `in-system-design` for a page, a row or a
kept candidate, else `in-other-record`. It gets `below-bar` when no drop names a
record.

## Stage 4: synthesis

Each judge of this stage is a separate agent that did not write what it judges.

1. Cluster the kept candidates by subsystem: 10 to 15 candidates in a cluster.
   Group the candidates that state 1 fact.
2. Judge the list of new pages as a whole. A first judge merges pages that state
   1 thing, folds a page into another page as 1 sentence, and drops a page below
   the bar. A second judge keeps a new page only when it names a dependent: a
   line of code of another owner, an ADR, or a capability that the page
   realizes. In the first run, 116 planned pages became 34.
3. Edit each cluster. An editor turns the kept candidates into write items: 1
   item for each fact. Several corrections of 1 page give 1 change of that page.
   A folded fact is 1 sentence of its page, or 1 line of a list "Parts" when the
   page gets 2 folds or more.
4. Judge each cluster. The judge tries to refute each item with the tests 0 to
   4, checks the source of each row, and cuts each detail below the bar from the
   text: a constant, a count, an exit code, an option name, a message text. A
   change of a row whose source is a person or a decision ID is out of scope,
   because the row records what its source decided on its date.
5. Judge the whole plan by concern: 1 judge for the new pages, 1 for the
   changed pages, 1 for the area rows. A judge of the whole plan sees what a
   judge of 1 cluster cannot: 2 clusters that state 1 fact, and a text that says
   again what a linked ADR says. With 1 cluster, the judge of step 4 is also the
   judge of the whole plan, because it sees each item.

## Stage 5: write

For each cluster, invoke `system-design:learn` through Skill with the findings
of the cluster in the hand-off form of explore: area, choice, reason, source,
confirmation, the affected pages or types, the known fields and relationships,
the existing ADR, and the changes of `fog`, `open_rows` or state. Learn runs
both checks. Compare the warnings after the write with the warnings before it.
A new warning is right only when the plan says why.

Then save the `link_only` items of each review file. A judge found that a record
holds the fact and that the graph has no link to it, so these items skip stage 4,
and no other step saves them. For each item, give `system-design:learn` the page or
the row, the link field and the target that its `reason` and `recorded_in` name. A
link that the graph has already needs no save. When the schema has no such field, or
the item names no page, do not guess a link: name the item in the README as not
saved.

Then write the first `ledger.tsv`, because stage 6 reads it. Each disposition of the
script gives 1 disposition of the ledger (stage 7 defines them):

| Script | Ledger |
|---|---|
| `candidate` | `captured` when this run saved a fact of the spec. Else `code-level`, with a note that starts with `dropped:` and gives the reason of the judge of the synthesis; when that reason names a record, `recorded` or `other-record` with the same start of the note. |
| `in-system-design` | `captured` when `where` names a page, a row or a candidate whose fact this run saved, else `recorded`. A page that this run changed only for another fact or a link gives `recorded`. |
| `in-other-record` | `other-record`. |
| `below-bar` | `code-level`. |
| `superseded` | `superseded`. |
| `not-built` | `not-built`. |
| `unverified` | `unverified`, after the 1 rerun. |
| `not_run` | `not-read`, after the 1 rerun. |

A spec with a saved link-only item is `captured`. When `where` names a candidate that
the synthesis dropped, the spec gets the ledger line of that candidate.

## Stage 6: loss check

The judges drop when they are not sure. So a fact can leave the plan with no
record, and the ledger can name a page that no longer holds the fact. A second
reader tests the ledger from the side of a reader who has no specs folder.

1. Split the specs into strata by the ledger of stage 5: captured, recorded,
   other-record, code-level, and dropped (its note starts with `dropped:`, so a
   judge of the synthesis dropped its candidate). A dropped spec is in no other
   stratum. Read each captured and each dropped spec. Read a sample of 10 or
   more of each other stratum.
2. The reader reads each spec in full, lists its design facts above the bar (4
   or less), and checks each in the code and in the records. A fact is lost when
   no record gives a reader the boundary, the owner, the contract or the rule.
3. Count 2 kinds of loss apart:
   - Silent: the ledger names a place, and the place does not hold the fact.
     This rate measures the result.
   - Contested: a judge dropped the fact on purpose. A reader who looks for loss
     finds these by design, so their count is not a loss rate. A contested fact
     is still a lost fact: it goes to the judge of step 4.
   The reader does not see the drops. So before a lost fact counts as silent,
   trace it by its spec: each candidate of the spec, its review verdict, each
   item that holds the candidate, and the change and drop reasons of the judges
   of those items. A search of the drops by the words of the fact misses most
   cuts, because a judge that cuts 1 line of a list names the line in its own
   words.
4. Send each lost fact to 1 more judge, with the reason of the earlier judge.
   That judge keeps the fact only when it names a factual error in that reason,
   or when the earlier judge weighed a larger page and the fact stands alone.
   Else the earlier drop stands. A reason that says that a record holds the fact
   has a factual error when a later judge removed that record. A fact that
   contradicts an accepted ADR goes to a person, as an amendment of the ADR.
   This judge applies test 0 again: for a rule about each member of a set, it
   counts the members that show the rule.
5. Save each fact that this judge keeps: write its item with the tests of stage 4,
   save it through `system-design:learn` as in stage 5, and change the ledger line
   of its spec to `captured`.

In the first run, the reader of the sample found a lost fact in 1 of 6
captured specs, and the full pass found 52 lost facts in 265 specs. Most of the
52 were contested: a review judge had rejected the fact, or a later judge had
cut its line from a page or a list. A search of the drop records by the words of
each fact found only about half of them; a trace by the spec found the rest.
The judges of step 4 kept 6 facts. 1 more judge counted the members of 2 of
them and dropped both: a rule for each skill that opens a public issue held in
6 of 9 skills, and a sentence about each plugin suite of CI held in 10 of 29.

## Stage 7: ledger

Write the final `ledger.tsv` from the ledger of stage 5 and the results of stage 6: 1
line for each spec, with these dispositions:

| Disposition | Meaning |
|---|---|
| `captured` | A page or a row that this run writes or changes holds its critical fact. |
| `recorded` | The graph held the fact before this run. |
| `other-record` | An ADR, a domain page or a PRD page holds the fact. |
| `code-level` | No fact is above the bar: the code and its tests hold the behavior. |
| `superseded` | A newer spec or a newer decision replaced the content. |
| `not-built` | The story is not built: the spec stays an input of that work. |
| `unverified` | A fact of the spec has no verdict, because an agent gave no result 2 times. |
| `not-read` | The run did not read the spec. |

For a spec that a loss reader read, the note lists its facts and the record that
holds each. For another spec, the note is the text of the review at review time:
say so in the README, because such a note can name a page that the run added
later.

The README gives the question, the method, the results (the count of each
disposition, the checks, the loss rates for each stratum), the remaining
unknowns, and what still names the specs folder.
