---
description: Derives the system design from a folder of old specs. For each spec it finds the critical design facts that are true in the code of today, has an adversarial judge test each fact against the bar of this plugin, saves the facts that pass through system-design:learn, and writes a ledger that gives each spec its place. Use for "/system-design:derive", "derive the design from the specs", "move the specs into the system design", or before the removal of a specs folder.
argument-hint: "<specs folder> [work folder] [--yes]"
allowed-tools: Read, Write, Edit, Workflow, Agent, AskUserQuestion, Skill(system-design:learn), Bash(git rev-parse --show-toplevel), Bash(git ls-files *), Bash(git log *), Bash(uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/scripts/system_design.py" --root * check), Bash(uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/system_design.py --root * check)
---

# Derive the system design from a corpus of specs

Read the specs of **$ARGUMENTS**, and move the design facts that pass the bar
into the system-design graph. Most specs give no fact, because the code and its
tests hold the behavior. A fact goes into the graph only when an adversarial
judge fails to refute it.

Run each command alone. Do not join commands with `;`, `&&`, `||` or `|`,
because each joined part needs its own permission. Write or change a file only
in the work folder, with the Write or Edit tool, or with 1 `cp` for the result
of a Workflow call. Write no graph page directly: each write of the graph goes
through `system-design:learn`, because learn keeps the identities of the pages
and runs both checks.

## Context

- The git root: `git rev-parse --show-toplevel`. Read
  `<git root>/.claude/knowledge.json`: the graph folder is the `path` of its graph
  `system-design`. When the file or that graph is absent, or the folder has no
  `system.md`, stop and tell the person to run `/system-design:setup`, because the
  agents compare each fact with the graph.
- The specs folder is the first argument. The work folder is the second
  argument, or `<parent of the git root>/<name of the git root>-derive-<specs
  folder, with each / as ->`, so each specs folder has its own work folder. The
  run writes its result files there. When it holds a `batches.json`, continue that
  run as the section "A stopped run" of method.md says.
- [reference/method.md](reference/method.md) gives each stage in full: the
  tests, the prompts of the synthesis, the limits, and what to do when a stage
  fails. Read it before stage 1.

## Stages

1. Inventory. List the specs with `git ls-files -- <specs folder>`, and get the
   date of the last commit of each spec with
   `git log --format=%cs --name-only -- <specs folder>`. Order the specs newest
   first, because an old spec is more often stale: by the date at the start of the
   file name, else by the date of the last commit. Split them into batches of 6
   to 10 specs of 1 subsystem. Write the graph index and `batches.json` to the
   work folder, and run
   `uv run --quiet --directory ${CLAUDE_PLUGIN_ROOT} ${CLAUDE_PLUGIN_ROOT}/scripts/system_design.py --root "<git root>" check`
   to record the warnings before the run.
2. Plan the cost. Each batch takes 2 agents. When the arguments hold `--yes`,
   go on. Else use `AskUserQuestion` to show the count of specs, batches and
   agents, and ask the person to confirm, because a large corpus uses a large
   part of a usage limit.
3. Review. For each group of 6 batches or less, newest first, run the Workflow
   tool with `script` set to the full text of
   `${CLAUDE_SKILL_DIR}/reference/derive-workflow.js`, unchanged, and `args` as
   method.md gives them. Do not use `scriptPath`: the tool refuses a path in the
   plugin folder. Before the next call, copy the output file that the
   tool result names to `review-<n>.json` in the work folder: the result is too
   large to write again. Add the kept candidates to `settled` for the next group.
4. Synthesis. Follow method.md: cluster the kept candidates, judge the list of
   new pages, write the write items of each cluster, and judge each cluster and
   then the whole plan. Each judge is a separate agent. With 1 cluster, its judge
   is also the judge of the whole plan.
5. Write. For each cluster, invoke `system-design:learn` through Skill with the
   findings of the cluster in the hand-off form of `system-design:explore`. Then
   save each `link_only` item of the reviews through `system-design:learn` too,
   also when no candidate is kept: the synthesis does not see these items. Then
   write the first `ledger.tsv`, because stage 6 reads it. A failed save stops the run: report its cause before a retry.
6. Loss check. A second reader reads each captured and each dropped spec of the
   ledger, and a sample of each other stratum, and names each critical fact that
   no record holds. Look for each
   lost fact in the drops and cuts of each judge: a fact that a judge dropped is
   contested, else it is silent. Trace the fact by its spec, as method.md says,
   not by its words. Each lost fact, silent or contested, goes to 1 more judge,
   with the reason of the judge that dropped it before. Save each fact that this
   judge keeps through `system-design:learn`.
7. Ledger. Run the check again, and write the final `ledger.tsv` (1 line for each spec:
   file, disposition, place, note) and a README with the question, the method,
   the results and the remaining unknowns, as method.md gives them.

## Result

Report the count of specs of each disposition, the pages and rows that learn
saved, the warnings that the check gives after the run and not before it, the
rate of the loss check for each stratum, the paths of the ledger and the README,
and what still names the specs folder. A spec that the run did not read stays in
the ledger with the disposition `not-read`.
