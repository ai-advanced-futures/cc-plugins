# PaaS / API Agreement Clause Library

**Framework citations:** Cloud Security Alliance (CSA) Cloud Controls Matrix v4; ABA SaaS Agreements (2021); Contract Nerds 3-Critical-Issues Framework

---

## Clause: paas-api-001
- **Name:** API Usage Limits and Rate Throttling
- **Status:** required
- **Keywords:** API rate limit, rate throttling, request quota, API usage limits, throttling policy
- **Citation:** CSA Cloud Controls Matrix v4, AIS-04; ABA SaaS Agreements (2021), Chapter 4
- **Consumer-priority:** high
- **Seller-priority:** high
- **Consultant-priority:** low
- **Jurisdiction-notes:** None
- **Recommendation:** The agreement must specify the contractual API usage limits (requests per second, per minute, per day, and per month), the throttling mechanism applied when limits are approached or exceeded, and the notification process before hard cutoffs are enforced. Rate limit changes must require at least 60 days' advance notice. The clause should define whether burst capacity is available, at what cost, and whether unused quota rolls over.

## Clause: paas-meter-002
- **Name:** Usage Metering and Billing Accuracy
- **Status:** required
- **Keywords:** usage metering, billing accuracy, metered billing, usage measurement, billing dispute
- **Citation:** ABA SaaS Agreements (2021), Chapter 4; Contract Nerds 3-Critical-Issues Framework
- **Consumer-priority:** high
- **Seller-priority:** medium
- **Consultant-priority:** low
- **Jurisdiction-notes:** None
- **Recommendation:** The vendor must specify the metering methodology, the unit of measure (API calls, compute hours, data volume, events), and the frequency of usage reporting. The contract should provide the customer a right to access raw metering logs, define the dispute resolution process for billing discrepancies, and require the vendor to maintain auditable metering records for a minimum of 24 months. Any billing error identified by the customer should be subject to a credit with a defined resolution timeline of no more than 30 days.

## Clause: paas-depr-003
- **Name:** API Deprecation and Breaking Change Notice (≥90 days)
- **Status:** required
- **Keywords:** API deprecation, breaking change, deprecation notice, API versioning, end of life
- **Citation:** ABA SaaS Agreements (2021), Chapter 6; Contract Nerds 3-Critical-Issues Framework
- **Consumer-priority:** high
- **Seller-priority:** low
- **Consultant-priority:** low
- **Jurisdiction-notes:** None
- **Recommendation:** The vendor must provide a minimum of 90 days' written notice before deprecating any API endpoint or introducing a breaking change to an existing API contract. The notice must identify the affected endpoint, the nature of the change, the migration path, and the date after which the old API will no longer be supported. Non-breaking additive changes (new optional fields, new endpoints) may be deployed without notice. The agreement should define "breaking change" explicitly to include removal of fields, changed data types, authentication scheme changes, and altered response codes.

## Clause: paas-slo-004
- **Name:** Runtime SLOs and Latency Guarantees
- **Status:** required
- **Keywords:** runtime SLO, latency guarantee, API latency, response time, p99 latency
- **Citation:** CSA Cloud Controls Matrix v4, AIS-04; ABA SaaS Agreements (2021), Chapter 4; Google SRE Handbook (2016)
- **Consumer-priority:** high
- **Seller-priority:** medium
- **Consultant-priority:** low
- **Jurisdiction-notes:** None
- **Recommendation:** The agreement should specify measurable runtime SLOs including median and p99 API response latency targets, error rate thresholds (e.g., fewer than 0.1% of requests returning 5xx errors per rolling 24-hour window), and throughput guarantees under defined load conditions. SLOs must state the measurement window, the data source for measurement, and the cadence of reporting. Sustained SLO breaches over defined periods should trigger the SLA remedy mechanism.

## Clause: paas-sla-005
- **Name:** SLA with Tiered Remedies
- **Status:** required
- **Keywords:** SLA remedies, service credits, tiered SLA, SLA breach, uptime guarantee
- **Citation:** ABA SaaS Agreements (2021), Chapter 4; Contract Nerds 3-Critical-Issues Framework
- **Consumer-priority:** high
- **Seller-priority:** low
- **Consultant-priority:** low
- **Jurisdiction-notes:** None
- **Recommendation:** The SLA must define a minimum monthly API availability percentage (no less than 99.9%), with tiered service credit remedies based on severity and duration of unavailability (e.g., 10% monthly fee credit for availability between 99.0–99.9%; 25% for below 99.0%; 50% for below 95.0%). Credits must be the customer's exclusive contractual remedy for availability shortfalls, with a separate termination right triggered by repeated SLA breaches (e.g., three or more qualifying breaches in any rolling 12-month period).

