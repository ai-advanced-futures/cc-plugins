# ADR-070: Completion is the artifact

**Superseded in part by:** ADR-072, for decisions 4 to 6: the session starts every agent, and a start ends on its stop event. This record stays as written.
**Status:** Accepted
**Date:** 2026-12-05
**Decides:** how mission-control knows that one of its own agents finished, and what replaces the `DONE:` line
**Supersedes:** the `DONE: mission-control` line that ADR-066 kept, and nothing else of ADR-066. The `## Mode Detection` block stays.
**Related:** ADR-021 (the DPO lifecycle and its stage signals), ADR-066 (the port), ADR-067 (the dispatch contract)

---

## Context

The agents of this plugin end with a line such as `DONE: planner` or `DONE: mission-control`. Some prompts tell the parent to wait for that line. The stop hook marks a mission complete when it finds `DONE: mission-control` in the transcript or in the ledger. ADR-066 kept the line as the plugin's own contract. ADR-067 already removed the wait for `DONE: <plugin>` from the plugins that mission-control dispatches.

The evidence, read on 2026-12-05 in the Claude Code documentation:

- A parent gets the result of a subagent as the result of the Agent tool. For a run in the background, the parent gets a completion notification.
- The final report of a subagent is scanned, and it can change before the parent sees it. A parent that matches an exact line can miss the line.
- A `SubagentStop` hook gets `agent_id`, `agent_type`, `agent_transcript_path`, `last_assistant_message` and `stop_hook_active`. Exit code 2, or `{"decision": "block", "reason": ...}`, keeps the subagent running. The documentation calls this the artifact gate. Claude Code stops after 8 consecutive continuations.
- A workflow script gets JSON from `agent(prompt, { schema })`. A failed run returns `null`.

In this marketplace, a plugin run is complete when its result file exists and passes the `plugin-result/1` checker (ADR-067).

The lifecycle already has an artifact for each stage: `dpo-N/stages/<stage>/stage-signal.json` (`schemas/stage-signal.schema.yaml`). The mission has one at its end: `mission-summary.md`. The lifecycle runner reads the signal. Nothing checked that the signal was there and valid when the agent stopped. When the file was missing, `dpo-lifecycle-agent` wrote a default PROCEED.

## Decision

1. **A run is complete when the Agent tool returns and its artifact passes the check.** No prompt prints a `DONE:` line, and no prompt waits for one. `DONE: mission-control` is no longer part of the contract.

2. **`lib/completion_artifact.py` is the check.** `check_completion(mission_dir, dpo_index, stage)` reads `<dpo dir>/stages/<stage>/stage-signal.json` and gives `ok`, `reason` and `artifact`. A missing file gives a reason that names the file and says how that stage writes it (for `validate`: `lib/dod_severity.py`). An invalid file gives a reason that names the field. For the stage `mission-end`, it reads `mission-summary.md` and requires a line that starts with `## Goal Achieved` or `## Mission Synthesis (Incomplete`. Every prompt that writes the summary uses one of the two. The command line is `completion_artifact.py --mission-dir D --dpo N --stage S`: exit 0 complete, 1 not complete with the reason on stdout, 2 usage. The script uses only the standard library, because the hook runs it at every stop.

3. **A human checkpoint comes from the signal file.** The result has `checkpoint: true` when the signal's `stage` is a checkpoint stage and its `decision` is PROCEED or PARTIAL. No agent prints a `CHECKPOINT` line. The word CHECKPOINT stays as a mission state value and as the name `CHECKPOINT.yaml`. Those are state, not signals.

4. **The stages that must write their own signal.** The runner reads a signal for each stage, but today only three native providers write one: `sim-agent` for `simulate`, `dpo-worker` for `execute` and `eval-agent` for `validate`. For the other stages, `dpo-lifecycle-agent` writes the PROCEED signal after the provider returns, as before. `OWN_STAGE_AGENTS` in `completion_artifact.py` holds the three pairs. A test holds each pair equal to `gate-protocol.yaml` `lifecycle_stages.<stage>.native_fallback` and to the runner's `LIFECYCLE_STAGES`.

