# Mission Control Documentation

Complete documentation for using Mission Control to achieve your SDLC goals.

## Documentation Index

### 🔍 [Discovery Schema](./discovery-schema.yaml)
Technical reference for plugin capability metadata.

### [Brain mapping](./brain-mapping.md)
The table that picks the brain for each mission output, for the proposals queue (ADR-068).

## Architecture Decision Records (ADRs)

| ADR | Title | Version |
|-----|-------|---------|
| [ADR-008](adr/ADR-008-mission-repository-file-layout-contract.md) | Repository File Layout Contract | v3.0.0 |
| [ADR-013](adr/ADR-013-dpo-quality-gates.md) | DPO Quality Gates | v3.6.0 |
| [ADR-014](adr/ADR-014-context-grounding-hooks.md) | Context Grounding Three-Tier Hook Architecture | v3.6.0 |
| [ADR-015](adr/ADR-015-posttooluse-radio-check.md) | PostToolUse Radio Check (Tier 1) | v3.6.0 |
| [ADR-016](adr/ADR-016-planner-beachhead-specificity-requirements.md) | Planner Beachhead Specificity Requirements | v3.7.0 |
| [ADR-019](adr/ADR-019-dpo-completion-validation-and-validate-skill.md) | DPO Completion Validation — Completion Gate, Resolver 3, validate Skill | v3.7.0 |
| [ADR-020](adr/ADR-020-brainstorm-gate.md) | Layer 0 Brainstorm Gate | v3.8.0 |
| [ADR-021](adr/ADR-021-dpo-lifecycle-pipeline.md) | Universal 10-Stage DPO Lifecycle Pipeline | v3.9.0 |
| [ADR-022](adr/ADR-022-dpo-inner-outer-loop-and-dpo-concept-restoration.md) | DPO Inner/Outer Loop + Concept Restoration | v3.10.0 |
| [ADR-023](adr/ADR-023-universal-dpo-lifecycle-enforcement.md) | Universal DPO Lifecycle Enforcement | v3.11.0 |
| [ADR-024](adr/ADR-024-six-layer-feature-absorption.md) | 6-Layer Feature Absorption into 10-Stage Lifecycle | v3.11.0 |
| [ADR-025](adr/ADR-025-outer-loop-confidence-contract.md) | Outer-Loop Confidence Contract | v3.12.0 |
| [ADR-026](adr/ADR-026-adaptive-lifecycle-routing.md) | Adaptive Lifecycle Routing | v3.13.0 |
| [ADR-027](adr/ADR-027-devils-advocate-remediation-contract.md) | Devil's Advocate Remediation Contract | v3.13.0 |
| [ADR-028](adr/ADR-028-plugin-invocation-model.md) | Plugin-as-Tool Invocation Model | v3.13.0 |
| [ADR-029](adr/ADR-029-model-tier-per-dpo.md) | Model Tier per DPO | v3.13.0 |
| [ADR-030](adr/ADR-030-lifecycle-dispatch-transparency.md) | Lifecycle Dispatch Enforcement & Transparency | v3.14.0 |
| [ADR-031](adr/ADR-031-precompact-mission-state.md) | PreCompact Hook — Mission State Injection | v3.15.0 |
| [ADR-032](adr/ADR-032-mission-history-cross-session-grounding.md) | Mission History — Cross-Session Grounding | v3.16.0 |
| [ADR-033](adr/ADR-033-per-mission-claude-md.md) | Per-Mission CLAUDE.md — Immutable Header + Pointer Links | v3.16.0 |
| [ADR-034](adr/ADR-034-quality-watchlist-cross-agent-awareness.md) | Quality Watchlist — Cross-Agent Awareness | v3.17.0 |
| [ADR-036](adr/ADR-036-post-mission-validation-loop.md) | Post-Mission Validation Loop | v3.17.0 |
| [ADR-037](adr/ADR-037-comparison-integration-plan-pattern.md) | Comparison-Integration Plan Pattern | v3.17.0 |
| [ADR-038](adr/ADR-038-multi-agent-dpo-assignment.md) | Multi-Agent DPO Assignment Intelligence — three-tier agents: block; planner derives plugin_skills_to_invoke from discovery; supersedes ADR-009 | v3.18.0 |
| [ADR-039](adr/ADR-039-pending-checkpoints-recovery.md) | Pending Checkpoints Post-Compaction Recovery — execution-state.yaml `pending_checkpoints` field surfaced in COMPACT SNAPSHOT WARNING block | v3.19.0 |
| [ADR-040](adr/ADR-040-prior-context-detection.md) | 4-Signal Prior-Context Detection for Classification/Assessment DPOs — `detect_prior_context_required()` triggers brainstorm T6 | v3.19.0 |
| [ADR-041](adr/ADR-041-lifecycle-dispatch-verified.md) | `lifecycle_dispatch_verified` Enforcement via write-heartbeat.sh Fix 3e — re-dispatches must re-run Phase A | v3.19.0 |
| [ADR-042](adr/ADR-042-ambient-context-aware-subagent-matching.md) | Ambient-Context-Aware Subagent Matching — `subagent_scanner.py` walks agent frontmatter so planner / devils-advocate / discoverer find subagents not in plugin.json descriptions; closes 2026-05-04 retro blind-spot | v3.20.0 |
| [ADR-045](adr/ADR-045-dpo-canonical-folder-naming-with-slug.md) | Canonical DPO folder naming `dpo-N(-slug)?/` with single-truth path resolution via `dpo_path_resolver.py` (v3.23.0) | v3.23.0 |
| [ADR-046](adr/ADR-046-synthesis-discipline-lifecycle-stage.md) | Synthesis-discipline lifecycle stage after execute; two-classifier model; cost kill-switch; pure routing function (v3.24.0) | v3.24.0 |
| [ADR-048](adr/ADR-048-dpo-outputs-declaration-i17.md) | DPO Outputs Declaration Invariant (I-17) + honor-system observability gate + 7 sub-reasons taxonomy + v3.25.0 hardening path (v3.24.0) | v3.24.0 |
| [ADR-049](adr/ADR-049-bilateral-cross-plugin-handoff-lockstep.md) | Bilateral cross-plugin handoff lockstep with grounded-synthesis — fixture rewrite + `TestBilateralHandoffLockstep` runs gs's own `validate_handoff()` against MC's fixture + dispatcher omits `key_facts_per_source` empty-dict bug + anti-pattern: never invent a fixture for an external plugin's writer contract (v3.24.1) | v3.24.1 |
| [ADR-050](adr/ADR-050-i17-write-tracker.md) | I-17 write-tracker (PostToolUse JSONL log + execute-EXIT cross-check) — closes inverse honor-system gap from ADR-048; `lib/i17_write_tracker.py` + `lib/i17_session_start_marker.py` + bash handlers; reason taxonomy {undeclared_writes, log_predates_stage_entry, malformed_log, missing_log, mission_predates_v3.25.0_hook}; case-(c) discriminator via SessionStart marker mtime (v3.25.0) | v3.25.0 |
| [ADR-051](adr/ADR-051-validation-gate-strength.md) | ValidationGateStrength enum (5 values: block-always / block-interactive / warn-interactive-block-yolo / warn-always / off) + `decide_validation_gate_action` pure routing — replaces mission-wide `automated` boolean with per-gate granularity; default `i17_outputs_declaration` = BLOCK_ALWAYS (zero-migration); `mission-config.yaml::validation_gates` per-mission override (v3.25.0) | v3.25.0 |
| [ADR-052](adr/ADR-052-pretool-back-stop.md) | PreToolUse:Task universal back-stop hook (`hooks-handlers/pretool-back-stop.sh` + `lib/pretool_back_stop.py::should_back_stop_dispatch`) — closes L-108 RC4 direct-dispatch passivity; second consumer of ADR-051 ValidationGateStrength enum; mode from `user_preferences.control_mode` (NOT execution-state.yaml); fail-open asymmetry vs Theme 2/3 fail-safe; ad-hoc allowlist {Explore, general-purpose, claude}; default `direct_dispatch_back_stop` = WARN_INTERACTIVE_BLOCK_YOLO (v3.25.1) | v3.25.1 |
| [ADR-053](adr/ADR-053-log-state-discriminator.md) | Log-state discriminator (`classify_log_state` pure function in `lib/i17_write_tracker.py`) — wires case-(a)/(b)/(c) reasons reserved in v3.25.0; reads SessionStart marker mtime to discriminate post-registration vs pre-registration log absence; WARN-cap layer applied in `_check_dpo_outputs_gate` caller (NOT inside routing function); promotes `log_predates_stage_entry` + `mission_predates_v3.25.0_hook` from reserved to live reasons (v3.25.1) | v3.25.1 |
| [ADR-054](adr/ADR-054-synthesizer-compaction-checkpoint.md) | Synthesizer-agent compaction checkpoint — `lib/synthesizer_checkpoint.py` + `mission-summary-partial.md` rolling append + `mission-summary-checkpoint.json` atomic sidecar; per-DPO loop in synthesizer Step 2 keeps single-DPO read scope; Step 4 atomic mission-summary.md write via `atomic_write_text`; deletion order sidecar FIRST partial SECOND for crash-safe semantics; PreCompact hook ⚠ SYNTHESIS IN PROGRESS block alongside ⚠ UNANSWERED CHECKPOINTS; synthesizer FULL NORMALIZE step renumber 1→1b→2→3→3b→4→5→6→7→8 (RENAME IN PLACE); concurrent synthesizer dispatch out-of-scope (Status: Draft — Phase 0 stub; body completes in Phase 4) | v3.25.2 |
| [ADR-055](adr/ADR-055-atomic-write-semantics.md) | Atomic-rename write semantics for mission-state YAML — `lib/atomic_write.py` shared helper (tempfile + flush + fsync + os.replace + hardened except-cleanup); `lib/persistence.py` newly added to DISPATCH_SENSITIVE_PATHS; `save_mission_state` uses `atomic_write_yaml`; v3.25.1 `(yaml.YAMLError, OSError)` broad-catch retained as defense in depth; POSIX-only (Linux + macOS CI); Phase 0 stub-then-body convention for ADRs cited by schema_version.py dispatch-map docstrings (Status: Draft — Phase 0 stub; body completes in Phase 4) | v3.25.2 |
| [ADR-056](adr/ADR-056-lib-module-bare-import-convention.md) | lib-module bare-import convention — all `from <name> import` statements in `plugins/mission-control/lib/*.py` use bare-name form (e.g., `from mission_state import DPO`), never `lib.<name>` form, regardless of nesting (module-load-time, in-function); closes C-1 silent-failure trap-class uniformly across lib/; AST-based trap-class test `tests/unit/test_lib_import_convention.py` (14 cases: 1 standalone + 6 per-module + 7 fixture-driven) with empty allowlist YAML; SKIPs only Try-with-ImportError + `__main__` ancestors; scope clamp to lib/*.py only (test files use lib.X form unchanged) | v3.25.3 |
| [ADR-057](adr/ADR-057-agentic-pricing-engagement-template.md) | Agentic-Pricing-Engagement Mission Template — Charter sub-spec 8 (last); skill + agent + deterministic lib + emitter (`lib/agentic_pricing_engagement.py`, `scripts/agentic_pricing_engagement_emitter.py`); produces `agentic-pricing-transition-phase-status` (§7.8) + consumes 7 federation handoffs; Phase-3 hard-block trusts gtm `cliff_recommendation == "proceed"`; engagement record at cross-mission `.mission-control/` path; first `.charter-conforms` for mission-control; `INBOUND_READ_PATHS` pin 3 producers with canonical emit path (gtm/aiml/competitive-intelligence); no new schema, no dispatch-ABI change | v3.25.5 |
| [ADR-058](adr/ADR-058-hook-subprocess-test-contract.md) | Hook subprocess-test contract + fidelity coverage — auto-discover the 17 hook-invoked lib modules (18 name/form pairs) across all 4 invocation forms (script-path / `-m lib.X` / heredoc / `-c`, the last two folded into one stdin-inline class) from `hooks-handlers/*.sh` (`tests/_hook_discovery.py`, single source of truth); generic per-form subprocess-startup smoke (`tests/integration/test_hook_subprocess_fidelity.py`) asserts no import-class error — closes the v3.25.2 C-1 blind spot; contract meta-test (`tests/unit/test_hook_subprocess_contract.py`) DSC-3 floor + on-disk-target + single-impl guard; complementary RUNTIME axis to ADR-056's STATIC AST guard; `lifecycle_runner` READ-not-modified → no schema bump | v3.26.1 |
| [ADR-059](adr/ADR-059-adaptive-mission-adapter-tier.md) | Adaptive model tier for the mission-adapter dispatch — orchestrator derives the mission-adapter's own dispatch tier via `derive_adapter_tier()` (lib/lifecycle_router.py; sonnet floor, opus on risk signals R1 incomplete / R2 gate_block / R3 risk_score>0.5) instead of hard-coded opus after every DPO; reuses ADR-029 `MODEL_TIER_STRENGTH`/`ratchet_model_tier`; new `adapter_tier_dispatch` telemetry event; `CURRENT_SCHEMA_VERSION` 3.25.4→3.26.0 (lifecycle_router + routing_telemetry are DISPATCH_SENSITIVE); ~60–80% est. cost reduction on the adapter dispatch | v3.27.0 |
| [ADR-060](adr/ADR-060-discovery-scanner-subagent.md) | discovery-scanner subagent — isolates the interactive plugin scan (discover skill Step 2 + commands/discover.md Step 0.5) into a dedicated sonnet Task subagent; recall via lib/scan_cli.py + lib/subagent_scanner.build_inventory_from_registry, semantic rerank by the agent, compact markdown shortlist return contract; CURRENT_SCHEMA_VERSION 3.26.0→3.27.0 with the agent registered in DISPATCH_SENSITIVE_PATHS (Status: Draft — Phase 0 stub; body completes in the schema-bump task) | v3.28.0 |
| [ADR-062](adr/ADR-062-workflow-stage-delegation.md) | workflow stage delegation — a DPO descriptor may declare `stage_execution` so the `execute` stage's interior fan-out is pre-computed by a Claude Code dynamic Workflow; the call sits in `commands/execute.md` in the MAIN SESSION, because the platform strips `Workflow` from every subagent; the stage is not skipped — it still gates, signals, and loop-backs; ONE file per stage under `{mission_dir}/workflow-staging/` holds strategy + result + `consumed_at`, because `init-state` rebuilds `dpo-lifecycle-state.json` at wave dispatch; the workflow script enforces the 32 KB ceiling before returning; `max_items` 40, bounded by measured token spend (~68K per leaf) rather than agent count; v1 ships NO `agent_ref` — only 7 usable read-only agents exist repo-wide. Status: Accepted; Phase 0 spike complete. Design: `docs/superpowers/specs/2026-08-19-mc-dynamic-workflow-delegation-design.md` | v3.30.0 |
| [ADR-063](adr/ADR-063-workflow-surface-corrections.md) | schema 3.30.0 — corrections to four of ADR-062's seven registered surfaces the v3.30.0 review rounds deferred. The bump is what ADR-062's own invariant demands, not evidence that dispatch changed: `evaluate_wave` still has no production call site and no corrected value reaches routing or persistence, and decision 1 says so explicitly so a reader diffing 3.29.0 against 3.30.0 is not left inferring a delta that is not there. `should_consume` gains the `result is not None` term `agents/dpo-worker.md` Step 0b states — two tests had pinned the divergent answer on exactly the record `commands/execute.md` step 6 writes before the `Workflow(` call. `evaluate_wave` checks mode before opt-in per spec section 4, and section 4 now states which half of its ordering is load-bearing. Registration tests assert KNOWN_VERSIONS membership rather than `CURRENT == <literal>`, which was true only until the next bump. Status: Accepted | v3.30.1 |
| [ADR-064](adr/ADR-064-mci-block-is-declarative.md) | the `mission_control_integration` block is declarative and now says so — 32 plugins declare one, 20 declare `yolo_safe: true`, and mission-control reads none of the five REQUIRED fields at runtime (the optional `handoff_contract.required_fields` IS enforced, via the orchestrator's "Validate Handoff Contracts" step). `done_signal` is documentation (the live contract is the literal `DONE: <plugin>` line observed in output); the `yolo_safe` that suppresses the simulate checkpoint comes from the DPO descriptor via `lifecycle_runner.py`, not `release.json`. `plugin_manifest_reader.py` built `<plugin>/release.json` — 0 of 36 manifests are there — and returned `None` on the miss, the same answer as "no MCI block"; its own fixtures wrote to the same wrong path, so the tests encoded the defect rather than catching it. Decision: keep it declarative, do NOT wire it (20 `yolo_safe: true` declarations would become live gates none was written expecting), repair and label the reader, and make the one checkable claim checked by `tests/unit/test_release_json_mci_contract.py`. Status: Accepted | v3.30.2 |
| [ADR-065](adr/ADR-065-wire-the-eligibility-gate.md) | wire the eligibility gate and stop porting it by hand — `evaluate_wave` held twelve disqualification reasons and four ceilings that NOTHING CALLED, while the gate that actually ran was the prose of `commands/execute.md` step 1.6. It now has a call site: step 1.6 runs `lib/workflow_eligibility.py --gate` through `Bash` and obeys the exit code (0 offers, 1 nothing to offer with stderr empty, 2 malformed). The planned shadow measurement was impossible and that was itself the finding: with zero plans declaring `strategy: workflow`, zero staging directories and zero telemetry ever written, a logger records nothing and an empty disagreement set reads exactly like agreement. Measured instead as clause coverage between the two surfaces — three quarters agreed; the rest was a mode gate stated four times in two incompatible forms (the preamble an allowlist matching the Python, the imperative a model executes a denylist) and a prose that guarded three FIELDS where the module guarded five CONTAINERS, though one commit added both guard families to the Python and rewrote step 1.6 in the same change. Neither was visible to the contract policing the port, which checks reason NAMES: the container cases record no reason at all and the short-circuits are not enum members. `--wave-dpos` is REQUIRED because step 1.6 runs once per wave and the old prose's "keep only the stages in this wave" filter lived in the model's context, not the gate's. Status: Accepted | v3.31.0 |
| [ADR-066](adr/ADR-066-port-to-cc-plugins.md) | the port of mission-control 3.31.1 to cc-plugins: what moves, and what stays behind (three plugins this marketplace does not have, the semantic-review stage, the TDD hook, the benchmark and the examples). Status: Accepted | v3.31.1 |
| [ADR-067](adr/ADR-067-dispatch-contract-in-cc-plugins.md) | the dispatch contract in cc-plugins: mission-control reads its own plugin map (`plugin-map/plugin-map-1.0.0.json`, the business-case shape) in place of the `release.json` of a target plugin; tier 1 of the capability resolver goes; an automated dispatch passes a `plugin-run` block with an answers file; a dispatched plugin is done when its result file (or its graph run) passes the checker of the plugin-result standard, not when it prints `DONE: <plugin>`. Status: Accepted | v3.31.1 |
| [ADR-068](adr/ADR-068-brain-proposals-queue.md) | the brain proposals queue: at the end of a mission, mission-control writes proposals to `.mission-NNN/brain-proposals.json`; a person accepts or rejects each one; the `learn` skill of the owner of the graph writes an accepted one; the end step queues in both modes (`agents/brain-contribution-agent.md`, `lib/brain_proposals.py`); a proposal for the `mission` graph can have `source_dpo: null`. `/mission-control:learn --queue` decides the pending proposals. Status: Accepted | v3.31.1 |
| [ADR-069](adr/ADR-069-mission-brain.md) | the mission brain: mission-control owns one graph, `mission` (default folder `docs/missions`), the one graph it writes, only through `scripts/mission_graph.py`; six page types (`Run`, `Mission`, `Dpo`, `Decision`, `Lesson`, `Outcome`) with `<TYPE>-<NN>` IDs; each page except `Run` and `Mission` links to its run; `schema/mission-control.yaml` imports the base schema of `knowledge`, and a test keeps the generated files fresh; a finished mission saves its pages through `lib/mission_to_graph.py` (draft pages in an interactive run, proposals in the queue otherwise). The skills `/mission-control:setup`, `/mission-control:learn` and `/mission-control:ask` set up, write and read it. Status: Accepted | v3.31.3 |
| [ADR-070](adr/ADR-070-completion-is-the-artifact.md) | completion is the artifact: a run of a mission-control agent is complete when the Agent tool returns and its artifact passes `lib/completion_artifact.py` (the stage signal, or `mission-summary.md` at the end); no prompt prints or waits for a `DONE:` line; a `SubagentStop` hook sends `sim-agent`, `dpo-worker` or `eval-agent` back once when its signal is missing. Supersedes the `DONE: mission-control` line that ADR-066 kept. Status: Accepted | v3.31.1 |
| [ADR-071](adr/ADR-071-live-session-runs-phase-a.md) | the live session runs Phase A before each wave: the bare `agent: orchestrator` key of `commands/execute.md` loads nothing, so the command and the execute skill send the session to Phase A of `agents/orchestrator.md` before the first dispatch, in both modes and on resume; schema 3.33.0. Status: Accepted | v3.34.0 |
| [ADR-072](adr/ADR-072-the-session-is-the-only-dispatcher.md) | the session is the only dispatcher: it starts every agent on layer 1; `next_wave.py next` and `dpo_step.py step` run the loop; a start and its end are PostToolUse and SubagentStop events joined by `start_id`; the route's `kind` picks the tool; the outputs gate runs under `dpo_step` (#4055); the lifecycle agent, the wave orchestrator and team mode are deleted. Status: Accepted | v3.35.0 |
| [ADR-073](adr/ADR-073-plan-revalidation-after-each-wave.md) | the plan is revalidated after each wave: one judge (`mission-adapter`) checks the rest of the plan against the WHY, WHAT and WHEN and answers PROCEED, GAP_FILL, REPLAN or ABORT; `plan_revalidation.py` computes the time, holds the next DPO until the record exists, and applies a replan only as checked; the drift detector is deleted. Status: Accepted | v3.35.0 |

## Quick Links

- **Main README:** [`../README.md`](../README.md)
- **Commands:** `/mission-control:discover`, `/mission-control:plan`, `/mission-control:execute`
- **Repository:** [cc-plugins](https://github.com/ai-advanced-futures/cc-plugins)
- **`workflows/`:** dynamic Workflow scripts for stage delegation (ADR-062), e.g. `workflows/dpo-stage-fanout.js` — called from `commands/execute.md` in the main session, never from a subagent

## Common Questions

**Q: Which command should I run first?**  
A: Always start with `/mission-control:discover` to get recommendations.

**Q: Can I skip planning and go straight to execution?**  
A: Not recommended. Planning helps catch issues early and provides accurate estimates.

**Q: What if execution fails?**  
A: Mission Control automatically retries (3 attempts by default). If failures persist, it escalates to you with options.

**Q: How accurate are the cost estimates?**  
A: Typically 90-95% accurate. Plans include 20-30% buffer for uncertainty.

**Q: Can I pause and resume execution?**  
A: Yes! Use `Ctrl+C` to pause, then `/mission-control:execute --resume` to continue.

## Plugin Integration

Mission Control works with these plugins (auto-discovered):
- **superpowers** - Brainstorming, TDD, code review, planning, subagent execution
- **firework** - TDD-driven autonomous implementation
- **feature-dev** - Code exploration and architecture analysis
- **architect** - Architecture assessments across 7 architectural layers
- **jtbd-market-discovery** - Market opportunity discovery (JTBD/ODI)
- **competitive-intelligence** - Competitive analysis and positioning
- **prd** - Product requirements from validated JTBD
- **pricing** - Pricing strategy and EVC analysis
- **value-ip** - Differentiation stress-testing
- **gtm** - Go-to-market brand, campaigns, and funnel
- **thinktank** - Devil's advocate and Socratic debate
- **org-design** - Team and workforce planning
- **git** - Worktree management for parallel work
- **iterate** - Iterative goal-based workflows

## Support

- **Issues:** [GitHub Issues](https://github.com/ai-advanced-futures/cc-plugins/issues)
