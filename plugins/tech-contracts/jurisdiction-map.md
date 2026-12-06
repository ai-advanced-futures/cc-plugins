# Jurisdiction → Compliance Regulation Mapping

This file maps party locations to applicable compliance frameworks.
Used by `scripts/jurisdiction_mapper.py` to determine which compliance files to load.

---

## US (Federal)
**Applicable:** ccpa, soc2
**Notes:** CCPA applies to businesses meeting California size thresholds. HIPAA applies conditionally when PHI is involved.

## US + EU (any EU data subjects)
**Applicable:** gdpr, ccpa, soc2, eu-ai-act (if AI-first contract type)
**Notes:** GDPR applies to any processor of EU residents' data regardless of company location. EU AI Act full applicability August 2, 2026.

## EU Only
**Applicable:** gdpr, eu-ai-act (if AI-first contract type)
**Notes:** For EU-based parties or EU-only data processing.

## UK
**Applicable:** uk-gdpr, soc2
**Notes:** UK GDPR is separate from EU GDPR post-Brexit. ICO is the supervisory authority. EU-UK adequacy decision in place as of 2025.

## US + UK
**Applicable:** uk-gdpr, ccpa, soc2
**Notes:** Separate obligations for UK and California data subjects.

## US + EU + UK (Global enterprise)
**Applicable:** gdpr, uk-gdpr, ccpa, soc2, eu-ai-act (if AI-first)
**Notes:** All major frameworks apply. Recommend jurisdiction-specific DPA annexes.

## Canada
**Applicable:** pipeda (active — v1.0.2, 3 requirements: consent, access, breach notification)
**Notes:** PIPEDA (Personal Information Protection and Electronic Documents Act) / Bill C-27 (pending). Compliance file active as of v1.0.2 with requirements for consent (Principle 3), individual access (Principle 9), and breach notification (SOR/2018-64).

## Global Default (GLOBAL)
**Applicable:** gdpr, uk-gdpr, ccpa, soc2
**Notes:** Multi-jurisdiction by default. User may scope down after reviewing findings.

---

## HCCH Jurisdiction Clause Guidance
*(Hague Conference on Private International Law — Principles on Choice of Law)*

| Scenario | Recommended clause type |
|---|---|
| Both parties in same jurisdiction | Exclusive jurisdiction clause |
| Cross-border (2+ jurisdictions) | Non-exclusive jurisdiction clause |
| One party has stronger negotiating position | Asymmetric jurisdiction clause |
| International commercial, no preferred forum | Arbitration clause (ICC, AAA, LCIA) |

---

## HIPAA Conditional Trigger
HIPAA applies when:
- Contract involves Protected Health Information (PHI)
- Vendor is a Business Associate of a Covered Entity
- Detection keywords: "protected health information", "PHI", "healthcare data", "medical records", "HIPAA"

---

## AI-First Conditional Triggers
The following regulations trigger automatically when `contract_type == "ai-first"`:

| Regulation | Jurisdiction scope | Notes |
|---|---|---|
| eu-ai-act | EU, US+EU, GLOBAL | Full applicability August 2, 2026 |
| nist-ai-rmf | US, US+EU, GLOBAL | NIST AI Risk Management Framework |
| iso-42001 | All jurisdictions | ISO/IEC 42001 AI Management System |
