# SaaS Contract Clause Library

**Framework citations:** ABA SaaS Agreements: Key Contractual Provisions (2021); Contract Nerds 3-Critical-Issues Framework; SLA Uptime Tier Standards

---

## Clause: saas-sla-001
- **Name:** Service Level Agreement (SLA)
- **Status:** required
- **Keywords:** service level agreement, SLA, performance metrics, service availability, response time
- **Citation:** ABA SaaS Agreements: Key Contractual Provisions (2021), Chapter 4
- **Consumer-priority:** high
- **Seller-priority:** medium
- **Consultant-priority:** low
- **Jurisdiction-notes:** None
- **Recommendation:** The SLA must define measurable performance metrics including availability, response time, and throughput targets. It should specify measurement methodology, reporting cadence, and the time period over which metrics are calculated.

## Clause: saas-slo-002
- **Name:** Service Level Objectives (SLO)
- **Status:** recommended
- **Keywords:** service level objectives, SLO, performance targets, error budget, latency threshold
- **Citation:** ABA SaaS Agreements: Key Contractual Provisions (2021), Chapter 4; Google SRE Handbook (2016)
- **Consumer-priority:** high
- **Seller-priority:** medium
- **Consultant-priority:** low
- **Jurisdiction-notes:** None
- **Recommendation:** SLOs should specify granular targets for individual service components (e.g., API response latency p99, error rate thresholds). These internal targets should align with the SLA and define the error budget that governs release velocity.

## Clause: saas-uptime-003
- **Name:** Uptime Guarantee (≥99.9%)
- **Status:** required
- **Keywords:** uptime, 99.9%, downtime, uptime guarantee, monthly uptime
- **Citation:** ABA SaaS Agreements: Key Contractual Provisions (2021), Chapter 4; Uptime Institute Tier Standards
- **Consumer-priority:** high
- **Seller-priority:** low
- **Consultant-priority:** low
- **Jurisdiction-notes:** None
- **Recommendation:** The clause must commit to a minimum monthly uptime percentage of 99.9% or higher, clearly defining what constitutes downtime versus scheduled maintenance. Exclusions for force majeure and customer-caused outages must be explicitly scoped.

## Clause: saas-remedy-004
- **Name:** Tiered SLA Remedies / Service Credits
- **Status:** required
- **Keywords:** service credits, SLA remedy, compensation, credit percentage, outage duration
- **Citation:** ABA SaaS Agreements: Key Contractual Provisions (2021), Chapter 4; Contract Nerds 3-Critical-Issues Framework
- **Consumer-priority:** high
- **Seller-priority:** low
- **Consultant-priority:** low
- **Jurisdiction-notes:** None
- **Recommendation:** Remedies must be tiered based on severity and duration of the breach (e.g., 10% credit for 99.5–99.9% uptime, 25% for below 99.5%). Credits should be the customer's exclusive remedy unless the SLA breach constitutes a material breach triggering termination rights.

## Clause: saas-dpa-005
- **Name:** Data Processing Addendum (DPA)
- **Status:** required
- **Keywords:** data processing addendum, DPA, data processor, controller, personal data, data protection
- **Citation:** GDPR Art. 28; CCPA § 1798.100; ABA SaaS Agreements: Key Contractual Provisions (2021), Chapter 7
- **Consumer-priority:** high
- **Seller-priority:** high
- **Consultant-priority:** low
- **Jurisdiction-notes:** Mandatory under GDPR (EU/EEA), UK GDPR, and CCPA (California). Cross-border transfer mechanisms (SCCs, UK Addendum) must be incorporated for EU-to-non-EEA transfers.
- **Recommendation:** The DPA must identify roles (controller vs. processor), enumerate processing purposes, specify technical and organizational security measures, and incorporate applicable standard contractual clauses. It should govern all personal data processed in connection with the SaaS service.

## Clause: saas-subprocessor-006
- **Name:** Subprocessor Disclosure (30-day notice)
- **Status:** required
- **Keywords:** subprocessor, sub-processor, third-party processor, subprocessor list, prior notice
- **Citation:** GDPR Art. 28(2); ABA SaaS Agreements: Key Contractual Provisions (2021), Chapter 7
- **Consumer-priority:** high
- **Seller-priority:** medium
- **Consultant-priority:** low
- **Jurisdiction-notes:** Required under GDPR Art. 28(2) for controllers to authorize subprocessors. Notice period of 30 days is the de facto standard; shorter periods may be negotiated for security patches.
- **Recommendation:** The vendor must maintain a publicly accessible subprocessor list and provide at least 30 days' written notice before engaging any new subprocessor. The customer must have the right to object to changes, with a defined escalation path if the objection cannot be resolved.

