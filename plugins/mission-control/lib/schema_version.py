# plugins/mission-control/lib/schema_version.py
"""Schema version for mission-control DPO execution state.

Bumped ONLY when behavior changes require dispatch between versions
(new fields in execution-state.yaml, new enforcement rules, changed
lifecycle semantics). NOT tied to plugin release cadence.

Bumping requires an ADR documenting the behavior delta.

Dispatch map:
  "3.34.0" or higher → the session starts every agent: lib/dpo_step.py runs the loop of
                        one DPO, each route has a kind, and a DPO with no route
                        needs the native mark (ADR-072); the plan is
                        revalidated after each wave (ADR-073). Phase B of
                        `agents/orchestrator.md` runs each DPO through
                        `dpo_step.py step`; `agents/dpo-lifecycle-agent.md`,
                        `agents/wave-orchestrator.md` and team mode are gone
  "3.33.0" or higher → the live session runs Phase A before each wave
                        (ADR-071). A command body runs in the main session,
                        and its bare `agent:` key loads no agent file. So
                        `commands/execute.md` and `skills/execute/SKILL.md`
                        send the session to Phase A of
                        `agents/orchestrator.md` before the first dispatch,
                        in both modes and on resume. Phase A records
                        `lifecycle_mode` and `lifecycle_dispatch_verified`,
                        which the wave orchestrator and `write-heartbeat.sh`
                        check. No new field: the fields and checks are those
                        of 3.14.0 (ADR-030) and ADR-041. This IS a dispatch
                        delta: before, no live session wrote these fields, so
                        the first wave halted.
                        Same entry, part 2: the per-DPO descriptor. Step 0 of
                        Phase A runs `dpo_descriptor.py materialize`, the one
                        writer, which copies the plan entry to
                        `<dpo folder>/descriptor.yaml`, the one name. Each
                        script reader exits 1 and names the path when the file
                        is missing (explain-mode, init-state, handoff
                        dispatch/completion), and the I-17 gate fails with
                        `descriptor_missing`. Before, init-state gave every DPO
                        the full risk policy and the gate was skipped. The
                        `dpo_type` list of `dpo-descriptor.schema.yaml` is now
                        `VALID_DPO_TYPES`, the 12 types the planner writes.
                        `materialize` stops only on a bad id or an `agents`
                        or skill list a reader cannot use; a type outside the
                        12 and any other schema problem is a `WARN:` line. A second run
                        writes the plan entry again (listed in `plan_fields`)
                        and keeps only the executor's `outputs`, and only for
                        the same DPO. `append-remediation-dpo` takes
                        `--mission-dir`, writes the state's `dpos` mapping and
                        prints `new_id`, under the remediation lock and the
                        state lock; the lifecycle agent (given
                        `plan_path`) runs `materialize` for it. After each wave
                        the session runs `next_wave.py next`, which reads the
                        plan again. `lib/next_wave.py` builds each wave, the
                        first wave and each team wave too, and reads
                        `depends_on` through `lib/plan_entry.py`, the one
                        reader. A remediation DPO names the DPO it repairs
                        in `remediates` and does not depend on it; when it has
                        ended well, the DPOs behind that DPO run.
  "3.32.0" or higher → the dispatch contract in cc-plugins (ADR-067).
                        `agents/dpo-lifecycle-agent.md` runs
                        `lib/handoff_contract_validator.py dispatch` before the
                        `execute` stage and `completion` after it. Dispatch
                        records an attempt in `plugin-runs.json` and gives each
                        route a `mode` and, for a plugin that writes a result
                        file, a `run_id` and a `plugin-run` block.
                        `gate-protocol.yaml` `lifecycle_stages.execute.
                        native_fallback` is now `agents/dpo-worker.md`, where
                        it was `dpo-dispatcher.md`, which has only Read and so
                        cannot dispatch a plugin. The runner's execute provider
                        now equals the `lifecycle_router` plan. Every stage
                        dispatch of `dpo-lifecycle-agent` carries `automated`,
                        `permission_mode` and `destructive_op_policy`, and
                        `dpo-worker` reads `dpo_descriptor` as a path.
                        `dpo-worker` forwards the block (`plugin_runs`). Completion reads
                        the `plugin-result/1` file of the run. On a failure,
                        an interactive run asks the person (retry, skip,
                        abort), and an automated run writes a REJECT execute
                        signal with `reason`, which ends the DPO. This IS a
                        dispatch delta: the execute stage now ends on a result
                        file, where it ended on a `DONE:` line and a handoff
                        file.
                        The same unreleased version also carries ADR-070:
                        completion is the artifact. After the `simulate`,
                        `execute` and `validate` stages of their native
                        providers, `dpo-lifecycle-agent` runs
                        `lib/completion_artifact.py`, and a missing or invalid
                        stage signal ends the DPO, where a default PROCEED
                        signal took its place. A `SubagentStop` hook sends
                        those agents back once when the signal is missing. No
                        agent prints a `DONE:` line. No mission was saved with
                        3.32.0, so the change needs no new version.
                        The same version also drops the semantic-review stage
                        (ADR-066): `LIFECYCLE_STAGES` has 11 stages, the state
                        has no flag for that stage, and `confidence_scorer`
                        reads no signal of it.
                        A token with a native agent (a stage, or the
                        `simulate` gate) runs that agent when its tier 2
                        provider is not installed, and the runner names a
                        native provider `mission-control:<agent>` (ADR-067
                        decision 8). `lib/installed_plugins.py` decides what
                        is installed for the current project; the
                        discoverer's Phase 3a runs it.
                        Python runs through uv: each runnable script names
                        its packages in a PEP 723 header, and the hooks and
                        agents run it as `uv run --quiet <script>`, not
                        `uv run python3`. A hook asks for a block with
                        Python exit 3 and turns it into 2, because uv uses
                        exit 2 for its own errors
                        (`enforce-lifecycle-state.sh`, `write-heartbeat.sh`).
                        Each prompt file names a plugin file as
                        `${CLAUDE_PLUGIN_ROOT}/<path>`, where some named it
                        by a path of the source repo, so the plugin runs
                        when it is installed. An agent with Bash lists
                        files with `find`, not Glob or Grep, and each
                        command names itself `mission-control:<file stem>`.
                        A mission folder is `.mission-` and digits only, so
                        the hooks and scripts that pick the newest mission
                        or list the missions skip `.mission-tmp/`,
                        `.mission-control/` and `.mission-archive/`.
                        The prompt files state each rule in plain words,
                        with the reason beside each prohibition, so the
                        prompt linter finds nothing in them
                        (`orchestrator.md`, `planner.md`,
                        `commands/execute.md`, `agents/discoverer.md`,
                        `agents/dpo-lifecycle-agent.md`,
                        `agents/devils-advocate-agent.md`,
                        `agents/validate-agent.md`, `agents/plan-auditor.md`,
                        `agents/synthesizer-agent.md`,
                        `agents/synthesis-discipline-stage-agent.md`,
                        `agents/discovery-scanner.md`, `agents/dpo-worker.md`,
                        `skills/discover/SKILL.md`).
                        Three changes of that pass go past the words. The
                        planner builds its subagent inventory in the same
                        Python call as the per-DPO match, where the text told
                        it to build the inventory once and reuse it; no
                        inventory lasts from one call to the next, so the
                        result is the same. `orchestrator.md` names the
                        `on-validate-complete` command by its rooted path
                        `${CLAUDE_PLUGIN_ROOT}/lib/lifecycle_runner.py`.
                        `commands/execute.md` drops a dead section that sent
                        each DPO to `dpo-dispatcher`; Step 1.5 already sends
                        it to `dpo-lifecycle-agent` or `wave-orchestrator`.
                        No routing delta. That section was the one place in
                        the command that named the `synthesizer-agent`
                        dispatch after the last DPO; Step 6 now points at the
                        End-of-Mission Synthesis step of `orchestrator.md`,
                        which already governs it.
                        `commands/execute.md` no longer tells the
                        orchestrator to write `mission-summary.md` in a
                        fixed structure of its own. Its Final Deliverable
                        section points at the two writers that remain: the
                        final DPO (Mandatory DPO Rule 2) and
                        `synthesizer-agent`, whose file replaces the DPO's.
                        The orchestrator still writes only the budget stub.
                        Each prose instruction or mapping that gives a
                        stage signal decision REJECT (`dpo-lifecycle-agent.md`,
                        `dpo-worker.md`, `sim-agent.md`) names `reason`, the
                        field the runner reads and the schema requires for a
                        REJECT; one said `rationale` and six named no field,
                        so the cause was lost and `rejected.json` held the
                        default `<stage> stage rejected DPO`.
                        Where a prompt file counts the stages, it counts
                        the stage list: 10, and 11 when the mission sets
                        `auto_synthesis_discipline`. A DPO walks that list
                        and skips each stage that its `lifecycle_mode` lists
                        in `stages.skip`. The frontmatter description of
                        `dpo-lifecycle-agent.md` still says "10-stage". No
                        stage changes.
                        `validate-agent.md` names the eval memo at
                        `dpo-{N}/stages/validate/eval_memo.md`, where
                        `eval-agent` writes it, in place of the dead
                        `dpo{N}-sim/` path, and `plan-auditor.md` drops a
                        line about an interactive run that the orchestrator
                        never dispatches (ADR-013 decision 4).
                        The prompts read the brains of the project through
                        `scripts/brain_read.py`. `discoverer.md` writes a
                        fourth `sources.yaml` category, `brains`, as an
                        empty list; `planner.md` fills it with page ids
                        from `find`. `plan-auditor.md` and
                        `devils-advocate-agent.md` run `constraints` and
                        flag each accepted ADR that the plan or the work
                        breaks; when it is not found they go on. A DPO gets
                        `brains` only when its `sources.use` names it, so a
                        descriptor with no `use` resolves as before. No
                        routing delta. `planner.md` then reads at most 5 of
                        the pages it found, by the `file` that `find` gives,
                        and names in a DPO's `context` each page whose
                        decision or constraint that DPO must respect.
                        The plan auditor appends each broken ADR to
                        `warnings`; the devil's advocate checks them in
                        Workflow step 4 and gives each finding
                        `severity: important`.
                        After `synthesizer-agent`, the End-of-Mission
                        Synthesis step of `orchestrator.md` dispatches
                        `brain-contribution-agent` once, and
                        `commands/execute.md` Step 6 names it. It writes
                        `brain-proposals.json` and one line of
                        `mission-summary.md` (ADR-068). It is not a stage:
                        `LIFECYCLE_STAGES` does not change. No routing delta.
                        `planner.md` E3 step 5 states the rule of
                        `capability_resolver.py`: a gate whose provider is
                        not installed is `capability_unavailable` for every
                        `on_failure`, where the text left `block_mission`
                        open. The code does not change. Its subagent
                        augmentation step gives the `uv run` command of
                        `subagent_scanner.py`; the result is the same.
                        Example agent names in the prompts
                        (`devils-advocate-agent.md`, `discoverer.md`,
                        `orchestrator.md`) name an agent that exists here,
                        or a plugin of another marketplace. No routing delta.
  "3.31.0" or higher → the workflow eligibility gate has a call site (ADR-065).
                        `lib/workflow_eligibility.py --gate` decides which
                        `execute` stages may be offered; `commands/execute.md`
                        step 1.6 runs it and obeys the exit code (0 offers,
                        1 nothing to offer, 2 malformed) instead of restating
                        the rules. This IS a dispatch delta: the mode gate is
                        now an allowlist of `interactive` on every path, where
                        the prose a model executed carried a denylist of
                        `automated` and `yolo`, so a session in any other mode
                        is refused where it was previously offered. The gate
                        also drives the ledger scan and the work-list probe
                        itself, so a model no longer issues those calls.
  "3.30.0" or higher → corrections to the ADR-062 workflow surfaces
                        (ADR-063). No routing, validation or persistence
                        delta: `evaluate_wave` still has no production call
                        site and no corrected value reaches a schema. The
                        bump records that four of ADR-062's seven
                        registered paths changed — workflow_eligibility.py,
                        workflow_result_shaping.py, workflow_staging.py and
                        commands/execute.md —
                        which that ADR's invariant forbids bypassing through
                        .schema-version-allowlist.
                        `should_consume` gains the `result is not None` term
                        `agents/dpo-worker.md` Step 0b states; `evaluate_wave`
                        checks mode before opt-in per spec section 4.
  "3.29.0" or higher → workflow stage delegation (ADR-062): a DPO descriptor
                        may declare a `stage_execution` block on the `execute`
                        stage so its interior fan-out is pre-computed by a
                        dynamic Workflow call. NEW schema block
                        `stage_execution` on dpo-descriptor.schema.yaml
                        (stage/strategy/workflow, conditional-required,
                        max_items capped at 40). NEW lib/work_list_probe.py
                        (bounded, content-blind fan-out-artifact probe run
                        pre-wave; reports existence, parseability, record
                        count and byte size, the last of which bounds what
                        the main session's step-5 read costs). NEW lib/workflow_eligibility.py (the
                        five-condition eligibility gate, the ledger scan,
                        and the per-mission budget of four). The `Workflow`
                        call happens in commands/execute.md, in the main
                        session, before the wave dispatches — never inside a
                        subagent, because the platform strips `Workflow` from
                        every subagent's tool set. The per-stage staging file
                        lives under `{mission_dir}/workflow-staging/`, never
                        inside a DPO directory and never in
                        dpo-lifecycle-state.json. `dpo-worker` gains a
                        staged-input read and a coverage-gate escape. ADR-062.
  "3.28.0" or higher → harness-aware planning (source ADR-061). Not in this
                        port: the feature needs a plugin this marketplace
                        does not have (ADR-066). The version stays known.
  "3.27.0" or higher → discovery-scanner subagent (ADR-060): discover skill (Step 2)
                        and commands/discover.md (Step 0.5) dispatch
                        Task(subagent_type="mission-control:discovery-scanner") for the
                        plugin-scan recall+rerank; scan runs in an isolated context so the
                        main window receives only the compact markdown shortlist. Recall is
                        deterministic Python (lib/scan_cli.py); rerank is sonnet judgment.
  "3.26.0" or higher → adaptive mission-adapter dispatch tier (ADR-059): the
                        orchestrator derives the mission-adapter's own dispatch
                        tier via lib/lifecycle_router.derive_adapter_tier
                        (sonnet floor; opus on R1 incomplete / R2 gate_block /
                        R3 risk_score > 0.5) instead of hard-coded opus, and
                        forwards it via the existing model= channel. New
                        routing_telemetry event adapter_tier_dispatch. Pure
                        addition — no change to existing DPO-worker dispatch or
                        resolve_model_tier. ADR-059.
  "3.25.4" or higher → atomic-write completion (ADR-055 amendment): NEW
                        atomic_write_yaml_roundtrip helper in lib/atomic_write.py
                        (ruamel roundtrip via shared _atomic_write primitive — adds
                        fsync). lifecycle_runner save_state + stage-signal
                        writer + the remediation-DPO plan/exec-state YAML writes
                        migrated to the
                        fsync-hardened helpers; persistence.py in-function imports
                        hoisted; synthesizer_checkpoint checkpoint write migrated to
                        atomic_write_json. The three migratable lib/ raw idioms are now
                        on the helper family; lifecycle_router._handle_record_counter_increment
                        intentionally retains its lock-wrapped mkstemp idiom (concurrent-writer
                        safety, pinned by test_wave1_critical_fixes).
                        README Changelog-region cleanup now DONE (resolves the
                        "deferred to v3.25.4+" note in the 3.25.3 block). time_utils
                        docstring module-count clarifier. Durability-only; no
                        dispatch-logic change. 3 of 4 sites byte-output-preserving;
                        synthesizer_checkpoint sidecar changes compact → indent=2
                        (semantically inert; reader is json.loads). ADR-055.
  "3.25.3" or higher → T1 lib-module bare-import convention (ADR-056) + T2 atomic-write
                        migration for lifecycle_runner i17-gate.json signal writers (4 sites
                        — ABORT/OK/WARN/combined-ABORT) + 1 latent-bug fix at val_sig_path
                        writer (Path.rename → atomic_write_json with os.replace semantics)
                        + capability_resolver hot path migrated to atomic_write_yaml.
                        NEW atomic_write_json helper in lib/atomic_write.py (json.dumps
                        with indent=2 + sort_keys=False default via shared _atomic_write
                        primitive). NEW lib/time_utils.py with utc_now_iso() +
                        utc_now_iso_z() helpers (2-helper split preserves wire formats);
                        40 inline datetime.now(timezone.utc).isoformat() idioms migrated
                        across 17 modules. README Roadmap + What's New region cleanup
                        (Changelog region deferred to v3.25.4+). T5a stderr observability
                        for _build_synthesis_resume_hint silent-failure path. T5b CLAUDE.md
                        repo-wide promotion of Phase 0 stub-then-body ADR convention. T5c
                        save_user_config atomic_write_json migration. ADR-056.
  "3.25.2" or higher → synthesizer compaction checkpoint + atomic-rename persistence:
                        NEW lib/atomic_write.py shared helper (atomic_write_text +
                        atomic_write_yaml via tempfile + flush + fsync + os.replace
                        + hardened except-cleanup; POSIX-only; consumed by
                        persistence.py AND synthesizer_checkpoint.py). NEW
                        lib/synthesizer_checkpoint.py (CheckpointState frozen
                        dataclass + read_checkpoint + record_dpo_processed (3-arg
                        form: mission_dir, dpo_index, dpo_summary_md) +
                        is_synthesis_in_progress + finalize_synthesis(mission_dir,
                        summary_text=None)). synthesizer-agent.md FULL NORMALIZE
                        step renumber (1 → 1b → 2 → 3 → 3b → 4 → 5 → 6 → 7 → 8;
                        DONE-emitter to terminal Step 8) with RENAME IN PLACE +
                        L52 dual-skip rewrite ("skip Steps 6 and 7 entirely.") +
                        L138 + L154 prose lockstep + lib/synthesis_discipline_rollup.py
                        L6 docstring cross-file lockstep. NEW Step 0 (Resume Check) +
                        per-DPO loop in Step 2 + Step 4 atomic mission-summary.md
                        write via atomic_write_text BEFORE deletions; deletion order
                        sidecar FIRST partial SECOND for crash-safe semantics.
                        PreCompact hook gains ⚠ SYNTHESIS IN PROGRESS block
                        immediately after ⚠ UNANSWERED CHECKPOINTS. orchestrator.md
                        gains `### Drift-detector dispatch (haiku, background)`
                        subsection with run_in_background=True. persistence.py
                        save_mission_state uses atomic_write_yaml. lib/persistence.py
                        NEWLY added to DISPATCH_SENSITIVE_PATHS as forcing function
                        for future write-semantics changes. README DPO Lifecycle
                        Pipeline section cleanup — 4 stale `### vX.Y.Z additions`
                        sub-headings collapsed into `### Recent Pipeline Enhancements`.
                        Phase 0 stub-then-body ADR convention. Concurrent synthesizer
                        dispatch out-of-scope (ADR-054 §Out-of-scope). ADR-054,
                        ADR-055.
  "3.25.1" or higher → PreToolUse universal back-stop hook + case-(a)/(b)/(c)
                        log-state discriminator wiring: NEW hook
                        pretool-back-stop.sh registered at PreToolUse:Task
                        AFTER write-heartbeat.sh; NEW lib module
                        lib/pretool_back_stop.py with
                        should_back_stop_dispatch() pure routing function +
                        BackStopDecision dataclass + 33-entry
                        _DEFAULT_WATCHED_SUBAGENT_PREFIXES constant +
                        _AD_HOC_ALLOWLIST {Explore, general-purpose, claude}.
                        Default direct_dispatch_back_stop strength
                        WARN_INTERACTIVE_BLOCK_YOLO. classify_log_state()
                        pure discriminator added to i17_write_tracker.py;
                        _check_dpo_outputs_gate consumes it for case-(a)
                        log_predates_stage_entry + case-(c)
                        mission_predates_v3.25.0_hook WARN-cap. validation_gate_config
                        gains direct_dispatch_back_stop in REGISTERED_GATE_NAMES
                        + _DEFAULT_GATE_STRENGTHS constant. ADR-052, ADR-053.
                        Theme 1 fail-open per asymmetry-rationale (vs Theme 2/3
                        fail-safe). Mode detection reads
                        user_preferences.control_mode from
                        .mission-control/missions/active/<id>.yaml written by
                        PersistenceManager (persistence.py:77-101); canonical
                        enum [full_control, milestone_review, yolo_mode] at
                        mission-state.schema.yaml:29.
  "3.25.0" or higher → validation-gate primitives: I-17 write-tracker PostToolUse
                        hook records writes during execute → cross-checked at
                        execute-EXIT against descriptor.outputs (closes inverse
                        honor-system gap from ADR-048). NEW lib modules:
                        i17_write_tracker.py, i17_session_start_marker.py,
                        validation_gate_router.py, validation_gate_config.py.
                        NEW base schema mission-config.schema.yaml (closes
                        ad-hoc parsing of auto_* flags). ValidationGateStrength
                        enum (5 values: block-always / block-interactive /
                        warn-interactive-block-yolo / warn-always / off) +
                        decide_validation_gate_action pure routing replaces
                        mission-wide `automated` boolean with per-gate granularity.
                        Default i17_outputs_declaration strength = BLOCK_ALWAYS
                        (matches v3.24.0 behavior — zero migration cost). New
                        descriptor.outputs_allowlist field (optional per-DPO
                        glob list for transient writes using
                        pathlib.PurePosixPath.match() semantics). New SessionStart
                        handler registers .mission-control/hook-registration-marker
                        sentinel — mtime is sole authoritative field for
                        case-(c) discriminator. ADR-050, ADR-051.
  "3.24.0" or higher → synthesis-discipline lifecycle stage: new `synthesis-discipline`
                        stage after `execute`. 5-signal `synthesis_producing` classifier
                        (mirrors `substantive_creation` from v3.22.0). Pure routing
                        function `decide_synthesis_discipline_route` (4-value enum:
                        PROCEED/LOOP_BACK/SKIP/MISSING) with `automated_mode` kwarg.
                        LOOP_BACK_CAPS extended: ("synthesis-discipline", "execute")
                        cap=2, sharing global MAX_OUTER_ITERATIONS=3 budget.
                        Dual gate: threshold 3.24.0 and the per-mission
                        `auto_synthesis_discipline` flag.
                        Cost kill-switch `synthesis_discipline_max_total_dispatches`
                        (default 20). State migration shim `_migrate_state_to_3_24_0`
                        handles 3 pre-existing dicts (loop_counts, stage_signal_paths,
                        stage_artifact_paths) + adds top-level fields
                        `auto_synthesis_discipline_enabled` (default False) +
                        `synthesis_discipline_dispatch_count` (default 0). NEW I-17
                        DPO-outputs observability gate (honor-system,
                        location-indifferent) — fires at END of execute stage regardless
                        of which stage is next AND regardless of synthesis-producing
                        classification; 7 sub-reasons (empty / missing_field /
                        descriptor_malformed / empty_string_path / relative_path /
                        not_a_file / missing_path; 3.33.0 adds
                        descriptor_missing). New agents:
                        synthesis-discipline-stage-agent.md; SynthesisDisciplineDecision
                        enum added to confidence_scorer.py. Cross-plugin federation
                        via Task dispatch (grounded-synthesis v0.3.0). The
                        promotion step of the source is not in this port
                        (ADR-066). ADR-046, ADR-048.
  "3.23.0" or higher → DPO path resolver as single source of truth: canonical DPO
                        folder form is now `dpo-N(-slug)?/` (was `dpo-N/` only);
                        optional kebab-case slug field added to dpo-descriptor schema.
                        lib/dpo_path_resolver.py is the unique resolution point —
                        all consumers (hook, lifecycle_runner, migration script) import
                        from here; no inline regex duplication (ADR-045 invariant I-6).
                        ADR-045 invariant I-5: at-most-one folder per DPO number in a
                        mission dir; MultipleDPOFoldersError raised on violation.
                        resolve_dpo_dir guard changed from exists() → is_dir() so a
                        corrupt regular file at mission_dir raises DPONotFoundError
                        rather than leaking a raw NotADirectoryError to the hook.
  "3.22.0" or higher → the auto semantic-review lifecycle stage (source
                        ADR-044). Not in this port: the stage needed a
                        reviewer that no plugin here has (ADR-066). The
                        version stays known.
  "3.21.0" or higher → the harness check and its bootstrap DPO type
                        (source ADR-043). Not in this port
                        (ADR-066). The version stays known.
  "3.20.0" or higher → ambient-context-aware subagent matching: planner derives
                        agents: blocks via lib/subagent_scanner.find_relevant_subagents
                        with adversarial-coverage prevention for adversarial-typed DPOs;
                        devils-advocate-agent runs adversarial-coverage self-check via
                        find_adversarial_agents (ADR-042). DPOs derived under v3.20.0+
                        carry richer agents: blocks than v3.19.x and earlier — discovery
                        agents: blocks alone are no longer the source of truth; they are
                        augmented by frontmatter-aware triangulation.
  "3.19.0" or higher → DPO execution hardening: pending_checkpoints field on execution-state.yaml
                        (ADR-039), 4-signal prior-context detection in risk_policy.py (ADR-040),
                        lifecycle_dispatch_verified per-DPO field with write-heartbeat.sh
                        Task-interception guard (ADR-041)
  "3.18.0" or higher → agents: block schema in discovery YAML; plan YAML carries agents: forward
                        (planner.md Locations A+B+C); plugins: array removed from execution-state
                        schema; dpo_execution_graph.py deleted (ADR-038)
  "3.15.0"           → design handoff optimizations: planner E6 (comparison-integration),
                        E7 (second-pass quality check), plan-auditor Check 7 (comparison-
                        integration pattern), Check 8 (second-pass scoring), quality watchlist
                        cross-agent awareness, post-mission validation loop (ADR-034 to ADR-037)
  "3.14.1"           → three-layer TDD enforcement: enforce-tdd.sh PostToolUse hook,
                        plan-auditor Check 6 TDD gate (tdd_violations[]), CLAUDE.md Rule #4
  "3.14.0"           → PreToolUse:Write/Edit/MultiEdit/Bash enforcement on .mission-NNN/dpo-N/
                        dispatch-plan transparency (per-DPO AskUserQuestion checkpoint),
                        multi-stream topology, Task-dispatch audit events (ADR-030)
  "3.13.0"           → adaptive routing + Layer A PostToolUse enforcement + stage contract + telemetry
  "3.12.0" or missing → legacy behavior (pre-adaptive, exact v3.12 semantics)
"""
from __future__ import annotations