## Clause: paas-dep-006
- **Name:** Dependency and Third-Party Library Disclosure
- **Status:** recommended
- **Keywords:** third-party dependencies, open source components, software bill of materials, SBOM, dependency disclosure
- **Citation:** CSA Cloud Controls Matrix v4, SEF-02; NIST SP 800-218 (Secure Software Development Framework)
- **Consumer-priority:** high
- **Seller-priority:** medium
- **Consultant-priority:** low
- **Jurisdiction-notes:** US Executive Order 14028 (May 2021) mandates SBOMs for software sold to the US federal government; commercial contracts may voluntarily adopt this standard.
- **Recommendation:** The vendor should provide a Software Bill of Materials (SBOM) upon request disclosing all material third-party and open-source dependencies incorporated in the PaaS platform, including version numbers and applicable licenses. The vendor must promptly notify the customer of any dependency affected by a critical CVE (CVSS score ≥ 7.0) and provide a remediation timeline. SBOM updates should be provided with each major platform release.

## Clause: paas-data-007
- **Name:** Data Processing Addendum
- **Status:** required
- **Keywords:** data processing addendum, DPA, data processor, controller, personal data, GDPR
- **Citation:** GDPR Art. 28; CCPA § 1798.100; ABA SaaS Agreements (2021), Chapter 7
- **Consumer-priority:** high
- **Seller-priority:** high
- **Consultant-priority:** low
- **Jurisdiction-notes:** Mandatory under GDPR (EU/EEA), UK GDPR, and CCPA (California). Standard Contractual Clauses (SCCs) or equivalent transfer mechanisms must be incorporated for EU-to-non-EEA data transfers. PaaS agreements involving personal data transmitted via API calls are subject to the same DPA requirements as SaaS agreements.
- **Recommendation:** The DPA must identify controller and processor roles for each data flow through the API, enumerate the categories of personal data processed, specify technical and organizational security measures, govern subprocessor engagement, and incorporate applicable standard contractual clauses for cross-border transfers. The DPA should address logging and telemetry data that may capture personal data in API payloads.

## Clause: paas-csa-008
- **Name:** CSA STAR Compliance / Cloud Security Standards
- **Status:** recommended
- **Keywords:** CSA STAR, cloud security, Cloud Controls Matrix, security certification, cloud compliance
- **Citation:** Cloud Security Alliance (CSA) Cloud Controls Matrix v4; CSA STAR Registry
- **Consumer-priority:** high
- **Seller-priority:** medium
- **Consultant-priority:** low
- **Jurisdiction-notes:** CSA STAR Level 2 (third-party assessment) aligns with ISO/IEC 27001 and is recognized across EU, APAC, and US markets. FedRAMP authorization may be required for US federal agency customers.
- **Recommendation:** The vendor should warrant that the PaaS platform maintains CSA STAR Level 1 self-assessment at minimum, with a commitment to achieve or maintain Level 2 third-party assessment within a defined timeline for enterprise customers. The contract should require the vendor to provide current CSA STAR certificates, SOC 2 Type II reports, and ISO/IEC 27001 certificates within 10 business days of written request.

## Clause: paas-portab-009
- **Name:** Data Portability and Export on Termination
- **Status:** required
- **Keywords:** data portability, data export, termination export, machine-readable export, data return
- **Citation:** GDPR Art. 20; ABA SaaS Agreements (2021), Chapter 6; Contract Nerds 3-Critical-Issues Framework
- **Consumer-priority:** high
- **Seller-priority:** low
- **Consultant-priority:** low
- **Jurisdiction-notes:** GDPR Art. 20 grants data portability rights to data subjects; B2B PaaS contracts should mirror this right at the organizational level. EU Data Act (effective September 2025) imposes additional data portability obligations on cloud service providers.
- **Recommendation:** Upon termination or expiration, the vendor must provide a complete export of all customer data ingested through or stored by the platform in a documented, machine-readable, industry-standard format (e.g., JSON, CSV, Parquet) within 30 days. The clause should specify the post-export data retention window (no more than 90 days) before permanent deletion, require a written deletion confirmation, and grant API-based self-service export access during any notice period.

## Clause: paas-liability-010
- **Name:** Liability Cap
- **Status:** required
- **Keywords:** liability cap, limitation of liability, aggregate liability, consequential damages, damages waiver
- **Citation:** ABA SaaS Agreements (2021), Chapter 5; Restatement (Second) of Contracts § 351
- **Consumer-priority:** high
- **Seller-priority:** low
- **Consultant-priority:** medium
- **Jurisdiction-notes:** UK and certain EU jurisdictions prohibit exclusion of liability for gross negligence and willful misconduct. The cap must include mandatory carve-outs for fraud, death, and personal injury to be enforceable in those jurisdictions.
- **Recommendation:** The aggregate liability cap should be set at a minimum of 12 months of fees paid in the preceding year. Mutual exclusions of consequential and indirect damages should include carve-outs for: (i) data breaches caused by the vendor's failure to maintain contractual security standards, (ii) IP indemnification obligations, (iii) willful misconduct, and (iv) violation of the data processing addendum. The cap should not apply to the vendor's indemnification obligations for third-party IP claims.