## Clause: saas-breach-007
- **Name:** Breach Notification Timeline
- **Status:** required
- **Keywords:** breach notification, data breach, security incident, notification timeline, 72 hours
- **Citation:** GDPR Art. 33; CCPA § 1798.150; ABA SaaS Agreements: Key Contractual Provisions (2021), Chapter 7
- **Consumer-priority:** high
- **Seller-priority:** medium
- **Consultant-priority:** low
- **Jurisdiction-notes:** GDPR requires supervisory authority notification within 72 hours of discovery. Many US state laws impose 30–72 hour notification windows. Contract should not set timelines that conflict with applicable law.
- **Recommendation:** The vendor must notify the customer without undue delay, and no later than 48–72 hours after becoming aware of a confirmed or suspected personal data breach. Notice must include the nature of the incident, categories of data affected, and the vendor's remediation steps.

## Clause: saas-portability-008
- **Name:** Data Portability on Termination
- **Status:** required
- **Keywords:** data portability, data export, data return, machine-readable format, portability rights
- **Citation:** GDPR Art. 20; ABA SaaS Agreements: Key Contractual Provisions (2021), Chapter 6; Contract Nerds 3-Critical-Issues Framework
- **Consumer-priority:** high
- **Seller-priority:** low
- **Consultant-priority:** low
- **Jurisdiction-notes:** GDPR Art. 20 grants data subjects a right to portability. B2B SaaS contracts should mirror this right at the company level regardless of jurisdiction.
- **Recommendation:** Upon termination or expiration, the vendor must provide a complete export of all customer data in a machine-readable, industry-standard format (e.g., CSV, JSON) within 30 days. The clause should specify the post-export retention window (typically 60–90 days) before the vendor permanently deletes customer data.

## Clause: saas-retention-009
- **Name:** Data Retention and Deletion Policy
- **Status:** required
- **Keywords:** data retention, data deletion, purge, retention period, destruction certificate
- **Citation:** GDPR Art. 5(1)(e); ABA SaaS Agreements: Key Contractual Provisions (2021), Chapter 7
- **Consumer-priority:** high
- **Seller-priority:** medium
- **Consultant-priority:** low
- **Jurisdiction-notes:** Retention periods must align with applicable law; EU/UK GDPR requires storage limitation. US sector-specific laws (HIPAA, SOX) impose minimum retention floors that may override contractual deletion timelines.
- **Recommendation:** The contract must define maximum retention periods for each data category, the mechanism for deletion (including backups and disaster recovery copies), and the timeline for deletion post-termination. A destruction certificate or confirmation of deletion should be provided upon request.

## Clause: saas-liability-010
- **Name:** Liability Cap
- **Status:** required
- **Keywords:** liability cap, limitation of liability, aggregate liability, consequential damages, damages waiver
- **Citation:** ABA SaaS Agreements: Key Contractual Provisions (2021), Chapter 5; Restatement (Second) of Contracts § 351
- **Consumer-priority:** high
- **Seller-priority:** low
- **Consultant-priority:** medium
- **Jurisdiction-notes:** Some jurisdictions (e.g., UK, certain EU member states) restrict the ability to exclude liability for gross negligence or willful misconduct. The clause must carve out fraud and death/personal injury from the cap.
- **Recommendation:** The aggregate liability cap should be set at a minimum of 12 months of fees paid in the preceding year. Mutual exclusions of consequential damages should include carve-outs for data breaches, IP indemnification, and willful misconduct to prevent the cap from shielding against the most material risks.

## Clause: saas-ip-011
- **Name:** IP Ownership (platform vs. customer data)
- **Status:** required
- **Keywords:** intellectual property, IP ownership, customer data, platform IP, proprietary rights
- **Citation:** ABA SaaS Agreements: Key Contractual Provisions (2021), Chapter 3; Restatement (Third) of Unfair Competition § 39
- **Consumer-priority:** high
- **Seller-priority:** high
- **Consultant-priority:** medium
- **Jurisdiction-notes:** None
- **Recommendation:** The contract must explicitly state that the customer retains all ownership rights in customer data, while the vendor retains all ownership of the platform, underlying software, and any aggregated or anonymized derivative data. A limited license grant from customer to vendor for processing purposes must be scoped to the minimum necessary for service delivery.

## Clause: saas-aup-012
- **Name:** Acceptable Use Policy (AUP)
- **Status:** required
- **Keywords:** acceptable use, prohibited use, abuse, terms of use, usage restrictions
- **Citation:** ABA SaaS Agreements: Key Contractual Provisions (2021), Chapter 2; CFAA 18 U.S.C. § 1030
- **Consumer-priority:** low
- **Seller-priority:** high
- **Consultant-priority:** low
- **Jurisdiction-notes:** AUP enforcement in the EU must be consistent with DSA (Digital Services Act) obligations for platform intermediaries where applicable.
- **Recommendation:** The AUP must enumerate prohibited activities (e.g., scraping, reverse engineering, illegal content, circumventing access controls) and specify the vendor's right to suspend service upon violation. Notice and cure periods before suspension should be defined except in cases of imminent harm or legal obligation.