import hashlib
import json

CURRENT_SCHEMA_VERSION = "3.34.0"

# Ordered ascending; dispatch logic iterates to find the matching behavior path.
KNOWN_VERSIONS: list[str] = [
    "3.12.0", "3.13.0", "3.14.0", "3.14.1", "3.15.0",
    "3.18.0", "3.19.0", "3.20.0", "3.21.0", "3.22.0", "3.23.0", "3.24.0", "3.25.0", "3.25.1",
    "3.25.2", "3.25.3", "3.25.4", "3.26.0", "3.27.0", "3.28.0", "3.29.0",
    "3.30.0", "3.31.0", "3.32.0", "3.33.0",
    "3.34.0",
]

# Files whose modification requires a schema_version bump (or allowlist exemption).
# Keep in sync with the CI enforcement test and the ADR-026 change-management policy.
DISPATCH_SENSITIVE_PATHS: list[str] = [
    "plugins/mission-control/lib/lifecycle_runner.py",
    "plugins/mission-control/lib/lifecycle_router.py",
    "plugins/mission-control/lib/schema_version.py",
    "plugins/mission-control/lib/mission_status.py",
    "plugins/mission-control/lib/remediation_verifier.py",
    "plugins/mission-control/lib/routing_telemetry.py",
    "plugins/mission-control/lib/persistence.py",
    "plugins/mission-control/schemas/dpo-descriptor.schema.yaml",
    "plugins/mission-control/schemas/dpo-lifecycle-state.schema.yaml",
    "plugins/mission-control/schemas/execution-state.schema.yaml",
    "plugins/mission-control/hooks-handlers/enforce-lifecycle-state.sh",
    "plugins/mission-control/agents/planner.md",
    "plugins/mission-control/agents/plan-auditor.md",
    "plugins/mission-control/agents/devils-advocate-agent.md",
    "plugins/mission-control/agents/validate-agent.md",
    # v3.24.0 — synthesis-discipline lifecycle stage (ADR-046, ADR-048)
    "plugins/mission-control/lib/synthesis_producing.py",
    "plugins/mission-control/lib/synthesis_discipline_routing.py",
    "plugins/mission-control/lib/confidence_scorer.py",
    "plugins/mission-control/agents/synthesis-discipline-stage-agent.md",
    "plugins/mission-control/agents/synthesizer-agent.md",
    "plugins/mission-control/agents/discoverer.md",
    # v3.27.0 — discovery-scanner subagent (ADR-060)
    "plugins/mission-control/agents/discovery-scanner.md",
    # v3.28.0 — the discover skill (source ADR-061; its harness step is not ported)
    "plugins/mission-control/skills/discover/SKILL.md",
    # v3.29.0 — workflow stage delegation (ADR-062)
    "plugins/mission-control/commands/execute.md",
    "plugins/mission-control/lib/work_list_probe.py",
    # v3.33.0 — the next wave and the one reader of `depends_on` (ADR-071, decision 9)
    "plugins/mission-control/lib/next_wave.py",
    "plugins/mission-control/lib/plan_entry.py",
    "plugins/mission-control/lib/workflow_eligibility.py",
    "plugins/mission-control/lib/workflow_result_shaping.py",
    # `workflow_staging.py` writes the `strategy`/`spent`/`consumed_at` record
    # that dpo-worker Step 0's coverage gate and Step 0b's consumption both key
    # on, and `record_decision` and `finalize_decision` are what set `spent` — the
    # oversized path sets it through `finalize_decision`, which is the only
    # transition that matters.
    # ADR-062's own admission criterion is "disqualifies a stage or sets
    # `spent: true`", which this module does and `workflow_result_shaping.py`
    # — listed above — only models. Its schema gates dispatch the same way the
    # three already-listed schemas do.
    "plugins/mission-control/lib/workflow_staging.py",
    "plugins/mission-control/schemas/workflow-staging.schema.yaml",
    "plugins/mission-control/agents/dpo-worker.md",
    # v3.34.0 — the kind of each route, and the native mark (ADR-072)
    "plugins/mission-control/lib/route_kind.py",
    # v3.34.0 — the plan revalidation after each wave and its guard (ADR-073)
    "plugins/mission-control/lib/plan_revalidation.py",
    # v3.34.0 — the dispatch line, and the start and stop events of each start (ADR-072)
    "plugins/mission-control/lib/dispatch_line.py",
    "plugins/mission-control/lib/dispatch_events.py",
    # v3.34.0 — the loop of one DPO, run by the session (ADR-072)
    "plugins/mission-control/lib/dpo_step.py",
]


