# tech-contracts — C4 Architecture Diagrams

## C4 Level 1 — System Context

```mermaid
C4Context
    title System Context — tech-contracts Plugin

    Person(user, "Contract User", "Lawyer, CTO, or deal lead reviewing, drafting, or negotiating a technology contract")

    System(tc, "tech-contracts", "Multi-agent technology contract intelligence — review, draft, negotiate, audit with compliance built into every workflow")

    System_Ext(thinktank, "thinktank:debate", "Multi-agent Socratic deliberation — one debate instance per disputed clause in negotiate mode")
    System_Ext(corpDev, "corporate-development", "M&A due diligence — contract review of target company vendor/customer agreements")
    System_Ext(gtm, "gtm / sales-agent", "Deal cycle — review customer-returned MSA redlines with seller persona")
    System_Ext(valueIp, "value-ip", "IP clause validation — background IP carve-out assessment for consulting contracts")
    System_Ext(prd, "prd", "Post-PRD contract generation — draft customer agreement after product design")

    Rel(user, tc, "Reviews / drafts / negotiates / audits contracts", "/tech-contracts:review | :draft | :negotiate | :audit | :triage-nda")
    Rel(tc, thinktank, "Dispatches one debate per disputed clause", "negotiate workflow")
    Rel(corpDev, tc, "Contract due diligence in M&A", "seller + consumer persona")
    Rel(gtm, tc, "MSA redline review during deal cycle", "seller persona")
    Rel(prd, tc, "Draft customer agreement post-design", "seller persona")
    Rel(valueIp, tc, "Validate consulting IP clauses", "consultant persona")
```

## C4 Level 2 — Container: Agent Pipeline

```mermaid
C4Container
    title Container — tech-contracts Agent Pipeline (v2.1.0)

    Person(user, "Contract User", "Persona: consumer | seller | consultant")

    Container(orchestrator, "Orchestrator", "Claude Sonnet", "Routes workflow (review / draft / audit / negotiate / triage-nda), manages parallelism and SYNC points")
    Container(intake, "intake-agent", "Claude Haiku", "Gathers persona, contract type, jurisdictions, health data flag, playbook detection — produces IntakeResult")
    Container(review, "review-agent", "Claude Sonnet", "Clause gap analysis — missing / present / red-flag, ranked by persona priority; Playbook Delta pass (Option B)")
    Container(draft, "draft-agent", "Claude Opus", "Contract generation from scratch (5 Socratic questions) or gap-guided template improvement")
    Container(compliance, "compliance-agent", "Claude Sonnet", "Regulatory compliance check with web freshness verification — GDPR, CCPA, EU AI Act, SOC 2, HIPAA")
    Container(redline, "redline-agent", "Claude Sonnet", "Annotated diff — additions, removals, framework citations for every change")
    Container(ndaTriage, "nda-triage-agent", "Claude Haiku", "13-criterion NDA fast-lane screen — GREEN/YELLOW/RED classification in ~60s")
    Container(synthesizer, "synthesizer-agent", "Claude Sonnet", "Layered output — exec summary (RED/YELLOW/GREEN), gap analysis, compliance matrix, redline, negotiate positions")

    ContainerDb(clauseLib, "Clause Library", "Markdown (5 files)", "67 clauses across SaaS / Licensed / PaaS / AI-first / Consulting with persona priorities")
    ContainerDb(compLib, "Compliance Library", "Markdown (9 files)", "38 requirements across GDPR / CCPA / UK GDPR / EU AI Act / NIST AI RMF / ISO 42001 / SOC 2 / HIPAA / PIPEDA")
    ContainerDb(scripts, "Deterministic Scripts", "Python (pytest-tested)", "jurisdiction_mapper · clause_validator · compliance_checker · redline_generator · playbook_loader")
    ContainerDb(playbook, "Org Playbook", "Markdown (.tech-contracts/)", "Two-tier: playbook.md (org) + playbook-{type}.md (overlay) — type wins on collision")

    Rel(user, orchestrator, "Invokes skill command")
    Rel(orchestrator, intake, "Always dispatched first")
    Rel(orchestrator, review, "review · negotiate · audit workflows")
    Rel(orchestrator, draft, "draft workflow")
    Rel(orchestrator, compliance, "all workflows except triage-nda")
    Rel(orchestrator, redline, "review · draft workflows")
    Rel(orchestrator, ndaTriage, "triage-nda workflow only")
    Rel(orchestrator, synthesizer, "Always dispatched last")
    Rel(review, scripts, "validate_contract() · playbook_loader.load_playbook()")
    Rel(compliance, scripts, "map_jurisdictions() · check_compliance()")
    Rel(redline, scripts, "generate_redline()")
    Rel(intake, scripts, "playbook_loader.load_playbook()")
    Rel(scripts, clauseLib, "reads clause definitions")
    Rel(scripts, compLib, "reads regulatory requirements")
    Rel(scripts, playbook, "reads org negotiation positions")
```
