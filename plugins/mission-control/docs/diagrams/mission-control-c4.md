# Mission Control — C4 Architecture Diagrams

## C4 Level 1: System Context

```mermaid
C4Context
    title Mission Control — System Context

    Person(user, "Mission User", "Developer, founder, or product lead using Claude Code")

    System(mc, "Mission Control Plugin", "Goal decomposition, multi-phase orchestration, quality-gated execution with DPO framework and Navy SEALs methodology")

    System_Ext(cc, "Claude Code Native", "Tactical execution: Task dispatch, Skill invocation, agent teams, tool routing")
    System_Ext(plugins, "Installed Plugins", "Domain specialists: architect, competitive-intelligence, gtm, value-ip, firework, thinktank, pricing, etc.")
    System_Ext(fs, "Local Filesystem", "State persistence: .mission-NNN/, execution-state.yaml, MISSION-LEDGER.md, quality gate JSONs")

    Rel(user, mc, "Runs /mission-control commands")
    Rel(mc, cc, "The session starts every agent with the Agent tool; dpo-worker runs skills with the Skill tool")
    Rel(mc, plugins, "Assigns and dispatches domain plugins to DPOs")
    Rel(mc, fs, "Reads/writes mission state, plans, and quality gate outputs")
```

## C4 Level 2: Container

The session is the only actor that starts an agent (ADR-072). Every stage agent runs on layer 1 and starts nothing. An agent that needs a question or a start writes `request.json` and stops; `dpo_step.py` turns it into an answer for the session.

