# SOC 2 Compliance Requirements

**Authority:** AICPA — Trust Service Criteria (TSC)
**Criteria:** Security (CC), Availability (A), Processing Integrity (PI), Confidentiality (C), Privacy (P)
**AI Criteria:** Emerging AI model governance criteria (2025); SOC 2 + AI examinations now available

---

## Requirement: soc2-security-001
- **Regulation:** SOC 2
- **Article/Section:** Common Criteria (CC) — Security Trust Service Criteria; CC6 (Logical and Physical Access), CC7 (System Operations), CC8 (Change Management), CC9 (Risk Mitigation)
- **Applies-to:** All SaaS, PaaS, and cloud service contracts where the vendor processes customer data; SOC 2 Type II report (covering a minimum 6-month audit period) is the industry standard; SOC 2 Type I (point-in-time) acceptable only for new vendors not yet through a full audit cycle
- **Required-clause:** The contract must require the vendor to maintain a SOC 2 Type II report covering the Security Trust Service Criteria, to provide a copy of the most recent report (under NDA) upon customer request, and to notify the customer if the vendor's SOC 2 examination fails, receives a qualified opinion, or is not renewed within 12 months of the prior report period end. The vendor must have controls covering: logical access controls; two-factor authentication for privileged access; vulnerability management; security incident response; change management; and vendor risk management.
- **Keywords:** SOC 2, trust service criteria, security controls, SOC 2 Type II, common criteria, access control, vulnerability management
- **Deadline:** Ongoing (report must be current — no older than 12 months)
- **Penalty:** No statutory penalty; contract breach; customers may terminate for cause if SOC 2 certification lapses; loss of trust and potential regulatory exposure for regulated-sector customers
- **Recommendation:** Include a SOC 2 Certification clause: "Vendor shall maintain a current SOC 2 Type II examination report covering the Security Trust Service Criteria and shall provide Customer with a copy of the most recent report (subject to a mutual NDA) within ten (10) business days of request. Vendor shall notify Customer within fifteen (15) business days if: (i) the SOC 2 examination results in a qualified or adverse opinion; (ii) the examination is not completed within twelve (12) months of the prior report period end date; or (iii) any material finding or exception is identified that relates to the services provided to Customer. Vendor shall also provide a written remediation plan addressing any material findings within thirty (30) days."

---

## Requirement: soc2-avail-002
- **Regulation:** SOC 2
- **Article/Section:** Availability Trust Service Criteria (A1) — System Availability and Performance
- **Applies-to:** All SaaS/PaaS contracts where the customer requires uptime guarantees and business continuity assurances; Availability criteria are most relevant for mission-critical systems; should be included alongside Security criteria in SOC 2 scope for production cloud services
- **Required-clause:** The contract must require the vendor to maintain controls for system availability in accordance with the AICPA Availability Trust Service Criteria, including: documented availability commitments (SLAs) with defined uptime targets and measurement methodology; a business continuity and disaster recovery plan covering recovery time objective (RTO) and recovery point objective (RPO); procedures for communicating planned and unplanned outages; monitoring of system availability against commitments; and annual testing of business continuity and disaster recovery procedures with results available to the customer upon request.
- **Keywords:** SOC 2 availability, availability commitment, uptime SLA, business continuity, disaster recovery, RTO, RPO
- **Deadline:** Ongoing
- **Penalty:** SLA credits per defined credit schedule; contract termination for persistent availability failures; no direct statutory penalty
- **Recommendation:** Tie availability SLA to SOC 2 Availability criteria: "Vendor warrants that the services will meet the availability commitments specified in the SLA Exhibit (Exhibit [X]), which commitments form part of Vendor's SOC 2 Availability Trust Service Criteria scope. Vendor shall maintain documented RTO of [X] hours and RPO of [X] hours. Vendor shall test its business continuity and disaster recovery plan at least annually and shall provide Customer with a test summary report upon request. In the event of a service outage exceeding [X] minutes, Vendor shall provide a post-incident report within [X] business days including root cause analysis and corrective actions."

---

## Requirement: soc2-conf-003
- **Regulation:** SOC 2
- **Article/Section:** Confidentiality Trust Service Criteria (C1) — Confidentiality of Information
- **Applies-to:** All contracts where the vendor processes confidential customer information, trade secrets, or competitively sensitive data; Confidentiality criteria are particularly important for legal, financial, and IP-sensitive SaaS applications
- **Required-clause:** The contract must require the vendor to maintain controls for the confidentiality of information in accordance with the AICPA Confidentiality Trust Service Criteria, including: a documented confidentiality policy governing how confidential customer data is identified, stored, transmitted, and destroyed; access controls restricting confidential data to authorized personnel with a need to know; encryption of confidential data at rest and in transit; a process for securely destroying confidential data at contract termination; and confidentiality obligations that extend to vendor subcontractors handling customer data.
- **Keywords:** SOC 2 confidentiality, confidentiality controls, confidential information, data classification, encryption, need to know
- **Deadline:** Ongoing
- **Penalty:** Contract breach; potential injunctive relief; no direct statutory penalty
- **Recommendation:** Include a Confidentiality Controls clause referencing SOC 2 scope: "Vendor's SOC 2 examination shall include the Confidentiality Trust Service Criteria for all services handling Customer Confidential Information. Vendor shall: (i) classify and mark Customer Confidential Information in accordance with Vendor's documented data classification policy; (ii) restrict access to Customer Confidential Information to personnel with a documented business need; (iii) encrypt Customer Confidential Information at rest using AES-256 and in transit using TLS 1.2 or higher; and (iv) securely destroy all Customer Confidential Information within thirty (30) days of contract termination, with written certificate of destruction provided to Customer."

---

## Requirement: soc2-privacy-004
- **Regulation:** SOC 2
- **Article/Section:** Privacy Trust Service Criteria (P1–P8) — Privacy of Personal Information; references AICPA Generally Accepted Privacy Principles (GAPP)
- **Applies-to:** All SaaS/PaaS contracts processing personal information of individuals; Privacy criteria are particularly relevant where GDPR, CCPA, or other privacy regulations also apply; a SOC 2 Privacy report provides evidence of privacy controls that supports regulatory compliance programs
- **Required-clause:** The contract must require the vendor to maintain controls for the privacy of personal information in accordance with the AICPA Privacy Trust Service Criteria (P1–P8), covering: notice and communication of privacy practices to individuals; choice and consent mechanisms; collection of personal information limited to stated purposes; use, retention, and disposal of personal information in accordance with stated practices; access for individuals to review and correct their personal data; disclosure of personal information only to authorized parties; security safeguards for personal information; monitoring and enforcement of privacy practices. A SOC 2 Privacy criteria examination report must be available to the customer upon request.
- **Keywords:** SOC 2 privacy, trust service criteria, privacy notice, privacy controls, personal information, GAPP, data subject rights
- **Deadline:** Ongoing
- **Penalty:** No direct statutory penalty from SOC 2; regulatory penalties under GDPR, CCPA, or other privacy laws if privacy control failures result in violations; reputational harm and contract breach
- **Recommendation:** Include Privacy criteria in the SOC 2 scope requirement: "Where Vendor processes Personal Information (as defined under applicable privacy law) on behalf of Customer, Vendor's SOC 2 examination shall include the Privacy Trust Service Criteria (P1–P8) in addition to the Security criteria. Vendor shall provide Customer with the Privacy section of its SOC 2 report upon request under NDA. Vendor's privacy controls shall support Customer's obligations under GDPR, CCPA, and other applicable privacy regulations, and Vendor shall cooperate with Customer in responding to data subject rights requests within the timelines required by applicable law."
