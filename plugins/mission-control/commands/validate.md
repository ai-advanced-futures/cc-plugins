---
name: mission-control:validate
description: DPO state reconciliation — detects GHOST/ORPHAN DPOs and reconciles execution-state.yaml
agent: validate-agent
allowed-tools: Read(*), Write(*), AskUserQuestion(*), Task(*), Bash(find *)
---

## Validate Mission State

You have been invoked via `/mission-control:validate`. Your job is to reconcile DPO completion state.

## Steps

1. **Scan for active missions**: List the `.mission-[0-9][0-9][0-9]/` folders in the CWD with `find . -maxdepth 1 -type d -name '.mission-[0-9][0-9][0-9]'` through Bash. Select the most recent non-completed mission (check `execution-state.yaml` `status` field — skip `completed` or `aborted`).

2. **If no active mission found**: Output:
   > No active mission found. Nothing to validate.
   Stop.

3. **If active mission found**: Read `execution-state.yaml`. Identify `plan_path` from `.mission-control/pre-flight.yaml` or by listing `.mission-control/plans/*-plan.yaml` with `find '.mission-control/plans' -name '*-plan.yaml'` through Bash and taking the most recent file.

4. **Dispatch `validate-agent`** with:
   ```json
   {
     "mission_dir": "<absolute path to .mission-NNN/>",
     "plan_path": "<absolute path to plan YAML>",
     "mission_goal": "<mission goal from execution-state.yaml>",
     "automated": <true if running in automated/YOLO mode, else false>,
     "invocation_source": "standalone"
   }
   ```
