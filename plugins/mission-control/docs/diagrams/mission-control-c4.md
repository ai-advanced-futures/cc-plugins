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
    Rel(mc, cc, "Delegates DPO execution via Task/Skill")
    Rel(mc, plugins, "Assigns and dispatches domain plugins to DPOs")
    Rel(mc, fs, "Reads/writes mission state, plans, and quality gate outputs")
```

## C4 Level 2: Container

```mermaid
C4Container
    title Mission Control — Container Diagram

    Person(user, "Mission User", "Developer, founder, or product lead")

    Container_Boundary(mc, "Mission Control Plugin") {
        Container(preflight, "pre-flight", "Command (agent: None / skill)", "Mission entry gate — active mission scan, WHY statement + SMART completion criterion hard block (max 2 coaching rounds), routes to discover")
        Container(discoverer, "discoverer", "Agent / sonnet", "Phase 0.5 goal framing classifier (logs in automated mode, blocks in interactive); scans installed plugins, probes goal clarity, generates DPO plan, requests approval")
        Container(discovery_scanner, "discovery-scanner", "Agent / sonnet (isolated)", "Runs lib/scan_cli.py registry recall + semantic rerank in an isolated subagent; returns a compact plugin:agent shortlist so the discoverer never accumulates full registry context")
        Container(planner, "planner", "Agent / sonnet", "Expands DPOs to 3–8 steps, defines verification criteria, writes plan YAML + Markdown")
        Container(orchestrator, "orchestrator", "Agent / sonnet (thin)", "Manages execution loop, reads only snapshots + completion flags, never accumulates DPO content; v3.14.0 adds per-DPO mode-review checkpoint (Phase A: explain-mode + AskUserQuestion/decision-agent + record-user-override + record-dispatch-plan-hash + init-state) before wave dispatch (ADR-030)")
        Container(wave_orch, "wave-orchestrator", "Agent / sonnet", "Manages parallel DPO waves (wave_size >= 2); prevents parent context accumulation; dispatches dpo-lifecycle-agent per DPO (ADR-021, universal per ADR-023)")
        Container(lifecycle, "dpo-lifecycle-agent", "Agent / sonnet", "Drives single DPO through universal 10-stage lifecycle (ADR-021): brainstorm→design→spec→plan→simulate→execute→validate→devils-advocate→deliver→feedback; synthesis-discipline is added after execute when the mission sets auto_synthesis_discipline. Calls lifecycle_runner.py for every next-action decision. Dispatched by wave-orchestrator instead of dpo-dispatcher.")
        Container(synthesizer, "dod-generator", "Agent / haiku", "Generates definition_of_done.json (3–5 testable criteria) when DPO risk ≥ 0.3")
        Container(sim, "sim-agent", "Agent / sonnet", "Layer 2 quality gate: reasoning simulation — writes failure_analysis.json")
        Container(shadow, "shadow-agent", "Agent / sonnet", "Layer 3 quality gate: shadow execution in isolated worktree — writes test_results.json")
        Container(eval, "eval-agent", "Agent / sonnet", "Layer 5b quality gate: definition-of-done evaluation — writes dod_eval.json")
        Container(drift, "drift-detector", "Agent / haiku (background)", "Coherence check after each DPO≥2 — writes coherence-check.json; signals replan or escalate")
        Container(plan_auditor, "plan-auditor", "Agent / sonnet (YOLO-only)", "Advisory quality auditor — reviews enriched plan for gate coverage, rigor consistency, and block_mission guard violations; escalates mission_rigor per DPO; never blocks execution")
        Container(recover, "recover-agent", "Agent / haiku", "Re-reads mission state, emits SITREP (goal, DPO, progress, drift confidence); invoked by /recover command or Tier 3 HIGH-drift injection")
        Container(decision, "decision-agent", "Agent / haiku", "YOLO mode resolver — answers AskUserQuestion calls autonomously from dispatch context data; no user interaction required")
        Container(cleanup, "cleanup-agent", "Agent / haiku", "Repo health scanner and archiver — detects ADR-008 invariant violations (10 conditions), presents health report, archives to .mission-archive/ with user confirmation")
        Container(validate, "validate-agent", "Agent / haiku", "Disk-based DPO state reconciliation — classifies each DPO as CONSISTENT/GHOST/ORPHAN/PENDING; flips GHOST to incomplete (evidence-absent rule); dispatches decision-agent Resolver 3 for ORPHAN in YOLO mode; updates execution-state.yaml")

        Container(lib, "Python lib/", "stdlib + dataclasses", "Deterministic operations: confidence_scorer.py, wave_manager.py, drift_detector_dispatcher.py, yolo_config.py, plugin_manifest_reader.py (NO production caller -- documented shape only, ADR-064), quality_gate_output_writer.py, synthesizer_dispatcher.py, mission_gate_validator.py (WHY/SMART validation + goal framing classifier), pre_flight.py (complexity estimation, choice rendering, pre-flight.yaml schema), capability_resolver.py (four-tier gate resolution, lazy DPO enrichment, always exits 0), get_dpo_gates.py (~400-token per-DPO slice reader), hook_mission_grounding.py (drift confidence scoring: HIGH/MEDIUM/LOW/NONE; session anchor mismatch; stale heartbeat detection), hook_dpo_gate.py (DPO transition detection, eval gate validation, radio check message builder), lifecycle_runner.py (DPO lifecycle control plane: 11-entry stage list; a DPO walks 10 of them (11 when the mission sets auto_synthesis_discipline) and skips those its lifecycle_mode lists in stages.skip, LOOP_BACK caps, checkpoint gates — Python controls all sequencing decisions, ADR-021), lifecycle_checkpoint_guard.py (PreToolUse hook enforcer: blocks Task dispatch if checkpoint unanswered, ADR-021), state_file_writer.py (v3.14.0: locked_state_write + locked_append using fcntl.flock for wave-safe concurrency on execution-state.yaml and subagent-events.jsonl, ADR-030), capability_map_loader.py (v3.14.0: reads capability-map.yaml production format, ADR-030), extract_write_targets.py (v3.14.0: Bash write-target parser scoped to shell redirects, ADR-030), lifecycle_router.py (v3.14.0: CLI subcommands explain-mode + record-user-override (ratchet-safe) + record-dispatch-plan-hash, ADR-030)")
        Container(state, "State Files", "YAML / Markdown / JSON", "execution-state.yaml (+ quality_log per gate action), MISSION-LEDGER.md, mission-snapshot.json, .mission-NNN/ per-DPO artifacts, gate-protocol.yaml (capability requirements per DPO type + modifier), plan-audit.yaml (rigor escalations + capability gaps), .heartbeat (liveness signal — written by write-heartbeat.sh before each Task), .session-started (written by session-start.sh at open), .session-grounded (written after resume banner — compaction sentinel)")
        Container(hooks, "Hook System (Three-Tier)", "Bash + Python", "Tier 1 PostToolUse:Write — write-checkpoint.sh (radio check on state writes) + enforce-lifecycle-state.sh (v3.13 legacy completion-flag quarantine); Tier 2 PreToolUse:Task — write-heartbeat.sh (heartbeat + Fix 3e: block dpo-lifecycle-agent without recorded lifecycle_mode + Fix 3d: audit start events to subagent-events.jsonl); Tier 3 UserPromptSubmit — mission-detect.sh (drift injection); v3.14.0 Layer A PreToolUse:Write|Edit|MultiEdit|Bash — enforce-lifecycle-state.sh (wide-scope block on .mission-NNN/dpo-N/* writes without signed state, dual-mode with v3.13 PostToolUse preserved by schema_version gate, ADR-030)")
        Container(skills, "Skills", "SKILL.md files", "dpo-framework, pre-flight, discover, plan, execute, resume, validate — web-compatible skill files")
    }

    Rel(user, preflight, "Starts mission")
    Rel(preflight, discoverer, "Routes after approach selection")
    Rel(discoverer, discovery_scanner, "Dispatches isolated plugin scan (Task)")
    Rel(discoverer, planner, "On DPO plan approval")
    Rel(planner, orchestrator, "On plan approval")
    Rel(orchestrator, wave_orch, "Spawns for ≥4 DPO missions")
    Rel(orchestrator, synthesizer, "Dispatches when risk ≥ 0.3")
    Rel(orchestrator, sim, "Dispatches Layer 2 gate")
    Rel(orchestrator, shadow, "Dispatches Layer 3 gate")
    Rel(orchestrator, eval, "Dispatches Layer 5b gate")
    Rel(orchestrator, drift, "Dispatches background after DPO≥2")
    Rel(orchestrator, plan_auditor, "Dispatches once in YOLO mode after plan load")
    Rel(orchestrator, lib, "Calls capability_resolver.py for lazy gate enrichment; get_dpo_gates.py for per-DPO slice")
    Rel(orchestrator, lib, "v3.14.0: Calls lifecycle_router.py explain-mode + record-user-override + record-dispatch-plan-hash in Phase A; lifecycle_runner.py init-state per DPO before wave dispatch (ADR-030)")
    Rel(orchestrator, state, "Reads/writes after each DPO")
    Rel(orchestrator, recover, "Dispatches on /recover command or HIGH-drift Tier 3")
    Rel(orchestrator, decision, "Dispatches in YOLO mode to resolve AskUserQuestion")
    Rel(user, cleanup, "Runs /mission-control:cleanup")
    Rel(orchestrator, validate, "Completion Gate: dispatches after executor; interactive AskUserQuestion or YOLO Resolver 3")
    Rel(validate, decision, "Dispatches Resolver 3 (dpo_completion_check) for ORPHAN DPOs in YOLO mode")
    Rel(user, validate, "Runs /mission-control:validate (standalone reconciliation)")
    Rel(hooks, lib, "Calls hook_mission_grounding.py and hook_dpo_gate.py for context injection")
    Rel(hooks, state, "Reads execution-state.yaml, .heartbeat, .session-started, .session-grounded")
        Rel(wave_orch, lifecycle, "Dispatches per DPO (ADR-021)")
        Rel(lifecycle, lib, "Calls lifecycle_runner.py for every next-action decision")
```
