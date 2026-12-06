# C4 Container Diagram — prose-authenticity Plugin

## Container View

This view expands the system boundary from
`docs/diagrams/prose-authenticity-context.md`. It shows three commands, five agents, a tool-belt
of deterministic Python scripts, a config, and a store of per-run state.

Agents supply judgment only. Every number, parse, verdict, and loop decision is
in a unit-tested `lib/*.py` script, and a command calls the script over Bash. No
agent has the tool `Bash` or `Agent`. This is the architecture principle of the
plugin (STORY-123). Each script carries a PEP 723 header and runs with `uv run`.
A script gets free text as a file, never as an argument.

The commands run the flows in the main conversation. Each helper of the plugin is a
forked skill in `skills/<helper>/SKILL.md`, and the commands start it with the `Skill`
tool. The command `check` starts the question-adjudicator and the
detection-analyst. The command `profile` starts the voice-profiler. The command
`humanize` starts the extraction-agent, the question-adjudicator, the humanizer,
and the detection-analyst, and it starts the grounded-synthesis orchestrator with the
`Agent` tool, because that agent starts its own agents. The command
`setup` has no helper. The detection-analyst reads the JSON files that the command
wrote, and returns the report as text. The command saves it.

No helper asks the person a question. The commands `profile` and `setup` ask the
questions.

The diagram also shows the ASD-STE100 conformance checker (`ste_checker.py`,
`config/ste.yaml`) and the `simplified-technical-english` drafting skill. Since
v0.5.0, the commands run this checker as part of every report. The
checker stays apart from the scoring. STE conformance and AI-likelihood are
different measurements. So the checker keeps its own verdict and never joins the
detector composite (ADR-006).

The diagram also shows the prose correctness checker (`correctness_checker.py`,
`config/correctness.yaml`) and the `prose-correctness` skill. They have the same
status as the STE checker, for the same reason. Correctness is a third
measurement with its own verdict. It joins neither the detector composite nor
the STE report (ADR-010).

The commands run both checkers. The detection-analyst reports their verdicts
beside the tell score. On a humanize run, it also reports the delta against the
original. So a reader sees what the rewrite introduced (ADR-012).

`fault_delta.py` computes that difference. The difference is arithmetic, and this
plugin keeps arithmetic out of agent prose. Neither check gates the loop. Both
checkers read one prose seam, `prose_spans.py`. We extracted it from
`ste_checker.py`. That file now re-exports `checked_spans`, so no existing caller
changed.