## Clause: saas-renewal-013
- **Name:** Auto-Renewal and Cancellation Terms
- **Status:** recommended
- **Keywords:** auto-renewal, automatic renewal, cancellation, non-renewal notice, evergreen clause
- **Citation:** ABA SaaS Agreements: Key Contractual Provisions (2021), Chapter 6; FTC Negative Option Rule (2024)
- **Consumer-priority:** high
- **Seller-priority:** low
- **Consultant-priority:** low
- **Jurisdiction-notes:** California ARL (Business and Professions Code § 17600) and the FTC Negative Option Rule (2024) require clear disclosure of auto-renewal terms and a simple cancellation mechanism.
- **Recommendation:** Auto-renewal clauses must specify the minimum advance notice period required to cancel (typically 30–90 days before renewal date), the renewal term length, and any price adjustment that applies upon renewal. The notice requirement and mechanism for cancellation must be no more burdensome than the original sign-up process.

## Clause: saas-multitenancy-014
- **Name:** Multi-Tenant Data Isolation
- **Status:** recommended
- **Keywords:** multi-tenant, data isolation, tenant separation, logical isolation, data segregation
- **Citation:** ABA SaaS Agreements: Key Contractual Provisions (2021), Chapter 7; NIST SP 800-145 (Cloud Computing)
- **Consumer-priority:** high
- **Seller-priority:** medium
- **Consultant-priority:** low
- **Jurisdiction-notes:** Financial services and healthcare customers may require physical (not merely logical) isolation under sector-specific regulations (OCC, HIPAA).
- **Recommendation:** The contract should specify whether data isolation is logical or physical and describe the technical controls used to prevent cross-tenant data access. For regulated industries, physical isolation or dedicated-tenant deployment options should be addressed, and the vendor should warrant that isolation controls are tested as part of routine security assessments.

## Clause: saas-audit-015
- **Name:** Audit Rights
- **Status:** recommended
- **Keywords:** audit rights, security audit, SOC 2, penetration testing, compliance audit
- **Citation:** ABA SaaS Agreements: Key Contractual Provisions (2021), Chapter 8; SOC 2 Trust Services Criteria (AICPA)
- **Consumer-priority:** high
- **Seller-priority:** low
- **Consultant-priority:** low
- **Jurisdiction-notes:** GDPR Art. 28(3)(h) requires processors to allow and contribute to audits by the controller. Financial services customers may require audit rights under OCC or FCA guidance.
- **Recommendation:** The customer should have the right to audit the vendor's security and compliance posture no more than once per year, with reasonable advance notice (typically 30 days). In lieu of a direct audit, vendors should provide current SOC 2 Type II reports, penetration test summaries, and evidence of compliance certifications within 10 business days of request.

## Clause: saas-escrow-016
- **Name:** Source Code Escrow
- **Status:** optional
- **Keywords:** source code escrow, escrow release, software escrow, escrow agent, business continuity
- **Citation:** ABA SaaS Agreements: Key Contractual Provisions (2021), Chapter 9; Iron Mountain Escrow Standards
- **Consumer-priority:** medium
- **Seller-priority:** low
- **Consultant-priority:** low
- **Jurisdiction-notes:** None
- **Recommendation:** For mission-critical SaaS deployments, the contract may require the vendor to deposit source code, build instructions, and deployment configurations with a neutral escrow agent. Release conditions (e.g., vendor insolvency, cessation of business, material breach uncured for 60 days) and the escrow agent's verification responsibilities should be precisely defined.

## Clause: saas-wfh-017
- **Name:** Work-for-Hire Language in SaaS Context
- **Status:** red-flag
- **Keywords:** work made for hire, work for hire, made for hire, work-for-hire, works made for hire
- **Citation:** 17 U.S.C. § 101 (Copyright Act — Work Made for Hire); ABA SaaS Agreements: Key Contractual Provisions (2021), Chapter 3
- **Consumer-priority:** low
- **Seller-priority:** low
- **Consultant-priority:** low
- **Jurisdiction-notes:** Work-for-hire designations under 17 U.S.C. § 101 are limited to specific categories and employment relationships. In a SaaS context, such language is almost always a drafting error or an attempt to claim ownership of customer-generated content.
- **Recommendation:** Work-for-hire language must not appear in a standard SaaS subscription agreement. Its presence indicates a misalignment between the nature of the engagement (access to a hosted service) and an employment or commissioned-work relationship. Flag for immediate legal review and removal; replace with a limited license grant if the intent is to allow the vendor to process customer data for service delivery.
