# HIPAA Compliance Requirements

**Authority:** US Department of Health and Human Services / Health Insurance Portability and Accountability Act
**Trigger:** CONDITIONAL — applies only when contract involves Protected Health Information (PHI)
**Applies-to:** Covered entities and business associates handling PHI

---

## Requirement: hipaa-baa-001
- **Regulation:** HIPAA
- **Article/Section:** 45 CFR §164.308 and §164.502(e) — Business Associate Agreement Requirements
- **Applies-to:** All contracts where a vendor (Business Associate) receives, creates, maintains, transmits, or accesses Protected Health Information (PHI) or electronic PHI (ePHI) on behalf of a Covered Entity; CONDITIONAL — applies only when PHI is in scope; triggers on detection of keywords: "protected health information", "PHI", "healthcare data", "medical records", "HIPAA", "covered entity"
- **Required-clause:** The contract must include a Business Associate Agreement (BAA) or Business Associate Addendum executed by both parties before any PHI is shared or accessible. The BAA must specify: permitted and required uses and disclosures of PHI; requirements for safeguarding PHI; obligations to report breaches of unsecured PHI; obligations to ensure subcontractors comply with HIPAA; right of the Covered Entity to terminate the contract if the Business Associate materially breaches the BAA; requirements to return or destroy PHI upon contract termination; and acknowledgment that HHS has the right to audit compliance.
- **Keywords:** business associate agreement, BAA, protected health information, PHI, HIPAA, healthcare data, covered entity, ePHI, patient data
- **Deadline:** Ongoing (BAA must be executed before PHI is accessed; existing BAAs must be updated within 180 days of regulatory changes)
- **Penalty:** Up to $1.9M per violation category per year (Tier 1–4, scaling by culpability); criminal penalties up to 10 years imprisonment for intentional misuse; HHS Office for Civil Rights enforcement; State AG enforcement
- **Recommendation:** Execute a standalone BAA or include a HIPAA Addendum before any PHI exchange: "The parties shall execute a Business Associate Agreement (BAA) in the form attached as Exhibit [X] simultaneously with or prior to execution of this Agreement. No PHI shall be transmitted to, or accessible by, Vendor until the BAA is fully executed. The BAA shall comply with 45 CFR §164.314(a)(2)(i) and shall require Vendor to: (i) use PHI only for agreed service purposes; (ii) implement the HIPAA Security Rule safeguards; (iii) report any PHI breach to Customer within the timeframes required by the HIPAA Breach Notification Rule; and (iv) ensure all subcontractors with PHI access execute equivalent BAAs."

---

## Requirement: hipaa-phi-002
- **Regulation:** HIPAA
- **Article/Section:** 45 CFR §164.306–§164.318 — HIPAA Security Rule; Administrative, Physical, and Technical Safeguards
- **Applies-to:** All BAA-covered contracts involving electronic PHI (ePHI); applies to all Business Associates with access to ePHI; CONDITIONAL — same PHI trigger as hipaa-baa-001
- **Required-clause:** The contract must require the Business Associate to implement and maintain all three categories of HIPAA Security Rule safeguards for ePHI: (1) Administrative safeguards — workforce training, access management policy, incident response procedures, contingency plan, evaluation processes; (2) Physical safeguards — facility access controls, workstation security, device and media controls; (3) Technical safeguards — access controls with unique user IDs and automatic logoff, audit controls with system activity review, integrity controls, and transmission security including encryption. The vendor must conduct a documented Security Risk Analysis at least annually and address identified risks.
- **Keywords:** HIPAA Security Rule, ePHI safeguards, administrative safeguards, physical safeguards, technical safeguards, security risk analysis, PHI encryption
- **Deadline:** Ongoing
- **Penalty:** Up to $1.9M per violation category per year; additional penalties for willful neglect
- **Recommendation:** Specify minimum technical safeguards contractually: "Vendor shall implement and maintain HIPAA Security Rule safeguards for all ePHI, including at minimum: (i) AES-256 encryption of ePHI at rest and TLS 1.2 or higher for ePHI in transit; (ii) unique user identification and automatic session timeout after [X] minutes of inactivity; (iii) comprehensive audit logs of all access to ePHI, retained for a minimum of six (6) years; (iv) annual Security Risk Analysis with documented risk management plan; and (v) workforce HIPAA training within thirty (30) days of hire and annually thereafter. Vendor shall provide Customer with a Security Risk Analysis summary and evidence of workforce training completion upon request."

---

## Requirement: hipaa-breach-003
- **Regulation:** HIPAA
- **Article/Section:** 45 CFR §164.400–§164.414 — HIPAA Breach Notification Rule
- **Applies-to:** All BAA-covered contracts; Business Associates must notify Covered Entities of PHI breaches; Covered Entities must notify affected individuals, HHS, and (for breaches over 500 individuals in a state) prominent media outlets; CONDITIONAL — PHI trigger applies
- **Required-clause:** The contract must require the Business Associate to notify the Covered Entity of any breach of unsecured PHI without unreasonable delay and within 60 days of discovery. Notification must include: the identification of each individual whose PHI has been (or reasonably believed to have been) accessed, acquired, used, or disclosed; a description of the PHI involved; any steps the Business Associate recommends that individuals take to protect themselves; a description of what the Business Associate is doing to investigate, mitigate harm, and prevent recurrence; and contact information for individuals to ask questions. The Covered Entity bears the obligation to notify HHS and affected individuals within 60 days of discovery.
- **Keywords:** HIPAA breach notification, PHI breach, unsecured PHI, breach discovery, HHS notification, 60 days, business associate notification
- **Deadline:** Ongoing (notification within 60 days of discovery)
- **Penalty:** Up to $1.9M per violation category per year; Wall of Shame (HHS public breach portal) for breaches affecting 500 or more individuals; reputational harm; class action exposure
- **Recommendation:** Specify accelerated notification timelines in the BAA and contract: "Vendor shall notify Customer in writing of any actual or suspected breach of unsecured PHI within twenty-four (24) hours of Vendor's discovery (notwithstanding the 60-day HIPAA maximum), to enable Customer to conduct its required investigation and meet applicable notification obligations. Notice shall include all information available at the time of initial notification, with supplemental information provided as it becomes available. Vendor shall cooperate fully with Customer's investigation and shall provide all information necessary for Customer to complete required HHS, individual, and media notifications. Vendor shall not contact affected individuals directly without Customer's prior written consent."