def _parse_semver(v: str) -> tuple[int, int, int]:
    """Parse 'X.Y.Z' into tuple; used for KNOWN_VERSIONS ordering."""
    parts = v.split(".")
    return (int(parts[0]), int(parts[1]), int(parts[2]))


def is_adaptive_routing_version(version: str | None) -> bool:
    """True if `version` supports adaptive routing + enforcement (>= 3.13.0)."""
    if not version:
        return False
    try:
        return _parse_semver(version) >= _parse_semver("3.13.0")
    except (ValueError, IndexError):
        return False


def compute_integrity_marker(state_dict: dict) -> str:
    """Compute sha256 hex digest of a canonicalized state dict.

    Per spec C1: excludes the `integrity_marker` field itself from its own hash input.
    Canonicalization: json.dumps with sort_keys=True, separators=(',', ':'), ensure_ascii=False.

    Contract:
      - state_dict must be JSON-serializable via stdlib json.dumps (no default= fallback).
      - All keys must be strings.
      - Values must be JSON-native types: str, int, float, bool, None, list, dict.
      - Non-JSON values (datetime, Path, bytes, set, custom objects) raise TypeError.
      - Callers converting timestamps must stringify to ISO-8601 before calling.
    """
    state_copy = {k: v for k, v in state_dict.items() if k != "integrity_marker"}
    canonical = json.dumps(state_copy, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
