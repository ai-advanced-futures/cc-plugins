---
name: mission-control:validate
description: DPO state reconciliation — detects GHOST/ORPHAN DPOs and reconciles execution-state.yaml
agent: validate-agent
allowed-tools: Read(*), Write(*), AskUserQuestion(*), Task(*), Bash(find *), Bash(uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/lib/plan_revalidation.py" *)
---

## Validate Mission State

You have been invoked via `/mission-control:validate`. Your job is to reconcile DPO completion state.

## Steps

1. **Scan for active missions**: List the `.mission-[0-9][0-9][0-9]/` folders in the CWD with `find . -maxdepth 1 -type d -name '.mission-[0-9][0-9][0-9]'` through Bash. Select the most recent non-completed mission (check `execution-state.yaml` `status` field — skip `completed` or `aborted`).

2. **If no active mission found**: Output:
   > No active mission found. Nothing to validate.
   Stop.

3. **If active mission found**: Read `execution-state.yaml`. Identify `plan_path` from `.mission-control/pre-flight.yaml` or by listing `.mission-control/plans/*-plan.yaml` with `find '.mission-control/plans' -name '*-plan.yaml'` through Bash and taking the most recent file.

4. **Dispatch `validate-agent`.** Each start of a `mission-control:` agent here needs a dispatch line as the first line of its prompt, or the start hook refuses it. Get it with `uv run --quiet --directory "${CLAUDE_PLUGIN_ROOT}" "${CLAUDE_PLUGIN_ROOT}/lib/plan_revalidation.py" line --mission-dir <mission_dir> --stage reconcile --agent <subagent_type>`, and put the `line` it prints first. Then give:
   ```json
   {
     "mission_dir": "<absolute path to .mission-NNN/>",
     "plan_path": "<absolute path to plan YAML>",
     "mission_goal": "<mission goal from execution-state.yaml>",
     "automated": <true if running in automated/YOLO mode, else false>,
     "invocation_source": "standalone"
   }
   ```

5. **Answer its requests.** validate-agent cannot ask the person or start an agent. When it stops and `{mission_dir}/stages/validate/request.json` exists, read the request and move it to `request-<n>.json` in the same folder.
   - `"kind": "question"`: ask the person its `question` with AskUserQuestion, with its `options`.
   - `"kind": "start"`: start its `route` with the Agent tool, and give it the `input_path`. When that file names a `model`, start the agent on that model. Wait for the agent to end.

   Append `{"request": <n>, "kind": ..., "answer": ...}` to the `responses` list of `responses.json` in the same folder (for a start, the answer is `returned`). Then start validate-agent again with the same input, and a new line of `line --stage reconcile`. Do this until it stops with no request.