```mermaid
C4Container
    title Mission Control — Container Diagram (session dispatch, ADR-072 and ADR-073)

    Person(user, "Mission User", "Developer, founder, or product lead")

    Container_Boundary(mc, "Mission Control Plugin") {
        Container(session, "The session (layer 0)", "Claude Code top-level session", "Follows commands/execute.md and agents/orchestrator.md Phase A and Phase B. Runs the scripts, starts every agent they list, and asks every question.")
        Container(preflight, "pre-flight", "Agent / opus, with a command and a skill", "Mission entry gate: WHY statement and SMART completion criterion, an optional deadline; routes to discover")
        Container(discoverer, "discoverer", "Agent / sonnet (layer 1)", "Goal framing; scans installed plugins; writes the DPO plan")
        Container(discovery_scanner, "discovery-scanner", "Agent / sonnet (layer 1)", "Registry recall and rerank; returns a short plugin:agent list. Started by the session on the discoverer's request.json")
        Container(planner, "planner", "Agent / sonnet (layer 1)", "Expands DPOs to steps and checks; asks nothing and records its assumptions")
        Container(plan_auditor, "plan-auditor", "Agent / sonnet (layer 1)", "Advisory plan audit; never blocks execution")
        Container(next_wave, "next_wave.py", "Python script", "next: the wave that runs now, and the DPOs that are running, owed a step, or waiting for revalidation")
        Container(step, "dpo_step.py", "Python script", "begin, step, status: the loop of one DPO. Records what came back, runs the checks and the outputs gate, and answers start, ask, wait, revalidate or done")
        Container(revalidation, "plan_revalidation.py", "Python script", "prepare, record, apply-gap-fill, the replan steps, end-mission: the check after each wave, its caps and its guard (ADR-073)")
        Container(brainstorm, "brainstorm-agent", "Agent (layer 1)", "Brainstorm gate for high-risk or under-specified DPOs")
        Container(dod, "dod-generator", "Agent / haiku (layer 1)", "Writes definition_of_done.json")
        Container(sim, "sim-agent", "Agent / sonnet (layer 1)", "Reasoning simulation; writes failure_analysis.json")
        Container(dispatcher, "dpo-dispatcher", "Agent (layer 1)", "An old passthrough that forwards a start payload; kept in the graph, it starts nothing itself")
        Container(worker, "dpo-worker", "Agent (layer 1)", "Runs the skill routes of a DPO with the Skill tool, or does a planned native DPO; writes worker-result.json")
        Container(shadow, "shadow-agent", "Agent / sonnet (layer 1)", "Layer 3 quality gate: shadow execution in an isolated worktree; writes test_results.json")
        Container(devils, "devils-advocate-agent", "Agent / sonnet (layer 1)", "DPO stage agent: adversarial critique with a structured remediation output (ADR-027)")
        Container(synth_discipline, "synthesis-discipline-stage-agent", "Agent / sonnet (layer 1)", "Synthesis-discipline stage; asks the session, through request.json, to start the grounded-synthesis audit")
        Container(validate, "validate-agent", "Agent / haiku (layer 1)", "Disk-based DPO state reconciliation: classifies each DPO as CONSISTENT, GHOST, ORPHAN or PENDING; asks the session, through request.json, for a decision-agent start per ORPHAN DPO in automated mode")
        Container(recover, "recover-agent", "Agent / haiku", "Re-reads mission state and re-grounds the session; started by /mission-control:recover")
        Container(cleanup, "cleanup-agent", "Agent / haiku", "Repo health scanner and archiver (ADR-008); archives to .mission-archive/ with the person's confirmation")
        Container(pricing, "agentic-pricing-engagement-agent", "Agent / sonnet", "Drives the five-phase agentic-pricing engagement mission template")
        Container(eval, "eval-agent", "Agent / sonnet (layer 1)", "Definition-of-done evaluation; writes dod_eval.json")
        Container(decision, "decision-agent", "Agent / haiku (layer 1)", "Answers a checkpoint question in automated mode")
        Container(synthesizer, "synthesizer-agent", "Agent (layer 1)", "Runs once after all DPOs; writes mission-summary.md")
        Container(brain, "brain-contribution-agent", "Agent (layer 1)", "Runs once after synthesizer-agent; queues the outputs as proposals in brain-proposals.json")
        Container(adapter, "mission-adapter", "Agent / sonnet or opus (layer 1)", "The one judge after each wave: checks the rest of the plan against the WHY, the WHAT and the WHEN; writes one revalidation record")
        Container(lib, "Python lib/", "Python", "lifecycle_runner.py (stage list, checkpoints, the I-17 outputs gate), route_kind.py (the kind of each route, the layer check), dpo_descriptor.py (descriptor.yaml, add-outputs), state_file_writer.py (locked writes), i17_write_tracker.py")
        Container(state, "State Files", "YAML / JSON / Markdown", "execution-state.yaml, .mission-NNN/dpo-N/ (descriptor.yaml, starts.json, stages/<stage>/request.json and worker-result.json), revalidation/, MISSION-LEDGER.md")
        Container(events, "subagent-events.jsonl", "JSON lines, per DPO", "A start event (PostToolUse) and a stop event (SubagentStop) for each agent start, joined by start_id")
        Container(skills, "Skills", "SKILL.md files", "dpo-framework, pre-flight, discover, plan, execute, resume, validate and the other skills of the plugin")
        Container(hooks, "Hook System", "Bash + Python", "PostToolUse and SubagentStop write the start and stop events; session-only-dispatch refuses an agent start from inside a mission-control agent; enforce-lifecycle-state.sh guards DPO folder writes; i17-write-tracker.sh logs writes in execute")
    }

    System_Ext(plugins, "Named agents of other plugins", "A route of kind agent, started by the session on layer 1; their own subagents run on layers 2 and 3")

    Rel(user, preflight, "Starts a mission")
    Rel(preflight, session, "Routes to discover")
    Rel(session, discoverer, "Starts")
    Rel(session, discovery_scanner, "Starts on the discoverer's request")
    Rel(session, planner, "Starts on plan approval")
    Rel(session, plan_auditor, "Starts once in yolo mode")
    Rel(session, next_wave, "Phase B: runs next")
    Rel(session, step, "Runs step for each DPO, and starts what it lists")
    Rel(session, brainstorm, "Starts")
    Rel(session, dod, "Starts")
    Rel(session, sim, "Starts")
    Rel(session, dispatcher, "Starts")
    Rel(session, worker, "Starts for skill routes and native DPOs")
    Rel(session, plugins, "Starts each route of kind agent")
    Rel(session, eval, "Starts")
    Rel(session, decision, "Starts in automated mode for an open checkpoint")
    Rel(session, synthesizer, "Starts after the last DPO")
    Rel(session, brain, "Starts")
    Rel(session, revalidation, "After each wave: prepare, then record")
    Rel(session, adapter, "Starts the judge between prepare and record")
    Rel(step, lib, "Calls lifecycle_runner.py for each next action and for the outputs gate")
    Rel(step, events, "Reads the start and stop events")
    Rel(step, state, "Reads and writes the DPO files")
    Rel(revalidation, state, "Writes revalidation/ and the plan changes")
    Rel(hooks, events, "Appends start and stop events")
    Rel(user, session, "Answers questions; approves a new plan or an abort")
    Rel(session, shadow, "Starts")
    Rel(session, devils, "Starts")
    Rel(session, synth_discipline, "Starts when the mission turns the stage on")
    Rel(session, validate, "Starts")
    Rel(user, recover, "Runs /mission-control:recover")
    Rel(user, cleanup, "Runs /mission-control:cleanup")
    Rel(user, validate, "Runs /mission-control:validate")
    Rel(user, skills, "Runs the commands and skills")
```