```mermaid
%%{init: {'theme': 'neutral'}}%%
C4Container
    title Container — prose-authenticity Plugin

    Person(user, "Author")

    Container_Boundary(pa, "prose-authenticity Plugin") {
        Container(checkcommand, "check", "Command (main conversation)", "Scans, adjudicates, scores, runs both checkers, then starts the detection-analyst")
        Container(humanizecommand, "humanize", "Command (main conversation)", "Drives the humanize loop, manages run dir + handoff, starts the agents")
        Container(profilecommand, "profile", "Command (main conversation)", "Asks the person, starts the voice-profiler, validates the profile")
        Container(voiceprofiler, "voice-profiler", "Forked skill / opus", "Distills a voice profile YAML from 3+ writing samples")
        Container(humanizer, "humanizer", "Forked skill / opus", "Rewrites flagged ai-zones per tell report + voice profile")
        Container(detectionanalyst, "detection-analyst", "Forked skill / sonnet", "Reads the score, checker and delta JSON files; returns the verdict report as text")
        Container(extractionagent, "extraction-agent", "Forked skill / haiku", "Resolves ambiguous code-surface zone-mapping calls")
        Container(questionadjudicator, "question-adjudicator", "Forked skill / sonnet", "Classifies genre + labels interrogatives rhetorical|genuine|quoted")

        Container(heuristics, "heuristics.py", "Python Script (uv run, PEP 723)", "Stylometric composite: burstiness, TTR, tell detection")
        Container(zoneparser, "zone_parser.py", "Python Script (uv run, PEP 723)", "Zone parsing, fail-fast validation, --reassemble splicing")
        Container(extractprose, "extract_prose.py", "Python Script (uv run, PEP 723)", "Code-surface comment/docstring extraction + ambiguity flags")
        Container(verdicts, "verdicts.py", "Python Script (uv run, PEP 723)", "PASS/WARN/FAIL decision table, tier precedence. Invoked only as a run_detectors-internal import, never called directly by a command")
        Container(loopcontroller, "loop_controller.py", "Python Script (uv run, PEP 723)", "Deterministic humanize-loop state machine: cap/plateau/fact-retry")
        Container(factgate, "fact_gate.py", "Python Script (uv run, PEP 723)", "Parses grounded-synthesis coverage output via --from-handoff")
        Container(profilestore, "profile_store.py", "Python Script (uv run, PEP 723)", "Voice-profile schema validation and storage (stdlib only)")
        Container(apidetectors, "api_detectors.py", "Python Script (uv run, PEP 723)", "GPTZero/Originality/Sapling adapters (urllib)")
        Container(hfdetectors, "hf_detectors.py", "Python Script (uv run, PEP 723)", "Local HF model inference, import-guarded")
        Container(rundetectors, "run_detectors.py", "Python Script (uv run, PEP 723)", "Tier runner + consent pre-flight, fixed api > hf > heuristics precedence")
        Container(questiongate, "question_gate.py", "Python Script (uv run, PEP 723)", "scan/genre_signals/evaluate: the rhetorical-question gate")

        Container(config, "config/detectors.yaml", "YAML", "Detector roster + verdict thresholds (ADR-003)")
        ContainerDb(runstate, ".prose-authenticity/run-<id>/", "Filesystem State", "Per-run zones, scores, rewrites, handoff.json")

        %% ASD-STE100 conformance checker. A standalone CLI that is not part
        %% of the humanize pipeline. Rule conformance and AI-likelihood are
        %% different measurements; they never share a scale (ADR-006).
        Container(stechecker, "ste_checker.py", "Python Script / CLI (uv run, PEP 723)", "Seven-rule ASD-STE100 conformance check; reads the shared prose_spans seam; own verdict, own config (ADR-006, ADR-007)")
        Container(steconfig, "config/ste.yaml", "YAML", "STE rule thresholds and word lists (ADR-007)")
        Container(steskill, "simplified-technical-english", "Skill", "Drafting-time STE discipline; loaded before writing, independent of the /prose-authenticity:* commands (ADR-008)")

        %% Prose correctness checker. Standalone in the same way, and it shares
        %% the prose seam with the STE checker. Correctness, STE conformance
        %% and AI-likelihood never share a scale (ADR-010).
        Container(prosespans, "prose_spans.py", "Python Script (uv run, PEP 723)", "SHARED prose seam: code fences, inline code, block quotes, frontmatter and human zones removed, line numbers true to the raw file (ADR-010)")
        Container(correctnesschecker, "correctness_checker.py", "Python Script / CLI (uv run, PEP 723)", "Three-rule correctness check: C1 misspellings, C2 doubled words, C3 article agreement; own verdict, own config (ADR-010)")
        Container(faultdelta, "fault_delta.py", "Python Script / CLI (uv run, PEP 723)", "Multiset difference over both checkers' findings; buckets introduced / pre-existing / resolved. Identity ignores line numbers, because a rewrite moves text (ADR-012)")
        Container(correctnessconfig, "config/correctness.yaml", "YAML", "C1-C3 word lists, thresholds and per-rule severities (ADR-010)")
        Container(correctnessskill, "prose-correctness", "Skill", "Drafting-time correctness discipline and the rule for adding a list entry; independent of the /prose-authenticity:* commands (ADR-010)")
    }

    System_Ext(groundedsynth, "grounded-synthesis-orchestrator", "Fact-coverage audit over source files")

    %% The commands run the scripts and start the agents. The command setup has no agent.
    Rel(user, checkcommand, "Runs /prose-authenticity:check")
    Rel(user, profilecommand, "Runs /prose-authenticity:profile")
    Rel(user, humanizecommand, "Runs /prose-authenticity:humanize")
    Rel(profilecommand, voiceprofiler, "Dispatch (Skill tool)")
    Rel(profilecommand, profilestore, "Validate the profile (Bash)")
    Rel(checkcommand, detectionanalyst, "Dispatch for the report (Skill tool)")
    Rel(humanizecommand, detectionanalyst, "Dispatch for the final report (Skill tool)")

    Rel(humanizecommand, zoneparser, "Parse/reassemble zones (Bash)")
    Rel(humanizecommand, extractprose, "Extract/reassemble code-surface prose (Bash)")
    Rel(humanizecommand, loopcontroller, "Next-action decision each iteration (Bash)")
    Rel(humanizecommand, factgate, "Resolve fact-coverage verdict (Bash)")
    Rel(humanizecommand, profilestore, "Load/validate voice profile (Bash)")

    Rel(humanizecommand, humanizer, "Dispatch per iteration (Skill tool)")
    Rel(humanizecommand, extractionagent, "Dispatch on ambiguous zone mapping (Skill tool)")
    Rel(humanizecommand, questionadjudicator, "Dispatch to adjudicate the question gate (Skill tool)")
    Rel(humanizecommand, groundedsynth, "Dispatch fact-coverage audit (Agent tool)")

    Rel(checkcommand, rundetectors, "Run detector tiers (Bash)")
    Rel(humanizecommand, rundetectors, "Run detector tiers each iteration (Bash)")
    Rel(checkcommand, questiongate, "Scan for interrogatives (Bash)")
    Rel(humanizecommand, questiongate, "Scan for interrogatives (Bash)")
    Rel(checkcommand, questionadjudicator, "Dispatch to adjudicate the question gate (Skill tool)")
    Rel(rundetectors, questiongate, "Scan + evaluate the rhetorical-question gate (internal import)")
    Rel(rundetectors, heuristics, "Always-on tier")
    Rel(rundetectors, hfdetectors, "Opt-in tier")
    Rel(rundetectors, apidetectors, "Opt-in, consent-gated tier")
    Rel(rundetectors, config, "Read roster + thresholds")
    Rel(rundetectors, verdicts, "Decide PASS/WARN/FAIL (internal import, not a Bash dispatch)")

    Rel(humanizecommand, runstate, "Read/write run state, write the handoff file")
    Rel(detectionanalyst, runstate, "Read the JSON files of the run")
    Rel(checkcommand, runstate, "Save report.md from the text of the analyst")
    Rel(humanizecommand, runstate, "Save report.md from the text of the analyst")

    %% STE checker + skill. A standalone CLI and a drafting skill. The
    %% humanize command does not dispatch them, and they are not part of the
    %% humanize chain above.
    Rel(user, stechecker, "Invokes directly as a CLI (Bash)")
    Rel(checkcommand, stechecker, "Run for the report; delta vs the original on a humanize run (Bash) — never a composite input (ADR-006, ADR-012)")
    Rel(stechecker, prosespans, "Extract checked prose spans (import; re-exports checked_spans)")
    Rel(stechecker, zoneparser, "Catches ZoneParseError raised through the seam (import)")
    Rel(stechecker, steconfig, "Reads rule thresholds + word lists")
    Rel(user, steskill, "Loads while drafting, independent of /prose-authenticity:* commands")

    %% Correctness checker. The second consumer of the shared seam.
    Rel(user, correctnesschecker, "Invokes directly as a CLI (Bash)")
    Rel(checkcommand, correctnesschecker, "Run for the report; delta vs the original on a humanize run (Bash) — never a composite input (ADR-006, ADR-012)")
    Rel(humanizecommand, faultdelta, "Run on a humanize run to bucket what the rewrite introduced (Bash)")
    Rel(faultdelta, correctnesschecker, "Collect findings for both documents (import)")
    Rel(faultdelta, stechecker, "Collect findings for both documents (import)")
    Rel(correctnesschecker, prosespans, "Extract checked prose spans (import)")
    Rel(correctnesschecker, zoneparser, "Catches ZoneParseError raised through the seam (import)")
    Rel(correctnesschecker, correctnessconfig, "Reads word lists, thresholds + severities")
    Rel(prosespans, zoneparser, "Parse zones before extraction (import)")
    Rel(user, correctnessskill, "Loads while drafting, independent of /prose-authenticity:* commands")

    classDef agent fill:#1a3a5c,stroke:#0d2137,color:#ffffff
    classDef command fill:#2a4d7a,stroke:#16294a,color:#ffffff
    classDef script fill:#1e4d2b,stroke:#0f2e19,color:#ffffff
    classDef state fill:#7a4a00,stroke:#4d2e00,color:#ffffff
    classDef skill fill:#5c2d5c,stroke:#33193a,color:#ffffff
    class voiceprofiler,humanizer,detectionanalyst,extractionagent,questionadjudicator agent
    class checkcommand,humanizecommand,profilecommand command
    class heuristics,zoneparser,extractprose,verdicts,loopcontroller,factgate,profilestore,apidetectors,hfdetectors,rundetectors,questiongate,stechecker,prosespans,correctnesschecker script
    class runstate state
    class steskill,correctnessskill skill
```

## Model Tier Rationale

| Helper | Model | Reason |
|---|---|---|
| voice-profiler | opus | The helper distills a coherent voice profile from samples. This needs nuanced pattern synthesis, not structured extraction |
| humanizer | opus | The helper rewrites text to defeat detectors, keeps the meaning, and matches a voice profile. This is the highest-stakes generative task in the plugin |
| detection-analyst | sonnet | The helper makes a structured report from scores that the scripts already computed |
| extraction-agent | haiku | Narrow, bounded include/exclude calls on flagged zones. No open-ended reasoning |
| question-adjudicator | sonnet | The helper classifies the genre and judges each interrogative as rhetorical, genuine, or quoted, from deterministic signals. This is bounded judgment, not open-ended synthesis |
