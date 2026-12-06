---
name: tech-contracts:setup-playbook
description: Guided setup for your organization's contract negotiation playbook — define standard positions, acceptable ranges, and escalation triggers that layer on top of industry framework defaults in every tech-contracts workflow.
---

# /tech-contracts:setup-playbook

Configure your org's negotiation playbook. Once set, every `/tech-contracts:review`, `/tech-contracts:triage-nda`, and `/tech-contracts:audit` run will include a **Playbook Delta** layer showing where counterparty contracts deviate from your standard positions.

## What Is a Playbook?

A playbook defines your organization's standard negotiation positions per contract clause — separate from published industry frameworks (ABA, MCC-AI, GDPR). The playbook answers: *"What does OUR legal team consider acceptable?"*

**Two-tier structure:**

| File | Purpose | Example |
|---|---|---|
| `.tech-contracts/playbook.md` | Org-wide positions — apply to all contract types | "Liability cap always ≥ 2× ARR" |
| `.tech-contracts/playbook-{type}.md` | Contract-type overlay — overrides org-level for that type | "SaaS uptime ≥ 99.99% (tighter than org default)" |

Type-level positions win on collision with org-level positions.

## Invocation

```
/tech-contracts:setup-playbook
```

## Workflow

The agent will ask you a series of questions to build your playbook:

**Round 1 — Org-level positions (applied to all contract types):**

For each of the following clause categories, you'll define:
- Your **standard position** (what you aim for in every negotiation)
- Your **acceptable range** (what you'll sign without escalation)
- Your **escalation trigger** (what requires senior counsel or executive sign-off)

Clause categories covered:
1. Liability Cap
2. Indemnification (scope + mutual/unilateral)
3. IP Ownership (especially for consulting/AI-first)
4. Data Protection / DPA requirements
5. Confidentiality term
6. Governing Law jurisdiction preference
7. Termination for convenience rights

**Round 2 — Contract-type overlays (optional):**

For each contract type you use (SaaS, PaaS, Licensed, AI-first, Consulting, NDA), you can define tighter or looser positions that override the org-level defaults.

## Output

Creates (or updates) these files in your project:

```
.tech-contracts/
├── playbook.md              ← org-level (always used)
├── playbook-saas.md         ← SaaS overlay (if defined)
├── playbook-consulting.md   ← Consulting overlay (if defined)
├── playbook-ai-first.md     ← AI-first overlay (if defined)
└── playbook-nda.md          ← NDA overlay (if defined)
```

## Playbook Format

Each entry follows this format:

```markdown
## Clause: {clause_id}
- **Standard position:** [What you aim for]
- **Acceptable range:** [What you'll sign without escalation]
- **Escalation trigger:** [What requires senior review]
- **Routing:** negotiate | escalate
```

Valid `routing` values:
- `negotiate` — flag the gap; route to counsel for review before signing (YELLOW risk impact)
- `escalate` — requires senior counsel or executive sign-off; overrides risk rating to RED

## Example Playbook Entry

```markdown
## Clause: saas-liability-cap
- **Standard position:** Mutual limitation of liability capped at 2× ARR paid in the 12 months preceding the claim
- **Acceptable range:** 1× ARR minimum, must be mutual
- **Escalation trigger:** Unilateral cap favoring counterparty, or cap below 1× ARR
- **Routing:** escalate
```

## Updating Your Playbook

Re-run `/tech-contracts:setup-playbook` at any time to add clauses or adjust positions. The agent will load your existing playbook and offer to update specific entries without overwriting the rest.
