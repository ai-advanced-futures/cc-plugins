---
description: Run all 7 phases for one target, one helper for each phase, and ask the questions that the helpers need.
argument-hint: "[company name] [--data-dir <folder>]"
allowed-tools: Bash(python3 ${CLAUDE_PLUGIN_ROOT}/scripts/pipeline_state.py *), Edit(/.corporate-development/**), Read(/${CLAUDE_PLUGIN_ROOT}/docs/pipeline-inputs.md), Read(/${CLAUDE_PLUGIN_ROOT}/docs/phase-handoff.md), Skill(corporate-development:readiness-assessor), Skill(corporate-development:deal-sourcer), Skill(corporate-development:target-assessor), Skill(corporate-development:operational-auditor), Skill(corporate-development:financial-dd-analyst), Skill(corporate-development:integration-planner), Skill(corporate-development:deal-advisor)
---
# /corporate-development:pipeline

In the main conversation, use `AskUserQuestion` for each user question or confirmation, including the company name and initial intake. Phase helpers ask no human questions.

Run the complete M&A pipeline (Phase 0 to Phase 6) for one target. This command, in the main conversation, starts the phase helpers. Each phase runs in its own helper with a fresh context window. Only small handoff files (about 1 KB each) pass between the phases.

## When to use

- You want the full M&A pipeline without the phase-by-phase commands.
- The input data is ready in a folder (the `--data-dir` option).
- The context window must stay small.

## Method

1. Read `${CLAUDE_PLUGIN_ROOT}/docs/pipeline-inputs.md`. It lists the input fields of each phase and the rule for the slug. Read `${CLAUDE_PLUGIN_ROOT}/docs/phase-handoff.md`. It gives the shape of a handoff file.
2. Get the company name from the argument. If there is none, ask for it.
3. Make the slug with the rule in `pipeline-inputs.md`, and check it with the check there, before step 4. If the rule gives an empty slug, say `the company name gives no slug: write it with the letters a-z or the digits 0-9` and ask for the name again.
4. Get the inputs:
   - With `--data-dir <folder>`: ask nothing. The inputs file is `<folder>/pipeline_inputs.json`.
   - Without it: ask the intake questions, 1 phase at a time and not more than 4 questions in 1 call. Write the answers to `.corporate-development/targets/<slug>/pipeline_inputs.json`.
5. Run the phases (see "Run the phases").
6. When a phase helper returns `QUESTIONS: <path>`, read only `.corporate-development/targets/<slug>/handoffs/phase_<N>_questions.md`, with the `<slug>` of this run and the number N (0 to 6) of the phase that you dispatched, and only when `<path>` is that path or that path with the path of the current folder in front of it. Else stop, and show the 2 paths to the person. If a phase helper returned a line that starts with `QUESTIONS:`, read the questions file of that phase. When Phase 3 or Phase 4 asked, also read the questions file of the other of these 2 phases, if it exists and that phase has no handoff file (`handoffs/phase_N_questions.md` is answered when `handoffs/phase_N_handoff.json` exists). Read no other questions file: the questions file of another phase is old, because that phase ran on its answers or did not run in this round. Ask the questions with `AskUserQuestion`. If `AskUserQuestion` is refused or is not available (for example in a `claude -p` run), do not ask in the chat, because no person answers there in such a run: run `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/pipeline_state.py summary .corporate-development/targets/<slug> --questions <the path of its questions file>`, show its output in a `json` block with no change, and end the turn. The run continues only when the command runs again: the person writes each answer into the object `phase_N` of the inputs file, and runs the command again. If the person answers in a later turn of this session with no new run of the command, run no phase and no script in that turn: tell the person to write the answers into the inputs file and to run the command again. Write each answer into the object `phase_N` of the inputs file (`pipeline_inputs.json`): the number N in `phase_N_questions.md` names it. That phase wrote no handoff, so it runs again on the answers. Go back to step 5. Step 1 of "Run the phases" runs `dispatch` again for the new round, so the command skips each phase that has a handoff file. Repeat until no phase asks. If the same questions file comes back 2 times with no change, stop and show it to the person.
7. Run `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/pipeline_state.py summary .corporate-development/targets/<slug>`. Show its output in a `json` block with no change, and below it the gates of the phases, the final gate, and the paths of the artifacts.

The permissions of this command end with its turn. When the person writes in a later turn (an answer, a new input, or a request to run a phase again), start no helper, run no command and change no file in that turn. Tell the person which values to change in the inputs file, which files `handoffs/phase_<N>_handoff.json` to delete so that these phases run again, and to type `/corporate-development:pipeline <company name>` again, with the same options.

Read a questions file of the target only in step 6, and only an open one. Before the first run of the phases, read no questions file.

To run all phases again, delete the folder `.corporate-development/targets/<slug>/handoffs/` and run the command.

Run each command of `pipeline_state.py` as its own Bash call, exactly as this page writes it. Add no other command, no `;`, no `echo` and no pipe, because Claude Code refuses such a call.

## Run the phases

| Phase | Helper | Command file | Name of the phase |
|---|---|---|---|
| 0 | `corporate-development:readiness-assessor` | `${CLAUDE_PLUGIN_ROOT}/commands/readiness.md` | Phase 0: Acquisition Readiness |
| 1 | `corporate-development:deal-sourcer` | `${CLAUDE_PLUGIN_ROOT}/commands/discover.md` | Phase 1: Deal Sourcing |
| 2 | `corporate-development:target-assessor` | `${CLAUDE_PLUGIN_ROOT}/commands/assess.md` | Phase 2: Target Assessment |
| 3 | `corporate-development:operational-auditor` | `${CLAUDE_PLUGIN_ROOT}/commands/audit.md` | Phase 3: Operational Due Diligence |
| 4 | `corporate-development:financial-dd-analyst` | `${CLAUDE_PLUGIN_ROOT}/commands/analyze.md` | Phase 4: Financial Due Diligence |
| 5 | `corporate-development:integration-planner` | `${CLAUDE_PLUGIN_ROOT}/commands/plan.md` | Phase 5: Integration Planning |
| 6 | `corporate-development:deal-advisor` | `${CLAUDE_PLUGIN_ROOT}/commands/recommend.md` | Phase 6: Deal Decision |

Start each helper with the `Skill` tool, with its full name `corporate-development:<helper>` and the phase prompt as `args`, 1 at a time, in the order Phase 0 to Phase 6. Wait for the reply of each helper before you start the next one. A helper is a forked skill of this plugin (`context: fork`, `background: false`), so its reply comes back in the same turn. Start a helper in no other way, because Claude Code can put another kind of start in the background, and the next step of this command is then refused.

1. Before the first phase, run `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/pipeline_state.py dispatch .corporate-development/targets/<slug>`. Dispatch each phase of `dispatch`, in its order, and only these phases. Read the handoff file of each phase of `done` with the Read tool, and dispatch none of them. A phase of `dispatch` that you did not start has no result: do not write a gate for it, because a gate with no result misleads the person. This is how a run continues after the person answered questions.
2. After each dispatch, read the handoff file of the phase with the Read tool. Run no command to read it. Add its content to the handoff chain.
3. Stop at the first NO_GO gate. A CONDITIONAL gate does not stop the pipeline: write down the conditions and continue.
4. After Phase 6, or after a stop, go to step 6 of the Method if a phase asked, else to step 7.

### Phase prompt

Each phase helper gets a prompt with these parts. Put each part in the prompt in full.

```
You run {phase name} of the corporate-development M&A pipeline for {company_name}.
Slug: {slug}
Project root: {the absolute path of the current folder}. Write each path of this prompt under the project root. Use absolute paths.
Read the command file of the table and apply its method. Do not ask the person any question.
Phase inputs: {the object of this phase from pipeline_inputs.json}
Prior handoffs: {the next_phase_inputs that this phase needs, from the handoff chain}
If a required input is missing, write handoffs/phase_{N}_questions.md under .corporate-development/targets/{slug}/ and write no handoff. Return a line that starts with QUESTIONS: and gives the path.
Else write the artifacts to the artifact folder that the page of the helper names, and write the PhaseHandoff JSON to .corporate-development/targets/{slug}/handoffs/phase_{N}_handoff.json.
Read no `phase_<n>_questions.md` file of another phase.
Return only the gate and the path of the handoff file.
```

For Phase 0, `{company_name}` is the buyer (`company_name` in the object `phase_0`). Add the line `assessment_date: {the date of today, YYYY-MM-DD}` to the prompt of Phase 0, because the helper has no tool that gives the date. For the other phases, `{company_name}` is the target.

The `next_phase_inputs` of the handoff chain are in `${CLAUDE_PLUGIN_ROOT}/docs/phase-handoff.md`.

### Phase 3 and Phase 4

Start Phase 3, wait for its reply, and then start Phase 4. Start Phase 4 also when Phase 3 returned NO_GO, because Phase 4 does not use the result of Phase 3, and the person gets both results. Then read both handoff files.

If one of the 2 phases returned NO_GO, stop and name that phase. If both returned GO or CONDITIONAL, go on to Phase 5. If one returned `QUESTIONS:`, start no later phase.

### Phase 5

Merge the `next_phase_inputs` of Phase 3 and Phase 4 into one object. Give only this object, and not the handoff chain, to the Phase 5 helper, as `Phase inputs`, with `Prior handoffs: none`:

```json
{
  "company_name": "<target>",
  "target_company": "<acquirer>",
  "operational_health_score": <Phase 3 operational_health>,
  "operational_gate": "<Phase 3 operational_gate>",
  "operational_critical_count": <Phase 3 operational_critical_count>,
  "operational_warning_count": <Phase 3 operational_warning_count>,
  "financial_health_score": <Phase 4 financial_health>,
  "financial_gate": "<Phase 4 financial_gate>",
  "financial_critical_count": <Phase 4 financial_critical_count>
}
```

### Phase 6

Give the Phase 6 helper the full handoff chain as a JSON array. Give it paths only, because the Phase 6 helper opens an artifact file itself when it needs one.

### Missing handoff

If a phase helper fails and returns no `QUESTIONS:` line and no handoff file exists:

- Give the phase no gate.
- Write `"phase_{N}_handoff": "MISSING - helper did not write the handoff file"` in the handoff chain.
- Continue. The summary of `pipeline_state.py summary` names the phase in `missing_phases`, and not in `phase_gates`.

### Rules

- Read `artifact_paths` from the handoffs. Open an artifact file only when the person asks.
- Pass `next_phase_inputs` from a handoff to the next phase. Pass the full chain only to Phase 6.
- Start one helper for each phase, because a fresh context window keeps each phase small.
- Continue after a CONDITIONAL gate, because only a NO_GO gate stops the pipeline.

## The phases

| Phase | Name | Gate rule |
|---|---|---|
| 0 | Acquisition Readiness | NO_GO stops the pipeline |
| 1 | Deal Sourcing | collects information, GO when the inputs are valid |
| 2 | Target Assessment | NO_GO stops the pipeline |
| 3 | Operational Due Diligence | Phase 4 runs also after its NO_GO |
| 4 | Financial Due Diligence | NO_GO stops the pipeline |
| 5 | Integration Planning | uses the results of Phase 3 and Phase 4 |
| 6 | Deal Decision | final gate |

| Gate | Action |
|---|---|
| `GO` | Go on to the next phase. |
| `CONDITIONAL` | Go on, and write down the conditions. |
| `NO_GO` | Stop. The field `stopped_at` names the phase. |

## Outputs

The script `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/pipeline_state.py summary` builds this summary (the `PipelineResult.to_summary()` form) only from the handoff files. Do not write the summary JSON yourself, because only the script reads each handoff file the same way in each run. If the script exits 2, show its stderr line and stop. `final_gate` is the gate of Phase 6, NO_GO when the pipeline stopped at a NO_GO gate, else `null`. `missing_phases` lists each phase of the run that has no handoff file and no questions file.

```json
{
  "final_gate": "CONDITIONAL",
  "stopped_at": null,
  "questions_path": null,
  "phases_completed": 7,
  "phase_gates": {
    "Phase 0: Acquisition Readiness": "GO",
    "Phase 3: Operational Due Diligence": "CONDITIONAL"
  },
  "phase_scores": {
    "Phase 0: Acquisition Readiness": 82.0,
    "Phase 3: Operational Due Diligence": 67.0
  },
  "artifact_paths": {
    "phase0_readiness_assessment": ".corporate-development/targets/acme/phase_0_readiness/readiness_assessment.json"
  },
  "missing_phases": []
}
```

Each phase writes its files to `.corporate-development/targets/<slug>/phase_<N>_<name>/`. Each phase writes a handoff file to `.corporate-development/targets/<slug>/handoffs/phase_<N>_handoff.json`. A phase that needs an answer writes `handoffs/phase_<N>_questions.md`.

## Next steps

1. `final_gate` is GO: go on to the term sheet and the closing.
2. `final_gate` is CONDITIONAL: read the phase artifacts for the conditions to meet.
3. `stopped_at` is set: fix the cause of the NO_GO, delete the handoff file of that phase, and run the command again.

## Related commands

- `/corporate-development:readiness` runs Phase 0 alone.
- `/corporate-development:audit` runs Phase 3 alone.
- `/corporate-development:analyze` runs Phase 4 alone.
- `/corporate-development:recommend` runs Phase 6 alone.

## Helpers

The command starts the 7 phase helpers: `readiness-assessor`, `deal-sourcer`, `target-assessor`, `operational-auditor`, `financial-dd-analyst`, `integration-planner` and `deal-advisor`, each with the prefix `corporate-development:`. No helper of the plugin starts a helper.

## Optional plugins

A phase helper can use these plugins when Claude Code has them. The pipeline does not need any of them.

- `tech-contracts` and `team-assessment`: Phase 3
- `tech-budget`: Phase 3 and Phase 5
- `competitive-intelligence`: Phase 2
- `product-finance`: Phase 4
- `value-ip`: Phase 6
