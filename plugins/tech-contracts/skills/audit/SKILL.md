---
name: tech-contracts:audit
description: Compliance-only audit of a technology contract — checks GDPR, CCPA, UK GDPR, EU AI Act, NIST AI RMF, ISO 42001, SOC 2, and HIPAA coverage without full clause gap analysis or redline.
---

# tech-contracts:audit

Use this skill for a fast, compliance-focused analysis. No full clause gap analysis, no redline — just regulatory coverage, deadlines, and red-flag clause detection.

## When to Use

- You need to know if a contract is GDPR/CCPA compliant before signing
- You want to check EU AI Act exposure (August 2, 2026 deadline)
- You're onboarding a new vendor and need a quick compliance check
- Legal/security team requests a compliance snapshot

## How to Start

> "Audit this contract for GDPR and EU AI Act compliance."

Provide:
- The **contract text** (paste or file path)
- The **contract type** (or let intake-agent infer it)
- The **jurisdictions** (or let intake-agent detect from party locations)

## What Gets Checked

| Framework | Trigger |
|---|---|
| GDPR | EU or UK parties |
| CCPA | US (California) parties |
| UK GDPR | UK parties |
| EU AI Act | AI-first contract + EU parties |
| NIST AI RMF | AI-first contract (always) |
| ISO 42001 | AI-first contract (always) |
| SOC 2 | US parties |
| HIPAA | Health data detected in contract |

Red-flag clauses (e.g., "work made for hire" in consulting) are also detected and surfaced in the exec summary.

## Pipeline

```
intake-agent
  ↓
parallel: compliance-agent + review-agent (red-flags only)  [SYNC]
  ↓
synthesizer-agent (compliance matrix + exec summary; Layer 4 = N/A)
```