5. **`dpo-lifecycle-agent` runs the check when a stage returns.** It runs the check when the stage is one of the three and its provider is the agent of the pair. Exit 1 or 2 ends the DPO: the agent writes a REJECT signal with the reason, and the runner returns `reject_dpo`, as ADR-067 decision 10 does for a failed plugin run. The default PROCEED signal stays for the other stages only.

6. **A `SubagentStop` hook sends a stage agent back once when its artifact is not there.** `hooks-handlers/require-completion-artifact.sh` runs `completion_artifact.py --hook`. The hook acts only when all of these are true:
   - `stop_hook_active` is false.
   - `agent_type` is one of the three agents of decision 4, as `mission-control:<agent>` or as `<agent>`.
   - The folder of the session has an active mission: a `.mission-NNN/` whose `execution-state.yaml` status is `executing_dpo`, `paused_checkpoint` or `awaiting_checkpoint_review`.
   - Exactly 1 open stage in the mission can be a run of that agent, and it is a stage of decision 4. A stage is open when it is the `current_stage` of a `dpo-lifecycle-state.json` and has no recorded signal. It is a run of the agent when the agent is the provider that the runner resolves for it: the `primary` of the stage in the DPO's capability map (`skill`, else `agent`, where `agents/<name>.md` is `mission-control:<name>`), else the native agent. `sim-agent` serves both `simulate` and `devils-advocate`. A map whose primary for the stage is another provider takes the stage away from the agent.

   When the signal of that stage is missing, older than the state file, or invalid, the hook prints the reason on stderr and exits 2. In all other cases it exits 0. The script asks for the block with exit 3, and the hook turns that into 2, because `uv` uses exit 2 for its own errors; any other code is an error that does not block (exit 1). The hook reads `agent_type` before it starts Python, so the stop of any other agent costs no Python start.

7. **The stop hook reads the summary, not the transcript.** `stop-handler.sh` marks a mission complete when `completion_artifact.py --stage mission-end` exits 0.

8. **The workflow script already uses a schema.** `workflows/dpo-stage-fanout.js` calls `agent(prompt, { schema })` and handles `null`. It does not change. A test keeps it that way.

9. **The schema version stays 3.32.0.** This changes how the lifecycle judges completion, so it is a dispatch delta. 3.32.0 (ADR-067) is not released, and no saved mission has it. The dispatch-map entry for 3.32.0 now cites this ADR too.

## Consequences

- A stage agent of decision 4 that stops without its signal gets the reason and goes on once. On its next stop `stop_hook_active` is true, and the hook lets it stop. If the signal is still missing, `dpo-lifecycle-agent` ends the DPO with the reason.
- When two open stages can be runs of the stopping agent, the hook has no way to know which one stopped. It then does nothing, and the check of decision 5 still runs.
- A signal file that an earlier pass left on disk counts only when it is newer than the state file.
- The hook has its own switch, `CC_PLUGINS_MISSION_CONTROL_REQUIRE_COMPLETION_ARTIFACT_ENABLED`. With the switch at 0, the check of decision 5 still runs.
- Tests that pinned a `DONE:` line now pin the artifact: the signal file, the summary heading, or the completion flag.

## Rejected

- **Keep the sentinel line.** The parent sees a report that can change on the way, so an exact match can fail on a run that did its work. The line also proves nothing about the files.
- **A hook on every agent of every plugin.** Other plugins have their own completion contract (ADR-067). A hook that blocks agents it does not own would hold runs it cannot judge.
- **Find the DPO in the transcript of the subagent.** The dispatch prompt is text that a model writes. The state files on disk are written by Python.
- **Teach every native provider to write its signal now.** `dpo-dispatcher`, the `deliver` provider, has only the Read tool, and `planner`, `brainstorm-agent` and `synthesizer-agent` serve roles outside the lifecycle too. That is a change to four agents and a separate decision.
- **A new version 3.33.0.** No mission was saved with 3.32.0, so a second version marks no difference that a reader can meet.
