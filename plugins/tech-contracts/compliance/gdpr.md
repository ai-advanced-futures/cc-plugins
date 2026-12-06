# GDPR Compliance Requirements

**Authority:** European Commission / EU Regulation 2016/679
**Applies-to:** Any organization processing personal data of EU residents, regardless of where the organization is located
**Enforcement:** European Data Protection Authorities; fines up to €20M or 4% global annual turnover

---

## Requirement: gdpr-dpa-001
- **Regulation:** GDPR
- **Article/Section:** Article 28 — Processor
- **Applies-to:** All contracts where vendor processes personal data of EU residents
- **Required-clause:** The contract must include a written Data Processing Agreement (DPA) or Data Processing Addendum specifying: the subject-matter and duration of processing; the nature and purpose of the processing; the type of personal data and categories of data subjects; the obligations and rights of the controller. The DPA must require the processor to process data only on documented instructions from the controller.
- **Keywords:** data processing addendum, DPA, data processor, data controller, personal data
- **Deadline:** Ongoing
- **Penalty:** Up to €20M or 4% global annual turnover, whichever is higher
- **Recommendation:** Include a standalone DPA exhibit or addendum. Use language such as: "Vendor shall process Personal Data only on documented instructions from Customer, including with regard to transfers of Personal Data to a third country or an international organisation, unless required to do so by Union or Member State law to which Vendor is subject." Reference the Standard Contractual Clauses (SCCs, June 2021) for cross-border transfers.

---

## Requirement: gdpr-subproc-002
- **Regulation:** GDPR
- **Article/Section:** Article 28(2) — Subprocessors
- **Applies-to:** All DPA-covered contracts
- **Required-clause:** The contract must require the processor to obtain prior written authorization before engaging subprocessors. Vendor must maintain and provide a current list of all subprocessors and give the controller at least 30 days' advance written notice of any intended changes (additions or replacements), allowing the controller to object.
- **Keywords:** subprocessor, sub-processor, third party processor, 30 days notice, advance notice
- **Deadline:** Ongoing
- **Penalty:** Up to €20M or 4% global annual turnover (same as GDPR general enforcement)
- **Recommendation:** Include a subprocessor list as a DPA exhibit with a URL maintained by the vendor. Use language such as: "Vendor shall provide Customer with at least thirty (30) days' prior written notice of any intended changes concerning the addition or replacement of Subprocessors, thereby giving Customer the opportunity to object to such changes before the new or replacement Subprocessor begins processing Personal Data."

---

## Requirement: gdpr-breach-003
- **Regulation:** GDPR
- **Article/Section:** Articles 33 and 34 — Personal Data Breach Notification
- **Applies-to:** All DPA-covered contracts
- **Required-clause:** The contract must require the processor to notify the controller of any personal data breach without undue delay and, where feasible, not later than 72 hours after becoming aware of it. Notification must include: nature of the breach; categories and approximate number of data subjects concerned; categories and approximate number of records concerned; likely consequences of the breach; measures taken or proposed to address the breach. For high-risk breaches, notification to affected data subjects is required without undue delay.
- **Keywords:** breach notification, data breach, security incident, 72 hours, supervisory authority
- **Deadline:** Ongoing
- **Penalty:** Up to €10M or 2% global annual turnover, whichever is higher
- **Recommendation:** Use language such as: "Vendor shall notify Customer without undue delay, and in any event within forty-eight (48) hours of becoming aware of a Personal Data Breach, to allow Customer to meet its 72-hour notification obligation to the relevant supervisory authority under Article 33 GDPR. Such notice shall include all available information required under Article 33(3) GDPR." Contractually require the processor to assist in breach investigation and remediation.

---

## Requirement: gdpr-portab-004
- **Regulation:** GDPR
- **Article/Section:** Article 20 — Right to Data Portability
- **Applies-to:** All SaaS/PaaS contracts processing personal data
- **Required-clause:** The contract must include provisions enabling data subjects to receive their personal data in a structured, commonly used, and machine-readable format (e.g., CSV, JSON) upon request. The vendor must support export of all personal data upon contract termination or expiration without additional charge, and must not destroy customer data during any post-termination transition period of at least 30 days.
- **Keywords:** data portability, data export, machine-readable, structured format, data transfer
- **Deadline:** Ongoing
- **Penalty:** Up to €20M or 4% global annual turnover, whichever is higher
- **Recommendation:** Include an explicit data return and portability clause: "Upon request, Vendor shall provide Customer with a complete export of all Personal Data in a structured, commonly used, machine-readable format (CSV, JSON, or equivalent) within ten (10) business days. Upon termination, Vendor shall make all Personal Data available for export for a period of not less than thirty (30) days, after which Vendor shall securely delete all Personal Data."

---

## Requirement: gdpr-erasure-005
- **Regulation:** GDPR
- **Article/Section:** Article 17 — Right to Erasure ('Right to be Forgotten')
- **Applies-to:** All DPA-covered contracts
- **Required-clause:** The contract must require the processor to delete or return all personal data to the controller on termination of services, and to delete existing copies unless Union or Member State law requires storage. Vendor must support controller's ability to fulfill data subject erasure requests within the statutory one-month response window, with the possibility of extending by a further two months for complex requests.
- **Keywords:** right to erasure, deletion, data removal, right to be forgotten, data retention period
- **Deadline:** Ongoing
- **Penalty:** Up to €20M or 4% global annual turnover, whichever is higher
- **Recommendation:** Use language such as: "Vendor shall, at the choice of Customer, delete or return all Personal Data after the end of the provision of services, and delete existing copies unless applicable law requires storage of the Personal Data. Vendor shall complete deletion within thirty (30) days of Customer's written request and provide a written certificate of deletion upon completion." Include defined data retention periods for each category of personal data.

---

## Requirement: gdpr-security-006
- **Regulation:** GDPR
- **Article/Section:** Article 32 — Security of Processing
- **Applies-to:** All DPA-covered contracts
- **Required-clause:** The contract must require the processor to implement appropriate technical and organizational measures to ensure a level of security appropriate to the risk, including: pseudonymisation and encryption of personal data; ability to ensure ongoing confidentiality, integrity, availability, and resilience; ability to restore availability and access to personal data in a timely manner after an incident; a process for regularly testing, assessing, and evaluating the effectiveness of security measures. Encryption must cover data at rest and data in transit.
- **Keywords:** security measures, encryption, access control, technical organizational measures, information security
- **Deadline:** Ongoing
- **Penalty:** Up to €10M or 2% global annual turnover, whichever is higher
- **Recommendation:** Specify minimum security standards contractually: "Vendor shall implement and maintain appropriate technical and organisational security measures including, at minimum: (i) AES-256 encryption of Personal Data at rest; (ii) TLS 1.2 or higher for Personal Data in transit; (iii) role-based access controls with least-privilege principle; (iv) annual penetration testing and vulnerability assessments; (v) SOC 2 Type II certification or equivalent." Attach a Security Exhibit detailing specific controls and require annual re-attestation.
